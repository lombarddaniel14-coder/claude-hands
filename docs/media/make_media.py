"""Draws the README's pictures from the real character code (nothing is captured from a real screen):

    docs/media/hero.gif    him, cycling through his moods
    docs/media/demo.gif    one command, start to finish
    docs/media/moods.png   every face on one sheet
    docs/media/logo.png    the still pixel guy

    python docs/media/make_media.py        (the app's Python: PySide6 + Pillow)
Windows open hidden (fully transparent, under everything) while they are drawn.
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
os.environ["QSG_RENDER_LOOP"] = "basic"
os.environ["QT_D3D_NO_VBLANK_THREAD"] = "1"

from PIL import Image  # noqa: E402
from PySide6.QtCore import Qt, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402,F401

app = QGuiApplication(sys.argv)


def load(qml_path=None, qml_text=None):
    eng = QQmlApplicationEngine()
    eng.addImportPath(os.path.join(ROOT, "app", "qml"))
    warns = []
    eng.warnings.connect(lambda ws: [warns.append(w.toString()) for w in ws])
    if qml_text:
        eng.loadData(qml_text.encode(), QUrl.fromLocalFile(os.path.join(HERE, "inline.qml")))
    else:
        eng.load(QUrl.fromLocalFile(qml_path))
    if not eng.rootObjects():
        raise SystemExit("could not load: " + "; ".join(warns))
    win = eng.rootObjects()[0]
    win.setOpacity(0.0)
    win.setFlags(win.flags() | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnBottomHint
                 | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
    win.setVisible(True)
    pump(0.4)
    return eng, win, warns


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.003)


def to_pil(img: QImage, scale_to_logical=True) -> Image.Image:
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    pil = Image.frombuffer("RGBA", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGBA", img.bytesPerLine(), 1)
    dpr = img.devicePixelRatio() or 1.0
    if scale_to_logical and dpr != 1.0:
        pil = pil.resize((round(img.width() / dpr), round(img.height() / dpr)), Image.LANCZOS)
    return pil.copy()


def record(qml_file, seconds, fps, out_gif, width=None):
    eng, win, warns = load(os.path.join(HERE, qml_file))
    frames, stamps, step = [], [], 1.0 / fps
    t0 = time.time()
    while True:
        t = time.time() - t0
        if t > seconds:
            break
        win.setProperty("t", t)
        pump(0.004)
        frames.append(to_pil(win.grabWindow()).convert("RGB"))
        stamps.append(t)
        left = step - ((time.time() - t0) - t)
        if left > 0:
            pump(left)
    # each frame lasts as long as it really did, so the GIF plays at true speed on a busy machine too
    stamps.append(seconds)
    durations = [max(20, int(round((b - a) * 1000))) for a, b in zip(stamps, stamps[1:])]
    if width:
        h = round(frames[0].height * width / frames[0].width)
        frames = [f.resize((width, h), Image.LANCZOS) for f in frames]
    pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    pal[0].save(out_gif, save_all=True, append_images=pal[1:], duration=durations, loop=0, optimize=True, disposal=1)
    print(f"{out_gif}: {len(frames)} frames, {os.path.getsize(out_gif) // 1024} KB", "warnings:", warns)


def label(m, extra):
    if m == "idle" and "talking: true" in extra:
        return "talking"
    if m == "watching" and "watchUnread" in extra:
        return "spotted something"
    return {"notes": "taking notes", "watching": "watch mode", "timer": "study timer", "alarm": "time's up"}.get(m, m)


def moods_sheet(out_png):
    moods = [("idle", ""), ("listening", "level: 0.7"), ("thinking", ""), ("working", "lookX: 1"), ("typing", ""),
             ("happy", ""), ("love", ""), ("laughing", "talking: true"), ("sorry", ""), ("confused", ""), ("sleepy", ""),
             ("excited", ""), ("notes", "paperLines: 4"), ("idle", "talking: true"),
             ("watching", ""), ("watching", "watchUnread: 1"), ("timer", "timerEnd: 1; timerTotal: 1500000; timerLeftMs: 1500000"),
             ("alarm", "timerEnd: 1; timerTotal: 1500000; timerLeftMs: 0")]
    cells = []
    for m, extra in moods:
        cells.append(f'''Rectangle {{ width: 170; height: 190; radius: 16; color: "#161B22"; border.color: "#30363D"
            Mascot {{ anchors.horizontalCenter: parent.horizontalCenter; y: -2; s: 84; mood: "{m}"; {extra} }}
            Text {{ anchors.horizontalCenter: parent.horizontalCenter; y: 156; text: "{label(m, extra)}"; color: "#C9D1D9"
                   font.family: "Segoe UI"; font.pixelSize: 15; font.weight: Font.DemiBold }} }}''')
    qml = f'''import QtQuick
import QtQuick.Window
import UI
Window {{ width: 6 * 170 + 7 * 14; height: 3 * 190 + 4 * 14; color: "#0D1117"
    Grid {{ x: 14; y: 14; columns: 6; spacing: 14
        {"".join(cells)} }} }}'''
    eng, win, warns = load(qml_text=qml)
    pump(0.6)
    to_pil(win.grabWindow()).save(out_png)
    print(out_png, "warnings:", warns)


def logo(out_png):
    qml = '''import QtQuick
import QtQuick.Window
import UI
Window { width: 12 * 18 + 40; height: 8 * 18 + 40; color: "transparent"
    PixelGuy { x: 20; y: 20; unit: 18 } }'''
    QQuickWindow.setDefaultAlphaBuffer(True)
    eng, win, warns = load(qml_text=qml)
    to_pil(win.grabWindow()).save(out_png)
    print(out_png, "warnings:", warns)


if __name__ == "__main__":
    logo(os.path.join(HERE, "logo.png"))
    moods_sheet(os.path.join(HERE, "moods.png"))
    record("Hero.qml", 13.8, 15, os.path.join(HERE, "hero.gif"), width=440)
    record("Demo.qml", 7.6, 15, os.path.join(HERE, "demo.gif"), width=880)
