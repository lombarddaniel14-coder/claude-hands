"""What carries over: things you asked the assistant to remember, and what she was in the middle of.

    memory.json             the things you told her to remember (she sees them with every command)
    memory-forgotten.jsonl  what "forget ..." took out (kept, never deleted)
    state.json              her modes and where a task was left off, so a restart (or a crash) does not
                            wipe them: the timer, note-taker mode, the unfinished task, watch mode

Both stores are small JSON files in .claudehands, written whole each time (paths.save_json).
"""
from __future__ import annotations

import json
import os
import re
import threading
import time

from . import paths

MAX_ITEMS = 40
MAX_CHARS = 300
# Never kept, whatever the wording: these belong in a password manager, not in a file Claude reads.
SECRET = re.compile(r"\b(password|passcode|passwd|pin(?: code| number)?|card number|credit card|debit card|cvv|cvc|"
                    r"security code|social security|ssn|api key|secret key|private key|access token|auth code|"
                    r"one time code|2fa code|routing number|account number)\b", re.I)
STOP = {"the", "a", "an", "my", "that", "to", "of", "is", "and", "about", "i", "me", "you", "it", "in", "on", "for"}


def memory_path() -> str:
    return os.path.join(paths.home(), "memory.json")


def state_path() -> str:
    return os.path.join(paths.home(), "state.json")


def _words(s: str) -> set[str]:
    return {x for x in re.findall(r"[a-z0-9']+", (s or "").lower()) if x not in STOP}


class Memory:
    """Thread-safe: the executor adds and forgets on its thread, the window reads on its own."""

    def __init__(self):
        self.lock = threading.Lock()
        self.items: list[dict] = [x for x in paths.load_json(memory_path(), []) if isinstance(x, dict) and x.get("text")]
        self.version = 0

    def _save(self):
        paths.save_json(memory_path(), self.items)
        self.version += 1

    def add(self, text: str) -> tuple[bool, str]:
        """(ok, the line she says)."""
        t = re.sub(r"\s+", " ", str(text or "")).strip().strip("\"'").strip()
        t = re.sub(r"^(?:that|this)\s+", "", t, flags=re.I).strip()
        if not t:
            return False, "Remember what? Say \"remember that ...\""
        if SECRET.search(t):
            return False, "I don't keep passwords, codes or card numbers. A password manager is the safe place."
        if len(t) > MAX_CHARS:
            t = t[:MAX_CHARS].rsplit(" ", 1)[0] + "..."
        t = t[0].upper() + t[1:]
        with self.lock:
            for x in self.items:
                if x["text"].lower().rstrip(".") == t.lower().rstrip("."):
                    return True, "I already have that one."
            self.items.append({"text": t, "at": time.strftime("%Y-%m-%d %H:%M")})
            dropped = None
            if len(self.items) > MAX_ITEMS:
                dropped = self.items.pop(0)
            self._save()
        if dropped:
            self._archive([dropped], "full")
        return True, "Got it, I'll remember that."

    def forget(self, what: str) -> list[str]:
        """Takes out the item(s) that best match `what` ("all"/"everything" = all of them). Returns what went."""
        w = (what or "").strip().lower()
        with self.lock:
            if not self.items:
                return []
            if w in ("all", "everything", "all of it", "all of them", "everything you remember", "it all"):
                gone, self.items = self.items, []
            else:
                want = _words(w)
                best, score = None, 0.0
                for x in self.items:
                    have = _words(x["text"])
                    if w and w in x["text"].lower():
                        s = 10.0
                    elif want and have:
                        s = len(want & have) / len(want)
                    else:
                        s = 0.0
                    if s > score:
                        best, score = x, s
                if best is None or score < 0.5:
                    if w in ("that", "it", "the last one", "the last thing", "last one") and self.items:
                        best = self.items[-1]
                    else:
                        return []
                gone = [best]
                self.items = [x for x in self.items if x is not best]
            self._save()
        self._archive(gone, "forgotten")
        return [x["text"] for x in gone]

    def _archive(self, items: list[dict], why: str):
        try:
            with open(os.path.join(paths.home(), "memory-forgotten.jsonl"), "a", encoding="utf-8") as f:
                for x in items:
                    f.write(json.dumps({**x, "removed": time.strftime("%Y-%m-%d %H:%M"), "why": why}) + "\n")
        except Exception as e:  # noqa
            paths.log(f"memory: could not keep a forgotten item {e!r}")

    def texts(self) -> list[str]:
        with self.lock:
            return [x["text"] for x in self.items]

    def block(self, user: str) -> str:
        """For Claude, with every command."""
        items = self.texts()
        if not items:
            return ""
        return (f"REMEMBERED ({user or 'the user'} asked you to remember these; use them when they matter):\n"
                + "\n".join("- " + t for t in items))

    def recall_line(self) -> str:
        items = self.texts()
        if not items:
            return "Nothing yet. Say \"remember that ...\" and I'll keep it."
        shown = items[-5:]
        line = "I remember: " + "; ".join(shown)
        if len(items) > 5:
            line += f" (and {len(items) - 5} more in Settings)"
        return line if len(line) <= 400 else line[:397] + "..."


class State:
    """state.json: a few keys, saved the moment they change."""

    def __init__(self):
        self.data: dict = paths.load_json(state_path(), {})

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def set(self, key: str, value):
        if value is None:
            self.data.pop(key, None)
        else:
            self.data[key] = value
        paths.save_json(state_path(), self.data)
