"""Isolates which Python <-> Qt hand-off can crash (fault handler on). Each suspect runs alone, many times,
while a background thread makes garbage and calls Win32 through ctypes (like the executor does).

    python test/isolate_crash.py <A|B|C|D> [crash log]
      A  QTimer.singleShot(ms, threading.Event().set)    (the screenshot timer)
      B  QMetaObject.invokeMethod(qml, "f", Q_ARG("QVariant", dict))   (drawing a glow)
      C  Signal("QVariant").emit(dict) to a Python slot  (the glow signal)
      D  QTimer.singleShot(ms, lambda: ...)              (hide/quit by voice)
"""
import faulthandler
import os
import sys
import threading
import time

which = sys.argv[1]
fh = open(sys.argv[2] if len(sys.argv) > 2 else os.devnull, "w")
faulthandler.enable(file=fh, all_threads=True)
os.environ["QSG_RENDER_LOOP"] = "basic"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QMetaObject, QObject, Q_ARG, QTimer, QUrl, Signal  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402,F401
from app import winapi as w  # noqa: E402

app = QGuiApplication(sys.argv)
stop = False


def churn():                       # the executor's kind of background work
    while not stop:
        w.list_windows()
        w.monitors()
        [dict(a=i, b=[i] * 5) for i in range(200)]


threading.Thread(target=churn, daemon=True).start()
N = 30000
t0 = time.time()
if which == "A":
    fired = []
    for i in range(N):
        ev = threading.Event()
        QTimer.singleShot(0 if i % 3 else 1, ev.set)
        if i % 50 == 0:
            app.processEvents()
    end = time.time() + 2
    while time.time() < end:
        app.processEvents()
elif which == "B":
    eng = QQmlApplicationEngine()
    eng.loadData(b"import QtQuick\nimport QtQuick.Window\nWindow { property int n: 0; function addSpot(sp) { n += sp.rect ? 1 : 0 } }",
                 QUrl("inline.qml"))
    win = eng.rootObjects()[0]
    for i in range(N):
        QMetaObject.invokeMethod(win, "addSpot", Q_ARG("QVariant", {"rect": [i, 2.5, 30.0, 40.0]}))
        if i % 50 == 0:
            app.processEvents()
    print("qml saw", win.property("n"))
elif which == "C":
    class Src(QObject):
        spot = Signal("QVariant")
    got = [0]
    src = Src()
    src.spot.connect(lambda d: got.__setitem__(0, got[0] + (1 if d.get("rect") else 0)))
    for i in range(N):
        src.spot.emit({"rect": (i, 2, 3, 4)})
        if i % 50 == 0:
            app.processEvents()
    print("slot saw", got[0])
elif which == "D":
    hits = [0]
    for i in range(N):
        QTimer.singleShot(0, lambda i=i: hits.__setitem__(0, hits[0] + 1))
        if i % 50 == 0:
            app.processEvents()
    end = time.time() + 2
    while time.time() < end:
        app.processEvents()
    print("lambdas ran", hits[0])
stop = True
print(f"{which}: OK, {N} rounds in {time.time() - t0:.1f}s")
