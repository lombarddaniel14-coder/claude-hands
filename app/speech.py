"""Talks to the speech worker (asr\\asr_worker.py), which runs in its own Python environment
(requirements-speech.txt; the setting speech_python says which).

Everything the worker says lands in `self.q` as dicts; the window drains it on its own thread.
If the speech environment is missing, speech is simply off and typed commands still work.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time

from . import paths

NO_WINDOW = 0x08000000


class Speech:
    def __init__(self, settings: dict | None = None):
        self.settings = settings if settings is not None else {}
        self.q: queue.Queue = queue.Queue()
        self.proc = None
        self.state = "off"          # off | loading | ready | error
        self.note = ""
        self.engine = ""
        self.restarts = 0
        self._lock = threading.Lock()
        self.wake = (False, "claude")
        self.keep_open = 300

    def available(self) -> bool:
        return os.path.isfile(paths.speech_python(self.settings)) and os.path.isfile(paths.asr_script())

    def start(self):
        if os.environ.get("CLAUDEHANDS_NO_SPEECH"):
            self.state, self.note = "off", "Speech is off in test mode"
            self.q.put({"state": self.state})
            return
        if not self.available():
            self.state = "error"
            self.note = "Speech isn't set up on this computer (see README: Speech), so it's off. Typing still works."
            self.q.put({"state": self.state})
            return
        env = dict(os.environ)
        env["CLAUDEHANDS_HOME"] = paths.home()
        env["CLAUDEHANDS_SPEECH_MODELS"] = paths.speech_models(self.settings)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.pop("PYTHONHOME", None)
        env.pop("PYTHONPATH", None)
        try:
            self.proc = subprocess.Popen([paths.speech_python(self.settings), "-u", paths.asr_script()], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                                         creationflags=NO_WINDOW, cwd=paths.home())
        except Exception as e:  # noqa
            self.state, self.note = "error", f"Speech couldn't start ({e.__class__.__name__})."
            self.q.put({"state": self.state})
            return
        self.state, self.note = "loading", "Warming up speech"
        self.q.put({"state": self.state})
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
        threading.Thread(target=self._read_err, args=(self.proc,), daemon=True).start()

    def _read(self, proc):
        for raw in proc.stdout:
            try:
                m = json.loads(raw.decode("utf-8", "replace"))
            except Exception:
                continue
            if m.get("ready"):
                self.state, self.engine, self.note = "ready", m.get("engine", ""), ""
                self.restarts = 0
                paths.log(f"speech: ready on {self.engine} in {m.get('load_s')}s")
                self._send({"cmd": "keep_open", "seconds": self.keep_open})
                if self.wake[0]:
                    self._send({"cmd": "wake", "on": True, "word": self.wake[1]})
                if getattr(self, "notes", False):
                    self._send({"cmd": "notes", "on": True})
                m = {"state": "ready", "engine": self.engine}
            elif m.get("error"):
                self.state, self.note = "error", "Speech didn't start: " + str(m["error"])[:160]
                paths.log("speech: " + str(m["error"]))
                m = {"state": "error"}
            self.q.put(m)
        if proc is self.proc and self.state != "off":
            paths.log("speech: worker ended")
            if self.restarts < 3 and self.state != "error":
                self.restarts += 1
                time.sleep(1.0)
                self.start()
            else:
                self.state = "error"
                self.note = self.note or "Speech stopped. Typing still works."
                self.q.put({"state": "error"})

    def _read_err(self, proc):
        for raw in proc.stderr:
            line = raw.decode("utf-8", "replace").strip()
            if line and ("Error" in line or "error" in line or "Traceback" in line):
                paths.log("speech stderr: " + line[:300])

    def _send(self, obj) -> bool:
        p = self.proc
        if p is None or p.poll() is not None:
            return False
        try:
            with self._lock:
                p.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
                p.stdin.flush()
            return True
        except Exception:
            return False

    # ----------------------------------------------------------------- commands ---
    def begin(self) -> bool:
        return self.state == "ready" and self._send({"cmd": "start"})

    def end(self, rid: int) -> bool:
        return self._send({"cmd": "stop", "id": rid})

    def cancel(self):
        self._send({"cmd": "cancel"})

    def set_wake(self, on: bool, word: str):
        self.wake = (bool(on), word or "claude")
        if self.state == "ready":
            self._send({"cmd": "wake", "on": bool(on), "word": word or "claude"})

    def set_notes(self, on: bool):
        self.notes = bool(on)
        self._send({"cmd": "notes", "on": bool(on)})

    def set_keep_open(self, seconds: int):
        self.keep_open = seconds
        self._send({"cmd": "keep_open", "seconds": seconds})

    def transcribe_file(self, path: str, rid: int):
        self._send({"cmd": "file", "path": path, "id": rid})

    def stop(self):
        self.state = "off"
        p, self.proc = self.proc, None
        if p is not None:
            try:
                p.stdin.write(b'{"cmd":"quit"}\n')
                p.stdin.flush()
                p.wait(timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
