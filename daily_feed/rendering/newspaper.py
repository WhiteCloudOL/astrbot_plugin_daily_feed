"""Typeset one responsive PNG using the plugin's offline font family."""

import math
import re
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from itertools import combinations, groupby
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from ..catalog import COLUMNS
from ..models import FeedSection

ASSETS = Path(__file__).resolve().parents[2] / "assets"
COLUMN = 796
GUTTER = 80
MARGIN = 60
HEADER = 288
FOOTER = 106


@dataclass
class _Story:
    title: list[str]
    detail: list[str]
    note: str
    cover: Image.Image | None

    @property
    def height(self) -> int:
        return (
            max(
                112 if self.cover else 0,
                len(self.title) * 44 + len(self.detail) * 35 + (37 if self.note else 0),
            )
            + 44
        )


@dataclass
class _Block:
    key: str
    stories: list[_Story]
    continued: bool = False

    @property
    def height(self) -> int:
        return 112 + sum(row.height for row in self.stories)


def _columns(blocks: list[_Block]) -> list[list[_Block]]:
    """Find a balanced newspaper layout without changing the reading order."""
    heights = [block.height for block in blocks]
    # Tall editions can break within a section. Balance the rows instead of
    # adding large horizontal gaps to force the canvas into landscape.
    total = sum(heights)
    target = max(1150, math.ceil(math.sqrt(total * (COLUMN + GUTTER) / 1.55)) - 140)
    if max(heights) > target * 1.25 or total > 19500:
        rows = [(b.key, i, row) for b in blocks for i, row in enumerate(b.stories)]
        # Minimize the sum of squared height deviations over every column,
        # including the last one. Prefer section boundaries on near ties.
        costs = [0] + [math.inf] * len(rows)
        starts = [0] * (len(rows) + 1)
        for end in range(1, len(rows) + 1):
            used = 0
            for start in range(end - 1, -1, -1):
                key, index, story = rows[start]
                if start == end - 1 or key != rows[start + 1][0]:
                    used += 112
                used += story.height
                if used > target * 1.4:
                    break
                if start == 0 and end == len(rows):
                    continue
                cost = costs[start] + (used - target) ** 2 + (180**2 if index else 0)
                if cost < costs[end]:
                    costs[end] = cost
                    starts[end] = start
        end = len(rows)
        columns = []
        while end:
            group = []
            for key, index, story in rows[starts[end] : end]:
                if not group or not index:
                    group.append(_Block(key, [], bool(index)))
                group[-1].stories.append(story)
            columns.append(group)
            end = starts[end]
        return columns[::-1]
    if len(blocks) == 1:
        first = blocks[0]
        if len(first.stories) == 1:
            return [blocks]
        mid = (len(first.stories) + 1) // 2
        return [
            [_Block(first.key, first.stories[:mid])],
            [_Block(first.key, first.stories[mid:], True)],
        ]
    best_score = math.inf
    best = []
    # At most 13 sections, so every possible break between sections is cheap.
    for count in range(2, min(len(blocks), 6) + 1):
        width = 2 * MARGIN + count * COLUMN + (count - 1) * GUTTER
        for breaks in combinations(range(1, len(blocks)), count - 1):
            stops = (0, *breaks, len(blocks))
            spans = list(zip(stops, stops[1:]))
            totals = [sum(heights[start:end]) for start, end in spans]
            tallest = max(totals)
            ratio = width / (HEADER + FOOTER + tallest)
            imbalance = sum((1 - height / tallest) ** 2 for height in totals) / count
            score = abs(math.log(ratio / 1.62)) + imbalance + max(0, 1.22 - ratio) * 4
            if score < best_score:
                best_score = score
                best = [blocks[start:end] for start, end in spans]
    return best


class NewspaperRenderer:
    """Measure all lines before allocating the final canvas."""

    def __init__(self, theme: str):
        self.dark = theme == "night"
        if self.dark:
            (
                self.paper,
                self.card,
                self.ink,
                self.muted,
                self.rule,
                self.accent,
                self.sky,
            ) = (
                "#151f37",
                "#202f4a",
                "#f5f7ff",
                "#b3c2de",
                "#0f1930",
                "#ffab90",
                "#223754",
            )
        else:
            (
                self.paper,
                self.card,
                self.ink,
                self.muted,
                self.rule,
                self.accent,
                self.sky,
            ) = (
                "#f2f5ff",
                "#ffffff",
                "#223553",
                "#516582",
                "#dee6f6",
                "#db5652",
                "#d7efff",
            )
        self.fonts = {}
        self.widths = {}

    def _font(self, cjk: bool, size: int) -> ImageFont.FreeTypeFont:
        key = (cjk, size)
        if key not in self.fonts:
            self.fonts[key] = ImageFont.truetype(
                ASSETS / ("DroidSansFallbackFull.ttf" if cjk else "Roboto-Regular.ttf"),
                size,
            )
        return self.fonts[key]

    @staticmethod
    def _cjk(char: str) -> bool:
        return 0x2E80 <= ord(char) <= 0xFFFF

    def _measure(self, text: str, size: int) -> float:
        length = 0
        for c in text:
            if (c, size) not in self.widths:
                self.widths[c, size] = self._font(self._cjk(c), size).getlength(c)
            length += self.widths[c, size]
        return length

    def _line(
        self,
        x: int,
        y: int,
        text: str,
        size: int,
        color: str,
        bold: int = 0,
        right: bool = False,
    ):
        if right:
            x -= self._measure(text, size)
        for cjk, chars in groupby(text, self._cjk):
            run = "".join(chars)
            font = self._font(cjk, size)
            self.draw.text(
                (x, y), run, font=font, fill=color, anchor="lm", stroke_width=bold
            )
            x += font.getlength(run)

    def _wrap(self, text: str, size: int, width: int, maximum: int = 2) -> list[str]:
        lines = []
        current = ""
        used = 0
        for c in text:
            advance = self._measure(c, size)
            if used + advance > width:
                if len(lines) + 1 == maximum:
                    while current and self._measure(current + "…", size) > width:
                        current = current[:-1]
                    current += "…"
                    break
                carry = (
                    current[-1:]
                    if c in "，。？！：；、）】》”" or current[-1:] in "（《【“"
                    else ""
                )
                if (
                    c.isascii()
                    and c.isalnum()
                    and (word := re.search(r"[A-Za-z0-9]{1,14}$", current))
                ):
                    carry = word.group()
                lines.append(current[: len(current) - len(carry)].rstrip())
                current = carry
                used = self._measure(carry, size)
            current += c
            used += advance
        if lines and len(current) < 5 and len(lines[-1]) > 8:
            current = lines[-1][-5:] + current
            lines[-1] = lines[-1][:-5]
        lines.append(current.rstrip())
        return lines

    def _masthead(self, now: datetime, width: int):
        draw = self.draw
        compact = width < 1500
        horizon = HEADER - 46
        draw.rectangle((0, 0, width, horizon), self.sky)
        # Keep both text margins clear as the illustration grows with the page.
        start = 430 if compact else 490
        end = width - (310 if compact else 505)
        span = end - start
        center = start + round(span * 0.60)
        radius = 68 if compact else 88
        y = 148
        disk = "#ffdc9a" if self.dark else "#ff9263"
        draw.ellipse((center - radius, y - radius, center + radius, y + radius), disk)
        if self.dark:
            draw.ellipse(
                (
                    center - radius // 3,
                    y - radius - 22,
                    center + radius + 14,
                    y + radius - 34,
                ),
                self.sky,
            )
        else:
            for i in range(7):
                angle = math.pi * (1.12 + i * 0.125)
                dx, dy = math.cos(angle), math.sin(angle)
                inner, outer = radius + 14, radius + 31
                draw.line(
                    (
                        center + inner * dx,
                        y + inner * dy,
                        center + outer * dx,
                        y + outer * dy,
                    ),
                    "#ffb06d",
                    6,
                )

        if not compact:
            for position, top, length in [
                (0.14, 114, 108),
                (0.23, 86, 76),
                (0.82, 118, 127),
            ]:
                x = start + round(span * position)
                draw.rounded_rectangle(
                    (x, top, x + length, top + 12),
                    6,
                    "#405679" if self.dark else "#ffffff",
                )
            for position, top, size in [
                (0.07, 76, 11),
                (0.37, 118, 16),
                (0.77, 60, 13),
                (0.95, 164, 10),
            ]:
                x = start + round(span * position)
                draw.polygon(
                    [
                        (x, top - size),
                        (x + size, top),
                        (x, top + size),
                        (x - size, top),
                    ],
                    disk if self.dark else "#79a4df",
                )

        # Layer smooth arcs beneath the disk, echoing the sunrise logo.
        colors = (
            ("#425795", "#315e82", "#254868")
            if self.dark
            else ("#b9ccff", "#87dbc9", "#6798db")
        )
        for i, color in enumerate(colors):
            points = []
            for x in range(start, end, 2):
                t = (x - start) / span
                amplitude = math.sin(math.pi * t) ** 1.25
                wave = math.sin(math.tau * (t * 1.55 + i * 0.32))
                points.append(
                    (x, horizon - round(amplitude * (93 - 25 * i + 24 * wave)))
                )
            draw.polygon([(start, horizon), *points, (end, horizon)], fill=color)

        x = MARGIN
        for i, color in enumerate(("#ff996a", "#71cbb5", "#729df0")):
            left = x + 5 + i * 24
            draw.ellipse((left, 52, left + 15, 67), color)
        self._line(x + 92, 59, "D A I L Y    F E E D", 26, self.muted, 1)
        self._line(x, 143, "朝闻日报", 82 if compact else 91, self.ink, 3)

        w = 254 if compact else 450
        x = width - MARGIN - w
        self._line(x, 91, f"{now:%Y . %m . %d}", 38 if compact else 49, self.ink, 1)
        self._line(
            x + 2, 157, f"{now:%H:%M}   北京时间", 25 if compact else 28, self.muted
        )
        if not compact:
            draw.rounded_rectangle((x + 316, 60, x + 450, 124), 32, self.card)
            self._line(
                x + 338, 91, "星期" + "一二三四五六日"[now.weekday()], 30, self.ink, 1
            )

    def _draw_block(self, block: _Block, x: int, y: int, extra: int) -> int:
        name, source = COLUMNS[block.key]
        if block.continued:
            name += "  ·  续"
        tint = {
            "weather": "#fff0c8",
            "news": "#dfedff",
            "ai": "#eee5ff",
            "digital": "#d9f5fa",
            "steam": "#d9f6ec",
            "epic": "#ffe4d6",
            "games": "#ffdfec",
            "dev": "#e1e5ff",
            "tech": "#dcedff",
            "finance": "#d7f7e9",
            "sports": "#ffedc6",
            "bili": "#ffe0ec",
            "anime": "#efe5ff",
        }[block.key]
        bottom = y + block.height + extra * len(block.stories) - 36
        box = (x - 25, y - 17, x + COLUMN + 25, bottom)
        self.draw.rounded_rectangle(
            (x - 25, y - 10, x + COLUMN + 25, bottom + 7), 32, self.rule
        )
        self.draw.rounded_rectangle(box, 32, self.card)
        self.draw.rounded_rectangle(
            (x - 25, y - 17, x + COLUMN + 25, y + 68),
            32,
            tint,
            corners=(True, True, False, False),
        )
        with Image.open(ASSETS / "icons" / f"{block.key}.png") as icon:
            self.draw.ellipse((x - 5, y - 4, x + 55, y + 56), "#ffffff")
            symbol = icon.resize((42, 42), Image.Resampling.LANCZOS)
            self.canvas.paste(symbol, (x + 4, y + 5), symbol)
        self._line(x + 72, y + 24, name, 39, "#273650", 1)
        self._line(x + COLUMN, y + 26, source, 24, "#485879", right=True)
        y += 72
        for i, row in enumerate(block.stories):
            if i:
                self.draw.line(
                    (x, y, x + COLUMN, y), "#364663" if self.dark else "#e9edf6", 2
                )
            y += 22 + extra // 2
            top = y
            if row.cover:
                self.canvas.paste(
                    row.cover,
                    (x + COLUMN - 198, top + (row.height - 44 - 112) // 2),
                    self.cover_mask,
                )
            for line in row.title:
                self._line(x, y + 21, line, 32, self.ink, 0)
                y += 44
            for line in row.detail:
                self._line(x, y + 23, line, 25, self.muted)
                y += 35
            if row.note:
                self._line(
                    x,
                    y + 24,
                    row.note,
                    24,
                    self.accent if block.key in {"steam", "epic"} else self.muted,
                )
                y += 37
            y = top + row.height - 44 + 22 + extra - extra // 2
        return y + 40

    def render(self, sections: list[FeedSection], now: datetime) -> bytes:
        """Typeset one landscape PNG with balanced, ordered columns.

        Args:
            sections: Selected sections with their deduplicated stories.
            now: Issue time in UTC+8.

        Returns:
            A single image with every selected section.
        """
        blocks = []
        for section in sections:
            rows = []
            for item in section.items:
                cover = None
                if item.cover:
                    try:
                        with Image.open(
                            BytesIO(item.cover), formats=("JPEG", "PNG", "WEBP")
                        ) as original:
                            if original.width * original.height <= 9_000_000:
                                original.draft("RGB", (396, 224))
                                cover = ImageOps.fit(
                                    original.convert("RGB"),
                                    (198, 112),
                                    method=Image.Resampling.LANCZOS,
                                )
                    except (OSError, ValueError, Image.DecompressionBombError):
                        cover = None
                available = COLUMN - 220 if cover else COLUMN
                rows.append(
                    _Story(
                        self._wrap(item.title, 32, available, 3),
                        self._wrap(
                            item.detail,
                            25,
                            available,
                            4 if section.key in {"ai", "digital"} else 3,
                        )
                        if item.detail
                        else [],
                        self._wrap(item.note, 24, available, 1)[0],
                        cover,
                    )
                )
            blocks.append(_Block(section.key, rows))
        columns = _columns(blocks)
        heights = [sum(block.height for block in col) for col in columns]
        body = max(heights)
        height = HEADER + body + FOOTER
        width = max(
            2 * MARGIN + len(columns) * COLUMN + (len(columns) - 1) * GUTTER,
            int(height * 1.25),
        )
        if len(columns) == 1:
            width = 1080
        # Compose one strip at a time to bound peak memory on large editions.
        scale = min(1.0, math.sqrt(22_000_000 / (width * height)))
        canvas = Image.new(
            "RGB", (round(width * scale), round(height * scale)), self.paper
        )
        self.cover_mask = Image.new("L", (198, 112))
        ImageDraw.Draw(self.cover_mask).rounded_rectangle((0, 0, 197, 111), 12, 255)

        def start_strip(w, h):
            self.canvas = Image.new("RGB", (w, h), self.paper)
            self.draw = ImageDraw.Draw(self.canvas)

        def finish_strip(x, y):
            piece = self.canvas
            if scale < 1:
                piece = piece.resize(
                    (round(piece.width * scale), round(piece.height * scale)),
                    Image.Resampling.LANCZOS,
                )
            canvas.paste(piece, (round(x * scale), round(y * scale)))

        start_strip(width, HEADER)
        self._masthead(now, width)
        finish_strip(0, 0)
        spacing = (width - 2 * MARGIN - len(columns) * COLUMN) // max(
            1, len(columns) - 1
        )
        for col, (group, used) in enumerate(zip(columns, heights, strict=True)):
            x = (
                MARGIN + col * (COLUMN + spacing)
                if len(columns) > 1
                else (width - COLUMN) // 2
            )
            start_strip(COLUMN + 56, body + 20)
            extra = min(
                105, (body - used) // sum(len(block.stories) for block in group)
            )
            y = 20
            for block in group:
                y = self._draw_block(block, 28, y, extra)
            finish_strip(x - 28, HEADER - 20)
        start_strip(width, FOOTER)
        self._line(MARGIN, 41, "朝闻日报    /    DAILY FEED", 24, self.muted, 1)
        for index, color in enumerate(
            ["#ffa792", "#ffcf6d", "#86d9be", "#83b8fa", "#b7a3ed"]
        ):
            x = width // 2 + (index - 2) * 34
            self.draw.ellipse((x - 8, 35, x + 8, 51), color)
        self._line(
            width - MARGIN,
            41,
            f"{len(sections)} 个栏目   ·   北京时间",
            24,
            self.muted,
            right=True,
        )
        finish_strip(0, height - FOOTER)
        if scale < 1:
            canvas = canvas.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
        buf = BytesIO()
        canvas.save(buf, "PNG", compress_level=3)
        return buf.getvalue()
