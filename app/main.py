"""Claude Hands: entry point. A little animated Claude on your screen (no app window), his chat bubble,
the glow, a typing bubble, a settings window you open from his right-click menu, and a tray icon.

    Claude Hands.exe            start; he appears and says hi
    Claude Hands.exe --tray     start quietly (Windows startup uses this)
    Claude Hands.exe --quit     ask a running copy to quit (the installer uses this)
    Claude Hands.exe --selftest <report.json>   packaged self-test, nothing on screen
"""
from __future__ import annotations

import ctypes
import faulthandler
import gc
import math
import os
import sys
import threading
import time
import traceback

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    __package__ = "app"

from PySide6.QtCore import QMetaObject, QPoint, QRect, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QAction, QActionGroup, QCursor, QGuiApplication, QIcon  # noqa: E402
from PySide6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickWindow  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

from . import paths  # noqa: E402
from . import winapi as w  # noqa: E402
from .controller import Controller  # noqa: E402

APP_ID = "ClaudeHands.Desktop"
SERVER = "claude-hands-instance"
VERSION = "1.6.1"


def normal_priority():
    """A copy started by a scheduled task (the installer's -Launch) runs below normal priority, and then any busy
    program on the PC starves it: speech and replies lag by seconds. Ask Windows for normal priority."""
    try:
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)       # its own function objects, with exact types
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.GetPriorityClass.argtypes = [wintypes.HANDLE]
        k.GetPriorityClass.restype = wintypes.DWORD
        k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.SetPriorityClass.restype = wintypes.BOOL
        h = k.GetCurrentProcess()
        before = k.GetPriorityClass(h)
        if before in (0x4000, 0x40):                             # below normal, idle
            ok = k.SetPriorityClass(h, 0x20)                    # normal
            paths.log(f"priority: was {'below normal' if before == 0x4000 else 'idle'}, "
                      f"{'now normal' if ok else 'could not raise it'}")
    except Exception as e:  # noqa
        paths.log(f"priority: {e!r}")


def install_crash_recorder():
    """If the program ever dies, logs\\crash.log gets every thread's Python stack at that instant, and
    logs\\trace.log shows what it was doing just before. Uncaught Python errors go to app.log."""
    try:
        p = os.path.join(paths.home(), "logs", "crash.log")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p) and os.path.getsize(p) > 2_000_000:
            os.replace(p, p[:-4] + ".old.log")
        f = open(p, "a", encoding="utf-8")
        f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} start {VERSION} (pid {os.getpid()})\n")
        f.flush()
        faulthandler.enable(file=f, all_threads=True)
        install_crash_recorder.file = f            # keep it open for the life of the program
    except Exception:
        pass

    def hook(kind):
        def h(*args):
            exc = args[1] if kind == "main" else args[0].exc_value
            tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-2000:]
            paths.log(f"uncaught error ({kind}): {tb}")
        return h
    sys.excepthook = hook("main")
    threading.excepthook = hook("thread")


# ------------------------------------------------------------------ screens ---
def qscreen_for(mon: dict):
    """The QScreen for a Win32 monitor. Qt keeps each screen's top-left in physical pixels and scales
    only its size, so the origins match."""
    best, best_d = None, None
    for s in QGuiApplication.screens():
        g = s.geometry()
        d = abs(g.x() - mon["x"]) + abs(g.y() - mon["y"])
        if best_d is None or d < best_d:
            best, best_d = s, d
    return best or QGuiApplication.primaryScreen()


def to_local(mon: dict, screen, x: float, y: float) -> tuple[float, float]:
    dpr = screen.devicePixelRatio() or 1.0
    return (x - mon["x"]) / dpr, (y - mon["y"]) / dpr


def screen_scale(screen) -> float:
    """Bigger on a big display: a projector at 1080p gets about 1.3x the laptop's sizes."""
    return max(1.0, min(1.6, screen.geometry().height() / 820))


class Shell:
    """Places, shows and hides the windows in step with the controller."""

    def __init__(self, app, ctl: Controller, wins: dict, test_mode: bool):
        self.app, self.ctl, self.test_mode = app, ctl, test_mode
        self.buddy, self.bubble = wins["Buddy"], wins["Bubble"]
        self.overlay, self.box, self.home = wins["Overlay"], wins["CommandBox"], wins["Home"]
        self.mon = None
        self.spot_until = 0.0
        self.styled: set[int] = set()
        self.veiled = False
        self.hide_timer = QTimer()
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self._maybe_hide_glow)
        self.bubble_timer = QTimer()
        self.bubble_timer.setSingleShot(True)
        self.bubble_timer.timeout.connect(self._maybe_hide_bubble)
        self.save_timer = QTimer()
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self._save_position)
        self.menu = None
        ctl.changed.connect(self.sync)
        ctl.spot.connect(self.on_spot)
        self.ctl = ctl
        ctl.showCommandBox.connect(self.show_box)
        ctl.hideCommandBox.connect(self.hide_box)
        ctl.openHome.connect(lambda: bring_to_front(self.home))
        ctl.overlayVeil.connect(self.veil)
        ctl.menuRequested.connect(self.show_menu)
        self.buddy.xChanged.connect(self._moved)
        self.buddy.yChanged.connect(self._moved)
        self.buddy.widthChanged.connect(self._resized)

    def _show(self, win: QQuickWindow, noactivate: bool = True):
        if win.isVisible():
            return
        if self.test_mode:
            hide_for_tests(win)
        win.setVisible(True)
        hwnd = int(win.winId())
        if hwnd not in self.styled:
            self.styled.add(hwnd)
            if noactivate:
                w.make_noactivate(hwnd)
        # Not excluded from capture: screen recordings of a demo should show him. Claude's own
        # screenshots hide the glow and his bubble for a moment instead (veil).

    # ------------------------------------------------------------------- him ---
    def buddy_screen(self):
        c = self.buddy.geometry().center()
        return QGuiApplication.screenAt(c) or QGuiApplication.primaryScreen()

    def place_buddy(self):
        """Where he stood last time, or the bottom-right corner, standing on the taskbar."""
        pos = self.ctl.settings.get("buddy_pos") or {}
        screens = QGuiApplication.screens()
        screen = screens[pos["screen"]] if isinstance(pos.get("screen"), int) and pos["screen"] < len(screens) else QGuiApplication.primaryScreen()
        self.ctl.screen_scale = screen_scale(screen)
        self.ctl.changed.emit()
        self.app.processEvents()
        ag = screen.availableGeometry()
        bw, bh = self.buddy.width(), self.buddy.height()
        if "fx" in pos and "fy" in pos:
            x = ag.x() + pos["fx"] * max(1, ag.width() - bw)
            y = ag.y() + pos["fy"] * max(1, ag.height() - bh)
        else:
            x, y = ag.right() - bw - 16, ag.bottom() - bh + 4
        self.buddy.setScreen(screen)
        self.buddy.setPosition(QPoint(int(x), int(y)))

    def _moved(self, *_):
        self.save_timer.start(500)
        if self.bubble.isVisible():
            self.place_bubble()
        if self.box.isVisible():
            self.place_box()

    def _resized(self, *_):
        # a new size: stand in the same spot (feet where they were), not grow off the screen
        if self.buddy.isVisible():
            self.place_buddy()

    def _save_position(self):
        screen = self.buddy_screen()
        screens = QGuiApplication.screens()
        ag = screen.availableGeometry()
        g = self.buddy.geometry()
        fx = (g.x() - ag.x()) / max(1, ag.width() - g.width())
        fy = (g.y() - ag.y()) / max(1, ag.height() - g.height())
        self.ctl.save_position({"screen": screens.index(screen) if screen in screens else 0,
                                "fx": round(max(0.0, min(1.0, fx)), 4), "fy": round(max(0.0, min(1.05, fy)), 4)})
        scale = screen_scale(screen)
        if abs(scale - self.ctl.screen_scale) > 0.01:
            self.ctl.screen_scale = scale
            self.ctl.changed.emit()

    def buddy_wanted(self) -> bool:
        s = self.ctl.settings
        if self.ctl.hidden_by_voice:          # "go away": until spoken to again
            return False
        if self.ctl.notes_on or self.ctl.watch_on or self.ctl.timer_end or self.ctl.timer_done:
            return True                       # a mode is on (notes, watching, a timer): stay in sight
        if not s.get("hide_idle"):
            return True
        return self.ctl.phase != "hidden" or self.ctl.bubbleKind != "" or self.box.isVisible()

    # ---------------------------------------------------------------- bubble ---
    def _side(self):
        g = self.buddy.geometry()
        ag = self.buddy_screen().availableGeometry()
        return ("left" if g.center().x() > ag.center().x() else "right"), g, ag

    def place_bubble(self):
        side, g, ag = self._side()
        s = self.ctl.screen_scale
        if abs((self.bubble.property("s") or 1) - s) > 0.01:
            self.bubble.setProperty("s", s)
        bw, bh = self.bubble.width(), self.bubble.height()
        x = g.x() + g.width() * 0.28 - bw if side == "left" else g.x() + g.width() * 0.72
        y = g.y() + g.height() * 0.32 - bh
        below = y < ag.y()
        if below:
            y = g.y() + g.height() * 0.72
        x = max(ag.x(), min(x, ag.right() - bw))
        y = max(ag.y(), min(y, ag.bottom() - bh))
        self.bubble.setProperty("side", side)
        self.bubble.setProperty("below", below)
        self.bubble.setScreen(self.buddy_screen())
        self.bubble.setPosition(QPoint(int(x), int(y)))

    def _maybe_hide_bubble(self):
        if self.ctl.bubbleKind == "":
            self.bubble.setVisible(False)
            if not self.buddy_wanted():
                self.buddy.setVisible(False)

    # ------------------------------------------------------------------ sync ---
    def sync(self):
        if self.buddy_wanted() and not self.buddy.isVisible():
            self._show(self.buddy)
        if self.ctl.hidden_by_voice and self.buddy.isVisible() and not self.ctl.bubbleKind:
            self.buddy.setVisible(False)
        if self.ctl.bubbleKind and not self.box.isVisible():     # the typing bubble replaces his bubble
            self.bubble_timer.stop()
            if not self.bubble.isVisible():
                self.place_bubble()
                self._show(self.bubble)
        elif self.bubble.isVisible() and not self.bubble_timer.isActive():
            self.bubble_timer.start(320)            # after the bubble's fade
        elif not self.bubble.isVisible() and self.buddy.isVisible() and not self.buddy_wanted():
            self.buddy.setVisible(False)

    # ------------------------------------------------------------------ glow ---
    def _place_overlay(self, mon: dict):
        screen = qscreen_for(mon)
        if self.overlay.screen() is not screen:
            self.overlay.setScreen(screen)
        self.overlay.setGeometry(screen.geometry())
        self.mon = mon

    def on_spot(self, x: float, y: float, ww: float, hh: float, is_point: bool):
        cx, cy = (x, y) if is_point else (x + ww / 2, y + hh / 2)
        mon = w.monitor_at(int(cx), int(cy))
        if not self.overlay.isVisible() or not self.mon or self.mon["handle"] != mon["handle"]:
            self._place_overlay(mon)
        self._show(self.overlay)
        screen = qscreen_for(self.mon)
        dpr = screen.devicePixelRatio() or 1.0
        lx, ly = to_local(self.mon, screen, cx if is_point else x, cy if is_point else y)
        self.spot_until = time.time() + 1.3
        self.ctl.glow.emit(lx, ly, 0.0 if is_point else ww / dpr, 0.0 if is_point else hh / dpr, is_point)
        self.hide_timer.start(1340)
        # he looks at where he is working
        tx, ty = screen.geometry().x() + to_local(self.mon, screen, cx, cy)[0], screen.geometry().y() + to_local(self.mon, screen, cx, cy)[1]
        b = self.buddy.geometry().center()
        dx, dy = tx - b.x(), ty - b.y()
        d = math.hypot(dx, dy) or 1.0
        self.ctl.set_look(dx / d, dy / d * 0.8)

    def _maybe_hide_glow(self):
        left = self.spot_until - time.time()
        if left > 0:
            self.hide_timer.start(int(left * 1000) + 40)
            return
        self.overlay.setVisible(False)
        QMetaObject.invokeMethod(self.overlay, "clearSpots")

    def veil(self, hide: bool):
        """Claude's screenshot should show the screen, not him: his bubble and the glow step aside."""
        if not self.test_mode:
            for win in (self.overlay, self.bubble, self.buddy):
                win.setOpacity(0.0 if hide else 1.0)
        self.veiled = hide

    # ------------------------------------------------------------ typing box ---
    def place_box(self):
        side, g, ag = self._side()
        s = self.ctl.screen_scale
        if abs((self.box.property("s") or 1) - s) > 0.01:
            self.box.setProperty("s", s)
        bw, bh = self.box.width(), self.box.height()
        x = g.x() + g.width() * 0.3 - bw if side == "left" else g.x() + g.width() * 0.7
        y = g.y() + g.height() * 0.3 - bh
        if y < ag.y():
            y = g.y() + g.height() * 0.75
        x = max(ag.x(), min(x, ag.right() - bw))
        y = max(ag.y(), min(y, ag.bottom() - bh))
        self.box.setProperty("side", side)
        self.box.setScreen(self.buddy_screen())
        self.box.setPosition(QPoint(int(x), int(y)))

    def show_box(self):
        if not self.buddy.isVisible():
            self._show(self.buddy)
        self.bubble.setVisible(False)
        self.place_box()
        if self.test_mode:
            hide_for_tests(self.box)
        self.box.setVisible(True)
        if not self.test_mode:
            self.box.raise_()
            self.box.requestActivate()
            w.force_foreground(int(self.box.winId()))
        QMetaObject.invokeMethod(self.box, "opened")

    def hide_box(self):
        self.box.setVisible(False)
        self.sync()

    # ------------------------------------------------------------------ menu ---
    def icon(self) -> QIcon:
        """Her picture when a character is on, else the program's own icon."""
        c = self.ctl.character or {}
        return QIcon(c.get("icon_png") or c.get("icon_ico") or os.path.join(paths.app_dir(), "assets", "icon.ico"))

    def sync_shortcut_icons(self):
        """Points the Desktop and Start-menu shortcuts at the character's icon (or back at the program's).
        Only for the installed program, never from tests or a source checkout."""
        if self.test_mode or not getattr(sys, "frozen", False):
            return
        exe = sys.executable
        ico = (self.ctl.character or {}).get("icon_ico") or ""
        loc = (ico if ico and os.path.isfile(ico) else exe) + ",0"
        q = lambda s: s.replace("'", "''")   # noqa: E731
        ps = ("$sh = New-Object -ComObject WScript.Shell; "
              "foreach ($f in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) { "
              "$p = Join-Path $f 'Claude Hands.lnk'; if (Test-Path -LiteralPath $p) { $s = $sh.CreateShortcut($p); "
              f"if ($s.TargetPath -ieq '{q(exe)}' -and $s.IconLocation -ne '{q(loc)}') {{ "
              f"$s.IconLocation = '{q(loc)}'; $s.Save(); 'icon set: ' + $p }} }} }}")
        from .actions import run_powershell
        threading.Thread(target=lambda: paths.log("shortcuts: " + run_powershell(ps)[:300]), daemon=True,
                         name="shortcut-icons").start()

    def build_menu(self, quit_fn) -> QMenu:
        ctl = self.ctl
        menu = QMenu()
        a_settings = menu.addAction("Settings…")
        a_settings.triggered.connect(lambda: bring_to_front(self.home))
        menu.addSeparator()
        a_notes = menu.addAction("Take notes")
        a_notes.setCheckable(True)
        a_notes.triggered.connect(lambda _c=False: ctl.toggleNotes())
        a_watch = menu.addAction("Watch me (silent comments)")
        a_watch.setCheckable(True)
        a_watch.triggered.connect(lambda _c=False: ctl.toggleWatch())
        timer_menu = menu.addMenu("Timer")

        def fill_timer():
            timer_menu.clear()
            if ctl.timer_end or ctl.timer_done:
                left = max(0, int(ctl.timer_end - time.time())) if ctl.timer_end else 0
                head = timer_menu.addAction("Time's up" if ctl.timer_done else
                                            f"{-(-left // 60)} min left" if left >= 60 else f"{left} s left")
                head.setEnabled(False)
                stop = timer_menu.addAction("Stop the timer")
                stop.triggered.connect(lambda _c=False: ctl.stopTimer())
                timer_menu.addSeparator()
            for mins in (5, 10, 15, 20, 25, 30, 45, 60):
                a = timer_menu.addAction(f"{mins} minutes" if mins < 60 else "1 hour")
                a.triggered.connect(lambda _c=False, m=mins: ctl.startTimer(m))

        timer_menu.aboutToShow.connect(fill_timer)
        a_wake = menu.addAction("Listen for the wake word")
        a_wake.setCheckable(True)
        a_wake.triggered.connect(lambda c: ctl.setSetting("wake", bool(c)))
        size_menu = menu.addMenu("Size")
        group = QActionGroup(size_menu)
        sizes = {}
        for key, label in (("s", "Small"), ("m", "Medium"), ("l", "Large")):
            a = size_menu.addAction(label)
            a.setCheckable(True)
            group.addAction(a)
            a.triggered.connect(lambda _c=False, k=key: ctl.setSetting("buddy_size", k))
            sizes[key] = a
        char_menu = menu.addMenu("Character")
        char_group = QActionGroup(char_menu)

        def fill_characters():
            char_menu.clear()
            current = str(ctl.settings.get("character") or "")
            for opt in ctl.characterList:
                a = char_menu.addAction(opt["label"])
                a.setCheckable(True)
                a.setChecked(opt["value"] == current)
                char_group.addAction(a)
                a.triggered.connect(lambda _c=False, v=opt["value"]: ctl.setSetting("character", v))

        char_menu.aboutToShow.connect(fill_characters)
        a_hide = menu.addAction("Hide him until I talk")
        a_hide.setCheckable(True)
        a_hide.triggered.connect(lambda c: ctl.setSetting("hide_idle", bool(c)))
        a_pause = menu.addAction("Pause")
        a_pause.setCheckable(True)
        a_pause.triggered.connect(lambda c: ctl.setSetting("paused", bool(c)))
        menu.addSeparator()
        a_quit = menu.addAction("Quit Claude Hands")
        a_quit.triggered.connect(quit_fn)

        def sync_menu():
            s = ctl.settings
            a_wake.setChecked(bool(s.get("wake")))
            a_notes.setChecked(bool(ctl.notes_on))
            a_watch.setChecked(bool(ctl.watch_on))
            timer_menu.setTitle("Timer (running)" if ctl.timer_end else "Timer (time's up)" if ctl.timer_done else "Timer")
            a_pause.setChecked(bool(s.get("paused")))
            a_hide.setChecked(bool(s.get("hide_idle")))
            sizes.get(s.get("buddy_size", "m"), sizes["m"]).setChecked(True)

        menu.aboutToShow.connect(sync_menu)
        self.menu = menu
        return menu

    def show_menu(self):
        if self.menu is not None:
            self.menu.popup(QCursor.pos())


def hide_for_tests(win: QQuickWindow):
    """Test windows: invisible, under everything, deaf to the mouse, no taskbar button. They still lay out
    and draw (an off-screen window never got its size here)."""
    win.setOpacity(0.0)
    win.setFlags(win.flags() | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnBottomHint
                 | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
    win.setFlag(Qt.WindowType.WindowStaysOnTopHint, False)


def first_show(win: QQuickWindow):
    if win.property("shownOnce"):
        return
    win.setProperty("shownOnce", True)
    try:
        avail = win.screen().availableGeometry()
        if avail.width() < win.width() + 40 or avail.height() < win.height() + 60:
            win.setWindowStates(Qt.WindowState.WindowMaximized)
        else:
            win.setPosition(QPoint(avail.x() + (avail.width() - win.width()) // 2, avail.y() + (avail.height() - win.height()) // 2))
    except Exception:
        pass


def bring_to_front(win: QQuickWindow):
    first_show(win)
    if win.windowStates() & Qt.WindowState.WindowMinimized:
        win.setWindowStates(win.windowStates() & ~Qt.WindowState.WindowMinimized)
    win.setVisible(True)
    win.setFlag(Qt.WindowType.WindowStaysOnTopHint, True)
    win.setFlag(Qt.WindowType.WindowStaysOnTopHint, False)
    win.setVisible(True)
    win.raise_()
    win.requestActivate()


def build(argv=None):
    """Create the app. Returns (app, ctl, engine, windows dict, warnings) or an int exit code."""
    argv = list(sys.argv if argv is None else argv)
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    os.environ["QSG_RENDER_LOOP"] = "basic"
    test_mode = bool(os.environ.get("CLAUDEHANDS_TEST"))
    install_crash_recorder()
    normal_priority()     # before the speech worker starts: it inherits this
    gc.disable()          # cycle cleanup runs from the controller's timer, on this thread only
    start_hidden = "--tray" in argv

    QQuickWindow.setDefaultAlphaBuffer(True)       # he, his bubble and the glow are see-through
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("Claude Hands")
    app.setOrganizationName("ClaudeHands")
    app.setQuitOnLastWindowClosed(False)
    icon = QIcon(os.path.join(paths.app_dir(), "assets", "icon.ico"))
    app.setWindowIcon(icon)

    if not test_mode:
        sock = QLocalSocket()
        sock.connectToServer(SERVER)
        if sock.waitForConnected(300):
            try:
                ctypes.windll.user32.AllowSetForegroundWindow(-1)
            except Exception:
                pass
            sock.write(b"quit" if "--quit" in argv else b"tray" if start_hidden else b"show")
            sock.flush()
            sock.waitForBytesWritten(300)
            return 0
        QLocalServer.removeServer(SERVER)
        if "--quit" in argv:
            return 0

    paths.log(f"start {VERSION}{' (tray)' if start_hidden else ''}{' (test)' if test_mode else ''}")
    ctl = Controller(test_mode=test_mode)
    engine = QQmlApplicationEngine()
    engine.addImportPath(os.path.join(paths.app_dir(), "qml"))
    rc = engine.rootContext()
    rc.setContextProperty("ctl", ctl)
    rc.setContextProperty("testMode", test_mode)
    rc.setContextProperty("appVersion", VERSION)
    warnings: list[str] = []
    engine.warnings.connect(lambda ws: [warnings.append(x.toString()) or paths.log("qml: " + x.toString()) for x in ws])
    wins = {}
    for name in ("Overlay", "Bubble", "Buddy", "CommandBox", "Home"):
        before = len(engine.rootObjects())
        engine.load(QUrl.fromLocalFile(os.path.join(paths.app_dir(), "qml", name + ".qml")))
        if len(engine.rootObjects()) == before:
            paths.log(f"{name}.qml did not load")
            return 2
        wins[name] = engine.rootObjects()[-1]
    shell = Shell(app, ctl, wins, test_mode)

    def really_quit():
        wins["Home"].setProperty("quitting", True)
        app.quit()

    tray = server = None
    app.setWindowIcon(shell.icon())
    if not test_mode:
        menu = shell.build_menu(really_quit)
        tray = QSystemTrayIcon(shell.icon())

        def on_character():
            app.setWindowIcon(shell.icon())
            tray.setIcon(shell.icon())
            shell.sync_shortcut_icons()

        ctl.characterChanged.connect(on_character)
        ctl.later(4.0, shell.sync_shortcut_icons)
        tray.setContextMenu(menu)

        def sync_tip():
            s = ctl.settings
            key = "Right Ctrl" if s.get("talk_key") == "rctrl" else "Right Alt"
            tray.setToolTip("Claude Hands: " + ("paused" if s.get("paused") else f"hold {key} to talk"))

        ctl.changed.connect(sync_tip)
        sync_tip()

        def say_hi():
            shell._show(shell.buddy)
            ctl.greet()

        tray.activated.connect(lambda r: say_hi() if r in (QSystemTrayIcon.ActivationReason.Trigger,
                                                           QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        tray.show()

        server = QLocalServer()
        server.listen(SERVER)

        def on_message(c):
            msg = bytes(c.readAll())
            if msg == b"quit":
                really_quit()
            elif msg != b"tray":
                say_hi()

        def on_conn():
            c = server.nextPendingConnection()
            if c:
                c.readyRead.connect(lambda: on_message(c))

        server.newConnection.connect(on_conn)

    ctl.quitRequested.connect(really_quit)
    app.aboutToQuit.connect(ctl.shutdown)
    app._keep = (ctl, engine, server, warnings, tray, shell)   # noqa
    shell.place_buddy()
    shell.sync()
    ctl.start()
    if not test_mode and not start_hidden:
        ctl.later(0.9, ctl.greet)
    return app, ctl, engine, wins, warnings


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if len(argv) >= 3 and argv[1] == "--selftest":
        return selftest(argv[2])
    built = build(argv)
    if isinstance(built, int):
        return built
    app, ctl, engine, wins, warnings = built
    code = app.exec()
    _teardown(ctl, engine)
    return code


def _teardown(ctl, engine):
    try:
        ctl.shutdown()
        import shiboken6
        shiboken6.delete(engine)
    except Exception:
        pass


def selftest(report: str) -> int:
    """Run by the build: the packaged program loads every window hidden, with a throwaway folder,
    a stand-in Claude, no speech and no real input, runs an instant command and a Claude command, and
    checks he answered in his bubble."""
    import json
    import tempfile
    tmp = tempfile.mkdtemp(prefix="claudehands-selftest-")
    os.environ.update({"CLAUDEHANDS_TEST": "1", "CLAUDEHANDS_HOME": tmp, "CLAUDEHANDS_FAKE_CLAUDE": "1",
                       "CLAUDEHANDS_DRY_RUN": "1", "CLAUDEHANDS_NO_SPEECH": "1", "CLAUDEHANDS_TEST_NO_LAUNCH": "1",
                       "CLAUDEHANDS_TEST_APPS": json.dumps([{"Name": "Notepad", "AppID": "notepad"}]),
                       "QT_D3D_NO_VBLANK_THREAD": "1"})
    out = {"ok": False, "stage": "start"}
    try:
        built = build(["selftest"])
        if isinstance(built, int):
            raise RuntimeError("a window did not load")
        app, ctl, engine, wins, warnings = built

        def pump(cond, seconds):
            end = time.time() + seconds
            while time.time() < end:
                app.processEvents()
                if cond():
                    return True
                time.sleep(0.01)
            return False

        out["stage"] = "claude"
        out["claude_warm"] = pump(lambda: ctl.status.get("claude") == "ready", 10)
        pump(lambda: bool(ctl.apps.names()), 5)
        out["buddy_shown"] = wins["Buddy"].isVisible()
        out["stage"] = "instant"
        ctl.run("maximize this")
        out["instant"] = pump(lambda: bool(ctl._history) and ctl._history[-1]["route"] == "instant", 5)
        out["stage"] = "claude command"
        ctl.run("write a note to Sam")
        out["claude_cmd"] = pump(lambda: len(ctl._history) >= 2 and ctl._history[-1]["route"] == "claude", 10)
        out["steps"] = ctl._history[-1]["steps"] if ctl._history else []
        out["bubble"] = ctl.bubbleText
        out["assets"] = all(os.path.isfile(os.path.join(paths.app_dir(), "assets", n)) for n in ("icon.ico", "icon.png"))
        out["asr_script"] = os.path.isfile(paths.asr_script())
        out["qml_warnings"] = warnings
        out["ok"] = bool(out["claude_warm"] and out["buddy_shown"] and out["instant"] and out["claude_cmd"]
                         and "Opened Notepad" in out["steps"] and out["bubble"] and out["assets"] and out["asr_script"] and not warnings)
        out["stage"] = "done"
        _teardown(ctl, engine)
    except Exception as e:  # noqa
        out["error"] = repr(e)
    with open(report, "w") as f:
        json.dump(out, f, indent=1)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
