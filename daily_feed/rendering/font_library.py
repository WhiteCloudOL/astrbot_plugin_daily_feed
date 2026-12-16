"""Discover host fonts and install administrator-provided report fonts."""

import hashlib
import os
import re
import sys
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from fontTools.ttLib import TTFont
from PIL import ImageFont

UPLOAD_LIMIT = 32 * 1024 * 1024
_EXTENSIONS = {".ttf", ".otf", ".ttc"}
_INSTALL_LOCK = Lock()


def _valid_name(name: str) -> bool:
    return (
        0 < len(name) <= 120
        and len(name.encode("utf8")) <= 240
        and not re.search(r'[/\\:<>"|?*\x00-\x1f]', name)
        and not name.startswith((".", " "))
        and not re.match(r"(?i)^(?:con|aux|prn|nul|com[0-9]|lpt[0-9])\.", name)
        and Path(name).suffix.lower() in _EXTENSIONS
    )


@lru_cache(maxsize=1)
def _system_fonts() -> dict[str, Path]:
    home = Path.home()
    if sys.platform == "win32":
        folders = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"]
        if os.environ.get("LOCALAPPDATA"):
            folders.append(Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Windows/Fonts")
    elif sys.platform == "darwin":
        folders = [
            Path("/System/Library/Fonts"),
            Path("/Library/Fonts"),
            home / "Library/Fonts",
        ]
    else:
        folders = [
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
            home / ".fonts",
            Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "fonts",
        ]
    paths = {}
    for folder in folders:
        try:
            for path in sorted(folder.rglob("*")):
                if _valid_name(path.name) and path.is_file():
                    paths.setdefault("system:" + path.name, path)
        except OSError:
            continue
    return paths


def resolve_font(root: Path, key: str) -> Path | None:
    """Resolve a picker key without accepting arbitrary filesystem paths.

    Args:
        root: Private plugin data directory.
        key: A system catalog key or an uploaded filename.

    Returns:
        A local font path, or None when the key is unavailable.
    """
    if key.startswith("system:"):
        return _system_fonts().get(key)
    if not _valid_name(key):
        return None
    path = root / "fonts" / key
    if not path.is_symlink() and path.is_file():
        return path
    return None


@lru_cache(maxsize=2048)
def _label(path: Path, modified: int) -> str:
    # Read names only. Opening every glyph table would stall large font libraries.
    with TTFont(path, fontNumber=0, lazy=True) as face:
        table = face["name"]
        chinese = table.getName(4, 3, 1, 0x804)
        return chinese.toUnicode() if chinese else table.getDebugName(4) or path.stem


def list_fonts(root: Path) -> list[tuple[str, str]]:
    """List searchable names without disclosing host directory paths.

    Args:
        root: Private plugin data directory.

    Returns:
        Stable keys with display names, custom fonts first.
    """
    entries = []
    for path in sorted((root / "fonts").iterdir()):
        if resolve_font(root, path.name) is not None:
            entries.append((path.name, path, "自定义"))
    entries.extend((key, path, "系统") for key, path in _system_fonts().items())
    choices = []
    for key, path, source in entries:
        try:
            name = _label(path, path.stat().st_mtime_ns)
        except Exception:
            # A malformed font must not hide other installed faces.
            continue
        choices.append((key, f"{source} · {name} · {path.name}"))
    return choices


def install_font(root: Path, name: str, content: bytes) -> str:
    """Validate an upload before publishing it in the shared font directory.

    Args:
        root: Private plugin data directory.
        name: Original leaf filename supplied by the browser.
        content: Size-bounded upload.

    Returns:
        The key to select in the current draft.

    Raises:
        ValueError: Invalid, oversized, unsupported or conflicting font.
        OSError: The directory could not be written.
    """
    if not _valid_name(name):
        raise ValueError("请上传文件名有效的 TTF、OTF 或 TTC 字体。")
    if len(content) > UPLOAD_LIMIT:
        raise ValueError("单个字体不能超过 32 MiB。")
    if content[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"true"):
        raise ValueError("文件内容不是有效字体。")
    try:
        with TTFont(BytesIO(content), fontNumber=0, lazy=True) as face:
            if not face.getBestCmap() or not face["name"].names:
                raise ValueError("Missing Unicode mapping or name")
        ImageFont.truetype(
            BytesIO(content), 24, layout_engine=ImageFont.Layout.BASIC
        ).getmask("朝闻 123")
    except Exception as exc:
        raise ValueError("无法读取字体，请使用有效的 Unicode 字体文件。") from exc
    destination = root / "fonts" / name
    with _INSTALL_LOCK:
        if destination.is_symlink():
            raise ValueError("同名文件已存在，请改名后上传。")
        if destination.exists():
            with destination.open("rb") as existing:
                if (
                    hashlib.file_digest(existing, "sha256").digest()
                    == hashlib.sha256(content).digest()
                ):
                    return name
            raise ValueError("已有同名字体，请改名后上传。")
        temp = NamedTemporaryFile(dir=destination.parent, delete=False)
        staging = Path(temp.name)
        try:
            with temp:
                temp.write(content)
            staging.replace(destination)
        finally:
            staging.unlink(missing_ok=True)
    return name
