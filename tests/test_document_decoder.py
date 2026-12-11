import base64
import gzip
import json
import struct
import pymupdf

from emp.document_decoder.pipeline import DocumentMediaPipeline


def _make_valid_wav_bytes() -> bytes:
    """Create a tiny valid 16-bit PCM RIFF WAVE payload."""
    sample_rate = 8000
    num_samples = 800
    data_size = num_samples * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + data_size, b"WAVE",
        b"fmt ", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16,
        b"data", data_size,
    )
    return header + (b"\x00\x01" * num_samples)


def test_txt_base64_and_gzip_layered_decode_and_export(tmp_path):
    wav = _make_valid_wav_bytes()
    gz_b64 = base64.b64encode(gzip.compress(wav)).decode("ascii")
    txt_file = tmp_path / "music.wav.encoded.txt"
    txt_file.write_text(f"Header note\n{gz_b64}\nFooter", encoding="utf-8")

    pipe = DocumentMediaPipeline()
    try:
        report = pipe.inspect(txt_file)
        assert report.has_playable_media
        assert report.candidates[0].signature.format_name == "WAV"
        assert "gzip" in report.candidates[0].encoding_chain

        res = pipe.decode_candidate(report.candidates[0], stem="music")
        assert res.success is True
        assert res.output_bytes == len(wav)

        export_dir = tmp_path / "exports"
        exported = pipe.export_decoded(res.temp_media_path, export_dir, "restored.wav")
        assert exported.exists()
        assert exported.read_bytes() == wav
        # Original document must be untouched
        assert txt_file.exists()
    finally:
        pipe.cleanup()


def test_txt_hex_decode(tmp_path):
    wav = _make_valid_wav_bytes()
    hex_str = wav.hex()
    txt_file = tmp_path / "hex_audio.txt"
    txt_file.write_text(hex_str, encoding="utf-8")

    pipe = DocumentMediaPipeline()
    try:
        report = pipe.inspect(txt_file)
        assert report.has_playable_media
        assert report.candidates[0].encoding_type == "hex"
        res = pipe.decode_candidate(report.candidates[0])
        assert res.success and res.signature.format_name == "WAV"
    finally:
        pipe.cleanup()


def test_pdf_embedded_base64_media_decode(tmp_path):
    wav = _make_valid_wav_bytes()
    b64 = base64.b64encode(wav).decode("ascii")
    pdf_path = tmp_path / "movie_audio.encoded.pdf"

    doc = pymupdf.open()
    page = doc.new_page()
    # Wrap at 72 chars so PDF text extraction preserves it cleanly
    wrapped = "\n".join(b64[i : i + 72] for i in range(0, len(b64), 72))
    page.insert_text((40, 60), f"EMP Embedded Media:\n{wrapped}", fontsize=7)
    doc.save(str(pdf_path))
    doc.close()

    pipe = DocumentMediaPipeline()
    try:
        report = pipe.inspect(pdf_path)
        assert report.has_playable_media
        res = pipe.decode_candidate(report.candidates[0])
        assert res.success is True
        assert res.signature.format_name == "WAV"
    finally:
        pipe.cleanup()


def test_plain_text_not_misclassified_as_media(tmp_path):
    plain = tmp_path / "notes.txt"
    plain.write_text("This is a normal document with no encoded audio or video payloads.\n" * 50)
    pipe = DocumentMediaPipeline()
    try:
        report = pipe.inspect(plain)
        assert report.has_playable_media is False
        assert len(report.candidates) == 0
    finally:
        pipe.cleanup()
