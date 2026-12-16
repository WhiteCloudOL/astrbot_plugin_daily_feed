"""Draw small forecast symbols locally for both color themes."""

import math

from PIL import Image, ImageDraw

from ..models import WeatherCard
from .fonts import FontBook


def weather_icon(condition: str, background: str) -> Image.Image:
    """Draw the most relevant condition at high resolution for antialiasing.

    Args:
        condition: Combined daylight and nighttime forecast.
        background: Card background color.

    Returns:
        A square illustration that fits the story row.
    """
    image = Image.new("RGB", (336, 336), background)
    draw = ImageDraw.Draw(image)
    rain = "雨" in condition
    snow = "雪" in condition
    thunder = "雷" in condition
    fog = any(c in condition for c in "霾雾沙尘")
    cloudy = rain or snow or thunder or fog or "云" in condition or "阴" in condition
    night = condition.startswith("夜间")
    if condition == "温度":
        draw.rounded_rectangle((135, 32, 201, 246), 32, "#91bdf4")
        draw.ellipse((103, 180, 233, 310), "#91bdf4")
        draw.rounded_rectangle((152, 105, 184, 250), 16, "#ff886a")
        draw.ellipse((123, 200, 213, 290), "#ff886a")
    elif not cloudy or "晴" in condition or "云" in condition:
        x, y, r = (110, 112, 61) if cloudy else (166, 164, 89)
        if night:
            draw.ellipse((x - r, y - r, x + r, y + r), "#ffcd63")
            draw.ellipse((x - r // 3, y - r - 25, x + r + 16, y + r - 32), background)
        else:
            for i in range(12):
                a = i * math.pi / 6
                dx, dy = math.cos(a), math.sin(a)
                draw.line(
                    (
                        x + dx * (r + 17),
                        y + dy * (r + 17),
                        x + dx * (r + 42),
                        y + dy * (r + 42),
                    ),
                    "#ffb044",
                    15,
                )
            draw.ellipse((x - r, y - r, x + r, y + r), "#ffcb53")
    if cloudy:
        y = 198 if rain or snow or thunder or fog else 256
        color = "#8eb2e0" if rain or thunder else "#b8d8fa"
        draw.rounded_rectangle((31, y - 110, 306, y), 55, color)
        draw.ellipse((96, y - 173, 254, y - 15), color)
        draw.arc((115, y - 153, 234, y - 34), 200, 275, "#e8f6ff", 13)
        if thunder:
            draw.polygon(
                [
                    (157, 176),
                    (219, 176),
                    (177, 231),
                    (213, 231),
                    (125, 314),
                    (151, 248),
                    (116, 248),
                ],
                "#ffac34",
            )
        elif snow:
            for x in (83, 168, 253):
                for angle in (0, math.pi / 3, 2 * math.pi / 3):
                    dx, dy = 32 * math.cos(angle), 32 * math.sin(angle)
                    draw.line((x - dx, 260 - dy, x + dx, 260 + dy), "#56a8e6", 10)
        elif rain:
            for x in (102, 181, 260):
                draw.rounded_rectangle((x - 16, 224, x + 4, 282), 10, "#4c9df3")
        elif fog:
            for i in range(2):
                draw.rounded_rectangle(
                    (49 + 32 * i, 223 + 37 * i, 281 - 32 * i, 241 + 37 * i),
                    9,
                    "#88aabd",
                )
    return image.resize((112, 112), Image.Resampling.LANCZOS)


def render_weather(
    card: WeatherCard, width: int, dark: bool, font: FontBook
) -> Image.Image:
    """Compose a city with separate forecast, observation and optional metrics.

    Args:
        card: Validated weather fields for one station.
        width: Printable column width.
        dark: Use the night palette.
        font: Shared newspaper font loader.

    Returns:
        Measured row, with no placeholders for hidden or missing values.
    """
    background, ink, muted, accent, live, panel = (
        ("#273d5e", "#f2f7ff", "#b9cdea", "#9ec9ff", "#8de8d6", "#214b55")
        if dark
        else ("#eef6ff", "#223553", "#526c8e", "#255fae", "#097e73", "#d9f7ee")
    )
    # Flow label/value pairs together. Long wind descriptions need extra width.
    rows = []
    used = 0
    for label, value in card.metrics:
        label_width = round(font.measure(label, 23)) + 12
        length = label_width + round(font.measure(value, 26))
        if (
            not rows
            or used + length > width - 48
            or (label == "日出" and used > width - 370)
        ):
            rows.append([])
            used = 0
        rows[-1].append((label, value, label_width, length))
        used += length + 32
    height = 158 + (20 + len(rows) * 46 if rows else 0)
    image = Image.new("RGB", (width, height), "#202f4a" if dark else "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), 26, background)
    x = 24
    if card.symbol:
        image.paste(weather_icon(card.symbol, background), (14, 23))
        x = 142
    edge = width - (262 if card.current else 26)
    if card.current:
        draw.rounded_rectangle((width - 240, 16, width - 16, 142), 21, panel)
        draw.ellipse((width - 206, 44, width - 194, 56), live)
        font.draw(
            draw,
            (width - 116, 50),
            "实况  " + card.observed,
            live,
            25,
            True,
            anchor="mm",
        )
        font.draw(draw, (width - 128, 100), card.current, live, 49, True, anchor="mm")
    city_size = 38
    while city_size > 22 and font.measure(card.city, city_size) > edge - x - 115:
        city_size -= 1
    font.draw(draw, (x, 47), card.city, ink, city_size, True, anchor="lm")
    sky_x = x + round(font.measure(card.city, city_size)) + 20
    sky_size = 28
    while sky_size > 18 and font.measure(card.sky, sky_size) > edge - sky_x:
        sky_size -= 1
    sky = card.sky
    if font.measure(sky, sky_size) > edge - sky_x:
        sky = sky[: max(0, (edge - sky_x) // sky_size - 1)] + "…"
    font.draw(draw, (sky_x, 49), sky, muted, sky_size, anchor="lm")
    font.draw(draw, (x, 105), "今日", muted, 26, anchor="lm")
    range_text = card.temperatures or "温度暂缺"
    size = 44
    while size > 24 and font.measure(range_text, size) > edge - x - 67:
        size -= 1
    font.draw(draw, (x + 67, 104), range_text, accent, size, True, anchor="lm")
    if rows:
        draw.line((24, 155, width - 24, 155), "#425a79" if dark else "#d6e6fa", 2)
    for index, row in enumerate(rows):
        y = 188 + index * 46
        x = 24
        gap = min(90, (width - 48 - sum(r[3] for r in row)) // max(1, len(row) - 1))
        for label, value, offset, length in row:
            font.draw(draw, (x, y), label, muted, 23, anchor="lm")
            font.draw(draw, (x + offset, y), value, ink, 26, True, anchor="lm")
            x += length + gap
    return image
