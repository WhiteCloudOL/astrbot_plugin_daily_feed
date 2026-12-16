"""Coordinate selected feeds and isolate provider failures."""

import asyncio
import json
import re
from dataclasses import replace
from datetime import datetime, timedelta

from astrbot.api import logger

from .catalog import PROVINCES
from .models import FeedItem, FeedSection
from .profiles import ColumnOptions, Profile, Station
from .providers.client import FeedClient
from .providers.entertainment import parse_popular, parse_timeline
from .providers.games import enrich_game_news, game_news
from .providers.press import (
    AIHOT,
    RSS,
    parse_aihot,
    parse_articles,
    product_family,
)
from .providers.stores import parse_epic, parse_steam
from .providers.weather import NMC, parse_weather

URLS = {
    "steam": "https://store.steampowered.com/api/featuredcategories?cc=cn&l=schinese",
    "epic": "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=zh-CN&country=CN&allowCountries=CN",
    "bili": "https://api.bilibili.com/x/web-interface/popular?pn=1&ps=20",
    "anime": "https://api.bilibili.com/pgc/web/timeline?types=1&before=0&after=0",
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
        stations = json.loads(await self.client.fetch(f"{NMC}/province/{province}"))
        cities = {
            s["city"]: s["code"]
            for s in stations
            if re.fullmatch(r"[a-zA-Z0-9]+", s["code"])
        }
        if not cities:
            raise ValueError("No stations")
        return cities

    async def _read_stream(
        self, key: str, url: str, now: datetime
    ) -> list[tuple[datetime, FeedItem]]:
        raw = await self.client.fetch(url)
        if url == AIHOT:
            return await asyncio.to_thread(parse_aihot, raw, now)
        return await asyncio.to_thread(parse_articles, raw, key, now)

    async def _merge_streams(
        self, key: str, profile: Profile, now: datetime
    ) -> list[FeedItem]:
        options = profile.options.get(key, ColumnOptions())
        streams = [
            (key, url)
            for url in RSS[key]
            if not (key == "ai" and options.selected and url == AIHOT)
        ]
        batches = await asyncio.gather(
            *(self._read_stream(name, url, now) for name, url in streams),
            return_exceptions=True,
        )
        good = [batch for batch in batches if isinstance(batch, list)]
        if not good:
            raise ValueError("No available feeds")
        entries = [row for batch in good for row in batch]
        entries = [
            row for row in entries if now - row[0] < timedelta(hours=options.hours)
        ]
        if key != "news" or not options.priority:
            entries.sort(key=lambda row: row[0], reverse=True)
        if key == "digital":
            # Surface one recent story per product family before the second.
            first = {}
            entries = [
                row
                for row in entries
                if product_family(row[1].title) in options.families
            ]
            for row in entries:
                family = product_family(row[1].title)
                first.setdefault(family, row)
            entries = list(first.values()) + [
                row for row in entries if row not in first.values()
            ]
        return [item for _, item in entries]

    async def _station(
        self, loc: Station, now: datetime, options: ColumnOptions
    ) -> FeedItem:
        code = (await self.cities(loc.province))[loc.city]
        data = json.loads(await self.client.fetch(f"{NMC}/weather?stationid={code}"))
        return parse_weather(data["data"], loc.city, now, options)[0]

    async def _section(self, key: str, profile: Profile, now: datetime) -> FeedSection:
        if key == "games":
            options = profile.options.get(key, ColumnOptions())
            items = await game_news(
                self.client,
                profile.games,
                now,
                options,
                options.limit or profile.limit,
            )
        elif key in RSS:
            items = await self._merge_streams(key, profile, now)
        elif key == "weather":
            options = profile.options.get(key, ColumnOptions())
            stations = [profile.location, *profile.location.others]
            reports = await asyncio.gather(
                *(self._station(loc, now, options) for loc in stations),
                return_exceptions=True,
            )
            items = [
                item
                if isinstance(item, FeedItem)
                else FeedItem(loc.city + "   暂无天气数据")
                for loc, item in zip(stations, reports, strict=True)
            ]
            return FeedSection(
                key, items, all(isinstance(item, BaseException) for item in reports)
            )
        else:
            data = await asyncio.to_thread(
                json.loads, await self.client.fetch(URLS[key])
            )
            options = profile.options.get(key, ColumnOptions())
            if key == "steam":
                items = parse_steam(data, now, options)
            elif key == "epic":
                items = parse_epic(data, now, upcoming_enabled=options.upcoming)
            elif key == "bili":
                items = parse_popular(data, now, plays=options.plays)
            else:
                items = parse_timeline(data, now, pending=options.pending)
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
                logger.warning(
                    "Daily feed %s unavailable: %s", key, type(batch).__name__
                )
                result.append(
                    FeedSection(key, [FeedItem("数据源暂时不可用，请稍后再试")], True)
                )
                continue
            options = profile.options.get(key, ColumnOptions())
            if key == "weather":
                result.append(batch)
                continue
            include = (
                options.include.casefold().replace("，", ",").replace(",", " ").split()
            )
            exclude = (
                options.exclude.casefold().replace("，", ",").replace(",", " ").split()
            )
            unique = []
            for item in batch.items:
                text = f"{item.title} {item.detail} {item.note}".casefold()
                if (include and not any(word in text for word in include)) or any(
                    word in text for word in exclude
                ):
                    continue
                if not options.detail or not options.show_note:
                    item = replace(
                        item,
                        detail=item.detail if options.detail else "",
                        note=item.note if options.show_note else "",
                    )
                identity = (("press" if key in RSS else key), item.title)
                if item.title and identity not in seen:
                    unique.append(item)
                    seen.add(identity)
                if len(unique) >= (options.limit or profile.limit):
                    break
            if key == "games" and unique:
                await enrich_game_news(self.client, unique, options)
            result.append(
                FeedSection(
                    key,
                    unique
                    or [
                        FeedItem(
                            "暂无符合条件的内容"
                            if key in profile.options
                            else {
                                "epic": "国区暂无限免或预告",
                                "games": "近两周暂无二游资讯",
                                "anime": "今天暂无排播",
                            }.get(key, "暂无新内容")
                        )
                    ],
                )
            )
        return result
