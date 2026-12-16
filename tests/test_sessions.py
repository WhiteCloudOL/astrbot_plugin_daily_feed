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
                Session(target=FIRST, allowlisted=True),
                Session(target=SECOND, allowlisted=True),
                Session(
                    target="third:FriendMessage:77",
                    allowlisted=True,
                    overrides={"schedules": [{"days": [3], "time": "08:00"}]},
                ),
            ],
        )
        now = datetime(2026, 1, 2, 8, 0, tzinfo=CST)
        for offset in [0, 1, 2, 20]:
            scheduler = DeliveryScheduler(path, Builder(), send)
            await scheduler.dispatch(lambda: prefs, now + timedelta(minutes=offset))

    asyncio.run(run())
    assert deliveries == [FIRST, SECOND, SECOND]


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("whitelist", [FIRST]), ("blacklist", [FIRST, "third:FriendMessage:77"])],
)
def test_delivery_lists_filter_schedules_without_blocking_chat(
    tmp_path, mode, expected
):
    class Builder:
        async def build(self, profile, *, scheduled):
            return b"png"

    delivered = []

    async def send(target, png):
        delivered.append(target)
        return True

    prefs = Settings(
        defaults=Profile(enabled=True),
        sessions=[
            Session(target=FIRST, allowlisted=True),
            Session(target=SECOND, blocklisted=True, overrides={"modules": ["ai"]}),
            Session(target="third:FriendMessage:77"),
        ],
    )
    assert prefs.delivery_mode == "whitelist"
    prefs.delivery_mode = mode
    assert prefs.for_target(SECOND).modules == ["ai"]
    scheduler = DeliveryScheduler(tmp_path / "state.json", Builder(), send)
    asyncio.run(scheduler.dispatch(lambda: prefs, datetime(2026, 1, 2, 8, tzinfo=CST)))
    assert delivered == expected


def test_legacy_default_games_expand_once_without_overwriting_explicit_scopes():
    old = ["原神", "崩坏：星穹铁道", "绝区零"]
    chat = "bot:GroupMessage:21"
    settings = Settings.model_validate(
        {
            "defaults": {"games": old},
            "sessions": [{"target": chat, "overrides": {"games": old}}],
        }
    )
    assert settings.defaults.games == []
    assert settings.for_target(chat).games == old
    assert Settings.model_validate(
        {"defaults": {"games": ["鸣潮"]}}
    ).defaults.games == ["鸣潮"]
    settings.defaults.games = old
    settings.sessions[0].overrides["games"] = []
    saved = Settings.model_validate_json(settings.model_dump_json())
    assert saved.defaults.games == old
    assert saved.for_target(chat).games == []


def test_scheduled_send_cancels_stale_edition_and_preserves_unreadable_ledger(tmp_path):
    prefs = Settings(
        defaults=Profile(enabled=True),
        sessions=[Session(target=FIRST, allowlisted=True)],
    )
    current = prefs
    rendered = []
    delivered = []

    class Builder:
        async def build(self, profile, *, scheduled):
            nonlocal current
            rendered.append(profile.modules)
            current = prefs.model_copy(deep=True)
            current.defaults.modules = ["news"]
            return b"old"

    async def send(target, image):
        delivered.append(target)
        return True

    path = tmp_path / "delivery.json"
    now = datetime(2026, 1, 2, 8, tzinfo=CST)
    scheduler = DeliveryScheduler(path, Builder(), send)
    asyncio.run(scheduler.dispatch(lambda: current, now))
    assert len(rendered) == 1 and not delivered and not path.exists()

    path.write_text("{", encoding="utf8")
    scheduler = DeliveryScheduler(path, Builder(), send)
    asyncio.run(scheduler.dispatch(lambda: prefs, now))
    assert len(rendered) == 1 and not delivered and path.read_text("utf8") == "{"


def test_platform_routes_preserve_topics_and_never_turn_chats_into_public_posts():
    from types import SimpleNamespace

    from daily_feed.platforms import can_deliver

    meta = SimpleNamespace(id="demo", name="telegram")
    platform = SimpleNamespace(meta=lambda: meta, enable_file_upload=True)
    assert can_deliver(platform, "demo:GroupMessage:-10027#42")
    assert not can_deliver(platform, "other:GroupMessage:-10027#42")
    with pytest.raises(ValueError):
        can_deliver(platform, "demo:GroupMessage:-10027#bad")
    meta.name = "satori"
    assert can_deliver(platform, "demo:GroupMessage:room_42:channel")
    meta.name = "misskey"
    assert can_deliver(platform, "demo:FriendMessage:chat%42")
    assert not can_deliver(platform, "demo:FriendMessage:note%42")
    assert not can_deliver(platform, "demo:FriendMessage:chat%unknown")
    meta.name = "wecom_ai_bot"
    assert not can_deliver(platform, "demo:GroupMessage:42")
    meta.name = "wecom"
    platform.agent_id = 1
    platform.client = SimpleNamespace(kf_message=True)
    assert not can_deliver(platform, "demo:FriendMessage:42")


def test_overlapping_scheduler_polls_and_disk_failure_do_not_repeat_sends(tmp_path):
    delivered = []
    path = tmp_path / "state.json"
    prefs = Settings(
        defaults=Profile(enabled=True),
        sessions=[Session(target=t, allowlisted=True) for t in (FIRST, SECOND)],
    )
    now = datetime(2026, 1, 2, 8, tzinfo=CST)

    class Builder:
        async def build(self, profile, *, scheduled):
            await asyncio.sleep(0)
            return b"jpg"

    async def send(target, image):
        delivered.append(target)
        return True

    async def run():
        scheduler = DeliveryScheduler(path, Builder(), send)
        path.mkdir()
        await asyncio.gather(
            *(scheduler.dispatch(lambda: prefs, now) for _ in range(2))
        )
        assert delivered == [FIRST]
        path.rmdir()
        await scheduler.dispatch(lambda: prefs, now)
        await DeliveryScheduler(path, Builder(), send).dispatch(lambda: prefs, now)
        assert delivered == [FIRST, SECOND]

    asyncio.run(run())


def test_isolated_group_queries_keep_instance_and_topic_boundaries():
    settings = Settings(
        sessions=[Session(target=FIRST, overrides={"modules": ["news"]})]
    )
    for adapter, address in [("aiocqhttp", "12_77"), ("lark", "ou_12%77")]:
        assert settings.for_target(
            f"alpha:GroupMessage:{address}", adapter=adapter, group_id="77"
        ).modules == ["news"]
        assert (
            settings.for_target(
                f"beta:GroupMessage:{address}", adapter=adapter, group_id="77"
            )
            is settings.defaults
        )
    assert (
        settings.for_target(
            "alpha:GroupMessage:77#2", adapter="telegram", group_id="77"
        )
        is settings.defaults
    )
    assert (
        settings.for_target(
            "alpha:FriendMessage:77", adapter="aiocqhttp", group_id="77"
        )
        is settings.defaults
    )
