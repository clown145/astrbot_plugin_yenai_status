from pathlib import Path

from astrbot_plugin_yenai_status.rendering.assets import AssetBundle
from astrbot_plugin_yenai_status.settings import Settings


def test_load_configured_avatar(tmp_path: Path):
    plugin_dir = Path(__file__).resolve().parents[1]
    bundle = AssetBundle(plugin_dir / "resources")
    avatar = tmp_path / "avatar.png"
    avatar.write_bytes(b"\x89PNG\r\n\x1a\n")

    assert bundle.load_avatar("", tmp_path) == bundle.default_avatar
    assert bundle.load_avatar("avatar.png", tmp_path).startswith(
        "data:image/png;base64,"
    )


def test_parse_fallback_avatar_path():
    settings = Settings.from_mapping(
        {"background": {"fallback_avatar": "  ~/avatar.png  "}}
    )

    assert settings.fallback_avatar == "~/avatar.png"
