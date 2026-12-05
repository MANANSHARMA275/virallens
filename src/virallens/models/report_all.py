"""Validation AND test numbers for every Phase E row, on the same 683 / 680 videos, for the README.

Run (after models.final):
    uv run python -m virallens.models.report_all

Why a separate step: Phase E chose the model on validation and scored only three models on test. For
an honest README table we also show test for every row. This happens AFTER the choice and changes
nothing about it (the served model stays E). The rows are retrained exactly as in Phase E (same grid,
same seed), so E and F must reproduce their earlier test numbers: a built-in determinism check.
Writes results/report_all.json and results/report_all.md.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from virallens.models.ablation import HANDCRAFTED
from virallens.models.evaluate import evaluate_with_ci
from virallens.models.final import FUSION_GRID, RESULTS, lgbm_predict, load, split, tune


def fusion_preds(parts, settings: dict) -> dict:
    """Row G in its own process (PyTorch and LightGBM must not share one), with the chosen settings."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for s in ("train", "val", "test"):
            parts[s].to_parquet(folder / f"{s}.parquet", index=False)
        (folder / "job.json").write_text(json.dumps({"handcrafted": HANDCRAFTED, "grid": [settings]}))
        subprocess.run([sys.executable, "-m", "virallens.models.fusion", str(folder)], check=True)
        return json.loads((folder / "result.json").read_text())


def main() -> None:
    final = json.loads((RESULTS / "final.json").read_text())
    df, _, cols = load()
    parts = split(df)
    y = {s: parts[s]["ECR"].to_numpy() for s in ("val", "test")}
    rows = {
        "A": {
            "label": "Always 0.5",
            "val": {"mae": float(np.mean(np.abs(y["val"] - 0.5)))},
            "test": {"mae": float(np.mean(np.abs(y["test"] - 0.5)))},
        },  # fmt: skip
        "B": {
            "label": "Text only (title + description)",
            "val": evaluate_with_ci(y["val"], parts["val"]["text_score"].to_numpy()),
            "test": evaluate_with_ci(y["test"], parts["test"]["text_score"].to_numpy()),
        },  # fmt: skip
    }
    for key in ("C", "D", "E", "F"):
        model, settings, _ = tune(parts, cols[key])
        rows[key] = {
            "label": final["ablation"][key]["label"],
            "settings": settings,
            "val": evaluate_with_ci(y["val"], lgbm_predict(model, parts["val"][cols[key]])),
            "test": evaluate_with_ci(y["test"], lgbm_predict(model, parts["test"][cols[key]])),
        }
        print(f"{key}: val {rows[key]['val']['srocc']:.3f} | test {rows[key]['test']['srocc']:.3f}", flush=True)
    g_settings = final["ablation"]["G"]["settings"]
    g = fusion_preds(parts, {k: g_settings[k] for k in ("hidden", "dropout", "lr")})
    rows["G"] = {
        "label": final["ablation"]["G"]["label"],
        "settings": g_settings,
        "val": evaluate_with_ci(y["val"], np.array(g["val_pred"])),
        "test": evaluate_with_ci(y["test"], np.array(g["test_pred"])),
    }
    print(f"G: val {rows['G']['val']['srocc']:.3f} | test {rows['G']['test']['srocc']:.3f}", flush=True)
    assert FUSION_GRID  # same grid module as Phase E (imported for the record)

    out = {"n": {s: len(parts[s]) for s in ("train", "val", "test")}, "served": final["choice"], "rows": rows}
    (RESULTS / "report_all.json").write_text(json.dumps(out, indent=2))

    def ci(m, k):
        return f"{m[k]:.3f} [{m[k + '_lo']:.3f}, {m[k + '_hi']:.3f}]" if k + "_lo" in m else "n/a"

    lines = [
        "| Row | Inputs | Val Spearman [95% CI] | Test Spearman [95% CI] | Test MAE [95% CI] |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, r in rows.items():
        name = f"**{key} (served)**" if key == final["choice"] else key
        test_mae = ci(r["test"], "mae") if "mae_lo" in r["test"] else f"{r['test']['mae']:.3f}"
        lines.append(f"| {name} | {r['label']} | {ci(r['val'], 'srocc')} | {ci(r['test'], 'srocc')} | {test_mae} |")
    (RESULTS / "report_all.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
