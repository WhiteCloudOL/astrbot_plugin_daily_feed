"""Image delivery capabilities and addressing rules for AstrBot adapters."""

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from astrbot.core.platform.platform import Platform

QQ_PLATFORMS = {
    "aiocqhttp": "AIOCQHTTP",
    "qq_official": "QQ 官方",
    "qq_official_webhook": "QQ 官方 Webhook",
}
DELIVERY_PLATFORMS = {
    **QQ_PLATFORMS,
    "telegram": "Telegram",
    "lark": "飞书",
    "dingtalk": "钉钉",
    "discord": "Discord",
    "slack": "Slack",
    "kook": "KOOK",
    "wecom": "企业微信应用",
    "weixin_oc": "微信个人号",
    "satori": "Satori",
    "line": "LINE",
    "mattermost": "Mattermost",
    "misskey": "Misskey",
    "webchat": "AstrBot WebChat",
}


def delivery_route(target: str, adapter: str | None) -> tuple[str, str, str]:
    """Compare session addresses using the native adapter's group routing.

    Args:
        target: Validated UMO, potentially isolated per sender.
        adapter: AstrBot platform type, independent of the bot instance ID.

    Returns:
        Instance ID, message type and destination without a sender prefix.
    """
    bot, kind, address = target.split(":", 2)
    if kind == "GroupMessage":
        if adapter in QQ_PLATFORMS or adapter == "slack":
            address = address.rsplit("_", 1)[-1]
        elif adapter == "lark":
            address = address.rsplit("%", 1)[-1]
    return bot, kind, address


def validate_destination(target: str, adapter: str | None) -> None:
    """Check a full UMO against the selected adapter's addressing rules.

    Args:
        target: Structurally validated UMO.
        adapter: Loaded adapter type, if available.

    Raises:
        ValueError: The destination cannot be addressed by this adapter.
    """
    _, kind, address = target.split(":", 2)
    if adapter == "telegram" and not re.fullmatch(
        r"-?[1-9][0-9]*(?:#[1-9][0-9]*)?", address
    ):
        raise ValueError(
            "Telegram 请粘贴 /sid 返回的完整会话标识，保留负号和话题编号。"
        )
    if adapter not in QQ_PLATFORMS:
        return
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
    """Check session routing before handing an image to the native adapter.

    Args:
        platform: Adapter matching the UMO's platform instance.
        target: Scheduled destination.

    Returns:
        Whether to attempt sending through the native adapter.

    Raises:
        ValueError: The target is malformed for this adapter.
    """
    meta = platform.meta()
    adapter = meta.name
    bot, kind, address = target.split(":", 2)
    if bot != meta.id or adapter not in DELIVERY_PLATFORMS:
        return False
    validate_destination(target, adapter)
    if adapter == "wecom":
        return not hasattr(platform.client, "kf_message") and bool(platform.agent_id)
    if adapter == "misskey":
        # Other Misskey destinations can fall back to posting a public note.
        return bool(
            platform.enable_file_upload
            and re.fullmatch(r"(?:chat|room)%(?!unknown$)[^%]+", address)
        )
    if adapter not in {"qq_official", "qq_official_webhook"} or kind != "GroupMessage":
        return True
    # The native adapter strips the optional per-member prefix and uses its
    # in-memory scene to distinguish a group from a guild channel.
    group = delivery_route(target, adapter)[2]
    scenes = getattr(platform, "_session_scene", {})
    return scenes.get(group) == "group" and bool(
        getattr(platform, "_allow_group_proactive_send", False)
        or getattr(platform, "_session_last_message_id", {}).get(group)
    )
