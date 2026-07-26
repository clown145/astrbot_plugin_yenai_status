import asyncio

from astrbot_plugin_yenai_status.services.monitor import SystemMonitor


class FakeLogger:
    def __init__(self) -> None:
        self.messages = []

    def warning(self, *args):
        self.messages.append(args)


def test_monitor_survives_transient_sampling_failure():
    async def scenario():
        logger = FakeLogger()
        monitor = SystemMonitor(0.01, 10, logger)

        def failing_sample():
            raise RuntimeError("temporary psutil failure")

        monitor._read_sample = failing_sample
        await monitor.start()
        await asyncio.sleep(0.03)
        assert monitor._task is not None
        assert not monitor._task.done()
        await monitor.close()
        assert monitor._task is None
        assert logger.messages

    asyncio.run(scenario())
