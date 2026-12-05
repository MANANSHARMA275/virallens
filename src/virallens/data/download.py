"""Download a stratified subset of SnapUGC videos.

Run:
    uv run python -m virallens.data.download --limit 20     # small test (2 per decile)
    uv run python -m virallens.data.download                # all 4,500 from Hugging Face
    uv run python -m virallens.data.download --source snap  # original Snapchat links

Sources:
- hf   (default): the Hugging Face mirror (tcm03/SnapUGC, _0 .. _3). Holds every train video.
- snap: the Download_link column. About 2/3 of these links are dead (HTTP 404), and
        high-ECR videos die more often, so we only keep it for comparison.

What it does:
1. Picks 4,500 rows from train_data.csv (seed 42), 450 from each ECR decile.
2. Downloads each video to data/videos/{Id}.mp4 with 4 parallel workers.
3. Logs every attempt to data/videos/download_log_{source}.csv. Failures are logged, never fatal.
4. Is safe to run again: videos already on disk are skipped.
"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# Must be set before huggingface_hub is imported:
# no progress bar per file (4,500 bars would flood the screen), and a longer timeout.
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")

import pandas as pd  # noqa: E402
import requests  # noqa: E402
from huggingface_hub import HfApi, hf_hub_download  # noqa: E402
from huggingface_hub.errors import EntryNotFoundError, HfHubHTTPError  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]  # src/virallens/data/download.py -> project root
RAW_TRAIN = ROOT / "data" / "raw" / "train_data.csv"
CANDIDATES = ROOT / "data" / "subset_candidates.csv"
HF_FILES = ROOT / "data" / "hf_files.csv"
VIDEO_DIR = ROOT / "data" / "videos"
STAGING_DIR = VIDEO_DIR / ".hf_staging"  # hf downloads land here first, then move into place
LOG_COLUMNS = ["Id", "status", "http_code", "bytes", "error"]

HF_REPOS = ["tcm03/SnapUGC", "tcm03/SnapUGC_0", "tcm03/SnapUGC_1", "tcm03/SnapUGC_2", "tcm03/SnapUGC_3"]
SEED = 42
N_TOTAL = 4500
N_DECILES = 10
TIMEOUT = (10, 60)  # (seconds to connect, seconds to wait between chunks of data)
RETRIES = 2  # extra attempts after the first one, for ordinary errors
RATE_LIMIT_RETRIES = 5  # extra attempts after HTTP 429 (rate limit)
MIN_FREE_GB = 25  # STOP rule: never fill the disk below this


def log_file(source: str) -> Path:
    # One log per source, so the Snapchat test results stay separate from the mirror run.
    return VIDEO_DIR / f"download_log_{source}.csv"


# ---------------------------------------------------------------------------
# 1. Choose which videos to download
# ---------------------------------------------------------------------------
def pick_candidates(n_total: int = N_TOTAL, seed: int = SEED) -> pd.DataFrame:
    """Return n_total rows, an equal number from each ECR decile.

    WHY stratify: it *guarantees* every hook level is equally represented,
    and makes it easy to see if failures hit one decile more than another.
    """
    if CANDIDATES.exists():
        # Reuse the saved choice so re-runs download the *same* videos.
        return pd.read_csv(CANDIDATES, dtype={"Id": str})

    df = pd.read_csv(RAW_TRAIN, dtype={"Id": str}, usecols=["Id", "ECR"])
    # qcut splits ECR into 10 groups with (about) the same number of rows each.
    df["ecr_decile"] = pd.qcut(df["ECR"], q=N_DECILES, labels=False)
    per_decile = n_total // N_DECILES
    chosen = (
        df.groupby("ecr_decile", group_keys=False)
        .sample(n=per_decile, random_state=seed)
        # Shuffle the order so the deciles are mixed, not 450 of decile 0 first.
        .sample(frac=1, random_state=seed)
        .reset_index(drop=True)
    )
    CANDIDATES.parent.mkdir(parents=True, exist_ok=True)
    chosen.to_csv(CANDIDATES, index=False)
    return chosen


def hf_file_index() -> pd.DataFrame:
    """One row per Id: which mirror repo and path holds its video.

    Listing ~130k file names takes a few seconds, so we cache the list in data/hf_files.csv.
    """
    if not HF_FILES.exists():
        api = HfApi()
        rows = []
        for repo in HF_REPOS:
            for path in api.list_repo_files(repo, repo_type="dataset"):
                if path.endswith(".mp4"):
                    rows.append({"repo": repo, "path": path, "Id": path.rsplit("/", 1)[-1][: -len(".mp4")]})
        pd.DataFrame(rows).to_csv(HF_FILES, index=False)
    files = pd.read_csv(HF_FILES, dtype={"Id": str})
    # Some Ids are in more than one repo (the copies are the same video); keep the first.
    return files.drop_duplicates("Id")


def attach_sources(candidates: pd.DataFrame, source: str) -> pd.DataFrame:
    """Add what each source needs: a URL (snap) or a repo + path (hf)."""
    if source == "snap":
        links = pd.read_csv(RAW_TRAIN, dtype={"Id": str}, usecols=["Id", "Download_link"])
        return candidates.merge(links, on="Id", how="left")
    return candidates.merge(hf_file_index(), on="Id", how="left")


# ---------------------------------------------------------------------------
# 2a. Download one video from a Snapchat link (runs inside a worker thread)
# ---------------------------------------------------------------------------
_thread_local = threading.local()


def _session() -> requests.Session:
    # One Session per thread: it reuses connections (faster), and Sessions
    # are not guaranteed to be safe when shared between threads.
    if not hasattr(_thread_local, "session"):
        _thread_local.session = requests.Session()
        _thread_local.session.headers["User-Agent"] = "virallens-research/0.1"
    return _thread_local.session


def download_one_snap(video_id: str, url) -> dict:
    """Download one video from its Snapchat link. Always returns a log row; never raises."""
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
                    # 4xx (e.g. 403/404) means the link is dead: retrying will not help.
                    # 5xx is a server hiccup: retry.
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
# 2b. Download one video from the Hugging Face mirror (runs inside a worker thread)
# ---------------------------------------------------------------------------
def download_one_hf(video_id: str, repo, path) -> dict:
    """Download one video from the mirror. Always returns a log row; never raises."""
    target = VIDEO_DIR / f"{video_id}.mp4"
    result = {"Id": video_id, "status": "failed", "http_code": "", "bytes": 0, "error": ""}

    if not isinstance(repo, str):
        result["error"] = "not in mirror"
        return result

    attempt = 0  # ordinary errors used
    rate_limited = 0  # 429 errors used
    while True:
        try:
            # hf_hub_download writes to a temporary file and only renames it when complete,
            # into STAGING_DIR/<path>. We then move it to data/videos/{Id}.mp4.
            # Moving (not copying) means no second copy is left on disk.
            staged = Path(hf_hub_download(repo, path, repo_type="dataset", local_dir=STAGING_DIR))
            size = staged.stat().st_size
            if size == 0:
                staged.unlink(missing_ok=True)
                result["error"] = "empty file"
                return result
            os.replace(staged, target)
            result.update(status="ok", http_code=200, bytes=size, error="")
            return result
        except EntryNotFoundError as e:
            # The file is not in the repo: retrying will not help.
            result.update(http_code=404, error=f"EntryNotFoundError: {str(e)[:120]}")
            return result
        except HfHubHTTPError as e:
            code = getattr(e.response, "status_code", "")
            result.update(http_code=code, error=f"HTTP {code}: {str(e)[:120]}")
            if code == 429 and rate_limited < RATE_LIMIT_RETRIES:
                # Rate limit: the server asks us to slow down. Wait longer each time:
                # 30 s, 60 s, 90 s ... (or what the server's Retry-After header says).
                rate_limited += 1
                retry_after = e.response.headers.get("Retry-After") if e.response is not None else None
                wait = int(retry_after) if retry_after and retry_after.isdigit() else 30 * rate_limited
                time.sleep(wait)
                continue
            if code == 429 or (isinstance(code, int) and code < 500) or attempt >= RETRIES:
                return result
        except Exception as e:  # timeouts, connection errors, anything unexpected
            result["error"] = f"{type(e).__name__}: {str(e)[:150]}"
            if attempt >= RETRIES:
                return result
        attempt += 1
        time.sleep(2 * attempt)


# ---------------------------------------------------------------------------
# 3. Run everything
# ---------------------------------------------------------------------------
def free_gb() -> float:
    return shutil.disk_usage(VIDEO_DIR).free / 1e9


def append_log(row: dict, source: str) -> None:
    path = log_file(source)
    new_file = not path.exists()
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def already_tried(source: str) -> set[str]:
    """Ids that already have any row in this source's log (ok or failed)."""
    path = log_file(source)
    if not path.exists():
        return set()
    return set(pd.read_csv(path, dtype={"Id": str})["Id"])


def run(source: str = "hf", limit: int | None = None, workers: int = 4, skip_tried: bool = False) -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    todo = attach_sources(pick_candidates(), source)
    if skip_tried:
        # A dead link stays dead, so asking again only wastes a request.
        todo = todo[~todo["Id"].isin(already_tried(source))]
    if limit:
        if limit >= N_DECILES:
            # Take the same number from every decile, so a test run covers all hook levels evenly.
            todo = todo.groupby("ecr_decile", group_keys=False).head(limit // N_DECILES)
        else:
            todo = todo.head(limit)

    # Idempotency: skip videos we already have.
    already = todo["Id"].map(lambda i: (VIDEO_DIR / f"{i}.mp4").exists())
    skipped = int(already.sum())
    todo = todo[~already]
    print(f"source: {source} | candidates: {len(already)}, already on disk: {skipped}, to download: {len(todo)}")

    def submit(pool, row):
        if source == "snap":
            return pool.submit(download_one_snap, row.Id, row.Download_link)
        return pool.submit(download_one_hf, row.Id, row.repo, row.path)

    counts = {"ok": 0, "failed": 0}
    stopped_for_disk = False
    start = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = set()
        # Submit work gradually (not all 4,500 at once) so the disk check
        # below can stop new downloads from starting.
        for row in todo.itertuples(index=False):
            if free_gb() < MIN_FREE_GB:
                stopped_for_disk = True
                break
            futures.add(submit(pool, row))
            if len(futures) >= workers * 4:
                done = next(as_completed(futures))
                futures.remove(done)
                _record(done.result(), source, counts, start)
        for done in as_completed(futures):
            _record(done.result(), source, counts, start)

    ok, failed = counts["ok"], counts["failed"]
    videos = list(VIDEO_DIR.glob("*.mp4"))
    print("-" * 40)
    print(f"tried:      {ok + failed}")
    print(f"succeeded:  {ok}")
    print(f"failed:     {failed}")
    if ok + failed:
        print(f"success %:  {ok / (ok + failed):.1%}")
    print(f"videos on disk: {len(videos)}, total GB: {sum(p.stat().st_size for p in videos) / 1e9:.2f}")
    print(f"free disk GB: {free_gb():.1f}")
    if stopped_for_disk:
        print(f"STOPPED EARLY: free disk below {MIN_FREE_GB} GB")


def _record(result: dict, source: str, counts: dict, start: float) -> None:
    # Only the main thread writes the log, so rows never get mixed up.
    append_log(result, source)
    counts["ok" if result["status"] == "ok" else "failed"] += 1
    done = counts["ok"] + counts["failed"]
    if done % 250 == 0:
        mins = (time.time() - start) / 60
        print(
            f"  progress: {done} done ({counts['ok']} ok, {counts['failed']} failed), "
            f"{mins:.1f} min, free disk {free_gb():.1f} GB",
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=["hf", "snap"], default="hf", help="where to download from")
    parser.add_argument("--limit", type=int, default=None, help="only process N candidates (N/10 per decile)")
    parser.add_argument("--workers", type=int, default=4, help="parallel downloads")
    parser.add_argument("--skip-tried", action="store_true", help="skip Ids already in this source's log")
    args = parser.parse_args()
    run(source=args.source, limit=args.limit, workers=args.workers, skip_tried=args.skip_tried)
