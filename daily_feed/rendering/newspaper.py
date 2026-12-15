"""Typeset one responsive PNG using the plugin's offline font family."""

import math
from datetime import datetime
from io import BytesIO
from itertools import groupby
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..catalog import COLUMNS
from ..models import FeedSection

ASSETS = Path(__file__).resolve().parents[2] / "assets"
WIDTH = 1080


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

    def _masthead(self, now: datetime):
        draw = self.draw
        draw.rectangle((0, 0, WIDTH, 256), self.sky)
        sun = "#ffb574" if self.dark else "#ff794c"
        draw.ellipse((736, 35, 912, 211), sun)
        if self.dark:
            draw.ellipse((710, 13, 861, 164), self.sky)
            for i in range(20):
                x = 490 + (i * 397) % 570
                y = 18 + (i * 91) % 112
                draw.ellipse((x, y, x + 2, y + 2), self.muted)
        shades = (
            ("#3d6174", "#285266", "#153b50")
            if self.dark
            else ("#b9d4cb", "#699f99", "#25585d")
        )
        for i, shade in enumerate(shades):
            ridge = []
            for x in range(420, 1082, 2):
                h = (
                    23 * math.sin(x / 58 + i * 4)
                    + 11 * math.sin(x / 25 - 3 * i)
                    + 3 * math.cos(x / 7)
                )
                y = (
                    166
                    + i * 32
                    + h
                    + (610 - x) * 0.13
                    + max(620 + i * 36 - x, 0) * 0.55
                )
                ridge.append((x, min(256, y)))
            draw.polygon([*ridge, (1080, 256), (420, 256)], fill=shade)
        for x, y, w in [(600, 83, 17), (641, 65, 11), (675, 89, 9)]:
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
        for x, y, w in [
            (900, 107, 111),
            (937, 117, 84),
            (521, 149, 103),
            (576, 159, 69),
        ]:
            draw.rounded_rectangle(
                (x, y, x + w, y + 3), 2, self.muted if self.dark else self.paper
            )
        self._line(54, 48, "D A I L Y   /   F E E D", 23, self.accent, 1)
        self._line(50, 125, "朝闻日报", 88, self.ink, 3)
        self._line(
            55,
            210,
            f"{now:%Y.%m.%d}    星期{'一二三四五六日'[now.weekday()]}    {now:%H:%M}",
            29,
            self.ink,
        )
        draw.rectangle((0, 255, WIDTH, 259), self.ink)

    def render(self, sections: list[FeedSection], now: datetime) -> bytes:
        """Render the full report on a single RGB canvas.

        Args:
            sections: Ordered, filtered source content.
            now: Time shown on the masthead.

        Returns:
            Encoded PNG bytes.
        """
        height = 289
        layout = []
        for section in sections:
            rows = []
            height += 79
            for item in section.items:
                lines = self._wrap(item.title, 35, 905)
                note = self._wrap(item.note, 26, 910, 1)[0]
                rows.append((lines, note))
                height += len(lines) * 48 + (38 if note else 0) + 28
            height += 30
            layout.append((section, rows))
        canvas = Image.new("RGB", (WIDTH, height + 92), self.paper)
        self.draw = ImageDraw.Draw(canvas)
        self._masthead(now)
        y = 289
        for section, rows in layout:
            name, source = COLUMNS[section.key]
            self.draw.rounded_rectangle((54, y + 8, 64, y + 48), 5, self.accent)
            self._line(84, y + 26, name, 41, self.ink, 1)
            self._line(1022, y + 27, source, 26, self.muted, right=True)
            self.draw.line((54, y + 67, 1026, y + 67), self.rule, 2)
            y += 79
            for rank, (lines, note) in enumerate(rows, 1):
                self._line(56, y + 32, f"{rank:02}", 27, self.accent, 1)
                for line in lines:
                    self._line(123, y + 32, line, 35, self.ink)
                    y += 48
                if note:
                    self._line(
                        124,
                        y + 27,
                        note,
                        26,
                        self.accent if section.key in {"steam", "epic"} else self.muted,
                    )
                    y += 38
                y += 28
            y += 30
        self.draw.line((54, y, 1026, y), self.ink, 3)
        self._line(54, y + 44, "朝闻日报   /   DAILY FEED", 24, self.ink, 1)
        self._line(
            1024,
            y + 44,
            f"{len(sections)} 个栏目    ·    北京时间",
            24,
            self.muted,
            right=True,
        )
        buf = BytesIO()
        canvas.save(buf, "PNG", compress_level=3)
        return buf.getvalue()
