"""Document inspection and encoded payload extraction for TXT, PDF, HTML, XML, JSON, MD, CSV."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pymupdf

from emp.core.media_signatures import MediaSignature, identify_media_bytes
from emp.core.security import (
    DEFAULT_MAX_DECODED_BYTES,
    DEFAULT_MAX_DOCUMENT_BYTES,
    DEFAULT_MAX_PDF_PAGES,
    check_file_size_limit,
)
from emp.document_decoder.encodings import (
    BASE64_BLOCK_RE,
    BINARY_BITS_RE,
    DATA_URI_RE,
    HEX_BLOCK_RE,
    try_decode_text_payload,
)


@dataclass
class DetectedCandidate:
    candidate_id: str
    source_location: str
    encoding_type: str
    encoding_chain: list[str]
    raw_text_snippet: str
    estimated_bytes: int
    signature: MediaSignature
    requires_password: bool = False
    is_valid_media: bool = False
    _payload_text: str = field(default="", repr=False)


@dataclass
class DocumentScanReport:
    document_path: str
    document_type: str
    file_size_bytes: int
    text_preview: str
    candidates: list[DetectedCandidate] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    error: str = ""

    @property
    def has_playable_media(self) -> bool:
        return any(c.is_valid_media or c.requires_password for c in self.candidates)


def _extract_candidates_from_text(
    text: str,
    location_prefix: str,
    max_candidates: int = 12,
) -> list[DetectedCandidate]:
    """Scan text for Data URIs, Base64 blocks, Hex blocks, and Binary bitstrings."""
    found: list[DetectedCandidate] = []
    seen_snippets: set[str] = set()

    def _register(raw_match: str, enc_hint: str, loc: str) -> None:
        if len(found) >= max_candidates:
            return
        key = raw_match[:80]
        if key in seen_snippets:
            return
        seen_snippets.add(key)

        try:
            decoded = try_decode_text_payload(raw_match, encoding_hint=enc_hint, max_output_bytes=DEFAULT_MAX_DECODED_BYTES)
        except Exception:
            return

        if len(decoded.raw_bytes) < 16:
            return

        sig = identify_media_bytes(decoded.raw_bytes)
        requires_pwd = sig.media_kind in ("encrypted", "archive")
        is_valid = sig.media_kind in ("audio", "video", "container") and sig.confidence >= 0.8

        # Avoid false positives on random ASCII prose that happens to be valid base64
        if not is_valid and not requires_pwd:
            return

        found.append(
            DetectedCandidate(
                candidate_id=f"cand_{len(found) + 1}",
                source_location=loc,
                encoding_type=decoded.encoding_chain[0] if decoded.encoding_chain else enc_hint,
                encoding_chain=decoded.encoding_chain,
                raw_text_snippet=raw_match[:120].replace("\n", " "),
                estimated_bytes=len(decoded.raw_bytes),
                signature=sig,
                requires_password=requires_pwd,
                is_valid_media=is_valid,
                _payload_text=raw_match,
            )
        )

    for idx, m in enumerate(DATA_URI_RE.finditer(text), 1):
        _register(m.group(0), "data_uri", f"{location_prefix}:data_uri#{idx}")

    for idx, m in enumerate(HEX_BLOCK_RE.finditer(text), 1):
        _register(m.group(1), "hex", f"{location_prefix}:hex#{idx}")

    for idx, m in enumerate(BASE64_BLOCK_RE.finditer(text), 1):
        _register(m.group(1), "base64", f"{location_prefix}:base64#{idx}")

    for idx, m in enumerate(BINARY_BITS_RE.finditer(text), 1):
        _register(m.group(0), "binary_bits", f"{location_prefix}:bits#{idx}")

    return found


def _extract_from_json(raw_text: str) -> str:
    """Flatten string values in JSON to make embedded payloads easy to scan."""
    try:
        obj = json.loads(raw_text)
    except Exception:
        return raw_text

    strings: list[str] = []

    def _walk(node: object) -> None:
        if isinstance(node, str) and len(node) >= 32:
            strings.append(node)
        elif isinstance(node, dict):
            for v in node.values():
                _walk(v)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(obj)
    return "\n".join(strings) if strings else raw_text


def inspect_document(
    path: str | Path,
    progress_cb: Callable[[int, str], None] | None = None,
) -> DocumentScanReport:
    """Safely inspect a document (TXT, PDF, HTML, XML, JSON, MD, CSV) for encoded media."""
    p = Path(path)
    try:
        size = check_file_size_limit(p, DEFAULT_MAX_DOCUMENT_BYTES)
    except Exception as exc:
        return DocumentScanReport(
            document_path=str(p),
            document_type=p.suffix.lower() or "unknown",
            file_size_bytes=0,
            text_preview="",
            error=str(exc),
        )

    ext = p.suffix.lower()
    warnings: list[str] = []
    candidates: list[DetectedCandidate] = []
    preview_text = ""

    if progress_cb:
        progress_cb(15, f"Inspecting {p.name}...")

    if ext == ".pdf":
        try:
            doc = pymupdf.open(str(p))
        except Exception as exc:
            return DocumentScanReport(
                document_path=str(p),
                document_type="pdf",
                file_size_bytes=size,
                text_preview="",
                error=f"Malformed or unreadable PDF: {exc}",
            )

        with doc:
            if doc.is_encrypted:
                return DocumentScanReport(
                    document_path=str(p),
                    document_type="pdf",
                    file_size_bytes=size,
                    text_preview="",
                    warnings=["PDF document itself is encrypted/password-protected."],
                )
            page_count = min(len(doc), DEFAULT_MAX_PDF_PAGES)
            if len(doc) > DEFAULT_MAX_PDF_PAGES:
                warnings.append(f"PDF truncated at {DEFAULT_MAX_PDF_PAGES} pages for safety.")

            page_texts: list[str] = []
            for i in range(page_count):
                if progress_cb and i % 10 == 0:
                    pct = 15 + int(65 * (i + 1) / max(page_count, 1))
                    progress_cb(pct, f"Scanning PDF page {i + 1}/{page_count}...")
                txt = doc[i].get_text("text") or ""
                if i < 3:
                    page_texts.append(txt)
                cands = _extract_candidates_from_text(txt, f"pdf_page_{i + 1}")
                candidates.extend(cands)

            # Also check PDF embedded files (attachments) safely without executing
            try:
                emb_names = doc.embfile_names()
                for name in emb_names[:10]:
                    raw_emb = doc.embfile_get(name)
                    sig = identify_media_bytes(raw_emb)
                    if sig.media_kind in ("audio", "video", "container", "encrypted", "archive"):
                        import base64
                        b64 = base64.b64encode(raw_emb).decode("ascii")
                        candidates.append(
                            DetectedCandidate(
                                candidate_id=f"cand_{len(candidates) + 1}",
                                source_location=f"pdf_embedded_file:{name}",
                                encoding_type="pdf_attachment",
                                encoding_chain=["pdf_attachment"],
                                raw_text_snippet=f"[Embedded PDF object: {name} ({len(raw_emb):,} bytes)]",
                                estimated_bytes=len(raw_emb),
                                signature=sig,
                                requires_password=sig.media_kind in ("encrypted", "archive"),
                                is_valid_media=sig.media_kind in ("audio", "video", "container"),
                                _payload_text=b64,
                            )
                        )
            except Exception:
                pass

            preview_text = "\n".join(page_texts)[:1500]
    else:
        # Text-based documents: TXT, HTML, XML, JSON, MD, CSV, etc.
        raw_text = p.read_text(encoding="utf-8", errors="replace")
        preview_text = raw_text[:1500]
        scan_text = _extract_from_json(raw_text) if ext == ".json" else raw_text
        if progress_cb:
            progress_cb(50, "Scanning text for encoded media signatures...")
        candidates = _extract_candidates_from_text(scan_text, ext.lstrip(".") or "txt")

    if progress_cb:
        progress_cb(100, f"Scan complete: {len(candidates)} media payload(s) detected.")

    return DocumentScanReport(
        document_path=str(p),
        document_type=ext.lstrip(".") or "txt",
        file_size_bytes=size,
        text_preview=preview_text,
        candidates=candidates,
        warnings=warnings,
    )
