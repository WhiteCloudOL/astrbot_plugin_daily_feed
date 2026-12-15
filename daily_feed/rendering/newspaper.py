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
HEADER = 272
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
    if len(blocks) == 1:
        first = blocks[0]
        if len(first.stories) == 1:
            return [blocks]
        mid = (len(first.stories) + 1) // 2
        return [
            [_Block(first.key, first.stories[:mid])],
            [_Block(first.key, first.stories[mid:], True)],
        ]
    heights = [block.height for block in blocks]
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
            self.paper, self.ink, self.muted, self.rule, self.accent, self.sky = (
                "#101f31",
                "#f3f1e9",
                "#a7b8cd",
                "#30475c",
                "#ff9968",
                "#1b3448",
            )
        else:
            self.paper, self.ink, self.muted, self.rule, self.accent, self.sky = (
                "#fffdf7",
                "#122f39",
                "#506971",
                "#d5ddd7",
                "#c54b28",
                "#f2efe4",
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
        draw.rectangle((0, 0, width, 223), self.sky)
        offset = width - 1040
        sun = "#ffb574" if self.dark else "#ff794c"
        draw.ellipse((offset + 665, 25, offset + 841, 201), sun)
        if self.dark:
            draw.ellipse((offset + 641, 4, offset + 792, 155), self.sky)
            for i in range(24):
                x = offset + 465 + (i * 397) % 565
                y = 14 + (i * 91) % 104
                draw.ellipse((x, y, x + 3, y + 3), self.muted)
        shades = (
            ("#3d6174", "#285266", "#153b50")
            if self.dark
            else ("#b9d4cb", "#699f99", "#25585d")
        )
        start = max(432, width // 2)
        for index, shade in enumerate(shades):
            ridge = []
            for x in range(start, width + 2, 2):
                t = (x - start) / (width - start)
                h = (
                    25 * math.sin(x / 82 + index * 4)
                    + 11 * math.sin(x / 29 - 3 * index)
                    + 3 * math.cos(x / 7)
                )
                y = (
                    220
                    + index * 35
                    + math.sin(5 * t) * 17
                    - (135 + h) * t
                    + max(0, 0.22 - t) * 96
                )
                ridge.append((x, min(223, y)))
            draw.polygon([*ridge, (width, 223), (start, 223)], fill=shade)
        for x, y, w in [(528, 84, 17), (566, 65, 11), (598, 91, 9)]:
            x += offset
            draw.line(
                [
                    (x - w, y - 5),
                    (x - 4, y - 3),
                    (x, y + 1),
                    (x + 4, y - 4),
                    (x + w, y - 9),
                ],
                self.ink,
                3,
            )
        for x, y, w in [(827, 77, 112), (863, 87, 84), (503, 139, 103), (548, 149, 69)]:
            draw.rounded_rectangle(
                (offset + x, y, offset + x + w, y + 3),
                2,
                self.muted if self.dark else self.paper,
            )
        self._line(MARGIN, 57, "D A I L Y    F E E D", 23, self.accent, 1)
        self._line(
            MARGIN - 3,
            139 if width >= 1500 else 123,
            "朝闻日报",
            85 if width >= 1500 else 71,
            self.ink,
            3,
        )
        if width >= 1500:
            draw.line((462, 50, 462, 172), self.rule, 3)
            self._line(512, 85, f"{now:%Y . %m . %d}", 44, self.ink, 1)
            self._line(
                514,
                150,
                f"星期{'一二三四五六日'[now.weekday()]}    /    {now:%H:%M}  北京时间",
                26,
                self.muted,
            )
        else:
            self._line(
                MARGIN,
                199,
                f"{now:%Y.%m.%d}   星期{'一二三四五六日'[now.weekday()]}    {now:%H:%M}",
                22,
                self.ink,
            )
        draw.rectangle((0, 222, width, 226), self.ink)

    def _draw_block(self, block: _Block, x: int, y: int, extra: int) -> int:
        name, source = COLUMNS[block.key]
        if block.continued:
            name += "  ·  续"
        with Image.open(ASSETS / "icons" / f"{block.key}.png") as icon:
            self.draw.rounded_rectangle(
                (x, y - 3, x + 55, y + 52), 13, "#e7efed" if self.dark else self.sky
            )
            symbol = icon.resize((50, 50), Image.Resampling.LANCZOS)
            self.canvas.paste(symbol, (x + 3, y), symbol)

        self._line(x + 73, y + 22, name, 41, self.ink, 1)
        self._line(x + COLUMN, y + 25, source, 24, self.muted, right=True)
        self.draw.line((x, y + 65, x + COLUMN, y + 65), self.ink, 2)
        self.draw.line((x, y + 65, x + 47, y + 65), self.accent, 5)
        y += 72
        for i, row in enumerate(block.stories):
            if i:
                self.draw.line((x, y, x + COLUMN, y), self.rule, 2)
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
        canvas = Image.new("RGB", (width, height), self.paper)
        self.canvas = canvas
        self.cover_mask = Image.new("L", (198, 112))
        ImageDraw.Draw(self.cover_mask).rounded_rectangle((0, 0, 197, 111), 12, 255)
        self.draw = ImageDraw.Draw(canvas)
        self._masthead(now, width)
        spacing = (width - 2 * MARGIN - len(columns) * COLUMN) // max(
            1, len(columns) - 1
        )
        for col, (group, used) in enumerate(zip(columns, heights, strict=True)):
            x = (
                MARGIN + col * (COLUMN + spacing)
                if len(columns) > 1
                else (width - COLUMN) // 2
            )
            if col:
                divider = x - spacing // 2
                self.draw.line(
                    (divider, HEADER, divider, HEADER + body - 50), self.rule, 2
                )
            extra = min(
                105, (body - used) // sum(len(block.stories) for block in group)
            )
            y = HEADER
            for block in group:
                y = self._draw_block(block, x, y, extra)
        y = height - FOOTER
        self.draw.line((MARGIN, y, width - MARGIN, y), self.ink, 3)
        self._line(MARGIN, y + 50, "朝闻日报    /    DAILY FEED", 24, self.ink, 1)
        self._line(
            width - MARGIN,
            y + 50,
            f"{len(sections)} 个栏目   ·   北京时间",
            24,
            self.muted,
            right=True,
        )
        buf = BytesIO()
        canvas.save(buf, "PNG", compress_level=3)
        return buf.getvalue()
