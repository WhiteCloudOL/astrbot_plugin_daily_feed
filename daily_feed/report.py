"""Shared rendering path for chat, the scheduler and WebUI."""

import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from weakref import WeakValueDictionary

from .cache import ByteCache
from .models import CST
from .profiles import Profile
from .providers.covers import attach_covers
from .rendering.newspaper import NewspaperRenderer
from .service import FeedService
from .workers import finish_on_cancel


class ReportBuilder:
    """Limit concurrent canvases when several platforms request an issue."""

    def __init__(self, feeds: FeedService, root: Path):
        self.root = root
        self.feeds = feeds
        self.slots = asyncio.Semaphore(2)
        self.previews = ByteCache(5, 12 * 1024 * 1024)
        self._preview_locks = WeakValueDictionary()

    async def preview(
        self, profile: Profile, *, refresh: bool = False
    ) -> tuple[bytes, float]:
        """Reuse a preview across sessions sharing the same visible edition.

        Args:
            profile: Resolved draft from the editor.
            refresh: Rebuild the layout using the current source cache.

        Returns:
            JPEG and remaining lifetime in seconds.
        """
        data = profile.model_dump(exclude={"schedules", "enabled"})
        if "weather" not in profile.modules:
            data.pop("location")
        if "games" not in profile.modules:
            data.pop("games")
        data["options"] = {
            k: v.model_dump(exclude_defaults=True)
            for k, v in profile.options.items()
            if k in profile.modules
        }
        key = json.dumps(data, sort_keys=True, ensure_ascii=False)
        lock = self._preview_locks.setdefault(key, asyncio.Lock())
        force = refresh and not lock.locked()
        async with lock:
            cached = self.previews.get(key)
            if cached and not force:
                return cached
            now = datetime.now(CST)
            image = await self.build(profile)
            midnight = (now + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            ttl = max(
                0,
                min(
                    self.feeds.client.ttl,
                    300,
                    (midnight - datetime.now(CST)).total_seconds(),
                ),
            )
            self.previews.put(key, image, ttl)
            return image, ttl

    async def build(self, profile: Profile, *, scheduled: bool = False) -> bytes:
        """Build a single image, retrying a complete outage on scheduled delivery.

        Args:
            profile: Current session settings.
            scheduled: Suppress failure-only images for background jobs.

        Returns:
            A complete newspaper JPEG.

        Raises:
            RuntimeError: Every scheduled feed failed.
        """
        async with self.slots:
            now = datetime.now(CST)
            sections = await self.feeds.collect(profile, now)
            if scheduled and all(s.failed for s in sections):
                raise RuntimeError("All selected sources failed")
            await attach_covers(self.feeds.client, sections, profile)
            return await finish_on_cancel(
                asyncio.to_thread(
                    NewspaperRenderer(profile.theme, self.root, profile.font).render,
                    sections,
                    now,
                )
            )
