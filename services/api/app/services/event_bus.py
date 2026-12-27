"""Event bus and job queue supporting Redis and in-process async fallback."""

import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncGenerator
from typing import Any

import redis.asyncio as aioredis

from app.core.config import get_settings

JOB_QUEUE_KEY = "nyx:research:jobs"


class EventBroker:
    """Publishes and subscribes to live research events and dispatches background jobs."""

    def __init__(self) -> None:
        self._local_subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._local_job_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._redis: aioredis.Redis | None = None
        self._redis_checked = False

    async def _get_redis(self) -> aioredis.Redis | None:
        settings = get_settings()
        if settings.use_in_memory_broker or settings.app_env == "test":
            return None
        if self._redis is not None:
            return self._redis
        if not self._redis_checked:
            self._redis_checked = True
            try:
                client = aioredis.from_url(settings.redis_url, decode_responses=True)
                await client.ping()
                self._redis = client
            except Exception:
                self._redis = None
        return self._redis

    @staticmethod
    def _channel(session_id: str) -> str:
        return f"nyx:research:events:{session_id}"

    async def publish_event(self, session_id: str, event: dict[str, Any]) -> None:
        redis_client = await self._get_redis()
        if redis_client is not None:
            try:
                await redis_client.publish(self._channel(session_id), json.dumps(event, default=str))
            except Exception:
                pass
        for queue in list(self._local_subscribers.get(session_id, set())):
            await queue.put(event)

    async def subscribe(self, session_id: str) -> AsyncGenerator[dict[str, Any], None]:
        redis_client = await self._get_redis()
        if redis_client is not None:
            pubsub = redis_client.pubsub()
            await pubsub.subscribe(self._channel(session_id))
            try:
                while True:
                    msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                    if msg and msg.get("data"):
                        yield json.loads(msg["data"])
                    await asyncio.sleep(0.05)
            finally:
                await pubsub.unsubscribe(self._channel(session_id))
                await pubsub.close()
            return

        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._local_subscribers[session_id].add(queue)
        try:
            while True:
                item = await queue.get()
                yield item
        finally:
            self._local_subscribers[session_id].discard(queue)

    async def enqueue_job(self, payload: dict[str, Any]) -> str:
        """Enqueue a research execution job onto Redis or local queue; return broker mode."""
        redis_client = await self._get_redis()
        if redis_client is not None:
            await redis_client.rpush(JOB_QUEUE_KEY, json.dumps(payload, default=str))
            return "redis"
        await self._local_job_queue.put(payload)
        return "in_memory"

    async def dequeue_job(self, timeout_seconds: int = 2) -> dict[str, Any] | None:
        redis_client = await self._get_redis()
        if redis_client is not None:
            item = await redis_client.blpop(JOB_QUEUE_KEY, timeout=timeout_seconds)
            if item:
                _, raw = item
                return json.loads(raw)
            return None
        try:
            return await asyncio.wait_for(self._local_job_queue.get(), timeout=timeout_seconds)
        except TimeoutError:
            return None


broker = EventBroker()
