"""Advanced Audio Intelligence: Profile Detection, Dialogue Enhancement & Loudness Analysis."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from emp.core.ffprobe_service import find_ffmpeg, probe_media


@dataclass
class AudioAnalysisReport:
    detected_profile: str       # "Cinema Surround", "Speech / Dialogue", "Music / Stereo", "Lossless Hi-Fi"
    recommended_eq_preset: str
    mean_volume_db: float
    max_volume_db: float
    channels: int
    sample_rate: int
    summary: str


def analyze_audio_profile(media_path: str | Path) -> AudioAnalysisReport:
    """Inspect audio streams and run FFmpeg volumedetect to recommend optimal DSP settings."""
    src = Path(media_path).expanduser().resolve()
    meta = probe_media(src)
    channels = meta.audio_streams[0].channels if meta.audio_streams else 2
    sr = meta.audio_streams[0].sample_rate if meta.audio_streams else 44100
    codec = meta.audio_streams[0].codec_name.lower() if meta.audio_streams else ""

    mean_db = -18.0
    max_db = -1.0
    ffmpeg = find_ffmpeg()
    if ffmpeg and src.exists():
        try:
            proc = subprocess.run(
                [ffmpeg, "-hide_banner", "-i", str(src), "-t", "30", "-af", "volumedetect", "-f", "null", "-"],
                capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace",
            )
            m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", proc.stderr)
            m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", proc.stderr)
            if m_mean:
                mean_db = float(m_mean.group(1))
            if m_max:
                max_db = float(m_max.group(1))
        except Exception:
            pass

    if channels >= 6 or codec in ("dts", "ac3", "eac3", "truehd"):
        profile = "Cinema Surround"
        eq = "Cinema"
    elif codec in ("flac", "alac", "wav", "aiff"):
        profile = "Lossless Hi-Fi"
        eq = "Liquid Clarity"
    elif channels == 1 or sr <= 24000:
        profile = "Speech / Dialogue"
        eq = "Vocal & Podcast"
    else:
        profile = "Music / Stereo"
        eq = "Liquid Clarity"

    return AudioAnalysisReport(
        detected_profile=profile,
        recommended_eq_preset=eq,
        mean_volume_db=mean_db,
        max_volume_db=max_db,
        channels=channels,
        sample_rate=sr,
        summary=(
            f"Profile: {profile} ({channels}ch, {sr} Hz) • "
            f"Mean: {mean_db:.1f} dB / Peak: {max_db:.1f} dB • "
            f"Recommended EQ: {eq}"
        ),
    )


def build_dialogue_enhancement_filter(enable_dialogue_boost: bool, normalize_loudness: bool) -> str:
    filters: list[str] = []
    if enable_dialogue_boost:
        filters.append("equalizer=f=2500:t=q:w=1.2:g=4.0,acompressor=threshold=-20dB:ratio=3:attack=10:release=100")
    if normalize_loudness:
        filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    return ",".join(filters) if filters else "anull"
