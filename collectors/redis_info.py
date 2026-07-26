from __future__ import annotations

from typing import Any

import psutil
import redis.asyncio as redis

from ..formatting import format_bytes, format_duration


async def collect_redis(url: str, timeout: float) -> dict[str, Any] | None:
    client = redis.from_url(
        url,
        socket_connect_timeout=timeout,
        socket_timeout=timeout,
        decode_responses=True,
    )
    try:
        info = await client.info()
        memory = await client.config_get("maxmemory")
        max_memory = int(memory.get("maxmemory", 0) or 0)
        used_memory = int(info.get("used_memory", 0) or 0)
        effective_max = max_memory or psutil.virtual_memory().total
        keyspace = {}
        for key, value in info.items():
            if key.startswith("db") and isinstance(value, dict):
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
                min(100.0, used_memory / effective_max * 100) if effective_max else 0.0
            ),
            "max_memory": format_bytes(max_memory) if max_memory else None,
            "connected_clients": int(info.get("connected_clients", 0) or 0),
            "blocked_clients": int(info.get("blocked_clients", 0) or 0),
            "keyspace": keyspace,
        }
    except (redis.RedisError, OSError, ValueError):
        return None
    finally:
        await client.aclose()
