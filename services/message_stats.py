from __future__ import annotations

import asyncio
import copy
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

LoadCallback = Callable[[], Awaitable[dict[str, Any]]]
SaveCallback = Callable[[dict[str, Any]], Awaitable[None]]
ErrorCallback = Callable[[str, BaseException], None]


class MessageStatsStore:
    """按平台实例与机器人账号累计消息统计。"""

    def __init__(
        self,
        load: LoadCallback,
        save: SaveCallback,
        flush_interval: int,
        on_error: ErrorCallback,
    ) -> None:
        self._load = load
        self._save = save
        self._flush_interval = flush_interval
        self._on_error = on_error
        self._records: dict[str, Any] = {}
        self._lock = asyncio.Lock()
        self._dirty = False
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()

    async def initialize(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop.clear()
        try:
            data = await self._load()
            if isinstance(data, dict):
                self._records = data
        except Exception as exc:
            self._on_error("载入消息统计失败", exc)
        self._task = asyncio.create_task(
            self._flush_loop(),
            name="yenai-status-message-stats",
        )

    async def increase_received(self, key: str, amount: int = 1) -> None:
        await self._increase(key, received=max(0, amount))

    async def increase_sent(
        self,
        key: str,
        amount: int = 1,
        images: int = 0,
    ) -> None:
        await self._increase(
            key,
            sent=max(0, amount),
            images=max(0, images),
        )

    async def snapshot(self, key: str) -> dict[str, Any] | None:
        async with self._lock:
            record = self._records.get(key)
            if not isinstance(record, dict):
                return None
            self._rollover(record)
            return copy.deepcopy(record)

    async def flush(self) -> None:
        async with self._lock:
            if not self._dirty:
                return
            data = copy.deepcopy(self._records)
            self._dirty = False
        try:
            await self._save(data)
        except Exception as exc:
            async with self._lock:
                self._dirty = True
            self._on_error("保存消息统计失败", exc)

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
                self._on_error("消息统计后台任务关闭失败", exc)
        await self.flush()

    async def _increase(
        self,
        key: str,
        received: int = 0,
        sent: int = 0,
        images: int = 0,
    ) -> None:
        async with self._lock:
            record = self._records.get(key)
            if not isinstance(record, dict):
                record = self._new_record()
                self._records[key] = record
            self._rollover(record)
            for section in (record["total"], record["today"]):
                section["received"] += received
                section["sent"] += sent
                section["images"] += images
            self._dirty = True

    async def _flush_loop(self) -> None:
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(
                    self._stop.wait(),
                    timeout=self._flush_interval,
                )
            except asyncio.TimeoutError:
                await self.flush()

    def _rollover(self, record: dict[str, Any]) -> None:
        today = datetime.now().astimezone().date().isoformat()
        current = record.get("today")
        if not isinstance(current, dict):
            current = {}
            record["today"] = current
        if current.get("date") != today:
            record["today"] = self._empty_counts() | {"date": today}
            self._dirty = True
        total = record.get("total")
        if not isinstance(total, dict):
            total = {}
            record["total"] = total
        self._normalize_counts(total)
        self._normalize_counts(record["today"])

    def _new_record(self) -> dict[str, Any]:
        return {
            "total": self._empty_counts(),
            "today": self._empty_counts()
            | {"date": datetime.now().astimezone().date().isoformat()},
        }

    @staticmethod
    def _empty_counts() -> dict[str, int]:
        return {"received": 0, "sent": 0, "images": 0}

    @staticmethod
    def _normalize_counts(counts: dict[str, Any]) -> None:
        for key in ("received", "sent", "images"):
            try:
                counts[key] = max(0, int(counts.get(key, 0)))
            except (TypeError, ValueError):
                counts[key] = 0
