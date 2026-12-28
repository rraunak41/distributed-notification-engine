"""Fixed-window admission control shared by all API processes."""
import os

import redis.asyncio as aioredis
from fastapi import HTTPException, status
from redis.exceptions import RedisError

redis_client = aioredis.from_url(
    os.getenv("RATE_LIMIT_REDIS_URL", "redis://localhost:6379/0"),
    decode_responses=True, socket_connect_timeout=2, socket_timeout=2,
)

# Run counter creation and expiry in one Redis operation. Repair counters
# left without an expiry by an interrupted request from older deployments.
WINDOW = """
local count = redis.call('INCR', KEYS[1])
local ttl = redis.call('TTL', KEYS[1])
if ttl < 0 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
    ttl = tonumber(ARGV[1])
end
return {count, ttl}
"""


async def check_rate_limit(user_id: str, limit: int = 10, window_seconds: int = 60):
    if limit < 1 or window_seconds < 1:
        raise ValueError("Limit and window must be positive.")
    try:
        count, ttl = await redis_client.eval(WINDOW, 1, f"rate:{user_id}", window_seconds)
    except RedisError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Rate limiter temporarily unavailable.",
            headers={"Retry-After": "5"},
        ) from error

    if count > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit of {limit} requests per {window_seconds}s exceeded.",
            headers={"Retry-After": str(max(1, ttl))},
        )
