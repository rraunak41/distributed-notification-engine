# Distributed notification engine

FastAPI accepts an email request, Redis enforces a shared fixed window and Celery
queues the work. The worker simulates delivery with a delay. No email is sent.

## Run locally

Use Python 3.11+ and a local Redis server on port 6379. Install with
`python -m pip install -r requirements.txt`. Run these in separate terminals.

```sh
celery -A tasks.celery_app worker --loglevel=info --pool=solo
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs and submit this body to POST /v1/notify.

```json
{"user_id":"demo","recipient":"demo@example.com","subject":"Order received","body":"Order 42"}
```

Five requests in a fresh 60-second window should receive 202 and a task ID.
A sixth returns 429 with Retry-After. Change the user ID to see an independent
window. A 202 confirms enqueueing only.

## Design tradeoffs

A Redis Lua script increments and sets expiry atomically. Separating those calls
can strand a counter without an expiry if the API process dies. The script
repairs such counters while preserving the remaining TTL of active windows.
If the limiter is unavailable, the API returns 503 before enqueueing.

RATE_LIMIT_REDIS_URL overrides only the limiter connection. Celery uses local Redis
databases 0 and 1. The fixed window permits bursts at window boundaries. The demo
trusts caller-supplied user IDs. A public service should derive identity from
authenticated requests and make delivery idempotent before enabling real email.

## Test without external services

```sh
python -m pip install "fakeredis[lua]>=2.26"
python -m unittest -v
```

The suite exercises 20 concurrent attempts, user isolation, expiry repair,
window reset and Redis outage handling using an in-memory emulator.
