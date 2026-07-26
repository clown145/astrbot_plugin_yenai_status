from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from astrbot import __version__ as astrbot_version
from astrbot.api import AstrBotConfig, logger
from astrbot.api import message_components as Comp
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star

from . import __version__ as plugin_version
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
    parts = message.strip().lower().split(maxsplit=1)
    if not parts:
        return False
    command = parts[0]
    return any(command.endswith(alias) for alias in PRO_STATUS_COMMANDS)


def has_status_command_arguments(message: str) -> bool:
    return len(message.strip().split(maxsplit=1)) > 1


class StatusPanelPlugin(Star):
    """状态图片插件。"""

    def __init__(self, context: Context, config: AstrBotConfig) -> None:
        super().__init__(context)
        self.config = config
        self._logger = logger
        self.settings = Settings.from_mapping(config)
        self.plugin_dir = Path(__file__).resolve().parent
        self.renderer = TemplateRenderer(self.plugin_dir)
        self.image_renderer = ReliableImageRenderer(
            self.html_render,
            self._logger,
            timeout=self.settings.render_timeout,
        )
        self.monitor = SystemMonitor(
            self.settings.monitor_interval,
            self.settings.monitor_history_size,
            self._logger,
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
            self.settings.background_cache_entries,
            self.settings.background_cache_mb * 1024 * 1024,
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
            plugin_version=plugin_version,
            logger=self._logger,
        )
        self._render_lock = asyncio.Lock()
        self._lifecycle_lock = asyncio.Lock()
        self._initialized = False

    async def initialize(self) -> None:
        async with self._lifecycle_lock:
            if self._initialized:
                return
            try:
                await self.stats.initialize()
                if self.settings.monitor_enabled:
                    await self.monitor.start()
            except Exception:
                await self.monitor.close()
                await self.stats.close()
                raise
            self._initialized = True

    async def terminate(self) -> None:
        async with self._lifecycle_lock:
            try:
                await self.monitor.close()
            finally:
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
        if has_status_command_arguments(event.get_message_str()):
            yield event.plain_result("状态指令不支持额外参数。")
            event.stop_event()
            return
        if self.settings.status_admin_only and not event.is_admin():
            yield event.plain_result("状态信息仅限管理员查看。")
            event.stop_event()
            return
        if is_pro and not self.settings.enable_pro:
            yield event.plain_result("状态 Pro 未启用。")
            event.stop_event()
            return
        if is_pro and self.settings.pro_admin_only and not event.is_admin():
            yield event.plain_result("状态 Pro 仅限管理员使用。")
            event.stop_event()
            return
        if not await self._acquire_render_lock():
            yield event.plain_result("状态图片正在生成，请稍后重试。")
            event.stop_event()
            return
        image = ""
        try:
            data = await self.status_service.collect(event, is_pro)
            payload = self.renderer.status_data(data)
            image = await self.image_renderer.render(
                self.renderer.status_template,
                payload,
                self.settings.image_quality,
            )
        except Exception:
            self._logger.exception("状态图片生成失败")
        finally:
            self._render_lock.release()
        if not image:
            yield event.plain_result("状态图片生成失败，请稍后重试。")
            event.stop_event()
            return
        tracked = self._track_temporary_image(event, image)
        try:
            yield event.image_result(image)
        finally:
            if not tracked:
                await asyncio.to_thread(self._remove_temporary_image, image)
        event.stop_event()

    @filter.command("监控", alias=["状态监控"])
    async def show_monitor(self, event: AstrMessageEvent):
        if self.settings.monitor_admin_only and not event.is_admin():
            yield event.plain_result("状态监控仅限管理员查看。")
            event.stop_event()
            return
        if not await self._acquire_render_lock():
            yield event.plain_result("状态图片正在生成，请稍后重试。")
            event.stop_event()
            return
        image = ""
        try:
            data = await self.status_service.collect_monitor(event)
            payload = self.renderer.monitor_data(data)
            image = await self.image_renderer.render(
                self.renderer.monitor_template,
                payload,
                self.settings.image_quality,
            )
        except Exception:
            self._logger.exception("监控图片生成失败")
        finally:
            self._render_lock.release()
        if not image:
            yield event.plain_result("监控图片生成失败，请稍后重试。")
            event.stop_event()
            return
        tracked = self._track_temporary_image(event, image)
        try:
            yield event.image_result(image)
        finally:
            if not tracked:
                await asyncio.to_thread(self._remove_temporary_image, image)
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

    async def _acquire_render_lock(self) -> bool:
        try:
            await asyncio.wait_for(
                self._render_lock.acquire(),
                timeout=self.settings.render_queue_timeout,
            )
            return True
        except asyncio.TimeoutError:
            return False

    @staticmethod
    def _track_temporary_image(event: AstrMessageEvent, image: str) -> bool:
        tracker = getattr(event, "track_temporary_local_file", None)
        if not callable(tracker):
            return False
        tracker(image)
        return True

    @staticmethod
    def _remove_temporary_image(image: str) -> None:
        try:
            Path(image).unlink(missing_ok=True)
        except OSError:
            pass

    @staticmethod
    def _stats_key(event: AstrMessageEvent) -> str:
        return f"{event.get_platform_id()}:{event.get_self_id()}"
