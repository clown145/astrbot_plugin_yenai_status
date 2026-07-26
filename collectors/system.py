from __future__ import annotations

import asyncio
import json
import os
import platform
import socket
import sys
import time
from typing import Any

import psutil

from ..formatting import format_bytes, format_duration, usage_color
from ..models import DiskUsage, ProcessItem, ResourceGauge


async def collect_overview(context: Any) -> dict[str, Any]:
    data = await asyncio.to_thread(_read_overview)
    plugins = list(context.get_all_stars())
    active = sum(1 for item in plugins if getattr(item, "activated", False))
    data["plugins"] = {
        "main": f"{active} 已启用",
        "secondary": f"{len(plugins)} 已加载",
    }
    return data


async def collect_resources(
    show_swap: bool,
    show_python: bool,
    show_gpu: bool,
) -> list[dict[str, Any]]:
    gauges = await asyncio.to_thread(
        _read_resources,
        show_swap,
        show_python,
    )
    if show_gpu:
        gpu = await _read_gpu()
        if gpu:
            gauges.append(gpu)
    return [item.to_dict() for item in gauges]


async def collect_disks() -> list[dict[str, Any]]:
    disks = await asyncio.to_thread(_read_disks)
    return [item.to_dict() for item in disks]


async def collect_processes(limit: int) -> dict[str, Any]:
    return await asyncio.to_thread(_read_processes, limit)


async def collect_fastfetch(timeout: float = 5.0) -> list[dict[str, str]] | None:
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            "fastfetch",
            "--format",
            "json",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
        if process.returncode != 0:
            return None
        payload = json.loads(stdout.decode("utf-8", errors="replace"))
        result = []
        for item in payload:
            label = str(item.get("type", "")).strip()
            value = _fastfetch_value(item.get("result"))
            if label and value:
                result.append({"key": label, "value": value})
        return result or None
    except asyncio.TimeoutError:
        if process and process.returncode is None:
            process.kill()
            await process.wait()
        return None
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _read_overview() -> dict[str, Any]:
    system = platform.system() or sys.platform
    release = platform.release()
    distro = _distro_name()
    return {
        "os": {"main": system, "secondary": distro or release},
        "hostname": socket.gethostname(),
        "uptime": format_duration(max(0, int(time.time() - psutil.boot_time()))),
    }


def _distro_name() -> str:
    if sys.platform.startswith("linux"):
        try:
            info = platform.freedesktop_os_release()
            return info.get("PRETTY_NAME") or info.get("NAME", "Linux")
        except OSError:
            return "Linux"
    if sys.platform == "darwin":
        version = platform.mac_ver()[0]
        return f"macOS {version}".strip()
    if os.name == "nt":
        return platform.platform(terse=True)
    return platform.platform(terse=True)


def _read_resources(show_swap: bool, show_python: bool) -> list[ResourceGauge]:
    cpu_percent = psutil.cpu_percent(interval=0.1)
    frequency = psutil.cpu_freq()
    cpu_detail = platform.processor() or platform.machine() or None
    cpu_info = f"{psutil.cpu_count(logical=True) or 0} 线程"
    if frequency:
        cpu_info += f" {frequency.current / 1000:.2f}GHz"
    gauges = [
        ResourceGauge(
            title="CPU",
            percent=cpu_percent,
            inner=f"{round(cpu_percent)}%",
            detailed=cpu_detail,
            info=[cpu_info],
        ),
    ]

    memory = psutil.virtual_memory()
    cache = int(getattr(memory, "cached", 0)) + int(
        getattr(memory, "buffers", 0),
    )
    memory_info = [f"{format_bytes(memory.used)} / {format_bytes(memory.total)}"]
    if cache:
        memory_info.append(f"缓冲区/缓存 {format_bytes(cache)}")
    gauges.append(
        ResourceGauge(
            title="RAM",
            percent=memory.percent,
            inner=f"{round(memory.percent)}%",
            info=memory_info,
            secondary_percent=(memory.used / memory.total * 100)
            if memory.total
            else None,
        ),
    )

    if show_swap:
        swap = psutil.swap_memory()
        if swap.total:
            gauges.append(
                ResourceGauge(
                    title="SWAP",
                    percent=swap.percent,
                    inner=f"{round(swap.percent)}%",
                    detailed=f"可用 {format_bytes(swap.free)}",
                    info=[f"{format_bytes(swap.used)} / {format_bytes(swap.total)}"],
                ),
            )

    if show_python:
        process = psutil.Process()
        rss = process.memory_info().rss
        percent = process.memory_percent()
        gauges.append(
            ResourceGauge(
                title="AstrBot",
                percent=percent,
                inner=f"{percent:.1f}%",
                detailed=f"Python {platform.python_version()}",
                info=[f"进程 {format_bytes(rss)}", f"PID {process.pid}"],
            ),
        )
    return gauges


async def _read_gpu() -> ResourceGauge | None:
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            "nvidia-smi",
            "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
            "--format=csv,noheader,nounits",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=3)
        if process.returncode != 0:
            return None
        line = stdout.decode("utf-8", errors="replace").splitlines()[0]
        name, usage, memory_used, memory_total, temperature = [
            item.strip() for item in line.split(",", 4)
        ]
        return ResourceGauge(
            title="GPU",
            percent=float(usage),
            inner=f"{round(float(usage))}%",
            detailed=name,
            info=[
                f"{float(memory_used) / 1024:.2f} GB / {float(memory_total) / 1024:.2f} GB",
                f"{temperature} C",
            ],
        )
    except asyncio.TimeoutError:
        if process and process.returncode is None:
            process.kill()
            await process.wait()
        return None
    except (FileNotFoundError, ValueError, IndexError):
        return None


def _read_disks() -> list[DiskUsage]:
    result = []
    seen = set()
    for partition in psutil.disk_partitions(all=False):
        key = (partition.device, partition.mountpoint)
        if key in seen:
            continue
        seen.add(key)
        try:
            usage = psutil.disk_usage(partition.mountpoint)
        except (OSError, PermissionError):
            continue
        if not usage.total:
            continue
        mount = partition.mountpoint
        if mount == "/":
            mount = "/ (根目录)"
        result.append(
            DiskUsage(
                mount=mount,
                filesystem=partition.fstype or "-",
                used=format_bytes(usage.used),
                total=format_bytes(usage.total),
                available=format_bytes(usage.free),
                percent=usage.percent,
                color=usage_color(usage.percent),
            ),
        )
    return result


def _read_processes(limit: int) -> dict[str, Any]:
    counts = {"all": 0, "running": 0, "blocked": 0, "sleeping": 0, "unknown": 0}
    rows = []
    for process in psutil.process_iter(
        ["pid", "name", "cpu_percent", "memory_info", "status"],
    ):
        try:
            info = process.info
            counts["all"] += 1
            status = str(info.get("status") or "unknown")
            if status == psutil.STATUS_RUNNING:
                counts["running"] += 1
            elif status == getattr(psutil, "STATUS_DISK_SLEEP", "disk-sleep"):
                counts["blocked"] += 1
            elif status in {
                psutil.STATUS_SLEEPING,
                getattr(psutil, "STATUS_IDLE", "idle"),
            }:
                counts["sleeping"] += 1
            else:
                counts["unknown"] += 1
            memory = info.get("memory_info")
            rows.append(
                (
                    int(memory.rss if memory else 0),
                    ProcessItem(
                        name=str(info.get("name") or "unknown"),
                        pid=int(info.get("pid") or 0),
                        cpu=f"{float(info.get('cpu_percent') or 0):.1f}%",
                        memory=format_bytes(memory.rss if memory else 0),
                        state=status,
                    ),
                ),
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue
    rows.sort(key=lambda item: item[0], reverse=True)
    return counts | {
        "order": "mem",
        "list": [item.to_dict() for _, item in rows[:limit]],
    }


def _fastfetch_value(value: Any) -> str:
    if isinstance(value, str | int | float):
        return str(value)
    if isinstance(value, dict):
        for key in ("prettyName", "name", "version", "result"):
            if value.get(key):
                return str(value[key])
        return ", ".join(f"{key}: {item}" for key, item in value.items())[:180]
    if isinstance(value, list):
        return ", ".join(_fastfetch_value(item) for item in value)[:180]
    return ""
