import base64
import io
import zipfile

from emp.document_decoder.crypto_container import (
    DecryptionError,
    decrypt_emp_package,
    encrypt_emp_package,
    explain_unknown_encryption,
)
from emp.document_decoder.pipeline import DocumentMediaPipeline


def test_empenc01_roundtrip_and_wrong_password(tmp_path):
    sample_mp3 = b"ID3\x03\x00\x00\x00\x00\x00\x10" + b"\xff\xfb\x90\x00" + b"\x00" * 64
    pkg = encrypt_emp_package(sample_mp3, password="CorrectHorseBattery", extension=".mp3")

    # Put encrypted package inside a JSON document as Base64
    doc_path = tmp_path / "secret_track.json"
    doc_path.write_text(f'{{"payload": "{base64.b64encode(pkg).decode("ascii")}"}}')

    pipe = DocumentMediaPipeline()
    try:
        report = pipe.inspect(doc_path)
        assert report.has_playable_media
        cand = report.candidates[0]
        assert cand.requires_password is True

        # Wrong password
        bad = pipe.decode_candidate(cand, password="WrongPassword")
        assert bad.success is False
        assert bad.needs_password is True

        # Correct password
        good = pipe.decode_candidate(cand, password="CorrectHorseBattery")
        assert good.success is True
        assert good.signature.format_name == "MP3"
    finally:
        pipe.cleanup()


def test_corrupted_empenc_detected():
    pkg = bytearray(encrypt_emp_package(b"ID3" + b"\x00" * 32, "pw123", ".mp3"))
    pkg[-5] ^= 0xFF  # Flip bit in ciphertext/tag
    try:
        decrypt_emp_package(bytes(pkg), "pw123")
        assert False, "Expected DecryptionError"
    except DecryptionError:
        pass


def test_unknown_encryption_honest_message():
    msg = explain_unknown_encryption()
    assert "cannot decrypt arbitrary ciphertext" in msg
