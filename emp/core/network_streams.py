"""Network & Streaming Diagnostics, Buffering, and URI Validation."""

from __future__ import annotations

import socket
import time
from dataclasses import dataclass
from urllib.parse import urlparse

from emp.core.ffprobe_service import MediaMetadata, probe_media
from emp.core.security import validate_stream_url


@dataclass
class StreamConfig:
    buffer_ms: int = 2500
    reconnect_attempts: int = 3
    reconnect_delay_ms: int = 1500
    verify_tls: bool = True
    user_agent: str = "EdwinMediaPlayer/1.0"


@dataclass
class StreamDiagnostics:
    url: str
    scheme: str
    host: str
    port: int
    reachable: bool
    latency_ms: float
    stream_protocol: str
    metadata: MediaMetadata | None = None
    error: str = ""


def _default_port(scheme: str) -> int:
    return {
        "http": 80,
        "https": 443,
        "rtsp": 554,
        "rtsps": 322,
        "rtp": 5004,
        "smb": 445,
        "ftp": 21,
        "sftp": 22,
    }.get(scheme, 80)


def diagnose_stream(url: str, timeout_sec: float = 5.0, probe: bool = True) -> StreamDiagnostics:
    """Validate URI, test TCP reachability/latency, and optionally probe stream metadata."""
    ok, msg = validate_stream_url(url)
    if not ok:
        return StreamDiagnostics(
            url=url, scheme="", host="", port=0,
            reachable=False, latency_ms=0.0, stream_protocol="unknown", error=msg,
        )

    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    host = parsed.hostname or ""
    port = parsed.port or _default_port(scheme)

    proto = "HTTP/HTTPS"
    if ".m3u8" in parsed.path.lower():
        proto = "HLS (HTTP Live Streaming)"
    elif ".mpd" in parsed.path.lower():
        proto = "MPEG-DASH"
    elif scheme in ("rtsp", "rtsps"):
        proto = "RTSP / ONVIF"
    elif scheme in ("rtp", "udp", "tcp"):
        proto = f"{scheme.upper()} Stream"
    elif scheme in ("smb", "ftp", "sftp"):
        proto = f"{scheme.upper()} Network Share"

    reachable = False
    latency_ms = 0.0
    err = ""

    if scheme == "file":
        reachable = True
    elif host:
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout_sec):
                reachable = True
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        except OSError as exc:
            err = f"Connection failed to {host}:{port} ({exc})"

    meta = probe_media(url, timeout_sec=8) if (reachable and probe) else None
    return StreamDiagnostics(
        url=url,
        scheme=scheme,
        host=host,
        port=port,
        reachable=reachable,
        latency_ms=latency_ms,
        stream_protocol=proto,
        metadata=meta,
        error=err,
    )
