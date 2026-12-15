"""Official miHoYo announcements and Bilibili viewing feeds."""

from datetime import datetime, timedelta

from ..models import CST, FeedItem, normalize_title


def parse_announcements(
    data: dict, game: str, now: datetime
) -> list[tuple[datetime, FeedItem]]:
    """Select recent official posts for one game.

    Args:
        data: Miyoushe news response.
        game: Name of the requested game.
        now: Issue time in UTC+8.

    Returns:
        Dated posts for interleaving with other games.
    """
    if data["retcode"] != 0:
        raise ValueError("Unavailable game news")
    posts = []
    for row in data["data"]["list"]:
        post = row["post"]
        stamp = datetime.fromtimestamp(int(post["created_at"]), CST)
        if timedelta(0) <= now - stamp < timedelta(days=14):
            posts.append(
                (
                    stamp,
                    FeedItem(
                        normalize_title(post["subject"]),
                        f"{game}  ·  {stamp:%m/%d %H:%M}",
                        normalize_title(
                            row.get("text_summary") or post.get("content") or ""
                        ),
                        (post.get("images") or [""])[0],
                    ),
                )
            )
    return posts


def parse_popular(data: dict, now: datetime, *, plays: int = 0) -> list[FeedItem]:
    """Preserve Bilibili's ranking for public videos.

    Args:
        data: Popular video response.
        plays: Minimum play count in ten-thousands.
        now: Issue timestamp.

    Returns:
        Ranked titles with category and play count.
    """
    return [
        FeedItem(
            normalize_title(v["title"]),
            f"{v['tname']}  ·  {v['stat']['view'] / 10000:.1f} 万播放",
            normalize_title(v.get("owner", {}).get("name", "")),
            v.get("pic") or "",
        )
        for v in data["data"]["list"]
        if v["pubdate"] <= now.timestamp() and v["stat"]["view"] >= plays * 10000
    ]


def parse_timeline(
    data: dict, now: datetime, *, pending: bool = False
) -> list[FeedItem]:
    """Include only the current day's episode slots.

    Args:
        data: Bilibili episode schedule.
        pending: Only include episodes yet to air.
        now: Issue time in UTC+8.

    Returns:
        Episode times and any delay notices.
    """
    return [
        FeedItem(
            normalize_title(ep["title"]),
            f"{ep['pub_time']}  ·  {ep['pub_index']}"
            + ("  ·  延期" if ep["delay"] else ""),
            cover_url=ep.get("ep_cover") or ep.get("cover") or "",
        )
        for day in data["result"]
        if day["date"] == now.strftime("%m-%d")
        for ep in day["episodes"]
        if not pending or not ep.get("published")
    ]
