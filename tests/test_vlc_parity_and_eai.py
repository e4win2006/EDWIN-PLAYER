import shutil
import subprocess
from pathlib import Path

import pytest

from emp.core.adaptive_intelligence import EdwinAdaptiveIntelligence
from emp.core.ffprobe_service import find_ffmpeg
from emp.core.shortcuts import ShortcutConflictError, ShortcutManager
from emp.ui.bridge import EmpBridge


def _generate_multitrack_mkv(out_mkv: Path) -> None:
    """Use FFmpeg to build a real MKV with 3 audio tracks and 2 embedded SRT subtitle tracks."""
    sub_en = out_mkv.parent / "_tmp_en.srt"
    sub_ml = out_mkv.parent / "_tmp_ml.srt"
    sub_en.write_text("1\n00:00:00,000 --> 00:00:01,500\nHello from Embedded English\n", encoding="utf-8")
    sub_ml.write_text("1\n00:00:00,000 --> 00:00:01,500\nMalayalam Embedded Subtitle\n", encoding="utf-8")

    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "testsrc=duration=2:size=320x180:rate=15",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=554:duration=2",
        "-f", "lavfi", "-i", "sine=frequency=659:duration=2",
        "-i", str(sub_en),
        "-i", str(sub_ml),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-map", "2:a:0",
        "-map", "3:a:0",
        "-map", "4:s:0",
        "-map", "5:s:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-c:s", "srt",
        "-metadata:s:a:0", "language=eng", "-metadata:s:a:0", "title=English Main",
        "-metadata:s:a:1", "language=mal", "-metadata:s:a:1", "title=Malayalam",
        "-metadata:s:a:2", "language=eng", "-metadata:s:a:2", "title=Director Commentary",
        "-metadata:s:s:0", "language=eng", "-metadata:s:s:0", "title=English",
        "-metadata:s:s:1", "language=mal", "-metadata:s:s:1", "title=Malayalam",
        str(out_mkv),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    sub_en.unlink(missing_ok=True)
    sub_ml.unlink(missing_ok=True)


def test_vlc_shortcuts_and_conflict_detection(tmp_path):
    mgr = ShortcutManager(config_path=tmp_path / "shortcuts.json")
    assert mgr.profile == "VLC Classic"
    assert mgr.get_key("play_pause") == "Space"
    assert mgr.get_key("toggle_subtitles") == "V"
    assert mgr.get_key("cycle_audio") == "B"
    assert mgr.get_key("sub_delay_down") == "J"
    assert mgr.get_key("sub_delay_up") == "K"
    assert mgr.resolve_action("B") == "cycle_audio"

    with pytest.raises(ShortcutConflictError):
        mgr.set_binding("stop", "Space", allow_override=False)

    mgr.set_binding("stop", "X", allow_override=False)
    assert mgr.profile == "Custom"
    assert mgr.get_key("stop") == "X"

    mgr.reset_to_profile("VLC Classic")
    assert mgr.get_key("stop") == "S"


def test_eai_preference_learning_and_hardware_profile(tmp_path):
    eai = EdwinAdaptiveIntelligence(db_path=tmp_path / "eai.db")
    try:
        hw = eai.profile_hardware()
        assert hw.cpu_cores_logical >= 1
        assert hw.total_ram_gb > 0

        audio_tracks = [
            {"index": 0, "language": "eng", "languageLabel": "ENG"},
            {"index": 1, "language": "mal", "languageLabel": "MAL"},
        ]

        # Single observation should NOT override default (anti-noise guard)
        eai.observe("audio_language", "mal")
        idx, _ = eai.select_preferred_audio_track(audio_tracks)
        assert idx is None

        # Second consistent observation learns preference
        eai.observe("audio_language", "mal")
        idx, reason = eai.select_preferred_audio_track(audio_tracks)
        assert idx == 1
        assert "MAL" in reason

        # Manual mode never auto-selects
        eai.set_mode("Manual")
        idx_m, _ = eai.select_preferred_audio_track(audio_tracks)
        assert idx_m is None
    finally:
        eai.close()


def test_multitrack_mkv_enumeration_and_eai_bridge(tmp_path):
    if not find_ffmpeg():
        pytest.skip("ffmpeg not available")
    mkv = tmp_path / "movie.mkv"
    _generate_multitrack_mkv(mkv)
    ext_sub = tmp_path / "movie.en.srt"
    ext_sub.write_text("1\n00:00:00,000 --> 00:00:01,500\nExternal SRT\n", encoding="utf-8")

    bridge = EmpBridge(db_path=tmp_path / "emp.db")
    try:
        info = bridge.inspectMediaFile(str(mkv))
        assert len(info["audioTracks"]) == 3
        assert info["audioTracks"][1]["language"] == "mal"
        assert len(info["subtitleTracks"]) == 3  # 2 embedded + 1 external
        assert info["subtitleTracks"][0]["kind"] == "embedded"
        assert info["subtitleTracks"][2]["kind"] == "external"

        # Teach EAI Malayalam audio preference
        bridge.observePreference("audio_language", "mal")
        bridge.observePreference("audio_language", "mal")
        info2 = bridge.inspectMediaFile(str(mkv))
        assert info2["recommendedAudioIndex"] == 1
        assert "MAL" in info2["eaiNote"]
    finally:
        bridge.shutdown()
