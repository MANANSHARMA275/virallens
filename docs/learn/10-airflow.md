# 10 — Airflow: running the pipeline in order

## 1. What we did
We installed Apache Airflow 3.4.0 in its own virtual environment (`.venv-airflow`, not committed) and wrote
`dags/virallens_pipeline.py`, a DAG with 5 tasks: `ingest` and `video_meta` (in parallel), then `spark_stats`,
then `dbt_build`, then `build_features`, each with 2 retries. We tested it once with `airflow dags test`:
all 5 tasks succeeded on the first try, in 260.6 s, and nothing was left running afterwards.

## 2. Why we did it
Our pipeline is several scripts that must run in the right order; running them by hand invites mistakes
(forgetting dbt after a Spark change). An orchestrator writes the order down as code, retries flaky steps,
keeps logs, and could run on a schedule.

## 3. How it works
1. **Its own environment.** Airflow has hundreds of pinned dependencies that clash with ours, so it lives in
   `.venv-airflow`. It was installed with the **constraints file** for Airflow 3.4.0 and Python 3.12: a list of exact
   versions the Airflow team tested together.
2. **Tasks are shell commands.** Each task is a `BashOperator` running
   `cd <project> && env -u VIRTUAL_ENV uv run python -m ...`. Airflow never imports our code; it only starts our
   scripts, which run in the project's environment. `env -u VIRTUAL_ENV` stops Airflow's environment from leaking into uv.
3. **The order** is written with `>>`: `[ingest, video_meta] >> spark_stats >> dbt_build >> build_features`.
   We changed the planned order (ingest -> dbt -> Spark) because dbt now reads the Spark output; see DECISIONS.md.
4. **Settings**: `retries=2` with a 30-second wait; `schedule=None` (run on demand: the raw data doesn't change by itself);
   `catchup=False` (don't run for past dates).
5. **Testing**: `AIRFLOW_HOME=.airflow` keeps Airflow's database and logs inside the project (ignored by git);
   `airflow db migrate` creates the small SQLite database; `airflow dags test virallens_pipeline` runs every task once
   in the foreground, without starting a scheduler or web server.

| Task | Time in the test run |
| --- | --- |
| ingest + video_meta (parallel) | about 3 min (ffprobe on 4,500 videos dominates) |
| spark_stats | 53 s (about 57 s with start-up) |
| dbt_build | 10 s |
| build_features | 2 s |
| **whole DAG** | **260.6 s, all success** |

## 4. New concepts
- **Orchestrator**: a tool that runs steps in order, retries failures and keeps logs. Example: Airflow.
- **DAG (directed acyclic graph)**: tasks plus arrows for "must run before", with no loops. Example: Spark -> dbt.
- **Task / operator**: one step / the kind of step. Example: a `BashOperator` that runs a shell command.
- **Retries**: automatic re-runs after a failure. Example: `retries=2`.
- **Constraints file**: exact dependency versions tested together. Example: `constraints-3.12.txt` for Airflow 3.4.0.
- **Virtual environment**: an isolated set of Python packages. Example: `.venv` for the project, `.venv-airflow` for Airflow.
- **Scheduler / web server**: the long-running parts of Airflow that trigger runs and show a UI. Not started here.
- **`dags test`**: run a DAG once, locally, in the foreground, to check it works.

## 5. What could go wrong, and how it's handled
| Problem | How it's handled |
| --- | --- |
| Airflow's packages break ours | Separate virtual environment, installed with the official constraints. |
| Wrong environment used inside a task | `env -u VIRTUAL_ENV` + `uv run` from the project folder. |
| A step fails once (busy disk, slow start) | `retries=2`, 30 s apart. |
| dbt runs before Spark and uses stale numbers | Order: Spark before dbt. |
| Airflow left running in the background | Only `dags test` was used (no scheduler/web server); checked afterwards: no Airflow processes. |
| Airflow files in git | `.venv-airflow/` and `.airflow/` are in `.gitignore`. |

## 6. Interview questions
1. **What is a DAG and why "acyclic"?** A set of tasks with "runs before" arrows; with a loop, no task in the loop could ever start first.
2. **Why install Airflow in its own environment?** Its many pinned dependencies would conflict with the project's (pandas, numpy, etc.).
3. **Why are the tasks shell commands instead of Python functions?** So Airflow doesn't import our code or its libraries; each step runs exactly as it does by hand, in the project's environment.
4. **What do retries protect against, and what don't they?** Temporary failures (a busy resource); not real bugs, which fail again and must be fixed.
5. **Why did you change the task order from the plan?** dbt reads the Spark output, so Spark has to run first, or dbt would build from the previous run's numbers.
