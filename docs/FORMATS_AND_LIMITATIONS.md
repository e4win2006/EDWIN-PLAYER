# Supported Formats, Codecs & Platform Limitations

## Media Formats & Codecs

- **Video Containers**: MP4, MKV, AVI, MOV, WMV, FLV, WebM, MPEG, MPG, TS, M2TS, 3GP, VOB, OGV, ASF, DivX
- **Audio Formats**: MP3, FLAC, WAV, AAC, M4A, OGG, OPUS, WMA, ALAC, AIFF, APE, AMR, MIDI (platform-dependent)
- **Video Codecs**: H.264, H.265/HEVC, AV1, VP8, VP9, MPEG-2, MPEG-4, DivX, Xvid
- **Audio Codecs**: AAC, MP3, FLAC, Opus, Vorbis, AC3, EAC3, DTS, TrueHD, PCM
- **Subtitles**: SRT, VTT, ASS, SSA, SUB/IDX

## Known Platform-Specific Notes & Limitations

1. **Windows 11 Mica Backdrop**: Applied via `dwmapi.DwmSetWindowAttribute` on Windows 11; on Windows 10 or Linux, EMP falls back gracefully to its QML Liquid Glass translucent layers.
2. **Linux Compositor Blur**: On Wayland/X11 desktops without a blur-capable compositor, disable transparency or enable **Performance Mode** in Settings.
3. **Android Build Verification**: The Android Kotlin/Jetpack Compose/Media3 module (`android/`) is scaffolded and ready for Android Studio / Gradle, but was not compiled on this machine because `gradle` and `adb` are not installed in the current environment.
4. **Equalizer Live Audio Hook**: `AudioDSPConfig` (`emp/core/audio_dsp.py`) builds full 10-band FFmpeg `-af` filtergraphs and persists presets; real-time per-sample EQ in `QtMultimedia` QML requires a custom C++ `QAudioBufferOutput` / `libVLC` audio filter plugin in a future native build.
5. **Document Media Decoder Encryption**: Supports `EMPENC01` (AES-256-GCM) and standard password-protected ZIPs. Arbitrary unknown encryption formats cannot be decrypted without their specification.
