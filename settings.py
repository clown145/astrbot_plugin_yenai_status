from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _boolean(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1", "on"}:
            return True
        if normalized in {"false", "no", "0", "off"}:
            return False
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, float) and math.isfinite(value):
        return bool(value)
    return default


def _integer(
    value: Any,
    default: int,
    minimum: int,
    maximum: int | None = None,
) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError, OverflowError):
        result = default
    result = max(minimum, result)
    return min(maximum, result) if maximum is not None else result


def _number(
    value: Any,
    default: float,
    minimum: float,
    maximum: float | None = None,
) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        result = default
    if not math.isfinite(result):
        result = default
    result = max(minimum, result)
    return min(maximum, result) if maximum is not None else result


def _string(value: Any, default: str) -> str:
    return value.strip() if isinstance(value, str) else default


@dataclass(slots=True)
class NetworkSite:
    name: str
    url: str


@dataclass(slots=True)
class Settings:
    enable_pro: bool = True
    pro_admin_only: bool = True
    status_admin_only: bool = True
    monitor_admin_only: bool = True
    show_python: bool = True
    show_swap: bool = True
    show_gpu: bool = True
    show_processes: bool = True
    show_fastfetch: bool = True
    monitor_enabled: bool = True
    monitor_interval: int = 60
    monitor_history_size: int = 60
    stats_flush_interval: int = 60
    process_limit: int = 6
    onebot_timeout: float = 5.0
    background_url: str = "https://t.alcy.cc/mp"
    background_timeout: float = 5.0
    default_background: str = "random"
    fallback_avatar: str = ""
    background_cache_entries: int = 16
    background_cache_mb: int = 32
    network_test_enabled: bool = True
    network_timeout: float = 5.0
    network_sites: list[NetworkSite] = field(default_factory=list)
    redis_enabled: bool = False
    redis_url: str = "redis://localhost:6379/0"
    redis_timeout: float = 3.0
    image_quality: int = 80
    render_timeout: float = 45.0
    render_queue_timeout: float = 2.0

    @classmethod
    def from_mapping(cls, config: Mapping[str, Any]) -> Settings:
        defaults = cls()
        display = _mapping(config.get("display"))
        monitor = _mapping(config.get("monitor"))
        onebot = _mapping(config.get("onebot"))
        background = _mapping(config.get("background"))
        network = _mapping(config.get("network_test"))
        redis = _mapping(config.get("redis"))
        render = _mapping(config.get("render"))
        sites = []
        configured_sites = network.get("sites", [])
        if not isinstance(configured_sites, list | tuple):
            configured_sites = []
        for item in configured_sites:
            if not isinstance(item, Mapping):
                continue
            name = _string(item.get("name"), "")
            url = _string(item.get("url"), "")
            if name and url:
                sites.append(NetworkSite(name=name, url=url))

        return cls(
            enable_pro=_boolean(config.get("enable_pro"), defaults.enable_pro),
            pro_admin_only=_boolean(
                config.get("pro_admin_only"),
                defaults.pro_admin_only,
            ),
            status_admin_only=_boolean(
                config.get("status_admin_only"),
                defaults.status_admin_only,
            ),
            monitor_admin_only=_boolean(
                config.get("monitor_admin_only"),
                defaults.monitor_admin_only,
            ),
            show_python=_boolean(
                display.get("show_python"),
                defaults.show_python,
            ),
            show_swap=_boolean(display.get("show_swap"), defaults.show_swap),
            show_gpu=_boolean(display.get("show_gpu"), defaults.show_gpu),
            show_processes=_boolean(
                display.get("show_processes"),
                defaults.show_processes,
            ),
            show_fastfetch=_boolean(
                display.get("show_fastfetch"),
                defaults.show_fastfetch,
            ),
            monitor_enabled=_boolean(
                monitor.get("enabled"),
                defaults.monitor_enabled,
            ),
            monitor_interval=_integer(
                monitor.get("interval"),
                defaults.monitor_interval,
                5,
            ),
            monitor_history_size=_integer(
                monitor.get("history_size"),
                defaults.monitor_history_size,
                10,
            ),
            stats_flush_interval=_integer(
                monitor.get("stats_flush_interval"),
                defaults.stats_flush_interval,
                10,
            ),
            process_limit=_integer(
                display.get("process_limit"),
                defaults.process_limit,
                1,
                20,
            ),
            onebot_timeout=_number(
                onebot.get("timeout"),
                defaults.onebot_timeout,
                1.0,
            ),
            background_url=_string(
                background.get("url"),
                defaults.background_url,
            ),
            background_timeout=_number(
                background.get("timeout"),
                defaults.background_timeout,
                1.0,
            ),
            default_background=_string(
                background.get("default"),
                defaults.default_background,
            ),
            fallback_avatar=_string(
                background.get(
                    "fallback_avatar",
                    display.get("fallback_avatar_path", ""),
                ),
                "",
            ),
            background_cache_entries=_integer(
                background.get("cache_entries"),
                defaults.background_cache_entries,
                1,
                128,
            ),
            background_cache_mb=_integer(
                background.get("cache_mb"),
                defaults.background_cache_mb,
                16,
                256,
            ),
            network_test_enabled=_boolean(
                network.get("enabled"),
                defaults.network_test_enabled,
            ),
            network_timeout=_number(
                network.get("timeout"),
                defaults.network_timeout,
                1.0,
            ),
            network_sites=sites,
            redis_enabled=_boolean(
                redis.get("enabled"),
                defaults.redis_enabled,
            ),
            redis_url=_string(redis.get("url"), defaults.redis_url),
            redis_timeout=_number(
                redis.get("timeout"),
                defaults.redis_timeout,
                1.0,
            ),
            image_quality=_integer(
                render.get("quality"),
                defaults.image_quality,
                40,
                100,
            ),
            render_timeout=_number(
                render.get("timeout"),
                defaults.render_timeout,
                5.0,
                180.0,
            ),
            render_queue_timeout=_number(
                render.get("queue_timeout"),
                defaults.render_queue_timeout,
                0.1,
                30.0,
            ),
        )
