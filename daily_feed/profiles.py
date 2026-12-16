"""Persist the editable edition independently from AstrBot's advanced settings."""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .catalog import COLUMNS, PROVINCES
from .game_catalog import GAMES
from .platforms import QQ_PLATFORMS, delivery_route

MAX_ITEMS = 20


class Schedule(BaseModel):
    """A weekly recurrence in China Standard Time."""

    model_config = ConfigDict(extra="forbid", strict=True)
    time: str = Field(default="08:00", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    days: list[int] = Field(
        default_factory=lambda: list(range(7)), min_length=1, max_length=7
    )

    @field_validator("days")
    @classmethod
    def _weekdays(cls, days):
        if not set(days) <= set(range(7)):
            raise ValueError("请选择有效的星期。")
        return sorted(set(days))

    def due(self, now: datetime) -> bool:
        """Check today's delivery window.

        Args:
            now: Current time in UTC+8.

        Returns:
            Whether this issue is due, including retries.
        """
        hour, minute = map(int, self.time.split(":"))
        return (
            now.weekday() in self.days
            and 0 <= (now.hour - hour) * 60 + now.minute - minute < 15
        )


class Station(BaseModel):
    """Station names stay stable when the NMC rotates station identifiers."""

    model_config = ConfigDict(extra="forbid", strict=True)
    province: str = "ABJ"
    city: str = Field(default="北京", min_length=1, max_length=40)

    @field_validator("province")
    @classmethod
    def _province(cls, value):
        if value not in PROVINCES:
            raise ValueError("请重新选择省份。")
        return value


class Location(Station):
    """Preserve the original first station and add up to five more cities."""

    others: list[Station] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def _unique(self) -> Self:
        stations = [self, *self.others]
        if len({(s.province, s.city) for s in stations}) != len(stations):
            raise ValueError("天气地区不能重复。")
        return self


class ColumnOptions(BaseModel):
    """Optional refinements applied before the final per-section cut."""

    model_config = ConfigDict(extra="forbid", strict=True)
    limit: int = Field(default=0, ge=0, le=MAX_ITEMS)
    detail: bool = True
    show_note: bool = True
    covers: bool = True
    include: str = Field(default="", max_length=120)
    exclude: str = Field(default="", max_length=120)
    hours: Literal[6, 12, 24] = 24
    selected: bool = False
    priority: bool = False
    families: list[Literal["手机", "电脑与外设", "DIY 硬件"]] = Field(
        default_factory=lambda: ["手机", "电脑与外设", "DIY 硬件"],
        min_length=1,
        max_length=3,
    )
    discount: int = Field(default=0, ge=0, le=100)
    price: int = Field(default=0, ge=0, le=9999)
    sort: Literal["store", "discount", "price"] = "store"
    upcoming: bool = True
    days: Literal[1, 3, 7, 14] = 14
    plays: int = Field(default=0, ge=0, le=100000)
    pending: bool = False
    live: bool = True
    forecast_wind: bool = False
    humidity: bool = True
    live_wind: bool = True
    feels_like: bool = True
    pressure: bool = False
    rain: bool = False
    wind_speed: bool = False


class Profile(BaseModel):
    """Settings shared by manual and scheduled editions."""

    model_config = ConfigDict(extra="forbid", strict=True)
    modules: list[str] = Field(
        default_factory=lambda: [
            "weather",
            "news",
            "ai",
            "digital",
            "steam",
            "epic",
            "games",
        ],
        min_length=1,
        max_length=len(COLUMNS),
    )
    options: dict[str, ColumnOptions] = Field(default_factory=dict)
    location: Location = Field(default_factory=Location)

    @field_validator("options")
    @classmethod
    def _options(cls, value):
        if not value.keys() <= COLUMNS.keys():
            raise ValueError("未知栏目。")
        return value

    games: list[str] = Field(default_factory=list, max_length=len(GAMES))
    limit: int = Field(default=6, ge=1, le=MAX_ITEMS)
    font: str = Field(
        default="", max_length=127, pattern=r"^(?:system:)?[^/\\:\x00-\x1f]*$"
    )
    theme: Literal["dawn", "night"] = "dawn"
    enabled: bool = False
    schedules: list[Schedule] = Field(
        default_factory=lambda: [Schedule()], min_length=1, max_length=8
    )

    @field_validator("modules", "games")
    @classmethod
    def _valid_list(cls, value, info):
        catalog = GAMES if info.field_name == "games" else COLUMNS
        if len(set(value)) != len(value) or not set(value) <= catalog.keys():
            raise ValueError("请检查栏目和游戏选择。")
        return value


class Session(BaseModel):
    """Store only overridden fields so later default edits propagate."""

    model_config = ConfigDict(extra="forbid", strict=True)
    target: str = Field(
        max_length=512,
        pattern=r"^[^:\s]+:(GroupMessage|FriendMessage|OtherMessage):\S+$",
    )
    label: str = Field(default="", max_length=40)
    overrides: dict = Field(default_factory=dict)
    allowlisted: bool = False
    blocklisted: bool = False

    def resolve(self, defaults: Profile) -> Profile:
        """Merge explicit fields over current defaults.

        Args:
            defaults: Bot-wide profile.

        Returns:
            A validated profile, including any explicit False values.
        """
        data = defaults.model_dump() | self.overrides
        if "options" in self.overrides and isinstance(self.overrides["options"], dict):
            data["options"] = defaults.options | self.overrides["options"]
        return Profile.model_validate(data)


class Settings(BaseModel):
    """Configuration stored in StarTools' private plugin data directory."""

    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[2] = 2
    delivery_mode: Literal["whitelist", "blacklist"] = "whitelist"
    defaults: Profile = Field(default_factory=Profile)
    sessions: list[Session] = Field(default_factory=list, max_length=200)

    @model_validator(mode="before")
    @classmethod
    def _upgrade_game_scope(cls, data):
        # Historical defaults were always serialized. Explicit session overrides
        # and later choices of these same three games must survive a reload.
        if isinstance(data, dict) and "schema_version" not in data:
            defaults = data.get("defaults")
            if isinstance(defaults, dict) and defaults.get("games") == [
                "原神",
                "崩坏：星穹铁道",
                "绝区零",
            ]:
                return {**data, "defaults": {**defaults, "games": []}}
        return data

    @model_validator(mode="after")
    def _check_sessions(self) -> Self:
        if len({s.target for s in self.sessions}) != len(self.sessions):
            raise ValueError("会话重复，请检查 UMO。")
        for session in self.sessions:
            session.resolve(self.defaults)
        return self

    def permits_delivery(self, session: Session) -> bool:
        """Apply the current list to a registered destination before scheduling.

        Args:
            session: An entry from this settings snapshot.

        Returns:
            Membership in the whitelist or absence from the blacklist.
        """
        return (
            session.allowlisted
            if self.delivery_mode == "whitelist"
            else not session.blocklisted
        )

    def for_target(
        self, target: str, *, adapter: str | None = None, group_id: str = ""
    ) -> Profile:
        """Resolve a platform-specific UMO for a manual request.

        Args:
            target: Full unified message origin.
            adapter: Adapter type for platforms using per-sender group sessions.
            group_id: Original platform group ID from the incoming event.

        Returns:
            Session profile or the current default.
        """
        for session in self.sessions:
            if session.target == target:
                return session.resolve(self.defaults)
        if group_id and (adapter in QQ_PLATFORMS or adapter in {"slack", "lark"}):
            bot, kind, _ = target.split(":", 2)
            if kind == "GroupMessage":
                for session in self.sessions:
                    if delivery_route(session.target, adapter) == (
                        bot,
                        kind,
                        str(group_id),
                    ):
                        return session.resolve(self.defaults)
        return self.defaults
