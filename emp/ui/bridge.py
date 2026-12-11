"""QObject Bridge connecting EMP Python Core Services to Qt 6 QML Liquid Glass UI."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl

from emp.core.adaptive_intelligence import (
    EAI_MODES,
    OPTIMIZATION_PROFILES,
    EdwinAdaptiveIntelligence,
)
from emp.core.audio_dsp import EQ_FREQUENCIES_HZ, EQ_PRESETS, AudioDSPConfig
from emp.core.conversion_studio import (
    CONVERSION_PROFILES,
    convert_media,
    estimate_output_size_bytes,
    extract_thumbnail,
)
from emp.core.edwin_intelligence import EdwinIntelligence
from emp.core.ffprobe_service import probe_media
from emp.core.library_db import LibraryDatabase, MediaItem
from emp.core.network_streams import diagnose_stream
from emp.core.plugin_manager import PluginManager
from emp.core.shortcuts import ShortcutConflictError, ShortcutManager
from emp.core.subtitle_engine import (
    SubtitleTrack,
    discover_subtitles_for_media,
    load_subtitle_file,
)
from emp.document_decoder.analyzer import DocumentScanReport
from emp.document_decoder.pipeline import DocumentMediaPipeline
from emp.discovery.media_discovery import MediaDiscoveryEngine
from emp.discovery.scene_intelligence import SceneIntelligenceEngine
from emp.ecosystem.continuity import export_sync_bundle, import_sync_bundle
from emp.ecosystem.media_server import EmpMediaServer
from emp.gpu.benchmark import run_lightweight_capability_check
from emp.gpu.selector import ENCODER_MODES, GPU_POLICIES, GpuWorkloadManager
from emp.studio.audio_intelligence import analyze_audio_profile
from emp.studio.video_enhancer import VideoEnhancementConfig, render_comparison_frames


def _item_to_dict(item: MediaItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "path": item.path,
        "url": QUrl.fromLocalFile(item.path).toString(),
        "title": item.title,
        "mediaType": item.media_type,
        "extension": item.extension,
        "sizeBytes": item.size_bytes,
        "durationSec": item.duration_sec,
        "artist": item.artist,
        "album": item.album,
        "codec": item.codec,
        "resolution": item.resolution,
        "isFavorite": item.is_favorite,
        "lastPositionMs": item.last_position_ms,
        "playCount": item.play_count,
    }


class EmpBridge(QObject):
    """Main QML-accessible controller for Edwin Media Player."""

    libraryChanged = Signal()
    playlistsChanged = Signal()
    eqChanged = Signal()
    docScanFinished = Signal("QVariantMap")
    docDecodeProgress = Signal(int, str)
    docDecodeFinished = Signal("QVariantMap")
    conversionProgress = Signal(int, str)
    conversionFinished = Signal(bool, str, str)
    streamDiagnosed = Signal("QVariantMap")
    intelligenceResult = Signal("QVariantMap")
    shortcutsChanged = Signal()
    eaiChanged = Signal()
    egiChanged = Signal()
    egiBenchmarkFinished = Signal("QVariantMap")
    discoveryResult = Signal("QVariantMap")
    sceneAnalysisFinished = Signal("QVariantList")
    enhancementComparisonReady = Signal(str, str)
    audioAnalysisFinished = Signal("QVariantMap")
    mediaServerChanged = Signal(bool, str, str)
    statusMessage = Signal(str)

    def __init__(self, db_path: str | Path | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.library = LibraryDatabase(db_path=db_path)
        self.intelligence = EdwinIntelligence(self.library)
        self.discovery = MediaDiscoveryEngine(self.library)
        scene_db = None if db_path is None else (Path(db_path).parent / "scenes_test.db" if str(db_path) != ":memory:" else ":memory:")
        self.scenes = SceneIntelligenceEngine(db_path=scene_db)
        eai_db = None if db_path is None else (Path(db_path).parent / "eai_test.db" if str(db_path) != ":memory:" else ":memory:")
        shortcuts_cfg = None if db_path is None else (Path(db_path).parent / "shortcuts_test.json" if str(db_path) != ":memory:" else Path(Path.home() / ".edwin_media_player" / "shortcuts_test.json"))
        self.eai = EdwinAdaptiveIntelligence(db_path=eai_db)
        self.egi = GpuWorkloadManager()
        self.shortcuts = ShortcutManager(config_path=shortcuts_cfg)
        self.media_server = EmpMediaServer(self.library, host="127.0.0.1", port=0)
        self.doc_pipeline = DocumentMediaPipeline()
        self.dsp = AudioDSPConfig()
        self.plugins = PluginManager()
        self.plugins.discover()

        self._current_report: DocumentScanReport | None = None
        self._current_subtitle: SubtitleTrack | None = None
        self._last_decoded_temp_path: str = ""

    def shutdown(self) -> None:
        self.media_server.stop()
        self.doc_pipeline.cleanup()
        self.scenes.close()
        self.eai.close()
        self.library.close()

    # ---------- Media Inspection & Subtitles ----------

    @Slot(str, result="QVariantMap")
    def inspectMediaFile(self, file_url_or_path: str) -> dict[str, Any]:
        path = self._normalize_path(file_url_or_path)
        meta = probe_media(path)
        subs = [str(p) for p in discover_subtitles_for_media(path)]

        audio_tracks: list[dict[str, Any]] = []
        for idx, a in enumerate(meta.audio_streams):
            lang_label = a.language.upper() if a.language and a.language != "und" else f"Track {idx + 1}"
            ch_label = a.channel_layout or (f"{a.channels}ch" if a.channels else "")
            kbps = f" • {a.bit_rate // 1000} kbps" if a.bit_rate else ""
            sr = f" • {a.sample_rate} Hz" if a.sample_rate else ""
            title_part = f"{a.title} — " if a.title else ""
            audio_tracks.append({
                "index": idx,
                "streamIndex": a.index,
                "language": a.language,
                "languageLabel": lang_label,
                "title": a.title,
                "codec": a.codec_name.upper(),
                "channels": a.channels,
                "channelLayout": ch_label,
                "sampleRate": a.sample_rate,
                "bitRate": a.bit_rate,
                "label": f"{title_part}{lang_label} — {a.codec_name.upper()} {ch_label}{sr}{kbps}".strip(),
            })

        subtitle_tracks: list[dict[str, Any]] = []
        for idx, s in enumerate(meta.subtitle_streams):
            lang_label = s.language.upper() if s.language and s.language != "und" else f"Track {idx + 1}"
            title_part = f"{s.title} — " if s.title else ""
            subtitle_tracks.append({
                "index": idx,
                "kind": "embedded",
                "language": s.language,
                "languageLabel": lang_label,
                "title": s.title,
                "codec": s.codec_name.upper(),
                "path": "",
                "label": f"{title_part}{lang_label} (Embedded • {s.codec_name.upper()})",
            })

        for sp in subs:
            sp_path = Path(sp)
            parts = sp_path.stem.split(".")
            lang = parts[-1] if len(parts) > 1 and 2 <= len(parts[-1]) <= 3 else "und"
            lang_label = lang.upper() if lang != "und" else sp_path.name
            subtitle_tracks.append({
                "index": len(subtitle_tracks),
                "kind": "external",
                "language": lang,
                "languageLabel": lang_label,
                "title": sp_path.name,
                "codec": sp_path.suffix.lstrip(".").upper(),
                "path": str(sp_path),
                "label": f"{lang_label} (External • {sp_path.name})",
            })

        rec_audio, audio_reason = self.eai.select_preferred_audio_track(audio_tracks)
        rec_sub, sub_reason = self.eai.select_preferred_subtitle_track(subtitle_tracks)
        if audio_reason or sub_reason:
            self.eaiChanged.emit()

        return {
            "source": meta.source,
            "title": meta.title,
            "artist": meta.artist,
            "album": meta.album,
            "formatName": meta.format_name,
            "durationSec": meta.duration_sec,
            "resolution": meta.resolution_label,
            "isHdr": meta.is_hdr,
            "hasVideo": meta.has_video,
            "hasAudio": meta.has_audio,
            "videoCodec": meta.video_streams[0].codec_name.upper() if meta.video_streams else "",
            "audioCodec": meta.audio_streams[0].codec_name.upper() if meta.audio_streams else "",
            "discoveredSubtitles": subs,
            "audioTracks": audio_tracks,
            "subtitleTracks": subtitle_tracks,
            "recommendedAudioIndex": -1 if rec_audio is None else rec_audio,
            "recommendedSubtitleIndex": -2 if rec_sub is None else rec_sub,
            "eaiNote": " | ".join(x for x in (audio_reason, sub_reason) if x),
            "error": meta.error,
        }

    @Slot(str, result=bool)
    def loadSubtitleFile(self, file_url_or_path: str) -> bool:
        path = self._normalize_path(file_url_or_path)
        try:
            self._current_subtitle = load_subtitle_file(path)
            self.statusMessage.emit(f"Loaded subtitle: {Path(path).name} ({len(self._current_subtitle.cues)} cues)")
            return True
        except Exception as exc:
            self.statusMessage.emit(f"Subtitle load failed: {exc}")
            return False

    @Slot(int)
    def setSubtitleDelayMs(self, delay_ms: int) -> None:
        if self._current_subtitle:
            self._current_subtitle.style.delay_ms = delay_ms

    @Slot(int, result=int)
    def adjustSubtitleDelayMs(self, delta_ms: int) -> int:
        if self._current_subtitle:
            self._current_subtitle.style.delay_ms += delta_ms
            return self._current_subtitle.style.delay_ms
        return 0

    @Slot(float, result=float)
    def adjustSubtitleSpeed(self, delta: float) -> float:
        if self._current_subtitle:
            val = max(0.5, min(2.0, round(self._current_subtitle.style.speed_factor + delta, 2)))
            self._current_subtitle.style.speed_factor = val
            return val
        return 1.0

    @Slot()
    def clearExternalSubtitle(self) -> None:
        self._current_subtitle = None

    @Slot(int, result=str)
    def getSubtitleAt(self, position_ms: int) -> str:
        if not self._current_subtitle:
            return ""
        return self._current_subtitle.active_text_at(position_ms)

    @Slot(str, float, result=str)
    def captureScreenshot(self, file_url_or_path: str, position_sec: float) -> str:
        path = self._normalize_path(file_url_or_path)
        out_dir = Path.home() / "Pictures" / "EdwinMediaPlayer"
        out_file = out_dir / f"{Path(path).stem}_frame.png"
        try:
            saved = extract_thumbnail(path, out_file, timestamp_sec=position_sec)
            self.statusMessage.emit(f"Screenshot saved: {saved}")
            return str(saved)
        except Exception as exc:
            self.statusMessage.emit(f"Screenshot failed: {exc}")
            return ""

    # ---------- Library & Playlists ----------

    @Slot(str, result=int)
    def scanFolder(self, folder_url_or_path: str) -> int:
        folder = self._normalize_path(folder_url_or_path)
        count = self.library.scan_folder(folder, deep_probe=False)
        self.libraryChanged.emit()
        self.statusMessage.emit(f"Scanned {count} media file(s) from {folder}")
        return count

    @Slot(str, str, bool, result="QVariantList")
    def getLibraryItems(self, media_type: str, search_query: str, favorites_only: bool) -> list[dict[str, Any]]:
        mtype = media_type if media_type in ("video", "audio") else None
        items = self.library.list_media(media_type=mtype, search_query=search_query, favorites_only=favorites_only)
        return [_item_to_dict(i) for i in items]

    @Slot(result="QVariantList")
    def getRecentlyPlayed(self) -> list[dict[str, Any]]:
        return [_item_to_dict(i) for i in self.library.get_recently_played(20)]

    @Slot(str, int)
    def recordPlayback(self, file_url_or_path: str, position_ms: int) -> None:
        path = self._normalize_path(file_url_or_path)
        if "://" not in path and Path(path).exists():
            self.library.record_playback(path, position_ms)
            self.libraryChanged.emit()

    @Slot(int, result=bool)
    def toggleFavorite(self, media_id: int) -> bool:
        res = self.library.toggle_favorite(media_id)
        self.libraryChanged.emit()
        return res

    @Slot(result="QVariantList")
    def findDuplicates(self) -> list[list[dict[str, Any]]]:
        groups = self.library.find_duplicates()
        return [[_item_to_dict(i) for i in g] for g in groups]

    @Slot(str, result=int)
    def createPlaylist(self, name: str) -> int:
        pid = self.library.create_playlist(name)
        self.playlistsChanged.emit()
        return pid

    @Slot(result="QVariantList")
    def getPlaylists(self) -> list[dict[str, Any]]:
        return self.library.list_playlists()

    @Slot(int, int)
    def addToPlaylist(self, playlist_id: int, media_id: int) -> None:
        self.library.add_to_playlist(playlist_id, media_id)
        self.playlistsChanged.emit()

    @Slot(int, result="QVariantList")
    def getPlaylistItems(self, playlist_id: int) -> list[dict[str, Any]]:
        return [_item_to_dict(i) for i in self.library.get_playlist_items(playlist_id)]

    # ---------- Audio DSP & Equalizer ----------

    @Slot(result="QVariantList")
    def getEqPresets(self) -> list[str]:
        return list(EQ_PRESETS.keys())

    @Slot(result="QVariantList")
    def getEqFrequencies(self) -> list[int]:
        return list(EQ_FREQUENCIES_HZ)

    @Slot(result="QVariantList")
    def getEqBands(self) -> list[float]:
        return list(self.dsp.bands_db)

    @Slot(str)
    def applyEqPreset(self, preset_name: str) -> None:
        self.dsp.apply_preset(preset_name)
        self.eqChanged.emit()

    @Slot(int, float)
    def setEqBand(self, index: int, gain_db: float) -> None:
        self.dsp.set_band(index, gain_db)
        self.eqChanged.emit()

    @Slot(float, bool, bool, str)
    def updateAudioDsp(self, bass_db: float, surround: bool, normalize: bool, channel_mode: str) -> None:
        self.dsp.bass_boost_db = bass_db
        self.dsp.virtual_surround = surround
        self.dsp.normalize_loudness = normalize
        self.dsp.channel_mode = channel_mode
        self.eqChanged.emit()

    @Slot(result=str)
    def getCurrentFfmpegAudioFilter(self) -> str:
        return self.dsp.build_ffmpeg_filter()

    # ---------- Document Media Decoder ----------

    @Slot(str)
    def inspectDocumentAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            report = self.doc_pipeline.inspect(
                path,
                progress_cb=lambda pct, msg: self.docDecodeProgress.emit(pct, msg),
            )
            self._current_report = report
            cands = []
            for idx, c in enumerate(report.candidates):
                cands.append({
                    "index": idx,
                    "candidateId": c.candidate_id,
                    "location": c.source_location,
                    "encoding": " -> ".join(c.encoding_chain),
                    "formatName": c.signature.format_name,
                    "mediaKind": c.signature.media_kind,
                    "extension": c.signature.extension,
                    "confidence": int(c.signature.confidence * 100),
                    "estimatedBytes": c.estimated_bytes,
                    "requiresPassword": c.requires_password,
                    "snippet": c.raw_text_snippet,
                })
            self.docScanFinished.emit({
                "documentPath": report.document_path,
                "documentType": report.document_type,
                "fileSizeBytes": report.file_size_bytes,
                "textPreview": report.text_preview,
                "candidates": cands,
                "warnings": report.warnings,
                "error": report.error,
            })

        threading.Thread(target=_worker, daemon=True).start()

    # ---------- EMP 2.0: Discovery, Scenes, Enhancement, Continuity & Server ----------

    @Slot(str)
    def runMediaDiscovery(self, query: str) -> None:
        res = self.discovery.discover(query)
        self.discoveryResult.emit({
            "summary": res["summary"],
            "items": [_item_to_dict(i) for i in res["items"]],
        })

    @Slot(str)
    def analyzeVideoScenesAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            try:
                entries = self.scenes.analyze_video_scenes(path, max_scenes=10)
                self.sceneAnalysisFinished.emit([
                    {
                        "videoPath": e.video_path,
                        "videoUrl": QUrl.fromLocalFile(e.video_path).toString(),
                        "sceneIndex": e.scene_index,
                        "timestampSec": e.timestamp_sec,
                        "label": e.label,
                        "thumbnailUrl": QUrl.fromLocalFile(e.thumbnail_path).toString() if e.thumbnail_path else "",
                    }
                    for e in entries
                ])
            except Exception as exc:
                self.statusMessage.emit(f"Scene analysis failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, bool, bool, bool, float, float)
    def previewVideoEnhancementAsync(
        self, file_url_or_path: str, denoise: bool, sharpen: bool, hdr_tonemap: bool, brightness: float, contrast: float
    ) -> None:
        path = self._normalize_path(file_url_or_path)
        cfg = VideoEnhancementConfig(
            denoise=denoise, sharpen=sharpen, hdr_tonemap=hdr_tonemap,
            brightness=brightness, contrast=contrast,
        )

        def _worker() -> None:
            try:
                out_dir = Path.home() / ".edwin_media_player" / "enhance_preview"
                orig_p, enh_p = render_comparison_frames(path, out_dir, cfg, timestamp_sec=1.0)
                self.enhancementComparisonReady.emit(
                    QUrl.fromLocalFile(str(orig_p)).toString(),
                    QUrl.fromLocalFile(str(enh_p)).toString(),
                )
            except Exception as exc:
                self.statusMessage.emit(f"Enhancement preview failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str)
    def analyzeAudioProfileAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            rep = analyze_audio_profile(path)
            self.audioAnalysisFinished.emit({
                "profile": rep.detected_profile,
                "recommendedEq": rep.recommended_eq_preset,
                "summary": rep.summary,
            })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, result=str)
    def exportContinuityBundle(self, dest_dir_url_or_path: str) -> str:
        dest_dir = Path(self._normalize_path(dest_dir_url_or_path))
        out = export_sync_bundle(dest_dir / "emp_continuity_sync.json", self.library, self.eai, self.dsp)
        return str(out)

    @Slot(str, result=str)
    def importContinuityBundle(self, file_url_or_path: str) -> str:
        res = import_sync_bundle(self._normalize_path(file_url_or_path), self.library, self.eai, self.dsp)
        self.libraryChanged.emit()
        self.eaiChanged.emit()
        self.eqChanged.emit()
        return f"Synced {res['updated_positions']} resume position(s) & {res['merged_preferences']} preference(s)."

    @Slot(bool)
    def toggleMediaServer(self, start_server: bool) -> None:
        if start_server:
            url = self.media_server.start()
            self.mediaServerChanged.emit(True, url, self.media_server.auth_token)
        else:
            self.media_server.stop()
            self.mediaServerChanged.emit(False, "", "")

    @Slot(int, str)
    def decodeDocumentCandidateAsync(self, candidate_index: int, password: str) -> None:
        if not self._current_report or not (0 <= candidate_index < len(self._current_report.candidates)):
            self.docDecodeFinished.emit({"success": False, "error": "No valid candidate selected."})
            return

        cand = self._current_report.candidates[candidate_index]
        stem = Path(self._current_report.document_path).stem

        def _worker() -> None:
            res = self.doc_pipeline.decode_candidate(
                cand,
                password=password or None,
                stem=stem,
                progress_cb=lambda pct, msg: self.docDecodeProgress.emit(pct, msg),
            )
            if res.success:
                self._last_decoded_temp_path = res.temp_media_path
            self.docDecodeFinished.emit({
                "success": res.success,
                "tempPath": res.temp_media_path,
                "mediaUrl": QUrl.fromLocalFile(res.temp_media_path).toString() if res.temp_media_path else "",
                "formatName": res.signature.format_name if res.signature else "",
                "mediaKind": res.signature.media_kind if res.signature else "",
                "outputBytes": res.output_bytes,
                "encodingChain": " -> ".join(res.encoding_chain or []),
                "needsPassword": res.needs_password,
                "error": res.error,
            })

        threading.Thread(target=_worker, daemon=True).start()

    # ---------- EMP 2.0: Discovery, Scenes, Enhancement, Continuity & Server ----------

    @Slot(str)
    def runMediaDiscovery(self, query: str) -> None:
        res = self.discovery.discover(query)
        self.discoveryResult.emit({
            "summary": res["summary"],
            "items": [_item_to_dict(i) for i in res["items"]],
        })

    @Slot(str)
    def analyzeVideoScenesAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            try:
                entries = self.scenes.analyze_video_scenes(path, max_scenes=10)
                self.sceneAnalysisFinished.emit([
                    {
                        "videoPath": e.video_path,
                        "videoUrl": QUrl.fromLocalFile(e.video_path).toString(),
                        "sceneIndex": e.scene_index,
                        "timestampSec": e.timestamp_sec,
                        "label": e.label,
                        "thumbnailUrl": QUrl.fromLocalFile(e.thumbnail_path).toString() if e.thumbnail_path else "",
                    }
                    for e in entries
                ])
            except Exception as exc:
                self.statusMessage.emit(f"Scene analysis failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, bool, bool, bool, float, float)
    def previewVideoEnhancementAsync(
        self, file_url_or_path: str, denoise: bool, sharpen: bool, hdr_tonemap: bool, brightness: float, contrast: float
    ) -> None:
        path = self._normalize_path(file_url_or_path)
        cfg = VideoEnhancementConfig(
            denoise=denoise, sharpen=sharpen, hdr_tonemap=hdr_tonemap,
            brightness=brightness, contrast=contrast,
        )

        def _worker() -> None:
            try:
                out_dir = Path.home() / ".edwin_media_player" / "enhance_preview"
                orig_p, enh_p = render_comparison_frames(path, out_dir, cfg, timestamp_sec=1.0)
                self.enhancementComparisonReady.emit(
                    QUrl.fromLocalFile(str(orig_p)).toString(),
                    QUrl.fromLocalFile(str(enh_p)).toString(),
                )
            except Exception as exc:
                self.statusMessage.emit(f"Enhancement preview failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str)
    def analyzeAudioProfileAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            rep = analyze_audio_profile(path)
            self.audioAnalysisFinished.emit({
                "profile": rep.detected_profile,
                "recommendedEq": rep.recommended_eq_preset,
                "summary": rep.summary,
            })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, result=str)
    def exportContinuityBundle(self, dest_dir_url_or_path: str) -> str:
        dest_dir = Path(self._normalize_path(dest_dir_url_or_path))
        out = export_sync_bundle(dest_dir / "emp_continuity_sync.json", self.library, self.eai, self.dsp)
        return str(out)

    @Slot(str, result=str)
    def importContinuityBundle(self, file_url_or_path: str) -> str:
        res = import_sync_bundle(self._normalize_path(file_url_or_path), self.library, self.eai, self.dsp)
        self.libraryChanged.emit()
        self.eaiChanged.emit()
        self.eqChanged.emit()
        return f"Synced {res['updated_positions']} resume position(s) & {res['merged_preferences']} preference(s)."

    @Slot(bool)
    def toggleMediaServer(self, start_server: bool) -> None:
        if start_server:
            url = self.media_server.start()
            self.mediaServerChanged.emit(True, url, self.media_server.auth_token)
        else:
            self.media_server.stop()
            self.mediaServerChanged.emit(False, "", "")

    @Slot(str, str, result=str)
    def exportLastDecoded(self, dest_dir_url_or_path: str, filename: str) -> str:
        if not self._last_decoded_temp_path:
            return ""
        dest = self._normalize_path(dest_dir_url_or_path)
        try:
            out = self.doc_pipeline.export_decoded(self._last_decoded_temp_path, dest, filename)
            self.statusMessage.emit(f"Exported decoded media to {out}")
            return str(out)
        except Exception as exc:
            self.statusMessage.emit(f"Export failed: {exc}")
            return ""

    # ---------- Conversion Studio ----------

    @Slot(result="QVariantList")
    def getConversionProfiles(self) -> list[dict[str, Any]]:
        return [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "extension": p.extension,
                "audioOnly": p.audio_only,
            }
            for p in CONVERSION_PROFILES.values()
        ]

    @Slot(str, str, result=int)
    def estimateConversionSizeBytes(self, file_url_or_path: str, profile_id: str) -> int:
        path = self._normalize_path(file_url_or_path)
        prof = CONVERSION_PROFILES.get(profile_id)
        if not prof or not Path(path).exists():
            return 0
        meta = probe_media(path)
        return estimate_output_size_bytes(meta.duration_sec, prof)

    @Slot(str, str, str)
    def startConversionAsync(self, input_url_or_path: str, output_dir_url_or_path: str, profile_id: str) -> None:
        src = self._normalize_path(input_url_or_path)
        out_dir = self._normalize_path(output_dir_url_or_path)

        def _worker() -> None:
            try:
                out_path = convert_media(
                    src, out_dir, profile_id,
                    progress_cb=lambda pct, msg: self.conversionProgress.emit(pct, msg),
                    gpu_manager=self.egi,
                )
                self.conversionFinished.emit(True, str(out_path), f"Converted successfully: {out_path.name}")
            except Exception as exc:
                self.conversionFinished.emit(False, "", str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    # ---------- EMP 2.0: Discovery, Scenes, Enhancement, Continuity & Server ----------

    @Slot(str)
    def runMediaDiscovery(self, query: str) -> None:
        res = self.discovery.discover(query)
        self.discoveryResult.emit({
            "summary": res["summary"],
            "items": [_item_to_dict(i) for i in res["items"]],
        })

    @Slot(str)
    def analyzeVideoScenesAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            try:
                entries = self.scenes.analyze_video_scenes(path, max_scenes=10)
                self.sceneAnalysisFinished.emit([
                    {
                        "videoPath": e.video_path,
                        "videoUrl": QUrl.fromLocalFile(e.video_path).toString(),
                        "sceneIndex": e.scene_index,
                        "timestampSec": e.timestamp_sec,
                        "label": e.label,
                        "thumbnailUrl": QUrl.fromLocalFile(e.thumbnail_path).toString() if e.thumbnail_path else "",
                    }
                    for e in entries
                ])
            except Exception as exc:
                self.statusMessage.emit(f"Scene analysis failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, bool, bool, bool, float, float)
    def previewVideoEnhancementAsync(
        self, file_url_or_path: str, denoise: bool, sharpen: bool, hdr_tonemap: bool, brightness: float, contrast: float
    ) -> None:
        path = self._normalize_path(file_url_or_path)
        cfg = VideoEnhancementConfig(
            denoise=denoise, sharpen=sharpen, hdr_tonemap=hdr_tonemap,
            brightness=brightness, contrast=contrast,
        )

        def _worker() -> None:
            try:
                out_dir = Path.home() / ".edwin_media_player" / "enhance_preview"
                orig_p, enh_p = render_comparison_frames(path, out_dir, cfg, timestamp_sec=1.0)
                self.enhancementComparisonReady.emit(
                    QUrl.fromLocalFile(str(orig_p)).toString(),
                    QUrl.fromLocalFile(str(enh_p)).toString(),
                )
            except Exception as exc:
                self.statusMessage.emit(f"Enhancement preview failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str)
    def analyzeAudioProfileAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            rep = analyze_audio_profile(path)
            self.audioAnalysisFinished.emit({
                "profile": rep.detected_profile,
                "recommendedEq": rep.recommended_eq_preset,
                "summary": rep.summary,
            })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, result=str)
    def exportContinuityBundle(self, dest_dir_url_or_path: str) -> str:
        dest_dir = Path(self._normalize_path(dest_dir_url_or_path))
        out = export_sync_bundle(dest_dir / "emp_continuity_sync.json", self.library, self.eai, self.dsp)
        return str(out)

    @Slot(str, result=str)
    def importContinuityBundle(self, file_url_or_path: str) -> str:
        res = import_sync_bundle(self._normalize_path(file_url_or_path), self.library, self.eai, self.dsp)
        self.libraryChanged.emit()
        self.eaiChanged.emit()
        self.eqChanged.emit()
        return f"Synced {res['updated_positions']} resume position(s) & {res['merged_preferences']} preference(s)."

    @Slot(bool)
    def toggleMediaServer(self, start_server: bool) -> None:
        if start_server:
            url = self.media_server.start()
            self.mediaServerChanged.emit(True, url, self.media_server.auth_token)
        else:
            self.media_server.stop()
            self.mediaServerChanged.emit(False, "", "")

    # ---------- Network Streams ----------

    @Slot(str)
    def diagnoseStreamAsync(self, url: str) -> None:
        def _worker() -> None:
            diag = diagnose_stream(url, timeout_sec=5.0, probe=True)
            self.streamDiagnosed.emit({
                "url": diag.url,
                "protocol": diag.stream_protocol,
                "host": diag.host,
                "port": diag.port,
                "reachable": diag.reachable,
                "latencyMs": diag.latency_ms,
                "error": diag.error,
                "title": diag.metadata.title if diag.metadata else "",
                "resolution": diag.metadata.resolution_label if diag.metadata else "",
            })

        threading.Thread(target=_worker, daemon=True).start()

    # ---------- EMP 2.0: Discovery, Scenes, Enhancement, Continuity & Server ----------

    @Slot(str)
    def runMediaDiscovery(self, query: str) -> None:
        res = self.discovery.discover(query)
        self.discoveryResult.emit({
            "summary": res["summary"],
            "items": [_item_to_dict(i) for i in res["items"]],
        })

    @Slot(str)
    def analyzeVideoScenesAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            try:
                entries = self.scenes.analyze_video_scenes(path, max_scenes=10)
                self.sceneAnalysisFinished.emit([
                    {
                        "videoPath": e.video_path,
                        "videoUrl": QUrl.fromLocalFile(e.video_path).toString(),
                        "sceneIndex": e.scene_index,
                        "timestampSec": e.timestamp_sec,
                        "label": e.label,
                        "thumbnailUrl": QUrl.fromLocalFile(e.thumbnail_path).toString() if e.thumbnail_path else "",
                    }
                    for e in entries
                ])
            except Exception as exc:
                self.statusMessage.emit(f"Scene analysis failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, bool, bool, bool, float, float)
    def previewVideoEnhancementAsync(
        self, file_url_or_path: str, denoise: bool, sharpen: bool, hdr_tonemap: bool, brightness: float, contrast: float
    ) -> None:
        path = self._normalize_path(file_url_or_path)
        cfg = VideoEnhancementConfig(
            denoise=denoise, sharpen=sharpen, hdr_tonemap=hdr_tonemap,
            brightness=brightness, contrast=contrast,
        )

        def _worker() -> None:
            try:
                out_dir = Path.home() / ".edwin_media_player" / "enhance_preview"
                orig_p, enh_p = render_comparison_frames(path, out_dir, cfg, timestamp_sec=1.0)
                self.enhancementComparisonReady.emit(
                    QUrl.fromLocalFile(str(orig_p)).toString(),
                    QUrl.fromLocalFile(str(enh_p)).toString(),
                )
            except Exception as exc:
                self.statusMessage.emit(f"Enhancement preview failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str)
    def analyzeAudioProfileAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            rep = analyze_audio_profile(path)
            self.audioAnalysisFinished.emit({
                "profile": rep.detected_profile,
                "recommendedEq": rep.recommended_eq_preset,
                "summary": rep.summary,
            })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, result=str)
    def exportContinuityBundle(self, dest_dir_url_or_path: str) -> str:
        dest_dir = Path(self._normalize_path(dest_dir_url_or_path))
        out = export_sync_bundle(dest_dir / "emp_continuity_sync.json", self.library, self.eai, self.dsp)
        return str(out)

    @Slot(str, result=str)
    def importContinuityBundle(self, file_url_or_path: str) -> str:
        res = import_sync_bundle(self._normalize_path(file_url_or_path), self.library, self.eai, self.dsp)
        self.libraryChanged.emit()
        self.eaiChanged.emit()
        self.eqChanged.emit()
        return f"Synced {res['updated_positions']} resume position(s) & {res['merged_preferences']} preference(s)."

    @Slot(bool)
    def toggleMediaServer(self, start_server: bool) -> None:
        if start_server:
            url = self.media_server.start()
            self.mediaServerChanged.emit(True, url, self.media_server.auth_token)
        else:
            self.media_server.stop()
            self.mediaServerChanged.emit(False, "", "")

    # ---------- Edwin Intelligence & Plugins ----------

    @Slot(str)
    def askIntelligence(self, prompt: str) -> None:
        res = self.intelligence.query(prompt)
        self.intelligenceResult.emit({
            "intent": res.intent,
            "summary": res.summary,
            "items": [_item_to_dict(i) for i in res.items],
            "recommendations": res.recommendations,
            "action": res.action,
            "actionPayload": res.action_payload,
        })

    @Slot(result="QVariantList")
    def getPlugins(self) -> list[dict[str, Any]]:
        return [
            {
                "id": p.plugin_id,
                "name": p.name,
                "version": p.version,
                "category": p.category,
                "description": p.description,
                "enabled": p.enabled,
                "trusted": p.trusted,
            }
            for p in self.plugins.list_plugins()
        ]

    # ---------- VLC Keyboard Shortcuts & Profiles ----------

    @Slot(result=str)
    def getShortcutProfile(self) -> str:
        return self.shortcuts.profile

    @Slot(result="QVariantList")
    def getShortcutProfiles(self) -> list[str]:
        return list(self.shortcuts.PROFILES)

    @Slot(str)
    def setShortcutProfile(self, profile: str) -> None:
        if profile in ("VLC Classic", "Edwin Default"):
            self.shortcuts.reset_to_profile(profile)
            self.shortcutsChanged.emit()

    @Slot(result="QVariantList")
    def getShortcuts(self) -> list[dict[str, Any]]:
        return [
            {
                "actionId": b.action_id,
                "label": b.label,
                "category": b.category,
                "keySequence": b.key_sequence,
                "description": b.description,
            }
            for b in self.shortcuts.list_bindings()
        ]

    @Slot(str, str, bool, result=str)
    def updateShortcut(self, action_id: str, key_sequence: str, allow_override: bool) -> str:
        try:
            self.shortcuts.set_binding(action_id, key_sequence, allow_override=allow_override)
            self.shortcutsChanged.emit()
            return ""
        except ShortcutConflictError as exc:
            return str(exc)

    @Slot(str, result=str)
    def resolveShortcut(self, key_sequence: str) -> str:
        return self.shortcuts.resolve_action(key_sequence) or ""

    # ---------- Edwin Adaptive Intelligence (EAI) ----------

    @Slot(str, str)
    def observePreference(self, category: str, value: str) -> None:
        self.eai.observe(category, value)
        self.eaiChanged.emit()

    @Slot(result="QVariantMap")
    def getEaiDashboard(self) -> dict[str, Any]:
        return self.eai.get_dashboard_state()

    @Slot(result="QVariantList")
    def getEaiModes(self) -> list[str]:
        return list(EAI_MODES)

    @Slot(result="QVariantList")
    def getOptimizationProfiles(self) -> list[str]:
        return list(OPTIMIZATION_PROFILES)

    @Slot(str)
    def setEaiMode(self, mode: str) -> None:
        self.eai.set_mode(mode)
        self.eaiChanged.emit()

    @Slot(bool)
    def setEaiLearningPaused(self, paused: bool) -> None:
        self.eai.set_learning_paused(paused)
        self.eaiChanged.emit()

    @Slot(str)
    def setEaiOptimizationProfile(self, profile: str) -> None:
        self.eai.set_optimization_profile(profile)
        self.eaiChanged.emit()

    @Slot(str, str)
    def lockEaiPreference(self, category: str, value: str) -> None:
        self.eai.lock_preference(category, value)
        self.eaiChanged.emit()

    @Slot()
    def resetEaiPreferences(self) -> None:
        self.eai.reset_preferences()
        self.eaiChanged.emit()

    # ---------- Edwin GPU Intelligence (EGI) ----------

    @Slot(result="QVariantMap")
    def getEgiDashboard(self) -> dict[str, Any]:
        return self.egi.get_dashboard_state()

    @Slot(result="QVariantList")
    def getEgiPolicies(self) -> list[str]:
        return list(GPU_POLICIES)

    @Slot(result="QVariantList")
    def getEgiEncoderModes(self) -> list[str]:
        return list(ENCODER_MODES)

    @Slot(str)
    def setEgiPolicy(self, policy: str) -> None:
        if policy in GPU_POLICIES:
            self.egi.policy = policy
            self.egiChanged.emit()

    @Slot(str)
    def setEgiPreferredGpu(self, gpu_id: str) -> None:
        self.egi.preferred_gpu_id = gpu_id
        self.egi.policy = "Specific GPU"
        self.egiChanged.emit()

    @Slot(bool)
    def setEgiHwDecodeEnabled(self, enabled: bool) -> None:
        self.egi.hw_decode_enabled = enabled
        self.egiChanged.emit()

    @Slot(str)
    def setEgiEncoderMode(self, mode: str) -> None:
        if mode in ENCODER_MODES:
            self.egi.encoder_mode = mode
            self.egiChanged.emit()

    @Slot(bool)
    def setEgiAiGpuEnabled(self, enabled: bool) -> None:
        self.egi.ai_gpu_enabled = enabled
        self.egiChanged.emit()

    @Slot()
    def runEgiCapabilityCheckAsync(self) -> None:
        def _worker() -> None:
            res = run_lightweight_capability_check(self.egi.report)
            self.egiBenchmarkFinished.emit({
                "summary": res.summary,
                "usableDecoders": res.usable_hw_decoders,
                "usableEncoders": res.usable_hw_encoders,
                "onnxProviders": res.onnx_providers,
            })

        threading.Thread(target=_worker, daemon=True).start()

    # ---------- EMP 2.0: Discovery, Scenes, Enhancement, Continuity & Server ----------

    @Slot(str)
    def runMediaDiscovery(self, query: str) -> None:
        res = self.discovery.discover(query)
        self.discoveryResult.emit({
            "summary": res["summary"],
            "items": [_item_to_dict(i) for i in res["items"]],
        })

    @Slot(str)
    def analyzeVideoScenesAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            try:
                entries = self.scenes.analyze_video_scenes(path, max_scenes=10)
                self.sceneAnalysisFinished.emit([
                    {
                        "videoPath": e.video_path,
                        "videoUrl": QUrl.fromLocalFile(e.video_path).toString(),
                        "sceneIndex": e.scene_index,
                        "timestampSec": e.timestamp_sec,
                        "label": e.label,
                        "thumbnailUrl": QUrl.fromLocalFile(e.thumbnail_path).toString() if e.thumbnail_path else "",
                    }
                    for e in entries
                ])
            except Exception as exc:
                self.statusMessage.emit(f"Scene analysis failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, bool, bool, bool, float, float)
    def previewVideoEnhancementAsync(
        self, file_url_or_path: str, denoise: bool, sharpen: bool, hdr_tonemap: bool, brightness: float, contrast: float
    ) -> None:
        path = self._normalize_path(file_url_or_path)
        cfg = VideoEnhancementConfig(
            denoise=denoise, sharpen=sharpen, hdr_tonemap=hdr_tonemap,
            brightness=brightness, contrast=contrast,
        )

        def _worker() -> None:
            try:
                out_dir = Path.home() / ".edwin_media_player" / "enhance_preview"
                orig_p, enh_p = render_comparison_frames(path, out_dir, cfg, timestamp_sec=1.0)
                self.enhancementComparisonReady.emit(
                    QUrl.fromLocalFile(str(orig_p)).toString(),
                    QUrl.fromLocalFile(str(enh_p)).toString(),
                )
            except Exception as exc:
                self.statusMessage.emit(f"Enhancement preview failed: {exc}")

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str)
    def analyzeAudioProfileAsync(self, file_url_or_path: str) -> None:
        path = self._normalize_path(file_url_or_path)

        def _worker() -> None:
            rep = analyze_audio_profile(path)
            self.audioAnalysisFinished.emit({
                "profile": rep.detected_profile,
                "recommendedEq": rep.recommended_eq_preset,
                "summary": rep.summary,
            })

        threading.Thread(target=_worker, daemon=True).start()

    @Slot(str, result=str)
    def exportContinuityBundle(self, dest_dir_url_or_path: str) -> str:
        dest_dir = Path(self._normalize_path(dest_dir_url_or_path))
        out = export_sync_bundle(dest_dir / "emp_continuity_sync.json", self.library, self.eai, self.dsp)
        return str(out)

    @Slot(str, result=str)
    def importContinuityBundle(self, file_url_or_path: str) -> str:
        res = import_sync_bundle(self._normalize_path(file_url_or_path), self.library, self.eai, self.dsp)
        self.libraryChanged.emit()
        self.eaiChanged.emit()
        self.eqChanged.emit()
        return f"Synced {res['updated_positions']} resume position(s) & {res['merged_preferences']} preference(s)."

    @Slot(bool)
    def toggleMediaServer(self, start_server: bool) -> None:
        if start_server:
            url = self.media_server.start()
            self.mediaServerChanged.emit(True, url, self.media_server.auth_token)
        else:
            self.media_server.stop()
            self.mediaServerChanged.emit(False, "", "")

    @staticmethod
    def _normalize_path(url_or_path: str) -> str:
        s = url_or_path.strip()
        if s.startswith("file:///") or s.startswith("file://"):
            return QUrl(s).toLocalFile()
        return s
