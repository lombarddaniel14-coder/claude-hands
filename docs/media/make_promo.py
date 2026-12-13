"""Renders the README's 30-second promo video from the real character code (nothing is captured from a real
screen): docs/media/promo.mp4 (1080p) and docs/media/promo.gif (for the README, which plays GIFs inline).

    python docs/media/make_promo.py                                   him, into docs/media
    python docs/media/make_promo.py --character <id> --out <file>     your own character (keep that one private)
    python docs/media/make_promo.py --stills 3,9,13 --out <folder>    a few frames as PNGs, for a look
    python docs/media/make_promo.py --tall --out <file.mp4>           the 4:5 cut (1080x1350) for phone feeds like LinkedIn

Frame-exact on any PC: Qt's fixed animation step (QSG_FIXED_ANIMATION_STEP) moves every animation and timer
16 ms per tick, and a frame is taken every 2 ticks, so a slow or busy machine renders slower, never jerkier.
The window is drawn hidden (fully transparent, under everything). Needs ffmpeg on PATH.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
os.environ["QSG_RENDER_LOOP"] = "basic"
os.environ["QSG_FIXED_ANIMATION_STEP"] = "1"
os.environ["QT_D3D_NO_VBLANK_THREAD"] = "1"

from PySide6.QtCore import Qt, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QTransform  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402,F401

SECONDS = 30.0
FPS = 30
MS_PER_FRAME = 32          # two fixed animation steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--character", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--stills", default="")
    ap.add_argument("--gif-width", type=int, default=880)
    ap.add_argument("--tall", action="store_true")
    a = ap.parse_args()
    if a.tall and not a.stills and not (a.out and a.out.lower().endswith(".mp4")):
        raise SystemExit("--tall needs --out <file.mp4> (the README's files stay 16:9)")
    if a.tall:
        # a window can't be taller than the screen, so the 1280 x 1600 scene is drawn on its side in a
        # 1600 x 1280 window at a fixed 0.9 scale (1440 x 1152 pixels), and each frame is turned upright
        os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
        os.environ["QT_SCALE_FACTOR"] = "0.9"

    app = QGuiApplication(sys.argv)
    eng = QQmlApplicationEngine()
    eng.addImportPath(os.path.join(ROOT, "app", "qml"))
    props = {"tall": True} if a.tall else {}
    if a.character:
        from app import characters
        spec = characters.load(a.character)
        if not spec:
            raise SystemExit(f"no such character: {a.character}")
        props["skin"] = spec
    if props:
        eng.setInitialProperties(props)
    warns = []
    eng.warnings.connect(lambda ws: [warns.append(w.toString()) for w in ws])
    eng.load(QUrl.fromLocalFile(os.path.join(HERE, "Promo.qml")))
    if not eng.rootObjects():
        raise SystemExit("could not load Promo.qml: " + "; ".join(warns))
    win = eng.rootObjects()[0]
    win.setOpacity(0.0)
    win.setFlags(win.flags() | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnBottomHint
                 | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
    win.setVisible(True)

    stills = sorted(float(x) for x in a.stills.split(",") if x.strip()) if a.stills else []
    frames = int(SECONDS * FPS)
    wanted = sorted({int(round(s * FPS)) for s in stills}) if stills else list(range(frames))
    out_dir = a.out or HERE
    mp4 = a.out if (a.out and a.out.lower().endswith(".mp4")) else os.path.join(HERE, "promo.mp4")
    ff = None
    t0 = time.time()
    for k in range(max(wanted) + 1):
        target = MS_PER_FRAME * k
        while win.property("clock") < target - 0.5:
            app.processEvents()
            time.sleep(0.0005)
        if k not in wanted:
            continue
        img = win.grabWindow().convertToFormat(QImage.Format.Format_RGB888)
        if a.tall:
            img = img.transformed(QTransform().rotate(90))
        if stills:
            os.makedirs(out_dir, exist_ok=True)
            img.save(os.path.join(out_dir, f"promo-{k / FPS:05.2f}s.png"))
            continue
        if ff is None:
            w, h = img.width(), img.height()
            size = "1080:1350" if a.tall else "1920:1080"
            if abs(w / h - (0.8 if a.tall else 16 / 9)) > 0.01:
                raise SystemExit(f"the window came out {w}x{h}, not the scene's shape (a screen too small to hold it?)")
            ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
            ff = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                                   "-r", str(FPS), "-i", "-", "-vf", f"scale={size}:flags=lanczos", "-c:v", "libx264",
                                   "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4],
                                  stdin=subprocess.PIPE)
        bpl = img.bytesPerLine()
        raw = bytes(img.constBits())
        row = img.width() * 3
        ff.stdin.write(raw if bpl == row else b"".join(raw[y * bpl:y * bpl + row] for y in range(img.height())))
        if k % 90 == 0:
            print(f"  {k / FPS:4.1f} s of {SECONDS:.0f} ({time.time() - t0:.0f} s so far)", flush=True)
    if stills:
        print("stills in", out_dir, "warnings:", warns)
        return
    ff.stdin.close()
    ff.wait()
    print(f"{mp4}: {os.path.getsize(mp4) // 1024} KB in {time.time() - t0:.0f} s", "warnings:", warns)
    if not a.out:          # the README's GIF, from the video
        gif = os.path.join(HERE, "promo.gif")
        subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf",
                        f"fps=15,scale={a.gif_width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];"
                        "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", gif], check=True)
        print(f"{gif}: {os.path.getsize(gif) // 1024} KB")


if __name__ == "__main__":
    main()
