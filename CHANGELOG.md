# Changelog

## [2.0.0] - 2026-12-12
### Added
- **Intelligent Media Discovery** (`emp/discovery/media_discovery.py`): Movie/TV title parsing, smart collections, and offline natural-language discovery.
- **Scene Intelligence** (`emp/discovery/scene_intelligence.py`): Opt-in FFmpeg scene-transition detection, thumbnail caching, and searchable scene index.
- **Video Enhancement Studio** (`emp/studio/video_enhancer.py`): Denoise, sharpen, color adjustment, HDR tone mapping, and original-vs-enhanced frame comparison.
- **Advanced Audio Intelligence** (`emp/studio/audio_intelligence.py`): Audio profile detection, FFmpeg `volumedetect` analysis, and dialogue enhancement.
- **Cross-Device Continuity & EMP Media Server** (`emp/ecosystem/`): SHA-256 verified sync bundle export/import and token-authenticated HTTP 206 range-streaming LAN server.
- **Edwin GPU Intelligence (EGI)** (`emp/gpu/`): Multi-GPU detection, FFmpeg hwaccel/encoder selection, ONNX Runtime providers, CPU fallback, and GPU Control Center UI.
- **Edwin Adaptive Intelligence (EAI)** (`emp/core/adaptive_intelligence.py`): Local privacy-first preference learning and explainable track selection.
- **VLC Feature Parity** (`emp/core/shortcuts.py`, `PlayerView.qml`): VLC Classic shortcuts, multi-audio track switching, and embedded/external subtitle support.
- **Windows Packaging**: PyInstaller spec (`EdwinMediaPlayer.spec`) and custom Liquid Glass icon (`assets/emp_icon.ico`).

## [1.0.0] - 2026-12-11
### Added
- Initial release of Edwin Media Player with Qt 6 / QML Liquid Glass UI, Universal Document Media Decoder (TXT/PDF/HTML/JSON + `EMPENC01` AES-256-GCM), SQLite library, Conversion Studio, and Android Jetpack Compose + Media3 scaffold.
