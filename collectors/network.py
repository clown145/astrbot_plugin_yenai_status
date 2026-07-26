from __future__ import annotations

import asyncio
import time
from typing import Any

import aiohttp
import psutil

from ..formatting import split_bytes
from ..settings import NetworkSite


async def collect_network(
    monitor_data: dict[str, Any],
    sites: list[NetworkSite],
    timeout: float,
    test_enabled: bool,
) -> dict[str, Any]:
    counters = await asyncio.to_thread(psutil.net_io_counters)
    current = monitor_data.get("current", {})
    speed = {
        "speed": {
            "upload": split_bytes(current.get("network_upload", 0)),
            "download": split_bytes(current.get("network_download", 0)),
        },
        "traffic": {
            "upload": split_bytes(counters.bytes_sent if counters else 0),
            "download": split_bytes(counters.bytes_recv if counters else 0),
        },
    }
    tests = None
    if test_enabled and sites:
        tests = await _test_sites(sites, timeout)
    return {"speed": speed, "tests": tests}


async def _test_sites(
    sites: list[NetworkSite],
    timeout: float,
) -> list[dict[str, Any]]:
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=client_timeout, trust_env=True) as session:
        return await asyncio.gather(
            *(_test_site(session, site) for site in sites),
        )


async def _test_site(
    session: aiohttp.ClientSession,
    site: NetworkSite,
) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        async with session.get(site.url, allow_redirects=True) as response:
            delay = round((time.perf_counter() - started) * 1000)
            return {
                "name": site.name,
                "status": response.status,
                "delay": f"{delay}ms",
                "level": "bad" if delay > 2000 else "warn" if delay > 500 else "good",
            }
    except (aiohttp.ClientError, asyncio.TimeoutError):
        return {
            "name": site.name,
            "status": "-",
            "delay": "Timeout",
            "level": "bad",
        }
