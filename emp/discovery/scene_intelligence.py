"""Scene Intelligence: Opt-in FFmpeg Scene Detection, Thumbnails & Timestamp Search."""

from __future__ import annotations

import re
import sqlite3
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from emp.core.conversion_studio import extract_thumbnail
from emp.core.ffprobe_service import find_ffmpeg


@dataclass
class SceneEntry:
    video_path: str
    scene_index: int
    timestamp_sec: float
    label: str
    transcript: str
    thumbnail_path: str


class SceneIntelligenceEngine:
    """Opt-in scene indexing and timestamp search (never runs without user permission)."""

    def __init__(self, db_path: str | Path | None = None, cache_dir: str | Path | None = None) -> None:
        if db_path is None:
            app_dir = Path.home() / ".edwin_media_player"
            app_dir.mkdir(parents=True, exist_ok=True)
            db_path = app_dir / "emp_scenes.db"
        self.db_path = str(db_path)
        self.cache_dir = Path(cache_dir) if cache_dir else (Path.home() / ".edwin_media_player" / "scene_thumbs")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS scene_index (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_path TEXT NOT NULL,
                scene_index INTEGER NOT NULL,
                timestamp_sec REAL NOT NULL,
                label TEXT DEFAULT '',
                transcript TEXT DEFAULT '',
                thumbnail_path TEXT DEFAULT '',
                indexed_at REAL NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def analyze_video_scenes(
        self,
        video_path: str | Path,
        threshold: float = 0.3,
        max_scenes: int = 12,
        extract_thumbs: bool = True,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> list[SceneEntry]:
        """Explicitly analyze a video for scene transitions using FFmpeg."""
        src = Path(video_path).expanduser().resolve()
        if not src.exists():
            raise FileNotFoundError(f"Video not found: {src}")
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise RuntimeError("FFmpeg not found on PATH.")

        if progress_cb:
            progress_cb(15, f"Detecting scenes in {src.name}...")

        cmd = [
            ffmpeg, "-hide_banner", "-i", str(src),
            "-vf", f"select='gt(scene,{threshold})',showinfo",
            "-f", "null", "-",
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")

        pts_re = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")
        timestamps: list[float] = [0.0]
        for line in proc.stderr.splitlines():
            if "showinfo" in line:
                m = pts_re.search(line)
                if m:
                    ts = round(float(m.group(1)), 2)
                    if ts - timestamps[-1] >= 0.8:
                        timestamps.append(ts)
            if len(timestamps) >= max_scenes:
                break

        # Clear old index for this video
        self._conn.execute("DELETE FROM scene_index WHERE video_path = ?", (str(src),))
        entries: list[SceneEntry] = []

        for idx, ts in enumerate(timestamps):
            if progress_cb:
                pct = 25 + int(70 * (idx + 1) / max(len(timestamps), 1))
                progress_cb(pct, f"Indexing scene {idx + 1}/{len(timestamps)}...")
            thumb_path = ""
            if extract_thumbs:
                try:
                    t_file = self.cache_dir / f"{src.stem}_scene_{idx}_{int(ts * 10)}.png"
                    saved = extract_thumbnail(src, t_file, timestamp_sec=ts)
                    thumb_path = str(saved)
                except Exception:
                    thumb_path = ""

            label = f"Scene {idx + 1} @ {ts:.1f}s"
            self._conn.execute(
                """
                INSERT INTO scene_index(video_path, scene_index, timestamp_sec, label, transcript, thumbnail_path, indexed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (str(src), idx, ts, label, "", thumb_path, time.time()),
            )
            entries.append(
                SceneEntry(
                    video_path=str(src),
                    scene_index=idx,
                    timestamp_sec=ts,
                    label=label,
                    transcript="",
                    thumbnail_path=thumb_path,
                )
            )
        self._conn.commit()
        if progress_cb:
            progress_cb(100, f"Indexed {len(entries)} scene(s).")
        return entries

    def annotate_scene(self, video_path: str | Path, scene_index: int, label: str = "", transcript: str = "") -> None:
        """Attach searchable transcript or semantic label to an indexed scene."""
        src = str(Path(video_path).expanduser().resolve())
        self._conn.execute(
            "UPDATE scene_index SET label = COALESCE(NULLIF(?, ''), label), transcript = ? WHERE video_path = ? AND scene_index = ?",
            (label, transcript, src, scene_index),
        )
        self._conn.commit()

    def search_scenes(self, query: str) -> list[SceneEntry]:
        q = f"%{query.strip()}%"
        rows = self._conn.execute(
            """
            SELECT * FROM scene_index
            WHERE label LIKE ? OR transcript LIKE ? OR video_path LIKE ?
            ORDER BY video_path, timestamp_sec ASC
            """,
            (q, q, q),
        ).fetchall()
        return [
            SceneEntry(
                video_path=r["video_path"],
                scene_index=r["scene_index"],
                timestamp_sec=r["timestamp_sec"],
                label=r["label"],
                transcript=r["transcript"],
                thumbnail_path=r["thumbnail_path"],
            )
            for r in rows
        ]
