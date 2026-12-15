"""Platform scoping, inheritance and persistence across scheduler restarts."""

import asyncio
from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from daily_feed.delivery import DeliveryScheduler
from daily_feed.models import CST
from daily_feed.profiles import Profile, Schedule, Session, Settings

FIRST = "alpha:GroupMessage:77"
SECOND = "beta:GroupMessage:77"


def test_override_inherits_future_defaults_and_keeps_explicit_false():
    settings = Settings(
        defaults=Profile(enabled=True),
        sessions=[
            Session(target=FIRST, overrides={"enabled": False, "modules": ["news"]})
        ],
    )
    settings.defaults.theme = "night"
    loaded = Settings.model_validate_json(settings.model_dump_json())
    assert (
        loaded.for_target(FIRST).theme == "night"
        and not loaded.for_target(FIRST).enabled
    )
    assert loaded.for_target(FIRST).modules == ["news"]
    assert (
        loaded.for_target(SECOND).enabled
        and "steam" in loaded.for_target(SECOND).modules
    )


def test_reject_duplicate_targets_and_invalid_overrides_before_saving():
    with pytest.raises(ValidationError):
        Settings(sessions=[Session(target=FIRST), Session(target=FIRST)])
    with pytest.raises(ValidationError):
        Settings(sessions=[Session(target=FIRST, overrides={"modules": []})])


def test_scheduled_retry_only_reaches_the_failed_session(tmp_path):
    class Builder:
        async def build(self, profile, *, scheduled):
            return b"png"

    deliveries = []

    async def send(target, png):
        deliveries.append(target)
        return target == FIRST or deliveries.count(SECOND) > 1

    async def run():
        path = tmp_path / "success.json"
        prefs = Settings(
            defaults=Profile(
                enabled=True,
                schedules=[Schedule(time="08:00"), Schedule(time="08:00", days=[4])],
            ),
            sessions=[
                Session(target=FIRST),
                Session(target=SECOND),
                Session(
                    target="third:FriendMessage:77",
                    overrides={"schedules": [{"days": [3], "time": "08:00"}]},
                ),
            ],
        )
        now = datetime(2026, 1, 2, 8, 0, tzinfo=CST)
        for offset in [0, 1, 2, 20]:
            scheduler = DeliveryScheduler(path, Builder(), send)
            await scheduler.dispatch(prefs, now + timedelta(minutes=offset))

    asyncio.run(run())
    assert deliveries == [FIRST, SECOND, SECOND]
