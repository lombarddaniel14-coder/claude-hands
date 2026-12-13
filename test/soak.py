"""Soak test: hammer a hidden copy of the app with the busiest paths (screenshots and glows, the bubble,
note-taker, instant commands, Claude process recycling every few turns) for a while, with Python's
fault handler writing every thread's stack to a file if it crashes.

    python test/soak.py [minutes] [crash log path]
"""
import faulthandler
import json
import os
import random
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 3
crash = sys.argv[2] if len(sys.argv) > 2 else os.path.join(tempfile.gettempdir(), "claudehands-soak-crash.log")
fh = open(crash, "w")
faulthandler.enable(file=fh, all_threads=True)

HOME = tempfile.mkdtemp(prefix="claudehands-soak-")
os.environ.update({
    "CLAUDEHANDS_TEST": "1", "CLAUDEHANDS_HOME": HOME, "CLAUDEHANDS_FAKE_CLAUDE": "1", "CLAUDEHANDS_DRY_RUN": "1",
    "CLAUDEHANDS_NO_SPEECH": "1", "CLAUDEHANDS_TEST_NO_LAUNCH": "1", "QT_D3D_NO_VBLANK_THREAD": "1",
    "CLAUDEHANDS_FAKE_DELAY": "0.01",
    "CLAUDEHANDS_TEST_APPS": json.dumps([{"Name": n, "AppID": n.lower()} for n in ["Notepad", "Spotify", "Calculator"]]),
})
from app import brain as B  # noqa: E402
B.RECYCLE_TURNS = 3                       # replace the Claude process constantly
from app import main as M  # noqa: E402

app, ctl, engine, wins, warnings = M.build(["soak"])
ctl.settings["notes_folder"] = os.path.join(HOME, "notes")


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.002)


pump(2)
ctl.speech.state = "ready"
ctl.speech.set_notes = lambda on: None
commands = ["click the blue button", "write a note to Sam", "maximize this", "snap left", "next song",
            "how much battery do I have", "make this professional", "what time is it", "take notes",
            "give me the notes", "close yourself", "come back", "thanks buddy", "fail please"]
end = time.time() + minutes * 60
n = 0
while time.time() < end:
    c = random.choice(commands)
    if c == "give me the notes":
        for i in range(random.randint(0, 4)):
            ctl.speech.q.put({"note": f"line {i} about the launch on Friday", "at": time.time()})
    if random.random() < 0.3:
        ctl.speech.q.put({"partial": "open note"})
        ctl.speech.q.put({"level": random.random()})
    ctl.run(c, random.choice(["typed", "voice", "wake"]))
    n += 1
    pump(random.uniform(0.02, 0.6))
    if n % 25 == 0:
        print(f"{n} commands, {len(ctl._history)} done, phase {ctl.phase}", flush=True)
pump(3)
print(f"SOAK OK: {n} commands in {minutes} min, no crash; warnings: {warnings[:3]}")
