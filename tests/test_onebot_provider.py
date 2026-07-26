import asyncio
from datetime import datetime, timedelta, timezone

from astrbot_plugin_yenai_status.collectors.platforms.base import (
    PlatformCollectionContext,
)
from astrbot_plugin_yenai_status.collectors.platforms.onebot import (
    OneBotPlatformProvider,
)
from astrbot_plugin_yenai_status.models import PlatformTarget
from astrbot_plugin_yenai_status.services.message_stats import MessageStatsStore


class FakeLogger:
    def debug(self, *args):
        return None


class FakeMeta:
    id = "onebot-main"
    name = "aiocqhttp"
    adapter_display_name = "OneBot"


class FakeClient:
    async def call_action(self, action, **params):
        payloads = {
            "get_login_info": {"user_id": 10001, "nickname": "测试机器人"},
            "get_friend_list": [{"user_id": 1}, {"user_id": 2}],
            "get_group_list": [
                {"group_id": 1, "member_count": 10},
                {"group_id": 2, "member_count": 20},
            ],
            "get_version_info": {"app_name": "NapCat", "app_version": "4.8.0"},
            "get_status": {"online": True, "good": True},
        }
        return payloads[action]


class FakePlatform:
    bot = FakeClient()

    def meta(self):
        return FakeMeta()

    def get_stats(self):
        started = datetime.now(timezone.utc) - timedelta(hours=2)
        return {"status": "running", "started_at": started.isoformat()}


def test_onebot_provider_maps_supported_fields():
    async def scenario():
        async def load():
            return {}

        async def save(data):
            return None

        store = MessageStatsStore(load, save, 3600, lambda *_: None)
        await store.initialize()
        await store.increase_received("onebot-main:10001", 3)
        await store.increase_sent("onebot-main:10001", 2, 1)
        provider = OneBotPlatformProvider(1.0, FakeLogger())
        card = await provider.collect(
            PlatformCollectionContext(
                target=PlatformTarget(
                    platform_id="onebot-main",
                    platform_name="aiocqhttp",
                    self_id="10001",
                    platform=FakePlatform(),
                ),
                stats=store,
                default_avatar="data:image/jpeg;base64,default",
                astrbot_version="4.26.7",
            ),
        )
        assert card.nickname == "测试机器人"
        assert card.platform == "NapCat v4.8.0"
        assert [(item.suffix, item.value) for item in card.contacts] == [
            ("好友", 2),
            ("群组", 2),
            ("群员", 30),
        ]
        assert [(item.suffix, item.value) for item in card.messages] == [
            ("收", 3),
            ("发", 2),
            ("图片", 1),
        ]
        await store.close()

    asyncio.run(scenario())
