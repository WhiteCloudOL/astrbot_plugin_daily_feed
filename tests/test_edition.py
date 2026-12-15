"""Regressions for profile filters, date boundaries, and optional thumbnails."""

import asyncio
import json
from datetime import datetime

from daily_feed.models import CST, FeedItem, FeedSection
from daily_feed.profiles import (
    ColumnOptions,
    Location,
    Profile,
    Session,
    Settings,
    Station,
)
from daily_feed.providers.covers import attach_covers
from daily_feed.providers.press import parse_aihot
from daily_feed.rendering.newspaper import NewspaperRenderer, _Block, _columns, _Story
from daily_feed.service import FeedService

NOW = datetime(2026, 1, 2, 12, tzinfo=CST)


def test_aihot_checks_publication_time_not_discovery_time():
    items = [
        {
            "title": "old",
            "publishedAt": "2026-01-01T04:00:00Z",
            "discoveredAt": "2026-01-02T03:59:00Z",
        },
        {
            "title": "current",
            "publishedAt": "2026-01-02T03:30:00Z",
            "summary": "Fresh",
            "category": "paper",
        },
        {"title": "undated", "publishedAt": None},
    ]
    entries = parse_aihot(json.dumps({"items": items}).encode(), NOW)
    assert len(entries) == 1
    _, item = entries[0]
    assert item.title == "current" and item.detail == "Fresh" and "11:30" in item.note


def test_city_selection_survives_single_station_failure_and_article_limit():
    class Weather:
        async def fetch(self, url, ttl=0):
            if url.endswith("AZJ"):
                raise TimeoutError
            if url.endswith("ABJ"):
                return json.dumps([{"city": "北京", "code": "sample"}])
            return json.dumps(
                {
                    "data": {
                        "real": {
                            "station": {"city": "北京"},
                            "weather": {"temperature": 10, "humidity": 50},
                            "publish_time": "2026-01-02 11:58",
                            "wind": {"direct": "东风", "power": "微风"},
                        },
                        "predict": {"detail": []},
                        "tempchart": [
                            {
                                "time": "2026/01/02",
                                "min_temp": 2,
                                "max_temp": 15,
                                "day_text": "晴",
                                "night_text": "多云",
                            }
                        ],
                    }
                }
            )

    profile = Profile(
        modules=["weather"],
        limit=1,
        location=Location(others=[Station(province="AZJ", city="杭州")]),
    )
    weather = asyncio.run(FeedService(Weather()).collect(profile, NOW))[0]
    assert not weather.failed and len(weather.items) == 2
    assert "2～15°C" in weather.items[0].title and "杭州" in weather.items[1].title
    card = weather.items[0].weather
    assert (
        card.sky == "晴转多云" and card.current == "10°C" and card.observed == "11:58"
    )
    assert ("湿度", "50%") in card.metrics
    profile.options["weather"] = ColumnOptions(live=False)
    daily = asyncio.run(FeedService(Weather()).collect(profile, NOW))[0].items[0]
    assert daily.title == weather.items[0].title and not daily.note
    assert not daily.weather.current and not daily.weather.metrics


def test_section_overrides_keep_other_columns_and_filter_before_limit():
    class Store:
        async def fetch(self, url):
            return json.dumps(
                {
                    "specials": {
                        "items": [
                            {
                                "name": name,
                                "discounted": True,
                                "currency": "CNY",
                                "original_price": 10000,
                                "final_price": price,
                                "discount_percent": 100 - price // 100,
                            }
                            for name, price in [
                                ("skip", 1000),
                                ("costly", 7000),
                                ("next", 3000),
                                ("best", 2000),
                            ]
                        ]
                    }
                }
            )

    prefs = Settings(
        defaults=Profile(
            modules=["steam"], limit=1, options={"news": ColumnOptions(detail=False)}
        ),
        sessions=[
            Session(
                target="test:FriendMessage:4",
                overrides={
                    "options": {
                        "steam": {"sort": "price", "exclude": "skip", "discount": 50}
                    }
                },
            )
        ],
    )
    p = prefs.for_target("test:FriendMessage:4")
    assert not p.options["news"].detail
    section = asyncio.run(FeedService(Store()).collect(p, NOW))[0]
    assert [i.title for i in section.items] == ["best"]


def test_covers_ignore_untrusted_hosts_and_disabled_columns():
    class Images:
        requests = []

        async def fetch(self, url, *, ttl, cover):
            self.requests.append(url)
            return b"thumbnail"

    good = "https://shared.akamai.steamstatic.com/image.jpg"
    sections = [
        FeedSection(
            "steam",
            [
                FeedItem("one", cover_url=good),
                FeedItem(
                    "two", cover_url="https://cdn1.epicgames.com.example.org/test"
                ),
            ],
        ),
        FeedSection("epic", [FeedItem("three", cover_url=good)]),
    ]
    client = Images()
    asyncio.run(
        attach_covers(
            client, sections, Profile(options={"epic": ColumnOptions(covers=False)})
        )
    )
    assert client.requests == [good] and sections[0].items[0].cover == b"thumbnail"
    assert not sections[0].items[1].cover and not sections[1].items[0].cover


def test_continuation_columns_preserve_every_story_in_reading_order():
    profile = Profile(
        modules=["news", "ai"], limit=20, options={"ai": ColumnOptions(limit=13)}
    )
    blocks = []
    for key, limit in [("news", profile.limit), ("ai", profile.options["ai"].limit)]:
        stories = [
            _Story([str(i)], ["summary"] * (1 + i % 3), "source", None)
            for i in range(limit)
        ]
        blocks.append(_Block(key, stories))

    columns = _columns(blocks)
    assert len(columns) > 2
    assert any(col[0].continued for col in columns)
    assert [
        (block.key, row.title)
        for col in columns
        for block in col
        for row in block.stories
    ] == [(key, [str(i)]) for key, n in [("news", 20), ("ai", 13)] for i in range(n)]


def test_mixed_headlines_keep_prices_and_words_in_the_available_width():
    renderer = NewspaperRenderer("dawn")
    for bold in (True, False):
        font = renderer._font(32, bold)
        missing = bytes(font.getmask(chr(0x10FFFF)))
        for char in "朝闻日报漢字Apple19¥°℃…":
            glyph = bytes(font.getmask(char))
            assert glyph and glyph != missing
        title = "今日特惠 Steam Deck 仅售 ¥123.45，游戏掌机上新"
        lines = renderer._wrap(title, 32, 265, 5, bold=bold)
        assert "".join(lines).replace(" ", "") == title.replace(" ", "")
        assert all(font.getlength(line) <= 265 for line in lines)
        assert any("¥123.45，" in line for line in lines)
        assert any("Steam" in line for line in lines)
