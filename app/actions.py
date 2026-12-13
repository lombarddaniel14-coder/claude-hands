"""Carries out actions, one after another, on its own thread, as fast as they arrive.

An action is a dict in the vocabulary Claude is given (brain.SYSTEM): {"do": "snap", "window": 2, "where": "left"}.
Typing is streamed: "type_begin", then "type_chunk"s as Claude writes, then "type_end", so text starts
appearing on screen about a second after you finish speaking instead of after the whole reply.

Everything the user should see goes out through `emit` as plain tuples (the window drains them):
    ("step", job, {"text", "ok", "kind"})       one line in the overlay
    ("spot", {"rect": (x,y,w,h)} | {"point": (x,y)})   where to glow on screen
    ("observe", job, {...})                     a selection or screenshot for Claude
    ("say", job, text)                          a message for the overlay
    ("job_done", job)
"""
from __future__ import annotations

import os
import queue
import re
import threading
import time

from . import apps as apps_mod
from . import paths
from . import winapi as w

ENTER_IS_NEWLINE = {"winword", "notepad", "code", "obsidian", "wordpad", "onenote", "soffice", "swriter",
                    "notepad++", "sublime_text", "excel", "powerpnt", "acrord32", "typora"}
TERMINALS = {"windowsterminal", "cmd", "powershell", "pwsh", "conhost", "wt", "openconsole", "alacritty", "wezterm-gui"}
UNDO_WINDOW_S = 180
FILE_PLACES = {"explorer", "totalcmd", "totalcmd64", "files", "onecommander", "dopus"}   # where Delete deletes files
RUN_TIMEOUT_S = 20
# A command the assistant may run on its own: reading things about the PC and starting things. Refused:
# anything that deletes or wipes, shuts down, changes accounts or security, downloads, or hides what it runs.
RUN_BLOCKED = re.compile(
    r"(\b(remove-item|ri|rm|rmdir|rd|del|erase|clear-recyclebin|clear-content|clear-item|remove-itemproperty|"
    r"format-volume|format|diskpart|cipher|sdelete|stop-computer|restart-computer|shutdown|logoff|"
    r"remove-\w+|uninstall-\w+|disable-\w+|set-executionpolicy|set-mppreference|bcdedit|reg|takeown|icacls|"
    r"net\s+user|net\s+localgroup|new-localuser|invoke-expression|iex|invoke-webrequest|iwr|invoke-restmethod|irm|"
    r"start-bitstransfer|curl|wget|certutil|bitsadmin|mshta|rundll32|regsvr32|vssadmin|wmic|schtasks|"
    r"set-content|add-content|out-file|stop-process|kill|taskkill)\b)"
    r"|(-enc(odedcommand)?\b)|(-force\b)|(runas)|(-verb\s+runas)|(>\s*[^&|]+$)|(\bstart-process\b.*-verb)",
    re.I)
DELETE_KEYS = {"delete", "del"}


def _fake_shot() -> dict:
    """Tests: a blank 1280x800 picture standing in for a screenshot of a 1920x1200 screen."""
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (1280, 800), (40, 44, 52)).save(buf, "JPEG", quality=60)
    return {"jpeg": buf.getvalue(), "origin": (0, 0), "scale": 1.5, "size": (1280, 800)}


def run_powershell(cmd: str) -> str:
    """Runs one PowerShell command hidden, as the user (never elevated), and returns its output (trimmed)."""
    import subprocess
    try:
        p = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
                            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + cmd],
                           capture_output=True, timeout=RUN_TIMEOUT_S, creationflags=0x08000000)
        out = (p.stdout.decode("utf-8", "replace") + ("\n" + p.stderr.decode("utf-8", "replace") if p.returncode else "")).strip()
        return (out or "(no output)")[:6000]
    except subprocess.TimeoutExpired:
        return f"(stopped after {RUN_TIMEOUT_S} s)"
    except Exception as e:  # noqa
        return f"(could not run: {e.__class__.__name__})"


def _stem(exe: str) -> str:
    return os.path.splitext(exe or "")[0].lower()


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


class Job:
    def __init__(self, jid: int, windows: list[dict]):
        self.id = jid
        self.windows = windows            # the numbered list Claude saw
        self.new: int | None = None       # the window the last open brought up
        self.shot: dict | None = None     # the last screenshot's origin and scale
        self.cancelled = False
        self.typed = 0
        self.typing_target: int | None = None
        self.newline = "shift+enter"
        self.pending_nl = ""             # line breaks held back until more text follows them
        self.undo: list = []
        self.steps = 0
        self.failed = 0


class Executor:
    def __init__(self, apps: apps_mod.Apps, emit):
        self.apps = apps
        self.emit = emit
        self.q: queue.Queue = queue.Queue()
        self.jobs: dict[int, Job] = {}
        self.history: list[tuple[float, list]] = []   # (when, undo entries) per finished job
        self.own_hwnds: set[int] = set()
        self.shot_guard = None          # set by the controller: hides the overlay around a screenshot
        self.notes_source: dict | None = None   # set by the controller before "make the notes"
        self.memory = None              # set by the controller: memory.Memory (remember / forget)
        self.last_doc = ""
        self.dry_run = bool(os.environ.get("CLAUDEHANDS_DRY_RUN"))   # tests: describe, do not touch the screen
        self._t = threading.Thread(target=self._run, name="executor", daemon=True)
        self._t.start()

    # ------------------------------------------------------------------ feeding ---
    def begin(self, jid: int, windows: list[dict]):
        self.q.put(("begin", jid, windows))

    def push(self, jid: int, action: dict):
        self.q.put(("act", jid, action))

    def end(self, jid: int):
        self.q.put(("end", jid, None))

    def cancel(self, jid: int | None = None):
        for j in list(self.jobs.values()):
            if jid is None or j.id == jid:
                j.cancelled = True

    def undo_last(self):
        self.q.put(("undo", 0, None))

    def busy(self) -> bool:
        return bool(self.jobs) or not self.q.empty()

    # ------------------------------------------------------------------- thread ---
    def _run(self):
        w.ensure_message_queue()
        try:            # opening files and links goes through the Windows shell, which wants COM on this thread
            import ctypes
            ctypes.windll.ole32.CoInitializeEx(None, 0x2)
        except Exception:
            pass
        while True:
            kind, jid, payload = self.q.get()
            try:
                if kind == "begin":
                    if jid in self.jobs:            # a later round of the same command: new window numbers only
                        self.jobs[jid].windows = payload or []
                    else:
                        self.jobs[jid] = Job(jid, payload or [])
                elif kind == "undo":
                    self._undo()
                elif kind == "end":
                    job = self.jobs.pop(jid, None)
                    if job is not None:
                        if job.undo:
                            self.history.append((time.time(), job.undo))
                            self.history = self.history[-20:]
                        self.emit(("job_done", jid, {"steps": job.steps, "failed": job.failed, "cancelled": job.cancelled}))
                elif kind == "act":
                    job = self.jobs.get(jid)
                    if job is None:
                        job = self.jobs[jid] = Job(jid, [])
                    if job.cancelled:
                        continue
                    self._do(job, payload or {})
            except Exception as e:  # noqa - one bad action must not stop the next command
                paths.log(f"executor: {kind} failed: {e!r}")
                self.emit(("step", jid, {"text": "Something went wrong there", "ok": False, "kind": "error"}))

    def _step(self, job: Job, text: str, ok: bool = True, kind: str = ""):
        job.steps += 1
        if not ok:
            job.failed += 1
        self.emit(("step", job.id, {"text": text, "ok": ok, "kind": kind, "t": time.time()}))

    # --------------------------------------------------------------- windows ---
    def _resolve(self, job: Job, ref) -> int | None:
        if ref is None or ref == "":
            ref = "focused"
        if isinstance(ref, (int, float)) or (isinstance(ref, str) and ref.strip().isdigit()):
            n = int(ref)
            if 1 <= n <= len(job.windows):
                h = job.windows[n - 1]["hwnd"]
                if w.user32.IsWindow(h):
                    return h
            return None
        r = str(ref).strip().lower()
        if r in ("new", "last", "opened"):
            return job.new if job.new and w.user32.IsWindow(job.new) else self._front()
        if r in ("focused", "this", "current", "front", "it", "active"):
            return self._front()
        want = _norm(r)
        wins = w.list_windows()
        for test in (lambda x: _norm(x["app"]) == want,
                     lambda x: want in _norm(x["app"]),
                     lambda x: want in _norm(x["title"]),
                     lambda x: _norm(x["app"]) in want and len(_norm(x["app"])) > 2):
            for x in wins:
                if test(x):
                    return x["hwnd"]
        return None

    def _front(self) -> int | None:
        fg = w.foreground()
        if fg and w.pid_of(fg) != w.OWN_PID and w.is_app_window(w.root_of(fg)):
            return w.root_of(fg)
        wins = w.list_windows()
        return wins[0]["hwnd"] if wins else None

    def _name(self, hwnd: int) -> str:
        try:
            d = w.describe(hwnd)
            return d["app"]
        except Exception:
            return "the window"

    def _remember(self, job: Job, hwnd: int):
        try:
            job.undo.append(("place", hwnd, w.placement(hwnd)))
        except Exception:
            pass

    def _spot_window(self, hwnd: int, delay: float = 0.06):
        time.sleep(delay)
        try:
            if not w.user32.IsIconic(hwnd):
                self.emit(("spot", {"rect": w.frame_rect(hwnd)}))
        except Exception:
            pass

    # ---------------------------------------------------------------- actions ---
    def _do(self, job: Job, a: dict):
        do = str(a.get("do") or "").strip().lower()
        if do != "type_chunk":
            paths.trace(f"job {job.id} action {do}")
        fn = getattr(self, "_a_" + do.replace("-", "_"), None)
        if fn is None:
            self._step(job, f"Skipped an unknown action ({do or 'blank'})", ok=False, kind="error")
            return
        fn(job, a)

    def _a_say(self, job: Job, a: dict):
        text = str(a.get("text") or "").strip()
        if text:
            self.emit(("say", job.id, text, str(a.get("feel") or "")))

    def _a_wait(self, job: Job, a: dict):
        time.sleep(min(max(float(a.get("ms") or 300), 0), 3000) / 1000)

    def _a_open(self, job: Job, a: dict):
        name = str(a.get("app") or "").strip()
        app = self.apps.find(name)
        if app is None:
            self._step(job, f"No app called {name}", ok=False, kind="open")
            return
        # Already open: switching to it is instant and is what "open X" means when X is running.
        want = _norm(app["name"])
        # "Blender 5.3" is running as "Blender": the same name plus a version number counts.
        existing = [x for x in w.list_windows()
                    if _norm(x["app"]) and re.fullmatch(re.escape(_norm(x["app"])) + r"( [0-9 ]+)?", want)] if not self.dry_run else []
        if existing and not a.get("new_window"):
            h = existing[0]["hwnd"]
            w.force_foreground(h)
            job.new = h
            self._step(job, f"Switched to {app['name']}", kind="open")
            self._spot_window(h)
            return
        if self.dry_run:
            self._step(job, f"Opened {app['name']}", kind="open")
            return
        before = {x["hwnd"] for x in w.list_windows()}
        fg0 = w.foreground()
        if not self.apps.launch(app):
            self._step(job, f"Couldn't open {app['name']}", ok=False, kind="open")
            return
        found = None
        end = time.time() + 10
        while time.time() < end and not job.cancelled:
            time.sleep(0.08)
            fg = w.foreground()
            if fg and fg != fg0 and w.pid_of(fg) != w.OWN_PID and w.is_app_window(w.root_of(fg)):
                found = w.root_of(fg)
                break
            new = [x["hwnd"] for x in w.list_windows() if x["hwnd"] not in before]
            if new:
                found = new[0]
                time.sleep(0.15)
                break
        if found:
            job.new = found
            if w.foreground() != found:
                w.force_foreground(found)
            time.sleep(0.12)              # let the app take keyboard focus inside its window
            self._step(job, f"Opened {app['name']}", kind="open")
            self._spot_window(found)
        else:
            self._step(job, f"Opened {app['name']} (still starting)", kind="open")

    def _a_open_url(self, job: Job, a: dict):
        url = str(a.get("url") or "")
        if apps_mod.open_url(url):
            host = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
            self._step(job, f"Opened {host}", kind="open")
            time.sleep(0.6)
        else:
            self._step(job, "That link didn't look right", ok=False, kind="open")

    def _a_open_path(self, job: Job, a: dict):
        shown = apps_mod.open_path(str(a.get("path") or ""))
        if shown:
            self._step(job, f"Opened {shown}", kind="open")
            time.sleep(0.5)
        else:
            self._step(job, "Couldn't find that file", ok=False, kind="open")

    def _a_copy(self, job: Job, a: dict):
        text = str(a.get("text") or "")
        ok = True if self.dry_run else w.set_clipboard_text(text)
        self._step(job, "Copied it" if ok else "Couldn't reach the clipboard", ok=ok, kind="key")

    def _a_read_clipboard(self, job: Job, a: dict):
        text = os.environ.get("CLAUDEHANDS_TEST_CLIPBOARD") if self.dry_run else w.get_clipboard_text()
        self.emit(("observe", job.id, {"kind": "clipboard", "text": text}))
        self._step(job, "Read the clipboard" if text else "The clipboard is empty", ok=bool(text), kind="look")

    def _a_run(self, job: Job, a: dict):
        cmd = str(a.get("command") or "").strip()
        if not cmd:
            self.emit(("observe", job.id, {"kind": "run", "command": "", "output": "(no command)"}))
            return
        if RUN_BLOCKED.search(cmd):
            self.emit(("observe", job.id, {"kind": "run", "command": cmd,
                                           "output": "REFUSED: this assistant never runs commands that delete, wipe, shut down, "
                                                     "change accounts or security, download, or write files."}))
            self._step(job, "Won't run that one", ok=False, kind="run")
            return
        if self.dry_run:
            out = os.environ.get("CLAUDEHANDS_TEST_RUN_OUTPUT", "42")
        else:
            out = run_powershell(cmd)
        self.emit(("observe", job.id, {"kind": "run", "command": cmd, "output": out}))
        self._step(job, "Checked", kind="run")

    def _a_open_folder(self, job: Job, a: dict):
        shown = apps_mod.open_folder(str(a.get("path") or ""))
        if shown:
            self._step(job, f"Opened {shown}", kind="open")
            time.sleep(0.4)
        else:
            self._step(job, "That folder doesn't exist", ok=False, kind="open")

    def _a_focus(self, job: Job, a: dict):
        h = self._resolve(job, a.get("window"))
        if not h:
            self._step(job, "Couldn't find that window", ok=False, kind="window")
            return
        if not self.dry_run:
            w.force_foreground(h)
        self._step(job, f"Switched to {self._name(h)}", kind="window")
        self._spot_window(h)

    def _a_snap(self, job: Job, a: dict):
        h = self._resolve(job, a.get("window"))
        if not h:
            self._step(job, "Couldn't find that window", ok=False, kind="window")
            return
        mons = w.monitors()
        mon = w.monitor_of(h)
        if a.get("screen"):
            idx = int(a["screen"])
            mon = next((m for m in mons if m["index"] == idx), mon)
        where = str(a.get("where") or "left")
        rect = w.snap_rect(where, mon)
        if rect is None:
            self._step(job, f"Don't know where '{where}' is", ok=False, kind="window")
            return
        self._remember(job, h)
        if not self.dry_run:
            w.place_frame(h, *rect)
        label = where.replace("-", " ")
        self._step(job, f"{self._name(h)} → {label}", kind="window")
        self.emit(("spot", {"rect": rect}))

    def _a_move(self, job: Job, a: dict):
        h = self._resolve(job, a.get("window"))
        if not h:
            self._step(job, "Couldn't find that window", ok=False, kind="window")
            return
        x, y, cw, ch = w.frame_rect(h)
        nx, ny = int(a.get("x", x)), int(a.get("y", y))
        nw, nh = max(160, int(a.get("w", cw))), max(120, int(a.get("h", ch)))
        self._remember(job, h)
        if not self.dry_run:
            w.place_frame(h, nx, ny, nw, nh)
        self._step(job, f"Moved {self._name(h)}", kind="window")
        self.emit(("spot", {"rect": (nx, ny, nw, nh)}))

    def _state(self, job: Job, a: dict, verb: str, fn):
        h = self._resolve(job, a.get("window"))
        if not h:
            self._step(job, "Couldn't find that window", ok=False, kind="window")
            return None
        name = self._name(h)
        self._remember(job, h)
        if not self.dry_run:
            fn(h)
        self._step(job, f"{verb} {name}", kind="window")
        return h

    def _a_maximize(self, job: Job, a: dict):
        h = self._state(job, a, "Maximized", w.maximize)
        if h:
            self._spot_window(h, 0.25)

    def _a_minimize(self, job: Job, a: dict):
        self._state(job, a, "Minimized", w.minimize)

    def _a_restore(self, job: Job, a: dict):
        h = self._state(job, a, "Restored", w.restore)
        if h:
            self._spot_window(h, 0.25)

    def _a_close(self, job: Job, a: dict):
        h = self._resolve(job, a.get("window"))
        if not h:
            self._step(job, "Couldn't find that window", ok=False, kind="window")
            return
        name = self._name(h)
        if not self.dry_run:
            w.close(h)
        self._step(job, f"Closed {name}", kind="window")

    def _a_show_desktop(self, job: Job, a: dict):
        if not self.dry_run:
            w.press_combo("win+d")
        self._step(job, "Showed the desktop", kind="window")

    # ------------------------------------------------------------------ typing ---
    def _typing_ready(self, job: Job) -> bool:
        h = self._front()
        if not h:
            self._step(job, "Nothing is open to type into", ok=False, kind="type")
            return False
        job.typing_target = h
        exe = _stem(w.describe(h)["exe"]) if not self.dry_run else ""
        job.newline = "enter" if exe in ENTER_IS_NEWLINE else "shift+enter"
        if not self.dry_run:
            if w.foreground() != h:
                w.force_foreground(h)
            w.wait_modifiers_released()
        job.typed = 0
        job.pending_nl = ""
        return True

    def _moved_away(self, job: Job) -> bool:
        """You clicked into another window while it was typing: the rest must not land there."""
        fg = w.foreground()
        return bool(fg) and job.typing_target not in (None, -1) and w.root_of(fg) != job.typing_target

    def _type(self, job: Job, text: str):
        if not text or job.typing_target == -1:
            return
        if job.newline != "enter":
            # Outside editors a line break is Shift+Enter, and one at the very end does nothing useful
            # (in Chrome's address bar Shift+Enter even opens a new window). Hold trailing breaks back:
            # they are typed only if more text follows; Claude presses Enter as its own key action.
            text = job.pending_nl + text
            body = text.rstrip("\n")
            job.pending_nl = text[len(body):]
            text = body
            if not text:
                return
        if self.dry_run:
            job.typed += len(text)
            return
        job.typed += w.type_text(text, job.newline, should_stop=lambda: job.cancelled or self._moved_away(job))
        self.emit(("typing", job.id, job.typed))
        if not job.cancelled and self._moved_away(job):
            job.typing_target = -1
            self._step(job, "Stopped typing: you switched windows", ok=False, kind="type")

    def _a_type_begin(self, job: Job, a: dict):
        if not self._typing_ready(job):
            job.typing_target = -1

    def _a_type_chunk(self, job: Job, a: dict):
        if job.typing_target == -1:
            return
        self._type(job, str(a.get("text") or ""))

    def _a_type_end(self, job: Job, a: dict):
        if job.typing_target == -1:
            job.typing_target = None
            return
        words = int(a.get("words") or 0)
        self._step(job, f"Typed {words} word{'s' if words != 1 else ''}" if words else "Typed it", kind="type")
        job.typing_target = None

    def _a_type(self, job: Job, a: dict):
        text = str(a.get("text") or "")
        if not text:
            return
        if not self._typing_ready(job):
            return
        self._type(job, text)
        if job.typing_target == -1:
            job.typing_target = None
            return
        job.typing_target = None
        n = len(text.split())
        self._step(job, f"Typed {n} word{'s' if n != 1 else ''}", kind="type")

    # ------------------------------------------------------------------- keys ---
    def _a_key(self, job: Job, a: dict):
        combo = str(a.get("keys") or a.get("key") or "")
        rep = int(a.get("repeat") or 1)
        if w.parse_combo(combo) is None:
            self._step(job, f"Didn't recognise the key {combo}", ok=False, kind="key")
            return
        h = self._front()
        exe = _stem(w.describe(h)["exe"]) if h and not self.dry_run else os.environ.get("CLAUDEHANDS_TEST_FRONT_EXE", "")
        if exe in FILE_PLACES and DELETE_KEYS & set(combo.lower().replace(" ", "").split("+")):
            # Files are never deleted by the assistant: deleting is done by hand.
            self._step(job, "Deleting files is yours to do by hand", ok=False, kind="key")
            return
        if not self.dry_run:
            if h and w.foreground() != h:
                w.force_foreground(h)
            w.wait_modifiers_released()
            w.press_combo(combo, rep)
            time.sleep(0.05)
        pretty = "+".join(p[:1].upper() + p[1:] for p in combo.lower().split("+"))
        self._step(job, f"Pressed {pretty}" + (f" ×{rep}" if rep > 1 else ""), kind="key")

    MEDIA = {"play_pause": ("play_pause", "Play / pause"), "play": ("play_pause", "Play"), "pause": ("play_pause", "Pause"),
             "next": ("next", "Next track"), "previous": ("previous", "Previous track"), "prev": ("previous", "Previous track"),
             "volume_up": ("volume_up", "Volume up"), "volume_down": ("volume_down", "Volume down"), "mute": ("mute", "Mute")}

    def _a_media(self, job: Job, a: dict):
        key = str(a.get("key") or "play_pause").lower().replace(" ", "_")
        vk, label = self.MEDIA.get(key, (None, None))
        if not vk:
            self._step(job, f"Unknown media key {key}", ok=False, kind="media")
            return
        rep = int(a.get("repeat") or (5 if vk.startswith("volume") else 1))
        if not self.dry_run:
            w.press_combo(vk, rep)
        self._step(job, label, kind="media")

    def _a_scroll(self, job: Job, a: dict):
        d = str(a.get("dir") or a.get("direction") or "down").lower()
        amt = int(a.get("amount") or 5)
        if not self.dry_run:
            h = self._front()
            at = None
            if h:
                x, y, cw, ch = w.frame_rect(h)
                cx, cy = w.cursor()
                if not (x <= cx < x + cw and y <= cy < y + ch):
                    at = (x + cw // 2, y + ch // 2)
            w.scroll(d, amt, at)
        self._step(job, f"Scrolled {d}", kind="mouse")

    # ---------------------------------------------------------------- observing ---
    def _a_read_selection(self, job: Job, a: dict):
        h = self._front()
        exe = _stem(w.describe(h)["exe"]) if h and not self.dry_run else ""
        if exe in TERMINALS:
            self.emit(("observe", job.id, {"kind": "selection", "text": None, "note": "The window in front is a terminal; Ctrl+C there would stop a program, so the selection was not read."}))
            self._step(job, "Can't read a terminal's selection", ok=False, kind="look")
            return
        text = None if self.dry_run else w.copy_selection()
        if self.dry_run:
            text = os.environ.get("CLAUDEHANDS_TEST_SELECTION")
        self.emit(("observe", job.id, {"kind": "selection", "text": text}))
        self._step(job, "Read your selection" if text else "Nothing was selected", ok=bool(text), kind="look")

    def _a_look(self, job: Job, a: dict):
        try:
            if self.shot_guard:
                self.shot_guard(True)       # the overlay steps aside so Claude sees the whole screen
            try:
                shot = _fake_shot() if self.dry_run else w.screenshot()
            finally:
                if self.shot_guard:
                    self.shot_guard(False)
        except Exception as e:  # noqa
            paths.log(f"look: screenshot failed {e!r}")
            self.emit(("observe", job.id, {"kind": "look", "jpeg": None}))
            self._step(job, "Couldn't take a screenshot", ok=False, kind="look")
            return
        job.shot = shot
        self.emit(("observe", job.id, {"kind": "look", "jpeg": shot["jpeg"], "size": shot["size"]}))
        self._step(job, "Looked at the screen", kind="look")

    def _to_screen(self, job: Job, x, y) -> tuple[int, int] | None:
        if not job.shot:
            return None
        ox, oy = job.shot["origin"]
        s = job.shot["scale"]
        return round(ox + float(x) * s), round(oy + float(y) * s)

    def _a_click(self, job: Job, a: dict):
        p = self._to_screen(job, a.get("x", 0), a.get("y", 0))
        if p is None:
            self._step(job, "Need to look before clicking", ok=False, kind="mouse")
            return
        self.emit(("spot", {"point": p}))
        if not self.dry_run:
            time.sleep(0.12)
            w.click(*p, button=str(a.get("button") or "left"), double=bool(a.get("double")))
        self._step(job, "Double-clicked" if a.get("double") else "Right-clicked" if a.get("button") == "right" else "Clicked", kind="mouse")

    def _a_drag(self, job: Job, a: dict):
        f, t = a.get("from") or [0, 0], a.get("to") or [0, 0]
        p0, p1 = self._to_screen(job, *f[:2]), self._to_screen(job, *t[:2])
        if p0 is None or p1 is None:
            self._step(job, "Need to look before dragging", ok=False, kind="mouse")
            return
        self.emit(("spot", {"point": p0}))
        if not self.dry_run:
            w.drag(*p0, *p1)
        self.emit(("spot", {"point": p1}))
        self._step(job, "Dragged it", kind="mouse")

    # -------------------------------------------------------------------- undo ---
    def _a_self(self, job: Job, a: dict):
        what = str(a.get("what") or "hide").lower()
        if what not in ("hide", "show", "pause", "resume", "quit"):
            what = "hide"
        self.emit(("self", job.id, what))
        self._step(job, {"hide": "Hid myself", "show": "Back!", "pause": "Stopped listening",
                         "resume": "Listening again", "quit": "Quitting"}[what], kind="self")

    def _a_notes(self, job: Job, a: dict):
        what = str(a.get("what") or "start").lower()
        if what not in ("start", "stop", "make"):
            what = "start"
        self.emit(("notes", job.id, what))
        self._step(job, {"start": "Note-taker on", "stop": "Note-taker off", "make": "Writing up your notes"}[what], kind="notes")

    def _a_notes_doc(self, job: Job, a: dict):
        """Claude's notes plus the full transcript, as a real Word document, saved and opened."""
        from . import docx_lite
        src = self.notes_source or {}
        title = re.sub(r"\s+", " ", str(a.get("title") or "Notes")).strip()[:80] or "Notes"
        folder = src.get("folder") or os.path.join(w.known_folder("Documents"), "Claude Hands Notes")
        os.makedirs(folder, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H.%M")
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title).strip(" .") or "Notes"
        path = os.path.join(folder, f"{stamp} {safe}.docx")
        lines = src.get("lines") or []
        sub = src.get("subtitle") or time.strftime("%A %d %B %Y")
        docx_lite.write(path, title, sub, str(a.get("markdown") or ""), "Full transcript", lines)
        self.last_doc = path
        if not self.dry_run and not os.environ.get("CLAUDEHANDS_TEST_NO_LAUNCH"):
            try:
                os.startfile(path)  # noqa: S606 - the document it just wrote
            except Exception as e:  # noqa
                paths.log(f"notes: could not open the document {e!r}")
        self._step(job, f"Made \"{title}\"", kind="notes")

    # ------------------------------------------------------- memory and modes ---
    def _a_remember(self, job: Job, a: dict):
        if self.memory is None:
            return
        ok, line = self.memory.add(str(a.get("text") or ""))
        text = str(a.get("text") or "").strip()
        short = text if len(text) <= 48 else text[:45] + "..."
        self._step(job, f"Remembered: {short}" if ok else "Didn't keep that one", ok=ok, kind="memory")
        self.emit(("memory", job.id, {"ok": ok, "line": line}))

    def _a_forget(self, job: Job, a: dict):
        if self.memory is None:
            return
        gone = self.memory.forget(str(a.get("text") or ""))
        if gone:
            line = "Forgotten." if len(gone) == 1 else f"Forgot all {len(gone)} things."
            self._step(job, "Forgot: " + (gone[0][:45] if len(gone) == 1 else f"{len(gone)} things"), kind="memory")
        else:
            line = "I don't have anything like that to forget."
            self._step(job, "Nothing to forget", ok=False, kind="memory")
        self.emit(("memory", job.id, {"ok": bool(gone), "line": line}))

    def _a_recall(self, job: Job, a: dict):
        if self.memory is not None:
            self.emit(("say", job.id, self.memory.recall_line(), "happy" if self.memory.texts() else "curious"))

    def _a_timer(self, job: Job, a: dict):
        what = str(a.get("what") or "start").lower()
        if what not in ("start", "stop", "status"):
            what = "start"
        try:
            secs = int(float(a.get("seconds") or 0) or float(a.get("minutes") or 0) * 60)
        except (TypeError, ValueError):
            secs = 0
        if what == "start" and secs <= 0:
            secs = 25 * 60
        self.emit(("timer", job.id, {"what": what, "seconds": secs}))

    def _a_watch(self, job: Job, a: dict):
        what = str(a.get("what") or "start").lower()
        if what not in ("start", "stop", "tell"):
            what = "start"
        self.emit(("watch_cmd", job.id, {"what": what, "focus": str(a.get("focus") or "")}))

    def _a_undo(self, job: Job, a: dict):
        self._undo(job)

    def _a_none(self, job: Job, a: dict):
        pass

    def _undo(self, job: Job | None = None):
        """Puts back the windows the last command moved (within UNDO_WINDOW_S); otherwise Ctrl+Z in the app."""
        def step(text, kind):
            if job is not None:
                self._step(job, text, kind=kind)
            else:
                self.emit(("step", 0, {"text": text, "ok": True, "kind": kind, "t": time.time()}))

        while self.history and time.time() - self.history[-1][0] > UNDO_WINDOW_S:
            self.history.pop()
        if not self.history:
            if not self.dry_run:
                h = self._front()
                if h and w.foreground() != h:
                    w.force_foreground(h)
                w.wait_modifiers_released()
                w.press_combo("ctrl+z")
            step("Pressed Ctrl+Z", "key")
            return
        _when, entries = self.history.pop()
        for kind, hwnd, wp in reversed(entries):
            if kind == "place" and w.user32.IsWindow(hwnd) and not self.dry_run:
                w.set_placement(hwnd, wp)
        step("Put the windows back", "window")
