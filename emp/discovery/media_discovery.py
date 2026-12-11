"""Edwin Media Discovery: Movie/TV parsing, Smart Collections, and Offline NL Discovery."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from emp.core.ffprobe_service import probe_media
from emp.core.library_db import LibraryDatabase, MediaItem

_TV_RE = re.compile(r"^(?P<show>.+?)[.\s_-]+S(?P<season>\d{1,2})E(?P<episode>\d{1,2})\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"^(?P<title>.+?)[.\s_(-]+(?P<year>(?:19|20)\d{2})[)\s._-]*")


@dataclass
class ParsedMediaTitle:
    clean_title: str
    category: str          # "movie", "tv_episode", "music"
    year: str = ""
    season: int = 0
    episode: int = 0


def parse_media_title(filename_or_title: str, media_type: str = "video") -> ParsedMediaTitle:
    """Parse clean movie or TV show/season/episode metadata from a filename."""
    stem = Path(filename_or_title).stem if "." in filename_or_title else filename_or_title
    if media_type == "audio":
        return ParsedMediaTitle(clean_title=stem.replace("_", " ").strip(), category="music")

    m_tv = _TV_RE.match(stem)
    if m_tv:
        show = re.sub(r"[._]+", " ", m_tv.group("show")).strip(" -")
        return ParsedMediaTitle(
            clean_title=show,
            category="tv_episode",
            season=int(m_tv.group("season")),
            episode=int(m_tv.group("episode")),
        )

    m_yr = _YEAR_RE.match(stem)
    if m_yr:
        title = re.sub(r"[._]+", " ", m_yr.group("title")).strip(" -")
        return ParsedMediaTitle(clean_title=title, category="movie", year=m_yr.group("year"))

    return ParsedMediaTitle(clean_title=re.sub(r"[._]+", " ", stem).strip(" -"), category="movie")


class MediaDiscoveryEngine:
    """Offline-first smart collections and natural-language media discovery."""

    def __init__(self, library: LibraryDatabase) -> None:
        self.library = library

    def get_smart_collections(self) -> dict[str, list[MediaItem]]:
        all_items = self.library.list_media()
        unfinished = [i for i in all_items if i.last_position_ms > 0]
        lossless = [i for i in all_items if i.extension.lower() in (".flac", ".alac", ".wav", ".aiff", ".ape")]
        high_res = [i for i in all_items if "4k" in i.resolution.lower() or "8k" in i.resolution.lower()]
        return {
            "Continue Watching": unfinished,
            "Lossless Audio": lossless,
            "4K / 8K Ultra HD": high_res,
        }

    def discover(self, query: str) -> dict[str, Any]:
        ql = query.strip().lower()
        items = self.library.list_media()

        # 1. Unfinished media
        if any(k in ql for k in ("unfinished", "haven't finished", "havent finished", "continue", "resume")):
            matched = [i for i in items if i.last_position_ms > 0]
            return {"summary": f"Found {len(matched)} unfinished media item(s).", "items": matched}

        # 2. DTS / AC3 / EAC3 / Surround audio
        for codec_kw in ("dts", "ac3", "eac3", "truehd", "hevc", "av1", "flac", "opus"):
            if codec_kw in ql:
                matched = []
                for it in items:
                    if codec_kw in it.codec.lower() or codec_kw in it.title.lower():
                        matched.append(it)
                        continue
                    if Path(it.path).exists() and it.media_type == "video":
                        meta = probe_media(it.path)
                        if any(codec_kw in a.codec_name.lower() for a in meta.audio_streams) or any(
                            codec_kw in v.codec_name.lower() for v in meta.video_streams
                        ):
                            matched.append(it)
                return {"summary": f"Found {len(matched)} file(s) matching '{codec_kw.upper()}'.", "items": matched}

        # 3. Embedded subtitles
        if "embedded subtitle" in ql or ("subtitle" in ql and "embedded" in ql):
            matched = []
            for it in items:
                if it.media_type == "video" and Path(it.path).exists():
                    meta = probe_media(it.path)
                    if meta.has_subtitles:
                        matched.append(it)
            return {"summary": f"Found {len(matched)} video(s) containing embedded subtitles.", "items": matched}

        # 4. Language-tagged movies (e.g., Malayalam, Hindi, English, Tamil)
        for lang_name, lang_codes in (
            ("malayalam", ("mal", "ml", "malayalam")),
            ("english", ("eng", "en", "english")),
            ("hindi", ("hin", "hi", "hindi")),
            ("tamil", ("tam", "ta", "tamil")),
        ):
            if lang_name in ql:
                matched = []
                for it in items:
                    hay = f"{it.title} {it.path}".lower()
                    if any(tok in hay for tok in lang_codes):
                        matched.append(it)
                        continue
                    if Path(it.path).exists() and it.media_type == "video":
                        meta = probe_media(it.path)
                        if any(a.language.lower() in lang_codes for a in meta.audio_streams):
                            matched.append(it)
                return {"summary": f"Found {len(matched)} {lang_name.title()} media item(s).", "items": matched}

        # 5. Fallback keyword search
        matched = self.library.list_media(search_query=query)
        return {"summary": f"Found {len(matched)} matching item(s) for '{query}'.", "items": matched}
