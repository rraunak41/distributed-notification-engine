import redis.asyncio as aioredis
from fastapi import HTTPException, status

redis_client = aioredis.from_url("redis://localhost:6379/0", decode_responses=True)

async def check_rate_limit(user_id: str, limit: int = 10, window_seconds: int = 60):
    key = f"rate:{user_id}"
    current_requests = await redis_client.incr(key)
    
    if current_requests == 1:
        await redis_client.expire(key, window_seconds)
        
    if current_requests > limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit of {limit} requests per {window_seconds}s exceeded."
        )