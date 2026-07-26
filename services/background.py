from __future__ import annotations

import asyncio
import base64
import mimetypes
import secrets
from collections import OrderedDict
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

    _MAX_BYTES = 10 * 1024 * 1024
    _CHUNK_SIZE = 64 * 1024
    _SUPPORTED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

    def __init__(
        self,
        background_dir: Path,
        url: str,
        default_name: str,
        timeout: float,
        logger,
        max_cache_entries: int = 16,
        max_cache_bytes: int = 32 * 1024 * 1024,
    ) -> None:
        self._background_dir = background_dir
        self._url = url
        self._default_name = default_name
        self._timeout = timeout
        self._logger = logger
        self._max_cache_entries = max(1, max_cache_entries)
        self._max_cache_bytes = max(self._MAX_BYTES, max_cache_bytes)
        self._last: OrderedDict[str, BackgroundAsset] = OrderedDict()
        self._cached_bytes = 0

    async def get(self, session: str) -> BackgroundAsset:
        asset = await self._download() if self._url else None
        if asset is None:
            asset = await asyncio.to_thread(self._local_background)
        self._remember(session, asset)
        return asset

    def last(self, session: str) -> BackgroundAsset | None:
        asset = self._last.get(session)
        if asset is not None:
            self._last.move_to_end(session)
        return asset

    async def _download(self) -> BackgroundAsset | None:
        timeout = aiohttp.ClientTimeout(total=self._timeout)
        try:
            async with (
                aiohttp.ClientSession(timeout=timeout, trust_env=True) as session,
                session.get(self._url, allow_redirects=True) as response,
            ):
                response.raise_for_status()
                mime_type = response.content_type.lower()
                if mime_type not in self._SUPPORTED_MIME_TYPES:
                    return None
                content = await self._read_limited(response)
                return BackgroundAsset(content=content, mime_type=mime_type)
        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
            OSError,
            ValueError,
        ) as exc:
            self._logger.debug("背景图下载失败，使用本地背景: %s", exc)
            return None

    async def _read_limited(self, response: aiohttp.ClientResponse) -> bytes:
        if response.content_length and response.content_length > self._MAX_BYTES:
            raise ValueError("背景图片超过 10 MB")
        chunks = bytearray()
        async for chunk in response.content.iter_chunked(self._CHUNK_SIZE):
            chunks.extend(chunk)
            if len(chunks) > self._MAX_BYTES:
                raise ValueError("背景图片超过 10 MB")
        if not chunks:
            raise ValueError("背景图片为空")
        return bytes(chunks)

    def _remember(self, session: str, asset: BackgroundAsset) -> None:
        previous = self._last.pop(session, None)
        if previous is not None:
            self._cached_bytes -= len(previous.content)
        self._last[session] = asset
        self._cached_bytes += len(asset.content)
        while (
            len(self._last) > self._max_cache_entries
            or self._cached_bytes > self._max_cache_bytes
        ):
            _, removed = self._last.popitem(last=False)
            self._cached_bytes -= len(removed.content)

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
            path = secrets.choice(candidates)
        else:
            selected = self._background_dir / self._default_name
            path = selected if selected in candidates else candidates[0]
        mime_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
        return BackgroundAsset(content=path.read_bytes(), mime_type=mime_type)
