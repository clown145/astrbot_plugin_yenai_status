from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from PIL import Image

RenderCallable = Callable[..., Awaitable[str]]


class ImageRenderError(RuntimeError):
    """远程模板未能生成有效图片。"""


class ReliableImageRenderer:
    """校验远程渲染结果，并在端点异常时有限重试。"""

    _SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}

    def __init__(
        self,
        render: RenderCallable,
        logger: Any,
        attempts: int = 2,
        timeout: float = 45.0,
    ) -> None:
        self._render = render
        self._logger = logger
        self._attempts = max(1, attempts)
        self._timeout = max(0.1, timeout)

    async def render(
        self,
        template: str,
        payload: dict[str, Any],
        quality: int,
    ) -> str:
        last_error: BaseException | None = None
        for attempt in range(1, self._attempts + 1):
            image_path = ""
            try:
                image_path = await asyncio.wait_for(
                    self._render(
                        template,
                        payload,
                        return_url=False,
                        options={
                            "full_page": True,
                            "type": "jpeg",
                            "quality": quality,
                        },
                    ),
                    timeout=self._timeout,
                )
                await asyncio.to_thread(self._verify, image_path)
                return image_path
            except Exception as exc:
                last_error = exc
                self._remove_invalid(image_path)
                self._logger.warning(
                    "图片渲染失败，第 %d/%d 次尝试: %s",
                    attempt,
                    self._attempts,
                    exc,
                )
        raise ImageRenderError("远程渲染服务未返回有效图片") from last_error

    @classmethod
    def _verify(cls, image_path: str) -> None:
        path = Path(image_path)
        if not path.is_file():
            raise ImageRenderError("渲染结果文件不存在")
        with Image.open(path) as image:
            image.verify()
            if image.format not in cls._SUPPORTED_FORMATS:
                raise ImageRenderError(f"不支持的图片格式: {image.format}")

    @staticmethod
    def _remove_invalid(image_path: str) -> None:
        if not image_path:
            return
        try:
            Path(image_path).unlink(missing_ok=True)
        except OSError:
            pass
