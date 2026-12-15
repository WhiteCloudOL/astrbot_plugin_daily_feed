"""Shared rendering path for chat, the scheduler and WebUI."""

import asyncio
from datetime import datetime

from .models import CST
from .profiles import Profile
from .providers.covers import attach_covers
from .rendering.newspaper import NewspaperRenderer
from .service import FeedService


class ReportBuilder:
    """Limit concurrent canvases when several platforms request an issue."""

    def __init__(self, feeds: FeedService):
        self.feeds = feeds
        self.slots = asyncio.Semaphore(2)

    async def build(self, profile: Profile, *, scheduled: bool = False) -> bytes:
        """Build a single image, retrying a complete outage on scheduled delivery.

        Args:
            profile: Current session settings.
            scheduled: Suppress failure-only images for background jobs.

        Returns:
            A complete newspaper PNG.

        Raises:
            RuntimeError: Every scheduled feed failed.
        """
        async with self.slots:
            now = datetime.now(CST)
            sections = await self.feeds.collect(profile, now)
            if scheduled and all(s.failed for s in sections):
                raise RuntimeError("All selected sources failed")
            await attach_covers(self.feeds.client, sections, profile)
            return await asyncio.to_thread(
                NewspaperRenderer(profile.theme).render, sections, now
            )
