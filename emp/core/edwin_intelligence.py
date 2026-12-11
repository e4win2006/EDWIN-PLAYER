"""Edwin Intelligence: Offline-First AI-Assisted Media Intelligence & NL Search.

Works 100% offline using deterministic intent parsing, FFprobe metadata inspection,
SQLite library queries, and codec/format knowledge base.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from emp.core.ffprobe_service import MediaMetadata, probe_media
from emp.core.library_db import LibraryDatabase, MediaItem
from emp.core.media_signatures import identify_media_bytes

CODEC_KNOWLEDGE: dict[str, str] = {
    "h264": "H.264 / AVC: Widely supported video codec with hardware decoding on nearly all GPUs.",
    "hevc": "H.265 / HEVC: High-efficiency codec supporting 4K/8K and 10-bit HDR at ~40% lower bitrate than H.264.",
    "h265": "H.265 / HEVC: High-efficiency codec supporting 4K/8K and 10-bit HDR at ~40% lower bitrate than H.264.",
    "av1": "AV1: Royalty-free next-gen codec offering superior compression; hardware-accelerated on modern GPUs.",
    "vp9": "VP9: Open Google/WebM video codec supporting 4K and HDR.",
    "flac": "FLAC: Free Lossless Audio Codec — bit-exact audio preservation with ~50% compression.",
    "opus": "Opus: Ultra-low-latency, high-efficiency audio codec ideal for streaming and voice/music.",
    "aac": "AAC: Advanced Audio Coding — standard lossy audio codec for MP4/M4A and HLS streams.",
    "eac3": "E-AC-3 (Dolby Digital Plus): Surround audio codec common in cinema & streaming containers.",
    "dts": "DTS: Digital Theater Systems multi-channel cinema audio.",
    "truehd": "Dolby TrueHD: Lossless multi-channel cinema audio.",
}


@dataclass
class IntelligenceResponse:
    intent: str
    summary: str
    items: list[MediaItem] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    action: str = ""
    action_payload: dict[str, Any] = field(default_factory=dict)


class EdwinIntelligence:
    """Offline-first natural-language media assistant."""

    def __init__(self, library: LibraryDatabase) -> None:
        self.library = library

    def explain_file(self, path: str | Path) -> str:
        p = Path(path)
        if not p.exists():
            return f"File not found: {p}"
        head = p.read_bytes()[:4096]
        sig = identify_media_bytes(head)
        meta: MediaMetadata = probe_media(p)
        lines = [
            f"Format Signature: {sig.format_name} ({sig.media_kind}, {int(sig.confidence * 100)}% confidence)",
        ]
        if not meta.error:
            lines.append(f"Container: {meta.format_long_name or meta.format_name}")
            if meta.duration_sec > 0:
                lines.append(f"Duration: {meta.duration_sec:.1f}s | Bitrate: {meta.bit_rate // 1000} kbps")
            if meta.video_streams:
                v = meta.video_streams[0]
                hdr_note = " [HDR]" if v.is_hdr else ""
                lines.append(f"Video: {v.codec_name.upper()} {v.width}x{v.height} @ {v.fps} fps{hdr_note}")
                if v.codec_name.lower() in CODEC_KNOWLEDGE:
                    lines.append(f"  -> {CODEC_KNOWLEDGE[v.codec_name.lower()]}")
            if meta.audio_streams:
                a = meta.audio_streams[0]
                lines.append(f"Audio: {a.codec_name.upper()} {a.sample_rate} Hz, {a.channels} ch")
                if a.codec_name.lower() in CODEC_KNOWLEDGE:
                    lines.append(f"  -> {CODEC_KNOWLEDGE[a.codec_name.lower()]}")
        return "\n".join(lines)

    def troubleshoot_playback(self, meta: MediaMetadata) -> list[str]:
        tips: list[str] = []
        if meta.is_hdr:
            tips.append("HDR10/HLG detected: Ensure HDR display output or tone-mapping is enabled.")
        if meta.video_streams and meta.video_streams[0].height >= 2160:
            tips.append("4K/8K stream: Enable hardware GPU decoding (D3D11VA/DXVA2/VAAPI/MediaCodec) for smooth playback.")
        if meta.video_streams and meta.video_streams[0].codec_name.lower() in ("hevc", "av1"):
            tips.append(f"{meta.video_streams[0].codec_name.upper()} requires modern GPU decode or multi-threaded software fallback.")
        if not tips:
            tips.append("Standard stream profile: Direct hardware or software decoding should run smoothly.")
        return tips

    def query(self, prompt: str) -> IntelligenceResponse:
        q = prompt.strip()
        ql = q.lower()

        # 1. Extension / format filter: "Show all FLAC files", "find mkv videos"
        ext_match = re.search(r"\b(mp3|flac|wav|aac|m4a|ogg|opus|mp4|mkv|avi|mov|webm|ts)\b", ql)
        if ext_match and any(w in ql for w in ("show", "find", "list", "all", "get")):
            ext = ext_match.group(1)
            items = self.library.list_media(extension=f".{ext}")
            return IntelligenceResponse(
                intent="filter_by_format",
                summary=f"Found {len(items)} .{ext.upper()} file(s) in your library.",
                items=items,
            )

        # 2. Recent / yesterday: "Find the movie I watched yesterday"
        if any(w in ql for w in ("yesterday", "recent", "watched", "played", "history")):
            recent = self.library.get_recently_played(limit=20)
            if "yesterday" in ql:
                cutoff = time.time() - 48 * 3600
                recent = [r for r in recent if r.last_played_at >= cutoff]
            return IntelligenceResponse(
                intent="recent_history",
                summary=f"Found {len(recent)} recently played item(s).",
                items=recent,
            )

        # 3. Document-encoded media: "Play the audio embedded in this PDF" / "encoded audio"
        if any(w in ql for w in ("pdf", "txt", "document", "encoded", "embedded")):
            return IntelligenceResponse(
                intent="open_document_decoder",
                summary="Opening Document Media Decoder to inspect TXT/PDF/HTML/JSON payloads safely.",
                recommendations=[
                    "Select your .txt, .pdf, .html, or .json file in Document Decoder.",
                    "EMP will detect Base64, Hex, Data URI, or EMPENC01 payloads without extracting scripts.",
                ],
                action="navigate",
                action_payload={"view": "document_decoder"},
            )

        # 4. Conversion / compression: "Convert this video to a smaller file"
        if any(w in ql for w in ("convert", "smaller", "compress", "remux", "extract audio")):
            return IntelligenceResponse(
                intent="open_conversion_studio",
                summary="Opening Conversion Studio. Recommended profile: Mobile (H.264 720p) or Archival (HEVC).",
                recommendations=[
                    "Use 'Mobile (H.264 720p)' for fast size reduction.",
                    "Use 'Archival (HEVC / MKV)' for maximum compression with high quality.",
                ],
                action="navigate",
                action_payload={"view": "conversion_studio"},
            )

        # 5. Codec explanation
        for codec, desc in CODEC_KNOWLEDGE.items():
            if codec in ql and any(w in ql for w in ("what", "explain", "codec", "info", "about")):
                return IntelligenceResponse(intent="explain_codec", summary=desc)

        # 6. Fallback: natural-language keyword search across library
        keywords = [w for w in re.findall(r"[a-zA-Z0-9_]+", ql) if w not in ("find", "show", "play", "the", "all", "my", "me", "files", "videos", "songs")]
        results: list[MediaItem] = []
        if keywords:
            results = self.library.list_media(search_query=" ".join(keywords))
        return IntelligenceResponse(
            intent="library_search",
            summary=f"Matched {len(results)} library item(s) for '{q}'.",
            items=results,
        )
