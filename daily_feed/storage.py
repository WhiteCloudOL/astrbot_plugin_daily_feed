from pathlib import Path


def save_json(path: Path, data: str) -> None:
    """Atomically replace a local settings or delivery file.

    Args:
        path: Destination under the plugin data directory.
        data: Serialized JSON.
    """
    temp = path.with_suffix(".tmp")
    temp.write_text(data, encoding="utf-8")
    temp.replace(path)
