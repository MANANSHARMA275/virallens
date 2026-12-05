"""Export the real numbers the website shows into web/src/data/site.json.

Run (after Phase E has written results/final.json and results/ablation.json):
    uv run python -m virallens.serving.web_data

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

# The 200-link test (20 random links per ECR decile, 3 Dec 2026). Measured once; the per-link log
# wasn't kept, so the numbers are copied from docs/DATA_CARD.md, section "Dead Snapchat links are biased".
LINK_TEST = {
    "links_tested": 200,
    "dead_share": 0.675,
    "dead_by_decile": [0.60, 0.65, 0.60, 0.55, 0.70, 0.45, 0.75, 0.80, 0.75, 0.90],
    "alive_mean_ecr": 0.422,
    "dead_mean_ecr": 0.535,
}

LABELS = {
    "text": "Text (title + description)",
    "handcrafted": "Hand-made video + audio",
    "clip": "CLIP (what it looks like)",
    "speech": "Speech (Whisper)",
    "video": "Video only (hand-made + CLIP)",
    "no_speech": "Everything but speech",
    "all": "Everything",
}


def ci(d: dict, metric: str = "srocc") -> dict:
    return {"value": round(d[metric], 3), "lo": round(d[f"{metric}_lo"], 3), "hi": round(d[f"{metric}_hi"], 3)}


def main() -> None:
    train = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id"])
    val = pd.read_parquet(ROOT / "data" / "parquet" / "val.parquet", columns=["Id"])
    hand = pd.read_parquet(ROOT / "data" / "features" / "handcrafted.parquet", columns=["Id"])
    lgbm = json.loads((RESULTS / "lgbm_best.json").read_text())
    base = json.loads((RESULTS / "baselines.json").read_text())
    abl = json.loads((RESULTS / "ablation.json").read_text())
    final = json.loads((RESULTS / "final.json").read_text())
    choice = final["choice"]
    fm = final["metrics"][choice]

    site = {
        "dataset": {
            "labelled_videos": len(train),
            "unlabelled_videos": len(val),
            "videos_downloaded": len(hand),
            "per_decile": len(hand) // 10,
            **LINK_TEST,
        },
        "text_model": {
            "name": "LightGBM on text + simple features",
            "n_test": 15930,
            "srocc": ci(lgbm["test"]),
            "baseline_srocc": ci(base["mean_by_title"]["test"]),
        },
        "final": {
            "name": f"LightGBM ({final['group']})" if choice == "lgbm" else choice,
            "n": final["n_videos"],
            "srocc": {
                "value": round(fm["test_srocc"], 3),
                "lo": round(fm["test_srocc_lo"], 3),
                "hi": round(fm["test_srocc_hi"], 3),
            },
            "plcc": {
                "value": round(fm["test_plcc"], 3),
                "lo": round(fm["test_plcc_lo"], 3),
                "hi": round(fm["test_plcc_hi"], 3),
            },
            "mae": {
                "value": round(fm["test_mae"], 3),
                "lo": round(fm["test_mae_lo"], 3),
                "hi": round(fm["test_mae_hi"], 3),
            },
            "range_coverage": {
                "value": round(final["range_test"]["coverage"], 3),
                "lo": round(final["range_test"]["coverage_lo"], 3),
                "hi": round(final["range_test"]["coverage_hi"], 3),
                "raw": round(final["range_test_raw"]["coverage"], 3),
                "width": round(final["range_test"]["mean_width"], 2),
            },
            "compared": {
                k: {
                    "val_srocc": round(v["val_srocc"], 3),
                    "test_srocc": round(v["test_srocc"], 3),
                    "lo": round(v["test_srocc_lo"], 3),
                    "hi": round(v["test_srocc_hi"], 3),
                }
                for k, v in final["metrics"].items()
            },
        },
        "ablation": [
            {
                "group": g,
                "label": LABELS.get(g, g),
                "n_features": r["n_features"],
                "val_srocc": round(r["val"]["srocc"], 3),
                **ci(r["test"]),
            }
            for g, r in abl.items()
        ],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(site, indent=2) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
