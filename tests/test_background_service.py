import asyncio
from pathlib import Path

import pytest

from astrbot_plugin_yenai_status.services.background import (
    BackgroundAsset,
    BackgroundService,
)


class FakeLogger:
    def debug(self, *args):
        return None


class FakeContent:
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks

    async def iter_chunked(self, size: int):
        for chunk in self._chunks:
            yield chunk


class FakeResponse:
    content_length = None

    def __init__(self, chunks: list[bytes]) -> None:
        self.content = FakeContent(chunks)


def test_background_download_is_stream_limited():
    async def scenario():
        service = BackgroundService(
            Path("."),
            "",
            "random",
            1.0,
            FakeLogger(),
        )
        with pytest.raises(ValueError, match="10 MB"):
            await service._read_limited(
                FakeResponse([b"x" * (10 * 1024 * 1024), b"x"]),
            )

    asyncio.run(scenario())


def test_background_cache_evicts_old_sessions():
    service = BackgroundService(
        Path("."),
        "",
        "random",
        1.0,
        FakeLogger(),
        max_cache_entries=2,
    )
    asset = BackgroundAsset(b"x", "image/jpeg")
    service._remember("first", asset)
    service._remember("second", asset)
    assert service.last("first") is not None
    service._remember("third", asset)
    assert service.last("first") is not None
    assert service.last("second") is None
    assert service.last("third") is not None
