"""Typeset one responsive JPEG using the plugin's offline font family."""

import math
import re
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from ..catalog import COLUMNS
from ..models import FeedSection
from .steam import COVER_SIZE, render_steam
from .weather import render_weather

ASSETS = Path(__file__).resolve().parents[2] / "assets"
COLUMN = 796
GUTTER = 80
MARGIN = 60
HEADER = 288
FOOTER = 106
TITLE_SIZE, TITLE_STEP = 32, 46
DETAIL_SIZE, DETAIL_STEP = 26, 38
NOTE_SIZE, NOTE_STEP = 24, 40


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
                self.cover.height if self.cover else 0,
                len(self.title) * TITLE_STEP
                + len(self.detail) * DETAIL_STEP
                + (NOTE_STEP if self.note else 0),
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
    if len(blocks) == 1 and len(blocks[0].stories) == 1:
        return [blocks]
    # Score breaks between stories even if all sections could fit intact.
    total = sum(block.height for block in blocks)
    target = max(850, math.ceil(math.sqrt(total * (COLUMN + GUTTER) / 1.55)) - 140)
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
            slack = used - target
            penalty = slack**2
            if end == len(rows) and slack < 0:
                penalty *= 0.55
            cost = costs[start] + penalty + (108**2 if index else 0)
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

    def _font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        key = (size, bold)
        if key not in self.fonts:
            weight = 700 if bold else 400
            # Use the same glyph advances on hosts with and without libraqm.
            self.fonts[key] = ImageFont.truetype(
                ASSETS / "fonts" / f"LXGW975YuanSC-{weight}W.ttf",
                size,
                layout_engine=ImageFont.Layout.BASIC,
            )
        return self.fonts[key]

    def _line(
        self,
        x: int,
        y: int,
        text: str,
        size: int,
        color: str,
        *,
        bold: bool = False,
        right: bool = False,
    ):
        self.draw.text(
            (x, y),
            text,
            font=self._font(size, bold),
            fill=color,
            anchor="rm" if right else "lm",
        )

    def _wrap(
        self, text: str, size: int, width: int, maximum: int, *, bold: bool = False
    ) -> list[str]:
        font = self._font(size, bold)
        widths = self.widths.setdefault((size, bold), {})
        for char in text + "…":
            if char not in widths:
                widths[char] = font.getlength(char)

        # Break at Chinese characters or English words, keeping punctuation,
        # currency symbols and decimal parts attached to their neighbors.
        tokens = re.findall(
            r"[（《【“‘「(]?(?:[¥￥$]?[a-zA-Z0-9]+(?:[.,-][a-zA-Z0-9]+)*|.)[，。？！：；、）】》”’」.,!?;:%)]*",
            text,
        )
        lines = [[]]
        used = 0
        for token in tokens:
            length = sum(widths[c] for c in token)
            # Only break inside a word when it cannot fit on an empty line.
            for part in [token] if length <= width else token:
                if not lines[-1] and part.isspace():
                    continue
                advance = length if part == token else widths[part]
                if used + advance > width:
                    if len(lines) == maximum:
                        tail = "".join(lines[-1]).rstrip()
                        while tail and font.getlength(tail + "…") > width:
                            tail = tail[:-1]
                        lines[-1] = [tail.rstrip() + "…"]
                        return ["".join(line).rstrip() for line in lines]
                    lines.append([])
                    used = 0
                    if part.isspace():
                        continue
                lines[-1].append(part)
                used += advance

        # Avoid a final line with only a character or two.
        if len(lines) > 1:
            while len(lines[-2]) > 1 and used < width * 0.22:
                part = lines[-2][-1]
                advance = sum(widths[c] for c in part)
                if used + advance > width * 0.55:
                    break
                lines[-1].insert(0, lines[-2].pop())
                used += advance
        return ["".join(line).strip() for line in lines]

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
        self._line(x + 92, 59, "D A I L Y    F E E D", 26, self.muted, bold=True)
        self._line(x, 143, "朝闻日报", 82 if compact else 91, self.ink, bold=True)

        w = 254 if compact else 450
        x = width - MARGIN - w
        self._line(
            x, 91, f"{now:%Y . %m . %d}", 38 if compact else 49, self.ink, bold=True
        )
        self._line(
            x + 2, 157, f"{now:%H:%M}   北京时间", 25 if compact else 28, self.muted
        )
        if not compact:
            draw.rounded_rectangle((x + 316, 60, x + 450, 124), 32, self.card)
            self._line(
                x + 338,
                91,
                "星期" + "一二三四五六日"[now.weekday()],
                30,
                self.ink,
                bold=True,
            )

    def _draw_block(
        self, block: _Block, x: int, y: int, extra: int, padding: int
    ) -> int:
        name, source = COLUMNS[block.key]
        if block.key == "games" and self.game_sources:
            source = self.game_sources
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
        bottom = y + block.height + extra * len(block.stories) + padding - 36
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
        self._line(x + 72, y + 24, name, 39, "#273650", bold=True)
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
                    (
                        x + COLUMN - row.cover.width,
                        top + (row.height - 44 - row.cover.height) // 2,
                    ),
                    self.cover_mask if row.cover.width == 198 else None,
                )
            for line in row.title:
                self._line(x, y + 22, line, TITLE_SIZE, self.ink, bold=True)
                y += TITLE_STEP
            for line in row.detail:
                self._line(x, y + 23, line, DETAIL_SIZE, self.muted)
                y += DETAIL_STEP
            if row.note:
                self._line(
                    x,
                    y + 24,
                    row.note,
                    NOTE_SIZE,
                    self.accent if block.key == "epic" else self.muted,
                )
                y += NOTE_STEP
            y = top + row.height - 44 + 22 + extra - extra // 2
        return y + 40

    def render(self, sections: list[FeedSection], now: datetime) -> bytes:
        """Typeset one landscape JPEG with balanced, ordered columns.

        Args:
            sections: Selected sections with their deduplicated stories.
            now: Issue time in UTC+8.

        Returns:
            A single image with every selected section.
        """
        blocks = []
        self.game_sources = ""
        for section in sections:
            if section.key == "games":
                sources = dict.fromkeys(
                    "游民星空"
                    if "gamersky.com/" in item.article_url
                    else "17173"
                    if "17173.com/" in item.article_url
                    else "GameHOT 二游区"
                    for item in section.items
                )
                self.game_sources = " / ".join(sources)
            rows = []
            for item in section.items:
                if item.weather:
                    card = render_weather(item.weather, COLUMN, self.dark, self._font)
                    rows.append(_Story([], [], "", card))
                    continue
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
                                    COVER_SIZE if item.steam else (198, 112),
                                    method=Image.Resampling.LANCZOS,
                                )
                    except (OSError, ValueError, Image.DecompressionBombError):
                        cover = None
                if item.steam:
                    card = render_steam(
                        item, cover, COLUMN, self.dark, self._font, self._wrap
                    )
                    rows.append(_Story([], [], "", card))
                    continue
                available = COLUMN - cover.width - 22 if cover else COLUMN
                rows.append(
                    _Story(
                        self._wrap(item.title, TITLE_SIZE, available, 3, bold=True),
                        self._wrap(
                            item.detail,
                            DETAIL_SIZE,
                            available,
                            4 if section.key in {"ai", "digital"} else 3,
                        )
                        if item.detail
                        else [],
                        self._wrap(item.note, NOTE_SIZE, available, 1)[0],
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
        long_edge = 2560 if len(columns) <= 5 else 3072
        scale = min(1.0, long_edge / max(width, height))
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
            # Spread a little breathing room across rows and leave any remaining
            # space inside the bottom card. The last column ends naturally.
            gap = body - used if col < len(columns) - 1 else 0
            count = sum(len(block.stories) for block in group)
            extra = min(26, gap // count)
            y = 20
            for block in group:
                padding = gap - extra * count if block is group[-1] else 0
                y = self._draw_block(block, 28, y, extra, padding)
            finish_strip(x - 28, HEADER - 20)
        start_strip(width, FOOTER)
        self._line(MARGIN, 41, "朝闻日报    /    DAILY FEED", 24, self.muted, bold=True)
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
        # Keep small colored glyphs sharp. Only lower quality for dense issues.
        budget = 1536 * 1024
        quality = 86
        while True:
            buf = BytesIO()
            canvas.save(buf, "JPEG", quality=quality, subsampling=0, optimize=True)
            if buf.tell() <= budget:
                return buf.getvalue()
            if quality > 76:
                quality -= 5
            else:
                ratio = math.sqrt(budget / buf.tell()) * 0.97
                canvas = canvas.resize(
                    (int(canvas.width * ratio), int(canvas.height * ratio)),
                    Image.Resampling.LANCZOS,
                )
