# Contributing to Edwin Media Player (EMP)

Thank you for helping build **Edwin Media Player**! We welcome bug reports, feature proposals, documentation improvements, and pull requests.

## Development Setup

1. Fork and clone `https://github.com/e4win2006/EDWIN-PLAYER`.
2. Ensure **Python 3.11+** and **FFmpeg / FFprobe** are installed and on `PATH`.
3. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # Linux:   source .venv/bin/activate
   pip install -e ".[dev]"
   ```
4. Run the test suite before and after your changes:
   ```bash
   pytest -v
   ```

## Good First Issues (Codebase Starting Points)

- **Audio & Subtitle Polish**: Add additional subtitle format edge-case tests in [tests/test_subtitle_engine.py](tests/test_subtitle_engine.py).
- **Document Decoder Encodings**: Add new container signature checks in [emp/core/media_signatures.py](emp/core/media_signatures.py) with matching unit tests.
- **Shortcut Profiles**: Expand customizable shortcut presets in [emp/core/shortcuts.py](emp/core/shortcuts.py).
- **Android Build & UI**: Complete Android Gradle verification and expand Jetpack Compose views in [android/](android/).

## Pull Request Process

- Keep changes focused and modular; never replace real implementations with mocks.
- Update [EMP_DEVELOPMENT_STATUS.md](EMP_DEVELOPMENT_STATUS.md) if you complete or modify a subsystem.
- Confirm all `pytest -v` checks pass (including `test_qml_smoke.py` under `QT_QPA_PLATFORM=offscreen`).
- Target feature branches or `emp-2.0-latest` via Pull Request rather than pushing directly to `main`.
