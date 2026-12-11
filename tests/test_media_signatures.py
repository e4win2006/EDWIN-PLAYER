from emp.core.media_signatures import identify_media_bytes, is_playable_signature


def test_audio_and_video_magic_bytes():
    assert identify_media_bytes(b"fLaC\x00\x00\x00\x22" + b"\x00" * 16).format_name == "FLAC"
    assert identify_media_bytes(b"ID3\x04\x00" + b"\x00" * 16).format_name == "MP3"
    assert identify_media_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt ").format_name == "WAV"
    assert identify_media_bytes(b"RIFF\x24\x00\x00\x00AVI LIST").format_name == "AVI"
    assert identify_media_bytes(b"OggS\x00\x02" + b"\x00" * 22 + b"OpusHead").format_name == "Opus (Ogg)"
    assert identify_media_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00").format_name == "MP4"
    assert identify_media_bytes(b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00").format_name == "M4A / AAC / ALAC"
    assert identify_media_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 10 + b"webm").format_name == "WebM"
    assert identify_media_bytes(b"\x1a\x45\xdf\xa3" + b"\x00" * 10 + b"matroska").format_name == "MKV (Matroska)"
    assert identify_media_bytes(b"FLV\x01\x05" + b"\x00" * 10).format_name == "FLV"
    assert is_playable_signature(identify_media_bytes(b"fLaC" + b"\x00" * 20)) is True
    assert is_playable_signature(identify_media_bytes(b"RANDOM_TEXT_BYTES_12345")) is False
