"""Celery worker: runs the slow work (feature extraction + model) outside the web server.

Start it (Redis must be running):
    uv run celery -A virallens.serving.worker worker --concurrency 1 --loglevel info

Why a queue: analysing a video takes seconds to a minute. If the API did it inside the request, one
slow video would block other users and browsers would time out. Instead the API saves the upload,
writes a "queued" job row, and puts a message in Redis; this worker picks it up, does the work, and
writes the result to Postgres. The browser polls GET /jobs/{id}.

Models load once per worker process (worker_process_init -> warm_up), not once per video.
concurrency 1: one video at a time, because the models need ~1.5 GB and the Mac has 8 GB.
"""

from __future__ import annotations

import logging
from pathlib import Path

from celery import Celery
from celery.signals import worker_process_init

from virallens.serving import db
from virallens.serving.settings import settings

log = logging.getLogger(__name__)

celery_app = Celery("virallens", broker=settings.redis_url)
celery_app.conf.update(
    task_always_eager=settings.celery_eager,  # tests: run the task inline, no Redis needed
    task_serializer="json",
    accept_content=["json"],
    task_acks_late=True,  # a task is removed from the queue only after it finished
    worker_prefetch_multiplier=1,  # take one job at a time (they're slow and memory-heavy)
    task_ignore_result=True,  # results go to Postgres ourselves, not to Celery's result store
    broker_connection_retry_on_startup=True,
)

USER_ERROR = "We couldn't analyse this video. Please try another .mp4 or .mov file."


@worker_process_init.connect
def _load_models(**_):
    try:
        from virallens.serving.pipeline import warm_up
        from virallens.serving.uploads import cleanup_old

        n = cleanup_old()  # leftovers from before a restart
        warm_up()
        log.info("models loaded (old uploads removed: %d)", n)
    except Exception:  # never stop the worker: the first job will try again and report a clear error
        log.exception("model warm-up failed")


def _delete(*paths: str) -> None:
    """Uploaded files are deleted after processing, whatever happened (product rule)."""
    for p in paths:
        Path(p).unlink(missing_ok=True)


def _run(job_id: str, work, *paths: str) -> None:
    db.update_job(job_id, status="running")
    try:
        db.update_job(job_id, status="done", result=work())
    except Exception:
        log.exception("job %s failed", job_id)  # full details in the worker log, a plain message for the user
        db.update_job(job_id, status="failed", error=USER_ERROR)
    finally:
        _delete(*paths)


def add_tips(result: dict) -> dict:
    """Three tips from the LLM (or the rule-based template when no LLM passes the checks)."""
    from virallens.serving.explain import make_tips

    t = make_tips(result)
    result["tips"] = {"tips": t["tips"], "source": t["source"]}
    return result


@celery_app.task(name="analyze")
def analyze_task(job_id: str, path: str, title: str | None = None, description: str | None = None) -> None:
    from virallens.serving.pipeline import analyze_video, public

    _run(job_id, lambda: public(add_tips(analyze_video(path, title, description))), path)


@celery_app.task(name="compare")
def compare_task(
    job_id: str,
    path_a: str,
    path_b: str,
    title_a: str | None = None,
    description_a: str | None = None,
    title_b: str | None = None,
    description_b: str | None = None,
) -> None:
    from virallens.serving.pipeline import analyze_video, compare_results, public

    def work():
        a = analyze_video(path_a, title_a, description_a)
        b = analyze_video(path_b, title_b, description_b)
        return {"a": public(a), "b": public(b), "comparison": compare_results(a, b)}

    _run(job_id, work, path_a, path_b)
