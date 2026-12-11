"""Deep media inspection service powered by FFprobe."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class StreamInfo:
    index: int
    codec_type: str        # "video", "audio", "subtitle", "data"
    codec_name: str
    codec_long_name: str = ""
    language: str = "und"
    title: str = ""
    width: int = 0
    height: int = 0
    fps: float = 0.0
    sample_rate: int = 0
    channels: int = 0
    channel_layout: str = ""
    bit_rate: int = 0
    pix_fmt: str = ""
    color_transfer: str = ""
    is_hdr: bool = False


@dataclass
class MediaMetadata:
    source: str
    format_name: str = ""
    format_long_name: str = ""
    duration_sec: float = 0.0
    size_bytes: int = 0
    bit_rate: int = 0
    title: str = ""
    artist: str = ""
    album: str = ""
    genre: str = ""
    year: str = ""
    has_video: bool = False
    has_audio: bool = False
    has_subtitles: bool = False
    is_hdr: bool = False
    video_streams: list[StreamInfo] = field(default_factory=list)
    audio_streams: list[StreamInfo] = field(default_factory=list)
    subtitle_streams: list[StreamInfo] = field(default_factory=list)
    chapters: list[dict[str, Any]] = field(default_factory=list)
    tags: dict[str, str] = field(default_factory=dict)
    error: str = ""

    @property
    def resolution_label(self) -> str:
        if not self.video_streams:
            return "Audio Only"
        v = self.video_streams[0]
        if v.height >= 4320:
            return f"8K ({v.width}x{v.height})"
        if v.height >= 2160:
            return f"4K ({v.width}x{v.height})"
        if v.height >= 1080:
            return f"1080p ({v.width}x{v.height})"
        if v.height >= 720:
            return f"720p ({v.width}x{v.height})"
        return f"{v.width}x{v.height}"


def find_ffprobe() -> Optional[str]:
    return shutil.which("ffprobe")


def find_ffmpeg() -> Optional[str]:
    return shutil.which("ffmpeg")


def _parse_fps(raw: str) -> float:
    if not raw or raw == "0/0":
        return 0.0
    if "/" in raw:
        num, den = raw.split("/", 1)
        try:
            d = float(den)
            return round(float(num) / d, 3) if d != 0 else 0.0
        except ValueError:
            return 0.0
    try:
        return round(float(raw), 3)
    except ValueError:
        return 0.0


def probe_media(source: str | Path, timeout_sec: int = 12) -> MediaMetadata:
    """Inspect a local file or stream URL using ffprobe."""
    src_str = str(source)
    ffprobe_bin = find_ffprobe()
    if not ffprobe_bin:
        return MediaMetadata(source=src_str, error="ffprobe not found on PATH")

    cmd = [
        ffprobe_bin,
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        "-show_chapters",
        src_str,
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired:
        return MediaMetadata(source=src_str, error="ffprobe timed out")
    except Exception as exc:
        return MediaMetadata(source=src_str, error=str(exc))

    if proc.returncode != 0 or not proc.stdout.strip():
        return MediaMetadata(source=src_str, error=proc.stderr.strip() or "Failed to probe media")

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return MediaMetadata(source=src_str, error=f"Invalid ffprobe JSON: {exc}")

    fmt = payload.get("format", {}) or {}
    tags = {str(k).lower(): str(v) for k, v in (fmt.get("tags") or {}).items()}
    meta = MediaMetadata(
        source=src_str,
        format_name=fmt.get("format_name", ""),
        format_long_name=fmt.get("format_long_name", ""),
        duration_sec=float(fmt.get("duration") or 0.0),
        size_bytes=int(fmt.get("size") or 0),
        bit_rate=int(fmt.get("bit_rate") or 0),
        title=tags.get("title", Path(src_str).stem if "://" not in src_str else src_str),
        artist=tags.get("artist", tags.get("album_artist", "")),
        album=tags.get("album", ""),
        genre=tags.get("genre", ""),
        year=tags.get("date", tags.get("year", "")),
        tags=tags,
        chapters=payload.get("chapters") or [],
    )

    for s in payload.get("streams") or []:
        stags = {str(k).lower(): str(v) for k, v in (s.get("tags") or {}).items()}
        transfer = s.get("color_transfer", "")
        is_hdr = transfer in ("smpte2084", "arib-std-b67") or "10le" in s.get("pix_fmt", "")
        si = StreamInfo(
            index=int(s.get("index", 0)),
            codec_type=s.get("codec_type", ""),
            codec_name=s.get("codec_name", ""),
            codec_long_name=s.get("codec_long_name", ""),
            language=stags.get("language", "und"),
            title=stags.get("title", ""),
            width=int(s.get("width") or 0),
            height=int(s.get("height") or 0),
            fps=_parse_fps(s.get("avg_frame_rate") or s.get("r_frame_rate") or ""),
            sample_rate=int(s.get("sample_rate") or 0),
            channels=int(s.get("channels") or 0),
            channel_layout=s.get("channel_layout", ""),
            bit_rate=int(s.get("bit_rate") or 0),
            pix_fmt=s.get("pix_fmt", ""),
            color_transfer=transfer,
            is_hdr=is_hdr,
        )
        if si.codec_type == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0:
            meta.video_streams.append(si)
            meta.has_video = True
            if si.is_hdr:
                meta.is_hdr = True
        elif si.codec_type == "audio":
            meta.audio_streams.append(si)
            meta.has_audio = True
        elif si.codec_type == "subtitle":
            meta.subtitle_streams.append(si)
            meta.has_subtitles = True

    return meta
