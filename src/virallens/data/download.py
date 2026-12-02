"""Download a stratified subset of SnapUGC videos.

Run:
    uv run python -m virallens.data.download --limit 20   # small test
    uv run python -m virallens.data.download              # all 4,500

What it does:
1. Picks 4,500 rows from train_data.csv (seed 42), 450 from each ECR decile,
   so low-, mid- and high-hook videos are equally represented.
2. Downloads each video to data/videos/{Id}.mp4 with 4 parallel workers.
3. Logs every attempt to data/videos/download_log.csv. Dead links are logged, never fatal.
4. Is safe to run again: videos already on disk are skipped.
"""

from __future__ import annotations

import argparse
import csv
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]  # src/virallens/data/download.py -> project root
RAW_TRAIN = ROOT / "data" / "raw" / "train_data.csv"
CANDIDATES = ROOT / "data" / "subset_candidates.csv"
VIDEO_DIR = ROOT / "data" / "videos"
LOG_FILE = VIDEO_DIR / "download_log.csv"
LOG_COLUMNS = ["Id", "status", "http_code", "bytes", "error"]

SEED = 42
N_TOTAL = 4500
N_DECILES = 10
TIMEOUT = (10, 60)  # (seconds to connect, seconds to wait between chunks of data)
RETRIES = 2  # extra attempts after the first one
MIN_FREE_GB = 25  # STOP rule: never fill the disk below this


# ---------------------------------------------------------------------------
# 1. Choose which videos to download
# ---------------------------------------------------------------------------
def pick_candidates(n_total: int = N_TOTAL, seed: int = SEED) -> pd.DataFrame:
    """Return n_total rows, an equal number from each ECR decile.

    WHY stratify: a plain random sample would also be roughly even (ECR is uniform),
    but stratifying *guarantees* every hook level is represented, and makes it easy
    later to see if dead links hit one decile more than another.
    """
    if CANDIDATES.exists():
        # Reuse the saved choice so re-runs download the *same* videos.
        return pd.read_csv(CANDIDATES, dtype={"Id": str})

    df = pd.read_csv(RAW_TRAIN, dtype={"Id": str}, usecols=["Id", "ECR"])
    # qcut splits ECR into 10 groups with (about) the same number of rows each.
    # labels=False gives decile numbers 0..9 instead of interval text.
    df["ecr_decile"] = pd.qcut(df["ECR"], q=N_DECILES, labels=False)
    per_decile = n_total // N_DECILES
    chosen = (
        df.groupby("ecr_decile", group_keys=False)
        .sample(n=per_decile, random_state=seed)
        # Shuffle the order so a --limit test run also covers all deciles,
        # not just decile 0.
        .sample(frac=1, random_state=seed)
        .reset_index(drop=True)
    )
    CANDIDATES.parent.mkdir(parents=True, exist_ok=True)
    chosen.to_csv(CANDIDATES, index=False)
    return chosen


def attach_links(candidates: pd.DataFrame) -> pd.DataFrame:
    """Look up each candidate's Download_link in the raw file (links are not saved in the candidates file)."""
    links = pd.read_csv(RAW_TRAIN, dtype={"Id": str}, usecols=["Id", "Download_link"])
    return candidates.merge(links, on="Id", how="left")


# ---------------------------------------------------------------------------
# 2. Download one video (runs inside a worker thread)
# ---------------------------------------------------------------------------
_thread_local = threading.local()


def _session() -> requests.Session:
    # One Session per thread: it reuses connections (faster), and Sessions
    # are not guaranteed to be safe when shared between threads.
    if not hasattr(_thread_local, "session"):
        _thread_local.session = requests.Session()
        _thread_local.session.headers["User-Agent"] = "virallens-research/0.1"
    return _thread_local.session


def download_one(video_id: str, url: str) -> dict:
    """Download one video. Always returns a log row; never raises."""
    target = VIDEO_DIR / f"{video_id}.mp4"
    part = target.with_suffix(".mp4.part")
    result = {"Id": video_id, "status": "failed", "http_code": "", "bytes": 0, "error": ""}

    if not isinstance(url, str) or not url.strip():
        result["error"] = "no link"
        return result

    for attempt in range(RETRIES + 1):
        try:
            with _session().get(url.strip(), stream=True, timeout=TIMEOUT) as resp:
                result["http_code"] = resp.status_code
                if resp.status_code != 200:
                    result["error"] = f"HTTP {resp.status_code}"
                    # 4xx (e.g. 403/404) means the link is dead or expired:
                    # retrying will not help. 5xx is a server hiccup: retry.
                    if resp.status_code < 500:
                        return result
                else:
                    size = 0
                    # Write to a .part file first and rename only when complete,
                    # so an interrupted download never looks like a finished video.
                    with open(part, "wb") as f:
                        for chunk in resp.iter_content(chunk_size=1 << 16):
                            f.write(chunk)
                            size += len(chunk)
                    if size == 0:
                        result["error"] = "empty response"
                        part.unlink(missing_ok=True)
                        return result
                    part.rename(target)
                    result.update(status="ok", bytes=size, error="")
                    return result
        except requests.RequestException as e:
            # Timeouts, connection resets, DNS errors... worth another try.
            result["error"] = f"{type(e).__name__}: {str(e)[:150]}"
            part.unlink(missing_ok=True)
        except Exception as e:  # anything unexpected: log it, don't crash the whole run
            result["error"] = f"{type(e).__name__}: {str(e)[:150]}"
            part.unlink(missing_ok=True)
            return result
        time.sleep(2 * (attempt + 1))  # wait a bit longer before each retry

    return result


# ---------------------------------------------------------------------------
# 3. Run everything
# ---------------------------------------------------------------------------
def free_gb() -> float:
    return shutil.disk_usage(VIDEO_DIR).free / 1e9


def append_log(row: dict) -> None:
    new_file = not LOG_FILE.exists()
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def already_tried() -> set[str]:
    """Ids that already have any row in the log (ok or failed)."""
    if not LOG_FILE.exists():
        return set()
    return set(pd.read_csv(LOG_FILE, dtype={"Id": str})["Id"])


def run(limit: int | None = None, workers: int = 4, skip_tried: bool = False) -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    todo = attach_links(pick_candidates())
    if skip_tried:
        # A 404 link stays dead, so asking again only wastes a request.
        todo = todo[~todo["Id"].isin(already_tried())]
    if limit:
        if limit >= N_DECILES:
            # Take the same number from every decile, so a test run measures
            # the success rate across all hook levels evenly.
            todo = todo.groupby("ecr_decile", group_keys=False).head(limit // N_DECILES)
        else:
            todo = todo.head(limit)

    # Idempotency: skip videos we already have.
    already = todo["Id"].map(lambda i: (VIDEO_DIR / f"{i}.mp4").exists())
    skipped = int(already.sum())
    todo = todo[~already]
    print(f"candidates: {len(already)}, already on disk: {skipped}, to download: {len(todo)}")

    ok = failed = 0
    stopped_for_disk = False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {}
        rows = iter(todo.itertuples(index=False))
        # Submit work gradually (not all 4,500 at once) so the disk check
        # below can stop new downloads from starting.
        for row in rows:
            if free_gb() < MIN_FREE_GB:
                stopped_for_disk = True
                break
            futures[pool.submit(download_one, row.Id, row.Download_link)] = row.Id
            if len(futures) >= workers * 4:
                done = next(as_completed(futures))
                result = done.result()
                del futures[done]
                ok, failed = _record(result, ok, failed)
        for done in as_completed(futures):
            ok, failed = _record(done.result(), ok, failed)

    total_bytes = sum(p.stat().st_size for p in VIDEO_DIR.glob("*.mp4"))
    print("-" * 40)
    print(f"tried:      {ok + failed}")
    print(f"succeeded:  {ok}")
    print(f"failed:     {failed}")
    if ok + failed:
        print(f"success %:  {ok / (ok + failed):.1%}")
    print(f"videos on disk: {len(list(VIDEO_DIR.glob('*.mp4')))}, total GB: {total_bytes / 1e9:.2f}")
    print(f"free disk GB: {free_gb():.1f}")
    if stopped_for_disk:
        print(f"STOPPED EARLY: free disk below {MIN_FREE_GB} GB")


def _record(result: dict, ok: int, failed: int) -> tuple[int, int]:
    # Only the main thread writes the log, so rows never get mixed up.
    append_log(result)
    if result["status"] == "ok":
        ok += 1
    else:
        failed += 1
    done = ok + failed
    if done % 100 == 0:
        print(f"  progress: {done} done, {ok} ok, {failed} failed, free disk {free_gb():.1f} GB", flush=True)
    return ok, failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=None, help="only process the first N candidates (for testing)")
    parser.add_argument("--workers", type=int, default=4, help="parallel downloads")
    parser.add_argument("--skip-tried", action="store_true", help="skip Ids already in the log, even failed ones")
    args = parser.parse_args()
    run(limit=args.limit, workers=args.workers, skip_tried=args.skip_tried)
