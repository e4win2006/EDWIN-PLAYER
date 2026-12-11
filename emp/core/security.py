"""Security, sandboxing, and untrusted-input safeguards for Edwin Media Player.

Every document, archive, encoded payload, and media stream is treated as untrusted input.
Never execute extracted content. Enforce strict size, memory, and path boundaries.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import zlib
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

# Hard safety limits to prevent DoS, memory exhaustion, and decompression bombs
DEFAULT_MAX_DOCUMENT_BYTES = 128 * 1024 * 1024       # 128 MB max document input
DEFAULT_MAX_DECODED_BYTES = 512 * 1024 * 1024        # 512 MB max decoded media payload in memory/temp
DEFAULT_MAX_DECOMPRESSION_RATIO = 50                 # Reject > 50:1 compression expansion
DEFAULT_MAX_PDF_PAGES = 2000                         # Guard against malformed PDF page trees
DEFAULT_MAX_PDF_OBJECTS = 50000

SAFE_STREAM_SCHEMES = frozenset({
    "http", "https", "rtsp", "rtsps", "rtp", "udp", "tcp",
    "smb", "ftp", "sftp", "mms", "mmsh", "file",
})


class SecurityViolationError(ValueError):
    """Raised when an untrusted input violates EMP security boundaries."""


def validate_safe_path(target_path: str | Path, base_dir: str | Path | None = None) -> Path:
    """Resolve a path and prevent directory traversal outside base_dir if provided."""
    resolved = Path(target_path).expanduser().resolve()
    if base_dir is not None:
        base_resolved = Path(base_dir).expanduser().resolve()
        try:
            resolved.relative_to(base_resolved)
        except ValueError as exc:
            raise SecurityViolationError(
                f"Path traversal blocked: '{resolved}' escapes '{base_resolved}'"
            ) from exc
    return resolved


def sanitize_filename(name: str, fallback: str = "media_output") -> str:
    """Strip path separators, traversal sequences, control characters, and reserved names."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    cleaned = re.sub(r"\.\.+", "_", cleaned).strip(". ")
    if not cleaned:
        return fallback
    return cleaned[:200]


def ensure_non_clobber_path(dest_path: Path) -> Path:
    """Never silently overwrite existing files; generate a unique suffix if needed."""
    if not dest_path.exists():
        return dest_path
    stem = dest_path.stem
    suffix = dest_path.suffix
    parent = dest_path.parent
    counter = 1
    while True:
        candidate = parent / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def check_file_size_limit(path: str | Path, max_bytes: int = DEFAULT_MAX_DOCUMENT_BYTES) -> int:
    """Verify file exists, is a regular file, and does not exceed max_bytes."""
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"File not found: {p}")
    size = p.stat().st_size
    if size > max_bytes:
        raise SecurityViolationError(
            f"File '{p.name}' ({size:,} bytes) exceeds maximum allowed limit ({max_bytes:,} bytes)."
        )
    return size


def safe_zlib_decompress(
    data: bytes,
    max_output_bytes: int = DEFAULT_MAX_DECODED_BYTES,
    max_ratio: int = DEFAULT_MAX_DECOMPRESSION_RATIO,
    wbits: int = zlib.MAX_WBITS | 32,
) -> bytes:
    """Decompress zlib/gzip/raw-deflate data with streaming bomb protection."""
    if not data:
        return b""
    decomp = zlib.decompressobj(wbits)
    chunks: list[bytes] = []
    total = 0
    chunk_size = 65536
    offset = 0
    input_len = max(len(data), 1)

    while offset < len(data):
        block = data[offset : offset + chunk_size]
        offset += chunk_size
        out = decomp.decompress(block, max_output_bytes - total + 1)
        total += len(out)
        if total > max_output_bytes:
            raise SecurityViolationError(
                f"Decompression aborted: output exceeds {max_output_bytes:,} bytes."
            )
        if total > input_len * max_ratio and total > 1024 * 1024:
            raise SecurityViolationError(
                f"Potential decompression bomb detected (ratio > {max_ratio}:1)."
            )
        chunks.append(out)

    tail = decomp.flush()
    total += len(tail)
    if total > max_output_bytes:
        raise SecurityViolationError(
            f"Decompression aborted: output exceeds {max_output_bytes:,} bytes."
        )
    chunks.append(tail)
    return b"".join(chunks)


def validate_stream_url(url: str) -> tuple[bool, str]:
    """Validate a network stream URI against allowed schemes and basic injection checks."""
    if not url or not isinstance(url, str):
        return False, "Empty stream URL."
    if any(ch in url for ch in ("\r", "\n", "\x00")):
        return False, "Invalid control characters in URL."
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "").lower()
    if scheme not in SAFE_STREAM_SCHEMES:
        return False, f"Unsupported or unsafe URI scheme '{scheme}'."
    if scheme != "file" and not parsed.netloc:
        return False, "Missing host in network stream URL."
    return True, "OK"


class SecureTempManager:
    """Manages isolated temporary files for decoded media with guaranteed cleanup."""

    def __init__(self, prefix: str = "emp_sandbox_") -> None:
        self._root = Path(tempfile.mkdtemp(prefix=prefix))
        self._tracked: list[Path] = []

    @property
    def root(self) -> Path:
        return self._root

    def create_temp_file(self, data: bytes, suffix: str = ".bin", stem: str = "decoded") -> Path:
        safe_stem = sanitize_filename(stem, "decoded")
        safe_suffix = suffix if suffix.startswith(".") else f".{suffix}"
        fd, raw_path = tempfile.mkstemp(prefix=f"{safe_stem}_", suffix=safe_suffix, dir=self._root)
        path = Path(raw_path)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        self._tracked.append(path)
        return path

    def cleanup_file(self, path: str | Path) -> None:
        p = Path(path)
        if p.exists():
            p.unlink(missing_ok=True)
        self._tracked = [t for t in self._tracked if t != p]

    def cleanup_all(self) -> None:
        shutil.rmtree(self._root, ignore_errors=True)
        self._tracked.clear()


def scrub_secret(buf: bytearray | None) -> None:
    """Best-effort zeroing of mutable secret bytearrays in memory."""
    if buf is None:
        return
    for i in range(len(buf)):
        buf[i] = 0
