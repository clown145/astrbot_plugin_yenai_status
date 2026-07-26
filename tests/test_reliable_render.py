import asyncio
from pathlib import Path

import pytest
from PIL import Image

from astrbot_plugin_yenai_status.rendering.reliable import (
    ImageRenderError,
    ReliableImageRenderer,
)


class FakeLogger:
    def warning(self, *args):
        return None


def _write_jpeg(path: Path) -> None:
    Image.new("RGB", (8, 8), "white").save(path, format="JPEG")


def test_retries_invalid_render_result(tmp_path: Path):
    async def scenario():
        calls = 0
        invalid = tmp_path / "invalid.jpg"
        valid = tmp_path / "valid.jpg"
        invalid.write_text("render endpoint error", encoding="utf-8")
        _write_jpeg(valid)

        async def render(*args, **kwargs):
            nonlocal calls
            calls += 1
            return str(invalid if calls == 1 else valid)

        renderer = ReliableImageRenderer(render, FakeLogger())
        result = await renderer.render("template", {}, 80)

        assert result == str(valid)
        assert calls == 2
        assert not invalid.exists()

    asyncio.run(scenario())


def test_raises_after_all_render_results_are_invalid(tmp_path: Path):
    async def scenario():
        calls = 0

        async def render(*args, **kwargs):
            nonlocal calls
            calls += 1
            path = tmp_path / f"invalid-{calls}.jpg"
            path.write_text("render endpoint error", encoding="utf-8")
            return str(path)

        renderer = ReliableImageRenderer(render, FakeLogger())
        with pytest.raises(ImageRenderError):
            await renderer.render("template", {}, 80)

        assert calls == 2
        assert not list(tmp_path.iterdir())

    asyncio.run(scenario())


def test_render_attempt_has_a_timeout():
    async def scenario():
        async def render(*args, **kwargs):
            await asyncio.sleep(1)
            return "never-reached.jpg"

        renderer = ReliableImageRenderer(render, FakeLogger(), timeout=0.1)
        with pytest.raises(ImageRenderError):
            await renderer.render("template", {}, 80)

    asyncio.run(scenario())
