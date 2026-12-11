"""Magic-byte & container signature identification for Edwin Media Player.

Identifies audio, video, archive, and encrypted container formats directly from
raw bytes without relying on file extensions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class MediaSignature:
    format_name: str
    media_kind: str        # "audio", "video", "container", "archive", "encrypted", "unknown"
    extension: str
    mime_type: str
    confidence: float      # 0.0 - 1.0
    details: str = ""


def _has_mp3_frame_sync(data: bytes) -> bool:
    """Check for MPEG Audio Layer III frame sync (0xFF 0xFB / 0xF3 / 0xF2 / 0xFA)."""
    for offset in range(0, min(len(data) - 2, 64)):
        b0, b1 = data[offset], data[offset + 1]
        if b0 == 0xFF and (b1 & 0xE0) == 0xE0:
            layer = (b1 >> 1) & 0x03
            bitrate_idx = (data[offset + 2] >> 4) & 0x0F if offset + 2 < len(data) else 0
            if layer in (1, 2, 3) and bitrate_idx != 0x0F:
                return True
    return False


def _has_aac_adts_sync(data: bytes) -> bool:
    """Check for AAC ADTS header (0xFF 0xF1 or 0xFF 0xF9)."""
    if len(data) < 7:
        return False
    return data[0] == 0xFF and (data[1] & 0xF6) == 0xF0


def identify_media_bytes(data: bytes) -> MediaSignature:
    """Identify media format from magic bytes & container headers."""
    if not data or len(data) < 4:
        return MediaSignature("Unknown", "unknown", ".bin", "application/octet-stream", 0.0, "Insufficient data")

    head = data[:64]

    # EMP Encrypted Media Package ("EMPENC01")
    if head.startswith(b"EMPENC01"):
        return MediaSignature(
            "EMP Encrypted Package", "encrypted", ".empenc",
            "application/x-emp-encrypted", 1.0,
            "AES-256-GCM password-protected EMP container",
        )

    # Audio: FLAC
    if head.startswith(b"fLaC"):
        return MediaSignature("FLAC", "audio", ".flac", "audio/flac", 0.99, "Free Lossless Audio Codec")

    # Audio: MP3 (ID3v2 tag or raw frame sync)
    if head.startswith(b"ID3"):
        return MediaSignature("MP3", "audio", ".mp3", "audio/mpeg", 0.98, "MP3 with ID3v2 metadata")

    # Audio / Video: Ogg container (Vorbis, Opus, Theora/OGV)
    if head.startswith(b"OggS"):
        if b"OpusHead" in data[:128]:
            return MediaSignature("Opus (Ogg)", "audio", ".opus", "audio/opus", 0.99, "Opus audio in Ogg container")
        if b"\x80theora" in data[:128]:
            return MediaSignature("OGV (Theora)", "video", ".ogv", "video/ogg", 0.98, "Ogg Theora video")
        if b"\x01vorbis" in data[:128]:
            return MediaSignature("Ogg Vorbis", "audio", ".ogg", "audio/ogg", 0.98, "Vorbis audio in Ogg container")
        return MediaSignature("Ogg Media", "audio", ".ogg", "audio/ogg", 0.90, "Ogg container")

    # Audio: RIFF WAV or Video: RIFF AVI / DivX
    if head.startswith(b"RIFF") and len(head) >= 12:
        riff_type = head[8:12]
        if riff_type == b"WAVE":
            return MediaSignature("WAV", "audio", ".wav", "audio/wav", 0.99, "RIFF WAVE PCM audio")
        if riff_type == b"AVI ":
            return MediaSignature("AVI", "video", ".avi", "video/x-msvideo", 0.99, "RIFF AVI video")

    # Audio: AIFF
    if head.startswith(b"FORM") and len(head) >= 12 and head[8:12] in (b"AIFF", b"AIFC"):
        return MediaSignature("AIFF", "audio", ".aiff", "audio/aiff", 0.99, "Audio Interchange File Format")

    # Audio: APE (Monkey's Audio)
    if head.startswith(b"MAC "):
        return MediaSignature("APE", "audio", ".ape", "audio/ape", 0.98, "Monkey's Audio lossless")

    # Audio: AMR
    if head.startswith(b"#!AMR"):
        return MediaSignature("AMR", "audio", ".amr", "audio/amr", 0.98, "Adaptive Multi-Rate audio")

    # Audio: MIDI
    if head.startswith(b"MThd"):
        return MediaSignature("MIDI", "audio", ".mid", "audio/midi", 0.99, "Standard MIDI sequence")

    # ISO Base Media File Format: MP4, M4A, MOV, 3GP, ALAC
    if len(head) >= 12 and head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"M4A ", b"M4B ", b"M4P "):
            return MediaSignature("M4A / AAC / ALAC", "audio", ".m4a", "audio/mp4", 0.99, f"ISO BMFF audio ({brand.decode('ascii', 'ignore').strip()})")
        if brand in (b"qt  ",):
            return MediaSignature("MOV (QuickTime)", "video", ".mov", "video/quicktime", 0.99, "Apple QuickTime Movie")
        if brand.startswith(b"3gp") or brand.startswith(b"3g2"):
            return MediaSignature("3GP", "video", ".3gp", "video/3gpp", 0.98, "3GPP multimedia container")
        return MediaSignature("MP4", "video", ".mp4", "video/mp4", 0.99, f"ISO BMFF MP4 ({brand.decode('ascii', 'ignore').strip()})")

    # Matroska / WebM (EBML header 0x1A 0x45 0xDF 0xA3)
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        if b"webm" in data[:128].lower():
            return MediaSignature("WebM", "video", ".webm", "video/webm", 0.99, "Matroska WebM video")
        return MediaSignature("MKV (Matroska)", "video", ".mkv", "video/x-matroska", 0.99, "Matroska multimedia container")

    # FLV (Flash Video)
    if head.startswith(b"FLV\x01"):
        return MediaSignature("FLV", "video", ".flv", "video/x-flv", 0.99, "Flash Video container")

    # ASF / WMV / WMA
    if head.startswith(b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9\x00\xaa\x00\x62\xce\x6c"):
        return MediaSignature("WMV / WMA / ASF", "video", ".wmv", "video/x-ms-wmv", 0.97, "Advanced Systems Format")

    # MPEG Program Stream / VOB / MPG
    if head.startswith(b"\x00\x00\x01\xba") or head.startswith(b"\x00\x00\x01\xb3"):
        return MediaSignature("MPEG / VOB", "video", ".mpg", "video/mpeg", 0.96, "MPEG Program Stream")

    # MPEG Transport Stream (sync byte 0x47 every 188 bytes)
    if len(data) >= 377 and data[0] == 0x47 and data[188] == 0x47 and data[376] == 0x47:
        return MediaSignature("MPEG-TS", "video", ".ts", "video/mp2t", 0.97, "MPEG Transport Stream")

    # M2TS (192-byte packets with 0x47 at offset 4)
    if len(data) >= 389 and data[4] == 0x47 and data[196] == 0x47 and data[388] == 0x47:
        return MediaSignature("M2TS", "video", ".m2ts", "video/mp2t", 0.97, "Blu-ray BDAV MPEG-2 Transport Stream")

    # Archives / Compression
    if head.startswith(b"PK\x03\x04"):
        return MediaSignature("ZIP Archive", "archive", ".zip", "application/zip", 0.95, "ZIP archive container")
    if head.startswith(b"\x1f\x8b\x08"):
        return MediaSignature("GZIP Compressed", "archive", ".gz", "application/gzip", 0.95, "GZIP compressed stream")

    # Raw AAC ADTS vs MP3 raw frame sync
    if _has_aac_adts_sync(head):
        return MediaSignature("AAC (ADTS)", "audio", ".aac", "audio/aac", 0.88, "Raw AAC ADTS stream")
    if _has_mp3_frame_sync(head):
        return MediaSignature("MP3", "audio", ".mp3", "audio/mpeg", 0.86, "Raw MPEG Audio Layer III frames")

    return MediaSignature("Unknown", "unknown", ".bin", "application/octet-stream", 0.0, "Unrecognized binary signature")


def is_playable_signature(sig: MediaSignature) -> bool:
    """Return True if signature represents a directly playable audio/video/container format."""
    return sig.media_kind in ("audio", "video", "container") and sig.confidence >= 0.8
