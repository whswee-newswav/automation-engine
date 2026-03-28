"""Async Redis client wrapper."""

from __future__ import annotations

import logging

import redis.asyncio as aioredis

logger = logging.getLogger(__name__)


class RedisClient:
    """Thin wrapper around ``redis.asyncio`` for connection lifecycle management."""

    def __init__(self, url: str) -> None:
        self._url = url
        self._client: aioredis.Redis | None = None

    @property
    def is_connected(self) -> bool:
        """Return ``True`` when an active connection exists."""
        return self._client is not None

    async def connect(self) -> None:
        """Open the Redis connection."""
        if self._client is not None:
            logger.debug("Redis client already connected")
            return
        self._client = aioredis.from_url(
            self._url, decode_responses=True
        )
        logger.info("Connected to Redis at %s", self._url)

    async def disconnect(self) -> None:
        """Close the Redis connection gracefully."""
        if self._client is None:
            return
        await self._client.aclose()
        self._client = None
        logger.info("Disconnected from Redis")

    def get_client(self) -> aioredis.Redis:
        """Return the underlying ``redis.asyncio.Redis`` instance.

        Raises:
            RuntimeError: If :meth:`connect` has not been called yet.
        """
        if self._client is None:
            raise RuntimeError(
                "Redis client is not connected. Call connect() first."
            )
        return self._client
