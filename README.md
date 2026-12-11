# Edwin Media Player (EMP)

**Beyond Playback. Beyond Formats.**  
*One player. Every format. Every source.*

Edwin Media Player (EMP) is a cross-platform, offline-first, privacy-focused multimedia platform built for **Windows 10/11**, **Linux**, and **Android**, featuring a **Liquid Glass** user interface, **FFmpeg / Qt 6 Multimedia** playback, **Document Media Decoder** (TXT, PDF, HTML, XML, JSON, MD, CSV), **Conversion Studio**, **10-band Audio DSP**, and **Edwin Intelligence** (offline natural-language assistant).

---

## Key Capabilities

1. **Universal Playback Engine** (`Qt 6 Multimedia + FFmpeg` on Desktop, `Media3 ExoPlayer` on Android)
   - Hardware acceleration with software fallback, 4K/8K & HDR10 support where hardware permits
   - Speed control (`0.25x`–`4.0x`), A-B repeat, frame stepping, resume playback, screenshots
2. **Document Media Decoder** (`emp/document_decoder/`)
   - Safely inspects TXT, PDF (via PyMuPDF), HTML, XML, JSON, Markdown, and CSV files
   - Detects Base64, URL-safe Base64, Hexadecimal, Data URIs, Binary bitstrings, Quoted-Printable, and GZIP/ZLIB layers
   - Validates magic-byte signatures (`MP3`, `FLAC`, `WAV`, `AAC`, `MP4`, `MKV`, `WebM`, `AVI`, `Ogg/Opus`, etc.)
   - Plays directly from isolated temporary buffers and exports safely without overwriting files
   - Supports password-protected `EMPENC01` (AES-256-GCM + PBKDF2-HMAC-SHA256) and standard ZIP containers
3. **Liquid Glass Design System** (`emp/ui/qml/` & `android/.../ui/`)
   - 6 reusable glass materials (Primary, Secondary, Deep, Frosted, Interactive, Highlight)
   - Midnight Dark & Frosted Light modes, customizable accent colors, Reduced Motion & Performance Mode
   - Windows 11 DWM Mica backdrop integration with graceful fallback on Linux
4. **Media Conversion & Processing Studio** (`emp/core/conversion_studio.py`)
   - FFmpeg profiles for Mobile, Desktop HD, Archival HEVC, WebM, Audio Extraction (MP3/FLAC), and Fast Remux
   - Real-time output size estimation and progress tracking
5. **Smart Media Library & Edwin Intelligence** (`emp/core/library_db.py`, `emp/core/edwin_intelligence.py`)
   - SQLite library, duplicate detection, playlists, watch history, natural-language queries

---

## Quick Start (Windows & Linux Desktop)

### Prerequisites
- **Python 3.11+**
- **FFmpeg & FFprobe** on `PATH` (already detected on this system)

### Run from the Virtual Environment (Windows)
```powershell
.\.venv\Scripts\python.exe -m emp.main
```

### Fresh Install (Windows / Linux)
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux:   source .venv/bin/activate
pip install -e ".[dev]"
python -m emp.main
```

### Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Android Build (Kotlin + Jetpack Compose + Media3)

Open `android/` in **Android Studio** (or build with Gradle 8.5+ and Android SDK 35):
```bash
cd android
./gradlew assembleDebug
```
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/FORMATS_AND_LIMITATIONS.md](docs/FORMATS_AND_LIMITATIONS.md) for full details.
