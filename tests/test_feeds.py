"""Offline regressions for source contracts, prices and China Standard Time."""

import asyncio
from datetime import datetime
from io import BytesIO

from PIL import Image, ImageSequence

from daily_feed.models import CST
from daily_feed.profiles import Profile
from daily_feed.providers.gamehot import ACG_URL, TAG_URL
from daily_feed.providers.games import parse_game_news
from daily_feed.providers.press import parse_articles
from daily_feed.providers.stores import parse_epic, parse_steam
from daily_feed.providers.weather import parse_weather
from daily_feed.rendering.newspaper import NewspaperRenderer
from daily_feed.service import FeedService

NOW = datetime(2026, 1, 2, 0, 5, tzinfo=CST)


def test_news_midnight_uses_china_date_not_rss_timezone():
    raw = b"""<rss><channel>
    <item><title>old</title><pubDate>Thu, 01 Jan 2026 15:59:00 GMT</pubDate></item>
    <item><title>current</title><pubDate>Thu, 01 Jan 2026 16:00:00 GMT</pubDate></item>
    <item><title>bad</title><pubDate>unknown</pubDate></item>
    </channel></rss>"""
    assert [row.title for _, row in parse_articles(raw, "news", NOW)] == ["current"]


def test_steam_uses_fen_and_rejects_other_regions_and_expired_deals():
    sale = {
        "name": "Deal",
        "currency": "CNY",
        "discounted": True,
        "original_price": 999,
        "final_price": 699,
        "discount_percent": 30,
    }
    data = {
        "specials": {
            "items": [
                sale,
                sale | {"currency": "USD"},
                sale | {"discount_expiration": NOW.timestamp()},
            ]
        }
    }
    items = parse_steam(data, NOW)
    assert [i.note for i in items] == ["¥6.99   -30%"]
    deal = items[0].steam
    assert deal.price == "¥6.99" and deal.original == "¥9.99"
    assert deal.savings == "¥3" and deal.discount == "-30%" and not deal.deadline
    data["specials"]["items"] = [
        sale | {"discount_expiration": 10**22},
        sale | {"discount_expiration": NOW.timestamp() + 3600},
    ]
    assert [item.steam.deadline for item in parse_steam(data, NOW)] == ["01/02 01:05"]


def test_epic_requires_both_zero_price_and_active_window():
    def game(title, start, end, price):
        offer = {
            "startDate": start,
            "endDate": end,
            "discountSetting": {"discountPercentage": 0},
        }
        return {
            "title": title,
            "price": {
                "totalPrice": {
                    "originalPrice": 300,
                    "discountPrice": price,
                    "currencyCode": "CNY",
                }
            },
            "promotions": {"promotionalOffers": [{"promotionalOffers": [offer]}]},
        }

    past = "2026-01-01T12:00:00Z"
    present = "2026-01-01T16:05:00Z"
    future = "2026-01-01T19:00:00Z"
    games = [
        game("paid", past, future, 50),
        game("over", past, present, 0),
        game("free", present, future, 0),
        game("Mystery Game", future, "2026-01-03T12:00:00Z", 0),
    ]
    result = parse_epic(
        {"data": {"Catalog": {"searchStore": {"elements": games}}}}, NOW
    )
    assert [(row.title, row.note) for row in result] == [
        ("free", "正在限免  ·  01/02 03:00 截止"),
        ("神秘游戏", "限免预告  ·  01/02 03:00 开始"),
    ]


def test_evening_forecast_skips_missing_daytime_and_stale_observation():
    report = {
        "real": {
            "station": {"city": "杭州"},
            "weather": {"temperature": 9999},
            "publish_time": "2026-01-01 05:00",
        },
        "predict": {
            "detail": [
                {
                    "date": "2026-01-02",
                    "day": {"weather": {"info": "9999", "temperature": "9999"}},
                    "night": {"weather": {"info": "晴", "temperature": "-1"}},
                }
            ]
        },
    }
    item = parse_weather(report, "杭州", NOW)[0]
    assert "夜间晴 -1°C" in item.title and "9999" not in item.title and not item.note


def test_disabled_sources_are_skipped_and_failure_keeps_remaining_image(tmp_path):
    class OfflineClient:
        urls = []

        async def fetch(self, url):
            self.urls.append(url)
            if "steam" in url:
                raise TimeoutError
            return b'{"result":[{"date":"01-02","episodes":[{"title":"show","pub_time":"07:00","pub_index":"1","delay":0}]}]}'

    client = OfflineClient()
    profile = Profile(modules=["steam", "anime"])
    sections = asyncio.run(FeedService(client).collect(profile, NOW))
    assert (
        len(client.urls) == 2
        and sections[0].failed
        and sections[1].items[0].title == "show"
    )
    image = Image.open(
        BytesIO(NewspaperRenderer("dawn", tmp_path).render(sections, NOW))
    )
    assert (
        image.format == "JPEG"
        and image.width == 1792
        and image.width > image.height
        and sum(1 for _ in ImageSequence.Iterator(image)) == 1
    )


def test_game_headlines_exclude_notices_unrelated_games_and_stale_articles():
    page = '<div class="news-list">' + "".join(
        f'<span class="tag-news">新闻</span><a href="//news.17173.com/content/{date}/000100001.shtml">{title}</a>'
        for date, title in [
            ("01022026", "原神音乐会幕后访谈"),
            ("01022026", "原神版本更新公告"),
            ("01022026", "另一款游戏音乐会"),
            ("12202025", "原神新版本前瞻"),
        ]
    )
    results = parse_game_news(page.encode(), "原神", "17173", NOW, 3)
    assert [item.title for _, item in results] == ["原神音乐会幕后访谈"]


def test_default_game_feed_includes_unlisted_games_but_never_official_notices():
    class Channel:
        async def fetch(self, url):
            if url == ACG_URL:
                raise TimeoutError
            if url != TAG_URL:
                raise ValueError("Unexpected source")
            articles = [
                ("2026-01-01T16:01:00Z", "游戏媒体", "《未收录新游》制作人访谈"),
                ("2026-01-01T16:02:00Z", "某游戏 TapTap官方公告", "版本即将上线"),
                ("2026-01-01T16:03:00Z", "游戏媒体", "手游停服维护公告"),
                ("2026-01-01T16:06:00Z", "游戏媒体", "未来的消息"),
                ("2025-12-01T16:01:00Z", "游戏媒体", "过期报道"),
            ]
            return (
                f'<link rel="canonical" href="{TAG_URL}"/>'
                + "".join(
                    f'<time dateTime="{stamp}"></time><article><header><span>{source}</span></header>'
                    f'<h3><a href="/items/xyz">{title}</a></h3><p>访谈摘要</p></article>'
                    for stamp, source, title in articles
                )
            ).encode()

    result = asyncio.run(
        FeedService(Channel()).collect(Profile(modules=["games"]), NOW)
    )[0]
    assert not result.failed and len(result.items) == 1
    item = result.items[0]
    assert item.title == "《未收录新游》制作人访谈"
    assert item.detail == "访谈摘要" and item.note == "游戏媒体  ·  01/02 00:01"
