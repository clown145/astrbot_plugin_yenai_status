from __future__ import annotations

from typing import Any

from ...formatting import duration_since
from ...models import BotCard, MetricBadge
from .base import PlatformCollectionContext, PlatformStatusProvider
from .generic import _platform_stats, _status_icon, message_badges


class DiscordPlatformProvider(PlatformStatusProvider):
    def supports(self, platform_name: str) -> bool:
        return platform_name == "discord"

    async def collect(self, context: PlatformCollectionContext) -> BotCard:
        target = context.target
        client = self._client(target.event, target.platform)
        bot = getattr(client, "user", None)
        if bot is None:
            raise RuntimeError("Discord 客户端尚未就绪")
        self_id = str(getattr(bot, "id", "") or target.self_id)
        guilds = getattr(client, "guilds", None)
        stats = _platform_stats(target.platform)
        return BotCard(
            platform_id=target.platform_id,
            self_id=self_id,
            nickname=str(
                getattr(bot, "display_name", None)
                or getattr(bot, "name", None)
                or "Discord Bot"
            ),
            avatar=self._avatar_url(bot) or context.default_avatar,
            status_icon=_status_icon(stats.get("status")),
            bot_version=f"AstrBot v{context.astrbot_version}",
            platform="Discord",
            runtime=duration_since(stats.get("started_at")),
            contacts=self._guild_badges(guilds),
            messages=await message_badges(context, target.self_id, self_id),
        )

    @staticmethod
    def _client(event: Any, platform: Any) -> Any:
        client = getattr(event, "client", None)
        if client is not None:
            return client
        return getattr(platform, "client", None)

    @staticmethod
    def _avatar_url(bot: Any) -> str:
        avatar = getattr(bot, "display_avatar", None) or getattr(bot, "avatar", None)
        return str(getattr(avatar, "url", "") or "")

    @staticmethod
    def _guild_badges(guilds: Any) -> list[MetricBadge]:
        if guilds is None:
            return []
        members = 0
        for guild in guilds:
            try:
                members += max(0, int(getattr(guild, "member_count", 0) or 0))
            except (TypeError, ValueError):
                continue
        return [
            MetricBadge("group", len(guilds), "服务器"),
            MetricBadge("groupMember", members, "成员"),
        ]
