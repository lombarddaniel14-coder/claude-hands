r"""Draws the little guy in every mood onto one picture, for a design check. Hidden window, nothing on screen.

    python test/render_mascot.py <out.png> [size] [character id]

With a character id (a folder in %USERPROFILE%\.claudehands\characters), draws that character instead.
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["QSG_RENDER_LOOP"] = "basic"
os.environ["QT_D3D_NO_VBLANK_THREAD"] = "1"

from PySide6.QtCore import Qt, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402,F401  (so root windows come back as QQuickWindow)

out = sys.argv[1]
size = int(sys.argv[2]) if len(sys.argv) > 2 else 84
skin = "null"
if len(sys.argv) > 3:
    import json
    from app import characters
    spec = characters.load(sys.argv[3])
    if not spec:
        print("no such character", sys.argv[3]); sys.exit(1)
    skin = json.dumps(spec)
moods = [("idle", {}), ("listening", {"level": 0.7}), ("thinking", {}), ("working", {"lookX": 1, "lookY": -0.3}),
         ("typing", {}), ("talking", {"talking": True}), ("happy", {}), ("love", {}), ("laughing", {}),
         ("sorry", {}), ("confused", {}), ("sleepy", {}), ("notes", {}), ("excited", {}),
         ("watching", {}), ("spotted", {"watchUnread": 1}), ("timer", {"timerEnd": "Date.now() + 1500000", "timerTotal": 1500000}),
         ("last minute", {"timerEnd": "Date.now() + 42000", "timerTotal": 1500000}), ("alarm", {"timerDone": True})]
items = []
for i, (m, props) in enumerate(moods):
    extra = "; ".join(f"{k}: {str(v).lower() if isinstance(v, bool) else v}" for k, v in props.items())
    mood = {"talking": "idle", "spotted": "watching", "last minute": "timer"}.get(m, m)
    items.append(f'''Column {{ spacing: 4
        Rectangle {{ width: {size * 1.7}; height: {size * 2.0}; radius: 14; color: {"'#E6E8EC'" if i % 2 else "'#1B1E23'"}
            Mascot {{ anchors.centerIn: parent; s: {size}; mood: "{mood}"; skin: {skin}; {extra} }} }}
        Text {{ text: "{m}"; color: "white"; font.pixelSize: 14; anchors.horizontalCenter: parent.horizontalCenter }} }}''')
qml = f'''import QtQuick
import QtQuick.Window
import UI
Window {{
    width: {int(size * 1.7 * 7 + 80)}; height: {int((size * 2.0 + 24) * 3 + 40)}; color: "#0E0F12"
    Grid {{ x: 10; y: 10; columns: 7; spacing: 10
        {"".join(items)}
    }}
}}'''
app = QGuiApplication(sys.argv)
eng = QQmlApplicationEngine()
eng.addImportPath(os.path.join(ROOT, "app", "qml"))
warns = []
eng.warnings.connect(lambda ws: [warns.append(w.toString()) for w in ws])
eng.loadData(qml.encode(), QUrl.fromLocalFile(os.path.join(ROOT, "app", "qml", "x.qml")))
if not eng.rootObjects():
    print("LOAD FAILED", warns); sys.exit(1)
win = eng.rootObjects()[0]
win.setOpacity(0.0)
win.setFlags(win.flags() | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnBottomHint | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
win.setVisible(True)
end = time.time() + 1.2
while time.time() < end:
    app.processEvents()
    time.sleep(0.01)
win.grabWindow().save(out)
print("saved", out, "warnings:", warns)
