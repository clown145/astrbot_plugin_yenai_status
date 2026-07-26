from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiohttp

from ..rendering.assets import AssetBundle


class FallbackAvatarProvider:
    _MAX_BYTES = 8 * 1024 * 1024
    _CHUNK_SIZE = 64 * 1024

    def __init__(
        self,
        assets: AssetBundle,
        source: str,
        base_dir: Path,
        timeout: float,
        logger: Any,
    ) -> None:
        self._assets = assets
        self._source = source
        self._base_dir = base_dir
        self._timeout = timeout
        self._logger = logger
        self._avatar: str | None = None
        self._lock = asyncio.Lock()

    async def get(self) -> str:
        if self._avatar is not None:
            return self._avatar
        async with self._lock:
            if self._avatar is None:
                self._avatar = await self._load()
        return self._avatar

    async def _load(self) -> str:
        try:
            if self._is_url(self._source):
                return await self._download(self._source)
            return self._assets.load_avatar(self._source, self._base_dir)
        except (
            OSError,
            RuntimeError,
            ValueError,
            aiohttp.ClientError,
            asyncio.TimeoutError,
        ) as exc:
            self._logger.warning("回退头像加载失败，使用内置头像: %s", exc)
            return self._assets.default_avatar

    @staticmethod
    def _is_url(source: str) -> bool:
        parsed = urlparse(source)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)

    async def _download(self, url: str) -> str:
        timeout = aiohttp.ClientTimeout(total=self._timeout)
        async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
            async with session.get(url) as response:
                response.raise_for_status()
                mime_type = response.content_type
                if not mime_type.startswith("image/"):
                    raise ValueError("回退头像 URL 未返回图片")
                content = await self._read_limited(response)
        return self._assets.data_uri_from_bytes(content, mime_type)

    async def _read_limited(self, response: aiohttp.ClientResponse) -> bytes:
        if response.content_length and response.content_length > self._MAX_BYTES:
            raise ValueError("回退头像文件超过 8 MB")
        chunks = bytearray()
        async for chunk in response.content.iter_chunked(self._CHUNK_SIZE):
            chunks.extend(chunk)
            if len(chunks) > self._MAX_BYTES:
                raise ValueError("回退头像文件超过 8 MB")
        if not chunks:
            raise ValueError("回退头像 URL 返回了空文件")
        return bytes(chunks)
