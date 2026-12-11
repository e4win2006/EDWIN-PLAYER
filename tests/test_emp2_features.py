import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from emp.core.adaptive_intelligence import EdwinAdaptiveIntelligence
from emp.core.audio_dsp import AudioDSPConfig
from emp.core.library_db import LibraryDatabase
from emp.discovery.media_discovery import MediaDiscoveryEngine, parse_media_title
from emp.discovery.scene_intelligence import SceneIntelligenceEngine
from emp.ecosystem.continuity import export_sync_bundle, import_sync_bundle
from emp.ecosystem.media_server import EmpMediaServer
from emp.studio.audio_intelligence import analyze_audio_profile, build_dialogue_enhancement_filter
from emp.studio.video_enhancer import VideoEnhancementConfig, render_comparison_frames


def _make_sample_video(path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=duration=1.5:size=320x180:rate=15",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            str(path),
        ],
        check=True, capture_output=True,
    )


def test_media_discovery_and_title_parsing(tmp_path):
    p1 = parse_media_title("Interstellar.2014.1080p.mkv")
    assert p1.clean_title == "Interstellar" and p1.year == "2014" and p1.category == "movie"
    p2 = parse_media_title("Severance.S02E03.2160p.mkv")
    assert p2.clean_title == "Severance" and p2.season == 2 and p2.episode == 3 and p2.category == "tv_episode"

    db = LibraryDatabase(db_path=tmp_path / "disc.db")
    try:
        vid = tmp_path / "Malayalam_Movie_2024.mp4"
        _make_sample_video(vid)
        db.scan_folder(tmp_path)
        db.record_playback(vid, position_ms=4500)

        disc = MediaDiscoveryEngine(db)
        unfinished = disc.discover("Show movies I haven't finished")
        assert len(unfinished["items"]) == 1

        mal = disc.discover("Find all Malayalam movies")
        assert len(mal["items"]) == 1
    finally:
        db.close()


def test_scene_intelligence_opt_in_and_search(tmp_path):
    vid = tmp_path / "scene_test.mp4"
    _make_sample_video(vid)
    eng = SceneIntelligenceEngine(db_path=tmp_path / "scenes.db", cache_dir=tmp_path / "thumbs")
    try:
        scenes = eng.analyze_video_scenes(vid, max_scenes=5)
        assert len(scenes) >= 1
        assert Path(scenes[0].thumbnail_path).exists()
        eng.annotate_scene(vid, 0, transcript="character enters the building")
        hits = eng.search_scenes("building")
        assert len(hits) == 1
    finally:
        eng.close()


def test_video_enhancement_and_audio_intelligence(tmp_path):
    vid = tmp_path / "enh_test.mp4"
    _make_sample_video(vid)
    cfg = VideoEnhancementConfig(denoise=True, sharpen=True, brightness=0.05, contrast=1.1)
    orig, enh = render_comparison_frames(vid, tmp_path / "cmp", cfg, timestamp_sec=0.5)
    assert orig.exists() and enh.exists()

    rep = analyze_audio_profile(vid)
    assert rep.channels >= 1
    assert "Profile:" in rep.summary
    assert "acompressor" in build_dialogue_enhancement_filter(True, True)


def test_continuity_sync_and_emp_media_server(tmp_path):
    vid = tmp_path / "stream_item.mp4"
    _make_sample_video(vid)

    db1 = LibraryDatabase(db_path=tmp_path / "db1.db")
    eai1 = EdwinAdaptiveIntelligence(db_path=tmp_path / "eai1.db")
    dsp1 = AudioDSPConfig()
    dsp1.apply_preset("Cinema")
    db1.scan_folder(tmp_path)
    db1.record_playback(vid, position_ms=1234)
    eai1.observe("audio_language", "mal")

    bundle = export_sync_bundle(tmp_path / "sync.json", db1, eai1, dsp1)
    assert bundle.exists()

    # Import into fresh instance
    db2 = LibraryDatabase(db_path=tmp_path / "db2.db")
    eai2 = EdwinAdaptiveIntelligence(db_path=tmp_path / "eai2.db")
    dsp2 = AudioDSPConfig()
    db2.scan_folder(tmp_path)
    merged = import_sync_bundle(bundle, db2, eai2, dsp2)
    assert merged["updated_positions"] == 1
    assert dsp2.preset_name == "Cinema"

    # Test EMP Media Server auth + 206 Partial Content range streaming
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    srv = EmpMediaServer(db1, host="127.0.0.1", port=0)
    base = srv.start()
    try:
        try:
            opener.open(f"{base}/api/library")
            assert False, "Expected 401 Unauthorized"
        except urllib.error.HTTPError as e:
            assert e.code == 401

        with opener.open(f"{base}/api/library?token={srv.auth_token}") as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert "stream_item" in body

        items = db1.list_media()
        req = urllib.request.Request(
            f"{base}/stream/{items[0].id}?token={srv.auth_token}",
            headers={"Range": "bytes=0-127"},
        )
        with opener.open(req) as resp:
            assert resp.status == 206
            assert len(resp.read()) == 128
    finally:
        srv.stop()
        db1.close()
        db2.close()
        eai1.close()
        eai2.close()
