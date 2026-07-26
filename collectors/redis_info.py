from __future__ import annotations

import logging
from typing import Any

import redis.asyncio as redis

from ..formatting import format_bytes, format_duration

_logger = logging.getLogger(__name__)


async def collect_redis(url: str, timeout: float) -> dict[str, Any] | None:
    client = None
    try:
        client = redis.from_url(
            url,
            socket_connect_timeout=timeout,
            socket_timeout=timeout,
            decode_responses=True,
        )
        info = await client.info()
        try:
            memory = await client.config_get("maxmemory")
        except (redis.RedisError, OSError):
            memory = {}
        max_memory = _nonnegative_int(memory.get("maxmemory", 0))
        used_memory = _nonnegative_int(info.get("used_memory", 0))
        keyspace = {}
        for key, value in info.items():
            if (
                isinstance(key, str)
                and key.startswith("db")
                and isinstance(value, dict)
            ):
                keyspace[key] = value
        return {
            "version": str(info.get("redis_version", "-")),
            "uptime": format_duration(info.get("uptime_in_seconds", 0)),
            "used_memory": str(
                info.get("used_memory_human") or format_bytes(used_memory),
            ),
            "used_memory_peak": str(
                info.get("used_memory_peak_human")
                or format_bytes(info.get("used_memory_peak", 0)),
            ),
            "memory_percent": (
                min(100.0, used_memory / max_memory * 100) if max_memory else None
            ),
            "max_memory": format_bytes(max_memory) if max_memory else None,
            "connected_clients": int(info.get("connected_clients", 0) or 0),
            "blocked_clients": int(info.get("blocked_clients", 0) or 0),
            "keyspace": keyspace,
        }
    except (redis.RedisError, OSError, ValueError):
        return None
    finally:
        if client is not None:
            try:
                await client.aclose()
            except Exception as exc:
                _logger.debug("关闭 Redis 客户端失败: %s", exc)


def _nonnegative_int(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 0
