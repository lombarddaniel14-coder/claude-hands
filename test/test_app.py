"""Claude Hands stress test. Nothing appears on screen and nothing takes the keyboard:
windows are invisible and under everything, Claude is a stand-in (fakeclaude.py), the executor runs dry
(it describes actions without doing them), except the window-placement checks, which move an invisible
test window of this process only.

    python test/test_app.py [picture folder]

Pictures of him and his bubble in every state, and the settings window, go to the picture folder for a visual check.
"""
import json
import os
import random
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SHOTS = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="claudehands-shots-")
os.makedirs(SHOTS, exist_ok=True)
HOME = tempfile.mkdtemp(prefix="claudehands-test-")
os.environ.update({
    "CLAUDEHANDS_TEST": "1", "CLAUDEHANDS_HOME": HOME, "CLAUDEHANDS_FAKE_CLAUDE": "1", "CLAUDEHANDS_DRY_RUN": "1",
    "CLAUDEHANDS_NO_SPEECH": "1", "CLAUDEHANDS_TEST_NO_LAUNCH": "1", "QT_D3D_NO_VBLANK_THREAD": "1",
    "CLAUDEHANDS_TEST_APPS": json.dumps([{"Name": n, "AppID": n.lower()} for n in
                                         ["Notepad", "Spotify", "Google Chrome", "Word", "Calculator", "Blender 5.3",
                                          "File Explorer", "Visual Studio Code", "Claude", "Claude Cam"]]),
})

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f"   [{detail}]" if detail and not cond else ""))


# =============================================================== stream parser ===
from app.brain import StreamParser, turn_text  # noqa: E402


def parse_all(text, chunk_sizes=(1, 2, 3, 7)):
    outs = []
    for size in chunk_sizes:
        acts = []
        p = StreamParser(acts.append)
        i = 0
        rnd = random.Random(size)
        while i < len(text):
            n = rnd.randint(1, size)
            p.feed(text[i:i + n])
            i += n
        p.finish()
        outs.append(acts)
    return outs


def typed_of(acts):
    return "".join(a.get("text", "") for a in acts if a["do"] in ("type_chunk", "type"))


src = ('{"do":"open","app":"Notepad"}\n'
       '{"do":"type","text":"Line one \\"quoted\\" \\\\ back\\nLine two caf\\u00e9 \\ud83d\\ude00 end"}\n'
       '{"do":"snap","window":2,"where":"left"}{"do":"snap","window":3,"where":"right"}\n'
       '```\n'
       'Sure, here you go\n'
       '{"do":"key","keys":"ctrl+s"}')
for acts in parse_all(src):
    kinds = [a["do"] for a in acts if a["do"] != "type_chunk"]
    ok = (kinds == ["open", "type_begin", "type_end", "snap", "snap", "say", "key"]
          and typed_of(acts) == 'Line one "quoted" \\ back\nLine two café 😀 end')
    check("parser: streamed type, escapes, emoji, two per line, fence, prose, last line", ok, f"{kinds} {typed_of(acts)!r}")
acts = []
p = StreamParser(acts.append)
p.feed('{"do":"type","text":"unfinished')
p.finish()
check("parser: unterminated type still ends", [a["do"] for a in acts] == ["type_begin", "type_chunk", "type_end"] and typed_of(acts) == "unfinished")
acts = []
p = StreamParser(acts.append)
p.feed('{"do": "type", "text": "spaced keys"}\n{"text":"x","do":"type"}\n')
p.finish()
check("parser: spaced keys stream; other key order still types", typed_of(acts) == "spaced keysx", typed_of(acts))
acts = []
p = StreamParser(acts.append)
p.feed('{"do":"say","text":"a"}\n\n   \n{"broken json\n')
p.finish()
check("parser: blank and broken lines are ignored", [a["do"] for a in acts] == ["say"], str(acts))

acts = []
p = StreamParser(acts.append)
for ch in 'Ooh, Paris! Coming up. [excited]\n{"do":"open","app":"Notepad"}\n':
    p.feed(ch)
p.finish()
check("parser: plain first line is his bubble line, [feel] read off it",
      acts[0] == {"do": "say", "text": "Ooh, Paris! Coming up.", "feel": "excited"} and acts[1]["do"] == "open", str(acts))
acts = []
p = StreamParser(acts.append)
p.feed("ok\n")
p.finish()
check("parser: the warm-up's 'ok' is not a bubble line", acts == [], str(acts))

msg = turn_text("snap it", [{"hwnd": 5, "app": "Word", "title": "x" * 200, "state": "maximized", "rect": (0, 0, 1920, 1128), "screen": 1}],
                [{"index": 1, "x": 0, "y": 0, "w": 1920, "h": 1200, "work": (0, 0, 1920, 1128), "primary": True}], 5)
check("turn text: numbered windows, focused, long titles cut", "FOCUSED: 1" in msg and '1 Word - "' in msg and "..." in msg and "SCREEN 1" in msg)

# ================================================================ which speech program runs ===
from app import paths as _paths  # noqa: E402
import tempfile  # noqa: E402

with tempfile.TemporaryDirectory() as _d:
    _mine, _venv_py = os.path.join(_d, "mine.exe"), os.path.join(_d, "speech-venv", "Scripts", "python.exe")
    _bundled = os.path.join(_d, "speech", "Claude Hands Speech.exe")
    _old = (_paths.bundled_speech, _paths.speech_python, os.environ.pop("CLAUDEHANDS_SPEECH_PYTHON", None))
    _paths.bundled_speech = lambda: _bundled
    _paths.speech_python = lambda s=None: (s or {}).get("speech_python") or _venv_py
    try:
        _none = _paths.speech_command({})
        for f in (_bundled, _venv_py, _mine):
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w").close()
        _pkg = _paths.speech_command({})
        _own = _paths.speech_command({"speech_python": _mine})
        _gone = _paths.speech_command({"speech_python": os.path.join(_d, "nope.exe")})
    finally:
        _paths.bundled_speech, _paths.speech_python = _old[0], _old[1]
        if _old[2]:
            os.environ["CLAUDEHANDS_SPEECH_PYTHON"] = _old[2]
check("speech: off when there's nothing to run", _none is None, str(_none))
check("speech: the packaged worker before the default environment", _pkg == [_bundled], str(_pkg))
check("speech: your own environment (settings) first", bool(_own) and _own[0] == _mine and _own[-1].endswith("asr_worker.py"), str(_own))
check("speech: a missing setting falls back to the packaged worker", _gone == [_bundled], str(_gone))

# ================================================================ apps + fast path ===
from app.apps import Apps  # noqa: E402
from app.fastpath import FastPath, is_cancel, normalize  # noqa: E402
from app import winapi as w  # noqa: E402

apps = Apps()
apps.refresh()
check("apps: test list loaded", len(apps.names()) == 10)
check("apps: alias chrome", (apps.find("chrome") or {}).get("name") == "Google Chrome")
check("apps: version suffix", (apps.find("blender") or {}).get("name") == "Blender 5.3")
check("apps: claude vs claude cam", (apps.find("claude cam") or {}).get("name") == "Claude Cam" and (apps.find("claude") or {}).get("name") == "Claude")
check("apps: strict refuses a guess", apps.find("spotfire", strict=True) is None)
check("apps: nothing for nonsense", apps.find("the pod bay doors", strict=True) is None)

fp = FastPath(apps)
WINS = [{"hwnd": 11, "app": "Google Chrome", "title": "GitHub", "state": "normal", "rect": (0, 0, 9, 9), "screen": 1},
        {"hwnd": 12, "app": "Spotify", "title": "Spotify", "state": "normal", "rect": (0, 0, 9, 9), "screen": 1}]
cases = {
    "Open Spotify.": [{"do": "open", "app": "Spotify"}],
    "um, please maximize this window.": [{"do": "maximize", "window": "focused"}],
    "snap chrome to the left": [{"do": "snap", "window": "Google Chrome", "where": "left"}],
    "Put Spotify on the right side of the screen": [{"do": "snap", "window": "Spotify", "where": "right"}],
    "close this": [{"do": "close", "window": "focused"}],
    "close the tab": [{"do": "key", "keys": "ctrl+w"}],
    "next song": [{"do": "media", "key": "next"}],
    "press control shift t": [{"do": "key", "keys": "ctrl+shift+t", "repeat": 1}],
    "press enter three times": [{"do": "key", "keys": "enter", "repeat": 3}],
    "scroll down a lot": [{"do": "scroll", "dir": "down", "amount": 15}],
    "switch to chrome": [{"do": "focus", "window": "Google Chrome"}],
    "go to calculator": [{"do": "open", "app": "Calculator"}],
    "open a new tab": [{"do": "key", "keys": "ctrl+t"}],
    "undo that": [{"do": "undo"}],
    "show the desktop": [{"do": "show_desktop"}],
    "open my downloads folder": None,
    "write a poem about lifting": None,
    "open the pod bay doors": None,
    "minimize word": None,               # Word is installed but not open: Claude decides
    "put chrome on the left and spotify on the right": None,
    "press the flux capacitor": None,
    "Close yourself.": [{"do": "self", "what": "hide"}],
    "go away": [{"do": "self", "what": "hide"}],
    "quit claude hands": [{"do": "self", "what": "quit"}],
    "come back": [{"do": "self", "what": "show"}],
}
bad = []
for phrase, want in cases.items():
    got = fp.parse(phrase, WINS)
    if got != want:
        bad.append(f"{phrase!r} -> {got}")
check(f"fast path: {len(cases)} phrases", not bad, "; ".join(bad))
check("fast path: cancel words", is_cancel("Never mind.") and is_cancel("stop") and not is_cancel("stop the music"))
check("fast path: normalize strips filler", normalize("Hey, could you please open Spotify for me?") == "open spotify")

# ====================================================================== winapi ===
check("keys: combos", w.parse_combo("ctrl+shift+t") == [w.VK_CONTROL, w.VK_SHIFT, 0x54] and w.parse_combo("alt+f4") == [w.VK_MENU, 0x73]
      and w.parse_combo("ctrl+alt+delete") is None and w.parse_combo("hyperdrive") is None and w.parse_combo("ctrl+plus") == [w.VK_CONTROL, 0xBB])
mon = {"x": 0, "y": 0, "w": 1920, "h": 1200, "work": (0, 0, 1920, 1128)}
check("snap: halves, corners, thirds", w.snap_rect("left", mon) == (0, 0, 960, 1128) and w.snap_rect("bottom right", mon) == (960, 564, 960, 564)
      and w.snap_rect("right-third", mon) == (1280, 0, 640, 1128) and w.snap_rect("sideways", mon) is None)

sent = []
real_send, real_combo = w._send, w.press_combo
w._send = lambda inputs: sent.extend(inputs) or len(inputs)
combos = []
w.press_combo = lambda c, r=1: combos.append(c) or True
w.type_text("Hi é😀\nx\ty", "shift+enter")
w._send, w.press_combo = real_send, real_combo
units = [i.ki.wScan for i in sent if not (i.ki.dwFlags & w.KEYEVENTF_KEYUP)]
check("typing: unicode units, emoji pair, newline + tab as keys",
      units == [ord("H"), ord("i"), ord(" "), 0xE9, 0xD83D, 0xDE00, ord("x"), ord("y")] and combos == ["shift+enter", "tab"], f"{units} {combos}")

old_clip = w.get_clipboard_text()
mark = f"claude-hands-test-{time.time()}"
ok_set = w.set_clipboard_text(mark)
got = w.get_clipboard_text()
if old_clip is not None:
    w.set_clipboard_text(old_clip)
check("clipboard: write and read back (then restored)", ok_set and got == mark)

# ================================================================ the Qt app ===
from PySide6.QtCore import QMetaObject, Q_ARG, Qt  # noqa: E402
from PySide6.QtWidgets import QWidget  # noqa: E402

from app import main as M  # noqa: E402

built = M.build(["test"])
assert not isinstance(built, int), "windows did not load"
app, ctl, engine, wins, warnings = built
overlay, box, home = wins["Overlay"], wins["CommandBox"], wins["Home"]
buddy, bubble = wins["Buddy"], wins["Bubble"]


def pump(cond=lambda: False, seconds=1.0):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.005)
    return cond()


def child(win, name):
    return win.findChild(object, name) if hasattr(win, "findChild") else None


def grab(win, name):
    img = win.grabWindow()
    path = os.path.join(SHOTS, name + ".png")
    img.save(path)
    return img


def scene(name):
    """Him and his bubble as they would sit on screen, drawn over a busy desktop-like background."""
    from PySide6.QtGui import QColor, QImage, QPainter
    pump(seconds=1.6)                     # let the pop-in and the letters finish
    parts = [(buddy, buddy.grabWindow())]
    if bubble.isVisible():
        parts.append((bubble, bubble.grabWindow()))
    if box.isVisible():
        parts.append((box, box.grabWindow()))
    dpr = parts[0][1].devicePixelRatio() or 1.0
    left = min(win.x() for win, _ in parts) - 20
    top = min(win.y() for win, _ in parts) - 20
    right = max(win.x() + win.width() for win, _ in parts) + 20
    bottom = max(win.y() + win.height() for win, _ in parts) + 20
    img = QImage(int((right - left) * dpr), int((bottom - top) * dpr), QImage.Format.Format_ARGB32)
    img.setDevicePixelRatio(dpr)          # draw in screen (logical) coordinates, like the windows sit
    p = QPainter(img)
    for i in range(0, right - left, 40):
        p.fillRect(i, 0, 20, bottom - top, QColor("#DDE3EA"))
        p.fillRect(i + 20, 0, 20, bottom - top, QColor("#3B4A63"))
    for win, im in parts:
        p.drawImage(win.x() - left, win.y() - top, im)
    p.end()
    img.save(os.path.join(SHOTS, "scene-" + name + ".png"))


check("app: all five windows loaded, no QML warnings", overlay and box and home and buddy and bubble and not warnings, "; ".join(warnings[:3]))
check("him: on screen from the start, no app window", buddy.isVisible() and not home.isVisible())
ag = buddy.screen().availableGeometry()
check("him: standing in the bottom-right corner", buddy.x() > ag.center().x() and buddy.y() + buddy.height() > ag.bottom() - 40, f"{buddy.geometry()} in {ag}")
check("claude (stand-in): warm", pump(lambda: ctl.status.get("claude") == "ready", 10))
pump(lambda: bool(ctl.apps.names()), 5)

# ---- real window placement on an invisible test window (no focus, no taskbar button)
tw = QWidget()
tw.setWindowTitle("Claude Hands test window")
tw.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowTransparentForInput
                  | Qt.WindowType.WindowStaysOnBottomHint)
tw.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
tw.setWindowOpacity(0.0)
tw.resize(500, 400)
tw.show()
pump(seconds=0.3)
th = int(tw.winId())
from app.actions import Executor  # noqa: E402
events = []
ex = Executor(ctl.apps, events.append)
ex.dry_run = False
fake_list = [{"hwnd": th, "app": "Test", "title": "Claude Hands test window", "state": "normal", "rect": (0, 0, 0, 0), "screen": 1}]
before_rect = w.frame_rect(th)
ex.begin(901, fake_list)
ex.push(901, {"do": "snap", "window": 1, "where": "left"})
ex.end(901)
pump(lambda: any(e[0] == "job_done" and e[1] == 901 for e in events), 3)
target = w.snap_rect("left", w.monitor_of(th))
fr = w.frame_rect(th)
check("window: snapped flush to the left half (real move)", all(abs(a - b) <= 2 for a, b in zip(fr, target)), f"{fr} vs {target}")
check("window: a glow was requested where it went", any(e[0] == "spot" for e in events))
ex.undo_last()
pump(lambda: any(e[0] == "step" and "back" in e[2]["text"] for e in events), 3)
pump(seconds=0.2)
check("window: undo put it back", all(abs(a - b) <= 2 for a, b in zip(w.frame_rect(th), before_rect)), f"{w.frame_rect(th)} vs {before_rect}")
ex.begin(902, fake_list)
ex.push(902, {"do": "move", "window": 1, "x": 200, "y": 150, "w": 700, "h": 500})
ex.end(902)
pump(lambda: any(e[0] == "job_done" and e[1] == 902 for e in events), 3)
check("window: exact move", all(abs(a - b) <= 2 for a, b in zip(w.frame_rect(th), (200, 150, 700, 500))), str(w.frame_rect(th)))
ex.begin(903, fake_list)
ex.push(903, {"do": "snap", "window": 7, "where": "left"})
ex.push(903, {"do": "teleport"})
ex.end(903)
pump(lambda: any(e[0] == "job_done" and e[1] == 903 for e in events), 3)
fails = [e[2]["text"] for e in events if e[0] == "step" and e[1] == 903 and not e[2]["ok"]]
check("window: bad window number and unknown action fail politely", len(fails) == 2, str(fails))
os.environ["CLAUDEHANDS_TEST_FRONT_EXE"] = "explorer"
ex.dry_run = True
ex.begin(904, fake_list)
ex.push(904, {"do": "key", "keys": "shift+delete"})
ex.end(904)
pump(lambda: any(e[0] == "job_done" and e[1] == 904 for e in events), 3)
check("safety: Delete in File Explorer is refused", any(e[0] == "step" and e[1] == 904 and "by hand" in e[2]["text"] for e in events))
os.environ.pop("CLAUDEHANDS_TEST_FRONT_EXE", None)
from app.actions import Job  # noqa: E402
j = Job(905, [])
j.typing_target = 111
real_fg, real_root = w.foreground, w.root_of
w.root_of = lambda h: h
w.foreground = lambda: 222
away = ex._moved_away(j)
w.foreground = lambda: 111
stay = ex._moved_away(j)
w.foreground, w.root_of = real_fg, real_root
check("typing: stops if you click into another window", away and not stay)
typed_now = []
real_tt = w.type_text
w.type_text = lambda text, nl, should_stop=None: typed_now.append(text) or len(text)
j2 = Job(906, [])
j2.typing_target, j2.newline = 111, "shift+enter"
w.foreground, w.root_of = (lambda: 111), (lambda h: h)
ex.dry_run = False
for chunk in ("github.com", "\n"):
    ex._type(j2, chunk)
j3 = Job(907, [])
j3.typing_target, j3.newline = 111, "shift+enter"
for chunk in ("line one\n", "line two"):
    ex._type(j3, chunk)
ex.dry_run = True
w.type_text, w.foreground, w.root_of = real_tt, real_fg, real_root
check("typing: a line break at the very end is dropped outside editors; inner ones kept",
      typed_now == ["github.com", "line one", "\nline two"], str(typed_now))
tw.close()


# ---- commands end to end (stand-in Claude, dry executor)
def last():
    return ctl._history[-1] if ctl._history else {}


def wait_idle(seconds=10.0):
    pump(lambda: not ctl.queued and (ctl.current is None or ctl.current.finished), seconds)
    pump(seconds=0.1)


def run_and_wait(text, seconds=8.0, source="typed"):
    n = len(ctl._history)
    t = time.time()
    ctl.run(text, source)
    pump(lambda: len(ctl._history) > n, seconds)
    return time.time() - t


phase_seen = set()
ctl.changed.connect(lambda: phase_seen.add(ctl.phase))

t = run_and_wait("maximize this")
check("instant: maximize this", last().get("route") == "instant" and last().get("steps", [""])[0].startswith("Maximized"), str(last()))
check("instant: on screen within 0.1 s of the words", last().get("first_s", 9) < 0.1, str(last().get("first_s")))

phase_seen.clear()
moods_seen = set()
bubbles_seen = []
ctl.changed.connect(lambda: moods_seen.add(ctl.mood))
ctl.changed.connect(lambda: (bubbles_seen.append(ctl.bubbleText) if ctl.bubbleText and (not bubbles_seen or bubbles_seen[-1] != ctl.bubbleText) else None))
ctl.run("write a note to Sam")
pump(lambda: len(ctl._history) and ctl._history[-1]["text"] == "write a note to Sam", 8)
h = last()
check("claude: write -> open Notepad + typed words", h.get("route") == "claude" and h.get("steps", [])[:1] == ["Opened Notepad"]
      and any(s.startswith("Typed") for s in h.get("steps", [])), str(h))
check("him: thinking, then working, then happy", {"thinking", "happy"} <= moods_seen and ({"working", "typing"} & moods_seen), str(moods_seen))
check("bubble: his own line, from Claude", "Ooh, a note for Sam!" in bubbles_seen, str(bubbles_seen))
check("bubble: a check for each thing he did", bubble.property("stepCount") == 2, str(bubble.property("stepCount")))
img = bubble.grabWindow()
card = child(bubble, "bubbleCard")
dpr = img.devicePixelRatio() or 1.0
corner = img.pixelColor(2, 2) if bubble.property("side") == "left" else img.pixelColor(img.width() - 3, 2)
check("bubble: see-through around the bubble", corner.alpha() == 0, str(corner.alpha()))
inside = img.pixelColor(int((card.property("x") + 8) * dpr), int((card.property("y") + card.property("height") / 2) * dpr))
check("bubble: drawn as a light chat bubble", inside.alpha() > 230 and inside.red() > 230, f"{inside.red()},{inside.alpha()}")
pump(lambda: ctl.phase == "hidden", 9)
pump(lambda: not bubble.isVisible(), 2)
check("bubble: goes away after a moment; he stays", not bubble.isVisible() and buddy.isVisible())


def pose(name, phase, kind="claude", text="", heard="", steps=(), feel="", typing=False):
    """Puts him in a state and takes the picture (for the design check, not a behaviour test)."""
    ctl._heard = heard
    ctl._feel, ctl.feel_until = (feel, time.time() + 30) if feel else ("", 0)
    ctl._typing_now = typing
    ctl._bubble(kind, text, reset=True)
    for st in steps:
        ctl.stepAdded.emit(st, True)
    ctl._set_phase(phase, hold=30)
    scene(name)


pose("thinking", "thinking", heard="put chrome on the left and spotify on the right")
pose("working", "acting", text="Sliding those over.", heard="put chrome on the left and spotify on the right", steps=["Google Chrome → left"])
pose("typing", "acting", text="Ooh, a beach packing list. On it!", heard="open notepad and write a packing list for the beach",
     steps=["Opened Notepad"], typing=True)
pose("done", "done", text="Sliding those over.", heard="put chrome on the left and spotify on the right",
     steps=["Google Chrome → left", "Spotify → right"])
pose("answer", "say", text="Two thirds of 315 is 210. Easy one!", heard="what's two thirds of 315", feel="happy")
ctl._set_phase("hidden")
ctl._bubble("", "")
pump(seconds=0.4)

os.environ["CLAUDEHANDS_TEST_SELECTION"] = "hey can u send me the file asap thx"
run_and_wait("make this professional")
h = last()
check("selection: read, sent back to Claude, rewritten", h.get("steps", [])[:1] == ["Read your selection"] and any(s.startswith("Typed") for s in h.get("steps", [])), str(h))
os.environ.pop("CLAUDEHANDS_TEST_SELECTION")
run_and_wait("make this professional")
h = last()
check("selection: nothing selected -> said so", "Nothing was selected" in h.get("said", ""), str(h))

veils = []
ctl.overlayVeil.connect(lambda hide: veils.append(hide))
spots_before = overlay.property("spotCount")
run_and_wait("click the blue button")
check("look: the overlay steps aside for the screenshot, then comes back", veils == [True, False], str(veils))
h = last()
check("look + click: screenshot, then a click, with a glow", h.get("steps") == ["Looked at the screen", "Clicked"]
      and (overlay.property("spotCount") or 0) > (spots_before or 0), f"{h} spots {overlay.property('spotCount')}")

run_and_wait("fail please")
h = last()
check("error: shown and recorded", h.get("error") == "fake failure" and ctl.phase in ("error", "hidden"), str(h))
check("error: he says so in his bubble, looking sorry", ctl.bubbleText == "fake failure" and ctl.mood == "sorry", f"{ctl.bubbleText} {ctl.mood}")
scene("error")

ctl.run("slow essay please")
pump(lambda: ctl.phase == "acting", 5)
pump(seconds=0.6)
ctl.cancel()
pump(seconds=0.2)
h = last()
check("cancel: mid-typing stops and is recorded", h.get("cancelled") is True and ctl.message == "Stopped", str(h))
check("cancel: Claude is replaced and ready again", pump(lambda: ctl.status.get("claude") == "ready", 8))
run_and_wait("write a note to Sam")
check("cancel: the next command works", last().get("route") == "claude" and not last().get("cancelled") and last().get("steps"), str(last()))

n = len(ctl._history)
ctl.run("Never mind.")
pump(seconds=0.3)
check("cancel words: nothing run", len(ctl._history) == n and ctl.message == "Stopped")
ctl.run("   ")
pump(seconds=0.1)
check("empty: he didn't catch that, looks confused", ctl.phase == "error" and ctl.mood == "confused" and ctl.bubbleText == ctl.message)

big = "summarise this " + ("lorem ipsum " * 450)
run_and_wait(big)
check("huge input: handled", last().get("text", "").startswith("summarise") and last().get("said"), str(last())[:160])

n = len(ctl._history)
for cmd in ["write a note", "maximize this", "what time is it", "write another", "snap left"]:
    ctl.run(cmd)
    pump(seconds=0.05)
pump(lambda: len(ctl._history) >= n + 5, 10)
pump(lambda: ctl.phase in ("done", "say", "hidden"), 6)
recent = ctl._history[n:]
check("rapid fire: 5 commands queue and all finish, in order, none dropped",
      [h["text"] for h in recent] == ["write a note", "maximize this", "what time is it", "write another", "snap left"]
      and not any(h.get("cancelled") for h in recent) and ctl.phase in ("done", "say", "hidden"),
      f"{[(h['text'], h.get('cancelled')) for h in recent]} phase {ctl.phase}")
ctl.run("slow essay")
ctl.run("maximize this")
pump(lambda: ctl.phase == "acting", 5)
ctl.cancel()
pump(seconds=0.4)
check("cancel: also drops what was queued behind it", not ctl.queued and ctl._history[-1].get("cancelled") and ctl._history[-1]["text"] == "slow essay")
pump(lambda: ctl.status.get("claude") == "ready", 8)
n = len(ctl._history)
ctl.run("undo")
pump(lambda: len(ctl._history) > n, 3)
check("undo: reported as a step of its own command", ctl._history[-1].get("steps") in (["Put the windows back"], ["Pressed Ctrl+Z"]), str(ctl._history[-1]))

# ---- speech paths, driven by the events the worker sends
calls = []
ctl.speech.state = "ready"
ctl.speech.begin = lambda: calls.append("begin") or True
ctl.speech.end = lambda rid: calls.append(("end", rid)) or True
ctl.speech.cancel = lambda: calls.append("cancel")
ctl._begin_listening()
for lv in (0.1, 0.5, 0.9, 0.4, 0.7):
    ctl.speech.q.put({"level": lv})
    pump(seconds=0.05)
ctl.speech.q.put({"partial": "open note"})
pump(seconds=0.25)
check("listening: level and partial words shown", ctl.phase == "listening" and ctl.heard == "open note" and ctl.level > 0)
check("him: listening face, your words in a dark bubble", ctl.mood == "listening" and ctl.bubbleKind == "you" and ctl.bubbleText == "open note")
scene("listening")
ctl._end_listening()
check("listening: let go -> thinking, worker asked to finish", ctl.phase == "thinking" and calls and calls[-1][0] == "end")
n = len(ctl._history)
ctl.speech.q.put({"final": "Maximize this.", "id": ctl.awaiting_final, "secs": 0.3})
pump(lambda: len(ctl._history) > n, 3)
check("listening: final words run as a command", last().get("text") == "Maximize this." and last().get("source") == "voice")
ctl._begin_listening()
ctl._end_listening()
ctl.speech.q.put({"final": "", "id": ctl.awaiting_final})
pump(seconds=0.1)
check("listening: silence -> he didn't catch it, confused", ctl.phase == "error" and ctl.mood == "confused" and ctl.bubbleText == ctl.message)
ctl.speech.q.put({"final": "open spotify", "id": 99999})
pump(seconds=0.1)
check("listening: a stale result is ignored", last().get("text") == "Maximize this.")
ctl.speech.q.put({"wake": "armed"})
pump(seconds=0.1)
check("wake word: armed state", ctl.phase == "armed")
scene("armed")
n = len(ctl._history)
ctl.speech.q.put({"wake_cmd": "maximize this", "heard": "Claude, maximize this"})
pump(lambda: len(ctl._history) > n, 3)
check("wake word: command runs", last().get("source") == "wake")
ctl.speech.state = "loading"
ctl._begin_listening()
check("speech not ready: says to type instead", ctl.phase == "error" and "type" in ctl.message.lower())
ctl.speech.state = "off"

# ---- the typing box
ctl.openCommandBox()
pump(lambda: box.isVisible(), 2)
inp = child(box, "commandInput")
check("typing box: opens", box.isVisible() and inp is not None)
inp.setProperty("text", "maximize this")
n = len(ctl._history)
QMetaObject.invokeMethod(box, "submit")
pump(lambda: len(ctl._history) > n, 3)
check("typing box: Enter runs it and closes", not box.isVisible() and last().get("text") == "maximize this" and last().get("source") == "typed")
ctl.openCommandBox()
pump(lambda: box.isVisible(), 2)
pump(seconds=0.35)
scene("typing-box")
QMetaObject.invokeMethod(box, "dismiss")
pump(seconds=0.1)
check("typing box: Esc closes without running", not box.isVisible() and len(ctl._history) == n + 1)

# ---- new reach: commands (with the guard), any file, the clipboard
run_and_wait("how much battery do I have")
h = last()
check("run: a command's output goes back to Claude, who answers", h.get("steps") == ["Checked"] and "42%" in (h.get("said") or ""), str(h))
run_and_wait("wipe my temp folder")
h = last()
check("run: deleting by command is refused", h.get("steps") == ["Won't run that one"] and "can't" in (h.get("said") or ""), str(h))
run_and_wait("open the readme")
check("open_path: any file by its path", last().get("steps", [""])[0].startswith("Opened fakeclaude"), str(last()))
from app.actions import RUN_BLOCKED  # noqa: E402
check("run guard: reading is allowed, deleting/downloading/shutdown/elevating refused",
      not RUN_BLOCKED.search("Get-PSDrive C") and not RUN_BLOCKED.search("Start-Process notepad")
      and all(RUN_BLOCKED.search(c) for c in ("rm x", "Remove-Item a", "iwr http://x", "shutdown /s", "Start-Process cmd -Verb RunAs", "echo a > b")))
from app import apps as apps_mod  # noqa: E402
check("links: web, mailto and app links open; file and script links never",
      all(apps_mod.open_url(u) for u in ("https://x.com", "mailto:a@b.c", "ms-settings:bluetooth", "spotify:search:lofi"))
      and not any(apps_mod.open_url(u) for u in ("file:///C:/Windows", "javascript:alert(1)", "C:/x.exe", "vbscript:x")))

# ---- note-taker mode
import zipfile  # noqa: E402
os.environ["CLAUDEHANDS_TEST_NO_LAUNCH"] = "1"
ctl.settings["notes_folder"] = os.path.join(HOME, "notes")
check("notes: fast path understands the phrases",
      fp.parse("Switch to note-taker mode.", WINS) == [{"do": "notes", "what": "start"}]
      and fp.parse("give me the notes", WINS) == [{"do": "notes", "what": "make"}]
      and fp.parse("stop taking notes", WINS) == [{"do": "notes", "what": "stop"}])
ctl.speech.state = "ready"
sent_notes = []
ctl.speech.set_notes = lambda on: sent_notes.append(on)
wait_idle()
run_and_wait("take notes")
check("notes: on, speech told", ctl.notes_on and sent_notes == [True]
      and "taking notes" in ctl.bubbleText.lower(), f"{ctl.notes_on} {sent_notes} {ctl.mood} {ctl.bubbleText}")
pump(lambda: ctl.phase == "hidden", 12)
check("notes: still the note-taker face when idle", ctl.mood == "notes", ctl.mood)
scene("notes")
reacts.clear() if "reacts" in dir() else None
for line in ("Okay so the launch is Friday.", "Sam will send the deck tonight.", "We still need a name for the app."):
    ctl.speech.q.put({"note": line, "at": time.time()})
    pump(seconds=0.05)
pump(lambda: len(ctl.notes) == 3, 2)
check("notes: lines collected and saved as they come", len(ctl.notes) == 3 and os.path.exists(ctl.notes_txt)
      and open(ctl.notes_txt, encoding="utf-8").read().count("\n") == 3,
      f"{len(ctl.notes)} notes, file {os.path.exists(ctl.notes_txt or 'x')}, "
      f"{open(ctl.notes_txt, encoding='utf-8').read().count(chr(10)) if os.path.exists(ctl.notes_txt or 'x') else '-'} lines, on {ctl.notes_on}")
scene("notes-writing")
n = len(ctl._history)
ctl.run("give me the notes")
pump(lambda: len(ctl._history) >= n + 2, 10)
wait_idle()
h = ctl._history[-1]
doc = ctl.executor.last_doc
check("notes: 'give me the notes' asks Claude and makes a Word doc", h.get("text") == "make the notes"
      and h.get("steps") == ['Made "Project sync"'] and doc.endswith(".docx") and os.path.exists(doc), f"{h} {doc}")
with zipfile.ZipFile(doc) as z:
    xml = z.read("word/document.xml").decode("utf-8")
check("notes: the doc has the notes, bold, bullets and the full transcript",
      "Project sync" in xml and "Launch on " in xml and "<w:b/>" in xml and "Full transcript" in xml
      and "We still need a name for the app." in xml and "\u2022 Sam sends the deck" in xml)
check("notes: note-taker off afterwards", not ctl.notes_on and sent_notes[-1] is False)
ctl.notes = []
wait_idle()
run_and_wait("give me the notes")
wait_idle()
check("notes: with no notes he says to start first", "take notes" in ctl.bubbleText.lower(), ctl.bubbleText)
ctl.speech.state = "off"

# ---- hiding and quitting by voice
quits = []
ctl.quitRequested.connect(lambda: quits.append(1))
wait_idle()
run_and_wait("close yourself")
check("voice: 'close yourself' says bye", ctl.bubbleText.startswith("Okay, out of your way"), ctl.bubbleText)
pump(lambda: not buddy.isVisible(), 4)
check("voice: then he hides", not buddy.isVisible() and ctl.hidden_by_voice)
ctl.speech.state = "ready"
ctl._begin_listening()
pump(seconds=0.2)
check("voice: holding the talk key brings him back", buddy.isVisible() and not ctl.hidden_by_voice)
ctl.speech.state = "off"
ctl.cancel(quiet=True)
ctl._set_phase("hidden")
pump(seconds=0.2)
ctl._self_action("quit")
pump(lambda: quits, 3)
check("voice: 'quit' closes the program", quits == [1])

# ---- his reactions
reacts, emotes = [], []
ctl.react.connect(lambda n: reacts.append(n))
ctl.emoteNow.connect(lambda n: emotes.append(n))
ctl.speech.state = "ready"
ctl._begin_listening()
for words in ("thanks", "thanks so", "thanks so much buddy"):
    ctl.speech.q.put({"partial": words})
    pump(seconds=0.08)
check("words: a nod for each new word", reacts.count("nod") >= 2, str(reacts))
check("words: thanks -> a heart over his head", "heart" in emotes, str(emotes))
ctl.speech.state = "off"
ctl.cancel(quiet=True)
ctl._set_phase("hidden")
pump(seconds=0.1)
run_and_wait("thanks buddy")
check("feelings: Claude's 'love' shows on his face", ctl.mood in ("love", "idle") and "love" in moods_seen, f"{ctl.mood} {moods_seen}")
scene("love")
reacts.clear()
ctl.greet()
pump(seconds=0.1)
check("greeting: waves and says hi in his bubble", "wave" in reacts and ctl.bubbleKind == "claude" and "Right Alt" in ctl.bubbleText, ctl.bubbleText)
scene("greeting")
ctl._set_phase("hidden")
pump(seconds=0.4)
ctl.feel_until = 0
ctl.last_activity = time.time() - 11 * 60
pump(seconds=0.2)
check("idle: dozes off after ten quiet minutes", ctl.mood == "sleepy", ctl.mood)
scene("sleepy")
ctl.last_activity = time.time()
pump(seconds=0.1)
check("idle: awake again", ctl.mood == "idle", ctl.mood)
ctl.set_look(1.0, -0.2, 0.3)
pump(seconds=0.05)
check("eyes: he looks where he is working", ctl.look[0] == 1.0)
pump(seconds=0.4)
check("eyes: then looks back", ctl.look == [0.0, 0.0], str(ctl.look))

# ---- clicking him, moving him, his size, hiding when idle
ctl.clickedBuddy()
pump(lambda: box.isVisible(), 2)
check("click him: a typing bubble opens beside him", box.isVisible())
QMetaObject.invokeMethod(box, "dismiss")
pump(seconds=0.1)
from PySide6.QtCore import QPoint  # noqa: E402
buddy.setPosition(QPoint(ag.x() + 200, ag.y() + 300))
pump(seconds=0.8)
pos = json.load(open(os.path.join(HOME, "settings.json"))).get("buddy_pos") or {}
check("drag him: where he stands is remembered", 0.0 <= pos.get("fx", -1) < 0.5 and pos.get("fy", -1) >= 0, str(pos))
ctl.greet()
pump(lambda: bubble.isVisible(), 2)
check("left side: his bubble opens to his right", bubble.property("side") == "right" and bubble.x() > buddy.x())
scene("left-side")
w0 = buddy.width()
ctl.setSetting("buddy_size", "l")
pump(seconds=0.3)
check("size: Large makes him bigger", buddy.width() > w0, f"{w0} -> {buddy.width()}")
ctl.setSetting("buddy_size", "m")
ctl.setSetting("hide_idle", True)
ctl._set_phase("hidden")
pump(lambda: not buddy.isVisible(), 3)
check("hide until I talk: gone when idle", not buddy.isVisible())
ctl.speech.state = "ready"
ctl._begin_listening()
pump(seconds=0.1)
check("hide until I talk: back when you talk", buddy.isVisible())
ctl.speech.state = "off"
ctl.cancel(quiet=True)
ctl._set_phase("hidden")
ctl.setSetting("hide_idle", False)
pump(seconds=0.4)
check("hide until I talk: off again, he stays", buddy.isVisible())

# ---- remember, the timer, watch mode, and "keep going"
import app.brain as B  # noqa: E402
sent = []
_orig_send = B.ClaudeProc.send


def _spy(self, content):
    sent.append(content)
    return _orig_send(self, content)


B.ClaudeProc.send = _spy


def sent_text():
    return "\n".join(c.get("text", "") for m in sent for c in m if isinstance(c, dict))


check("fast path: modes and memory work with no internet",
      fp.parse("Set a timer for 25 minutes.", []) == [{"do": "timer", "what": "start", "seconds": 1500}]
      and fp.parse("an hour timer", [])[0]["seconds"] == 3600 and fp.parse("pomodoro", [])[0]["seconds"] == 1500
      and fp.parse("how much time is left?", [])[0]["what"] == "status"
      and fp.parse("Can you switch to commenting mode?", []) == [{"do": "watch", "what": "start"}]
      and fp.parse("watch me code", [])[0].get("focus") == "my code"
      and fp.parse("Remember that my gate is B12.", []) == [{"do": "remember", "text": "my gate is B12"}]
      and fp.parse("remember what I said", []) is None and fp.parse("forget that", []) is None)

run_and_wait("Remember that my gate is B12.")
check("remember: instant, kept on disk, she says so", last().get("route") == "instant"
      and "B12" in open(os.path.join(HOME, "memory.json"), encoding="utf-8").read() and "remember" in last().get("said", "").lower(), str(last()))
run_and_wait("please memorize my locker is 214")
check("remember: from Claude's own action too", any("locker is 214" in t for t in ctl.memory.texts()), str(ctl.memory.texts()))
run_and_wait("remember my password is hunter2")
check("remember: never a password", not any("hunter2" in t for t in ctl.memory.texts()) and "password manager" in last().get("said", ""), str(last()))
run_and_wait("what do you remember")
check("remember: read back", "B12" in last().get("said", "") and "locker" in last().get("said", ""), str(last()))
sent.clear()
run_and_wait("write a note to Sam")
check("remember: Claude sees it with every command", "REMEMBERED" in sent_text() and "- My gate is B12" in sent_text())
run_and_wait("forget my gate")
check("forget: taken out, and kept aside (never deleted)", not any("B12" in t for t in ctl.memory.texts())
      and "B12" in open(os.path.join(HOME, "memory-forgotten.jsonl"), encoding="utf-8").read(), str(ctl.memory.texts()))
check("remember: the settings window lists it", len(ctl.memoryList) == len(ctl.memory.texts()) == 1)

# the timer: silent, held up, waves when it ends, a click puts her back
ctl.run("set a timer for 25 minutes", "voice")
pump(lambda: last().get("text") == "set a timer for 25 minutes", 3)
pump(seconds=0.2)
check("timer: silent (no bubble), held up, 25 minutes", 1490 < ctl.timer_end - time.time() <= 1500 and ctl.timer_total == 1500
      and ctl.bubbleKind == "" and ctl.mood == "timer", f"{ctl.bubbleKind!r} {ctl.mood}")
scene("timer")
run_and_wait("how much time is left")
check("timer: how long is left", "25 minutes left" in last().get("said", ""), str(last()))
run_and_wait("set a timer for 2 hours")
check("timer: up to an hour, and she says so", ctl.timer_total == 3600 and "up to an hour" in last().get("said", ""), str(last()))
ctl.startTimer(5)
check("timer: the menu's 5 minutes", ctl.timer_total == 300 and json.load(open(os.path.join(HOME, "state.json")))["timer"]["total"] == 300)
ctl.setSetting("hide_idle", True)
ctl._set_phase("hidden")
ctl.timer_end = time.time() + 0.3
pump(lambda: ctl.timer_done, 3)
pump(seconds=0.8)
check("timer: time's up -> she waves (stays on screen even when set to hide)", ctl.timer_done and ctl.mood == "alarm" and buddy.isVisible(), ctl.mood)
scene("timer-alarm")
ctl.clickedBuddy()
pump(seconds=0.2)
check("timer: a click puts her back to normal", not ctl.timer_done and ctl.mood != "alarm" and not box.isVisible()
      and "timer" not in json.load(open(os.path.join(HOME, "state.json"))))
ctl.setSetting("hide_idle", False)

# watch mode: silent; a "!" when she spots something; a click shows it
os.environ["CLAUDEHANDS_TEST_WATCH_TITLE"] = "main.py - Visual Studio Code"
ctl.run("watch me")
pump(lambda: ctl.watch_on, 3)
check("watch: on; the first time only, she says how it works", ctl.watch_on and ctl.settings.get("watch_told") and "!" in ctl.bubbleText, ctl.bubbleText)
pump(lambda: ctl.watcher.checks_sent >= 1, 6)
check("watch: looked once, found nothing, said nothing", ctl.watcher.checks_sent >= 1 and ctl.watchUnread == 0, str(ctl.watcher.checks_sent))
ctl._watch_cmd(None, "start", "test comment")
pump(lambda: ctl.watchUnread == 1, 6)
ctl._set_phase("hidden")
pump(seconds=0.3)
check("watch: spotted something -> a ! over the head, no pop-up", ctl.watchUnread == 1 and "colon" not in ctl.bubbleText
      and ctl.mood == "watching", f"{ctl.watchUnread} {ctl.bubbleText!r} {ctl.mood}")
scene("watch-spotted")
ctl.clickedBuddy()
pump(seconds=0.2)
check("watch: click -> she shows what she spotted", "colon" in ctl.bubbleText and ctl.watchUnread == 0 and not box.isVisible(), ctl.bubbleText)
scene("watch-told")
sent.clear()
run_and_wait("write a note to Sam")
check("watch: Claude knows the mode and what was spotted", "YOU: watch mode is on" in sent_text() and "WATCH COMMENTS" in sent_text())
run_and_wait("what did you notice")
check("watch: \"what did you notice\" reads it back", "colon" in last().get("said", ""), str(last()))
check("watch: comments are kept in watch.jsonl", "colon" in open(os.path.join(HOME, "watch.jsonl"), encoding="utf-8").read())
run_and_wait("stop watching")
pump(lambda: ctl.watcher._thread is None or not ctl.watcher._thread.is_alive(), 8)
check("watch: off, and the watcher stops", not ctl.watch_on and not ctl.watcher.on and not ctl.watcher._thread.is_alive())

# continuity: a long task, "keep going", and a fresh conversation that knows what happened
sent.clear()
run_and_wait("loop around the page", seconds=25)
h = last()
check("continue: a long task gets 12 rounds (was 4) and stops without an error", h.get("cut_off") and not h.get("error")
      and sent_text().count("SCREENSHOT") == 11 and "keep going" in ctl.bubbleText.lower(), f"{h} {sent_text().count('SCREENSHOT')}")
check("continue: the unfinished task is saved", (ctl.open_task or {}).get("text") == "loop around the page"
      and json.load(open(os.path.join(HOME, "state.json")))["open_task"]["text"] == "loop around the page")
sent.clear()
run_and_wait("ok keep going", seconds=25)
check("continue: \"keep going\" picks up the same task", 'pick up "loop around the page"' in sent_text()
      and 'SAME INSTRUCTION (continue it): "loop around the page"' in sent_text() and last().get("task") == "loop around the page", sent_text()[:300])
ctl.setSetting("model", "fast")
pump(lambda: ctl.status.get("claude") == "ready", 8)
sent.clear()
run_and_wait("write a note to Sam")
first = next((m for m in sent if m and m[0].get("text") != "ping"), [{}])
check("continue: a fresh conversation is told what happened, and what is unfinished",
      first[0].get("text", "").startswith("EARLIER") and "UNFINISHED TASK" in first[0].get("text", "")
      and "loop around the page" in first[0].get("text", ""), str(first)[:300])
sent.clear()
run_and_wait("write a note to Sam")
check("continue: only the first command of a conversation carries it", "EARLIER" not in sent_text())
ctl.setSetting("model", "smart")
pump(lambda: ctl.status.get("claude") == "ready", 8)
ctl.last_activity = time.time()
ctl._set_phase("hidden")

# ---- a character made from your own pictures, shown instead of him
from PIL import Image as PImage  # noqa: E402
from app import characters as CH  # noqa: E402
cdir = os.path.join(HOME, "characters", "test-girl")
os.makedirs(cdir, exist_ok=True)


def cells_png(name, boxes):
    im = PImage.new("RGBA", (30, 30), (0, 0, 0, 0))
    for (x0, y0, x1, y1, col) in boxes:
        for x in range(x0, x1):
            for y in range(y0, y1):
                im.putpixel((x, y), col)
    im.save(os.path.join(cdir, name))


cells_png("head.png", [(8, 3, 23, 21, (250, 210, 150, 255)), (11, 14, 13, 16, (40, 20, 50, 255)), (17, 14, 19, 16, (40, 20, 50, 255))])
cells_png("torso.png", [(9, 21, 22, 27, (240, 240, 245, 255))])
cells_png("hand.png", [(1, 17, 7, 29, (255, 215, 205, 255))])
c_eyes = {k: f"eyes_{k}.png" for k in ("closed", "happy", "half", "wink")}
c_mouths = {k: f"mouth_{k}.png" for k in ("smile", "flat", "mid", "open", "o", "frown", "wavy", "grin")}
for f in list(c_eyes.values()) + list(c_mouths.values()):
    cells_png(f, [(12, 17, 16, 18, (140, 30, 60, 255))])
PImage.new("RGBA", (64, 64), (190, 160, 240, 255)).save(os.path.join(cdir, "icon.png"))
json.dump({"name": "Test girl", "cells": [30, 30], "shown_rows": 27, "cell_per_size": 21,
           "layers": {"head": "head.png", "torso": "torso.png", "hand": "hand.png"}, "eyes": c_eyes, "mouths": c_mouths,
           "hand_top_row": 17, "glasses": [[8.5, 12.5, 5, 4], [15.5, 13.5, 5, 4]], "glasses_bridge": [13.5, 14, 2],
           "glasses_arms": [[7.6, 13.6, 0.9]], "paper": [10, 21, 9, 6], "pen": [18, 21], "keyboard": [5, 24, 20, 3],
           "emote": [21, 1], "icon": "icon.png", "colors": {"skin": "#FFD7CD", "line": "#2A1F28"}},
          open(os.path.join(cdir, "character.json"), "w"))
bad = os.path.join(HOME, "characters", "broken")
os.makedirs(bad, exist_ok=True)
json.dump({"name": "Broken", "cells": [30, 30], "layers": {"head": "nope.png"}}, open(os.path.join(bad, "character.json"), "w"))
ctl._load_character()
check("character: found, a broken one left out, odd names refused",
      [o["value"] for o in ctl.characterList] == ["", "test-girl"] and CH.load("broken") is None
      and CH.load("../test-girl") is None and CH.load("test-girl/..") is None, str(ctl.characterList))
mascot = child(buddy, "mascot")
w_him = mascot.property("width")
ctl.setSetting("character", "test-girl")
pump(seconds=0.6)
check("character: she replaces him on screen (window follows her size)",
      mascot.property("isChar") and mascot.property("width") != w_him and buddy.width() == round(mascot.property("width"))
      and json.loads(ctl.characterJson)["dir"].startswith("file:///"), f"{w_him} {mascot.property('width')} {buddy.width()}")
pose("char-listening", "listening", heard="open spotify")
pose("char-typing", "acting", text="On it!", heard="write a list", steps=["Opened Notepad"], typing=True)
pose("char-answer", "say", text="Two thirds of 315 is 210. Easy one!", heard="what's two thirds of 315", feel="happy")
for feel in ("excited", "love", "laughing", "sorry", "curious", "thinking"):
    ctl._set_feel(feel, 5)
    pump(seconds=0.25)
ctl._feel, ctl.feel_until = "", 0
for name in ("hop", "bighop", "nod", "wave", "shake", "perk", "blink", "scribble"):
    ctl.react.emit(name)
    pump(seconds=0.15)
for em in ("heart", "zzz", "question"):
    ctl.emoteNow.emit(em)
    pump(seconds=0.1)
ctl.notes_on = True
ctl._set_phase("hidden")
pump(seconds=0.4)
scene("char-notes")
ctl.notes_on = False
ctl._timer_start(25 * 60)
ctl._set_phase("hidden")
pump(seconds=0.5)
scene("char-timer")
ctl.timer_end = time.time() + 42
ctl.changed.emit()
pump(seconds=1.3)
scene("char-timer-last-minute")
ctl._timer_ring()
pump(seconds=0.5)
scene("char-alarm")
ctl._timer_dismiss(quiet=True)
ctl._timer_stop()
ctl.watch_on = True
ctl.changed.emit()
pump(seconds=1.0)
scene("char-watching")
ctl.watch_comments = [{"text": "x", "read": False, "t": time.time(), "at": "10:00"}]
ctl.changed.emit()
pump(seconds=0.5)
scene("char-watch-spotted")
ctl.watch_on = False
ctl.watch_comments = []
ctl.last_activity = 0
ctl.changed.emit()
pump(seconds=0.4)
check("character: every mood, reaction and emote, no QML warnings", not warnings and ctl.mood == "sleepy", "; ".join(warnings[:3]))
ctl.last_activity = time.time()
ctl.setSetting("character", "broken")
pump(seconds=0.3)
check("character: a broken one falls back to him", not mascot.property("isChar") and mascot.property("width") == w_him)
ctl.setSetting("character", "")
pump(seconds=0.3)
check("character: back to him, same size as before", not mascot.property("isChar") and mascot.property("width") == w_him and not warnings)

# ---- settings and history survive a restart
ctl.setSetting("model", "fast")
ctl.setSetting("wake", True)
ctl.setSetting("talk_key", "rctrl")
ctl.setSetting("not_a_setting", 5)
saved = json.load(open(os.path.join(HOME, "settings.json")))
check("settings: saved", saved.get("model") == "fast" and saved.get("wake") is True and saved.get("talk_key") == "rctrl" and "not_a_setting" not in saved)
check("settings: model switch restarts Claude warm", pump(lambda: ctl.status.get("claude") == "ready", 8) and ctl.brain.model == "fast")
from app.controller import Controller  # noqa: E402
c2 = Controller(test_mode=True)
check("restart: settings and history come back", c2.settings["model"] == "fast" and len(c2._history) == len(ctl._history))
c2.shutdown()
tx = os.path.join(HOME, "transcript.txt")
with open(tx, "w", encoding="utf-8") as f:
    f.write("[10:00:01] hello there\n[10:00:05] the second line\n")
ctl.state.set("notes", {"on": True, "txt": tx, "started": time.time() - 120, "made": False})
ctl.state.set("timer", {"end": time.time() + 600, "total": 900})
c3 = Controller(test_mode=True)
check("restart (a crash): the timer, the unfinished task, notes (still on) and memory come back",
      c3.timer_end > time.time() + 590 and c3.timer_total == 900 and (c3.open_task or {}).get("text") == "loop around the page"
      and [t for _, t in c3.notes] == ["hello there", "the second line"] and c3._resume_notes
      and any("locker" in t for t in c3.memory.texts()) and "UNFINISHED TASK" in c3._carry,
      f"{c3.timer_end} {c3.open_task} {c3.notes} {c3._resume_notes}")
c3.timer.stop()
c3.shutdown()
ctl.state.set("notes", None)
ctl.state.set("timer", None)
ctl.setSetting("talk_key", "ralt")
ctl.setSetting("wake", False)

# ---- the home window at his laptop's size and at the minimum
M.hide_for_tests(home)
home.setVisible(True)
for (ww, hh) in ((1280, 752), (820, 560)):  # the settings window
    home.resize(ww, hh)
    pump(seconds=0.4)
    grab(home, f"home-{ww}x{hh}")
lst = child(home, "historyList")
check("home: recent list shows every command (newest first)", lst is not None and lst.property("count") == min(60, len(ctl._history))
      and ctl.history[0]["text"] == ctl._history[-1]["text"])
check("home: no QML warnings after everything", not warnings, "; ".join(warnings[:3]))

M._teardown(ctl, engine)
passed = sum(1 for _, ok in results if ok)
print(f"\n{passed}/{len(results)} passed. Pictures: {SHOTS}")
sys.exit(0 if passed == len(results) else 1)
