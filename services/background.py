from __future__ import annotations

import asyncio
import base64
import mimetypes
import random
from dataclasses import dataclass
from pathlib import Path

import aiohttp


@dataclass(slots=True)
class BackgroundAsset:
    content: bytes
    mime_type: str

    @property
    def data_uri(self) -> str:
        encoded = base64.b64encode(self.content).decode("ascii")
        return f"data:{self.mime_type};base64,{encoded}"


class BackgroundService:
    """获取状态背景并保存各会话最后一次使用的原图。"""

    def __init__(
        self,
        background_dir: Path,
        url: str,
        default_name: str,
        timeout: float,
        logger,
    ) -> None:
        self._background_dir = background_dir
        self._url = url
        self._default_name = default_name
        self._timeout = timeout
        self._logger = logger
        self._last: dict[str, BackgroundAsset] = {}

    async def get(self, session: str) -> BackgroundAsset:
        asset = await self._download() if self._url else None
        if asset is None:
            asset = await asyncio.to_thread(self._local_background)
        self._last[session] = asset
        return asset

    def last(self, session: str) -> BackgroundAsset | None:
        return self._last.get(session)

    async def _download(self) -> BackgroundAsset | None:
        timeout = aiohttp.ClientTimeout(total=self._timeout)
        try:
            async with (
                aiohttp.ClientSession(timeout=timeout, trust_env=True) as session,
                session.get(self._url, allow_redirects=True) as response,
            ):
                response.raise_for_status()
                content = await response.read()
                if not content or len(content) > 10 * 1024 * 1024:
                    return None
                mime_type = response.headers.get("Content-Type", "image/jpeg")
                mime_type = mime_type.split(";", 1)[0]
                if not mime_type.startswith("image/"):
                    return None
                return BackgroundAsset(content=content, mime_type=mime_type)
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError) as exc:
            self._logger.debug("背景图下载失败，使用本地背景: %s", exc)
            return None

    def _local_background(self) -> BackgroundAsset:
        candidates = sorted(
            path
            for path in self._background_dir.iterdir()
            if path.is_file()
            and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        )
        if not candidates:
            raise FileNotFoundError("没有可用的本地状态背景")
        if self._default_name == "random":
            path = random.choice(candidates)
        else:
            selected = self._background_dir / self._default_name
            path = selected if selected in candidates else candidates[0]
        mime_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        return BackgroundAsset(content=path.read_bytes(), mime_type=mime_type)
