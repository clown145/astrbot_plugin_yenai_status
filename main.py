from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from astrbot import __version__ as astrbot_version
from astrbot.api import AstrBotConfig, logger
from astrbot.api import message_components as Comp
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star

from .collectors.platforms import PlatformProviderRegistry
from .rendering import ReliableImageRenderer, TemplateRenderer
from .services.avatar import FallbackAvatarProvider
from .services.background import BackgroundService
from .services.message_stats import MessageStatsStore
from .services.monitor import SystemMonitor
from .services.status import StatusService
from .settings import Settings

STATUS_COMMAND_ALIASES = ["zt", "状态pro", "状态p", "ztp"]
PRO_STATUS_COMMANDS = ("状态pro", "状态p", "ztp")


def is_pro_status_command(message: str) -> bool:
    return message.strip().lower().endswith(PRO_STATUS_COMMANDS)


class StatusPanelPlugin(Star):
    """状态图片插件。"""

    def __init__(self, context: Context, config: AstrBotConfig) -> None:
        super().__init__(context)
        self.config = config
        self._logger = logger
        self.settings = Settings.from_mapping(config)
        self.plugin_dir = Path(__file__).resolve().parent
        self.renderer = TemplateRenderer(self.plugin_dir)
        self.image_renderer = ReliableImageRenderer(self.html_render, self._logger)
        self.monitor = SystemMonitor(
            self.settings.monitor_interval,
            self.settings.monitor_history_size,
        )
        self.stats = MessageStatsStore(
            self._load_stats,
            self._save_stats,
            self.settings.stats_flush_interval,
            self._log_service_error,
        )
        self._platform_registry = PlatformProviderRegistry(
            self.settings.onebot_timeout,
            self._logger,
        )
        background = BackgroundService(
            self.plugin_dir / "resources" / "img" / "bg",
            self.settings.background_url,
            self.settings.default_background,
            self.settings.background_timeout,
            self._logger,
        )
        self.status_service = StatusService(
            context=context,
            settings=self.settings,
            stats=self.stats,
            monitor=self.monitor,
            registry=self._platform_registry,
            background=background,
            fallback_avatar=FallbackAvatarProvider(
                self.renderer.assets,
                self.settings.fallback_avatar,
                self.plugin_dir,
                self.settings.background_timeout,
                self._logger,
            ),
            astrbot_version=astrbot_version,
            logger=self._logger,
        )
        self._render_lock = asyncio.Lock()
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        await self.stats.initialize()
        if self.settings.monitor_enabled:
            await self.monitor.start()
        self._initialized = True

    async def terminate(self) -> None:
        if not self._initialized:
            return
        await self.monitor.close()
        await self.stats.close()
        self._initialized = False

    @filter.event_message_type(filter.EventMessageType.ALL, priority=9999)
    async def count_received(self, event: AstrMessageEvent) -> None:
        if not self._platform_registry.supports_message_stats(
            event.get_platform_name(),
        ):
            return
        await self.stats.increase_received(self._stats_key(event))

    @filter.after_message_sent(priority=-9999)
    async def count_sent(self, event: AstrMessageEvent) -> None:
        if not self._platform_registry.supports_message_stats(
            event.get_platform_name(),
        ):
            return
        result = event.get_result()
        chain = getattr(result, "chain", []) if result else []
        images = sum(isinstance(item, Comp.Image) for item in chain)
        await self.stats.increase_sent(
            self._stats_key(event),
            amount=1,
            images=images,
        )

    @filter.command("状态", alias=STATUS_COMMAND_ALIASES, priority=10)
    async def show_status(self, event: AstrMessageEvent):
        is_pro = is_pro_status_command(event.get_message_str())
        if is_pro and not self.settings.enable_pro:
            yield event.plain_result("状态 Pro 未启用。")
            event.stop_event()
            return
        if is_pro and self.settings.pro_admin_only and not event.is_admin():
            yield event.plain_result("状态 Pro 仅限管理员使用。")
            event.stop_event()
            return
        async with self._render_lock:
            try:
                data = await self.status_service.collect(event, is_pro)
                payload = self.renderer.status_data(data)
                image = await self.image_renderer.render(
                    self.renderer.status_template,
                    payload,
                    self.settings.image_quality,
                )
                yield event.image_result(image)
            except Exception:
                self._logger.exception("状态图片生成失败")
                yield event.plain_result(
                    "状态图片生成失败，请稍后重试。",
                )
            event.stop_event()

    @filter.command("监控", alias=["状态监控"])
    async def show_monitor(self, event: AstrMessageEvent):
        async with self._render_lock:
            try:
                data = await self.status_service.collect_monitor(event)
                payload = self.renderer.monitor_data(data)
                image = await self.image_renderer.render(
                    self.renderer.monitor_template,
                    payload,
                    self.settings.image_quality,
                )
                yield event.image_result(image)
            except Exception:
                self._logger.exception("监控图片生成失败")
                yield event.plain_result(
                    "监控图片生成失败，请稍后重试。",
                )
            event.stop_event()

    @filter.command("状态原图", alias=["原图"])
    async def show_background(self, event: AstrMessageEvent):
        asset = self.status_service.last_background(event.unified_msg_origin)
        if asset is None:
            yield event.plain_result(
                "当前会话还没有生成过状态图片。",
            )
            event.stop_event()
            return
        yield event.chain_result([Comp.Image.fromBytes(asset.content)])
        event.stop_event()

    async def _load_stats(self) -> dict[str, Any]:
        data = await self.get_kv_data("message_stats", {})
        return data if isinstance(data, dict) else {}

    async def _save_stats(self, data: dict[str, Any]) -> None:
        await self.put_kv_data("message_stats", data)

    def _log_service_error(self, message: str, exc: BaseException) -> None:
        self._logger.error("%s: %s", message, exc)

    @staticmethod
    def _stats_key(event: AstrMessageEvent) -> str:
        return f"{event.get_platform_id()}:{event.get_self_id()}"
