from pathlib import Path

from jinja2 import Environment, select_autoescape

from astrbot_plugin_yenai_status.rendering import TemplateRenderer


def test_status_and_monitor_templates_render():
    plugin_dir = Path(__file__).resolve().parents[1]
    renderer = TemplateRenderer(plugin_dir)
    environment = Environment(autoescape=select_autoescape(["html"]))
    status_data = renderer.status_data(
        {
            "bots": [],
            "overview": {
                "os": {"main": "Linux", "secondary": "Test"},
                "hostname": "host",
                "uptime": "01:00:00",
                "plugins": {"main": "1 已启用", "secondary": "1 已加载"},
            },
            "resources": [],
            "disks": [],
            "disk_io": {"name": "Disk IO", "read": "0 B", "write": "0 B"},
            "network": {},
            "redis": None,
            "processes": None,
            "fastfetch": None,
            "chart": {"network": {"upload": [], "download": []}},
            "background": "data:image/jpeg;base64,test",
            "time": "2026-07-26 12:00:00",
            "is_pro": False,
            "style": {
                "high": "#d73403",
                "medium": "#ffa500",
                "low": "#84A0DF",
                "bot_name": "#000000",
            },
            "copyright": "AstrBot",
        },
    )
    status = environment.from_string(renderer.status_template).render(**status_data)
    assert "状态面板" in status
    assert "Linux" in status
    assert "width: 100vw" in status
    assert "min-height: 100vh" in status

    monitor_data = renderer.monitor_data(
        {
            "chart": {
                "cpu": [[1, 10], [2, 20]],
                "ram": [[1, 30], [2, 40]],
                "network": {"upload": [], "download": []},
                "disks_io": {"read": [], "write": []},
            },
            "background": "data:image/jpeg;base64,test",
            "copyright": "AstrBot",
        },
    )
    monitor = environment.from_string(renderer.monitor_template).render(**monitor_data)
    assert "状态监控" in monitor
    assert "<svg" in monitor
    assert "width: 100vw" in monitor
    assert "min-height: 100vh" in monitor


def test_render_payload_does_not_include_internal_ids_or_raw_charts():
    plugin_dir = Path(__file__).resolve().parents[1]
    renderer = TemplateRenderer(plugin_dir)
    payload = renderer.status_data(
        {
            "bots": [
                {
                    "platform_id": "secret-platform",
                    "self_id": "secret-self",
                    "nickname": "bot",
                    "avatar": "data:image/jpeg;base64,test",
                    "contacts": [],
                    "messages": [],
                },
            ],
            "chart": {
                "current": {"secret": "value"},
                "network": {"upload": [], "download": []},
            },
        },
    )
    assert "platform_id" not in payload["bots"][0]
    assert "self_id" not in payload["bots"][0]
    assert "chart" not in payload
    assert "current" not in payload
