"""Encoding detection and safe multi-layer decoding for Document Media Decoder."""

from __future__ import annotations

import base64
import binascii
import quopri
import re
from dataclasses import dataclass

from emp.core.security import DEFAULT_MAX_DECODED_BYTES, SecurityViolationError, safe_zlib_decompress

DATA_URI_RE = re.compile(
    r"data:(?P<mime>[a-zA-Z0-9/+.-]+)(?:;[a-zA-Z0-9=.-]+)*;base64,(?P<payload>[A-Za-z0-9+/=\s_-]{32,})",
    re.IGNORECASE,
)
BASE64_BLOCK_RE = re.compile(
    r"(?<![A-Za-z0-9+/=_-])((?:[A-Za-z0-9+/_-]{16,}(?:\r?\n[A-Za-z0-9+/_-]{16,})*={0,2})|[A-Za-z0-9+/_-]{48,}={0,2})(?![A-Za-z0-9+/=_-])"
)
HEX_BLOCK_RE = re.compile(r"(?<![0-9A-Fa-f])((?:0x)?[0-9A-Fa-f]{2}(?:[\s:,-]?[0-9A-Fa-f]{2}){23,})(?![0-9A-Fa-f])")
BINARY_BITS_RE = re.compile(r"(?:[01]{8}[\s,]*){24,}")


@dataclass
class DecodedPayload:
    raw_bytes: bytes
    encoding_chain: list[str]
    declared_mime: str = ""
    warnings: list[str] = None

    def __post_init__(self) -> None:
        if self.warnings is None:
            self.warnings = []


def decode_base64_text(text: str) -> bytes:
    """Decode standard or URL-safe Base64 text after stripping whitespace."""
    compact = re.sub(r"\s+", "", text)
    if len(compact) < 16:
        raise ValueError("Payload too short for Base64.")
    # Pad if missing
    rem = len(compact) % 4
    if rem:
        compact += "=" * (4 - rem)
    if "-" in compact or "_" in compact:
        return base64.urlsafe_b64decode(compact)
    return base64.b64decode(compact, validate=True)


def decode_hex_text(text: str) -> bytes:
    """Decode contiguous or delimited hexadecimal bytes."""
    cleaned = re.sub(r"(?:0x|[\s:,-])+", "", text.strip(), flags=re.IGNORECASE)
    if len(cleaned) < 16 or len(cleaned) % 2 != 0:
        raise ValueError("Invalid hexadecimal payload length.")
    return bytes.fromhex(cleaned)


def decode_binary_bits_text(text: str) -> bytes:
    """Decode 8-bit binary ASCII representation ('01001001 ...') into bytes."""
    bits = re.sub(r"[^01]", "", text)
    if len(bits) < 64 or len(bits) % 8 != 0:
        raise ValueError("Invalid binary bitstring length.")
    return bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8))


def unwrap_compression_layers(
    data: bytes,
    max_layers: int = 3,
    max_output_bytes: int = DEFAULT_MAX_DECODED_BYTES,
) -> tuple[bytes, list[str]]:
    """Safely unwrap gzip/zlib layers if present, guarding against decompression bombs."""
    layers: list[str] = []
    current = data
    for _ in range(max_layers):
        if len(current) < 4:
            break
        if current.startswith(b"\x1f\x8b\x08"):
            current = safe_zlib_decompress(current, max_output_bytes=max_output_bytes, wbits=16 + 15)
            layers.append("gzip")
        elif current[0] == 0x78 and current[1] in (0x01, 0x5E, 0x9C, 0xDA):
            try:
                current = safe_zlib_decompress(current, max_output_bytes=max_output_bytes, wbits=15)
                layers.append("zlib")
            except (Exception, SecurityViolationError) as exc:
                if isinstance(exc, SecurityViolationError):
                    raise
                break
        else:
            break
    return current, layers


def try_decode_text_payload(
    text: str,
    encoding_hint: str = "auto",
    max_output_bytes: int = DEFAULT_MAX_DECODED_BYTES,
) -> DecodedPayload:
    """Attempt to decode a text payload using the specified or auto-detected encoding."""
    stripped = text.strip()
    if not stripped:
        raise ValueError("Empty payload.")

    chain: list[str] = []
    declared_mime = ""
    raw: bytes | None = None

    # 1. Data URI
    if encoding_hint in ("auto", "data_uri"):
        m = DATA_URI_RE.search(stripped)
        if m:
            declared_mime = m.group("mime")
            raw = decode_base64_text(m.group("payload"))
            chain.append("data_uri")
            chain.append("base64")

    # 2. Hexadecimal
    if raw is None and encoding_hint in ("auto", "hex"):
        hex_candidate = re.sub(r"(?:0x|[\s:,-])+", "", stripped, flags=re.IGNORECASE)
        if len(hex_candidate) >= 32 and len(hex_candidate) % 2 == 0 and re.fullmatch(r"[0-9A-Fa-f]+", hex_candidate):
            raw = bytes.fromhex(hex_candidate)
            chain.append("hex")

    # 3. Binary bitstring
    if raw is None and encoding_hint in ("auto", "binary_bits"):
        bits_only = re.sub(r"[\s,]+", "", stripped)
        if len(bits_only) >= 64 and len(bits_only) % 8 == 0 and re.fullmatch(r"[01]+", bits_only):
            raw = decode_binary_bits_text(bits_only)
            chain.append("binary_bits")

    # 4. Quoted-Printable -> Base64 or raw
    if raw is None and encoding_hint in ("auto", "quoted_printable") and ("=3D" in stripped or "=\n" in stripped):
        qp_bytes = quopri.decodestring(stripped.encode("utf-8", errors="ignore"))
        try:
            qp_text = qp_bytes.decode("ascii")
            raw = decode_base64_text(qp_text)
            chain.extend(["quoted_printable", "base64"])
        except Exception:
            raw = qp_bytes
            chain.append("quoted_printable")

    # 5. Base64 (standard or URL-safe)
    if raw is None and encoding_hint in ("auto", "base64"):
        try:
            raw = decode_base64_text(stripped)
            chain.append("base64")
        except (binascii.Error, ValueError) as exc:
            raise ValueError(f"Unable to decode payload as Base64/Hex/DataURI: {exc}") from exc

    if raw is None:
        raise ValueError(f"Unsupported encoding hint: {encoding_hint}")

    if len(raw) > max_output_bytes:
        raise SecurityViolationError(f"Decoded payload exceeds {max_output_bytes:,} byte safety limit.")

    unwrapped, comp_layers = unwrap_compression_layers(raw, max_output_bytes=max_output_bytes)
    chain.extend(comp_layers)

    return DecodedPayload(raw_bytes=unwrapped, encoding_chain=chain, declared_mime=declared_mime)
