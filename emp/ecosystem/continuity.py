"""Cross-Device Continuity: User-Controlled Sync Bundle Export & Import (Zero Mandatory Account)."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from emp.core.adaptive_intelligence import EdwinAdaptiveIntelligence
from emp.core.audio_dsp import AudioDSPConfig
from emp.core.library_db import LibraryDatabase
from emp.core.security import ensure_non_clobber_path


def export_sync_bundle(
    dest_path: str | Path,
    library: LibraryDatabase,
    eai: EdwinAdaptiveIntelligence,
    dsp: AudioDSPConfig,
) -> Path:
    """Export watch history, resume positions, playlists, EQ, and EAI preferences."""
    recent = library.get_recently_played(50)
    playlists = []
    for pl in library.list_playlists():
        items = library.get_playlist_items(int(pl["id"]))
        playlists.append({
            "name": pl["name"],
            "items": [Path(i.path).name for i in items],
        })

    body: dict[str, Any] = {
        "schema": "emp-continuity-v2",
        "exported_at": time.time(),
        "resume_positions": [
            {"filename": Path(r.path).name, "title": r.title, "position_ms": r.last_position_ms, "favorite": r.is_favorite}
            for r in recent
        ],
        "playlists": playlists,
        "eq_preset": dsp.preset_name,
        "eq_bands_db": dsp.bands_db,
        "eai_mode": eai.mode,
        "eai_audio_prefs": eai.get_ranked_preferences("audio_language", min_observations=1),
        "eai_sub_prefs": eai.get_ranked_preferences("subtitle_language", min_observations=1),
    }
    raw_body = json.dumps(body, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(raw_body).hexdigest()
    envelope = {"sha256": digest, "data": body}

    target = ensure_non_clobber_path(Path(dest_path).expanduser().resolve())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
    return target


def import_sync_bundle(
    bundle_path: str | Path,
    library: LibraryDatabase,
    eai: EdwinAdaptiveIntelligence,
    dsp: AudioDSPConfig,
) -> dict[str, int]:
    """Verify integrity and merge a continuity sync bundle into local EMP state."""
    p = Path(bundle_path).expanduser().resolve()
    envelope = json.loads(p.read_text(encoding="utf-8"))
    body = envelope["data"]
    expected = envelope["sha256"]
    actual = hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
    if expected != actual:
        raise ValueError("Sync bundle integrity check failed (SHA-256 mismatch).")

    # Merge resume positions by filename match in local library
    local_items = {Path(it.path).name: it for it in library.list_media()}
    updated_positions = 0
    for entry in body.get("resume_positions", []):
        fn = entry.get("filename", "")
        if fn in local_items:
            library.update_resume_position(local_items[fn].path, int(entry.get("position_ms", 0)))
            updated_positions += 1

    # Merge EQ
    if body.get("eq_preset") and body["eq_preset"] != "Custom":
        dsp.apply_preset(body["eq_preset"])
    elif body.get("eq_bands_db"):
        dsp.bands_db = list(body["eq_bands_db"])[:10]

    # Merge EAI language preferences
    merged_prefs = 0
    for pref in body.get("eai_audio_prefs", []):
        eai.observe("audio_language", pref["value"], weight=float(pref.get("score", 1.0)))
        merged_prefs += 1
    for pref in body.get("eai_sub_prefs", []):
        eai.observe("subtitle_language", pref["value"], weight=float(pref.get("score", 1.0)))
        merged_prefs += 1

    return {"updated_positions": updated_positions, "merged_preferences": merged_prefs}
