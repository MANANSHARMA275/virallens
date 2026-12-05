"""Record experiments in two places: MLflow (for us) and results/experiments.md (the project's story).

from virallens.models.tracking import log_experiment
log_experiment(name="baseline_0.5", model="constant", feature_group="none",
               val=val_scores, test=test_scores_or_None, takeaway="...", params={...})
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import numpy as np

# Keep everything local: no usage telemetry, no hints printed on import.
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
os.environ.setdefault("DO_NOT_TRACK", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow  # noqa: E402

from virallens.models.evaluate import fmt  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
MLRUNS = ROOT / "mlruns"
EXPERIMENTS_MD = ROOT / "results" / "experiments.md"
HEADER = (
    "# Experiment log\n\n"
    "Every experiment, in order. Models are chosen on **validation** SROCC; test SROCC is filled in\n"
    "only for final models (with a 95% bootstrap interval).\n\n"
    "| Date | Name | Model | Feature group | Val SROCC | Test SROCC [95% CI] | Takeaway |\n"
    "| --- | --- | --- | --- | --- | --- | --- |\n"
)


def setup(experiment: str = "virallens") -> None:
    """Local MLflow: a SQLite file for run data and a folder for saved files, both inside mlruns/.

    (MLflow 3 no longer accepts a plain folder as its store, so we use a small SQLite database.
    It is still just a local file: no server.)  Browse with:
        uv run mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db
    """
    MLRUNS.mkdir(exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{MLRUNS / 'mlflow.db'}")
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=(MLRUNS / "artifacts").as_uri())
    mlflow.set_experiment(experiment)


def log_experiment(
    name: str,
    model: str,
    feature_group: str,
    val: dict,
    test: dict | None = None,
    takeaway: str = "",
    params: dict | None = None,
    experiment: str = "virallens",
) -> str:
    """Log one run to MLflow and append one row to results/experiments.md. Returns the MLflow run id."""
    setup(experiment)
    with mlflow.start_run(run_name=name) as run:
        mlflow.set_tags({"model": model, "feature_group": feature_group})
        if params:
            mlflow.log_params(params)
        for split, scores in (("val", val), ("test", test or {})):
            for k, v in scores.items():
                if v is not None and not np.isnan(v):
                    mlflow.log_metric(f"{split}_{k}", float(v))
        run_id = run.info.run_id

    EXPERIMENTS_MD.parent.mkdir(parents=True, exist_ok=True)
    if not EXPERIMENTS_MD.exists():
        EXPERIMENTS_MD.write_text(HEADER)
    test_txt = fmt(test) if test else "-"
    # "|" separates columns in a Markdown table, so it can't appear inside a cell.
    name, takeaway = name.replace("|", " / "), takeaway.replace("|", "/")
    with open(EXPERIMENTS_MD, "a") as f:
        f.write(
            f"| {date.today().isoformat()} | {name} | {model} | {feature_group} | "
            f"{fmt(val)} | {test_txt} | {takeaway} |\n"
        )
    return run_id
