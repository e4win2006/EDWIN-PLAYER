import struct
from pathlib import Path

from emp.core.audio_dsp import AudioDSPConfig
from emp.core.conversion_studio import convert_media
from emp.core.edwin_intelligence import EdwinIntelligence
from emp.core.ffprobe_service import find_ffmpeg, probe_media
from emp.core.library_db import LibraryDatabase


def _write_wav(path: Path) -> None:
    sample_rate = 8000
    num_samples = 4000  # 0.5 sec
    data_size = num_samples * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + data_size, b"WAVE",
        b"fmt ", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16,
        b"data", data_size,
    )
    path.write_bytes(header + (b"\x00\x01" * num_samples))


def test_library_playlists_duplicates_and_intelligence(tmp_path):
    media_dir = tmp_path / "media"
    media_dir.mkdir()
    _write_wav(media_dir / "track_a.wav")
    _write_wav(media_dir / "track_a_copy.wav")
    (media_dir / "song.flac").write_bytes(b"fLaC" + b"\x00" * 64)

    db = LibraryDatabase(db_path=tmp_path / "test_emp.db")
    try:
        scanned = db.scan_folder(media_dir)
        assert scanned == 3

        dups = db.find_duplicates()
        assert len(dups) == 1
        assert len(dups[0]) == 2

        pid = db.create_playlist("Chill Mix")
        items = db.list_media()
        db.add_to_playlist(pid, items[0].id)
        assert len(db.get_playlist_items(pid)) == 1

        intel = EdwinIntelligence(db)
        res = intel.query("Show all FLAC files")
        assert len(res.items) == 1
        assert res.items[0].extension == ".flac"

        res_doc = intel.query("Play the audio embedded in this PDF")
        assert res_doc.action == "navigate"
        assert res_doc.action_payload["view"] == "document_decoder"
    finally:
        db.close()


def test_audio_dsp_ffmpeg_filtergraph():
    dsp = AudioDSPConfig()
    dsp.apply_preset("Bass Boost")
    dsp.channel_mode = "mono"
    f = dsp.build_ffmpeg_filter()
    assert "equalizer=f=31" in f
    assert "pan=mono" in f


def test_ffmpeg_real_conversion_and_ffprobe(tmp_path):
    if not find_ffmpeg():
        return
    src = tmp_path / "input.wav"
    _write_wav(src)
    out_dir = tmp_path / "out"
    out_file = convert_media(src, out_dir, "extract_mp3")
    assert out_file.exists()
    meta = probe_media(out_file)
    assert not meta.error
    assert meta.has_audio
    assert meta.audio_streams[0].codec_name == "mp3"
