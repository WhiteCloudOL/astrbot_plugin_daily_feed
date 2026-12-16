"""Atomic persistence for plugin data files."""

from pathlib import Path
from tempfile import NamedTemporaryFile


def save_json(path: Path, data: str) -> None:
    """Atomically replace a local settings or delivery file from a worker thread.

    Args:
        path: Destination under the plugin data directory.
        data: Serialized JSON.
    """
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    staging = Path(temp.name)
    try:
        with temp:
            temp.write(data)
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)
