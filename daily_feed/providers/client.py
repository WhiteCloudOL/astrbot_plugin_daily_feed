"""Bounded transport shared by public sources."""

import asyncio
from weakref import WeakValueDictionary

import httpx

from ..cache import ByteCache


class FeedClient:
    """Share concurrent downloads without storing rendered reports or user data."""

    def __init__(self, timeout: int, ttl: int):
        self.timeout = timeout
        self.ttl = ttl
        self.client = httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; AstrBot DailyFeed/2.0)"},
        )
        self.cache = ByteCache(96, 16 * 1024 * 1024)
        self.covers = ByteCache(72, 16 * 1024 * 1024)
        self.locks = WeakValueDictionary()

    async def close(self):
        """Release pooled HTTP connections."""
        self.cache.clear()
        self.covers.clear()
        await self.client.aclose()

    async def fetch(self, url: str, ttl: int = 0, *, cover: bool = False) -> bytes:
        """Coalesce requests for the same source and cache successful responses.

        Args:
            url: URL constructed by an internal provider.
            cover: Disable redirects and cap the transfer for remote thumbnails.
            ttl: Override in seconds for slowly changing directories.

        Returns:
            Size-limited response body.
        """
        async with self.locks.setdefault(url, asyncio.Lock()):
            cache = self.covers if cover else self.cache
            cached = cache.get(url)
            if cached:
                return cached[0]
            async with asyncio.timeout(self.timeout):
                async with self.client.stream(
                    "GET", url, follow_redirects=not cover
                ) as resp:
                    resp.raise_for_status()
                    body = bytearray()
                    async for block in resp.aiter_bytes():
                        body.extend(block)
                        if len(body) > (1_800_000 if cover else 3_000_000):
                            raise ValueError("Response too large")
            raw = bytes(body)
            cache.put(url, raw, ttl or self.ttl)
            return raw
