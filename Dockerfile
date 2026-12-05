# One image for the API and the Celery worker (same code, different start command).
# Models are NOT inside the image: docker-compose mounts ./models at /models.
FROM python:3.12-slim

# ffmpeg/ffprobe decode videos; curl is only for health checks.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    VIRALLENS_MODEL_DIR=/models/serving \
    HF_HOME=/models/hf-cache \
    UPLOAD_DIR=/uploads

WORKDIR /app

# 1) Dependencies only (cached until pyproject/uv.lock change). --no-default-groups: only the
#    serving dependencies, none of the research tools (Spark, dbt, MLflow, Streamlit, ...).
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-default-groups --no-install-project

# 2) Our code.
COPY src ./src
RUN uv sync --frozen --no-default-groups

# Run as a normal user, not root.
RUN useradd --create-home app && mkdir -p /uploads && chown app /uploads
USER app

EXPOSE 8000
CMD ["uvicorn", "virallens.serving.api:app", "--host", "0.0.0.0", "--port", "8000"]
