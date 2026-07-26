import asyncio
from datetime import datetime, timedelta, timezone

from astrbot_plugin_yenai_status.collectors.platforms.discord import (
    DiscordPlatformProvider,
)
from astrbot_plugin_yenai_status.collectors.platforms.telegram import (
    TelegramPlatformProvider,
)
from astrbot_plugin_yenai_status.collectors.platforms.base import (
    PlatformCollectionContext,
)
from astrbot_plugin_yenai_status.models import PlatformTarget
from astrbot_plugin_yenai_status.services.message_stats import MessageStatsStore


class FakeMeta:
    def __init__(self, name: str, identifier: str) -> None:
        self.name = name
        self.id = identifier
        self.adapter_display_name = name.title()


class FakePlatform:
    def __init__(self, name: str, identifier: str, client) -> None:
        self._meta = FakeMeta(name, identifier)
        self.client = client

    def meta(self):
        return self._meta

    def get_stats(self):
        started = datetime.now(timezone.utc) - timedelta(hours=2)
        return {"status": "running", "started_at": started.isoformat()}


class FakeTelegramClient:
    async def get_me(self):
        return type(
            "TelegramBot",
            (),
            {"id": 123, "full_name": "状态机器人", "username": "status_bot"},
        )()


class FakeDiscordClient:
    def __init__(self) -> None:
        self.user = type(
            "DiscordBot",
            (),
            {
                "id": 456,
                "display_name": "Status Bot",
                "display_avatar": type(
                    "Avatar",
                    (),
                    {"url": "https://cdn.discordapp.com/avatar.png"},
                )(),
            },
        )()
        self.guilds = [
            type("Guild", (), {"member_count": 20})(),
            type("Guild", (), {"member_count": 30})(),
        ]


def test_telegram_and_discord_providers_map_supported_fields():
    async def scenario():
        async def load():
            return {}

        async def save(data):
            return None

        store = MessageStatsStore(load, save, 3600, lambda *_: None)
        await store.initialize()
        await store.increase_received("telegram-main:status_bot", 3)
        await store.increase_sent("telegram-main:status_bot", 2, 1)
        telegram = await TelegramPlatformProvider(1.0).collect(
            PlatformCollectionContext(
                target=PlatformTarget(
                    platform_id="telegram-main",
                    platform_name="telegram",
                    self_id="status_bot",
                    platform=FakePlatform(
                        "telegram",
                        "telegram-main",
                        FakeTelegramClient(),
                    ),
                ),
                stats=store,
                default_avatar="data:image/jpeg;base64,default",
                astrbot_version="4.26.7",
            ),
        )
        await store.increase_received("discord-main:456", 4)
        discord = await DiscordPlatformProvider().collect(
            PlatformCollectionContext(
                target=PlatformTarget(
                    platform_id="discord-main",
                    platform_name="discord",
                    self_id="456",
                    platform=FakePlatform(
                        "discord",
                        "discord-main",
                        FakeDiscordClient(),
                    ),
                ),
                stats=store,
                default_avatar="data:image/jpeg;base64,default",
                astrbot_version="4.26.7",
            ),
        )
        assert telegram.nickname == "状态机器人"
        assert telegram.platform == "Telegram"
        assert [(item.suffix, item.value) for item in telegram.messages] == [
            ("收", 3),
            ("发", 2),
            ("图片", 1),
        ]
        assert discord.avatar == "https://cdn.discordapp.com/avatar.png"
        assert [(item.suffix, item.value) for item in discord.contacts] == [
            ("服务器", 2),
            ("成员", 50),
        ]
        assert [(item.suffix, item.value) for item in discord.messages] == [
            ("收", 4),
            ("发", 0),
            ("图片", 0),
        ]
        await store.close()

    asyncio.run(scenario())
