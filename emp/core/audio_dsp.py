"""Audio DSP, 10-band Equalizer, Presets, ReplayGain, and FFmpeg Filtergraph Builder."""

from __future__ import annotations

from dataclasses import dataclass, field

EQ_FREQUENCIES_HZ = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]

EQ_PRESETS: dict[str, list[float]] = {
    "Flat": [0.0] * 10,
    "Liquid Clarity": [1.5, 2.0, 0.5, -0.5, 0.0, 1.0, 2.5, 3.0, 2.5, 1.5],
    "Bass Boost": [6.0, 5.0, 3.5, 1.5, 0.0, 0.0, 0.0, 0.5, 0.5, 0.0],
    "Vocal & Podcast": [-2.0, -1.5, -0.5, 1.5, 3.5, 4.0, 3.0, 1.5, 0.0, -1.0],
    "Cinema": [3.5, 2.5, 1.0, 0.0, -0.5, 0.5, 1.5, 2.5, 3.0, 2.0],
    "Electronic": [4.5, 3.5, 1.0, -1.0, -1.5, 0.5, 2.0, 3.0, 4.0, 3.5],
    "Classical": [0.0, 0.0, 0.0, 0.0, 0.0, -0.5, -1.0, 1.0, 2.5, 3.0],
    "Late Night": [-3.0, -1.5, 0.5, 2.0, 2.5, 2.0, 1.5, 0.5, -1.0, -2.0],
}


@dataclass
class AudioDSPConfig:
    bands_db: list[float] = field(default_factory=lambda: [0.0] * 10)
    preset_name: str = "Flat"
    bass_boost_db: float = 0.0
    virtual_surround: bool = False
    normalize_loudness: bool = False
    replay_gain_mode: str = "off"   # "off", "track", "album"
    channel_mode: str = "stereo"    # "stereo", "mono", "left", "right"
    crossfade_ms: int = 0
    gapless: bool = True

    def apply_preset(self, name: str) -> None:
        if name in EQ_PRESETS:
            self.preset_name = name
            self.bands_db = list(EQ_PRESETS[name])

    def set_band(self, index: int, gain_db: float) -> None:
        if 0 <= index < 10:
            self.bands_db[index] = max(-12.0, min(12.0, float(gain_db)))
            self.preset_name = "Custom"

    def build_ffmpeg_filter(self) -> str:
        """Build a valid FFmpeg `-af` filtergraph string matching current DSP settings."""
        filters: list[str] = []
        for freq, gain in zip(EQ_FREQUENCIES_HZ, self.bands_db):
            if abs(gain) > 0.05:
                filters.append(f"equalizer=f={freq}:t=q:w=1.41:g={gain:.2f}")
        if abs(self.bass_boost_db) > 0.05:
            filters.append(f"bass=g={self.bass_boost_db:.2f}:f=90:w=0.6")
        if self.virtual_surround:
            filters.append("extrastereo=m=1.8")
        if self.channel_mode == "mono":
            filters.append("pan=mono|c0=0.5*c0+0.5*c1")
        elif self.channel_mode == "left":
            filters.append("pan=stereo|c0=c0|c1=c0")
        elif self.channel_mode == "right":
            filters.append("pan=stereo|c0=c1|c1=c1")
        if self.normalize_loudness:
            filters.append("loudnorm=I=-16:TP=-1.5:LRA=11")
        return ",".join(filters) if filters else "anull"
