"""Edwin Adaptive Intelligence (EAI) — Local Machine Learning & Optimization Engine.

Privacy-first, offline-by-default adaptive system that learns user preferences
from repeated interactions, profiles hardware capabilities, recommends/selects
optimal audio/subtitle tracks, and logs explainable adaptations.
"""

from __future__ import annotations

import json
import os
import platform
import sqlite3
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import psutil

from emp.core.ffprobe_service import find_ffmpeg

EAI_MODES = ("Manual", "Adaptive", "Advanced Intelligence")
OPTIMIZATION_PROFILES = (
    "Maximum Quality",
    "Balanced Performance",
    "Low Resource Consumption",
    "Battery Saver",
    "High Resolution",
    "Custom",
)

LANGUAGE_ALIASES: dict[str, str] = {
    "en": "eng", "eng": "eng", "english": "eng",
    "ml": "mal", "mal": "mal", "malayalam": "mal",
    "hi": "hin", "hin": "hin", "hindi": "hin",
    "ta": "tam", "tam": "tam", "tamil": "tam",
    "es": "spa", "spa": "spa", "spanish": "spa",
    "fr": "fre", "fre": "fre", "fra": "fre", "french": "fre",
    "de": "ger", "ger": "ger", "deu": "ger", "german": "ger",
    "ja": "jpn", "jpn": "jpn", "japanese": "jpn",
}


def normalize_lang(code: str) -> str:
    c = (code or "").strip().lower()
    return LANGUAGE_ALIASES.get(c, c or "und")


@dataclass
class HardwareProfile:
    cpu_model: str
    cpu_cores_logical: int
    total_ram_gb: float
    available_ram_gb: float
    cpu_percent: float
    ram_percent: float
    on_battery: bool
    battery_percent: int
    hw_accels: list[str] = field(default_factory=list)
    recommended_profile: str = "Balanced Performance"


@dataclass
class AdaptationEvent:
    timestamp: float
    category: str          # "audio_track", "subtitle_track", "playback_speed", "hardware", "buffering"
    explanation: str
    previous_value: str
    new_value: str


class EdwinAdaptiveIntelligence:
    """Local preference-learning & hardware-aware optimization engine."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            app_dir = Path.home() / ".edwin_media_player"
            app_dir.mkdir(parents=True, exist_ok=True)
            db_path = app_dir / "eai_preferences.db"
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

        self.mode: str = self._get_meta("mode", "Adaptive")
        self.learning_paused: bool = self._get_meta("learning_paused", "0") == "1"
        self.optimization_profile: str = self._get_meta("opt_profile", "Balanced Performance")
        self.adaptation_log: list[AdaptationEvent] = []
        self._hw_accels_cache: list[str] | None = None

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS eai_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS eai_scores (
                category TEXT NOT NULL,
                value TEXT NOT NULL,
                score REAL NOT NULL DEFAULT 0.0,
                observations INTEGER NOT NULL DEFAULT 0,
                locked INTEGER NOT NULL DEFAULT 0,
                updated_at REAL NOT NULL,
                PRIMARY KEY (category, value)
            );
            """
        )
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def _get_meta(self, key: str, default: str = "") -> str:
        row = self._conn.execute("SELECT value FROM eai_meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def _set_meta(self, key: str, value: str) -> None:
        self._conn.execute(
            "INSERT INTO eai_meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self._conn.commit()

    def set_mode(self, mode: str) -> None:
        if mode in EAI_MODES:
            self.mode = mode
            self._set_meta("mode", mode)

    def set_learning_paused(self, paused: bool) -> None:
        self.learning_paused = paused
        self._set_meta("learning_paused", "1" if paused else "0")

    def set_optimization_profile(self, profile: str) -> None:
        if profile in OPTIMIZATION_PROFILES:
            self.optimization_profile = profile
            self._set_meta("opt_profile", profile)

    # ---------- 18.1 User Preference Learning ----------

    def observe(self, category: str, value: str, weight: float = 1.0) -> None:
        """Record a user interaction using exponentially-decayed frequency scoring."""
        if self.learning_paused or not value or value == "und":
            return
        # Exponentially decay existing scores in this category
        self._conn.execute(
            "UPDATE eai_scores SET score = score * 0.85 WHERE category = ? AND locked = 0",
            (category,),
        )
        self._conn.execute(
            """
            INSERT INTO eai_scores(category, value, score, observations, locked, updated_at)
            VALUES (?, ?, ?, 1, 0, ?)
            ON CONFLICT(category, value) DO UPDATE SET
                score = eai_scores.score + excluded.score,
                observations = eai_scores.observations + 1,
                updated_at = excluded.updated_at
            """,
            (category, value, weight, time.time()),
        )
        self._conn.commit()

    def lock_preference(self, category: str, value: str) -> None:
        """Explicitly lock a preferred value so it always takes top priority."""
        self._conn.execute("UPDATE eai_scores SET locked = 0 WHERE category = ?", (category,))
        self._conn.execute(
            """
            INSERT INTO eai_scores(category, value, score, observations, locked, updated_at)
            VALUES (?, ?, 100.0, 5, 1, ?)
            ON CONFLICT(category, value) DO UPDATE SET locked = 1, score = MAX(eai_scores.score, 100.0), updated_at = excluded.updated_at
            """,
            (category, value, time.time()),
        )
        self._conn.commit()

    def get_ranked_preferences(self, category: str, min_observations: int = 2) -> list[dict[str, Any]]:
        """Return learned preferences ordered by locked status & decayed score.

        Requires min_observations >= 2 (unless locked) so a single temporary choice
        is never assumed to be a permanent preference.
        """
        rows = self._conn.execute(
            """
            SELECT value, score, observations, locked
            FROM eai_scores
            WHERE category = ? AND (locked = 1 OR observations >= ?)
            ORDER BY locked DESC, score DESC
            """,
            (category, min_observations),
        ).fetchall()
        return [dict(r) for r in rows]

    def reset_preferences(self, category: str | None = None) -> None:
        if category:
            self._conn.execute("DELETE FROM eai_scores WHERE category = ?", (category,))
        else:
            self._conn.execute("DELETE FROM eai_scores")
        self._conn.commit()
        self.adaptation_log.clear()

    # ---------- 18.2 & 18.3 Hardware Profiling & Optimization ----------

    def detect_hw_accels(self) -> list[str]:
        if self._hw_accels_cache is not None:
            return self._hw_accels_cache
        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            self._hw_accels_cache = []
            return []
        try:
            proc = subprocess.run([ffmpeg, "-hide_banner", "-hwaccels"], capture_output=True, text=True, timeout=5)
            lines = [ln.strip() for ln in proc.stdout.splitlines()[1:] if ln.strip()]
            self._hw_accels_cache = lines
            return lines
        except Exception:
            self._hw_accels_cache = []
            return []

    def profile_hardware(self) -> HardwareProfile:
        vm = psutil.virtual_memory()
        cpu_pct = psutil.cpu_percent(interval=None)
        batt = psutil.sensors_battery()
        on_battery = bool(batt and not batt.power_plugged)
        batt_pct = int(batt.percent) if batt else 100
        accels = self.detect_hw_accels()

        total_gb = round(vm.total / (1024 ** 3), 2)
        avail_gb = round(vm.available / (1024 ** 3), 2)

        if on_battery and batt_pct <= 30:
            rec = "Battery Saver"
        elif total_gb < 6.0 or cpu_pct > 80.0:
            rec = "Low Resource Consumption"
        elif accels and total_gb >= 12.0:
            rec = "Maximum Quality"
        else:
            rec = "Balanced Performance"

        return HardwareProfile(
            cpu_model=platform.processor() or platform.machine(),
            cpu_cores_logical=os.cpu_count() or 1,
            total_ram_gb=total_gb,
            available_ram_gb=avail_gb,
            cpu_percent=cpu_pct,
            ram_percent=vm.percent,
            on_battery=on_battery,
            battery_percent=batt_pct,
            hw_accels=accels,
            recommended_profile=rec,
        )

    # ---------- 18.4 Intelligent Audio & Subtitle Track Selection ----------

    def select_preferred_audio_track(
        self,
        audio_tracks: list[dict[str, Any]],
    ) -> tuple[Optional[int], str]:
        """Choose the best audio track index based on learned language preferences."""
        if self.mode == "Manual" or not audio_tracks:
            return None, ""
        prefs = self.get_ranked_preferences("audio_language", min_observations=2)
        if not prefs:
            return None, ""
        pref_langs = [normalize_lang(p["value"]) for p in prefs]

        for target_lang in pref_langs:
            for idx, tr in enumerate(audio_tracks):
                tr_lang = normalize_lang(tr.get("language", ""))
                if tr_lang == target_lang:
                    reason = f"Selected {tr.get('languageLabel') or target_lang.upper()} audio because it matches your preferred language."
                    self._record_adaptation("audio_track", reason, "default", str(idx))
                    return idx, reason
        return None, ""

    def select_preferred_subtitle_track(
        self,
        subtitle_tracks: list[dict[str, Any]],
    ) -> tuple[Optional[int], str]:
        """Choose the best subtitle track index based on learned language preferences."""
        if self.mode == "Manual" or not subtitle_tracks:
            return None, ""
        prefs = self.get_ranked_preferences("subtitle_language", min_observations=2)
        if not prefs:
            return None, ""
        pref_langs = [normalize_lang(p["value"]) for p in prefs]

        for target_lang in pref_langs:
            if target_lang == "disabled":
                return -1, "Subtitles disabled per your learned preference."
            for idx, tr in enumerate(subtitle_tracks):
                tr_lang = normalize_lang(tr.get("language", ""))
                if tr_lang == target_lang:
                    reason = f"Selected {tr.get('languageLabel') or target_lang.upper()} subtitles based on your preference."
                    self._record_adaptation("subtitle_track", reason, "none", str(idx))
                    return idx, reason
        return None, ""

    def _record_adaptation(self, category: str, explanation: str, prev_val: str, new_val: str) -> None:
        self.adaptation_log.insert(
            0,
            AdaptationEvent(
                timestamp=time.time(),
                category=category,
                explanation=explanation,
                previous_value=prev_val,
                new_value=new_val,
            ),
        )
        del self.adaptation_log[30:]

    def get_dashboard_state(self) -> dict[str, Any]:
        hw = self.profile_hardware()
        return {
            "mode": self.mode,
            "learningPaused": self.learning_paused,
            "optimizationProfile": self.optimization_profile,
            "recommendedProfile": hw.recommended_profile,
            "hardware": {
                "cpuModel": hw.cpu_model,
                "cores": hw.cpu_cores_logical,
                "totalRamGb": hw.total_ram_gb,
                "availableRamGb": hw.available_ram_gb,
                "cpuPercent": hw.cpu_percent,
                "ramPercent": hw.ram_percent,
                "onBattery": hw.on_battery,
                "batteryPercent": hw.battery_percent,
                "hwAccels": hw.hw_accels,
            },
            "learnedAudioLanguages": self.get_ranked_preferences("audio_language", min_observations=1),
            "learnedSubtitleLanguages": self.get_ranked_preferences("subtitle_language", min_observations=1),
            "learnedSpeeds": self.get_ranked_preferences("playback_speed", min_observations=1),
            "recentAdaptations": [
                {
                    "category": e.category,
                    "explanation": e.explanation,
                    "previousValue": e.previous_value,
                    "newValue": e.new_value,
                }
                for e in self.adaptation_log[:10]
            ],
        }
