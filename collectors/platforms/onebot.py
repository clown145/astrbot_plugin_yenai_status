from __future__ import annotations

import asyncio
from typing import Any

from ...formatting import duration_since
from ...models import BotCard, MetricBadge
from .base import PlatformCollectionContext, PlatformStatusProvider
from .generic import _platform_stats, message_badges


class OneBotPlatformProvider(PlatformStatusProvider):
    def __init__(self, timeout: float, logger: Any) -> None:
        self._timeout = timeout
        self._logger = logger

    def supports(self, platform_name: str) -> bool:
        return platform_name == "aiocqhttp"

    async def collect(self, context: PlatformCollectionContext) -> BotCard:
        target = context.target
        client = getattr(target.event, "bot", None) or getattr(
            target.platform,
            "bot",
            None,
        )
        if client is None:
            raise RuntimeError("OneBot 客户端不可用")

        params = {"self_id": target.self_id} if target.self_id else {}
        login, friends, groups, version, status = await asyncio.gather(
            self._action(client, "get_login_info", params),
            self._action(client, "get_friend_list", params),
            self._action(client, "get_group_list", params),
            self._action(client, "get_version_info", params),
            self._action(client, "get_status", params),
        )
        login = login if isinstance(login, dict) else {}
        self_id = str(login.get("user_id") or target.self_id or "")
        contacts = self._contact_badges(friends, groups)
        messages = await message_badges(
            context,
            target.self_id,
            self_id,
        )
        platform_stats = _platform_stats(target.platform)
        return BotCard(
            platform_id=target.platform_id,
            self_id=self_id,
            nickname=str(login.get("nickname") or f"OneBot {self_id}"),
            avatar=(
                f"https://q1.qlogo.cn/g?b=qq&s=0&nk={self_id}"
                if self_id.isdigit()
                else context.default_avatar
            ),
            status_icon=self._status_icon(status, platform_stats),
            bot_version=f"AstrBot v{context.astrbot_version}",
            platform=self._version_label(version),
            runtime=duration_since(platform_stats.get("started_at")),
            contacts=contacts,
            messages=messages,
        )

    async def _action(
        self,
        client: Any,
        action: str,
        params: dict[str, str],
    ) -> Any | None:
        caller = getattr(client, "call_action", None)
        if not callable(caller):
            caller = getattr(getattr(client, "api", None), "call_action", None)
        if not callable(caller):
            return None
        try:
            return await asyncio.wait_for(
                caller(action, **params),
                timeout=self._timeout,
            )
        except Exception as exc:
            self._logger.debug("OneBot API %s 调用失败: %s", action, exc)
            return None

    @staticmethod
    def _contact_badges(friends: Any, groups: Any) -> list[MetricBadge]:
        result = []
        if isinstance(friends, list):
            result.append(MetricBadge("friend", len(friends), "好友"))
        if isinstance(groups, list):
            result.append(MetricBadge("group", len(groups), "群组"))
            members = sum(
                int(item.get("member_count", 0) or 0)
                for item in groups
                if isinstance(item, dict)
            )
            result.append(MetricBadge("groupMember", members, "群员"))
        return result

    @staticmethod
    def _version_label(version: Any) -> str:
        if not isinstance(version, dict):
            return "OneBot v11"
        name = (
            version.get("app_name")
            or version.get("app_full_name")
            or version.get("protocol_name")
            or "OneBot"
        )
        number = version.get("app_version") or version.get("version")
        return f"{name} v{number}" if number else str(name)

    @staticmethod
    def _status_icon(status: Any, platform_stats: dict[str, Any]) -> str:
        if isinstance(status, dict):
            if not status.get("online", True):
                return "41.png"
            if not status.get("good", True):
                return "50.png"
            return "11.png"
        return {
            "running": "11.png",
            "pending": "31.png",
            "error": "50.png",
            "stopped": "41.png",
        }.get(str(platform_stats.get("status")), "11.png")
