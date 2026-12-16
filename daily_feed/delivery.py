"""Delivery window and durable, per-session success records."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from pathlib import Path

from astrbot.api import logger

from .profiles import Settings
from .report import ReportBuilder
from .storage import save_json
from .workers import finish_on_cancel


class DeliveryScheduler:
    """Keep successful targets out of retries, including across plugin reloads."""

    def __init__(
        self,
        path: Path,
        reports: ReportBuilder,
        send: Callable[[str, bytes], Awaitable[bool]],
    ):
        self.path = path
        self._dispatch_lock = asyncio.Lock()
        self._dirty = False
        self.reports = reports
        self.send = send
        self.sent: dict[str, str] | None
        try:
            data = json.loads(path.read_bytes()) if path.exists() else {}
            if not isinstance(data, dict) or not all(
                isinstance(day, str) and date.fromisoformat(day).isoformat() == day
                for day in data.values()
            ):
                raise ValueError("Invalid delivery state")
            self.sent = data
        except (OSError, ValueError):
            # Treat an unreadable ledger as unknown, never as an empty ledger.
            self.sent = None
            logger.error(
                "Cannot read delivery state. Scheduled delivery paused until repaired and reloaded."
            )

    async def dispatch(self, current: Callable[[], Settings], now: datetime) -> None:
        """Send once per UMO and due minute, reusing matching editions.

        Args:
            current: Returns the latest saved snapshot, including edits during rendering.
            now: Local issue time in UTC+8.
        """
        if self.sent is None or self._dispatch_lock.locked():
            return
        async with self._dispatch_lock:
            await self._dispatch(current, now)

    async def _flush(self) -> bool:
        try:
            await finish_on_cancel(
                asyncio.to_thread(
                    save_json, self.path, json.dumps(self.sent, ensure_ascii=False)
                )
            )
        except OSError:
            logger.error(
                "Could not save delivery state. Further scheduled sends are paused until persistence recovers."
            )
            return False
        self._dirty = False
        return True

    async def _dispatch(self, current: Callable[[], Settings], now: datetime) -> None:
        if self._dirty and not await self._flush():
            return
        settings = current()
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
                logger.exception("Scheduled report generation failed")
                continue
            for target, keys, _ in deliveries:
                if current() is not settings:
                    return
                try:
                    async with asyncio.timeout(45):
                        if not await self.send(target, image):
                            raise RuntimeError("Platform unavailable")
                    self.sent.update(dict.fromkeys(keys, day))
                    self._dirty = True
                    if not await self._flush():
                        return
                except Exception as exc:
                    logger.warning(
                        "Daily delivery failed on %s: %s",
                        target.split(":")[0],
                        type(exc).__name__,
                    )
            del image
