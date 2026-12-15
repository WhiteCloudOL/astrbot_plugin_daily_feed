"""Coordinate selected feeds and isolate provider failures."""

import asyncio
import json
import logging
import re
from datetime import datetime

from .catalog import GAMES, PROVINCES
from .models import FeedItem, FeedSection
from .profiles import Profile
from .providers.client import FeedClient
from .providers.entertainment import parse_announcements, parse_popular, parse_timeline
from .providers.press import AI, RSS, parse_articles
from .providers.stores import parse_epic, parse_steam
from .providers.weather import NMC, parse_weather

log = logging.getLogger("astrbot")
URLS = {
    "steam": "https://store.steampowered.com/api/featuredcategories?cc=cn&l=schinese",
    "epic": "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=zh-CN&country=CN&allowCountries=CN",
    "bili": "https://api.bilibili.com/x/web-interface/popular?pn=1&ps=20",
    "anime": "https://api.bilibili.com/pgc/web/timeline?types=1&before=0&after=0",
}

PARSERS = {
    "steam": parse_steam,
    "epic": parse_epic,
    "bili": parse_popular,
    "anime": parse_timeline,
}


class FeedService:
    """Collect and deduplicate a profile's ordered sections."""

    def __init__(self, client: FeedClient):
        self.client = client

    async def cities(self, province: str) -> dict[str, str]:
        """Resolve a province to the current public station directory.

        Args:
            province: NMC province identifier.

        Returns:
            City names mapped to station identifiers.
        """
        if province not in PROVINCES:
            raise ValueError("Unknown province")
        stations = json.loads(
            await self.client.fetch(f"{NMC}/province/{province}", 3600)
        )
        cities = {
            s["city"]: s["code"]
            for s in stations
            if re.fullmatch(r"[a-zA-Z0-9]+", s["code"])
        }
        if not cities:
            raise ValueError("No stations")
        return cities

    async def _read_stream(
        self, key: str, url: str, now: datetime, profile: Profile
    ) -> list[tuple[datetime, FeedItem]]:
        raw = await self.client.fetch(url)
        if key in RSS:
            rows = parse_articles(raw, key, now)
            if key == "tech" and "ai" in profile.modules:
                rows = [row for row in rows if not AI.search(row[1].title)]
            return rows
        return parse_announcements(json.loads(raw), key, now)

    async def _merge_streams(
        self, key: str, profile: Profile, now: datetime
    ) -> list[FeedItem]:
        streams = (
            [(key, url) for url in RSS[key]]
            if key in RSS
            else [
                (
                    name,
                    f"https://bbs-api.miyoushe.com/post/api/getNewsList?gids={GAMES[name]}&type=1&page_size=10",
                )
                for name in profile.games
            ]
        )
        batches = await asyncio.gather(
            *(self._read_stream(name, url, now, profile) for name, url in streams),
            return_exceptions=True,
        )
        good = [batch for batch in batches if isinstance(batch, list)]
        if not good:
            raise ValueError("No available feeds")
        if key == "games":
            # Give each followed game one headline before showing second entries.
            ranked = [
                (rank, stamp, item)
                for batch in good
                for rank, (stamp, item) in enumerate(batch)
            ]
            ranked.sort(key=lambda row: (row[0], -row[1].timestamp()))
            return [item for _, _, item in ranked]
        entries = [row for batch in good for row in batch]
        if key != "news":
            entries.sort(key=lambda row: row[0], reverse=True)
        return [item for _, item in entries]

    async def _section(self, key: str, profile: Profile, now: datetime) -> FeedSection:
        if key in RSS or key == "games":
            items = await self._merge_streams(key, profile, now)
        elif key == "weather":
            loc = profile.location
            code = (await self.cities(loc.province))[loc.city]
            data = json.loads(
                await self.client.fetch(f"{NMC}/weather?stationid={code}")
            )
            items = parse_weather(data["data"], loc.city, now)
        else:
            data = json.loads(await self.client.fetch(URLS[key]))
            items = PARSERS[key](data, now)
        return FeedSection(key, items)

    async def collect(self, profile: Profile, now: datetime) -> list[FeedSection]:
        """Load only selected sections and preserve the user's reading order.

        Args:
            profile: Resolved session preferences.
            now: Issue timestamp in UTC+8.

        Returns:
            Deduplicated rows or explicit empty and failure states.
        """
        batches = await asyncio.gather(
            *(self._section(key, profile, now) for key in profile.modules),
            return_exceptions=True,
        )
        result = []
        seen = set()
        for key, batch in zip(profile.modules, batches, strict=True):
            if isinstance(batch, BaseException):
                log.warning("Daily feed %s unavailable: %s", key, type(batch).__name__)
                result.append(
                    FeedSection(key, [FeedItem("数据源暂时不可用，请稍后再试")], True)
                )
                continue
            unique = []
            for item in batch.items:
                identity = (("press" if key in RSS else key), item.title)
                if item.title and identity not in seen:
                    unique.append(item)
                    seen.add(identity)
                if len(unique) >= profile.limit:
                    break
            result.append(
                FeedSection(
                    key,
                    unique
                    or [
                        FeedItem(
                            {
                                "epic": "国区暂无限免或预告",
                                "games": "近两周暂无新公告",
                                "anime": "今天暂无排播",
                            }.get(key, "暂无新内容")
                        )
                    ],
                )
            )
        return result
