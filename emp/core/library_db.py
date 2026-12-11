"""SQLite-backed Smart Media Library, Watch History, Playlists, and Duplicate Detection."""

from __future__ import annotations

import hashlib
import os
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from emp.core.ffprobe_service import probe_media

VIDEO_EXTS = frozenset({
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".mpeg",
    ".mpg", ".ts", ".m2ts", ".3gp", ".vob", ".ogv", ".asf", ".divx",
})
AUDIO_EXTS = frozenset({
    ".mp3", ".flac", ".wav", ".aac", ".m4a", ".ogg", ".opus",
    ".wma", ".alac", ".aiff", ".ape", ".amr", ".mid", ".midi",
})
ALL_MEDIA_EXTS = VIDEO_EXTS | AUDIO_EXTS


@dataclass
class MediaItem:
    id: int
    path: str
    title: str
    media_type: str        # "video", "audio"
    extension: str
    size_bytes: int
    duration_sec: float
    artist: str = ""
    album: str = ""
    codec: str = ""
    resolution: str = ""
    is_favorite: bool = False
    last_position_ms: int = 0
    play_count: int = 0
    last_played_at: float = 0.0
    file_hash: str = ""
    has_encoded_hint: bool = False


class LibraryDatabase:
    """Offline-first SQLite media library with FTS-style search and resume tracking."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            app_dir = Path.home() / ".edwin_media_player"
            app_dir.mkdir(parents=True, exist_ok=True)
            db_path = app_dir / "emp_library.db"
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS media_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                media_type TEXT NOT NULL,
                extension TEXT NOT NULL,
                size_bytes INTEGER DEFAULT 0,
                duration_sec REAL DEFAULT 0.0,
                artist TEXT DEFAULT '',
                album TEXT DEFAULT '',
                codec TEXT DEFAULT '',
                resolution TEXT DEFAULT '',
                is_favorite INTEGER DEFAULT 0,
                last_position_ms INTEGER DEFAULT 0,
                play_count INTEGER DEFAULT 0,
                last_played_at REAL DEFAULT 0.0,
                file_hash TEXT DEFAULT '',
                has_encoded_hint INTEGER DEFAULT 0,
                added_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS playlists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                created_at REAL NOT NULL
            );

            CREATE TABLE IF NOT EXISTS playlist_items (
                playlist_id INTEGER NOT NULL,
                media_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                PRIMARY KEY (playlist_id, media_id),
                FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
                FOREIGN KEY (media_id) REFERENCES media_items(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS library_folders (
                path TEXT PRIMARY KEY,
                added_at REAL NOT NULL
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    @staticmethod
    def _fast_file_hash(path: Path) -> str:
        """Compute a fast partial+size SHA-256 fingerprint for duplicate detection."""
        h = hashlib.sha256()
        size = path.stat().st_size
        h.update(str(size).encode("ascii"))
        with path.open("rb") as f:
            h.update(f.read(65536))
            if size > 131072:
                f.seek(-65536, os.SEEK_END)
                h.update(f.read(65536))
        return h.hexdigest()

    def add_folder(self, folder_path: str | Path) -> None:
        p = str(Path(folder_path).expanduser().resolve())
        self._conn.execute(
            "INSERT OR IGNORE INTO library_folders(path, added_at) VALUES (?, ?)",
            (p, time.time()),
        )
        self._conn.commit()

    def get_folders(self) -> list[str]:
        rows = self._conn.execute("SELECT path FROM library_folders ORDER BY added_at DESC").fetchall()
        return [r["path"] for r in rows]

    def scan_folder(self, folder_path: str | Path, deep_probe: bool = False) -> int:
        """Scan a user-authorized folder for supported audio/video files."""
        root = Path(folder_path).expanduser().resolve()
        if not root.exists() or not root.is_dir():
            return 0
        self.add_folder(root)
        added = 0
        for dirpath, _, filenames in os.walk(root):
            for fname in filenames:
                fp = Path(dirpath) / fname
                ext = fp.suffix.lower()
                if ext not in ALL_MEDIA_EXTS:
                    continue
                mtype = "video" if ext in VIDEO_EXTS else "audio"
                title = fp.stem
                artist = ""
                album = ""
                codec = ext.lstrip(".").upper()
                resolution = ""
                duration = 0.0
                if deep_probe:
                    meta = probe_media(fp)
                    if not meta.error:
                        title = meta.title or title
                        artist = meta.artist
                        album = meta.album
                        duration = meta.duration_sec
                        resolution = meta.resolution_label
                        if meta.video_streams:
                            codec = meta.video_streams[0].codec_name.upper()
                        elif meta.audio_streams:
                            codec = meta.audio_streams[0].codec_name.upper()
                try:
                    size = fp.stat().st_size
                    fhash = self._fast_file_hash(fp)
                except OSError:
                    continue

                self._conn.execute(
                    """
                    INSERT INTO media_items(
                        path, title, media_type, extension, size_bytes, duration_sec,
                        artist, album, codec, resolution, file_hash, added_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(path) DO UPDATE SET
                        size_bytes=excluded.size_bytes,
                        file_hash=excluded.file_hash
                    """,
                    (str(fp), title, mtype, ext, size, duration, artist, album, codec, resolution, fhash, time.time()),
                )
                added += 1
        self._conn.commit()
        return added

    def _row_to_item(self, r: sqlite3.Row) -> MediaItem:
        return MediaItem(
            id=r["id"],
            path=r["path"],
            title=r["title"],
            media_type=r["media_type"],
            extension=r["extension"],
            size_bytes=r["size_bytes"],
            duration_sec=r["duration_sec"],
            artist=r["artist"],
            album=r["album"],
            codec=r["codec"],
            resolution=r["resolution"],
            is_favorite=bool(r["is_favorite"]),
            last_position_ms=r["last_position_ms"],
            play_count=r["play_count"],
            last_played_at=r["last_played_at"],
            file_hash=r["file_hash"],
            has_encoded_hint=bool(r["has_encoded_hint"]),
        )

    def upsert_media(self, path: str | Path, title: str = "", media_type: str = "video") -> MediaItem:
        p = Path(path)
        ext = p.suffix.lower()
        size = p.stat().st_size if p.exists() else 0
        self._conn.execute(
            """
            INSERT INTO media_items(path, title, media_type, extension, size_bytes, added_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(path) DO NOTHING
            """,
            (str(p), title or p.stem, media_type, ext, size, time.time()),
        )
        self._conn.commit()
        row = self._conn.execute("SELECT * FROM media_items WHERE path = ?", (str(p),)).fetchone()
        return self._row_to_item(row)

    def list_media(
        self,
        media_type: str | None = None,
        search_query: str = "",
        favorites_only: bool = False,
        extension: str | None = None,
    ) -> list[MediaItem]:
        sql = "SELECT * FROM media_items WHERE 1=1"
        params: list[object] = []
        if media_type:
            sql += " AND media_type = ?"
            params.append(media_type)
        if favorites_only:
            sql += " AND is_favorite = 1"
        if extension:
            ext = extension if extension.startswith(".") else f".{extension}"
            sql += " AND lower(extension) = lower(?)"
            params.append(ext)
        if search_query:
            q = f"%{search_query.strip()}%"
            sql += " AND (title LIKE ? OR artist LIKE ? OR album LIKE ? OR path LIKE ? OR codec LIKE ?)"
            params.extend([q, q, q, q, q])
        sql += " ORDER BY added_at DESC"
        rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_item(r) for r in rows]

    def record_playback(self, path: str | Path, position_ms: int = 0) -> None:
        self.upsert_media(path)
        self._conn.execute(
            """
            UPDATE media_items
            SET last_position_ms = ?, play_count = play_count + 1, last_played_at = ?
            WHERE path = ?
            """,
            (max(0, int(position_ms)), time.time(), str(path)),
        )
        self._conn.commit()

    def update_resume_position(self, path: str | Path, position_ms: int) -> None:
        self._conn.execute(
            "UPDATE media_items SET last_position_ms = ? WHERE path = ?",
            (max(0, int(position_ms)), str(path)),
        )
        self._conn.commit()

    def get_recently_played(self, limit: int = 20) -> list[MediaItem]:
        rows = self._conn.execute(
            "SELECT * FROM media_items WHERE last_played_at > 0 ORDER BY last_played_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def toggle_favorite(self, media_id: int) -> bool:
        row = self._conn.execute("SELECT is_favorite FROM media_items WHERE id = ?", (media_id,)).fetchone()
        if not row:
            return False
        new_val = 0 if row["is_favorite"] else 1
        self._conn.execute("UPDATE media_items SET is_favorite = ? WHERE id = ?", (new_val, media_id))
        self._conn.commit()
        return bool(new_val)

    def find_duplicates(self) -> list[list[MediaItem]]:
        rows = self._conn.execute(
            """
            SELECT * FROM media_items
            WHERE file_hash != '' AND file_hash IN (
                SELECT file_hash FROM media_items GROUP BY file_hash HAVING COUNT(*) > 1
            )
            ORDER BY file_hash
            """
        ).fetchall()
        groups: dict[str, list[MediaItem]] = {}
        for r in rows:
            item = self._row_to_item(r)
            groups.setdefault(item.file_hash, []).append(item)
        return list(groups.values())

    def create_playlist(self, name: str) -> int:
        cur = self._conn.execute(
            "INSERT OR IGNORE INTO playlists(name, created_at) VALUES (?, ?)",
            (name.strip(), time.time()),
        )
        self._conn.commit()
        row = self._conn.execute("SELECT id FROM playlists WHERE name = ?", (name.strip(),)).fetchone()
        return int(row["id"]) if row else cur.lastrowid

    def list_playlists(self) -> list[dict[str, object]]:
        rows = self._conn.execute(
            """
            SELECT p.id, p.name, COUNT(pi.media_id) AS item_count
            FROM playlists p
            LEFT JOIN playlist_items pi ON p.id = pi.playlist_id
            GROUP BY p.id
            ORDER BY p.created_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]

    def add_to_playlist(self, playlist_id: int, media_id: int) -> None:
        pos_row = self._conn.execute(
            "SELECT COALESCE(MAX(position), 0) + 1 AS next_pos FROM playlist_items WHERE playlist_id = ?",
            (playlist_id,),
        ).fetchone()
        self._conn.execute(
            "INSERT OR IGNORE INTO playlist_items(playlist_id, media_id, position) VALUES (?, ?, ?)",
            (playlist_id, media_id, pos_row["next_pos"]),
        )
        self._conn.commit()

    def get_playlist_items(self, playlist_id: int) -> list[MediaItem]:
        rows = self._conn.execute(
            """
            SELECT m.* FROM media_items m
            JOIN playlist_items pi ON m.id = pi.media_id
            WHERE pi.playlist_id = ?
            ORDER BY pi.position ASC
            """,
            (playlist_id,),
        ).fetchall()
        return [self._row_to_item(r) for r in rows]
