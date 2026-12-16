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
            limits=httpx.Limits(max_connections=16, max_keepalive_connections=8),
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
        async with (
            asyncio.timeout(self.timeout),
            self.locks.setdefault((url, cover), asyncio.Lock()),
        ):
            cache = self.covers if cover else self.cache
            cached = cache.get(url)
            if cached:
                return cached[0]
            limit = 1_800_000 if cover else 3_000_000
            origin = httpx.URL(url)
            if origin.scheme != "https" or not origin.host or origin.userinfo:
                raise ValueError("Invalid source URL")
            current = origin
            for _ in range(4):
                async with self.client.stream(
                    "GET", current, follow_redirects=False
                ) as resp:
                    if resp.next_request is not None and not cover:
                        current = resp.next_request.url
                        if (
                            current.scheme != "https"
                            or current.host != origin.host
                            or current.port != origin.port
                            or current.userinfo
                        ):
                            raise ValueError("Cross-origin or insecure source redirect")
                        continue
                    resp.raise_for_status()
                    if int(resp.headers.get("content-length", "0")) > limit:
                        raise ValueError("Response too large")
                    body = bytearray()
                    async for block in resp.aiter_bytes():
                        if len(body) + len(block) > limit:
                            raise ValueError("Response too large")
                        body.extend(block)
                    if not body:
                        raise ValueError("Empty response")
                    raw = bytes(body)
                    cache.put(url, raw, ttl or self.ttl)
                    return raw
            raise ValueError("Too many source redirects")
