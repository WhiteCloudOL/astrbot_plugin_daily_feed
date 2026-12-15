"""Delivery window and durable, per-session success records."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path

from .profiles import Settings
from .report import ReportBuilder
from .storage import save_json


class DeliveryScheduler:
    """Keep successful targets out of retries, including across plugin reloads."""

    def __init__(
        self,
        path: Path,
        reports: ReportBuilder,
        send: Callable[[str, bytes], Awaitable[bool]],
    ):
        self.path = path
        self.reports = reports
        self.send = send
        self.sent = json.loads(path.read_text("utf8")) if path.exists() else {}

    async def dispatch(self, settings: Settings, now: datetime) -> None:
        """Send once per UMO and due minute, reusing matching editions.

        Args:
            settings: Validated settings snapshot.
            now: Local issue time in UTC+8.
        """
        day = now.date().isoformat()
        self.sent = {k: v for k, v in self.sent.items() if v == day}
        groups = {}
        for session in settings.sessions:
            if not settings.permits_delivery(session):
                continue
            profile = session.resolve(settings.defaults)
            if not profile.enabled:
                continue
            slots = {s.time for s in profile.schedules if s.due(now)}
            keys = {f"{session.target}|{slot}" for slot in slots} - self.sent.keys()
            if keys:
                layout = profile.model_dump_json(exclude={"schedules", "enabled"})
                groups.setdefault(layout, []).append((session.target, keys, profile))
        for deliveries in groups.values():
            try:
                image = await self.reports.build(deliveries[0][2], scheduled=True)
            except Exception:
                logging.getLogger("astrbot").exception(
                    "Scheduled report generation failed"
                )
                continue
            for target, keys, _ in deliveries:
                try:
                    async with asyncio.timeout(45):
                        if not await self.send(target, image):
                            raise RuntimeError("Platform unavailable")
                    self.sent.update(dict.fromkeys(keys, day))
                    save_json(self.path, json.dumps(self.sent, ensure_ascii=False))
                except Exception as exc:
                    logging.getLogger("astrbot").warning(
                        "Daily delivery failed on %s: %s",
                        target.split(":")[0],
                        type(exc).__name__,
                    )
            del image
