# 19. The backend: FastAPI, Celery, Redis and Postgres

Analysing one video takes seconds (decoding, CLIP, MiniLM, the model). A web request should answer in
milliseconds. So the backend is split in two:

```
browser ──POST /analyze──▶ API (FastAPI) ──message──▶ Redis (queue) ──▶ Worker (Celery) ──▶ Postgres (jobs table)
   ▲                         │ saves upload, creates job row                 runs the model          ▲
   └──── GET /jobs/{id} ─────┴──────────────────── reads the job row ────────────────────────────────┘
```

## The pieces

- **FastAPI** (`serving/api.py`): the web server. It checks the upload, saves it, writes a `queued` row
  in the jobs table, sends a message to the queue and immediately answers `{"job_id": ...}` (HTTP 202,
  "accepted, not finished"). It never runs the model itself.
- **Pydantic** (`serving/schemas.py`): classes that describe every request and response. FastAPI uses
  them to reject bad input with a clear 422 error, to turn results into JSON, and to write the docs at
  `/docs`. If the worker ever produced a result with the wrong shape, Pydantic would catch it.
- **Redis**: a fast in-memory store, used here as the **message broker**: the queue of jobs waiting.
- **Celery** (`serving/worker.py`): the worker process. It takes a job from Redis, runs
  `analyze_video`, writes `done` + the result (or `failed` + a plain error) to Postgres, and deletes the
  uploaded file whatever happened (`finally:`).
- **Postgres** (`serving/db.py`): the jobs table (id, type, status, created_at, finished_at, result JSON,
  error). SQLAlchemy hides the database type, so tests use a SQLite file with the same code.

## Important details

- **Models load once per worker**, at start (`worker_process_init` → `warm_up()`), not per video. Loading
  CLIP and MiniLM takes seconds; doing it per request would double every wait.
- **`concurrency 1`**: one video at a time. The models need about 1.5 GB of memory and the Mac has 8 GB.
- **`acks_late`**: a job is removed from the queue only after it finished, so a crashed worker doesn't
  lose it.
- **Validation before queueing** (`serving/uploads.py`), cheapest checks first: file extension and type →
  size (counted while saving, stopping as soon as it passes 100 MB, so a huge file is never fully stored) →
  `ffprobe` duration (5 to 90 s). Each failure has its own HTTP status: 415 wrong type, 413 too big,
  422 unreadable or wrong length. A rejected file is deleted at once.
- **The user's filename never touches the disk**: uploads are saved under a random name (no path tricks).
- **Errors**: the worker log keeps the full traceback; the user sees a plain sentence. Internal details
  can leak information and confuse people.
- **CORS**: browsers block a page on one address (the website, port 3000) from calling another (the API,
  port 8000) unless the API says that origin is allowed (`WEB_ORIGINS`).

## Testing it without Redis

Celery's **eager mode** (`CELERY_EAGER=1`) runs the task inline inside the API call. Together with
FastAPI's `TestClient` (which calls the app without a real server) and a fake `analyze_video`, the tests
check the whole flow (upload → job → result → file deleted) in about a second. A separate slow test checks
the real model.

## Questions you should be able to answer

1. Why does `POST /analyze` return a job id instead of the result?
2. What would go wrong if every request loaded the models itself?
3. Why is the size limit checked while saving the file, not after?
