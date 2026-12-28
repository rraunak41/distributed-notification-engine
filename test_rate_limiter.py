import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fakeredis import FakeAsyncRedis
from fastapi import HTTPException
from redis.exceptions import ConnectionError

import rate_limiter


class WindowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = FakeAsyncRedis()
        self.addAsyncCleanup(self.db.aclose)
        self.enterContext(patch.object(rate_limiter, "redis_client", self.db))

    async def test_concurrent_limit_and_user_isolation(self):
        results = await asyncio.gather(
            *(rate_limiter.check_rate_limit("a", 5) for _ in range(20)),
            return_exceptions=True,
        )
        self.assertEqual(results.count(None), 5)
        for error in (item for item in results if item is not None):
            self.assertIsInstance(error, HTTPException)
            self.assertEqual(error.status_code, 429)
            self.assertTrue(1 <= int(error.headers["Retry-After"]) <= 60)
        await rate_limiter.check_rate_limit("b", 5)

    async def test_window_does_not_slide(self):
        await self.db.set("rate:a", 1, ex=10)
        await rate_limiter.check_rate_limit("a")
        self.assertTrue(0 < await self.db.ttl("rate:a") <= 10)

    async def test_repair_and_reset(self):
        await self.db.set("rate:a", 8)
        with self.assertRaises(HTTPException):
            await rate_limiter.check_rate_limit("a", 5)
        self.assertGreater(await self.db.ttl("rate:a"), 0)
        await self.db.expire("rate:a", 0)
        await rate_limiter.check_rate_limit("a", 5)
        self.assertEqual(await self.db.get("rate:a"), b"1")

    async def test_outage(self):
        with patch.object(self.db, "eval", AsyncMock(side_effect=ConnectionError())):
            with self.assertRaises(HTTPException) as error:
                await rate_limiter.check_rate_limit("a")
        self.assertEqual(error.exception.status_code, 503)
