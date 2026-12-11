"""End-to-end Document Media Decoder pipeline: inspect -> decode -> validate -> play / export."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from emp.core.media_signatures import MediaSignature, identify_media_bytes, is_playable_signature
from emp.core.security import (
    SecureTempManager,
    ensure_non_clobber_path,
    sanitize_filename,
)
from emp.document_decoder.analyzer import DetectedCandidate, DocumentScanReport, inspect_document
from emp.document_decoder.crypto_container import (
    DecryptionError,
    decrypt_emp_package,
    decrypt_zip_media,
    explain_unknown_encryption,
)
from emp.document_decoder.encodings import try_decode_text_payload


@dataclass
class DecodedMediaResult:
    success: bool
    temp_media_path: str = ""
    signature: MediaSignature | None = None
    output_bytes: int = 0
    encoding_chain: list[str] | None = None
    error: str = ""
    needs_password: bool = False


class DocumentMediaPipeline:
    """Safely decodes document-embedded media into isolated temp buffers for playback & export."""

    def __init__(self) -> None:
        self._temp_mgr = SecureTempManager(prefix="emp_doc_media_")

    def inspect(
        self,
        document_path: str | Path,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> DocumentScanReport:
        return inspect_document(document_path, progress_cb=progress_cb)

    def decode_candidate(
        self,
        candidate: DetectedCandidate,
        password: str | None = None,
        stem: str = "decoded_media",
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> DecodedMediaResult:
        if progress_cb:
            progress_cb(20, f"Decoding {' -> '.join(candidate.encoding_chain)}...")

        try:
            enc_hint = "base64" if candidate.encoding_type == "pdf_attachment" else "auto"
            decoded = try_decode_text_payload(candidate._payload_text, encoding_hint=enc_hint)
            raw_bytes = decoded.raw_bytes
            chain = list(decoded.encoding_chain)
        except Exception as exc:
            return DecodedMediaResult(success=False, error=f"Decoding failed: {exc}")

        if progress_cb:
            progress_cb(60, "Validating media signature...")

        sig = identify_media_bytes(raw_bytes)

        # Handle encrypted / archive containers
        if sig.media_kind == "encrypted":
            if not password:
                return DecodedMediaResult(
                    success=False,
                    needs_password=True,
                    signature=sig,
                    error="This payload is encrypted (EMPENC01). Please enter the password.",
                )
            try:
                dec = decrypt_emp_package(raw_bytes, password)
                raw_bytes = dec.data
                chain.append(dec.scheme)
                sig = identify_media_bytes(raw_bytes)
            except DecryptionError as exc:
                return DecodedMediaResult(success=False, needs_password=True, signature=sig, error=str(exc))

        elif sig.media_kind == "archive" and sig.extension == ".zip":
            try:
                dec = decrypt_zip_media(raw_bytes, password=password)
                raw_bytes = dec.data
                chain.append(dec.scheme)
                sig = identify_media_bytes(raw_bytes)
            except DecryptionError as exc:
                needs_pwd = "password" in str(exc).lower()
                return DecodedMediaResult(success=False, needs_password=needs_pwd, signature=sig, error=str(exc))

        if not is_playable_signature(sig):
            if sig.media_kind == "unknown":
                return DecodedMediaResult(
                    success=False,
                    signature=sig,
                    error=explain_unknown_encryption(),
                )
            return DecodedMediaResult(
                success=False,
                signature=sig,
                error=f"Decoded data is '{sig.format_name}' which is not a directly playable media format.",
            )

        if progress_cb:
            progress_cb(85, f"Writing validated {sig.format_name} to secure temp buffer...")

        temp_path = self._temp_mgr.create_temp_file(raw_bytes, suffix=sig.extension, stem=stem)

        if progress_cb:
            progress_cb(100, f"Ready to play: {sig.format_name} ({len(raw_bytes):,} bytes)")

        return DecodedMediaResult(
            success=True,
            temp_media_path=str(temp_path),
            signature=sig,
            output_bytes=len(raw_bytes),
            encoding_chain=chain,
        )

    def export_decoded(self, temp_media_path: str | Path, destination_dir: str | Path, filename: str) -> Path:
        """Export decoded media safely without ever overwriting existing files or original documents."""
        src = Path(temp_media_path)
        if not src.exists():
            raise FileNotFoundError("Temporary decoded media file no longer exists.")
        dest_dir = Path(destination_dir).expanduser().resolve()
        dest_dir.mkdir(parents=True, exist_ok=True)
        safe_name = sanitize_filename(filename, "exported_media")
        if not Path(safe_name).suffix and src.suffix:
            safe_name += src.suffix
        target = ensure_non_clobber_path(dest_dir / safe_name)
        target.write_bytes(src.read_bytes())
        return target

    def cleanup(self) -> None:
        self._temp_mgr.cleanup_all()
