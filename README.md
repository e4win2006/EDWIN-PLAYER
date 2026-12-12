<p align="center">
  <img src="assets/emp_banner.png" alt="Edwin Media Player 2.0 Banner" width="100%" />
</p>

<p align="center">
  <strong>Beyond Playback. Beyond Formats. Beyond Expectations.</strong><br/>
  An offline-first, privacy-respecting, Liquid Glass universal media player for Windows, Linux, and Android.
</p>

<p align="center">
  <a href="https://github.com/e4win2006/EDWIN-PLAYER/actions/workflows/ci.yml"><img src="https://github.com/e4win2006/EDWIN-PLAYER/actions/workflows/ci.yml/badge.svg" alt="CI Status"/></a>
  <a href="LICENSE"><img src="https://github.com/e4win2006/EDWIN-PLAYER/blob/emp-2.0-latest/LICENSE" alt="MIT License"/></a>
  <img src="https://img.shields.io/badge/Version-2.0.0-A78BFA.svg" alt="Version 2.0.0"/>
  <img src="https://img.shields.io/badge/Python-3.11%2B-34D399.svg" alt="Python 3.11+"/>
  <img src="https://img.shields.io/badge/Qt-6%20%2F%20QML-22D3EE.svg" alt="Qt 6 QML"/>
</p>

---

## Why Edwin Media Player 2.0?

**Edwin Media Player (EMP 2.0)** combines VLC-grade playback compatibility with a layered **Liquid Glass** interface, **Document Media Decoding** (extracting and playing audio/video embedded inside TXT, PDF, HTML, and JSON files), **Edwin Adaptive Intelligence (EAI)**, and **Edwin GPU Intelligence (EGI)**—all running locally without mandatory accounts or telemetry.

---

## Screenshots (Genuine Application Captures)

| Home & Offline Intelligence | Document Media Decoder |
| :---: | :---: |
| ![Home View](docs/screenshots/01_home.png) | ![Document Decoder](docs/screenshots/02_document_decoder.png) |

| Edwin GPU Control Center (EGI) | Edwin Adaptive Intelligence (EAI) |
| :---: | :---: |
| ![GPU Control Center](docs/screenshots/03_gpu_control_center.png) | ![EAI Center](docs/screenshots/04_eai_center.png) |

| 10-Band Equalizer & Audio DSP |
| :---: |
| ![Equalizer](docs/screenshots/05_equalizer.png) |

---

## Key Features & Compatibility Matrix

| Capability | Status | Details |
| :--- | :---: | :--- |
| **Universal Playback** | Implemented | MP4, MKV, AVI, MOV, WMV, FLV, WebM, MPEG, TS, M2TS, 3GP, MP3, FLAC, WAV, AAC, M4A, OGG, Opus via Qt 6 `QtMultimedia` (FFmpeg backend) |
| **VLC Keyboard Parity** | Implemented | `VLC Classic`, `Edwin Default`, and `Custom` profiles with conflict detection (`Space`, `F`, `B`, `V`, `J`/`K`, `A`, `Z`, `E`, `I`, etc.) |
| **Multi-Audio & Subtitles** | Implemented | Embedded audio/subtitle enumeration (`ffprobe` + runtime switching) + external `.srt`/`.vtt`/`.ass`/`.ssa`/`.zip` discovery |
| **Document Media Decoder** | Implemented | Safe TXT, PDF (`pymupdf`), HTML, XML, JSON, MD, CSV extraction; Base64, Hex, Data URI, GZIP/ZLIB, `EMPENC01` (AES-256-GCM) |
| **Edwin GPU Intelligence (EGI)** | Implemented | Multi-GPU detection, `ffmpeg` hwaccels/encoders (`NVENC`/`AMF`/`QSV`/`VA-API`), ONNX providers, automatic CPU fallback |
| **Edwin Adaptive Intelligence (EAI)** | Implemented | Local SQLite preference learning (requires ≥2 observations), hardware profiling, explainable adaptations |
| **Media Discovery & Scene Intelligence** | Implemented | Movie/TV parsing, smart collections, opt-in FFmpeg scene detection & thumbnail search |
| **Video Enhancement & Audio Studio** | Implemented | Denoise, sharpen, HDR tone-map, original-vs-enhanced comparison, `volumedetect` audio profiling |
| **Continuity & EMP Media Server** | Implemented | SHA-256 verified sync bundle export/import + token-authenticated LAN HTTP `206` range-streaming server |
| **Android App (Kotlin + Media3)** | Scaffolded | Jetpack Compose + Media3 ExoPlayer + `DocumentDecoderBridge` + `AndroidGpuProfiler` (requires Android Studio / Gradle to compile) |

For a complete, honest audit of every subsystem, see [EMP_DEVELOPMENT_STATUS.md](EMP_DEVELOPMENT_STATUS.md).

---

## System Requirements

- **Windows**: Windows 10 (1903+) or Windows 11 (x64), 4 GB+ RAM (8 GB+ recommended for 4K/HEVC), FFmpeg/FFprobe on `PATH`.
- **Linux**: Modern x64 distribution (Ubuntu 22.04+, Fedora, Arch) with Qt 6 runtime libraries (`libegl1`, `libxkbcommon0`, `libopengl0`), Python 3.11+, FFmpeg/FFprobe.
- **Android**: Android 8.0 (API 26)+, compile SDK 35 (build via Android Studio / Gradle).

---

## Installation & Quick Start

### 1. Download Release (Recommended for End Users)
Download the latest archive and `.sha256` checksum from **[GitHub Releases](https://github.com/e4win2006/EDWIN-PLAYER/releases)** once published:
- **Windows**: Extract `EdwinMediaPlayer-Windows-x64.zip` and run `EdwinMediaPlayer.exe`.
- **Linux**: Extract `EdwinMediaPlayer-Linux-x64.tar.gz` and run `./EdwinMediaPlayer`.

### 2. Run or Build from Source (Developers)

```bash
git clone https://github.com/e4win2006/EDWIN-PLAYER.git
cd EDWIN-PLAYER

python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux:   source .venv/bin/activate

pip install -e ".[dev]"
python -m emp.main
```

#### Build Standalone Windows Executable
```powershell
pip install pyinstaller
pyinstaller --noconfirm --clean EdwinMediaPlayer.spec
```
Output is generated at `dist/EdwinMediaPlayer/EdwinMediaPlayer.exe`.

#### Run Automated Tests
```bash
QT_QPA_PLATFORM=offscreen QT_QUICK_CONTROLS_STYLE=Basic pytest -v
```

---

## Troubleshooting & FAQ

- **Startup takes ~7 seconds on Windows `.exe`?** PyInstaller unpacks Qt 6 QML and ONNX Runtime on cold start; subsequent runs are faster. Check `%USERPROFILE%\.edwin_media_player\emp_startup.log` if an error occurs.
- **No audio/video or `ffprobe not found`?** Ensure `ffmpeg` and `ffprobe` are installed and available on your system `PATH`.
- **Linux compositor blur issues?** Enable **Performance Mode** or disable transparency in **Settings**.
- **Does EMP upload my media or history?** No. EMP is offline-first with zero telemetry and no mandatory accounts.

---

## Roadmap

- **v2.0.0 (Current)**: Universal playback, VLC shortcuts, Document Media Decoder, EAI, EGI, Media Discovery, Scene Intelligence, Enhancement Studio, Continuity & LAN Media Server.
- **v2.1.0 (Next)**: Real-time C++ `QAudioBufferOutput` 10-band EQ filter, signed release installers (MSI/AppImage), and full Android APK CI builds.
- **v2.2.0**: Sandboxed third-party plugin loader and optional local Whisper speech-to-text subtitle transcription.

---

## Documentation Index

- [Documentation Hub](docs/README.md)
- [Architecture & Security Design](docs/ARCHITECTURE.md)
- [Supported Formats & Platform Limitations](docs/FORMATS_AND_LIMITATIONS.md)
- [Subsystem Implementation Inventory](EMP_DEVELOPMENT_STATUS.md)
- [Contributing Guide](CONTRIBUTING.md) • [Security Policy](SECURITY.md) • [Support](SUPPORT.md) • [Changelog](CHANGELOG.md)

---

## Third-Party Acknowledgements

EMP builds on **Qt 6 / PySide6**, **FFmpeg / FFprobe**, **PyMuPDF**, **cryptography**, **ONNX Runtime**, **psutil**, **Pillow**, **mutagen**, and **AndroidX Media3**.

## License

Licensed under the [MIT License](LICENSE).
