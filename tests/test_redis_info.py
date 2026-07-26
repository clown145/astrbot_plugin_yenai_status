import asyncio

import redis.asyncio as redis

from astrbot_plugin_yenai_status.collectors import redis_info


class FakeClient:
    closed = False

    async def info(self):
        return {
            "redis_version": "7.2.0",
            "uptime_in_seconds": 120,
            "used_memory": 1024,
            "used_memory_human": "1K",
            "used_memory_peak": 2048,
            "used_memory_peak_human": "2K",
            "connected_clients": 2,
            "blocked_clients": 0,
        }

    async def config_get(self, key):
        raise redis.ResponseError("NOPERM")

    async def aclose(self):
        self.closed = True


def test_redis_info_survives_config_acl_failure(monkeypatch):
    client = FakeClient()
    monkeypatch.setattr(redis_info.redis, "from_url", lambda *args, **kwargs: client)

    result = asyncio.run(redis_info.collect_redis("redis://example", 1.0))

    assert result is not None
    assert result["version"] == "7.2.0"
    assert result["memory_percent"] is None
    assert client.closed
