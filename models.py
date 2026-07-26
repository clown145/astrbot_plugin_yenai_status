from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class MetricBadge:
    key: str
    value: int
    suffix: str


@dataclass(slots=True)
class BotCard:
    platform_id: str
    self_id: str
    nickname: str
    avatar: str
    status_icon: str
    bot_version: str
    platform: str
    runtime: str | None = None
    contacts: list[MetricBadge] = field(default_factory=list)
    messages: list[MetricBadge] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_render_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("platform_id", None)
        data.pop("self_id", None)
        return data


@dataclass(slots=True)
class ResourceGauge:
    title: str
    percent: float
    inner: str
    detailed: str | None = None
    info: list[str] = field(default_factory=list)
    secondary_percent: float | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["percent"] = max(0.0, min(100.0, self.percent))
        if self.secondary_percent is not None:
            data["secondary_percent"] = max(
                0.0,
                min(100.0, self.secondary_percent),
            )
        return data


@dataclass(slots=True)
class DiskUsage:
    mount: str
    filesystem: str
    used: str
    total: str
    available: str
    percent: float
    color: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ProcessItem:
    name: str
    pid: int
    cpu: str
    memory: str
    state: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PlatformTarget:
    platform_id: str
    platform_name: str
    self_id: str
    platform: Any
    event: Any | None = None
