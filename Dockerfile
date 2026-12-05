# One image for the API and the Celery worker (same code, different start command).
# Models are NOT inside the image: docker-compose mounts ./models at /models.
FROM python:3.12-slim

# curl: health checks and the ffmpeg download; xz-utils: to unpack it.
# libgomp1: OpenMP for LightGBM. libxcb1, libgl1, libglib2.0-0t64: needed to import OpenCV (cv2, used by
# PySceneDetect). Debian's ffmpeg package used to install all four as side effects; without it, LightGBM
# and OpenCV fail to load (found 5 Dec when the image switched to a static ffmpeg).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates xz-utils \
       libgomp1 libxcb1 libgl1 libglib2.0-0t64 \
    && rm -rf /var/lib/apt/lists/*

# ffmpeg 9.1, the SAME version that computed the training features on the Mac. Debian's ffmpeg 7.1 scales
# frames slightly differently (parity test: brightness off by 0.008). A static build from BtbN/FFmpeg-Builds,
# pinned to one dated release and checked against that release's checksums.sha256: if the download fails
# or the checksum doesn't match, the build FAILS (set -e). No fallback to Debian's ffmpeg.
# BtbN deletes old releases after a few weeks: if the URL 404s, pick a newer dated release with a 9.1
# build and copy its two checksums from its checksums.sha256 file (see DECISIONS.md).
ARG FFMPEG_RELEASE=autobuild-2026-12-05-12-43
ARG FFMPEG_BUILD=ffmpeg-n9.1-10-g918444b930
ARG FFMPEG_SHA256_ARM64=ca22b6e80690a5c53d9f9df159866b304c2b85f65c15acb0f3be3369d429f35c
ARG FFMPEG_SHA256_AMD64=877a8785ad4c4333dec7dcbbeb3139575f5a1fedcaaed2fbfee6d3b1e5d6a010
# TARGETARCH is set by Docker: arm64 (t4g server, Apple Silicon) or amd64 (x86 server).
ARG TARGETARCH
RUN set -eu; \
    case "$TARGETARCH" in \
      arm64) platform=linuxarm64; sha="$FFMPEG_SHA256_ARM64" ;; \
      amd64) platform=linux64;    sha="$FFMPEG_SHA256_AMD64" ;; \
      *) echo "no pinned ffmpeg for architecture '$TARGETARCH'" >&2; exit 1 ;; \
    esac; \
    file="$FFMPEG_BUILD-$platform-gpl-9.1.tar.xz"; \
    curl -fsSL --retry 3 -o /tmp/ffmpeg.tar.xz \
      "https://github.com/BtbN/FFmpeg-Builds/releases/download/$FFMPEG_RELEASE/$file"; \
    echo "$sha  /tmp/ffmpeg.tar.xz" | sha256sum -c -; \
    tar -xJf /tmp/ffmpeg.tar.xz -C /tmp; \
    install -m 0755 /tmp/${file%.tar.xz}/bin/ffmpeg /tmp/${file%.tar.xz}/bin/ffprobe /usr/local/bin/; \
    rm -rf /tmp/ffmpeg.tar.xz /tmp/${file%.tar.xz}; \
    ffmpeg -version | head -1 | grep -q "version n9.1"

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
#    The download cache lives in a BuildKit cache mount, not in the image (it was 1.7 GB of the image), and
#    later builds reuse it instead of downloading everything again.
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups --no-install-project

# 2) Our code.
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-default-groups

# Fail the BUILD (not the first upload) if a system library a compiled package needs is missing.
RUN python -c "import cv2, scenedetect, lightgbm, torch, librosa, sentence_transformers; \
import virallens.serving.pipeline, virallens.serving.worker, virallens.serving.api"

# Run as a normal user, not root.
RUN useradd --create-home app && mkdir -p /uploads && chown app /uploads
USER app

EXPOSE 8000
CMD ["uvicorn", "virallens.serving.api:app", "--host", "0.0.0.0", "--port", "8000"]
