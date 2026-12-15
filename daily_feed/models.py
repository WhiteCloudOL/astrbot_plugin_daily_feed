"""Normalized content consumed by the newspaper layout."""

import re
from dataclasses import dataclass
from datetime import timedelta, timezone
from html import unescape

CST = timezone(timedelta(hours=8))


@dataclass(frozen=True)
class WeatherCard:
    city: str
    sky: str
    temperatures: str
    symbol: str
    observed: str
    current: str
    metrics: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class SteamDeal:
    price: str
    original: str
    savings: str
    discount: str
    deadline: str


@dataclass(frozen=True)
class FeedItem:
    title: str
    note: str = ""
    detail: str = ""
    cover_url: str = ""
    cover: bytes = b""
    article_url: str = ""
    weather: WeatherCard | None = None
    steam: SteamDeal | None = None


@dataclass
class FeedSection:
    key: str
    items: list[FeedItem]
    failed: bool = False


def normalize_title(text: str) -> str:
    """Strip markup and bound the amount of text sent to the layout engine.

    Args:
        text: Raw publisher title.

    Returns:
        A single line of plain text.
    """
    return " ".join(re.sub(r"<[^>]+>", "", unescape(text)).split())[:240]
