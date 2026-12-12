"""Entry point for Edwin Media Player (EMP) Desktop Application (Windows & Linux)."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from emp.ui.bridge import EmpBridge


def _enable_windows_mica_backdrop(hwnd: int) -> None:
    """Apply Windows 11 dark mode & Mica/Acrylic DWM attributes when running on Windows 11."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        DWMWA_SYSTEMBACKDROP_TYPE = 38
        DWMSBT_MAINWINDOW = 2  # Mica
        dark = ctypes.c_int(1)
        backdrop = ctypes.c_int(DWMSBT_MAINWINDOW)
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ctypes.byref(dark), ctypes.sizeof(dark))
        dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    # Prefer FFmpeg multimedia backend & Basic Quick Controls style for custom Liquid Glass controls
    os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

    log_dir = Path.home() / ".edwin_media_player"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "emp_startup.log"

    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        meipass = Path(sys._MEIPASS)
        qml_dir = meipass / "PySide6" / "qml"
        if qml_dir.exists():
            os.environ.setdefault("QML2_IMPORT_PATH", str(qml_dir))
            os.environ.setdefault("QML_IMPORT_PATH", str(qml_dir))
        base_emp = meipass / "emp"
    else:
        base_emp = Path(__file__).resolve().parent

    try:
        app = QGuiApplication(argv if argv is not None else sys.argv)
        app.setApplicationName("Edwin Media Player 2.0")
        app.setOrganizationName("EdwinMedia")
        app.setApplicationVersion("2.0.0")

        bridge = EmpBridge()
        app.aboutToQuit.connect(bridge.shutdown)

        engine = QQmlApplicationEngine()
        qml_warnings: list[str] = []
        engine.warnings.connect(lambda ws: qml_warnings.extend(w.toString() for w in ws))
        engine.rootContext().setContextProperty("empBridge", bridge)

        qml_path = base_emp / "ui" / "qml" / "Main.qml"
        engine.load(QUrl.fromLocalFile(str(qml_path)))

        if not engine.rootObjects():
            log_file.write_text("QML load failed:\n" + "\n".join(qml_warnings), encoding="utf-8")
            bridge.shutdown()
            return 1

        root_win = engine.rootObjects()[0]
        try:
            hwnd = int(root_win.winId())
            _enable_windows_mica_backdrop(hwnd)
        except Exception:
            pass

        return app.exec()
    except Exception as exc:
        import traceback
        log_file.write_text(traceback.format_exc(), encoding="utf-8")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
