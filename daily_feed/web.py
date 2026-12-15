"""AstrBot authenticated plugin-view endpoints."""

import base64
import hashlib
from pathlib import Path

from astrbot.api.web import error_response, json_response, request
from pydantic import ValidationError

from .catalog import COLUMNS, GAMES, PROVINCES
from .profiles import Profile, Settings
from .report import ReportBuilder
from .storage import save_json


class StudioController:
    """Read and atomically replace the shared settings snapshot."""

    def __init__(self, path: Path, reports: ReportBuilder):
        self.path = path
        self.reports = reports
        self.settings = (
            Settings.model_validate_json(path.read_bytes())
            if path.exists()
            else Settings()
        )

    @property
    def revision(self) -> str:
        """Identify the current snapshot to prevent stale editor overwrites."""
        return hashlib.sha256(self.settings.model_dump_json().encode()).hexdigest()

    async def settings_view(self):
        """Fetch settings or save the editor's current revision.

        Returns:
            The persisted profile set and option catalog, or a validation error.
        """
        if request.method == "POST":
            payload = await request.json(default={})
            if (
                not isinstance(payload, dict)
                or payload.get("revision") != self.revision
            ):
                return error_response(
                    "配置已在其他页面更新，请刷新后重试。", status_code=409
                )
            try:
                updated = Settings.model_validate(payload.get("settings"))
                save_json(self.path, updated.model_dump_json(indent=2))
            except ValidationError as exc:
                message = exc.errors()[0]["msg"].removeprefix("Value error, ")
                return error_response(
                    message
                    if any(ord(c) > 255 for c in message)
                    else "请检查会话 UMO、推送时间和栏目设置。"
                )
            except OSError:
                return error_response(
                    "无法写入配置，请检查插件数据目录。", status_code=500
                )
            self.settings = updated
        return json_response(
            {
                "settings": self.settings.model_dump(),
                "revision": self.revision,
                "columns": COLUMNS,
                "games": list(GAMES),
                "provinces": PROVINCES,
            },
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
            Base64 PNG for the sandboxed view.
        """
        try:
            profile = Profile.model_validate(await request.json(default=None))
        except ValidationError:
            return error_response("请检查栏目、地区和推送时间。")
        image = await self.reports.build(profile)
        return json_response(
            {"png": base64.b64encode(image).decode("ascii")},
            headers={"Cache-Control": "no-store"},
        )
