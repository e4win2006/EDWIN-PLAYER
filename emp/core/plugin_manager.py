"""Extensible, Permission-Gated Plugin Manager for Edwin Media Player."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

ALLOWED_PERMISSIONS = frozenset({
    "read_media_metadata",
    "provide_decoder",
    "provide_visualizer",
    "provide_theme",
    "provide_subtitle_service",
    "network_metadata_lookup",
})


@dataclass
class PluginManifest:
    plugin_id: str
    name: str
    version: str
    category: str       # "decoder", "visualizer", "theme", "subtitle", "metadata", "ai"
    description: str
    permissions: list[str] = field(default_factory=list)
    enabled: bool = True
    trusted: bool = False


class PluginManager:
    """Discovers and validates EMP plugins with explicit permission checks."""

    def __init__(self, plugins_dir: str | Path | None = None) -> None:
        self.plugins_dir = Path(plugins_dir) if plugins_dir else (Path.home() / ".edwin_media_player" / "plugins")
        self._plugins: dict[str, PluginManifest] = {}

    def discover(self) -> list[PluginManifest]:
        self._plugins.clear()
        if not self.plugins_dir.exists():
            return []
        for manifest_file in self.plugins_dir.glob("*/plugin.json"):
            try:
                data = json.loads(manifest_file.read_text(encoding="utf-8"))
                perms = [p for p in data.get("permissions", []) if p in ALLOWED_PERMISSIONS]
                m = PluginManifest(
                    plugin_id=str(data["id"]),
                    name=str(data["name"]),
                    version=str(data.get("version", "1.0.0")),
                    category=str(data.get("category", "extension")),
                    description=str(data.get("description", "")),
                    permissions=perms,
                    enabled=bool(data.get("enabled", True)),
                    trusted=len(perms) == len(data.get("permissions", [])),
                )
                self._plugins[m.plugin_id] = m
            except Exception:
                continue
        return list(self._plugins.values())

    def list_plugins(self) -> list[PluginManifest]:
        return list(self._plugins.values())

    def set_enabled(self, plugin_id: str, enabled: bool) -> bool:
        if plugin_id in self._plugins:
            self._plugins[plugin_id].enabled = enabled
            return True
        return False
