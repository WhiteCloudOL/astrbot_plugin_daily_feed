"""QQ addressing rules for the AstrBot image adapters."""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from astrbot.core.platform.platform import Platform

QQ_PLATFORMS = {
    "aiocqhttp": "AIOCQHTTP",
    "qq_official": "QQ 官方",
    "qq_official_webhook": "QQ 官方 Webhook",
}


def validate_destination(target: str, adapter: str | None) -> None:
    """Check a full UMO against the selected adapter's addressing rules.

    Args:
        target: Structurally validated UMO.
        adapter: Loaded adapter type, if available.

    Raises:
        ValueError: The destination cannot be addressed by this QQ adapter.
    """
    if adapter not in QQ_PLATFORMS:
        return
    _, kind, address = target.split(":", 2)
    if kind not in {"GroupMessage", "FriendMessage"}:
        raise ValueError("QQ 推送请选择群聊或私聊。")
    if adapter == "aiocqhttp":
        pattern = (
            r"(?:[0-9]+_)?[1-9][0-9]*" if kind == "GroupMessage" else r"[1-9][0-9]*"
        )
        if not re.fullmatch(pattern, address):
            raise ValueError(
                "AIOCQHTTP 请填写有效群号、QQ 号，或粘贴 /sid 的完整结果。"
            )


def can_deliver(platform: "Platform", target: str) -> bool:
    """Guard against AstrBot silently skipping a QQ Official group image.

    Args:
        platform: Adapter matching the UMO's platform instance.
        target: Scheduled destination.

    Returns:
        Whether to attempt sending through the native adapter.
    """
    adapter = platform.meta().name
    validate_destination(target, adapter)
    _, kind, address = target.split(":", 2)
    if adapter not in {"qq_official", "qq_official_webhook"} or kind != "GroupMessage":
        return True
    # The native adapter strips the optional per-member prefix and uses its
    # in-memory scene to distinguish a group from a guild channel.
    group = address.rsplit("_", 1)[-1]
    scenes = getattr(platform, "_session_scene", {})
    return scenes.get(group) == "group" and bool(
        getattr(platform, "_allow_group_proactive_send", False)
        or getattr(platform, "_session_last_message_id", {}).get(group)
    )
