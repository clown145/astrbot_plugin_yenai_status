import asyncio
import base64
from pathlib import Path

from aiohttp import web

from astrbot_plugin_yenai_status.rendering.assets import AssetBundle
from astrbot_plugin_yenai_status.services.avatar import FallbackAvatarProvider


class FakeLogger:
    def warning(self, *args):
        return None


def test_load_remote_avatar_and_cache_result():
    async def scenario():
        calls = 0

        async def avatar_handler(request):
            nonlocal calls
            calls += 1
            return web.Response(
                body=b"\x89PNG\r\n\x1a\n",
                content_type="image/png",
            )

        app = web.Application()
        app.router.add_get("/avatar.png", avatar_handler)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        try:
            port = site._server.sockets[0].getsockname()[1]
            plugin_dir = Path(__file__).resolve().parents[1]
            provider = FallbackAvatarProvider(
                AssetBundle(plugin_dir / "resources"),
                f"http://127.0.0.1:{port}/avatar.png",
                plugin_dir,
                1.0,
                FakeLogger(),
            )
            avatar = await provider.get()
            assert avatar.startswith("data:image/png;base64,")
            assert await provider.get() == avatar
            assert calls == 1
        finally:
            await runner.cleanup()

    asyncio.run(scenario())


def test_loads_all_remote_avatar_chunks():
    async def scenario():
        content = b"\xff\xd8\xff" + b"avatar" * 20_000 + b"\xff\xd9"

        async def avatar_handler(request):
            response = web.StreamResponse(headers={"Content-Type": "image/jpeg"})
            await response.prepare(request)
            for offset in range(0, len(content), 4096):
                await response.write(content[offset : offset + 4096])
                await asyncio.sleep(0)
            await response.write_eof()
            return response

        app = web.Application()
        app.router.add_get("/avatar.jpg", avatar_handler)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        try:
            port = site._server.sockets[0].getsockname()[1]
            plugin_dir = Path(__file__).resolve().parents[1]
            provider = FallbackAvatarProvider(
                AssetBundle(plugin_dir / "resources"),
                f"http://127.0.0.1:{port}/avatar.jpg",
                plugin_dir,
                1.0,
                FakeLogger(),
            )
            avatar = await provider.get()
            encoded = avatar.split(",", 1)[1]
            assert base64.b64decode(encoded) == content
        finally:
            await runner.cleanup()

    asyncio.run(scenario())
