from __future__ import annotations

from collections.abc import Callable
from html import escape


def line_chart_svg(
    series: list[tuple[str, list[list[float]], str]],
    width: int = 600,
    height: int = 220,
    value_formatter: Callable[[float], str] | None = None,
) -> str:
    values = [float(point[1]) for _, points, _ in series for point in points]
    if not values:
        return ""
    minimum = min(values)
    maximum = max(values)
    spread = maximum - minimum or 1.0
    padding_x = 36
    padding_y = 24
    plot_width = width - padding_x * 2
    plot_height = height - padding_y * 2
    parts = [
        f'<svg viewBox="0 0 {width} {height}" class="line-chart" xmlns="http://www.w3.org/2000/svg">',
        f'<line x1="{padding_x}" y1="{height - padding_y}" x2="{width - padding_x}" y2="{height - padding_y}" stroke="#8a8d92" stroke-width="1"/>',
    ]
    for index in range(1, 4):
        y = padding_y + plot_height * index / 4
        parts.append(
            f'<line x1="{padding_x}" y1="{y:.1f}" x2="{width - padding_x}" y2="{y:.1f}" stroke="#ffffff80" stroke-width="1"/>',
        )
    for index, (name, points, color) in enumerate(series):
        if not points:
            continue
        timestamps = [float(point[0]) for point in points]
        start = min(timestamps)
        duration = max(timestamps) - start or 1.0
        coordinates = []
        for timestamp, value in points:
            x = padding_x + (float(timestamp) - start) / duration * plot_width
            y = padding_y + (maximum - float(value)) / spread * plot_height
            coordinates.append(f"{x:.1f},{y:.1f}")
        parts.append(
            f'<polyline points="{" ".join(coordinates)}" fill="none" stroke="{escape(color)}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
        )
        parts.append(
            f'<text x="{padding_x + 8}" y="{18 + 16 * index}" fill="{escape(color)}" font-size="13">{escape(name)}</text>',
        )
    if value_formatter:
        parts.append(
            f'<text x="{width - padding_x}" y="16" text-anchor="end" fill="#444" font-size="12">Max {escape(value_formatter(maximum))}</text>',
        )
    parts.append("</svg>")
    return "".join(parts)
