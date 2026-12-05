"""The jobs table: one row per analyze or compare request.

    id | type (analyze/compare) | status (queued/running/done/failed) | created_at | finished_at | result (JSON) | error

Postgres in Docker; SQLite locally and in tests (same code: SQLAlchemy hides the difference).
The API creates the row; the worker fills in status, result or error.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from functools import lru_cache

from sqlalchemy import JSON, DateTime, String, Text, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from virallens.serving.settings import settings


class Base(DeclarativeBase):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    type: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


@lru_cache(maxsize=None)
def _session_factory(url: str):
    # pool_pre_ping: test each pooled connection before use, so a restarted Postgres doesn't break us.
    engine = create_engine(url, pool_pre_ping=True)
    Base.metadata.create_all(engine)  # creates the table the first time; does nothing afterwards
    return sessionmaker(engine, expire_on_commit=False)


def session():
    return _session_factory(settings.database_url)()


def create_job(job_type: str) -> str:
    with session() as s:
        job = Job(type=job_type)
        s.add(job)
        s.commit()
        return job.id


def get_job(job_id: str) -> Job | None:
    with session() as s:
        return s.get(Job, job_id)


def update_job(job_id: str, **fields) -> None:
    with session() as s:
        job = s.get(Job, job_id)
        if job is None:
            return
        for k, v in fields.items():
            setattr(job, k, v)
        if fields.get("status") in ("done", "failed"):
            job.finished_at = now()
        s.commit()


def ping() -> bool:
    try:
        with session() as s:
            s.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
