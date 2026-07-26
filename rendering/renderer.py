from __future__ import annotations

from pathlib import Path
from typing import Any

from ..formatting import format_bytes
from .assets import AssetBundle
from .charts import line_chart_svg


class TemplateRenderer:
    """准备状态模板与自包含渲染数据。"""

    def __init__(self, plugin_dir: Path) -> None:
        self.assets = AssetBundle(plugin_dir / "resources")
        template_dir = plugin_dir / "templates"
        self.status_template = (template_dir / "status.html").read_text(
            encoding="utf-8",
        )
        self.monitor_template = (template_dir / "monitor.html").read_text(
            encoding="utf-8",
        )

    def status_data(self, data: dict[str, Any]) -> dict[str, Any]:
        chart = data.get("chart", {})
        network = chart.get("network", {})
        data["network_chart"] = line_chart_svg(
            [
                ("上行", network.get("upload", []), "#8070F9"),
                ("下行", network.get("download", []), "#2EC272"),
            ],
            value_formatter=lambda value: format_bytes(value, 1),
        )
        return self._base_data(data)

    def monitor_data(self, data: dict[str, Any]) -> dict[str, Any]:
        chart = data.get("chart", {})
        data["charts"] = [
            {
                "title": "CPU",
                "svg": line_chart_svg(
                    [("CPU", chart.get("cpu", []), "#8070F9")],
                    value_formatter=lambda value: f"{value:.1f}%",
                ),
            },
            {
                "title": "RAM",
                "svg": line_chart_svg(
                    [("RAM", chart.get("ram", []), "#2EC272")],
                    value_formatter=lambda value: f"{value:.1f}%",
                ),
            },
            {
                "title": "Network",
                "svg": line_chart_svg(
                    [
                        ("上行", chart.get("network", {}).get("upload", []), "#8070F9"),
                        (
                            "下行",
                            chart.get("network", {}).get("download", []),
                            "#2EC272",
                        ),
                    ],
                    value_formatter=lambda value: format_bytes(value, 1),
                ),
            },
            {
                "title": "Disk IO",
                "svg": line_chart_svg(
                    [
                        ("读", chart.get("disks_io", {}).get("read", []), "#8070F9"),
                        ("写", chart.get("disks_io", {}).get("write", []), "#2EC272"),
                    ],
                    value_formatter=lambda value: format_bytes(value, 1),
                ),
            },
        ]
        return self._base_data(data)

    def _base_data(self, data: dict[str, Any]) -> dict[str, Any]:
        return data | {
            "common_css": self.assets.common_css,
            "state_css": self.assets.state_css,
            "icons": self.assets.icons,
        }
