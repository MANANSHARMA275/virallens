"""Pydantic models: the exact shape of every request and response of the API.

FastAPI uses them to validate input (bad input -> a clear 422 error, never a crash), to convert
output to JSON, and to write the interactive docs at /docs.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Requests (multipart forms: the video files themselves are separate UploadFile parameters)
# ---------------------------------------------------------------------------
class AnalyzeForm(BaseModel):
    title: str | None = Field(None, max_length=300, description="Optional title, as you'd post it")
    description: str | None = Field(None, max_length=3000, description="Optional description / caption")


class CompareForm(BaseModel):
    title_a: str | None = Field(None, max_length=300)
    description_a: str | None = Field(None, max_length=3000)
    title_b: str | None = Field(None, max_length=300)
    description_b: str | None = Field(None, max_length=3000)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
class Range(BaseModel):
    low: int = Field(ge=0, le=100)
    high: int = Field(ge=0, le=100)
    level: int = Field(80, description="Percent of videos whose true score falls inside a range like this")


class Reason(BaseModel):
    feature: str
    label: str
    value: str | None
    effect_points: float = Field(description="Push on the hook percentile, in points (+ raises, - lowers)")
    direction: Literal["up", "down"]
    text: str


class SimilarVideo(BaseModel):
    """Stats only: never a frame, title, description, link or Id of someone else's video."""

    similarity: float
    hook_score: int = Field(ge=0, le=100)  # that video's real hook score (ECR x 100)
    hook_decile: int = Field(ge=1, le=10)
    duration_s: float
    cuts_first3s: int
    has_audio: int


class VideoStats(BaseModel):
    duration_s: float | None
    has_audio: int
    cuts_first3s: int
    seconds_to_first_cut: float | None
    loudness_db_first3s: float | None
    silence_share_first3s: float | None
    is_vertical: int
    has_title: int
    has_description: int


class ModelInfo(BaseModel):
    name: str
    test_srocc: float
    test_srocc_ci: list[float]
    range_coverage: float


class Tips(BaseModel):
    tips: list[str] = Field(min_length=3, max_length=3)
    source: str = Field(description="'template' or 'llm:<provider>/<model>'")


class AnalyzeResult(BaseModel):
    hook_percentile: int = Field(ge=0, le=100)
    headline: str
    range: Range
    reasons: list[Reason]
    similar: list[SimilarVideo]
    video: VideoStats
    model: ModelInfo
    warnings: list[str] = Field(default_factory=list, description="When the video is unlike the training videos")
    disclaimer: str
    seconds: float
    tips: Tips | None = None


class Comparison(BaseModel):
    winner: Literal["a", "b"] | None
    too_close: bool
    difference_points: int
    range_overlap: float
    threshold_points: float  # differences below this are "too close to call" (measured on val pairs)
    verdict: str
    why: list[str]


class CompareResult(BaseModel):
    a: AnalyzeResult
    b: AnalyzeResult
    comparison: Comparison


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------
JobStatus = Literal["queued", "running", "done", "failed"]


class JobCreated(BaseModel):
    job_id: str
    status: JobStatus = "queued"


class JobResponse(BaseModel):
    job_id: str
    type: Literal["analyze", "compare"]
    status: JobStatus
    created_at: datetime
    finished_at: datetime | None = None
    result: AnalyzeResult | CompareResult | None = None
    error: str | None = None


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    broker: bool
    model_bundle: bool


class ErrorResponse(BaseModel):
    detail: str
