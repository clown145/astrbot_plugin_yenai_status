import asyncio

from astrbot_plugin_yenai_status.services.message_stats import MessageStatsStore


def test_message_stats_are_atomic_and_persisted():
    async def scenario():
        saved = []

        async def load():
            return {}

        async def save(data):
            saved.append(data)

        store = MessageStatsStore(load, save, 3600, lambda *_: None)
        await store.initialize()
        await asyncio.gather(
            *(store.increase_received("onebot:10001") for _ in range(20)),
        )
        await store.increase_sent("onebot:10001", images=2)
        snapshot = await store.snapshot("onebot:10001")
        assert snapshot is not None
        assert snapshot["total"] == {"received": 20, "sent": 1, "images": 2}
        assert snapshot["today"]["received"] == 20
        await store.close()
        assert saved[-1]["onebot:10001"]["total"]["images"] == 2

    asyncio.run(scenario())


def test_message_stats_normalize_old_data():
    async def scenario():
        async def load():
            return {
                "onebot:10001": {
                    "total": {"received": "4", "sent": None},
                    "today": "invalid",
                },
            }

        async def save(data):
            return None

        store = MessageStatsStore(load, save, 3600, lambda *_: None)
        await store.initialize()
        snapshot = await store.snapshot("onebot:10001")
        assert snapshot is not None
        assert snapshot["total"] == {"received": 4, "sent": 0, "images": 0}
        assert snapshot["today"]["received"] == 0
        await store.close()

    asyncio.run(scenario())
