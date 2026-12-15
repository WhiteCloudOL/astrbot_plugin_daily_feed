import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

from defusedxml.ElementTree import fromstring

from ..models import CST, FeedItem, normalize_title

CHINA = "https://www.chinanews.com.cn/rss/"
RSS = {
    "news": [CHINA + "importnews.xml", CHINA + "scroll-news.xml"],
    "finance": [CHINA + "finance.xml"],
    "sports": [CHINA + "sports.xml"],
    "ai": ["https://www.qbitai.com/feed", "https://www.ithome.com/rss/"],
    "tech": ["https://www.ithome.com/rss/"],
}
AI = re.compile(
    r"(?<![a-z])ai(?![a-z])|人工智能|智能体|机器学习|大模型|生成式|具身智能|深度学习|多模态|算力|机器人|推理模型|openai|chatgpt|deepseek|gemini|claude|gpt-|千问|豆包|智谱|kimi|通义|文心一言|anthropic|llm|大语言模型",
    re.I,
)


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
    result = []
    for node in channel.findall("item"):
        title = normalize_title(node.findtext("title", ""))
        try:
            stamp = parsedate_to_datetime(node.findtext("pubDate", "")).astimezone(CST)
        except (TypeError, ValueError, OverflowError):
            continue
        if not title or stamp > now:
            continue
        if key in {"ai", "tech"}:
            if now - stamp > timedelta(days=3):
                continue
            if key == "ai" and source != "量子位" and not AI.search(title):
                continue
            if re.search("京东|领券|优惠券|手慢无|天猫|百亿补贴|广告推广", title):
                continue
        elif stamp.date() != now.date():
            continue
        label = stamp.strftime("%H:%M" if stamp.date() == now.date() else "%m/%d %H:%M")
        if key in {"ai", "tech"}:
            label = f"{source}  ·  {label}"
        result.append((stamp, FeedItem(title, label)))
    return result
