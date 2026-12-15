from datetime import datetime

from ..models import CST, FeedItem, SteamDeal, normalize_title
from ..profiles import ColumnOptions


def _yuan(fen: int) -> str:
    return f"¥{fen // 100}.{fen % 100:02d}".removesuffix(".00")


def parse_steam(
    data: dict, now: datetime, options: ColumnOptions | None = None
) -> list[FeedItem]:
    """Accept current Steam China discounts and convert integer fen to yuan.

    Args:
        data: Featured categories response.
        options: Price ceiling, discount and sorting preferences.
        now: Issue time in UTC+8.

    Returns:
        Verified CNY deals.
    """
    options = options or ColumnOptions()
    result = []
    for game in data["specials"]["items"]:
        original = game.get("original_price")
        price = game.get("final_price")
        pct = game.get("discount_percent", 0)
        end = game.get("discount_expiration") or 0
        if (
            game.get("currency") != "CNY"
            or not game.get("discounted")
            or not isinstance(price, int)
            or not isinstance(original, int)
            or not 0 <= price < original
            or not isinstance(pct, int)
            or not isinstance(end, (int, float))
            or not 0 < pct <= 100
            or pct < options.discount
            or (options.price and price > options.price * 100)
            or (end and end <= now.timestamp())
        ):
            continue
        try:
            deadline = (
                datetime.fromtimestamp(end, CST).strftime("%m/%d %H:%M") if end else ""
            )
        except (ValueError, OverflowError, OSError):
            continue
        deal = SteamDeal(
            price=_yuan(price),
            original=_yuan(original),
            savings=_yuan(original - price),
            discount=f"-{pct}%",
            deadline=deadline,
        )
        result.append(
            (
                price,
                pct,
                FeedItem(
                    normalize_title(game["name"]),
                    f"{deal.price}   {deal.discount}"
                    + (f"  ·  {deal.deadline} 截止" if deal.deadline else ""),
                    f"原价 {deal.original}    立省 {deal.savings}",
                    game.get("large_capsule_image")
                    or game.get("header_image")
                    or game.get("small_capsule_image")
                    or "",
                    steam=deal,
                ),
            )
        )
    if options.sort == "price":
        result.sort(key=lambda row: row[0])
    elif options.sort == "discount":
        result.sort(key=lambda row: -row[1])
    return [item for _, _, item in result]


def parse_epic(
    data: dict, now: datetime, *, upcoming_enabled: bool = True
) -> list[FeedItem]:
    """Separate future promotions from active zero-price offers.

    Args:
        data: Epic China catalog response.
        upcoming_enabled: Include announced future promotions.
        now: Issue time in UTC+8.

    Returns:
        Active offers before upcoming promotions.
    """
    available, upcoming = [], []
    for game in data["data"]["Catalog"]["searchStore"]["elements"]:
        promo = game.get("promotions") or {}
        price = game.get("price", {}).get("totalPrice", {})
        title = normalize_title(game["title"])
        cover = next(
            (
                image["url"]
                for image in game.get("keyImages", [])
                if image.get("type") in {"OfferImageWide", "DieselStoreFrontWide"}
                and image.get("url")
            ),
            "",
        )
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
                                    f"预计 {end:%m/%d %H:%M} 结束",
                                    cover,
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
                            FeedItem(
                                title,
                                f"正在限免  ·  {end:%m/%d %H:%M} 截止",
                                f"原价 ¥{price['originalPrice'] / 100:.2f}   ·   {start:%m/%d} 开放领取",
                                cover,
                            )
                        )
    if not upcoming_enabled:
        return available
    return available + [item for _, item in sorted(upcoming, key=lambda pair: pair[0])]
