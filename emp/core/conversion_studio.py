"""FFmpeg-powered Media Conversion & Processing Studio."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from emp.core.ffprobe_service import find_ffmpeg, probe_media
from emp.core.security import ensure_non_clobber_path


@dataclass(frozen=True)
class ConversionProfile:
    id: str
    name: str
    description: str
    extension: str
    video_codec: str
    audio_codec: str
    video_bitrate_kbps: int
    audio_bitrate_kbps: int
    max_height: int = 0
    fps: int = 0
    audio_only: bool = False


CONVERSION_PROFILES: dict[str, ConversionProfile] = {
    "mobile_mp4": ConversionProfile(
        "mobile_mp4", "Mobile (H.264 720p)", "Compact MP4 for Android & mobile",
        ".mp4", "libx264", "aac", 1800, 128, max_height=720,
    ),
    "desktop_hd": ConversionProfile(
        "desktop_hd", "Desktop HD (H.264 1080p)", "High compatibility 1080p MP4",
        ".mp4", "libx264", "aac", 4500, 192, max_height=1080,
    ),
    "archival_hevc": ConversionProfile(
        "archival_hevc", "Archival (HEVC / MKV)", "Space-efficient H.265 archival",
        ".mkv", "libx265", "flac", 3200, 768,
    ),
    "streaming_webm": ConversionProfile(
        "streaming_webm", "Web Streaming (VP9 / Opus)", "Open web-ready WebM",
        ".webm", "libvpx-vp9", "libopus", 2500, 128, max_height=1080,
    ),
    "extract_mp3": ConversionProfile(
        "extract_mp3", "Extract Audio (MP3 320k)", "Extract high-quality MP3 audio",
        ".mp3", "", "libmp3lame", 0, 320, audio_only=True,
    ),
    "extract_flac": ConversionProfile(
        "extract_flac", "Extract Lossless (FLAC)", "Extract lossless FLAC audio",
        ".flac", "", "flac", 0, 1000, audio_only=True,
    ),
    "remux_mkv": ConversionProfile(
        "remux_mkv", "Fast Remux (MKV Copy)", "Zero-loss container remux",
        ".mkv", "copy", "copy", 0, 0,
    ),
}


def estimate_output_size_bytes(duration_sec: float, profile: ConversionProfile) -> int:
    if duration_sec <= 0:
        return 0
    total_kbps = profile.audio_bitrate_kbps + (0 if profile.audio_only else profile.video_bitrate_kbps)
    if total_kbps <= 0:
        return 0
    return int((total_kbps * 1000 / 8) * duration_sec)


def convert_media(
    input_path: str | Path,
    output_dir: str | Path,
    profile_id: str,
    custom_video_kbps: int | None = None,
    custom_audio_kbps: int | None = None,
    progress_cb: Callable[[int, str], None] | None = None,
    gpu_manager: object | None = None,
) -> Path:
    """Convert or remux media using FFmpeg, with EGI hardware encoding & CPU fallback."""
    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg executable not found on PATH.")

    profile = CONVERSION_PROFILES.get(profile_id)
    if not profile:
        raise ValueError(f"Unknown conversion profile: {profile_id}")

    src = Path(input_path).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Input file not found: {src}")

    out_dir = Path(output_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    target = ensure_non_clobber_path(out_dir / f"{src.stem}_{profile.id}{profile.extension}")

    meta = probe_media(src)
    duration = max(meta.duration_sec, 0.001)

    chosen_vcodec = profile.video_codec
    if gpu_manager is not None and not profile.audio_only and chosen_vcodec in ("libx264", "libx265"):
        target_family = "h264" if chosen_vcodec == "libx264" else "hevc"
        chosen_vcodec = gpu_manager.select_video_encoder(target_family)

    def _run_ffmpeg(vcodec: str) -> tuple[int, str]:
        cmd = [ffmpeg_bin, "-y", "-i", str(src)]
        if profile.audio_only:
            cmd.append("-vn")
        else:
            cmd.extend(["-c:v", vcodec])
            if vcodec != "copy":
                v_kbps = custom_video_kbps or profile.video_bitrate_kbps
                if v_kbps > 0:
                    cmd.extend(["-b:v", f"{v_kbps}k"])
                if profile.max_height > 0:
                    cmd.extend(["-vf", f"scale=-2:'min({profile.max_height},ih)'"])
                if profile.fps > 0:
                    cmd.extend(["-r", str(profile.fps)])

        cmd.extend(["-c:a", profile.audio_codec])
        a_kbps = custom_audio_kbps or profile.audio_bitrate_kbps
        if profile.audio_codec not in ("copy", "flac") and a_kbps > 0:
            cmd.extend(["-b:a", f"{a_kbps}k"])

        cmd.extend(["-progress", "pipe:1", "-nostats", str(target)])
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        time_re = re.compile(r"out_time_ms=(\d+)")
        if proc.stdout:
            for line in proc.stdout:
                m = time_re.search(line)
                if m and progress_cb:
                    sec = int(m.group(1)) / 1_000_000.0
                    pct = min(99, int((sec / duration) * 100))
                    progress_cb(pct, f"Converting ({vcodec})... {pct}%")
        _, stderr = proc.communicate()
        return proc.returncode, stderr

    rc, stderr = _run_ffmpeg(chosen_vcodec)
    # Automatic CPU fallback if hardware encoder failed
    if rc != 0 and chosen_vcodec != profile.video_codec:
        if gpu_manager is not None:
            gpu_manager.record_fallback("encode", chosen_vcodec, profile.video_codec, stderr.strip()[:160])
        target.unlink(missing_ok=True)
        rc, stderr = _run_ffmpeg(profile.video_codec)

    if rc != 0:
        target.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg conversion failed: {stderr.strip()[:400]}")

    if progress_cb:
        progress_cb(100, f"Completed: {target.name}")
    return target


def extract_thumbnail(input_path: str | Path, output_path: str | Path, timestamp_sec: float = 2.0) -> Path:
    """Extract a PNG thumbnail frame at the requested timestamp using FFmpeg."""
    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        raise RuntimeError("FFmpeg executable not found on PATH.")
    src = Path(input_path).expanduser().resolve()
    dest = ensure_non_clobber_path(Path(output_path).expanduser().resolve())
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin, "-y",
        "-ss", f"{max(0.0, timestamp_sec):.2f}",
        "-i", str(src),
        "-vframes", "1",
        "-q:v", "2",
        str(dest),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    if proc.returncode != 0 or not dest.exists():
        raise RuntimeError(f"Thumbnail extraction failed: {proc.stderr.strip()[:300]}")
    return dest
