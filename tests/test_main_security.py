import asyncio
from types import SimpleNamespace

from astrbot_plugin_yenai_status.main import StatusPanelPlugin


class FakeEvent:
    def __init__(self, message: str = "状态") -> None:
        self._message = message
        self.stopped = False

    def get_message_str(self) -> str:
        return self._message

    def is_admin(self) -> bool:
        return False

    def plain_result(self, message: str):
        return message

    def stop_event(self) -> None:
        self.stopped = True


def test_status_and_monitor_reject_non_admin_before_collection():
    async def scenario():
        plugin = object.__new__(StatusPanelPlugin)
        plugin.settings = SimpleNamespace(
            status_admin_only=True,
            monitor_admin_only=True,
        )

        status_event = FakeEvent()
        status_results = [result async for result in plugin.show_status(status_event)]
        assert status_results == ["状态信息仅限管理员查看。"]
        assert status_event.stopped

        monitor_event = FakeEvent("监控")
        monitor_results = [
            result async for result in plugin.show_monitor(monitor_event)
        ]
        assert monitor_results == ["状态监控仅限管理员查看。"]
        assert monitor_event.stopped

    asyncio.run(scenario())
