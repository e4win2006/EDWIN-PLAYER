"""Advanced Subtitle Engine: SRT, VTT, ASS/SSA, SUB parsing, sync, discovery, and styling."""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from emp.core.security import DEFAULT_MAX_DECODED_BYTES, SecurityViolationError

SUPPORTED_SUBTITLE_EXTS = (".srt", ".vtt", ".ass", ".ssa", ".sub", ".idx")

_SRT_TIME_RE = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)


@dataclass
class SubtitleCue:
    index: int
    start_ms: int
    end_ms: int
    text: str


@dataclass
class SubtitleStyle:
    font_family: str = "Segoe UI"
    font_size: int = 24
    color_hex: str = "#FFFFFF"
    outline_color_hex: str = "#000000"
    bottom_margin_px: int = 42
    delay_ms: int = 0
    speed_factor: float = 1.0


@dataclass
class SubtitleTrack:
    path: str
    format_name: str
    language: str = "und"
    cues: list[SubtitleCue] = field(default_factory=list)
    style: SubtitleStyle = field(default_factory=SubtitleStyle)

    def active_text_at(self, position_ms: int) -> str:
        adjusted = int((position_ms - self.style.delay_ms) * self.style.speed_factor)
        lines = [
            cue.text
            for cue in self.cues
            if cue.start_ms <= adjusted <= cue.end_ms
        ]
        return "\n".join(lines)


def _to_ms(h: str, m: str, s: str, ms: str) -> int:
    ms_padded = ms.ljust(3, "0")[:3]
    return ((int(h) * 3600) + (int(m) * 60) + int(s)) * 1000 + int(ms_padded)


def _ass_time_to_ms(raw: str) -> int:
    # H:MM:SS.cs (centiseconds)
    parts = raw.strip().split(":")
    if len(parts) != 3:
        return 0
    h = int(parts[0])
    m = int(parts[1])
    sec_parts = parts[2].split(".")
    s = int(sec_parts[0])
    cs = int(sec_parts[1].ljust(2, "0")[:2]) if len(sec_parts) > 1 else 0
    return ((h * 3600) + (m * 60) + s) * 1000 + cs * 10


def parse_srt_or_vtt(content: str) -> list[SubtitleCue]:
    """Parse SRT or WebVTT subtitle text into cues."""
    cues: list[SubtitleCue] = []
    blocks = re.split(r"\r?\n\s*\r?\n", content.strip())
    idx = 1
    for block in blocks:
        lines = [ln.strip("\ufeff") for ln in block.splitlines() if ln.strip()]
        if not lines or lines[0].upper().startswith("WEBVTT") or lines[0].upper().startswith("NOTE"):
            continue
        time_line_idx = 0
        if "-->" not in lines[0] and len(lines) > 1 and "-->" in lines[1]:
            time_line_idx = 1
        m = _SRT_TIME_RE.search(lines[time_line_idx])
        if not m:
            continue
        start_ms = _to_ms(m.group(1), m.group(2), m.group(3), m.group(4))
        end_ms = _to_ms(m.group(5), m.group(6), m.group(7), m.group(8))
        raw_text = "\n".join(lines[time_line_idx + 1 :])
        clean_text = re.sub(r"<[^>]+>", "", raw_text).strip()
        cues.append(SubtitleCue(index=idx, start_ms=start_ms, end_ms=end_ms, text=clean_text))
        idx += 1
    return cues


def parse_ass_ssa(content: str) -> list[SubtitleCue]:
    """Parse ASS/SSA Dialogue events into cues."""
    cues: list[SubtitleCue] = []
    idx = 1
    for line in content.splitlines():
        if line.startswith("Dialogue:"):
            parts = line[len("Dialogue:") :].split(",", 9)
            if len(parts) < 10:
                continue
            start_ms = _ass_time_to_ms(parts[1])
            end_ms = _ass_time_to_ms(parts[2])
            text = re.sub(r"\{[^}]*\}", "", parts[9]).replace("\\N", "\n").replace("\\n", "\n").strip()
            cues.append(SubtitleCue(index=idx, start_ms=start_ms, end_ms=end_ms, text=text))
            idx += 1
    return cues


def load_subtitle_file(path: str | Path) -> SubtitleTrack:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".zip":
        return load_subtitle_from_zip(p)
    raw = p.read_text(encoding="utf-8", errors="replace")
    if ext in (".ass", ".ssa"):
        cues = parse_ass_ssa(raw)
        fmt = ext.lstrip(".").upper()
    else:
        cues = parse_srt_or_vtt(raw)
        fmt = ext.lstrip(".").upper() or "SRT"
    # Infer language suffix if e.g. Interstellar.en.srt
    parts = p.stem.split(".")
    lang = parts[-1] if len(parts) > 1 and 2 <= len(parts[-1]) <= 3 else "und"
    return SubtitleTrack(path=str(p), format_name=fmt, language=lang, cues=cues)


def load_subtitle_from_zip(zip_path: str | Path) -> SubtitleTrack:
    """Safely extract and parse the first subtitle file inside a ZIP archive."""
    p = Path(zip_path)
    with zipfile.ZipFile(p, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            ext = Path(info.filename).suffix.lower()
            if ext in SUPPORTED_SUBTITLE_EXTS:
                if info.file_size > min(DEFAULT_MAX_DECODED_BYTES, 32 * 1024 * 1024):
                    raise SecurityViolationError("Subtitle entry in ZIP exceeds safety limit.")
                raw = zf.read(info).decode("utf-8", errors="replace")
                cues = parse_ass_ssa(raw) if ext in (".ass", ".ssa") else parse_srt_or_vtt(raw)
                return SubtitleTrack(path=f"{p}!/{info.filename}", format_name=ext.lstrip(".").upper(), cues=cues)
    raise ValueError("No supported subtitle file found inside ZIP archive.")


def discover_subtitles_for_media(media_path: str | Path) -> list[Path]:
    """Find matching subtitle files in the same folder or Subs/ subdirectory."""
    p = Path(media_path)
    if not p.parent.exists():
        return []
    stem_lower = p.stem.lower()
    found: list[Path] = []
    search_dirs = [p.parent, p.parent / "Subs", p.parent / "Subtitles"]
    for d in search_dirs:
        if not d.exists() or not d.is_dir():
            continue
        for item in d.iterdir():
            if item.is_file() and item.suffix.lower() in SUPPORTED_SUBTITLE_EXTS:
                if item.stem.lower().startswith(stem_lower) or d != p.parent:
                    found.append(item)
    return found
