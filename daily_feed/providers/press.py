import json
import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

from defusedxml.ElementTree import fromstring

from ..models import CST, FeedItem, normalize_title

CHINA = "https://www.chinanews.com.cn/rss/"
AIHOT = "https://aihot.news/api/v1/items?mode=all&window=24h&by=timeline&limit=30"
RSS = {
    "news": [CHINA + "importnews.xml", CHINA + "scroll-news.xml"],
    "finance": [CHINA + "finance.xml"],
    "sports": [CHINA + "sports.xml"],
    "ai": [AIHOT, "https://aihot.news/feed.xml"],
    "tech": ["https://www.solidot.org/index.rss", "https://sspai.com/feed"],
    "digital": [
        "https://rss.mydrivers.com/rss.aspx?Tid=1",
        "https://www.expreview.com/rss.php",
        "https://www.ifanr.com/feed",
    ],
    "dev": ["https://juejin.cn/rss"],
}

PRODUCTS = (
    re.compile(
        r"显卡|主板|处理器|机箱|内存条|固态|硬盘|散热|风冷|液冷|水冷|电源|装机|DDR[45]|DIY|SSD|英伟达|锐龙|酷睿|RTX|Radeon|CPU|GPU",
        re.I,
    ),
    re.compile(
        r"手机|折叠屏|安卓|影像旗舰|iPhone|Pura|小米\s*\d|Mate\s*\d|Redmi|一加|荣耀\s*\d|iQOO|vivo|OPPO|Pixel|Galaxy\s*[SZ]",
        re.I,
    ),
    re.compile(
        r"电脑|笔记本|轻薄本|游戏本|迷你主机|掌机|显示器|平板|Mac(?:Book| mini| Studio)|iPad|ThinkPad|键盘|鼠标|耳机|相机|手表|路由器|NAS|Apple Watch",
        re.I,
    ),
)


def product_family(title: str) -> str | None:
    """Identify the most specific product family for a digital headline.

    Args:
        title: Article title.

    Returns:
        Category label, or None for an unrelated headline.
    """
    for name, pattern in zip(("DIY 硬件", "手机", "电脑与外设"), PRODUCTS, strict=True):
        if pattern.search(title):
            return name
    return None


def parse_aihot(raw: bytes, now: datetime) -> list[tuple[datetime, FeedItem]]:
    """Read AIHOT by original publication time, ignoring late discoveries.

    Args:
        raw: AIHOT timeline JSON.
        now: Issue timestamp.

    Returns:
        Entries published during the last 24 hours.
    """
    rows = []
    for item in json.loads(raw)["items"]:
        try:
            stamp = datetime.fromisoformat(item["publishedAt"]).astimezone(CST)
        except (KeyError, TypeError, ValueError):
            continue
        if not timedelta(0) <= now - stamp < timedelta(days=1):
            continue
        name = normalize_title((item.get("source") or {}).get("name") or "").split(
            "（"
        )[0][:27]
        category = {
            "paper": "研究",
            "ai-models": "模型",
            "ai-products": "产品",
            "industry": "行业",
            "opinion": "观点",
        }.get(item.get("category"), "动态")
        label = stamp.strftime("%H:%M" if stamp.date() == now.date() else "%m/%d %H:%M")
        rows.append(
            (
                stamp,
                FeedItem(
                    normalize_title(item["title"]),
                    f"{category}  ·  {name or 'AIHOT'}  ·  {label}",
                    normalize_title(item.get("summary") or ""),
                ),
            )
        )
    return rows


def parse_articles(
    raw: bytes, key: str, now: datetime
) -> list[tuple[datetime, FeedItem]]:
    """Filter publisher headlines by edition date and section.

    Args:
        raw: RSS document bytes.
        key: Section identifier.
        now: Issue time in UTC+8.

    Returns:
        Timestamped entries in editorial order.
    """
    channel = fromstring(raw).find("channel")
    source = channel.findtext("title", "")
    source = source.split("–")[0].split("_")[0]
    result = []
    for node in channel.findall("item"):
        title = normalize_title(node.findtext("title", ""))
        try:
            date = node.findtext("pubDate", "")
            stamp = (
                datetime.fromisoformat(date).replace(tzinfo=CST)
                if source == "快科技资讯"
                else parsedate_to_datetime(date).astimezone(CST)
            )
        except (TypeError, ValueError, OverflowError):
            continue
        if not title or stamp > now:
            continue
        if key in {"ai", "tech", "digital", "dev"}:
            if now - stamp >= timedelta(hours=24):
                continue
            if key == "digital" and not product_family(title):
                continue
            if re.search("领券|优惠券|手慢无|天猫|百亿补贴|广告推广|促销价", title):
                continue
        elif stamp.date() != now.date():
            continue
        label = stamp.strftime("%H:%M" if stamp.date() == now.date() else "%m/%d %H:%M")
        if key in {"ai", "tech", "digital", "dev"}:
            label = f"{source.removesuffix('资讯')}  ·  {label}"
        excerpt = normalize_title(node.findtext("description", "").split("</p>", 1)[0])
        excerpt = excerpt.split("#欢迎关注")[0].replace("###", "").strip()
        excerpt = re.sub(
            r"^(?:中新(?:社|网).{0,18}?\d+月\d+日电(?:\s*[（(][^）)]{1,36}[）)])?|快科技\s*\d+\s*月\s*\d+\s*日消息)[，、：\s]*",
            "",
            excerpt,
        )
        if excerpt.startswith(title):
            excerpt = excerpt[len(title) :].lstrip("，。：、 ")
        if len(excerpt) < 8 or excerpt in title:
            excerpt = ""
        photo = (
            re.search(
                r'<img[^>]+src="(https?://[^"]+)"', node.findtext("description", "")
            )
            if key == "digital"
            else None
        )
        result.append(
            (stamp, FeedItem(title, label, excerpt, photo.group(1) if photo else ""))
        )
    return result
