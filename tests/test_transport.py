"""Bounded, coalesced downloads with no network access in tests."""

import asyncio

import httpx
import pytest

from daily_feed.providers.client import FeedClient


def test_only_same_origin_https_redirects_are_followed_and_downloads_coalesce():
    calls = []

    async def respond(request):
        calls.append(request.url.path)
        await asyncio.sleep(0)
        if request.url.path == "/data":
            return httpx.Response(200, content=b"news")
        locations = {
            "/feed": "/data",
            "/other": "https://elsewhere.example/data",
            "/insecure": "http://feed.example/data",
            "/port": "https://feed.example:444/data",
        }
        return httpx.Response(302, headers={"Location": locations[request.url.path]})

    async def run():
        client = FeedClient(5, 60)
        await client.client.aclose()
        client.client = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        try:
            base = "https://feed.example"
            result = await asyncio.gather(
                *(client.fetch(base + "/feed") for _ in range(6))
            )
            assert result == [b"news"] * 6
            assert calls == ["/feed", "/data"]
            with pytest.raises(httpx.HTTPStatusError):
                await client.fetch(base + "/feed", cover=True)
            for path in ["/other", "/insecure", "/port"]:
                with pytest.raises(ValueError):
                    await client.fetch(base + path)
            assert calls.count("/data") == 1
        finally:
            await client.close()

    asyncio.run(run())


def test_failed_or_oversized_payloads_do_not_poison_the_cache():
    bodies = iter([b"", b"x" * 1_800_001, b"ok"])

    async def run():
        client = FeedClient(5, 60)
        await client.client.aclose()
        client.client = httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, content=next(bodies))
            )
        )
        try:
            url = "https://feed.example/thumbnail"
            for _ in range(2):
                with pytest.raises(ValueError):
                    await client.fetch(url, cover=True)
            assert await client.fetch(url, cover=True) == b"ok"
        finally:
            await client.close()

    asyncio.run(run())
