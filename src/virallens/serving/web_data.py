"""Export the real numbers the website shows into web/src/data/site.json.

Run (after Phase E has written results/final.json and results/ablation.json):
    uv run python -m virallens.serving.web_data
Before Phase E (so the site can be built and reviewed), write PLACEHOLDER numbers:
    uv run python -m virallens.serving.web_data --placeholder
Both also copy MODEL_CARD.md for the /model-card page; to refresh only that copy:
    uv run python -m virallens.serving.web_data --model-card
The file then says "placeholder": true and the site labels every number as a placeholder.

The website never hard-codes a metric: every number comes from this file, which is built from
results/*.json and the clean tables. Only counts and metrics: no titles, descriptions, links or Ids.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
OUT = ROOT / "web" / "src" / "data" / "site.json"
# The website's /model-card page shows MODEL_CARD.md. Vercel and the web Docker image build from web/ only,
# so the card is copied in next to site.json (tests/test_web_data_copy.py fails if the copy is stale).
MODEL_CARD = ROOT / "MODEL_CARD.md"
MODEL_CARD_COPY = ROOT / "web" / "src" / "data" / "model-card.md"

# The 200-link test (20 random links per ECR decile, 3 Dec 2026). Measured once; the per-link log
# wasn't kept, so the numbers are copied from docs/DATA_CARD.md, section "Dead Snapchat links are biased".
LINK_TEST = {
    "links_tested": 200,
    "dead_share": 0.675,
    "dead_by_decile": [0.60, 0.65, 0.60, 0.55, 0.70, 0.45, 0.75, 0.80, 0.75, 0.90],
    "alive_mean_ecr": 0.422,
    "dead_mean_ecr": 0.535,
}


# What really happened to each tested model, said on the chart itself (rows F and G use Whisper speech).
ROW_LABELS = {
    "F": "+ Whisper speech: tried, dropped (not reproducible on the server)",
    "G": "PyTorch fusion incl. Whisper: tried, dropped",
}


def model_facts() -> dict:
    """What the served model looks at, for the research page's figure (from its meta.json and the frame rule)."""
    from virallens.features.embeddings import HOOK_SECONDS, frame_times  # light import: no CLIP is loaded

    meta = json.loads((ROOT / "models" / "serving" / "meta.json").read_text())
    cols = meta["columns"]
    example = frame_times(10.0)  # where the 8 frames fall in a 10-second video
    return {
        "inputs": len(cols),
        "handmade": len(meta["handcrafted"]),
        "text_score": int("text_score" in cols),
        "clip_components": sum(c.startswith("clip_pc") for c in cols),
        "frames": len(example),
        "frames_first3s": sum(t < HOOK_SECONDS for t in example),
        "hook_seconds": HOOK_SECONDS,
        "frame_times_10s": [round(t, 3) for t in example],
        "leaves": meta["settings"]["num_leaves"],
        "min_per_leaf": meta["settings"]["min_child_samples"],
    }


def pair_accuracy(close: dict) -> dict:
    """The numbers behind "too close to call" (results/final.json, `too_close`): on all pairs of val videos,
    how often the model put the pair in the right order, per 1-point bin of predicted difference."""
    # The target that picked the cut-off. Imported here, not at the top: final.py loads the training stack,
    # which the app and CI don't install (problem 28 in PROGRESS.md).
    from virallens.models.final import PAIR_ACCURACY

    by_point = {int(k): v for k, v in close["accuracy_by_point"].items()}
    cut = round(close["threshold"] * 100)
    below = [v for k, v in by_point.items() if k < cut]
    return {
        "target": PAIR_ACCURACY,
        "pairs": close["pairs"],
        "below_lowest": round(min(below), 3),  # pairs 0-1 points apart: about a coin flip
        "below_highest": round(max(below), 3),  # the best bin under the cut-off: still under the target
        "at_cutoff": round(by_point[cut], 3),
    }


def ci(d: dict, metric: str = "srocc") -> dict:
    return {"value": round(d[metric], 3), "lo": round(d[f"{metric}_lo"], 3), "hi": round(d[f"{metric}_hi"], 3)}


def main() -> None:
    train = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id"])
    val = pd.read_parquet(ROOT / "data" / "parquet" / "val.parquet", columns=["Id"])
    hand = pd.read_parquet(ROOT / "data" / "features" / "handcrafted.parquet", columns=["Id"])
    text = json.loads((RESULTS / "text_model.json").read_text())
    base = json.loads((RESULTS / "baselines.json").read_text())
    final = json.loads((RESULTS / "final.json").read_text())
    report = json.loads((RESULTS / "report_all.json").read_text())["rows"]  # val + test for every row
    robust = json.loads((RESULTS / "robustness.json").read_text())
    t, r = final["test"], final["range"]

    site = {
        "placeholder": False,
        "dataset": {
            "labelled_videos": len(train),
            "unlabelled_videos": len(val),
            "videos_downloaded": len(hand),
            "per_decile": len(hand) // 10,
            **LINK_TEST,
        },
        "model": model_facts(),
        "text_model": {
            "name": "LightGBM on title + description (all labelled videos)",
            "n_test": text["n"]["test"],
            "srocc": ci(text["new"]["test"]),
            "baseline_srocc": ci(base["mean_by_title"]["test"]),
        },
        "final": {
            "choice": final["choice"],
            "name": final["choice_name"],
            "n": final["n_videos"],
            "srocc": ci(t["chosen"]),
            "plcc": ci(t["chosen"], "plcc"),
            "mae": ci(t["chosen"], "mae"),
            "range_coverage": {
                "value": round(r["test"]["coverage"], 3),
                "lo": round(r["test"]["coverage_lo"], 3),
                "hi": round(r["test"]["coverage_hi"], 3),
                "raw": round(r["test_raw"]["coverage"], 3),
                "width": round(r["test"]["mean_width"], 2),
            },
            "context": {  # same test videos, scored once
                "text_only": ci(t["text_only"]),
                "handcrafted_only": ci(t["handcrafted_only"]),
                "always_half_mae": round(t["always_half_mae"], 3),
            },
            "too_close_points": round(final["too_close"]["threshold"] * 100),
            "pair_accuracy": pair_accuracy(final["too_close"]),
            "same_creator": {
                "n_far": final["same_creator_check"]["far_from_train"]["n"],
                "srocc_far": round(final["same_creator_check"]["far_from_train"]["srocc"], 3),
            },
            # The test set was looked at twice: first for F (speech), then for E after speech turned out
            # not to be reproducible on the server (DECISIONS.md, 5 Dec). Both results are reported.
            "test_looks": [
                {"group": "F", "srocc": round(report["F"]["test"]["srocc"], 3)},
                {"group": "E", "srocc": round(report["E"]["test"]["srocc"], 3)},
            ],
            # Phone re-exports of val videos, scored by the app vs the originals (tests/test_robustness.py).
            "robustness": {
                "n": robust["n"],
                "spearman": round(robust["spearman"], 3),
                "mean_shift_points": round(robust["mean_abs_diff"] * 100, 1),
            },
        },
        # The chart compares rows on VALIDATION (that's where choices were made); each row's test score is
        # shown next to it, so the reader sees everything that was really measured.
        "ablation": [
            {
                "group": k,
                "label": ROW_LABELS.get(k, a["label"]),
                **ci(a["val"]),
                "test": ci(report[k]["test"]),
            }
            for k, a in final["ablation"].items()
            if "srocc" in a["val"]
        ],
    }
    write(site)


def placeholder() -> dict:
    """Same shape as the real file. Model metrics are obviously round made-up values; dataset counts are
    the real facts. Everything is labelled "placeholder" on the site while this flag is true."""
    m = {"value": 0.3, "lo": 0.25, "hi": 0.35}
    rows = ["Text only (title + description)", "Hand-made video + audio", "+ text score",
            "+ CLIP (what it looks like)", ROW_LABELS["F"], ROW_LABELS["G"]]  # fmt: skip
    return {
        "placeholder": True,
        "dataset": {
            "labelled_videos": 106192,
            "unlabelled_videos": 6000,
            "videos_downloaded": 4500,
            "per_decile": 450,
            **LINK_TEST,
        },  # fmt: skip
        "model": {
            "inputs": 51,
            "handmade": 18,
            "text_score": 1,
            "clip_components": 32,
            "frames": 8,
            "frames_first3s": 4,
            "hook_seconds": 3.0,
            "frame_times_10s": [0.375, 1.125, 1.875, 2.625, 3.875, 5.625, 7.375, 9.125],
            "leaves": 15,
            "min_per_leaf": 50,
        },  # fmt: skip
        "text_model": {
            "name": "LightGBM on title + description (all labelled videos)",
            "n_test": 15929,
            "srocc": m,
            "baseline_srocc": {"value": 0.2, "lo": 0.15, "hi": 0.25},
        },  # fmt: skip
        "final": {
            "choice": "E",
            "name": "LightGBM: + CLIP (what it looks like)",
            "n": {"train": 3136, "val": 683, "test": 680},
            "srocc": m,
            "plcc": m,
            "mae": {"value": 0.2, "lo": 0.19, "hi": 0.21},
            "range_coverage": {"value": 0.8, "lo": 0.77, "hi": 0.83, "raw": 0.75, "width": 0.7},
            "context": {"text_only": m, "handcrafted_only": m, "always_half_mae": 0.25},
            "too_close_points": 5,
            "pair_accuracy": {
                "target": 0.65,
                "pairs": 1000,
                "below_lowest": 0.5,
                "below_highest": 0.6,
                "at_cutoff": 0.66,
            },
            "same_creator": {"n_far": 300, "srocc_far": 0.3},
            "test_looks": [{"group": "F", "srocc": 0.3}, {"group": "E", "srocc": 0.3}],
            "robustness": {"n": 20, "spearman": 0.9, "mean_shift_points": 1.0},
        },
        "ablation": [
            {
                "group": "BCDEFG"[i],
                "label": label,
                "value": 0.1 + 0.05 * i,
                "lo": 0.05 + 0.05 * i,
                "hi": 0.15 + 0.05 * i,
                "test": m,
            }  # fmt: skip
            for i, label in enumerate(rows)
        ],
    }


def copy_model_card() -> None:
    MODEL_CARD_COPY.write_text(MODEL_CARD.read_text())
    print(f"wrote {MODEL_CARD_COPY.relative_to(ROOT)}")


def write(site: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(site, indent=2) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)} (placeholder: {site['placeholder']})")
    copy_model_card()


if __name__ == "__main__":
    import sys

    if "--model-card" in sys.argv:  # only refresh the card copy (no results needed)
        copy_model_card()
    else:
        write(placeholder()) if "--placeholder" in sys.argv else main()
