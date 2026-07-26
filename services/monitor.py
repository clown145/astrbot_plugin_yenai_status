from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass
from typing import Any

import psutil


@dataclass(slots=True)
class RawSample:
    timestamp: float
    cpu: float
    memory: float
    network_sent: int
    network_recv: int
    disk_read: int
    disk_write: int


class SystemMonitor:
    """采集状态页需要的即时速率和历史曲线。"""

    def __init__(
        self,
        interval: float,
        history_size: int,
        logger: Any = None,
    ) -> None:
        self._interval = interval
        self._history_size = history_size
        self._logger = logger
        self._history: dict[str, deque[list[float]]] = {
            "cpu": deque(maxlen=history_size),
            "ram": deque(maxlen=history_size),
            "network_upload": deque(maxlen=history_size),
            "network_download": deque(maxlen=history_size),
            "disk_read": deque(maxlen=history_size),
            "disk_write": deque(maxlen=history_size),
        }
        self._current = {
            "network_upload": 0.0,
            "network_download": 0.0,
            "disk_read": 0.0,
            "disk_write": 0.0,
        }
        self._previous: RawSample | None = None
        self._lock = asyncio.Lock()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop.clear()
        self._previous = await self._read_sample_safely()
        if self._previous is not None:
            self._append(self._previous, self._current)
        self._task = asyncio.create_task(
            self._run(),
            name="yenai-status-system-monitor",
        )

    async def close(self) -> None:
        self._stop.set()
        task = self._task
        self._task = None
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                self._log_warning("资源监控任务关闭失败: %s", exc)

    async def snapshot(self) -> dict[str, Any]:
        async with self._lock:
            return {
                "current": dict(self._current),
                "chart": {
                    "cpu": list(self._history["cpu"]),
                    "ram": list(self._history["ram"]),
                    "network": {
                        "upload": list(self._history["network_upload"]),
                        "download": list(self._history["network_download"]),
                    },
                    "disks_io": {
                        "read": list(self._history["disk_read"]),
                        "write": list(self._history["disk_write"]),
                    },
                },
            }

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self._interval)
                continue
            except asyncio.TimeoutError:
                pass
            sample = await self._read_sample_safely()
            if sample is None:
                continue
            async with self._lock:
                rates = self._calculate_rates(sample)
                self._current = rates
                self._append(sample, rates)
                self._previous = sample

    async def _read_sample_safely(self) -> RawSample | None:
        try:
            return await asyncio.to_thread(self._read_sample)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._log_warning("资源监控采样失败，将在下个周期重试: %s", exc)
            return None

    def _log_warning(self, message: str, *args: Any) -> None:
        warning = getattr(self._logger, "warning", None)
        if callable(warning):
            warning(message, *args)

    def _calculate_rates(self, current: RawSample) -> dict[str, float]:
        previous = self._previous
        if previous is None:
            return dict(self._current)
        elapsed = max(0.001, current.timestamp - previous.timestamp)
        return {
            "network_upload": max(
                0.0,
                (current.network_sent - previous.network_sent) / elapsed,
            ),
            "network_download": max(
                0.0,
                (current.network_recv - previous.network_recv) / elapsed,
            ),
            "disk_read": max(
                0.0,
                (current.disk_read - previous.disk_read) / elapsed,
            ),
            "disk_write": max(
                0.0,
                (current.disk_write - previous.disk_write) / elapsed,
            ),
        }

    def _append(self, sample: RawSample, rates: dict[str, float]) -> None:
        timestamp = int(sample.timestamp * 1000)
        self._history["cpu"].append([timestamp, sample.cpu])
        self._history["ram"].append([timestamp, sample.memory])
        self._history["network_upload"].append(
            [timestamp, rates["network_upload"]],
        )
        self._history["network_download"].append(
            [timestamp, rates["network_download"]],
        )
        self._history["disk_read"].append([timestamp, rates["disk_read"]])
        self._history["disk_write"].append([timestamp, rates["disk_write"]])

    @staticmethod
    def _read_sample() -> RawSample:
        network = psutil.net_io_counters()
        disk = psutil.disk_io_counters()
        memory = psutil.virtual_memory()
        return RawSample(
            timestamp=time.time(),
            cpu=psutil.cpu_percent(interval=None),
            memory=memory.percent,
            network_sent=network.bytes_sent if network else 0,
            network_recv=network.bytes_recv if network else 0,
            disk_read=disk.read_bytes if disk else 0,
            disk_write=disk.write_bytes if disk else 0,
        )
