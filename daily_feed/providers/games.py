"""Combine the unfiltered ACG channel and optional game-specific sources."""

import asyncio
import re
from dataclasses import replace
from datetime import datetime, timedelta

import httpx

from ..game_catalog import GAMES
from ..models import CST, FeedItem, normalize_title
from ..profiles import ColumnOptions
from .client import FeedClient
from .gamehot import channel_news

SKIP = re.compile(
    "公告|停服维护|更新维护|维护通知|更新说明|修复说明|活动说明|活动速递|祈愿|限时频段|"
    "开服时间|版本内容一览|停机更新|渠道服|账号交易|帐号交易|买号|卖号|代充|兑换码|"
    "礼包码|充值平台|抽奖|领奖|生日快乐|性感|美腿|裸足|黑丝|白丝|福利图|爆衣"
)
NEWS_LINK = re.compile(
    r'class="tag-news"[^>]*>\s*新闻\s*</span>\s*'
    r'<a href="(?:https?:)?//news\.17173\.com/content/(\d{8})/(\d{9})\.shtml"[^>]*>(.*?)</a>',
    re.S,
)
SKY_LINK = re.compile(
    r'<a [^>]*href="https://www\.gamersky\.com/news/(\d{6}/\d+)\.shtml"[^>]*>'
    r'(.{1,550}?)</a>\s*(?:</div>\s*)?<(?:div|span) class="time">(\d{4}-\d\d-\d\d)<',
    re.S,
)


def _mentions(title: str, name: str) -> bool:
    text = re.sub(r"[\W_]+", "", title.casefold())
    if name == "明日方舟":
        text = text.replace("明日方舟终末地", "")
    return any(
        re.sub(r"[\W_]+", "", alias.casefold()) in text
        for alias in (name, *GAMES[name].aliases)
    )


def parse_game_news(
    raw: bytes, game: str, site: str, now: datetime, days: int
) -> list[tuple[datetime, FeedItem]]:
    """Read dated media headlines without accepting arbitrary outbound URLs.

    Args:
        raw: UTF-8 game section page.
        game: Followed game name.
        site: Publisher of the game page.
        now: Local report time.
        days: Number of calendar dates to include for date-only articles.

    Returns:
        Published stories with a fixed-host article URL for optional metadata.
    """
    page = raw.decode("utf-8", errors="replace")
    sky = site == "游民星空"
    if ("最近更新" if sky else "news-list") not in page:
        raise ValueError("Unrecognized game news page")
    entries = []
    for a, b, c in (SKY_LINK if sky else NEWS_LINK).findall(page):
        try:
            if sky:
                stamp = datetime.fromisoformat(c).replace(tzinfo=CST)
                title = normalize_title(
                    re.sub(r'<span class="typeTag">.*?</span>', "", b)
                )
                url = f"https://www.gamersky.com/news/{a}.shtml"
                if not 0 <= (now.date() - stamp.date()).days < days:
                    continue
            else:
                stamp = datetime.strptime(a + b[:6], "%m%d%Y%H%M%S").replace(tzinfo=CST)
                title = normalize_title(c)
                if not _mentions(title, game) or not timedelta(
                    0
                ) <= now - stamp < timedelta(days=days):
                    continue
                url = f"https://news.17173.com/content/{a}/{b}.shtml"
        except ValueError:
            continue
        if title and not SKIP.search(title):
            entries.append(
                (
                    stamp,
                    FeedItem(
                        title, f"{game}  ·  {site}  ·  {stamp:%m/%d}", article_url=url
                    ),
                )
            )
    return entries


async def game_news(
    client: FeedClient,
    games: list[str],
    now: datetime,
    options: ColumnOptions,
    limit: int,
) -> list[FeedItem]:
    """Interleave each game's newest coverage, tolerating missing sources.

    Args:
        client: Shared feed client.
        games: Optional filter. An empty list selects the full ACG channel.
        now: Report timestamp.
        options: Time filter for this section.
        limit: Resolved maximum number of visible stories.

    Returns:
        Unique headlines, giving each selected game a turn.
    """

    # The default path never enumerates specific games, including for fallback.
    if not games:
        count = None if options.include or options.exclude else limit
        entries = await channel_news(client, now, options.days, count)
        return [item for _, item in entries if not SKIP.search(item.title)]

    slots = asyncio.Semaphore(5)

    async def load(game, site, url):
        async with slots:
            raw = await client.fetch(url)
            return await asyncio.to_thread(
                parse_game_news, raw, game, site, now, options.days
            )

    requests = []
    for name in games:
        game = GAMES[name]
        if game.sky:
            requests.append(
                (
                    name,
                    load(
                        name, "游民星空", f"https://www.gamersky.com/z/{game.sky}/news/"
                    ),
                )
            )
        if game.channel:
            requests.append(
                (name, load(name, "17173", f"https://news.17173.com/z/{game.channel}/"))
            )
    general, *results = await asyncio.gather(
        channel_news(client, now, options.days, None),
        *(job for _, job in requests),
        return_exceptions=True,
    )
    by_game = {}
    if isinstance(general, list):
        for name in games:
            by_game[name] = [
                (stamp, item)
                for stamp, item in general
                if not SKIP.search(item.title)
                and _mentions(item.title + " " + item.detail, name)
            ]
    for (name, _), batch in zip(requests, results, strict=True):
        if isinstance(batch, list):
            by_game.setdefault(name, []).extend(batch)
    if not by_game:
        raise ValueError("Game news unavailable")
    ranked = []
    seen = set()
    for batch in by_game.values():
        rank = 0
        for stamp, item in sorted(batch, key=lambda row: row[0], reverse=True):
            key = re.sub(r"[\W_]+", "", item.title.casefold())
            if key in seen:
                continue
            seen.add(key)
            ranked.append((rank, -stamp.timestamp(), item))
            rank += 1
    ranked.sort(key=lambda row: row[:2])
    return [item for _, _, item in ranked]


async def enrich_game_news(
    client: FeedClient, items: list[FeedItem], options: ColumnOptions
) -> None:
    """Fetch summaries and cover references for visible headlines only.

    Args:
        client: Cached network client.
        items: Final display rows, updated in place.
        options: User's summary and thumbnail choices.
    """
    if not (options.detail or options.covers):
        return
    slots = asyncio.Semaphore(4)

    async def enrich(index, item):
        try:
            async with slots:
                raw = await client.fetch(item.article_url)
            page = raw.decode("utf8", errors="replace")
            description = re.search(r'<meta name="description" content="([^"]+)"', page)
            cover = re.search(
                r"https://(?:imgs[b]?\.gamersky\.com/upimg/new_preview|i\.17173cdn\.com)/[a-zA-Z0-9_./-]+\.(?:png|jpg|webp)",
                page,
            )
            summary = (
                normalize_title(description[1])
                if description and options.detail
                else ""
            )
            items[index] = replace(
                item,
                detail=summary.removesuffix("点击查看详情。").rstrip("，"),
                cover_url=cover[0] if cover and options.covers else "",
            )
        except (httpx.HTTPError, TimeoutError, ValueError):
            return

    try:
        async with asyncio.timeout(4):
            await asyncio.gather(
                *(enrich(i, item) for i, item in enumerate(items) if item.article_url)
            )
    except TimeoutError:
        return
