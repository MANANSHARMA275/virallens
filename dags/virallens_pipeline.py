"""Airflow DAG: the ViralLens data pipeline, end to end.

    ingest ──┐
             ├──> spark_stats ──> dbt_build ──> build_features
    video_meta┘

Why each task is a shell command (BashOperator) running `uv run ...` in the project folder:
Airflow lives in its own virtual environment (.venv-airflow) because its many dependencies
clash with ours. So Airflow never imports our code; it only starts our scripts, which run
in the project's own environment. Airflow's job is the order, the retries and the logs.

Order note: dbt reads the Spark output (mart_decile_domain_stats), so Spark must run before dbt.

Test it once, in the foreground, without a scheduler or web server:
    export AIRFLOW_HOME=$PWD/.airflow
    .venv-airflow/bin/airflow db migrate
    .venv-airflow/bin/airflow dags test virallens_pipeline
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

ROOT = Path(__file__).resolve().parents[1]
UV = "/opt/homebrew/bin/uv"
# `env -u VIRTUAL_ENV`: Airflow's own environment must not leak into uv, or uv might warn or pick the
# wrong environment. uv then uses the project's .venv.
RUN = f"cd {ROOT} && env -u VIRTUAL_ENV {UV} run"

default_args = {
    "owner": "virallens",
    "retries": 2,                         # flaky steps (e.g. a slow disk) get two more tries
    "retry_delay": timedelta(seconds=30),
}

with DAG(
    dag_id="virallens_pipeline",
    description="Raw CSV -> Parquet -> Spark stats -> dbt warehouse -> feature tables",
    start_date=datetime(2026, 12, 1),
    schedule=None,          # run on demand only: the raw data doesn't change by itself
    catchup=False,
    default_args=default_args,
    tags=["virallens"],
) as dag:
    ingest = BashOperator(task_id="ingest", bash_command=f"{RUN} python -m virallens.data.ingest")
    video_meta = BashOperator(task_id="video_meta", bash_command=f"{RUN} python -m virallens.data.video_meta")
    spark_stats = BashOperator(task_id="spark_stats", bash_command=f"{RUN} python spark_jobs/snapugc_stats.py")
    dbt_build = BashOperator(task_id="dbt_build", bash_command=f"{RUN} --directory warehouse dbt build")
    build_features = BashOperator(task_id="build_features",
                                  bash_command=f"{RUN} python -m virallens.features.tabular")

    [ingest, video_meta] >> spark_stats >> dbt_build >> build_features
