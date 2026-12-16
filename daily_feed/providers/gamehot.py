"""Read the editorial stream from GameHOT's entire ACG channel."""

import asyncio
import re
from datetime import datetime, timedelta

import httpx

from ..models import CST, FeedItem, normalize_title
from .client import FeedClient

ACG_URL = "https://gamehot.org/all?zone=acg"
TAG_URL = "https://gamehot.org/all?tag=%E4%BA%8C%E6%AC%A1%E5%85%83"
TIME = re.compile(r'<time\b[^>]*\bdatetime="([^"]+)"[^>]*>', re.I)
HEADLINE = re.compile(
    r'<h3\b[^>]*>\s*<a\b[^>]*href="/items/[a-z0-9]+"[^>]*>(.*?)</a>', re.S
)
SOURCE = re.compile(r"<header\b[^>]*>\s*<span\b[^>]*>(.*?)</span>", re.S)
OFFICIAL = re.compile("公告|官网|官方|国服新闻|日服新闻|国际服新闻|运营通知")
PROMO = re.compile(
    "预下载|开服礼包|礼包上架|维护更新|创作者激励|招聘|项目招人|买量月报|投放月报|招募奖励|签到奖励"
)


def parse_channel(
    raw: bytes, now: datetime, days: int
) -> tuple[list[tuple[datetime, FeedItem]], bool]:
    """Extract dated editorial cards, ignoring navigation and official notices.

    Args:
        raw: HTML from the ACG section or its secondary anime-game tag.
        now: Edition time.
        days: Maximum article age in days.

    Returns:
        Timestamped reports and whether another page may still be relevant.

    Raises:
        ValueError: The page is not a recognized ACG feed.
    """
    page = raw.decode("utf-8", errors="replace")
    if not re.search(
        r'<link\b[^>]*rel="canonical"[^>]*href="https://gamehot\.org/all\?(?:zone=acg|tag=%E4%BA%8C%E6%AC%A1%E5%85%83)(?:&amp;page=\d+)?"',
        page,
        re.I,
    ):
        raise ValueError("Unexpected GameHOT channel")
    parts = TIME.split(page)
    cutoff = now - timedelta(days=days)
    entries = []
    oldest = None
    for stamp, section in zip(parts[1::2], parts[2::2], strict=True):
        article = section.partition("</article>")[0]
        source = SOURCE.search(article)
        title = HEADLINE.search(article)
        if not source or not title:
            continue
        try:
            published = datetime.fromisoformat(stamp)
            if not published.tzinfo:
                continue
            published = published.astimezone(CST)
        except ValueError:
            continue
        oldest = min(oldest or published, published)
        name = normalize_title(source[1])
        headline = normalize_title(title[1])
        if (
            not cutoff < published <= now
            or not name
            or not headline
            or OFFICIAL.search(name)
            or PROMO.search(headline)
            # The zone also includes broad publisher digests. If the report has
            # topic tags, require an ACG tag or an explicit genre reference.
            or ("?tag=" in article and not re.search("二次元|二游|乙游", article))
        ):
            continue
        text = re.search(r"<p\b[^>]*>(.*?)</p>", article, re.S)
        entries.append(
            (
                published,
                FeedItem(
                    headline,
                    f"{name}  ·  {published:%m/%d %H:%M}",
                    normalize_title(text[1]) if text else "",
                ),
            )
        )
    if oldest is None:
        raise ValueError("Unrecognized GameHOT stories")
    return entries, oldest > cutoff and "page=" in page


async def channel_news(
    client: FeedClient, now: datetime, days: int, count: int | None
) -> list[tuple[datetime, FeedItem]]:
    """Read the shared feed independently of the optional game catalog.

    Args:
        client: Shared source cache and transport.
        now: Edition time.
        days: Maximum article age.
        count: Early stopping threshold for unfiltered editions.

    Returns:
        Available coverage, including successful pages before a failed page.
    """
    entries = []
    for page in range(1, 11):
        url = ACG_URL if page == 1 else f"{ACG_URL}&page={page}"
        try:
            batch, more = await asyncio.to_thread(
                parse_channel, await client.fetch(url), now, days
            )
        except (httpx.HTTPError, TimeoutError, ValueError):
            if page > 1:
                break
            batch, _ = await asyncio.to_thread(
                parse_channel, await client.fetch(TAG_URL), now, days
            )
            return batch
        entries.extend(batch)
        if not more or (count and len(entries) >= count):
            break
    return entries
