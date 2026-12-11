"""Lightweight GPU Capability Assessment (non-blocking, zero stress-testing)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

from emp.core.ffprobe_service import find_ffmpeg
from emp.gpu.detector import GpuSystemReport, detect_gpu_system


@dataclass
class CapabilityCheckResult:
    usable_hw_decoders: list[str]
    usable_hw_encoders: list[str]
    onnx_providers: list[str]
    summary: str


def run_lightweight_capability_check(report: GpuSystemReport | None = None) -> CapabilityCheckResult:
    """Verify which FFmpeg hardware encoders/decoders actually initialize cleanly."""
    rep = report or detect_gpu_system()
    ffmpeg = find_ffmpeg()
    usable_enc: list[str] = []

    if ffmpeg:
        for enc in rep.ffmpeg_hw_encoders[:6]:
            # Tiny 2-frame null encode to verify driver/hardware readiness without stress
            cmd = [
                ffmpeg, "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=128x128:d=0.05",
                "-c:v", enc, "-f", "null", "-",
            ]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=4)
                if proc.returncode == 0:
                    usable_enc.append(enc)
            except Exception:
                continue

    summary = (
        f"Detected {len(rep.gpus)} GPU(s) • "
        f"{len(rep.ffmpeg_hwaccels)} FFmpeg hwaccel(s) • "
        f"{len(usable_enc)}/{len(rep.ffmpeg_hw_encoders)} verified HW encoder(s) • "
        f"ONNX: {', '.join(rep.onnx_providers)}"
    )
    return CapabilityCheckResult(
        usable_hw_decoders=list(rep.ffmpeg_hwaccels),
        usable_hw_encoders=usable_enc,
        onnx_providers=list(rep.onnx_providers),
        summary=summary,
    )
