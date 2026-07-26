from __future__ import annotations

from ...formatting import duration_since
from ...models import BotCard, MetricBadge
from .base import PlatformCollectionContext, PlatformStatusProvider


class GenericPlatformProvider(PlatformStatusProvider):
    def supports(self, platform_name: str) -> bool:
        return True

    async def collect(self, context: PlatformCollectionContext) -> BotCard:
        target = context.target
        meta = target.platform.meta() if target.platform else None
        stats = _platform_stats(target.platform)
        display_name = (
            getattr(meta, "adapter_display_name", None)
            or getattr(meta, "name", None)
            or target.platform_name
        )
        return BotCard(
            platform_id=target.platform_id,
            self_id=target.self_id,
            nickname=str(display_name),
            avatar=context.default_avatar,
            status_icon=_status_icon(stats.get("status")),
            bot_version=f"AstrBot v{context.astrbot_version}",
            platform=str(display_name),
            runtime=duration_since(stats.get("started_at")),
        )


def _platform_stats(platform: object | None) -> dict:
    get_stats = getattr(platform, "get_stats", None)
    if not callable(get_stats):
        return {}
    try:
        result = get_stats()
        return result if isinstance(result, dict) else {}
    except Exception:
        return {}


def _status_icon(status: str | None) -> str:
    return {
        "running": "11.png",
        "pending": "31.png",
        "error": "50.png",
        "stopped": "41.png",
    }.get(str(status), "11.png")


async def message_badges(
    context: PlatformCollectionContext,
    *self_ids: str,
) -> list[MetricBadge]:
    snapshot = None
    for self_id in dict.fromkeys(item for item in self_ids if item):
        snapshot = await context.stats.snapshot(
            f"{context.target.platform_id}:{self_id}",
        )
        if snapshot is not None:
            break
    counts = snapshot.get("total", {}) if snapshot else {}
    return [
        MetricBadge("recv", int(counts.get("received", 0)), "收"),
        MetricBadge("sent", int(counts.get("sent", 0)), "发"),
        MetricBadge("screenshot", int(counts.get("images", 0)), "图片"),
    ]
