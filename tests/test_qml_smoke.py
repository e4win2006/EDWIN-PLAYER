import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from emp.ui.bridge import EmpBridge


def test_qml_liquid_glass_loads_offscreen(tmp_path):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["QT_QUICK_CONTROLS_STYLE"] = "Basic"
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    bridge = EmpBridge(db_path=tmp_path / "qml_smoke.db")
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("empBridge", bridge)

    qml_path = Path(__file__).resolve().parent.parent / "emp" / "ui" / "qml" / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))

    assert len(engine.rootObjects()) == 1, "QML Main.qml failed to instantiate!"
    bridge.shutdown()
