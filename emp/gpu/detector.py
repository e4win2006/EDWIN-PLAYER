"""Cross-platform GPU detection, driver/VRAM telemetry, FFmpeg hwaccel & ONNX provider probing."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Any

from emp.core.ffprobe_service import find_ffmpeg


@dataclass
class GpuDeviceInfo:
    gpu_id: str
    name: str
    vendor: str             # "NVIDIA", "AMD", "Intel", "Apple", "Qualcomm", "ARM", "Other"
    gpu_kind: str           # "dedicated", "integrated", "virtual"
    driver_version: str = ""
    vram_total_mb: int = 0
    vram_used_mb: int = 0
    utilization_pct: float = 0.0
    temperature_c: float = 0.0
    power_watts: float = 0.0
    apis: list[str] = field(default_factory=list)
    supported_decoders: list[str] = field(default_factory=list)
    supported_encoders: list[str] = field(default_factory=list)


@dataclass
class GpuSystemReport:
    platform: str
    gpus: list[GpuDeviceInfo] = field(default_factory=list)
    ffmpeg_hwaccels: list[str] = field(default_factory=list)
    ffmpeg_hw_encoders: list[str] = field(default_factory=list)
    onnx_providers: list[str] = field(default_factory=list)
    rendering_backend: str = "Qt Quick RHI"


def _classify_vendor(text: str) -> str:
    low = (text or "").lower()
    if "nvidia" in low or "geforce" in low or "rtx" in low or "quadro" in low:
        return "NVIDIA"
    if "amd" in low or "radeon" in low or "advanced micro devices" in low:
        return "AMD"
    if "intel" in low or "uhd" in low or "iris" in low or "arc" in low:
        return "Intel"
    if "apple" in low:
        return "Apple"
    if "adreno" in low or "qualcomm" in low:
        return "Qualcomm"
    if "mali" in low or "arm" in low:
        return "ARM"
    return "Other"


def _classify_kind(name: str, vendor: str) -> str:
    low = (name or "").lower()
    if any(k in low for k in ("basic display", "vmware", "virtualbox", "qxl", "microsoft remote")):
        return "virtual"
    if vendor == "NVIDIA":
        return "dedicated"
    if vendor == "Intel":
        return "dedicated" if "arc" in low else "integrated"
    if vendor == "AMD":
        if any(k in low for k in ("radeon(tm) graphics", "vega", "780m", "680m")):
            return "integrated"
        return "dedicated"
    return "integrated"


def probe_ffmpeg_hwaccels() -> list[str]:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return []
    try:
        proc = subprocess.run([ffmpeg, "-hide_banner", "-hwaccels"], capture_output=True, text=True, timeout=5)
        return [ln.strip() for ln in proc.stdout.splitlines()[1:] if ln.strip()]
    except Exception:
        return []


def probe_ffmpeg_hw_encoders() -> list[str]:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return []
    hw_tags = ("_nvenc", "_amf", "_qsv", "_vaapi", "_videotoolbox", "_mediacodec", "_vulkan")
    try:
        proc = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=6)
        found: list[str] = []
        for ln in proc.stdout.splitlines():
            parts = ln.strip().split()
            if len(parts) >= 2 and any(parts[1].endswith(t) for t in hw_tags):
                found.append(parts[1])
        return found
    except Exception:
        return []


def probe_onnx_providers() -> list[str]:
    try:
        import onnxruntime as ort
        return list(ort.get_available_providers())
    except Exception:
        return ["CPUExecutionProvider"]


def _query_nvidia_smi() -> dict[str, dict[str, float]]:
    """Query live utilization, VRAM, temperature, and power via nvidia-smi if present."""
    try:
        proc = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if proc.returncode != 0:
            return {}
        stats: dict[str, dict[str, float]] = {}
        for line in proc.stdout.splitlines():
            cols = [c.strip() for c in line.split(",")]
            if len(cols) >= 6:
                def _f(v: str) -> float:
                    try:
                        return float(v)
                    except ValueError:
                        return 0.0
                stats[cols[0].lower()] = {
                    "util": _f(cols[1]),
                    "mem_used": _f(cols[2]),
                    "mem_total": _f(cols[3]),
                    "temp": _f(cols[4]),
                    "power": _f(cols[5]),
                }
        return stats
    except Exception:
        return {}


def _detect_windows_gpus(hwaccels: list[str], hw_encoders: list[str]) -> list[GpuDeviceInfo]:
    gpus: list[GpuDeviceInfo] = []
    nv_stats = _query_nvidia_smi()
    ps_cmd = (
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name,AdapterCompatibility,DriverVersion,AdapterRAM | ConvertTo-Json -Compress"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=6,
        )
        raw = proc.stdout.strip()
        if raw:
            parsed = json.loads(raw)
            rows = parsed if isinstance(parsed, list) else [parsed]
            for idx, r in enumerate(rows):
                name = str(r.get("Name") or f"GPU {idx}")
                compat = str(r.get("AdapterCompatibility") or "")
                vendor = _classify_vendor(f"{name} {compat}")
                kind = _classify_kind(name, vendor)
                ram_bytes = int(r.get("AdapterRAM") or 0)
                vram_mb = ram_bytes // (1024 * 1024) if ram_bytes > 0 else 0

                util = 0.0
                used_mb = 0
                temp = 0.0
                power = 0.0
                for k, st in nv_stats.items():
                    if k in name.lower() or name.lower() in k:
                        util = st["util"]
                        used_mb = int(st["mem_used"])
                        if st["mem_total"] > 0:
                            vram_mb = int(st["mem_total"])
                        temp = st["temp"]
                        power = st["power"]

                apis = ["Direct3D 11", "Direct3D 12"]
                if "vulkan" in hwaccels:
                    apis.append("Vulkan")
                if vendor == "NVIDIA":
                    apis.append("CUDA / NVDEC")
                elif vendor == "Intel":
                    apis.append("Intel Quick Sync")
                elif vendor == "AMD":
                    apis.append("AMD AMF")

                decs = [a for a in hwaccels if (
                    a in ("d3d11va", "dxva2", "vulkan")
                    or (vendor == "NVIDIA" and a == "cuda")
                    or (vendor == "Intel" and a == "qsv")
                )]
                encs = [e for e in hw_encoders if (
                    (vendor == "NVIDIA" and e.endswith("_nvenc"))
                    or (vendor == "AMD" and e.endswith("_amf"))
                    or (vendor == "Intel" and e.endswith("_qsv"))
                )]

                gpus.append(
                    GpuDeviceInfo(
                        gpu_id=f"gpu_{idx}",
                        name=name,
                        vendor=vendor,
                        gpu_kind=kind,
                        driver_version=str(r.get("DriverVersion") or ""),
                        vram_total_mb=vram_mb,
                        vram_used_mb=used_mb,
                        utilization_pct=util,
                        temperature_c=temp,
                        power_watts=power,
                        apis=apis,
                        supported_decoders=decs,
                        supported_encoders=encs,
                    )
                )
    except Exception:
        pass
    return gpus


def _detect_linux_gpus(hwaccels: list[str], hw_encoders: list[str]) -> list[GpuDeviceInfo]:
    gpus: list[GpuDeviceInfo] = []
    nv_stats = _query_nvidia_smi()
    try:
        proc = subprocess.run(["lspci", "-nn"], capture_output=True, text=True, timeout=4)
        idx = 0
        for line in proc.stdout.splitlines():
            if any(k in line for k in ("VGA compatible controller", "3D controller", "Display controller")):
                name = line.split(":", 2)[-1].strip()
                vendor = _classify_vendor(name)
                kind = _classify_kind(name, vendor)
                apis = ["OpenGL", "Vulkan"]
                if "vaapi" in hwaccels:
                    apis.append("VA-API")
                if vendor == "NVIDIA":
                    apis.append("CUDA / NVDEC")
                util = 0.0
                vram = 0
                used = 0
                for k, st in nv_stats.items():
                    if vendor == "NVIDIA":
                        util = st["util"]
                        vram = int(st["mem_total"])
                        used = int(st["mem_used"])
                gpus.append(
                    GpuDeviceInfo(
                        gpu_id=f"gpu_{idx}",
                        name=name,
                        vendor=vendor,
                        gpu_kind=kind,
                        vram_total_mb=vram,
                        vram_used_mb=used,
                        utilization_pct=util,
                        apis=apis,
                        supported_decoders=hwaccels,
                        supported_encoders=hw_encoders,
                    )
                )
                idx += 1
    except Exception:
        pass
    return gpus


def detect_gpu_system() -> GpuSystemReport:
    """Detect all available GPUs, FFmpeg hwaccels/encoders, and ONNX providers."""
    hwaccels = probe_ffmpeg_hwaccels()
    hw_encoders = probe_ffmpeg_hw_encoders()
    onnx_providers = probe_onnx_providers()

    if sys.platform == "win32":
        gpus = _detect_windows_gpus(hwaccels, hw_encoders)
        backend = "Direct3D 11 / Qt Quick RHI"
    elif sys.platform.startswith("linux"):
        gpus = _detect_linux_gpus(hwaccels, hw_encoders)
        backend = "Vulkan / OpenGL / Qt Quick RHI"
    else:
        gpus = []
        backend = "Metal / Qt Quick RHI"

    return GpuSystemReport(
        platform=sys.platform,
        gpus=gpus,
        ffmpeg_hwaccels=hwaccels,
        ffmpeg_hw_encoders=hw_encoders,
        onnx_providers=onnx_providers,
        rendering_backend=backend,
    )
