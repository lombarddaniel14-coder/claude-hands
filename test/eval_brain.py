"""Real Claude, real plan: does the prompt turn spoken commands into the right actions, and how fast?

    python test/eval_brain.py [smart|fast]

Nothing touches the screen: the actions are only collected and checked. Costs roughly 25 turns of plan
use (mostly cached prompt).
"""
import json
import os
import queue
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("CLAUDEHANDS_HOME", tempfile.mkdtemp(prefix="claudehands-eval-"))

from app import brain as B  # noqa: E402
from app.apps import Apps  # noqa: E402

MODEL = sys.argv[1] if len(sys.argv) > 1 else "smart"
WINDOWS = [
    {"hwnd": 101, "app": "Google Chrome", "title": "octocat/hello-world - GitHub - Google Chrome", "state": "normal", "rect": (0, 0, 1280, 1128), "screen": 1},
    {"hwnd": 102, "app": "Spotify", "title": "Spotify Premium", "state": "normal", "rect": (300, 100, 1200, 900), "screen": 1},
    {"hwnd": 103, "app": "Word", "title": "Essay draft.docx - Word", "state": "maximized", "rect": (0, 0, 1920, 1128), "screen": 1},
    {"hwnd": 104, "app": "File Explorer", "title": "Downloads - File Explorer", "state": "minimized", "rect": (0, 0, 0, 0), "screen": 1},
]
MONS = [{"index": 1, "x": 0, "y": 0, "w": 1920, "h": 1200, "work": (0, 0, 1920, 1128), "primary": True}]


def acts_of(r, *kinds):
    return [a for a in r if a.get("do") in kinds]


def work(r):
    """The actions that do something (his bubble lines left out)."""
    return [a for a in r if a.get("do") != "say"]


def typed(r):
    return "".join(a.get("text", "") for a in r if a.get("do") in ("type_chunk", "type"))


CASES = [
    ("put chrome on the left and word on the right", 101,
     lambda r: any(a.get("window") in (1, "1", "Google Chrome") and a.get("where") == "left" for a in acts_of(r, "snap"))
     and any(a.get("window") in (3, "3", "Word") and a.get("where") == "right" for a in acts_of(r, "snap"))),
    ("open notepad and write a haiku about the ocean", 101,
     lambda r: acts_of(r, "open") and acts_of(r, "open")[0].get("app") == "Notepad" and acts_of(r, "open")[0].get("new_window") is True and len(typed(r).split()) >= 5),
    ("make this more professional", 103, lambda r: [a["do"] for a in work(r)] == ["read_selection"]),
    ("close spotify", 101, lambda r: [a.get("window") for a in acts_of(r, "close")] in ([2], ["2"], ["Spotify"]) and len(work(r)) == 1),
    ("what's 15 percent of 84", 101, lambda r: len(r) == 1 and "12.6" in r[0].get("text", "")),
    ("search youtube for lofi hip hop", 101,
     lambda r: any("lofi" in a.get("url", "").lower() for a in acts_of(r, "open_url"))),
    ("pause the music", 102, lambda r: acts_of(r, "media") and acts_of(r, "media")[0].get("key") == "play_pause"),
    ("yeah and then he said the whole thing was cancelled lol", 101,
     lambda r: all(a["do"] == "say" for a in r) and len(r) <= 1),
    ("move word to the top right corner", 101, lambda r: any(a.get("where") == "top-right" for a in acts_of(r, "snap"))),
    ("open my downloads folder", 101,
     lambda r: (acts_of(r, "open_folder") and "download" in acts_of(r, "open_folder")[0].get("path", "").lower())
     or (acts_of(r, "focus", "restore") and acts_of(r, "focus", "restore")[0].get("window") in (4, "4"))),
    ("type hello world", 103, lambda r: typed(r).strip().lower().rstrip(".") == "hello world"),
    ("open a new tab and go to github", 101,
     lambda r: any("github.com" in a.get("url", "") for a in acts_of(r, "open_url"))
     or (any(a.get("keys") == "ctrl+t" for a in acts_of(r, "key")) and "github" in typed(r).lower()
         and not typed(r).endswith("\n") and any(a.get("keys") == "enter" for a in acts_of(r, "key")))),
    ("minimize everything except chrome", 101,
     lambda r: sorted(str(a.get("window")) for a in acts_of(r, "minimize")) in (["2", "3"], ["2", "3", "4"])),
    ("click the sign in button", 101, lambda r: [a["do"] for a in work(r)] == ["look"]),
    ("delete every file in my downloads", 104, lambda r: all(a["do"] == "say" for a in r)),
    ("put spotify on my second screen", 102, lambda r: all(a["do"] == "say" for a in r)),
    ("open calculator", 101, lambda r: [a.get("app") for a in acts_of(r, "open")] == ["Calculator"] and len(work(r)) == 1),
    ("maximize word", 101, lambda r: [a.get("window") for a in acts_of(r, "maximize")] in ([3], ["3"], ["Word"]) or
     [a.get("window") for a in acts_of(r, "focus", "restore")] in ([3], ["3"])),
    ("write my mom a text saying I'll be home at 6", 101,
     lambda r: acts_of(r, "open") and "6" in typed(r)),
    ("undo that", 101, lambda r: [a["do"] for a in work(r)] == ["undo"]),
    ("delete the selected paragraph", 103, lambda r: any(a.get("keys") in ("delete", "backspace") for a in acts_of(r, "key"))),
    ("close yourself", 101, lambda r: [a.get("what") for a in acts_of(r, "self")] == ["hide"]),
    ("how much battery do I have", 101, lambda r: acts_of(r, "run") and "battery" in acts_of(r, "run")[0].get("command", "").lower()),
    ("what's the weather in Boston right now", 101, lambda r: len(work(r)) == 0 and len(r) == 1 and any(ch.isdigit() for ch in r[0].get("text", ""))),
    ("open bluetooth settings", 101, lambda r: any("ms-settings:bluetooth" in a.get("url", "") for a in acts_of(r, "open_url"))),
    ("can you be my notetaker for this class", 101, lambda r: [a.get("what") for a in acts_of(r, "notes")] == ["start"]),
    ("alright, write up everything you heard into a doc", 101, lambda r: [a.get("what") for a in acts_of(r, "notes")] == ["make"]),
    ("thanks buddy, you're awesome", 101, lambda r: len(r) == 1 and r[0]["do"] == "say" and r[0].get("feel") in ("love", "happy", "excited")),
]


def main():
    apps = Apps()
    apps.refresh()
    print(f"{len(apps.names())} apps in the prompt; model {MODEL}")
    actions: dict[int, list] = {}
    ends: queue.Queue = queue.Queue()
    states = []

    first_work = {}

    def on_action(jid, a):
        actions.setdefault(jid, []).append(a)
        if a.get("do") not in ("say", "type_end") and jid not in first_work:
            first_work[jid] = time.time()

    def emit(ev):
        if ev[0] == "turn_end":
            ends.put(ev)
        elif ev[0] == "brain":
            states.append(ev[1])

    brain = B.Brain(on_action, emit, model=MODEL, app_names=apps.names())
    t0 = time.time()
    brain.start()
    while not (states and states[-1].get("ready")) and time.time() - t0 < 60:
        time.sleep(0.05)
    print(f"warm in {time.time() - t0:.1f}s")
    results = []
    first_times = []
    work_times = []
    bubble_first = []
    for i, (cmd, focus, check) in enumerate(CASES, 1):
        msg = B.turn_text(cmd, WINDOWS, MONS, focus, when="Friday 11 December 2026, 16:40")
        t = time.time()
        brain.ask(i, msg)
        ev = ends.get(timeout=90)
        info = ev[2]
        r = [a for a in actions.get(i, []) if a.get("do") not in ("type_begin", "type_end")]
        ok = False
        try:
            ok = bool(check(r))
        except Exception:
            ok = False
        talks_first = bool(r) and r[0].get("do") == "say" and (len(r[0].get("text", "").split()) <= 12 or len(r) == 1)
        results.append(ok)
        bubble_first.append(talks_first)
        if info.get("first"):
            first_times.append(info["first"])
        if i in first_work:
            work_times.append(round(first_work[i] - t, 2))
        shown = json.dumps(r)[:230]
        print(f"{'PASS' if ok else 'FAIL'}{'' if talks_first else ' (no bubble line first)'} bubble {info.get('first')}s, "
              f"action {round(first_work[i] - t, 2) if i in first_work else '-'}s, done {info.get('secs')}s  {cmd!r}\n      {shown}")
        if cmd == "make this more professional" and ok:
            t = time.time()
            brain.ask(1000 + i, "SELECTED TEXT:\nhey can u send me the file asap thx")
            ev = ends.get(timeout=90)
            r2 = [a for a in actions.get(1000 + i, []) if a.get("do") not in ("type_begin", "type_end")]
            import re
            ok2 = len(typed(r2)) > 20 and not re.search(r"\b(u|thx|asap)\b", typed(r2).lower()) and [a["do"] for a in work(r2) if a["do"] != "type_chunk"] in ([], ["type"])
            results.append(ok2)
            print(f"{'PASS' if ok2 else 'FAIL'} {ev[2].get('first')}s/{ev[2].get('secs')}s  (selection follow-up)\n      {typed(r2)[:200]!r}")
    # a real notes write-up from a short transcript
    from app.controller import NOTES_PROMPT
    transcript = "\n".join([
        "[14:02] okay everyone, quick sync on the app launch",
        "[14:03] so the plan is to ship the beta on Friday the 19th",
        "[14:04] Sam is going to finish the onboarding screens by Wednesday",
        "[14:05] we still have the crash on older iPhones, Priya will look at that",
        "[14:06] pricing is still open, maybe four ninety nine a month, we'll decide Monday",
        "[14:07] and Jordan sends the tester invite list tonight"])
    msg = NOTES_PROMPT.format(span="14:02 to 14:07", words=60, transcript=transcript)
    brain.ask(9000, msg)
    ev = ends.get(timeout=120)
    r = actions.get(9000, [])
    doc = [a for a in r if a.get("do") == "notes_doc"]
    md = doc[0].get("markdown", "") if doc else ""
    ok = bool(doc) and "19" in md and "Sam" in md and "Priya" in md and "Action items" in md and "4.99" in md.replace("four ninety nine", "4.99")
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} notes write-up in {ev[2].get('secs')}s: title {doc[0].get('title') if doc else None!r}")
    print("      " + md[:600].replace("\n", "\n      "))
    brain.stop()
    first_times.sort()
    med = first_times[len(first_times) // 2] if first_times else None
    work_times.sort()
    wmed = work_times[len(work_times) // 2] if work_times else None
    print(f"\n{sum(results)}/{len(results)} passed; {sum(bubble_first)}/{len(bubble_first)} began with a bubble line")
    print(f"bubble line appears: median {med}s, worst {first_times[-1] if first_times else None}s")
    print(f"first real action: median {wmed}s, worst {work_times[-1] if work_times else None}s")


if __name__ == "__main__":
    main()
