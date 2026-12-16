import asyncio
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from daily_feed.cache import ByteCache
from daily_feed.profiles import Profile
from daily_feed.report import ReportBuilder


def test_identical_previews_share_work_but_delivery_and_refresh_render_again(tmp_path):
    class Builder(ReportBuilder):
        renders = 0

        async def build(self, profile, *, scheduled=False):
            self.renders += 1
            await asyncio.sleep(0)
            return str(self.renders).encode()

    async def run():
        builder = Builder(SimpleNamespace(client=SimpleNamespace(ttl=600)), tmp_path)
        profile = Profile()
        other = Profile(enabled=True)
        one, two = await asyncio.gather(
            builder.preview(profile), builder.preview(other)
        )
        assert one[0] == two[0] == b"1"
        assert 0 < two[1] <= one[1] <= 300
        assert await builder.build(profile, scheduled=True) == b"2"
        assert (await builder.preview(profile))[0] == b"1"
        assert (await builder.preview(profile, refresh=True))[0] == b"3"
        other.theme = "night"
        assert (await builder.preview(other))[0] == b"4"
        other.font = "system:demo.ttf"
        assert (await builder.preview(other))[0] == b"5"
        builder.previews.clear()

    asyncio.run(run())


def test_preview_eviction_accounts_for_bytes_and_expires_idle_entries():
    async def run():
        cache = ByteCache(3, 5)
        cache.put("old", b"abc", 30)
        cache.put("new", b"def", 0.01)
        assert cache.get("old") is None
        cache.put("large", b"abcdef", 30)
        assert cache.get("large") is None
        await asyncio.sleep(0.05)
        assert not cache._items and cache._size == 0

        # A Windows clock tick can span both calls just before midnight.
        with patch.object(asyncio.get_running_loop(), "time", return_value=2048.0):
            ttl = 112.729611
            cache.put("midnight", b"abc", ttl)
            assert cache.get("midnight") == (b"abc", ttl)
            cache.clear()

    asyncio.run(run())


def test_cancelled_render_retains_its_slot_until_the_worker_finishes():
    from daily_feed.workers import finish_on_cancel

    async def run():
        started, release = asyncio.Event(), asyncio.Event()
        slot = asyncio.Semaphore(1)

        async def work():
            started.set()
            await release.wait()

        async def render():
            async with slot:
                await finish_on_cancel(work())

        task = asyncio.create_task(render())
        await started.wait()
        task.cancel()
        await asyncio.sleep(0)
        assert slot.locked()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not slot.locked()

    asyncio.run(run())
