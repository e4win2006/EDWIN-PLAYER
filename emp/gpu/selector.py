"""Intelligent Multi-GPU Selection, Decoder/Encoder Routing, and CPU Fallback."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional

from emp.gpu.detector import GpuDeviceInfo, GpuSystemReport, detect_gpu_system

GPU_POLICIES = ("Automatic", "Integrated GPU", "Dedicated GPU", "Specific GPU", "CPU-Only")
ENCODER_MODES = ("Auto", "Hardware", "Software")


@dataclass
class FallbackEvent:
    timestamp: float
    stage: str          # "decode", "encode", "render", "ai"
    failed_backend: str
    fallback_backend: str
    reason: str


class GpuWorkloadManager:
    """Selects optimal GPU, decoder, encoder, and AI provider with safe CPU fallback."""

    def __init__(self) -> None:
        self.policy: str = "Automatic"
        self.preferred_gpu_id: str = ""
        self.hw_decode_enabled: bool = True
        self.encoder_mode: str = "Auto"       # "Auto", "Hardware", "Software"
        self.ai_gpu_enabled: bool = True
        self.fallback_events: list[FallbackEvent] = []
        self._report: GpuSystemReport | None = None

    def refresh(self) -> GpuSystemReport:
        self._report = detect_gpu_system()
        return self._report

    @property
    def report(self) -> GpuSystemReport:
        if self._report is None:
            return self.refresh()
        return self._report

    def select_gpu(self, workload: str = "playback", resolution_height: int = 1080) -> Optional[GpuDeviceInfo]:
        """Select the most appropriate GPU without unnecessary switching."""
        if self.policy == "CPU-Only":
            return None
        gpus = [g for g in self.report.gpus if g.gpu_kind != "virtual"] or self.report.gpus
        if not gpus:
            return None

        if self.policy == "Specific GPU" and self.preferred_gpu_id:
            for g in gpus:
                if g.gpu_id == self.preferred_gpu_id:
                    return g

        integrated = [g for g in gpus if g.gpu_kind == "integrated"]
        dedicated = [g for g in gpus if g.gpu_kind == "dedicated"]

        if self.policy == "Integrated GPU" and integrated:
            return integrated[0]
        if self.policy == "Dedicated GPU" and dedicated:
            return dedicated[0]

        # Automatic policy:
        # Use integrated GPU for low-res/audio-only efficiency; dedicated for 4K/8K or encoding
        if workload == "audio_only" and integrated:
            return integrated[0]
        if (resolution_height >= 2160 or workload == "encode") and dedicated:
            return dedicated[0]
        if integrated and resolution_height <= 1080 and workload == "playback":
            return integrated[0]
        return dedicated[0] if dedicated else gpus[0]

    def select_decoder(self, codec: str = "h264", resolution_height: int = 1080) -> str:
        """Select hardware decoder backend or software fallback."""
        if not self.hw_decode_enabled or self.policy == "CPU-Only":
            return "software"
        gpu = self.select_gpu("playback", resolution_height)
        if not gpu or not gpu.supported_decoders:
            return "software"
        # Prioritize platform-native decoders
        for pref in ("d3d11va", "cuda", "qsv", "vaapi", "vulkan", "dxva2", "mediacodec"):
            if pref in gpu.supported_decoders:
                return pref
        return gpu.supported_decoders[0]

    def select_video_encoder(self, target_codec: str = "h264") -> str:
        """Select hardware encoder (NVENC/AMF/QSV/VAAPI) or software (libx264/libx265)."""
        sw_map = {"h264": "libx264", "hevc": "libx265", "vp9": "libvpx-vp9", "av1": "libsvtav1"}
        sw_fallback = sw_map.get(target_codec, "libx264")

        if self.encoder_mode == "Software" or self.policy == "CPU-Only":
            return sw_fallback

        gpu = self.select_gpu("encode", 1080)
        if gpu and gpu.supported_encoders:
            for enc in gpu.supported_encoders:
                if enc.startswith(f"{target_codec}_"):
                    return enc

        # Check system-wide hw encoders
        for enc in self.report.ffmpeg_hw_encoders:
            if enc.startswith(f"{target_codec}_"):
                return enc

        return sw_fallback

    def select_onnx_provider(self, lightweight: bool = False) -> str:
        """Select GPU ONNX provider when beneficial, keeping lightweight models on CPU."""
        if lightweight or not self.ai_gpu_enabled or self.policy == "CPU-Only":
            return "CPUExecutionProvider"
        providers = self.report.onnx_providers
        for pref in ("CUDAExecutionProvider", "DmlExecutionProvider", "OpenVINOExecutionProvider"):
            if pref in providers:
                return pref
        return "CPUExecutionProvider"

    def record_fallback(self, stage: str, failed_backend: str, fallback_backend: str, reason: str) -> None:
        self.fallback_events.insert(
            0,
            FallbackEvent(
                timestamp=time.time(),
                stage=stage,
                failed_backend=failed_backend,
                fallback_backend=fallback_backend,
                reason=reason,
            ),
        )
        del self.fallback_events[25:]

    def get_dashboard_state(self) -> dict[str, Any]:
        rep = self.report
        active = self.select_gpu("playback", 1080)
        return {
            "policy": self.policy,
            "preferredGpuId": self.preferred_gpu_id,
            "hwDecodeEnabled": self.hw_decode_enabled,
            "encoderMode": self.encoder_mode,
            "aiGpuEnabled": self.ai_gpu_enabled,
            "renderingBackend": rep.rendering_backend,
            "activeGpuName": active.name if active else "CPU Software",
            "activeDecoder": self.select_decoder("h264", 1080),
            "activeEncoder": self.select_video_encoder("h264"),
            "activeAiProvider": self.select_onnx_provider(lightweight=False),
            "ffmpegHwAccels": rep.ffmpeg_hwaccels,
            "ffmpegHwEncoders": rep.ffmpeg_hw_encoders,
            "onnxProviders": rep.onnx_providers,
            "gpus": [
                {
                    "gpuId": g.gpu_id,
                    "name": g.name,
                    "vendor": g.vendor,
                    "gpuKind": g.gpu_kind,
                    "driverVersion": g.driver_version,
                    "vramTotalMb": g.vram_total_mb,
                    "vramUsedMb": g.vram_used_mb,
                    "utilizationPct": g.utilization_pct,
                    "temperatureC": g.temperature_c,
                    "apis": g.apis,
                    "decoders": g.supported_decoders,
                    "encoders": g.supported_encoders,
                }
                for g in rep.gpus
            ],
            "fallbacks": [
                {
                    "stage": f.stage,
                    "failedBackend": f.failed_backend,
                    "fallbackBackend": f.fallback_backend,
                    "reason": f.reason,
                }
                for f in self.fallback_events[:10]
            ],
        }
