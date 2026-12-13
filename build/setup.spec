# PyInstaller recipe for ClaudeHands-<version>-Setup.exe: one file, its small window (setup_main.py) and
# the whole app inside as payload.zip. build\make_release.ps1 sets SETUP_WORK (made by make_setup.py)
# and SETUP_VERSION, and runs it.
import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
WORK = Path(os.environ["SETUP_WORK"])
VERSION = os.environ["SETUP_VERSION"]

a = Analysis(
    [str(ROOT / "build" / "setup_main.py")],
    datas=[(str(WORK / "payload.zip"), "."), (str(WORK / "icon.png"), "."), (str(WORK / "check.png"), ".")],
    hiddenimports=[],
    excludes=["PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork", "PySide6.QtOpenGL", "PySide6.QtSvg",
              "numpy", "PIL", "tkinter", "unittest", "pydoc", "doctest", "sqlite3"],
    noarchive=False,
)

DROP = ("opengl32sw.dll", "qt6quick", "qt6qml", "qt6network", "qt6opengl", "qt6pdf", "qt6svg", "qt6virtualkeyboard")


def keep(entry):
    name = entry[0].replace("\\", "/").lower()
    base = name.rsplit("/", 1)[-1]
    return "/translations/" not in "/" + name and not any(base.startswith(d) for d in DROP)


a.binaries = [e for e in a.binaries if keep(e)]
a.datas = [e for e in a.datas if keep(e)]

splash = Splash(str(WORK / "splash.png"), binaries=a.binaries, datas=a.datas, text_pos=None, always_on_top=False)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    splash,
    splash.binaries,
    a.binaries,
    a.datas,
    [],
    name=f"ClaudeHands-{VERSION}-Setup",
    console=False,
    icon=str(ROOT / "app" / "assets" / "icon.ico"),
    version=str(WORK / "setup-version.txt"),
    upx=False,
)
