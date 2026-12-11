from emp.core.subtitle_engine import (
    discover_subtitles_for_media,
    load_subtitle_file,
    parse_ass_ssa,
    parse_srt_or_vtt,
)


def test_srt_and_delay_sync(tmp_path):
    srt = tmp_path / "movie.srt"
    srt.write_text(
        "1\n00:00:01,000 --> 00:00:03,000\nHello Edwin!\n\n"
        "2\n00:00:04,500 --> 00:00:06,000\nBeyond Playback.\n",
        encoding="utf-8",
    )
    track = load_subtitle_file(srt)
    assert len(track.cues) == 2
    assert track.active_text_at(1500) == "Hello Edwin!"
    track.style.delay_ms = 500
    assert track.active_text_at(1200) == ""
    assert track.active_text_at(1600) == "Hello Edwin!"


def test_vtt_and_ass_parsing():
    vtt = "WEBVTT\n\n00:00:00.500 --> 00:00:02.000\n<i>Liquid Glass</i>"
    cues = parse_srt_or_vtt(vtt)
    assert len(cues) == 1
    assert cues[0].text == "Liquid Glass"

    ass = "Dialogue: 0,0:00:01.00,0:00:03.50,Default,,0,0,0,,{\\b1}Line1\\NLine2"
    acues = parse_ass_ssa(ass)
    assert len(acues) == 1
    assert acues[0].text == "Line1\nLine2"


def test_subtitle_discovery(tmp_path):
    vid = tmp_path / "demo.mp4"
    vid.write_bytes(b"")
    sub = tmp_path / "demo.en.srt"
    sub.write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n")
    found = discover_subtitles_for_media(vid)
    assert len(found) == 1
    assert found[0].name == "demo.en.srt"
