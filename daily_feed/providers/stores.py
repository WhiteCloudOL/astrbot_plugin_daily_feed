from datetime import datetime

from ..models import CST, FeedItem, normalize_title


def parse_steam(data: dict, now: datetime) -> list[FeedItem]:
    """Accept current Steam China discounts and convert integer fen to yuan.

    Args:
        data: Featured categories response.
        now: Issue time in UTC+8.

    Returns:
        Verified CNY deals.
    """
    result = []
    for game in data["specials"]["items"]:
        price = game.get("final_price")
        pct = game.get("discount_percent", 0)
        end = game.get("discount_expiration") or 0
        if (
            game.get("currency") != "CNY"
            or not game.get("discounted")
            or not isinstance(price, int)
            or not 0 <= price < game.get("original_price", 0)
            or not 0 < pct <= 100
            or (end and end <= now.timestamp())
        ):
            continue
        money = f"{price // 100}.{price % 100:02d}".removesuffix(".00")
        deadline = (
            datetime.fromtimestamp(end, CST).strftime("  ·  %m/%d %H:%M 截止")
            if end
            else ""
        )
        result.append(
            FeedItem(normalize_title(game["name"]), f"¥{money}   -{pct}%{deadline}")
        )
    return result


def parse_epic(data: dict, now: datetime) -> list[FeedItem]:
    """Separate future promotions from active zero-price offers.

    Args:
        data: Epic China catalog response.
        now: Issue time in UTC+8.

    Returns:
        Active offers before upcoming promotions.
    """
    available, upcoming = [], []
    for game in data["data"]["Catalog"]["searchStore"]["elements"]:
        promo = game.get("promotions") or {}
        price = game.get("price", {}).get("totalPrice", {})
        title = normalize_title(game["title"])
        mystery = "mystery game" in title.lower()
        for group in ("promotionalOffers", "upcomingPromotionalOffers"):
            for bundle in promo.get(group, []):
                for offer in bundle["promotionalOffers"]:
                    if offer["discountSetting"].get("discountPercentage") != 0:
                        continue
                    start = datetime.fromisoformat(offer["startDate"]).astimezone(CST)
                    end = datetime.fromisoformat(offer["endDate"]).astimezone(CST)
                    if end <= start or end <= now:
                        continue
                    if start > now:
                        upcoming.append(
                            (
                                start,
                                FeedItem(
                                    "神秘游戏" if mystery else title,
                                    f"限免预告  ·  {start:%m/%d %H:%M} 开始",
                                ),
                            )
                        )
                    elif (
                        group == "promotionalOffers"
                        and not mystery
                        and price.get("discountPrice") == 0
                        and price.get("originalPrice", 0) > 0
                        and price.get("currencyCode") == "CNY"
                    ):
                        available.append(
                            FeedItem(title, f"正在限免  ·  {end:%m/%d %H:%M} 截止")
                        )
    return available + [item for _, item in sorted(upcoming, key=lambda pair: pair[0])]
