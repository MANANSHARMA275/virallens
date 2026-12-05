"""G4: generate tips for 10 test videos so they can be scored by hand (results/llm_eval.md).

Run (needs the model bundle, and Ollama running for LLM tips):
    uv run python -m virallens.serving.llm_eval

For each of 10 test-split videos (2 from each fifth of the hook scale, so weak and strong hooks both
appear): run the real pipeline, ask the configured LLM for tips, and also make the template tips.
Saves results/llm_eval_raw.json: the LLM's input JSON (numbers and plain-word reasons only, no titles),
both sets of tips, whether the LLM passed validation + the number check, and how long it took.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

from virallens.serving import explain
from virallens.serving.pipeline import analyze_video

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "llm_eval_raw.json"


def pick_videos(n_per_band: int = 2) -> pd.DataFrame:
    m = pd.read_parquet(ROOT / "data" / "features" / "subset_matrix.parquet", columns=["Id", "split", "ECR"])
    test = m[m["split"] == "test"].sort_values("Id")
    test["band"] = pd.cut(test["ECR"], [0, 0.2, 0.4, 0.6, 0.8, 1.0], include_lowest=True, labels=False)
    return test.groupby("band").head(n_per_band).reset_index(drop=True)


def main() -> None:
    text = pd.read_parquet(ROOT / "data" / "parquet" / "train.parquet", columns=["Id", "Title", "Description"])
    text = text.set_index("Id")
    rows = []
    for i, v in pick_videos().iterrows():
        t = text.loc[v["Id"]]
        title = None if pd.isna(t["Title"]) else str(t["Title"])
        desc = None if pd.isna(t["Description"]) else str(t["Description"])
        result = analyze_video(ROOT / "data" / "videos" / f"{v['Id']}.mp4", title, desc)
        inp = explain.build_input(result)
        start = time.time()
        llm = explain.make_tips(result)  # falls back to the template if the LLM fails a check
        seconds = time.time() - start
        rows.append(
            {
                "example": i + 1,
                "true_ecr_percentile": round(float(v["ECR"]) * 100),  # for context when scoring
                "input": inp,
                "tips": llm["tips"],
                "source": llm["source"],
                "used_llm": llm["source"].startswith("llm:"),
                "seconds": round(seconds, 1),
                "llm_rejected": llm.get("llm_rejected"),
                "rejected_tips": llm.get("rejected_tips"),
                "template_tips": explain.template_tips(inp),
            }
        )
        print(
            f"{i + 1:2d}: percentile {result['hook_percentile']:3d} (true {rows[-1]['true_ecr_percentile']:3d}) "
            f"| {llm['source']} | {seconds:.1f} s",
            flush=True,
        )
    OUT.write_text(json.dumps(rows, indent=2))
    print(f"LLM answers accepted: {sum(r['used_llm'] for r in rows)}/{len(rows)} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
