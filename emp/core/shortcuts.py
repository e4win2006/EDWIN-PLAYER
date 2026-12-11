"""Configurable VLC-compatible keyboard shortcut manager for Edwin Media Player."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class ShortcutBinding:
    action_id: str
    label: str
    category: str       # "Playback", "Tracks", "Video", "Navigation", "App"
    key_sequence: str
    description: str


VLC_CLASSIC_DEFAULTS: list[ShortcutBinding] = [
    ShortcutBinding("play_pause", "Play / Pause", "Playback", "Space", "Toggle playback"),
    ShortcutBinding("stop", "Stop", "Playback", "S", "Stop playback"),
    ShortcutBinding("fullscreen", "Toggle Fullscreen", "Video", "F", "Enter or exit fullscreen"),
    ShortcutBinding("exit_fullscreen", "Exit Fullscreen", "Video", "Esc", "Exit fullscreen mode"),
    ShortcutBinding("quit", "Quit", "App", "Ctrl+Q", "Exit Edwin Media Player"),
    ShortcutBinding("open_file", "Open File", "App", "Ctrl+O", "Open a single media or document file"),
    ShortcutBinding("open_multiple", "Open Multiple Files", "App", "Ctrl+Shift+O", "Open multiple media files"),
    ShortcutBinding("preferences", "Preferences", "App", "Ctrl+P", "Open Settings / Preferences"),
    ShortcutBinding("playlist", "Playlist", "Navigation", "Ctrl+L", "Open Playlists view"),
    ShortcutBinding("effects_filters", "Effects & Filters", "Playback", "Ctrl+E", "Open Equalizer & Audio/Video Effects"),
    ShortcutBinding("mute", "Mute / Unmute", "Tracks", "M", "Toggle audio mute"),
    ShortcutBinding("toggle_subtitles", "Cycle / Toggle Subtitles", "Tracks", "V", "Cycle embedded/external subtitle tracks or disable"),
    ShortcutBinding("cycle_audio", "Cycle Audio Track", "Tracks", "B", "Switch between available audio streams"),
    ShortcutBinding("time_display", "Toggle Time Display", "Playback", "T", "Toggle elapsed vs remaining time"),
    ShortcutBinding("next_item", "Next Item", "Playback", "N", "Play next item in playlist"),
    ShortcutBinding("prev_item", "Previous Item", "Playback", "P", "Play previous item in playlist"),
    ShortcutBinding("random", "Random / Shuffle", "Playback", "R", "Toggle random playback"),
    ShortcutBinding("repeat", "Repeat Mode", "Playback", "L", "Cycle loop/repeat mode"),
    ShortcutBinding("cycle_zoom", "Cycle Zoom", "Video", "Z", "Cycle video zoom factor"),
    ShortcutBinding("cycle_aspect", "Cycle Aspect Ratio", "Video", "A", "Cycle video aspect ratio (Default, 16:9, 4:3, 21:9)"),
    ShortcutBinding("cycle_crop", "Cycle Crop", "Video", "C", "Cycle video crop mode"),
    ShortcutBinding("sub_delay_down", "Decrease Subtitle Delay", "Tracks", "J", "Shift subtitles -50 ms earlier"),
    ShortcutBinding("sub_delay_up", "Increase Subtitle Delay", "Tracks", "K", "Shift subtitles +50 ms later"),
    ShortcutBinding("sub_speed_down", "Decrease Subtitle Speed", "Tracks", "G", "Slow down subtitle timing"),
    ShortcutBinding("sub_speed_up", "Increase Subtitle Speed", "Tracks", "H", "Speed up subtitle timing"),
    ShortcutBinding("speed_up", "Increase Playback Speed", "Playback", "+", "Increase playback speed"),
    ShortcutBinding("speed_down", "Decrease Playback Speed", "Playback", "-", "Decrease playback speed"),
    ShortcutBinding("speed_fine_down", "Fine Speed Decrease", "Playback", "[", "Decrease speed by 0.1x"),
    ShortcutBinding("speed_fine_up", "Fine Speed Increase", "Playback", "]", "Increase speed by 0.1x"),
    ShortcutBinding("seek_back", "Seek Backward", "Playback", "Left", "Jump backward 10 seconds"),
    ShortcutBinding("seek_forward", "Seek Forward", "Playback", "Right", "Jump forward 10 seconds"),
    ShortcutBinding("vol_up", "Volume Up", "Tracks", "Up", "Increase volume by 5%"),
    ShortcutBinding("vol_down", "Volume Down", "Tracks", "Down", "Decrease volume by 5%"),
    ShortcutBinding("seek_fine_back", "Fine Seek Backward", "Playback", "Shift+Left", "Jump backward 3 seconds"),
    ShortcutBinding("seek_fine_forward", "Fine Seek Forward", "Playback", "Shift+Right", "Jump forward 3 seconds"),
    ShortcutBinding("prev_chapter", "Previous Chapter", "Playback", "Ctrl+Left", "Jump to previous chapter"),
    ShortcutBinding("next_chapter", "Next Chapter", "Playback", "Ctrl+Right", "Jump to next chapter"),
    ShortcutBinding("next_frame", "Next Frame", "Video", "E", "Step forward one video frame"),
    ShortcutBinding("media_info", "Media Information", "App", "I", "Show detailed codec, stream & HDR metadata"),
]

EDWIN_DEFAULT_OVERRIDES: dict[str, str] = {
    "open_doc_decoder": "Ctrl+D",
    "open_intelligence": "Ctrl+I",
}


class ShortcutConflictError(ValueError):
    """Raised when assigning a key sequence already bound to another action."""


class ShortcutManager:
    """Manages VLC Classic, Edwin Default, and Custom keyboard shortcut profiles."""

    PROFILES = ("VLC Classic", "Edwin Default", "Custom")

    def __init__(self, config_path: str | Path | None = None) -> None:
        if config_path is None:
            cfg_dir = Path.home() / ".edwin_media_player"
            cfg_dir.mkdir(parents=True, exist_ok=True)
            config_path = cfg_dir / "shortcuts.json"
        self.config_path = Path(config_path)
        self.profile: str = "VLC Classic"
        self._bindings: dict[str, ShortcutBinding] = {}
        self.reset_to_profile("VLC Classic", save=False)
        self._load()

    def reset_to_profile(self, profile: str = "VLC Classic", save: bool = True) -> None:
        if profile not in self.PROFILES:
            raise ValueError(f"Unknown shortcut profile: {profile}")
        self.profile = profile
        self._bindings = {
            b.action_id: ShortcutBinding(**asdict(b)) for b in VLC_CLASSIC_DEFAULTS
        }
        if profile == "Edwin Default":
            self._bindings["open_doc_decoder"] = ShortcutBinding(
                "open_doc_decoder", "Open Document Decoder", "App", "Ctrl+D", "Open Document Media Decoder",
            )
            self._bindings["open_intelligence"] = ShortcutBinding(
                "open_intelligence", "Edwin Intelligence", "App", "Ctrl+I", "Open Edwin Intelligence Control Center",
            )
        if save:
            self._save()

    def list_bindings(self) -> list[ShortcutBinding]:
        return list(self._bindings.values())

    def get_key(self, action_id: str) -> str:
        b = self._bindings.get(action_id)
        return b.key_sequence if b else ""

    def find_conflict(self, key_sequence: str, exclude_action_id: str = "") -> Optional[ShortcutBinding]:
        norm = key_sequence.strip().lower()
        if not norm:
            return None
        for aid, b in self._bindings.items():
            if aid != exclude_action_id and b.key_sequence.strip().lower() == norm:
                return b
        return None

    def set_binding(self, action_id: str, new_key_sequence: str, allow_override: bool = False) -> None:
        if action_id not in self._bindings:
            raise KeyError(f"Unknown action_id: {action_id}")
        conflict = self.find_conflict(new_key_sequence, exclude_action_id=action_id)
        if conflict and not allow_override:
            raise ShortcutConflictError(
                f"Key '{new_key_sequence}' is already assigned to '{conflict.label}' ({conflict.action_id})."
            )
        if conflict and allow_override:
            conflict.key_sequence = ""
        self._bindings[action_id].key_sequence = new_key_sequence.strip()
        self.profile = "Custom"
        self._save()

    def resolve_action(self, key_sequence: str) -> Optional[str]:
        norm = key_sequence.strip().lower()
        for aid, b in self._bindings.items():
            if b.key_sequence.strip().lower() == norm:
                return aid
        return None

    def _save(self) -> None:
        payload = {
            "profile": self.profile,
            "bindings": {k: v.key_sequence for k, v in self._bindings.items()},
        }
        self.config_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _load(self) -> None:
        if not self.config_path.exists():
            return
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            prof = data.get("profile", "VLC Classic")
            if prof in self.PROFILES:
                self.reset_to_profile(prof, save=False)
            for aid, key in (data.get("bindings") or {}).items():
                if aid in self._bindings:
                    self._bindings[aid].key_sequence = str(key)
        except Exception:
            pass
