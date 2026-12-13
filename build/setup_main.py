"""Claude Hands Setup: installs the app for the person running it (no admin), as build\\install.ps1 does.

    ClaudeHands-<version>-Setup.exe        a small window: Install, then Start Claude Hands
    ... --silent [--dir PATH] [--no-shortcuts] [--no-register] [--no-launch] [--tray] [--report FILE]

Installs to %LOCALAPPDATA%\\Programs\\Claude Hands (the same place as install.ps1, so either can update the
other), adds Start menu and Desktop shortcuts and an entry in Settings > Apps, whose Uninstall runs the
uninstall.ps1 that sits in the install folder. Settings and history in %USERPROFILE%\\.claudehands are
never touched. A copy running from the install folder is asked to quit first; nothing else is stopped.
build\\make_release.ps1 builds it, with the app inside as payload.zip.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile

APP = "Claude Hands"
EXE = "Claude Hands.exe"
KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\ClaudeHands"
REPO = "https://github.com/lombarddaniel14-coder/claude-hands"
CLAUDE_CODE = "https://docs.claude.com/en/docs/claude-code"
NO_WINDOW = 0x08000000
DETACHED = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def res(name: str) -> str:
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)


def release_info() -> dict:
    try:
        with zipfile.ZipFile(res("payload.zip")) as z:
            return json.loads(z.read("release.json").decode("utf-8"))
    except Exception:
        return {"version": "?"}


def default_dir() -> str:
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local"), "Programs", APP)


def _ps(script: str, timeout: int = 60) -> str:
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                       capture_output=True, text=True, timeout=timeout, creationflags=NO_WINDOW)
    return (r.stdout or "").strip()


def _q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def running_from(folder: str) -> list[dict]:
    """Processes whose program file is inside folder (the app, its speech worker)."""
    folder = os.path.normcase(os.path.abspath(folder)).rstrip("\\") + "\\"
    out = _ps("Get-CimInstance Win32_Process -Filter \"Name like 'Claude Hands%'\" | "
              "Select-Object ProcessId, Name, ExecutablePath | ConvertTo-Json -Compress")
    if not out:
        return []
    items = json.loads(out)
    items = items if isinstance(items, list) else [items]
    return [i for i in items if i.get("ExecutablePath") and os.path.normcase(i["ExecutablePath"]).startswith(folder)]


def stop_running(dest: str, say) -> None:
    procs = running_from(dest)
    if not procs:
        return
    exe = os.path.join(dest, EXE)
    if any(p["Name"].lower() == EXE.lower() for p in procs) and os.path.isfile(exe):
        say("Asking the running Claude Hands to close")
        try:
            subprocess.run([exe, "--quit"], timeout=15, creationflags=NO_WINDOW)
        except Exception:
            pass
        deadline = time.time() + 8
        while time.time() < deadline and running_from(dest):
            time.sleep(0.4)
    for p in running_from(dest):
        subprocess.run(["taskkill", "/F", "/PID", str(p["ProcessId"])], capture_output=True, creationflags=NO_WINDOW)
    time.sleep(0.5)


def _clear(path: str) -> None:
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)


def extract(dest: str, progress, say) -> tuple[int, int]:
    """Unpacks the app next to dest, then swaps it in; returns (files, bytes)."""
    staging = dest + ".new"
    _clear(staging)
    with zipfile.ZipFile(res("payload.zip")) as z:
        members = [m for m in z.infolist() if not m.is_dir() and m.filename != "release.json"]
        total = sum(m.file_size for m in members) or 1
        done = 0
        say("Copying files")
        for m in members:
            z.extract(m, staging)
            done += m.file_size
            progress(done / total)
    old = dest + ".old"
    _clear(old)
    try:
        if os.path.isdir(dest):
            os.replace(dest, old)
        os.replace(staging, dest)
    except OSError:
        # something still holds a file in the old folder: copy over it instead
        if not os.path.isdir(dest) and os.path.isdir(old):
            os.replace(old, dest)
        shutil.copytree(staging, dest, dirs_exist_ok=True)
        _clear(staging)
    _clear(old)
    return len(members), total


def make_shortcuts(dest: str, desktop: bool) -> list[str]:
    exe = os.path.join(dest, EXE)
    folders = "[Environment]::GetFolderPath('Programs')" + (", [Environment]::GetFolderPath('Desktop')" if desktop else "")
    script = (
        "$sh = New-Object -ComObject WScript.Shell; "
        f"foreach ($f in @({folders})) {{ "
        f"$p = Join-Path $f {_q(APP + '.lnk')}; $s = $sh.CreateShortcut($p); "
        f"$s.TargetPath = {_q(exe)}; $s.WorkingDirectory = {_q(dest)}; $s.IconLocation = {_q(exe + ',0')}; "
        "$s.Description = 'Hold Right Alt and tell Claude what to do on your screen'; $s.Save(); $p }")
    return [line for line in _ps(script).splitlines() if line.strip()]


def register(dest: str, version: str, size_bytes: int) -> None:
    import winreg
    uninstall = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{os.path.join(dest, "uninstall.ps1")}"'
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as k:
        for name, value in (("DisplayName", APP), ("DisplayVersion", version), ("Publisher", "Claude Hands (open source)"),
                            ("InstallLocation", dest), ("DisplayIcon", os.path.join(dest, EXE) + ",0"),
                            ("UninstallString", uninstall), ("URLInfoAbout", REPO),
                            ("InstallDate", dt.date.today().strftime("%Y%m%d"))):
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, int(size_bytes / 1024))
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)


def launch(dest: str, tray: bool = False) -> None:
    subprocess.Popen([os.path.join(dest, EXE)] + (["--tray"] if tray else []), cwd=dest, creationflags=DETACHED,
                     close_fds=True)


def install(dest: str, shortcuts: bool, desktop: bool, reg: bool, progress=lambda f: None, say=lambda s: None) -> dict:
    t0 = time.time()
    info = release_info()
    out = {"ok": False, "version": info.get("version"), "dest": dest, "shortcuts": [], "registered": False}
    try:
        stop_running(dest, say)
        files, size = extract(dest, progress, say)
        out.update(files=files, mb=round(size / 1048576, 1))
        if not os.path.isfile(os.path.join(dest, EXE)):
            raise RuntimeError("the program is missing after copying")
        if shortcuts:
            say("Adding shortcuts")
            out["shortcuts"] = make_shortcuts(dest, desktop)
        if reg:
            register(dest, info.get("version", ""), size)
            out["registered"] = True
        out["ok"] = True
    except Exception as e:  # noqa
        out["error"] = f"{type(e).__name__}: {e}"
    out["seconds"] = round(time.time() - t0, 1)
    return out


# ------------------------------------------------------------------ silent ---
def silent(argv: list[str]) -> int:
    def arg(name, default=""):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    dest = os.path.abspath(arg("--dir") or default_dir())
    shortcuts = "--no-shortcuts" not in argv
    out = install(dest, shortcuts, shortcuts, "--no-register" not in argv)
    if out["ok"] and "--no-launch" not in argv:
        launch(dest, "--tray" in argv)
        out["launched"] = True
    report = arg("--report")
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    return 0 if out["ok"] else 1


# ------------------------------------------------------------------ the window ---
STYLE = """
QWidget#root { background: #0F1320; }
QLabel { color: #E3E1DC; font-family: "Segoe UI"; font-size: 13px; }
QLabel#title { font-family: "Bahnschrift"; font-size: 30px; font-weight: 600; color: #F3F1EC; }
QLabel#sub { color: #9EA3B0; font-size: 13px; }
QLabel#path { color: #C9CDD2; font-family: Consolas; font-size: 12px; background: #161B2B;
              border: 1px solid #252C40; border-radius: 8px; padding: 9px 11px; }
QLabel#note { color: #9EA3B0; font-size: 12px; }
QLabel#status { color: #C9CDD2; font-size: 12px; }
QLabel#bad { color: #F07272; font-size: 12px; }
QCheckBox { color: #E3E1DC; font-family: "Segoe UI"; font-size: 13px; spacing: 10px; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 5px; border: 1px solid #3A425A; background: #161B2B; }
QCheckBox::indicator:checked { background: #E8865F; border-color: #E8865F; image: url(CHECK); }
QPushButton { font-family: "Segoe UI"; font-size: 14px; border-radius: 10px; padding: 10px 24px; }
QPushButton#primary { background: #E8865F; color: #1B110C; border: none; font-weight: 600; }
QPushButton#primary:hover { background: #F09673; }
QPushButton#primary:disabled { background: #4A3229; color: #8F7F76; }
QPushButton#ghost { background: transparent; color: #C9CDD2; border: 1px solid #2C3345; }
QPushButton#ghost:hover { border-color: #4A5470; color: #F3F1EC; }
QProgressBar { background: #161B2B; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }
QProgressBar::chunk { background: #E8865F; border-radius: 4px; }
"""


def window(argv: list[str]) -> int:
    from PySide6.QtCore import QObject, Qt, Signal
    from PySide6.QtGui import QIcon, QPixmap
    from PySide6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                                   QVBoxLayout, QWidget)

    class Bus(QObject):
        progress = Signal(float)
        status = Signal(str)
        finished = Signal(dict)

    app = QApplication(argv)
    app.setStyleSheet(STYLE.replace("CHECK", res("check.png").replace("\\", "/")))
    info = release_info()
    dest = default_dir()

    root = QWidget()
    root.setObjectName("root")
    root.setWindowTitle(f"{APP} Setup")
    root.setWindowIcon(QIcon(res("icon.png")))
    root.setFixedSize(600, 430)
    v = QVBoxLayout(root)
    v.setContentsMargins(34, 30, 34, 26)
    v.setSpacing(0)

    head = QHBoxLayout()
    head.setSpacing(18)
    logo = QLabel()
    logo.setPixmap(QPixmap(res("icon.png")).scaled(72, 72, Qt.AspectRatioMode.KeepAspectRatio,
                                                   Qt.TransformationMode.FastTransformation))
    head.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
    names = QVBoxLayout()
    names.setSpacing(2)
    title = QLabel(APP)
    title.setObjectName("title")
    sub = QLabel(f"Version {info.get('version', '?')}  ·  a tiny Claude who lives on your screen")
    sub.setObjectName("sub")
    names.addWidget(title)
    names.addWidget(sub)
    head.addLayout(names, 1)
    v.addLayout(head)
    v.addSpacing(24)

    where = QLabel("Installs for you only, no admin needed:")
    v.addWidget(where)
    v.addSpacing(8)
    path = QLabel(dest)
    path.setObjectName("path")
    path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    v.addWidget(path)
    v.addSpacing(16)
    desk = QCheckBox("Put a shortcut on the Desktop")
    desk.setChecked(True)
    v.addWidget(desk)
    start = QCheckBox("Start Claude Hands now")
    start.setChecked(True)
    start.hide()
    v.addWidget(start)
    v.addSpacing(14)
    note = QLabel(f'He runs on <b>Claude Code</b>, signed in to a Claude Pro or Max plan. '
                  f'<a href="{CLAUDE_CODE}" style="color:#E8865F; text-decoration:none">How to get it</a>')
    note.setObjectName("note")
    note.setOpenExternalLinks(True)
    note.setWordWrap(True)
    v.addWidget(note)
    v.addStretch(1)

    bar = QProgressBar()
    bar.setRange(0, 1000)
    bar.setTextVisible(False)
    bar.hide()
    v.addWidget(bar)
    v.addSpacing(8)
    status = QLabel("")
    status.setObjectName("status")
    status.setWordWrap(True)
    v.addWidget(status)
    v.addSpacing(10)

    buttons = QHBoxLayout()
    buttons.addStretch(1)
    cancel = QPushButton("Cancel")
    cancel.setObjectName("ghost")
    cancel.setCursor(Qt.CursorShape.PointingHandCursor)
    go = QPushButton("Install")
    go.setObjectName("primary")
    go.setCursor(Qt.CursorShape.PointingHandCursor)
    go.setDefault(True)
    buttons.addWidget(cancel)
    buttons.addSpacing(10)
    buttons.addWidget(go)
    v.addLayout(buttons)

    bus = Bus()
    bus.progress.connect(lambda f: bar.setValue(int(f * 1000)))
    bus.status.connect(status.setText)
    state = {"phase": "ready"}

    def on_finished(out: dict):
        if out.get("ok"):
            state["phase"] = "done"
            bar.setValue(1000)
            title.setText("All set")
            sub.setText(f"{APP} {out.get('version')} is installed")
            where.setText("Installed to:")
            status.setText(f"{out.get('files')} files, {out.get('mb')} MB. Find him in the Start menu any time.")
            desk.hide()
            start.show()
            cancel.hide()
            go.setText("Finish")
            go.setEnabled(True)
        else:
            state["phase"] = "failed"
            status.setObjectName("bad")
            status.setStyleSheet("color: #F07272")
            status.setText("Setup couldn't finish: " + out.get("error", "unknown error") +
                           "\nClose Claude Hands if it's open, then run Setup again.")
            cancel.hide()
            go.setText("Close")
            go.setEnabled(True)

    bus.finished.connect(on_finished)

    def clicked():
        if state["phase"] == "ready":
            state["phase"] = "busy"
            go.setEnabled(False)
            cancel.setEnabled(False)
            desk.setEnabled(False)
            bar.show()
            status.setText("Getting ready")
            on_desktop = desk.isChecked()           # read here, on the window's thread
            threading.Thread(target=lambda: bus.finished.emit(
                install(dest, True, on_desktop, True, bus.progress.emit, bus.status.emit)), daemon=True).start()
        elif state["phase"] == "done":
            if start.isChecked():
                launch(dest)
            root.close()
        else:
            root.close()

    go.clicked.connect(clicked)
    cancel.clicked.connect(root.close)
    shot = argv[argv.index("--screenshot") + 1] if "--screenshot" in argv else ""
    if shot:                            # for checking the look: drawn, never put on screen
        root.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    root.show()
    try:
        import pyi_splash  # type: ignore
        pyi_splash.close()
    except Exception:
        pass
    if shot:
        if "--preview-done" in argv:
            on_finished({"ok": True, "version": info.get("version"), "files": 618, "mb": 403.3})
        elif "--preview-failed" in argv:
            on_finished({"ok": False, "error": "PermissionError: a file is in use"})
        app.processEvents()
        root.grab().save(shot)
        return 0
    return app.exec()


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--silent" in argv:
        try:
            import pyi_splash  # type: ignore
            pyi_splash.close()
        except Exception:
            pass
        return silent(argv)
    return window(argv)


if __name__ == "__main__":
    sys.exit(main())
