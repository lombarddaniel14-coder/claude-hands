"""The speech worker on real spoken clips (Windows' voice, no microphone): transcription speed and
accuracy, and the wake word (inline, two-part, and ignoring speech without it).

    python test/test_speech.py <clips folder>
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import queue

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("CLAUDEHANDS_HOME", tempfile.mkdtemp(prefix="claudehands-speech-"))
from app import paths  # noqa: E402

clips = sys.argv[1]
env = dict(os.environ)
p = subprocess.Popen([paths.speech_python(), "-u", os.path.join(ROOT, "asr", "asr_worker.py")],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                     creationflags=0x08000000, text=True, encoding="utf-8", bufsize=1)
q: queue.Queue = queue.Queue()
threading.Thread(target=lambda: [q.put(json.loads(l)) for l in p.stdout if l.strip().startswith("{")], daemon=True).start()


def send(o):
    p.stdin.write(json.dumps(o) + "\n")
    p.stdin.flush()


def wait(pred, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        try:
            m = q.get(timeout=0.5)
        except queue.Empty:
            continue
        if pred(m):
            return m
    return None


t0 = time.time()
ready = wait(lambda m: "ready" in m or "error" in m, 120)
print("worker:", ready, f"({time.time() - t0:.1f}s)")
ok = 0
total = 0


def check(name, cond, detail=""):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("PASS " if cond else "FAIL ") + name + (f"  {detail}" if detail else ""))


for i, (clip, want) in enumerate([("open_spotify", "open spotify"), ("snap_two", "chrome on the left"),
                                   ("write_note", "projector")], 1):
    send({"cmd": "file", "path": os.path.join(clips, clip + ".wav"), "id": i})
    m = wait(lambda m: m.get("id") == i and "final" in m)
    check(f"transcribe {clip}", m and want in m["final"].lower(), f"{m and m['final']!r} in {m and m.get('secs')}s for {m and m.get('audio_s')}s of audio")

# a quiet copy of a clip: someone speaking from across the room
import array  # noqa: E402
import wave  # noqa: E402
with wave.open(os.path.join(clips, "wake_inline.wav"), "rb") as f:
    params, frames = f.getparams(), f.readframes(f.getnframes())
samples = array.array("h", frames)
quiet = array.array("h", (int(v * 0.12) for v in samples))
with wave.open(os.path.join(clips, "wake_quiet.wav"), "wb") as f:
    f.setparams(params)
    f.writeframes(quiet.tobytes())

for clip, expect in [("wake_inline", ("cmd", "open notepad")), ("wake_two_part", ("cmd", "maximize word")),
                     ("wake_pause", ("cmd", "write a hello")), ("hey_claude", ("cmd", "next song")),
                     ("wake_quiet", ("cmd", "open notepad")), ("no_wake", (None, None)), ("mention", (None, None))]:
    while not q.empty():
        q.get_nowait()
    send({"cmd": "wake", "on": False})
    send({"cmd": "wake_file", "path": os.path.join(clips, clip + ".wav")})
    seen = []
    end = time.time() + 14
    while time.time() < end:
        try:
            m = q.get(timeout=0.5)
        except queue.Empty:
            continue
        if "wake" in m or "wake_cmd" in m:
            seen.append(m)
            if "wake_cmd" in m:
                break
    cmds = [m["wake_cmd"].lower() for m in seen if "wake_cmd" in m]
    if expect[0] == "cmd":
        check(f"wake word: {clip}", cmds and expect[1] in cmds[0], f"{seen}")
    else:
        check(f"wake word ignores: {clip}", not cmds, f"{seen}")

# note-taker mode: ordinary talk becomes notes; a wake-word command is still a command, not a note
for clip, want in [("no_wake", "note"), ("mention", "note")]:
    while not q.empty():
        q.get_nowait()
    send({"cmd": "wake", "on": False})
    send({"cmd": "notes_file", "path": os.path.join(clips, clip + ".wav")})
    got = wait(lambda m: "note" in m or "wake_cmd" in m, 14)
    check(f"notes: {clip} becomes a note", got and "note" in got and len(got["note"].split()) >= 5, str(got))
send({"cmd": "quit"})
p.wait(timeout=10)
print(f"\n{ok}/{total} passed")
sys.exit(0 if ok == total else 1)
