"""Local typefaces for consistent glyph measurement and drawing."""

import hashlib
import logging
import lzma
import os
import shutil
import sys
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from fontTools.ttLib import TTFont
from PIL import ImageDraw, ImageFont

from .font_library import resolve_font

_BUNDLED = (
    Path(__file__).resolve().parents[2] / "assets/fonts/LXGW975YuanSC-400W.ttf.xz"
)
_DIGEST = "d14f5a453a221525f0db4887412712cbc03a84d0dc44ce2d22d51d1c136ed9a1"
_LOCK = Lock()
_LOG = logging.getLogger("astrbot")


@lru_cache(maxsize=2)
def _unpack(directory: Path) -> Path:
    path = directory / _BUNDLED.stem
    with _LOCK:
        if path.is_file():
            with path.open("rb") as cached:
                if hashlib.file_digest(cached, "sha256").hexdigest() == _DIGEST:
                    return path
        directory.mkdir(parents=True, exist_ok=True)
        with lzma.open(_BUNDLED) as source:
            tmp = NamedTemporaryFile(dir=directory, delete=False)
            staging = Path(tmp.name)
            try:
                with tmp:
                    shutil.copyfileobj(source, tmp)
                    tmp.seek(0)
                    if hashlib.file_digest(tmp, "sha256").hexdigest() != _DIGEST:
                        raise ValueError("Bundled font checksum mismatch")
                staging.replace(path)
            finally:
                staging.unlink(missing_ok=True)
        return path


@lru_cache(maxsize=12)
def _coverage(path: Path, modified: int) -> frozenset[int]:
    # Cache Unicode coverage, not the open files or per-render FreeType objects.
    with TTFont(path, fontNumber=0, lazy=True) as face:
        return frozenset(face.getBestCmap() or {})


def _candidates(root: Path, custom: str):
    if custom:
        path = resolve_font(root, custom)
        if path is not None:
            yield path
        else:
            _LOG.warning("Selected report font unavailable, using fallback fonts")
    try:
        yield _unpack(root / "cache")
    except (OSError, EOFError, lzma.LZMAError, ValueError):
        _LOG.warning("Bundled font unavailable, trying system fonts")
    if sys.platform == "win32":
        folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        yield from (
            folder / name
            for name in ("msyh.ttc", "simsun.ttc", "seguisym.ttf", "arial.ttf")
        )
    elif sys.platform == "darwin":
        folder = Path("/System/Library/Fonts")
        yield from (
            folder / name
            for name in (
                "PingFang.ttc",
                "Hiragino Sans GB.ttc",
                "Apple Symbols.ttf",
                "Supplemental/Arial.ttf",
            )
        )
    else:
        folder = Path("/usr/share/fonts")
        yield from (
            folder / name
            for name in (
                "opentype/noto/NotoSansCJK-Regular.ttc",
                "truetype/wqy/wqy-zenhei.ttc",
                "truetype/dejavu/DejaVuSans.ttf",
            )
        )


class FontBook:
    """Use the same font runs for wrapping, card layout and final drawing."""

    def __init__(self, root: Path, custom: str):
        self._remaining = _candidates(root, custom)
        self._faces: dict[Path, frozenset[int]] = {}
        self._choices: dict[str, Path] = {}
        self._sizes: dict[tuple[Path, int], ImageFont.FreeTypeFont] = {}

    def _select(self, char: str) -> Path:
        if char in self._choices:
            return self._choices[char]
        for path, codes in self._faces.items():
            if ord(char) in codes:
                self._choices[char] = path
                return path
        for path in self._remaining:
            try:
                if not path.is_file():
                    continue
                codes = _coverage(path, path.stat().st_mtime_ns)
                if not codes:
                    continue
                ImageFont.truetype(path, 24, layout_engine=ImageFont.Layout.BASIC)
            except Exception:
                # Damaged font tables can raise different errors depending on the format.
                _LOG.warning("Skipping unreadable font %s", path.name)
                continue
            self._faces[path] = codes
            if ord(char) in codes:
                self._choices[char] = path
                return path
        if not self._faces:
            raise RuntimeError("No usable report font available")
        self._choices[char] = next(iter(self._faces))
        return self._choices[char]

    def face(self, char: str, size: int) -> ImageFont.FreeTypeFont:
        """Find a glyph in the selected family or its fallbacks.

        Args:
            char: Single Unicode character.
            size: Desired size in pixels.

        Returns:
            The FreeType face used for both drawing and measurement.
        """
        path = self._select(char)
        key = (path, size)
        if key not in self._sizes:
            self._sizes[key] = ImageFont.truetype(
                path, size, layout_engine=ImageFont.Layout.BASIC
            )
        return self._sizes[key]

    def _runs(self, text: str, size: int):
        for _, group in groupby(text, self._select):
            run = "".join(group)
            yield self.face(run[0], size), run

    def measure(self, text: str, size: int) -> float:
        """Measure a line with its fallback glyphs.

        Args:
            text: Text to fit on the page.
            size: Font size in pixels.

        Returns:
            Combined advance in pixels.
        """
        return sum(face.getlength(run) for face, run in self._runs(text, size))

    def draw(
        self,
        canvas: ImageDraw.ImageDraw,
        xy: tuple[int, int],
        text: str,
        fill: str,
        size: int,
        bold: bool = False,
        *,
        anchor: str = "lm",
    ) -> None:
        """Position the complete line before drawing individual font runs.

        Args:
            canvas: Newspaper or card surface.
            xy: Anchor position in pixels.
            text: Single line to render.
            fill: Foreground color.
            size: Font size in pixels.
            bold: Emphasize headings with a small outline in the text color.
            anchor: Left, middle or right at the vertical midpoint.
        """
        x, y = xy
        if anchor != "lm":
            x -= self.measure(text, size) / (2 if anchor == "mm" else 1)
        for face, run in self._runs(text, size):
            canvas.text(
                (x, y),
                run,
                fill,
                face,
                anchor="lm",
                stroke_width=max(1, size // 40) if bold else 0,
            )
            x += face.getlength(run)
