"""Steam offer cards for the landscape edition."""

from PIL import Image, ImageDraw

from ..models import FeedItem

COVER_SIZE = (246, 141)


def render_steam(
    item: FeedItem, cover: Image.Image | None, width: int, dark: bool, font, wrap
) -> Image.Image:
    """Measure and draw a complete offer, keeping its prices on the same line.

    Args:
        item: Steam item with the selected note and detail visibility.
        cover: Optional fitted store capsule.
        width: Printable column width.
        dark: Use the night palette.
        font: Shared newspaper font loader.
        wrap: Shared headline line breaker.

    Returns:
        A card that can flow to another column as one unit.
    """
    deal = item.steam
    assert deal is not None
    paper, background, ink, muted, price, badge, badge_text, savings = (
        (
            "#202f4a",
            "#223f50",
            "#f3f9ff",
            "#bdd0e1",
            "#8ef0d6",
            "#8ce8cd",
            "#163d43",
            "#ffbd97",
        )
        if dark
        else (
            "#ffffff",
            "#edf9f6",
            "#20344f",
            "#526b7b",
            "#077361",
            "#087864",
            "#ffffff",
            "#bd4b30",
        )
    )
    left = cover.width + 38 if cover else 24
    right = width - 24
    available = right - left
    lines = wrap(item.title, 32, available, 3, bold=True)
    # Keep the existing display switches independent. Closing both leaves
    # the title and optional artwork, without any empty pricing rows.
    show_price = bool(item.note)
    show_original = bool(item.detail)
    show_time = show_price and bool(deal.deadline)
    text_height = 42 * len(lines)
    if show_price:
        text_height += 62
    if show_original or show_time:
        text_height += 38
    height = max(text_height + 34, cover.height + 32 if cover else 0)
    image = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), 22, background)
    if cover:
        mask = Image.new("L", cover.size)
        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, cover.width - 1, cover.height - 1), 14, 255
        )
        image.paste(cover, (16, (height - cover.height) // 2), mask)

    y = (height - text_height) // 2
    for line in lines:
        draw.text((left, y + 20), line, ink, font(32, True), anchor="lm")
        y += 42
    if show_price:
        center = y + 31
        badge_width = round(font(28, True).getlength(deal.discount)) + 32
        draw.rounded_rectangle(
            (left, center - 22, left + badge_width, center + 22), 12, badge
        )
        draw.text(
            (left + badge_width // 2, center),
            deal.discount,
            badge_text,
            font(28, True),
            anchor="mm",
        )
        x = left + badge_width + 18
        current = "免费" if deal.price == "¥0" else deal.price
        original_width = (
            round(font(26).getlength(deal.original)) + 16 if show_original else 0
        )
        size = 44
        while (
            size > 26
            and font(size, True).getlength(current) > right - x - original_width
        ):
            size -= 1
        draw.text((x, center), current, price, font(size, True), anchor="lm")
        if show_original:
            x += round(font(size, True).getlength(current)) + 16
            draw.text((x, center + 3), deal.original, muted, font(26), anchor="lm")
            draw.line(
                (x - 2, center + 4, x + original_width - 14, center + 4), muted, 2
            )
        y += 62
    if show_original:
        label = f"立省 {deal.savings}"
        if not show_price:
            label = f"原价 {deal.original}    " + label
        draw.text((left, y + 19), label, savings, font(25, True), anchor="lm")
    if show_time:
        label = f"{deal.deadline} 截止"
        start = right - round(font(24).getlength(label)) if show_original else left + 34
        x = start - 22
        cy = y + 19
        draw.ellipse((x - 11, cy - 11, x + 11, cy + 11), outline=muted, width=2)
        draw.line((x, cy - 6, x, cy, x + 5, cy + 3), muted, 2)
        draw.text((start, cy), label, muted, font(24), anchor="lm")
    return image
