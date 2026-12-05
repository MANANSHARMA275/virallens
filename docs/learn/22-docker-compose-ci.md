# 22. Docker, Compose and CI

## Docker in one paragraph

A **Docker image** is a frozen, portable copy of everything a program needs: an operating system layer,
Python or Node, the libraries, our code. A **container** is a running copy of an image. "Works on my
machine" problems disappear because every machine runs the same image.

## Our images

| Image | Built from | Runs |
| --- | --- | --- |
| `virallens-backend` | `Dockerfile` (Python 3.12 slim + ffmpeg + the core dependencies) | the API **and** the worker (same code, different start command) |
| `web` | `web/Dockerfile` (Node 22: build, then a small standalone server) | the website |

Choices worth knowing:
- **Layer caching**: dependencies are installed *before* our code is copied, so changing a `.py` file
  doesn't reinstall PyTorch.
- **Lean image**: `uv sync --no-default-groups` installs only the core dependencies, not Spark, dbt, MLflow
  or Streamlit. On Linux PyTorch comes from the CPU-only index (no 2 GB of GPU libraries).
- **Models are mounted, not baked in**: `./models` is a *volume*. A new model = copy files and restart, no
  rebuild; and the image stays small and contains no trained weights.
- **Not root**: the containers run as a normal user.
- **`.dockerignore`** keeps data, secrets (`.env`) and the virtual environment out of the build.

## docker-compose.yml: the whole app with one command

`docker compose up --build` starts six services: `postgres`, `redis`, `api`, `worker`, `web` (and optionally
`ollama`). Compose gives them a private network where they find each other by name (`postgres:5432`).

- **Health checks**: each service has a test (`pg_isready`, `redis-cli ping`, `curl /health`, a Celery
  ping). `depends_on: condition: service_healthy` means the API starts only after the database answers.
- **Restart policy** `unless-stopped`: a crashed container comes back by itself.
- **Volumes**: `pgdata` keeps the jobs table across restarts; `uploads` is shared by the API (writes) and
  the worker (reads, then deletes).
- **Settings** come from `.env` (copied from `.env.example`). Secrets never go in the image or in git.

## CI: GitHub Actions (`.github/workflows/ci.yml`)

On every push GitHub starts fresh Linux machines and runs:
- **Python**: `ruff check` (lint: bugs and style), `ruff format --check` (consistent formatting) and the
  fast tests (`pytest -m "not slow"`). Slow tests need the real videos and models, which are not in git.
- **Website**: ESLint, the TypeScript type check (`tsc --noEmit`) and a production build.

A green badge in the README means a stranger can clone the repo and these checks pass.

## Questions you should be able to answer

1. Why copy `pyproject.toml` and install dependencies before copying the code?
2. Why are the models a mounted volume instead of part of the image?
3. What does `condition: service_healthy` protect against?
