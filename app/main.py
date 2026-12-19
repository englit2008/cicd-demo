"""Small FastAPI service used to demonstrate a production-style CI/CD pipeline."""

import os
from typing import Annotated

import redis
from fastapi import Depends, FastAPI, HTTPException

APP_VERSION = os.getenv("APP_VERSION", "dev")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

app = FastAPI(title="cicd-demo", version=APP_VERSION)

_client: redis.Redis | None = None


def get_redis() -> redis.Redis:
    """Return a shared Redis client (created lazily)."""
    global _client
    if _client is None:
        _client = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=2)
    return _client


RedisDep = Annotated[redis.Redis, Depends(get_redis)]


@app.get("/")
def root(r: RedisDep) -> dict:
    visits = r.incr("visits")
    return {"message": "Hello from the CI/CD demo!", "version": APP_VERSION, "visits": visits}


@app.get("/health/live")
def liveness() -> dict:
    """Liveness: the process is up. No dependency checks."""
    return {"status": "alive"}


@app.get("/health/ready")
def readiness(r: RedisDep) -> dict:
    """Readiness: the service can reach its dependencies."""
    try:
        r.ping()
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail="redis unavailable") from exc
    return {"status": "ready", "version": APP_VERSION}
