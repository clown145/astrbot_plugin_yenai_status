from __future__ import annotations

from typing import Any

from ...models import BotCard
from .base import PlatformCollectionContext, PlatformStatusProvider
from .discord import DiscordPlatformProvider
from .generic import GenericPlatformProvider
from .onebot import OneBotPlatformProvider
from .telegram import TelegramPlatformProvider


class PlatformProviderRegistry:
    """按平台名称选择状态数据提供者。"""

    def __init__(self, onebot_timeout: float, logger: Any) -> None:
        self._logger = logger
        self._providers: list[PlatformStatusProvider] = [
            OneBotPlatformProvider(onebot_timeout, logger),
            TelegramPlatformProvider(onebot_timeout),
            DiscordPlatformProvider(),
        ]
        self._fallback = GenericPlatformProvider()

    def register(self, provider: PlatformStatusProvider) -> None:
        self._providers.insert(0, provider)

    @staticmethod
    def supports_message_stats(platform_name: str) -> bool:
        return platform_name in {"aiocqhttp", "telegram", "discord"}

    async def collect(self, context: PlatformCollectionContext) -> BotCard:
        provider = next(
            (
                item
                for item in self._providers
                if item.supports(context.target.platform_name)
            ),
            self._fallback,
        )
        try:
            return await provider.collect(context)
        except Exception as exc:
            self._logger.warning(
                "平台 %s 状态采集失败，使用基础信息: %s",
                context.target.platform_id,
                exc,
            )
            return await self._fallback.collect(context)
