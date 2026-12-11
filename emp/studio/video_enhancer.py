"""Video Enhancement Studio: Real-time vs Offline GPU/CPU Filtergraphs & Before/After Preview."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from emp.core.ffprobe_service import find_ffmpeg
from emp.core.security import ensure_non_clobber_path


@dataclass
class VideoEnhancementConfig:
    denoise: bool = False               # Real-time capable (hqdn3d)
    sharpen: bool = False               # Real-time capable (unsharp)
    deinterlace: bool = False           # Real-time capable (yadif)
    hdr_tonemap: bool = False           # Real-time / Offline (tonemap=hable)
    brightness: float = 0.0             # -0.5 to +0.5
    contrast: float = 1.0               # 0.5 to 2.0
    saturation: float = 1.0             # 0.0 to 2.0
    upscale_2x: bool = False            # Offline recommended (lanczos)
    frame_interpolate_60fps: bool = False  # Offline only (minterpolate)

    @property
    def requires_offline_render(self) -> bool:
        return self.upscale_2x or self.frame_interpolate_60fps

    def build_ffmpeg_vf(self) -> str:
        filters: list[str] = []
        if self.deinterlace:
            filters.append("yadif")
        if self.denoise:
            filters.append("hqdn3d=1.5:1.5:6:6")
        if self.sharpen:
            filters.append("unsharp=5:5:1.0:5:5:0.0")
        if abs(self.brightness) > 0.01 or abs(self.contrast - 1.0) > 0.01 or abs(self.saturation - 1.0) > 0.01:
            filters.append(f"eq=brightness={self.brightness:.2f}:contrast={self.contrast:.2f}:saturation={self.saturation:.2f}")
        if self.hdr_tonemap:
            filters.append("zscale=t=linear:npl=100,format=gbrpf32le,tonemap=hable,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
        if self.upscale_2x:
            filters.append("scale=iw*2:ih*2:flags=lanczos")
        if self.frame_interpolate_60fps:
            filters.append("minterpolate=fps=60:mi_mode=mci")
        return ",".join(filters) if filters else "null"


def render_comparison_frames(
    video_path: str | Path,
    out_dir: str | Path,
    cfg: VideoEnhancementConfig,
    timestamp_sec: float = 1.0,
) -> tuple[Path, Path]:
    """Render an original frame and an enhanced frame for side-by-side comparison."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found on PATH.")
    src = Path(video_path).expanduser().resolve()
    dest_dir = Path(out_dir).expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    orig_out = ensure_non_clobber_path(dest_dir / f"{src.stem}_original.png")
    enh_out = ensure_non_clobber_path(dest_dir / f"{src.stem}_enhanced.png")

    subprocess.run(
        [ffmpeg, "-y", "-ss", f"{timestamp_sec:.2f}", "-i", str(src), "-vframes", "1", str(orig_out)],
        check=True, capture_output=True, timeout=20,
    )
    vf = cfg.build_ffmpeg_vf()
    subprocess.run(
        [ffmpeg, "-y", "-ss", f"{timestamp_sec:.2f}", "-i", str(src), "-vf", vf, "-vframes", "1", str(enh_out)],
        check=True, capture_output=True, timeout=30,
    )
    return orig_out, enh_out


def render_enhanced_video(
    video_path: str | Path,
    out_dir: str | Path,
    cfg: VideoEnhancementConfig,
    video_codec: str = "libx264",
) -> Path:
    """Offline-render enhanced video using FFmpeg."""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found on PATH.")
    src = Path(video_path).expanduser().resolve()
    dest_dir = Path(out_dir).expanduser().resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    out_file = ensure_non_clobber_path(dest_dir / f"{src.stem}_enhanced.mp4")

    cmd = [
        ffmpeg, "-y", "-i", str(src),
        "-vf", cfg.build_ffmpeg_vf(),
        "-c:v", video_codec,
        "-c:a", "copy",
        str(out_file),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 and video_codec != "libx264":
        out_file.unlink(missing_ok=True)
        cmd[cmd.index(video_codec)] = "libx264"
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        out_file.unlink(missing_ok=True)
        raise RuntimeError(f"Video enhancement render failed: {proc.stderr.strip()[:300]}")
    return out_file
