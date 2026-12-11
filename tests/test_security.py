import zlib
import pytest

from emp.core.security import (
    SecureTempManager,
    SecurityViolationError,
    ensure_non_clobber_path,
    safe_zlib_decompress,
    sanitize_filename,
    validate_safe_path,
    validate_stream_url,
)


def test_path_traversal_blocked(tmp_path):
    base = tmp_path / "sandbox"
    base.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("nope")
    with pytest.raises(SecurityViolationError):
        validate_safe_path(outside, base_dir=base)


def test_decompression_bomb_rejected():
    # 5 MB of zeros compressed to a few KB -> > 50:1 ratio
    bomb = zlib.compress(b"\x00" * (5 * 1024 * 1024), level=9)
    with pytest.raises(SecurityViolationError):
        safe_zlib_decompress(bomb, max_output_bytes=10 * 1024 * 1024, max_ratio=50)


def test_stream_url_validation():
    assert validate_stream_url("https://example.com/live.m3u8")[0] is True
    assert validate_stream_url("rtsp://192.168.1.50:554/stream")[0] is True
    assert validate_stream_url("javascript:alert(1)")[0] is False
    assert validate_stream_url("http://host\r\nInjected: 1")[0] is False


def test_non_clobber_and_temp_cleanup(tmp_path):
    existing = tmp_path / "song.mp3"
    existing.write_bytes(b"123")
    next_p = ensure_non_clobber_path(existing)
    assert next_p.name == "song_1.mp3"
    assert sanitize_filename("../../evil?.mp3") == "____evil_.mp3"

    mgr = SecureTempManager()
    tf = mgr.create_temp_file(b"ID3\x03\x00", suffix=".mp3")
    assert tf.exists()
    mgr.cleanup_all()
    assert not tf.exists()
