"""The HTTP API.

Run locally (Redis + a worker must also run, see worker.py):
    uv run uvicorn virallens.serving.api:app --reload --port 8000
Interactive docs: http://localhost:8000/docs

    GET  /health          is everything up?
    POST /analyze         one video (+ optional title, description)  -> {"job_id": ...}
    POST /compare         two videos (edit A, edit B)                 -> {"job_id": ...}
    GET  /jobs/{job_id}   status ("queued", "running", "done", "failed") and, when done, the result

The API never runs the model itself: it checks and saves the upload, creates a job row, and hands
the work to the Celery worker. That keeps every request fast.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from virallens.serving import db
from virallens.serving.ratelimit import RateLimiter
from virallens.serving.schemas import AnalyzeForm, CompareForm, ErrorResponse, Health, JobCreated, JobResponse
from virallens.serving.settings import settings
from virallens.serving.uploads import UploadError, accept, cleanup_old

app = FastAPI(
    title="ViralLens API",
    version="1.0.0",
    description="Predicts the hook score of a short video. Research demo, trained on Snapchat Spotlight "
    "videos (SnapUGC); not a guarantee and not per-platform.",
)

# CORS: browsers only let the web page at these origins call this API.
app.add_middleware(
    CORSMiddleware, allow_origins=settings.web_origins, allow_methods=["GET", "POST"], allow_headers=["*"]
)

ERRORS = {
    413: {"model": ErrorResponse},
    415: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
}
limiter = RateLimiter(settings.rate_limit_per_hour)


def _limit(request: Request, cost: int) -> None:
    """Refuse (429) before reading the upload if this IP used its analyses for the hour."""
    ip = request.client.host if request.client else "unknown"
    if not limiter.allow(ip, cost):
        wait = limiter.retry_after(ip)
        raise HTTPException(
            429,
            f"Too many analyses from your network: the limit is {limiter.per_hour} per hour. "
            f"Please try again in about {max(1, wait // 60)} minutes.",
            headers={"Retry-After": str(wait)},
        )
    cleanup_old()  # cheap (one folder listing): removes uploads older than an hour, if any were left


def _accept(video: UploadFile):
    try:
        return accept(video.file, video.filename, video.content_type)
    except UploadError as e:
        raise HTTPException(e.status, e.message) from None


def _broker_ok() -> bool:
    if settings.celery_eager:
        return True
    try:
        from virallens.serving.worker import celery_app

        with celery_app.connection_for_write() as conn:
            conn.ensure_connection(max_retries=1, timeout=2)
        return True
    except Exception:
        return False


@app.get("/health", response_model=Health)
def health() -> Health:
    # Only checks the bundle file exists: models are loaded by the worker, never by the API.
    checks = {
        "database": db.ping(),
        "broker": _broker_ok(),
        "model_bundle": (settings.model_dir / "meta.json").exists(),
    }
    return Health(status="ok" if all(checks.values()) else "degraded", **checks)


@app.post("/analyze", response_model=JobCreated, status_code=202, responses=ERRORS)
def analyze(
    request: Request,
    video: Annotated[UploadFile, File(description=".mp4 or .mov, at most 100 MB, 5-90 s")],
    form: Annotated[AnalyzeForm, Form()],
) -> JobCreated:
    from virallens.serving.worker import analyze_task

    _limit(request, cost=1)
    path = _accept(video)
    job_id = db.create_job("analyze")
    analyze_task.delay(job_id, str(path), _blank(form.title), _blank(form.description))
    return JobCreated(job_id=job_id)


@app.post("/compare", response_model=JobCreated, status_code=202, responses=ERRORS)
def compare(
    request: Request,
    video_a: Annotated[UploadFile, File(description="Edit A")],
    video_b: Annotated[UploadFile, File(description="Edit B")],
    form: Annotated[CompareForm, Form()],
) -> JobCreated:
    from virallens.serving.worker import compare_task

    _limit(request, cost=2)  # a compare runs two analyses
    path_a = _accept(video_a)
    try:
        path_b = _accept(video_b)
    except HTTPException:
        path_a.unlink(missing_ok=True)  # don't leave edit A behind when edit B is rejected
        raise
    job_id = db.create_job("compare")
    compare_task.delay(
        job_id,
        str(path_a),
        str(path_b),
        _blank(form.title_a),
        _blank(form.description_a),
        _blank(form.title_b),
        _blank(form.description_b),
    )
    return JobCreated(job_id=job_id)


@app.get("/jobs/{job_id}", response_model=JobResponse, responses={404: {"model": ErrorResponse}})
def job(job_id: str) -> JobResponse:
    j = db.get_job(job_id)
    if j is None:
        raise HTTPException(404, "No job with this id.")
    return JobResponse(
        job_id=j.id,
        type=j.type,
        status=j.status,
        created_at=j.created_at,
        finished_at=j.finished_at,
        result=j.result,
        error=j.error,
    )


def _blank(text: str | None) -> str | None:
    """Treat an empty or whitespace-only form field as 'not given'."""
    return text if text and text.strip() else None
