# PyInstaller recipe. Built by build\build.ps1; work and output folders live outside OneDrive
# (C:\Users\<you>\.claudehands\). One folder, not one file: a one-file exe unpacks itself on every
# start, which is slow. The speech worker (asr\*.py) is NOT bundled: it runs in its own speech
# Python environment, and install.ps1 copies it beside the exe.
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

UNUSED = [
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtXml", "PySide6.QtHelp", "PySide6.QtPrintSupport",
    "PySide6.QtDesigner", "PySide6.QtUiTools", "PySide6.QtConcurrent", "PySide6.QtDBus",
    "PySide6.QtQuickWidgets", "PySide6.QtQuickTest", "PySide6.QtOpenGLWidgets", "PySide6.QtStateMachine",
    "PySide6.QtSvg", "tkinter", "unittest", "pydoc", "doctest", "lib2to3", "sqlite3", "PyInstaller",
    "numpy", "PIL.ImageQt", "PIL.ImageTk",
]

a = Analysis(
    [str(ROOT / "build" / "entry.py")],
    pathex=[str(ROOT)],
    datas=[
        (str(ROOT / "app" / "qml"), "app/qml"),
        (str(ROOT / "app" / "assets"), "app/assets"),
    ],
    hiddenimports=["PySide6.QtNetwork", "PIL.ImageGrab", "PIL.JpegImagePlugin"],
    excludes=UNUSED,
    noarchive=False,
)

DROP_PARTS = (
    "/qml/QtQuick/Controls/Material", "/qml/QtQuick/Controls/Universal", "/qml/QtQuick/Controls/Fusion",
    "/qml/QtQuick/Controls/Imagine", "/qml/QtQuick/Controls/FluentWinUI3", "/qml/QtQuick/Controls/Windows",
    "/qml/QtQuick/Controls/designer", "/qml/QtQuick/NativeStyle", "/qml/QtQuick3D", "/qml/Qt3D", "/qml/QtCharts",
    "/qml/QtGraphs", "/qml/QtMultimedia", "/qml/QtWebEngine", "/qml/QtWebView", "/qml/QtTest", "/qml/QtSensors",
    "/qml/QtPositioning", "/qml/QtLocation", "/qml/QtDataVisualization", "/qml/QtQuick/Timeline",
    "/qml/QtQuick/VirtualKeyboard", "/qml/QtQuick/Particles", "/qml/QtQuick/Scene2D", "/qml/QtQuick/Scene3D",
    "/qml/QtQuick/Pdf", "/qml/QtScxml", "/qml/QtRemoteObjects", "/qml/QtTextToSpeech", "/qml/QtWebSockets",
    "/qml/QtWebChannel", "/qml/Assets", "/qml/QtQuick/tooling", "/qml/QtQuick/LocalStorage", "/qml/QtQuick/Dialogs",
    "/translations/", "/plugins/sqldrivers", "/plugins/qmltooling", "/plugins/designer", "/plugins/multimedia",
    "/plugins/position", "/plugins/sensors", "/plugins/texttospeech", "/plugins/webview", "/plugins/scxmldatamodel",
)
DROP_FILES = (
    "opengl32sw.dll", "qt6sql.dll", "qt6test.dll", "qt6quicktest.dll", "qt6designer.dll", "qt6designercomponents.dll",
    "qt6help.dll", "qt6printsupport.dll", "qt6quick3d", "qt6charts", "qt6graphs", "qt6multimedia", "qt6pdf.dll",
    "qt6quickcontrols2material", "qt6quickcontrols2universal", "qt6quickcontrols2fusion", "qt6quickcontrols2imagine",
    "qt6quickcontrols2fluentwinui3", "qt6quickcontrols2windows", "qt6virtualkeyboard", "qt6quicktimeline",
    "qt6quickparticles", "qt6dbus.dll", "qt6concurrent.dll", "qt6xml.dll", "qt6statemachine", "qt6quickdialogs2",
    "qt6quickwidgets.dll", "qt6openglwidgets.dll", "qt6uitools.dll",
)


def keep(entry):
    name = entry[0].replace("\\", "/").lower()
    if any(part.lower() in "/" + name for part in DROP_PARTS):
        return False
    base = name.rsplit("/", 1)[-1]
    return not any(base.startswith(f) or base == f for f in DROP_FILES)


a.binaries = [e for e in a.binaries if keep(e)]
a.datas = [e for e in a.datas if keep(e)]

pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Claude Hands",
    console=False,
    icon=str(ROOT / "app" / "assets" / "icon.ico"),
    version=str(ROOT / "build" / "version.txt"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="Claude Hands")
