"""Password-protected media container support for Edwin Media Player.

Supports:
- EMP Encrypted Media Package (EMPENC01): AES-256-GCM + PBKDF2-HMAC-SHA256 (310,000 iterations)
- Standard password-protected ZIP archives (with decompression bomb limits)

For unknown encrypted formats, explicitly reports that the encryption specification
is required rather than claiming a password alone can decrypt arbitrary ciphertext.
"""

from __future__ import annotations

import io
import os
import zipfile
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from emp.core.security import DEFAULT_MAX_DECODED_BYTES, SecurityViolationError, scrub_secret

EMP_MAGIC = b"EMPENC01"
PBKDF2_ITERATIONS = 310_000


class DecryptionError(ValueError):
    """Raised when decryption fails due to wrong password, corruption, or unsupported cipher."""


@dataclass
class DecryptedResult:
    data: bytes
    original_extension: str
    scheme: str


def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    return kdf.derive(password.encode("utf-8"))


def encrypt_emp_package(media_bytes: bytes, password: str, extension: str = ".mp3") -> bytes:
    """Create an authenticated AES-256-GCM EMPENC01 encrypted media package."""
    if not password:
        raise ValueError("Password must not be empty.")
    ext_bytes = (extension if extension.startswith(".") else f".{extension}").encode("utf-8")[:250]
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = bytearray(_derive_key(password, salt))
    try:
        aesgcm = AESGCM(bytes(key))
        aad = EMP_MAGIC + bytes([len(ext_bytes)]) + ext_bytes
        ciphertext = aesgcm.encrypt(nonce, media_bytes, aad)
        return EMP_MAGIC + salt + nonce + bytes([len(ext_bytes)]) + ext_bytes + ciphertext
    finally:
        scrub_secret(key)


def decrypt_emp_package(package_bytes: bytes, password: str) -> DecryptedResult:
    """Decrypt an EMPENC01 package. Detects wrong password or corrupted payload."""
    if not package_bytes.startswith(EMP_MAGIC):
        raise DecryptionError("Not an EMPENC01 encrypted package.")
    if len(package_bytes) < 8 + 16 + 12 + 1 + 16:
        raise DecryptionError("Corrupted or truncated EMPENC01 package.")
    if not password:
        raise DecryptionError("A password is required to decrypt this EMPENC01 package.")

    offset = len(EMP_MAGIC)
    salt = package_bytes[offset : offset + 16]
    offset += 16
    nonce = package_bytes[offset : offset + 12]
    offset += 12
    ext_len = package_bytes[offset]
    offset += 1
    if offset + ext_len + 16 > len(package_bytes):
        raise DecryptionError("Corrupted EMPENC01 header.")
    ext = package_bytes[offset : offset + ext_len].decode("utf-8", errors="replace")
    offset += ext_len
    ciphertext = package_bytes[offset:]

    key = bytearray(_derive_key(password, salt))
    try:
        aesgcm = AESGCM(bytes(key))
        aad = EMP_MAGIC + bytes([ext_len]) + ext.encode("utf-8")
        plaintext = aesgcm.decrypt(nonce, ciphertext, aad)
        return DecryptedResult(data=plaintext, original_extension=ext or ".bin", scheme="EMPENC01 (AES-256-GCM)")
    except InvalidTag as exc:
        raise DecryptionError("Incorrect password or corrupted/tampered encrypted payload.") from exc
    finally:
        scrub_secret(key)


def decrypt_zip_media(
    zip_bytes: bytes,
    password: str | None = None,
    max_output_bytes: int = DEFAULT_MAX_DECODED_BYTES,
) -> DecryptedResult:
    """Safely extract the first media/payload entry from a ZIP archive."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes), "r")
    except zipfile.BadZipFile as exc:
        raise DecryptionError("Corrupted or invalid ZIP archive.") from exc

    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos:
            raise DecryptionError("ZIP archive contains no files.")
        target = infos[0]
        if target.file_size > max_output_bytes:
            raise SecurityViolationError(
                f"ZIP entry '{target.filename}' ({target.file_size:,} bytes) exceeds safety limit."
            )
        pwd_bytes = password.encode("utf-8") if password else None
        try:
            with zf.open(target, "r", pwd=pwd_bytes) as member:
                data = member.read(max_output_bytes + 1)
                if len(data) > max_output_bytes:
                    raise SecurityViolationError("ZIP entry exceeds maximum decoded size limit.")
        except RuntimeError as exc:
            msg = str(exc).lower()
            if "password" in msg or "encrypted" in msg:
                raise DecryptionError("Incorrect password or password required for ZIP archive.") from exc
            raise DecryptionError(f"ZIP extraction failed: {exc}") from exc

        ext = "." + target.filename.rsplit(".", 1)[-1] if "." in target.filename else ".bin"
        return DecryptedResult(data=data, original_extension=ext, scheme="ZIP Archive")


def explain_unknown_encryption() -> str:
    """Honest security explanation for unknown ciphertext."""
    return (
        "This payload appears encrypted or unrecognized, and does not match a known EMPENC01 "
        "or standard ZIP container. EMP cannot decrypt arbitrary ciphertext without knowing "
        "the exact encryption algorithm, key-derivation parameters, and container specification."
    )
