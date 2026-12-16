"""AstrBot authenticated plugin-view endpoints."""

import asyncio
import base64
import hashlib
import json
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import MessageChain
from astrbot.api.message_components import Image
from astrbot.api.star import Context
from astrbot.api.web import PluginUploadFile, error_response, json_response, request
from pydantic import ValidationError

from .catalog import COLUMNS, PROVINCES
from .game_catalog import GAME_GROUPS
from .platforms import (
    DELIVERY_PLATFORMS,
    QQ_PLATFORMS,
    can_deliver,
    delivery_route,
    validate_destination,
)
from .profiles import MAX_ITEMS, ColumnOptions, Profile, Settings
from .rendering.font_library import UPLOAD_LIMIT, install_font, list_fonts
from .report import ReportBuilder
from .storage import save_json
from .workers import finish_on_cancel


class StudioController:
    """Read and atomically replace the shared settings snapshot."""

    def __init__(self, path: Path, reports: ReportBuilder, context: Context):
        self.path = path
        self.reports = reports
        self.context = context
        self.pending: set[str] = set()
        self.font_lock = asyncio.Lock()
        self.settings_lock = asyncio.Lock()
        self.delivery_warning = ""
        self.read_error = False
        try:
            data = json.loads(path.read_bytes()) if path.exists() else {}
            # Only v2.0 registration implied consent to proactive delivery.
            if (
                isinstance(data, dict)
                and "delivery_mode" not in data
                and "schema_version" not in data
            ):
                defaults = data.get("defaults")
                if isinstance(defaults, dict) and defaults.get("modules") == [
                    "weather",
                    "news",
                    "ai",
                    "steam",
                    "epic",
                    "games",
                ]:
                    defaults["modules"].insert(3, "digital")
                if isinstance(data.get("sessions"), list):
                    for session in data["sessions"]:
                        if isinstance(session, dict):
                            session.setdefault("allowlisted", True)
            self.settings = Settings.model_validate(data)
        except (OSError, ValueError):
            self.read_error = True
            self.settings = Settings()
            logger.error(
                "Cannot read settings. Using defaults without delivery until repaired and reloaded."
            )

    @property
    def revision(self) -> str:
        """Identify the current snapshot to prevent stale editor overwrites."""
        return hashlib.sha256(self.settings.model_dump_json().encode()).hexdigest()

    async def _persist(self, updated: Settings) -> None:
        await asyncio.to_thread(save_json, self.path, updated.model_dump_json(indent=2))
        self.settings = updated

    async def settings_view(self):
        """Fetch settings or save the editor's current revision.

        Returns:
            The persisted profile set and option catalog, or a validation error.
        """
        if self.read_error:
            return error_response(
                "无法读取 settings.json，推送已停用。请修复配置后重载插件，原文件已保留。",
                status_code=503,
            )
        platforms = {
            p.meta().id: p.meta().name
            for p in self.context.platform_manager.get_insts()
        }
        if request.method == "POST":
            payload = await request.json(default={})
            async with self.settings_lock:
                if (
                    not isinstance(payload, dict)
                    or payload.get("revision") != self.revision
                ):
                    return error_response(
                        "配置已在其他页面更新，请刷新后重试。", status_code=409
                    )
                try:
                    updated = Settings.model_validate(payload.get("settings"))
                    destinations = set()
                    for session in updated.sessions:
                        adapter = platforms.get(session.target.split(":", 1)[0])
                        validate_destination(session.target, adapter)
                        route = delivery_route(session.target, adapter)
                        if route in destinations:
                            raise ValueError("同一机器人下的同一群聊只能添加一次。")
                        destinations.add(route)
                    await finish_on_cancel(self._persist(updated))
                except ValidationError as exc:
                    message = exc.errors()[0]["msg"].removeprefix("Value error, ")
                    return error_response(
                        message
                        if any(ord(c) > 255 for c in message)
                        else "请检查会话 UMO、推送时间和栏目设置。"
                    )
                except ValueError as exc:
                    return error_response(str(exc))
                except OSError:
                    return error_response(
                        "无法写入配置，请检查插件数据目录。", status_code=500
                    )
        return json_response(
            {
                "settings": self.settings.model_dump(),
                "deliveryWarning": self.delivery_warning,
                "revision": self.revision,
                "platforms": {
                    key: DELIVERY_PLATFORMS[value]
                    for key, value in platforms.items()
                    if value in DELIVERY_PLATFORMS
                },
                "qqBots": [
                    key for key, value in platforms.items() if value in QQ_PLATFORMS
                ],
                "columns": COLUMNS,
                "maxItems": MAX_ITEMS,
                "initialOptions": ColumnOptions().model_dump(),
                "gameGroups": {
                    group: {title: game.aliases for title, game in entries.items()}
                    for group, entries in GAME_GROUPS.items()
                },
                "provinces": PROVINCES,
            },
            headers={"Cache-Control": "no-store"},
        )

    async def fonts_view(self):
        """List host fonts or install an uploaded font without changing saved drafts.

        Returns:
            Font picker entries and the uploaded key, if any.
        """
        selected = ""
        async with self.font_lock:
            try:
                if request.method == "POST":
                    upload = (await request.files()).get("file")
                    if not isinstance(upload, PluginUploadFile):
                        return error_response("请选择一个字体文件。")
                    try:
                        if (
                            upload.content_length
                            and upload.content_length > UPLOAD_LIMIT
                        ):
                            return error_response(
                                "单个字体不能超过 32 MiB。", status_code=413
                            )
                        content = await upload.read(UPLOAD_LIMIT + 1)
                    finally:
                        await upload.close()
                    selected = await finish_on_cancel(
                        asyncio.to_thread(
                            install_font,
                            self.path.parent,
                            upload.filename or "",
                            content,
                        )
                    )
                    self.reports.previews.clear()
                choices = await asyncio.to_thread(list_fonts, self.path.parent)
            except ValueError as exc:
                return error_response(str(exc))
            except OSError:
                return error_response(
                    "无法访问字体目录，请检查读写权限。", status_code=500
                )
        return json_response(
            {"fonts": choices, "selected": selected},
            headers={"Cache-Control": "no-store"},
        )

    async def cities_view(self):
        """Return the NMC city list for a known province.

        Returns:
            Selectable names, without exposing any remotely supplied URLs.
        """
        try:
            cities = await self.reports.feeds.cities(request.query.get("province", ""))
        except Exception:
            return error_response("暂时无法取得地区列表，请重试。", status_code=503)
        return json_response({"cities": list(cities)})

    async def preview_view(self):
        """Render an unsaved draft without sending any messages.

        Returns:
            Base64 JPEG for the sandboxed view.
        """
        try:
            payload = await request.json(default=None)
            refresh = (
                isinstance(payload, dict) and payload.pop("refresh", False) is True
            )
            profile = Profile.model_validate(payload)
        except ValidationError:
            return error_response("请检查栏目、地区和推送时间。")
        image, ttl = await self.reports.preview(profile, refresh=refresh)
        return json_response(
            {"jpeg": base64.b64encode(image).decode("ascii"), "ttl": int(ttl)},
            headers={"Cache-Control": "no-store"},
        )

    async def contacts_view(self):
        """List the chosen OneBot instance's groups or friends.

        Returns:
            Display names and numeric IDs for the editor.
        """
        platform = self.context.get_platform_inst(request.query.get("platform", ""))
        kind = request.query.get("kind")
        if (
            not platform
            or platform.meta().name != "aiocqhttp"
            or kind not in {"group", "friend"}
        ):
            return error_response("请先选择可用的 AIOCQHTTP 实例。")
        group = kind == "group"
        try:
            async with asyncio.timeout(12):
                rows = await platform.get_client().call_action(
                    "get_group_list" if group else "get_friend_list"
                )
            if isinstance(rows, dict):
                rows = rows.get("data") if rows.get("retcode", 0) == 0 else None
            if not isinstance(rows, list):
                raise ValueError("Unexpected OneBot response")
            entries = {}
            for row in rows:
                if not isinstance(row, dict):
                    continue
                address = str(row.get("group_id" if group else "user_id") or "")
                if not (address.isascii() and address.isdigit() and len(address) <= 20):
                    continue
                name = (
                    row.get("group_name")
                    if group
                    else row.get("remark") or row.get("nickname")
                )
                entries[address] = str(name or ("未命名群聊" if group else "好友"))[
                    :120
                ]
        except Exception:
            return error_response(
                "无法读取列表，请检查 OneBot 连接或手动填写 /sid。", status_code=503
            )
        return json_response(
            {"entries": entries}, headers={"Cache-Control": "no-store"}
        )

    async def send_view(self):
        """Send one saved edition after checking the current destination policy.

        Returns:
            A per-target result without exposing adapter internals.
        """
        payload = await request.json(default=None)
        if not isinstance(payload, dict) or payload.get("revision") != self.revision:
            return error_response("设置已变更，请刷新后再推送。", status_code=409)
        snapshot = self.settings
        target = payload.get("target")
        session = next((s for s in snapshot.sessions if s.target == target), None)
        if not session or not snapshot.permits_delivery(session):
            return error_response("会话不在允许推送范围内。", status_code=403)
        if target in self.pending:
            return error_response("该会话正在推送，请勿重复操作。", status_code=409)
        self.pending.add(target)
        try:
            platform = self.context.get_platform_inst(target.split(":", 1)[0])
            if platform is None:
                return error_response("机器人实例未连接。")
            if not can_deliver(platform, target):
                adapter = platform.meta().name
                if adapter in QQ_PLATFORMS:
                    return error_response("请先在目标 QQ 群内与机器人互动，再重试。")
                if adapter == "misskey":
                    return error_response(
                        "Misskey 仅支持开启文件上传后的私聊和聊天室。"
                    )
                return error_response("该实例不支持按会话主动发送图片。")
            image = await self.reports.build(
                session.resolve(snapshot.defaults), scheduled=True
            )
            if self.settings is not snapshot:
                return error_response("发送前设置发生变更，已取消。", status_code=409)
            if self.context.get_platform_inst(
                target.split(":", 1)[0]
            ) is not platform or not can_deliver(platform, target):
                return error_response(
                    "机器人连接或发送权限已变更，请重新确认后推送。", status_code=409
                )
            component = Image.fromBytes(image)
            del image
            async with asyncio.timeout(45):
                sent = await self.context.send_message(
                    target, MessageChain([component]).use_markdown(False)
                )
            if not sent:
                return error_response("未找到对应平台。")
            return json_response({"sent": True})
        except TimeoutError:
            return error_response("发送超时，请核对会话消息后再重试。", status_code=504)
        except Exception:
            return error_response(
                "推送失败，请检查数据源、会话和机器人权限。", status_code=502
            )
        finally:
            self.pending.discard(target)
