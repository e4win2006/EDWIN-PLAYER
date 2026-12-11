# Edwin Media Player — Architecture & Design Decisions

## 1. Cross-Platform Strategy

- **Desktop (Windows 10/11 & Linux)**: Python 3.11+ + **Qt 6 / QML** (`PySide6`) with the **FFmpeg** multimedia backend (`QT_MEDIA_BACKEND=ffmpeg`) and `ffprobe`/`ffmpeg` CLI integration for deep inspection, frame capture, and Conversion Studio.
  - **Why Qt 6 / QML + Python**: Delivers GPU-accelerated QML scene-graph rendering, `QtMultimedia` FFmpeg playback, native Windows 11 DWM Mica integration (`emp/main.py`), and rapid, maintainable modular development without sacrificing native performance.
- **Android**: Native **Kotlin + Jetpack Compose + AndroidX Media3 (ExoPlayer)** (`android/`), providing hardware-accelerated `MediaCodec` decoding, `MediaSessionService` background playback, lock-screen/notification controls, audio focus handling, and Picture-in-Picture (`MainActivity.kt`).

## 2. Security & Privacy Architecture (`emp/core/security.py`)

Every document, archive, encoded payload, and network stream is treated as **untrusted input**:
- **No Script Execution**: PDFs and HTML/XML/JSON documents are parsed strictly as data (`pymupdf` text/attachment extraction only).
- **Decompression Bomb Protection**: `safe_zlib_decompress` enforces both `DEFAULT_MAX_DECODED_BYTES` (512 MB) and `DEFAULT_MAX_DECOMPRESSION_RATIO` (50:1).
- **Malformed PDF Limits**: `DEFAULT_MAX_DOCUMENT_BYTES` (128 MB) and `DEFAULT_MAX_PDF_PAGES` (2000).
- **Path Traversal & Non-Clobbering**: `validate_safe_path`, `sanitize_filename`, and `ensure_non_clobber_path` guarantee original documents and existing exports are never overwritten.
- **Cryptography (`emp/document_decoder/crypto_container.py`)**: `EMPENC01` uses PBKDF2-HMAC-SHA256 (310,000 iterations) + AES-256-GCM authenticated encryption. Unknown ciphertexts are never claimed to be decryptable with a password alone.

## 3. Liquid Glass Design System

Implemented in `emp/ui/qml/theme/LiquidGlassTheme.qml` and `emp/ui/qml/components/GlassPanel.qml` with 6 distinct glass materials, top-edge specular refraction lines, customizable accent colors, Dark/Light themes, Reduced Motion, and Performance Mode.
