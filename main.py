"""AstrBot integration for Daily Feed."""

import asyncio
from contextlib import suppress
from datetime import datetime
from pathlib import Path

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.message_components import Image
from astrbot.api.star import Context, Star, StarTools

from .daily_feed.delivery import DeliveryScheduler
from .daily_feed.models import CST
from .daily_feed.platforms import can_deliver
from .daily_feed.providers.client import FeedClient
from .daily_feed.report import ReportBuilder
from .daily_feed.service import FeedService
from .daily_feed.web import StudioController

PLUGIN_NAME = "astrbot_plugin_daily_feed"


class DailyFeedPlugin(Star):
    """Provide the same image edition to chat, scheduled sessions and the studio."""

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        root = Path(StarTools.get_data_dir(PLUGIN_NAME))
        self.interval = max(15, min(120, int(config.get("scheduler_interval", 30))))
        self.client = FeedClient(
            max(5, min(120, int(config.get("request_timeout", 30)))),
            max(60, min(21600, int(config.get("cache_ttl", 3600)))),
        )
        (root / "fonts").mkdir(exist_ok=True, parents=True)
        self.reports = ReportBuilder(FeedService(self.client), root)
        self.studio = StudioController(
            root / "settings.json", self.reports, self.context
        )
        self.scheduler = DeliveryScheduler(
            root / "delivery_state.json", self.reports, self._send
        )
        if self.scheduler.sent is None:
            self.studio.delivery_warning = (
                "投递记录损坏，定时推送已暂停。请修复 delivery_state.json 后重载插件。"
            )
        self.task: asyncio.Task | None = None
        for name, callback, methods in [
            ("settings", self.studio.settings_view, ["GET", "POST"]),
            ("fonts", self.studio.fonts_view, ["GET", "POST"]),
            ("cities", self.studio.cities_view, ["GET"]),
            ("preview", self.studio.preview_view, ["POST"]),
            ("contacts", self.studio.contacts_view, ["GET"]),
            ("send", self.studio.send_view, ["POST"]),
        ]:
            context.register_web_api(
                f"/{PLUGIN_NAME}/{name}", callback, methods, f"Daily Feed {name}"
            )

    @filter.command("日报", alias={"朝闻日报", "dai", "AI日报"})
    async def daily_report(self, event: AstrMessageEvent):
        """生成当前会话的单图日报。

        Args:
            event: Incoming command with a platform-qualified session ID.

        Yields:
            One image component, with no additional text.
        """
        profile = self.studio.settings.for_target(
            event.unified_msg_origin,
            adapter=event.get_platform_name(),
            group_id=event.get_group_id(),
        )
        image = await self.reports.build(profile)
        component = Image.fromBytes(image)
        del image
        yield event.chain_result([component]).use_markdown(False)

    async def _send(self, target: str, image: bytes) -> bool:
        if not any(
            s.target == target
            and self.studio.settings.permits_delivery(s)
            and s.resolve(self.studio.settings.defaults).enabled
            for s in self.studio.settings.sessions
        ):
            return False
        platform = self.context.get_platform_inst(target.split(":", 1)[0])
        if platform is None or not can_deliver(platform, target):
            return False
        if target in self.studio.pending:
            return False
        self.studio.pending.add(target)
        try:
            return await self.context.send_message(
                target, MessageChain([Image.fromBytes(image)]).use_markdown(False)
            )
        finally:
            self.studio.pending.discard(target)

    async def initialize(self) -> None:
        """Start the scheduler on initial load and hot reload."""
        if self.task is not None and not self.task.done():
            return
        self.task = asyncio.create_task(self._run(), name="daily-feed-scheduler")

    async def _run(self) -> None:
        while True:
            try:
                if self.context.platform_manager.get_insts():
                    await self.scheduler.dispatch(
                        lambda: self.studio.settings, datetime.now(CST)
                    )
            except Exception:
                logger.exception("Daily scheduling failed")
            await asyncio.sleep(self.interval)

    async def terminate(self) -> None:
        """Stop delivery before closing the shared connection pool."""
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
        self.reports.previews.clear()
        await self.client.close()
