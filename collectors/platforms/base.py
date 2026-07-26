from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from ...models import BotCard, PlatformTarget
from ...services.message_stats import MessageStatsStore


@dataclass(slots=True)
class PlatformCollectionContext:
    target: PlatformTarget
    stats: MessageStatsStore
    default_avatar: str
    astrbot_version: str


class PlatformStatusProvider(ABC):
    """平台状态数据提供者。"""

    @abstractmethod
    def supports(self, platform_name: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def collect(self, context: PlatformCollectionContext) -> BotCard:
        raise NotImplementedError
