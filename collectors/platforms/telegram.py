from __future__ import annotations

import asyncio
from typing import Any

from ...formatting import duration_since
from ...models import BotCard
from .base import PlatformCollectionContext, PlatformStatusProvider
from .generic import _platform_stats, _status_icon, message_badges


class TelegramPlatformProvider(PlatformStatusProvider):
    def __init__(self, timeout: float) -> None:
        self._timeout = timeout

    def supports(self, platform_name: str) -> bool:
        return platform_name == "telegram"

    async def collect(self, context: PlatformCollectionContext) -> BotCard:
        target = context.target
        client = self._client(target.event, target.platform)
        get_me = getattr(client, "get_me", None)
        if not callable(get_me):
            raise RuntimeError("Telegram 客户端不可用")
        bot = await asyncio.wait_for(get_me(), timeout=self._timeout)
        self_id = str(getattr(bot, "id", "") or target.self_id)
        stats = _platform_stats(target.platform)
        return BotCard(
            platform_id=target.platform_id,
            self_id=self_id,
            nickname=self._nickname(bot),
            avatar=context.default_avatar,
            status_icon=_status_icon(stats.get("status")),
            bot_version=f"AstrBot v{context.astrbot_version}",
            platform="Telegram",
            runtime=duration_since(stats.get("started_at")),
            messages=await message_badges(context, target.self_id, self_id),
        )

    @staticmethod
    def _client(event: Any, platform: Any) -> Any:
        client = getattr(event, "client", None)
        if client is not None:
            return client
        getter = getattr(platform, "get_client", None)
        if callable(getter) and (client := getter()) is not None:
            return client
        return getattr(platform, "client", None)

    @staticmethod
    def _nickname(bot: Any) -> str:
        return str(
            getattr(bot, "full_name", None)
            or getattr(bot, "username", None)
            or "Telegram Bot"
        )
