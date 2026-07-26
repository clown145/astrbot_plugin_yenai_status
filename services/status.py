from __future__ import annotations

import asyncio
import platform
from collections.abc import Awaitable
from datetime import datetime
from typing import Any, TypeVar

from ..collectors.network import collect_network
from ..collectors.platforms import PlatformProviderRegistry
from ..collectors.platforms.base import PlatformCollectionContext
from ..collectors.redis_info import collect_redis
from ..collectors.system import (
    collect_disks,
    collect_fastfetch,
    collect_overview,
    collect_processes,
    collect_resources,
)
from ..formatting import format_bytes
from ..models import PlatformTarget
from ..settings import Settings
from .avatar import FallbackAvatarProvider
from .background import BackgroundAsset, BackgroundService
from .message_stats import MessageStatsStore
from .monitor import SystemMonitor

T = TypeVar("T")


class StatusService:
    """聚合状态页所需的各类数据。"""

    def __init__(
        self,
        context: Any,
        settings: Settings,
        stats: MessageStatsStore,
        monitor: SystemMonitor,
        registry: PlatformProviderRegistry,
        background: BackgroundService,
        fallback_avatar: FallbackAvatarProvider,
        astrbot_version: str,
        plugin_version: str,
        logger: Any,
    ) -> None:
        self._context = context
        self._settings = settings
        self._stats = stats
        self._monitor = monitor
        self._registry = registry
        self._background = background
        self._fallback_avatar = fallback_avatar
        self._astrbot_version = astrbot_version
        self._plugin_version = plugin_version
        self._logger = logger

    async def collect(self, event: Any, is_pro: bool) -> dict[str, Any]:
        monitor_data = await self._monitor.snapshot()
        session = event.unified_msg_origin
        background = await self._background.get(session)
        default_avatar = await self._fallback_avatar.get()
        (
            bot_cards,
            overview,
            resources,
            disks,
            network,
            redis_info,
            processes,
            fastfetch,
        ) = await asyncio.gather(
            self._collect_platforms(event, is_pro, default_avatar),
            self._safe(collect_overview(self._context), {}),
            self._safe(
                collect_resources(
                    self._settings.show_swap,
                    self._settings.show_python,
                    self._settings.show_gpu,
                ),
                [],
            ),
            self._safe(collect_disks(), []),
            self._safe(
                collect_network(
                    monitor_data,
                    self._settings.network_sites,
                    self._settings.network_timeout,
                    self._settings.network_test_enabled and is_pro,
                ),
                {},
            ),
            self._safe(
                collect_redis(
                    self._settings.redis_url,
                    self._settings.redis_timeout,
                )
                if self._settings.redis_enabled
                else _constant(None),
                None,
            ),
            self._safe(
                collect_processes(self._settings.process_limit)
                if self._settings.show_processes and is_pro
                else _constant(None),
                None,
            ),
            self._safe(
                collect_fastfetch()
                if self._settings.show_fastfetch
                else _constant(None),
                None,
            ),
        )
        current = monitor_data.get("current", {})
        return {
            "bots": [item.to_render_dict() for item in bot_cards],
            "overview": overview,
            "resources": resources,
            "disks": disks,
            "disk_io": {
                "name": "Disk IO",
                "read": format_bytes(current.get("disk_read", 0)),
                "write": format_bytes(current.get("disk_write", 0)),
            },
            "network": network,
            "redis": redis_info,
            "processes": processes,
            "fastfetch": fastfetch,
            "chart": monitor_data.get("chart", {}),
            "background": background.data_uri,
            "time": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
            "is_pro": is_pro,
            "style": {
                "high": "#d73403",
                "medium": "#ffa500",
                "low": "#84A0DF",
                "bot_name": "#000000",
            },
            "copyright": (
                f"AstrBot <span class='version'>v{self._astrbot_version}</span>"
                " & Status Panel "
                f"<span class='version'>v{self._plugin_version}</span><br>"
                f"Python <span class='version'>v{platform.python_version()}</span>"
            ),
        }

    async def collect_monitor(self, event: Any) -> dict[str, Any]:
        background = await self._background.get(event.unified_msg_origin)
        monitor_data = await self._monitor.snapshot()
        return monitor_data | {
            "background": background.data_uri,
            "copyright": (
                f"AstrBot <span class='version'>v{self._astrbot_version}</span>"
                " & Status Panel"
            ),
        }

    def last_background(self, session: str) -> BackgroundAsset | None:
        return self._background.last(session)

    async def _collect_platforms(
        self,
        event: Any,
        is_pro: bool,
        default_avatar: str,
    ) -> list[Any]:
        targets = self._platform_targets(event, is_pro)
        contexts = [
            PlatformCollectionContext(
                target=target,
                stats=self._stats,
                default_avatar=default_avatar,
                astrbot_version=self._astrbot_version,
            )
            for target in targets
        ]
        return await asyncio.gather(
            *(self._registry.collect(item) for item in contexts),
        )

    def _platform_targets(self, event: Any, is_pro: bool) -> list[PlatformTarget]:
        current_id = event.get_platform_id()
        current = self._get_platform(current_id)
        platforms = [current] if current else []
        if is_pro:
            manager = getattr(self._context, "platform_manager", None)
            get_insts = getattr(manager, "get_insts", None)
            if callable(get_insts):
                platforms = list(get_insts())
        if not platforms:
            return [
                PlatformTarget(
                    platform_id=current_id,
                    platform_name=event.get_platform_name(),
                    self_id=event.get_self_id(),
                    platform=None,
                    event=event,
                ),
            ]

        result = []
        for item in platforms:
            meta = item.meta()
            is_current = meta.id == current_id
            result.append(
                PlatformTarget(
                    platform_id=meta.id,
                    platform_name=meta.name,
                    self_id=event.get_self_id() if is_current else "",
                    platform=item,
                    event=event if is_current else None,
                ),
            )
        result.sort(key=lambda item: item.platform_id != current_id)
        return result

    def _get_platform(self, platform_id: str) -> Any | None:
        getter = getattr(self._context, "get_platform_inst", None)
        if callable(getter):
            return getter(platform_id)
        manager = getattr(self._context, "platform_manager", None)
        get_insts = getattr(manager, "get_insts", None)
        if callable(get_insts):
            return next(
                (item for item in get_insts() if item.meta().id == platform_id),
                None,
            )
        return None

    async def _safe(self, task: Awaitable[T], default: T) -> T:
        try:
            return await task
        except Exception as exc:
            self._logger.warning("状态数据采集失败: %s", exc)
            return default


async def _constant(value: T) -> T:
    return value
