from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


@dataclass(slots=True)
class NetworkSite:
    name: str
    url: str


@dataclass(slots=True)
class Settings:
    enable_pro: bool = True
    pro_admin_only: bool = True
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
    network_test_enabled: bool = True
    network_timeout: float = 5.0
    network_sites: list[NetworkSite] = field(default_factory=list)
    redis_enabled: bool = False
    redis_url: str = "redis://localhost:6379/0"
    redis_timeout: float = 3.0
    image_quality: int = 80

    @classmethod
    def from_mapping(cls, config: Mapping[str, Any]) -> Settings:
        display = _mapping(config.get("display"))
        monitor = _mapping(config.get("monitor"))
        onebot = _mapping(config.get("onebot"))
        background = _mapping(config.get("background"))
        network = _mapping(config.get("network_test"))
        redis = _mapping(config.get("redis"))
        render = _mapping(config.get("render"))
        sites = []
        for item in network.get("sites", []):
            if not isinstance(item, Mapping):
                continue
            name = str(item.get("name", "")).strip()
            url = str(item.get("url", "")).strip()
            if name and url:
                sites.append(NetworkSite(name=name, url=url))

        return cls(
            enable_pro=bool(config.get("enable_pro", True)),
            pro_admin_only=bool(config.get("pro_admin_only", True)),
            show_python=bool(display.get("show_python", True)),
            show_swap=bool(display.get("show_swap", True)),
            show_gpu=bool(display.get("show_gpu", True)),
            show_processes=bool(display.get("show_processes", True)),
            show_fastfetch=bool(display.get("show_fastfetch", True)),
            monitor_enabled=bool(monitor.get("enabled", True)),
            monitor_interval=max(5, int(monitor.get("interval", 60))),
            monitor_history_size=max(10, int(monitor.get("history_size", 60))),
            stats_flush_interval=max(
                10,
                int(monitor.get("stats_flush_interval", 60)),
            ),
            process_limit=max(1, min(20, int(display.get("process_limit", 6)))),
            onebot_timeout=max(1.0, float(onebot.get("timeout", 5.0))),
            background_url=str(background.get("url", "")).strip(),
            background_timeout=max(1.0, float(background.get("timeout", 5.0))),
            default_background=str(background.get("default", "random")),
            fallback_avatar=str(
                background.get(
                    "fallback_avatar",
                    display.get("fallback_avatar_path", ""),
                )
            ).strip(),
            network_test_enabled=bool(network.get("enabled", True)),
            network_timeout=max(1.0, float(network.get("timeout", 5.0))),
            network_sites=sites,
            redis_enabled=bool(redis.get("enabled", False)),
            redis_url=str(redis.get("url", "redis://localhost:6379/0")),
            redis_timeout=max(1.0, float(redis.get("timeout", 3.0))),
            image_quality=max(40, min(100, int(render.get("quality", 80)))),
        )
