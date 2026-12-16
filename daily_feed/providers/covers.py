"""Limit publisher thumbnails to known HTTPS image hosts."""

import asyncio
import re
from dataclasses import replace
from urllib.parse import urlsplit

import httpx

from ..models import FeedSection
from ..profiles import Profile
from .client import FeedClient

IMAGE_HOSTS = re.compile(
    r"(?:shared|shared\.akamai|shared\.fastly|cdn|cdn\.akamai)\.steamstatic\.com|cdn[12]\.epicgames\.com|imgsb?\.gamersky\.com|i\.17173cdn\.com|i[012]\.hdslb\.com|img[0-9]?\.mydrivers\.com|img\.expreview\.com"
)


async def attach_covers(
    client: FeedClient, sections: list[FeedSection], profile: Profile
) -> None:
    """Enrich only visible rows, keeping covers optional and time bounded.

    Args:
        client: Shared download pool.
        sections: Final selected rows in the current edition.
        profile: Per-column cover preferences.
    """
    slots = asyncio.Semaphore(6)

    async def attach(section, index):
        item = section.items[index]
        try:
            parsed = urlsplit(item.cover_url)
            if parsed.scheme not in ("http", "https") or not IMAGE_HOSTS.fullmatch(
                parsed.netloc
            ):
                return
            url = parsed._replace(scheme="https", fragment="").geturl()
            if parsed.netloc.endswith(".hdslb.com"):
                url += "@320w_180h_1c.webp"
            async with slots:
                image = await client.fetch(url, ttl=1800, cover=True)
            section.items[index] = replace(item, cover=image)
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, TimeoutError):
            return

    try:
        async with asyncio.timeout(5):
            await asyncio.gather(
                *(
                    attach(section, i)
                    for section in sections
                    if section.key not in profile.options
                    or profile.options[section.key].covers
                    for i, item in enumerate(section.items)
                    if isinstance(item.cover_url, str) and item.cover_url
                )
            )
    except TimeoutError:
        return
