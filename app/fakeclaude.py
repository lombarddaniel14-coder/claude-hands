"""A stand-in for the Claude Code process, for tests: it speaks the same stream-json, writes canned actions
in small pieces like the real thing, and never contacts Claude. Used when CLAUDEHANDS_FAKE_CLAUDE is set.

    "write ..."          open Notepad, then type two lines (streamed)
    "... professional"   read_selection; then types a rewrite of what comes back
    "click ..."          look; then clicks at (100, 100)
    "slow ..."           types very slowly (for cancel tests)
    "fail ..."           an error result
    "loop ..."           looks, and asks to look again every round (for the round limit)
    "memorize ..."       a remember action
    WATCH CHECK          watch mode: a comment if the focus says "test comment", else NOTHING
    "ping"               {"do":"none"}
    anything else        a say line
"""
from __future__ import annotations

import json
import os
import queue
import re
import threading
import time

DELAY = float(os.environ.get("CLAUDEHANDS_FAKE_DELAY", "0.05"))


class _In:
    def __init__(self, owner):
        self.owner = owner
        self.buf = b""

    def write(self, data: bytes):
        self.buf += data
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            if line.strip():
                self.owner.inbox.put(json.loads(line.decode("utf-8")))

    def flush(self):
        pass

    def close(self):
        self.owner.inbox.put(None)


class _Out:
    def __init__(self, q):
        self.q = q

    def __iter__(self):
        while True:
            item = self.q.get()
            if item is None:
                return
            yield item


class FakeProc:
    def __init__(self):
        self.inbox: queue.Queue = queue.Queue()
        self.outq: queue.Queue = queue.Queue()
        self.stdin = _In(self)
        self.stdout = _Out(self.outq)
        self.stderr = iter(())
        self.alive = True
        self.turns = 0
        threading.Thread(target=self._run, daemon=True).start()

    def poll(self):
        return None if self.alive else 0

    def kill(self):
        self.alive = False
        self.outq.put(None)

    def _emit(self, obj):
        if self.alive:
            self.outq.put((json.dumps(obj) + "\n").encode("utf-8"))

    def _text(self, s: str, per: float = DELAY, size: int = 7):
        for i in range(0, len(s), size):
            if not self.alive:
                return
            self._emit({"type": "stream_event", "event": {"type": "content_block_delta",
                                                          "delta": {"type": "text_delta", "text": s[i:i + size]}}})
            time.sleep(per)

    def _run(self):
        time.sleep(DELAY * 2)
        while self.alive:
            msg = self.inbox.get()
            if msg is None:
                break
            content = msg["message"]["content"]
            text = " ".join(c.get("text", "") for c in content if c.get("type") == "text")
            has_image = any(c.get("type") == "image" for c in content)
            m = re.search(r'INSTRUCTION: "(.*)"', text)
            instr = (m.group(1) if m else text).lower()
            self.turns += 1
            error = None
            if text.strip() == "ping":
                self._text('ok\n')
            elif text.startswith("WATCH CHECK"):
                if "test comment" in text and has_image:
                    self._text("COMMENT: Line 4 is missing a colon after the if.\n")
                else:
                    self._text("NOTHING\n")
            elif "SCREENSHOT" in text and has_image and "loop" in text.lower():
                self._text('{"do":"look"}\n')
            elif "SELECTED TEXT:" in text:
                if "(nothing was selected)" in text:
                    self._text('{"do":"say","text":"Nothing was selected."}\n')
                else:
                    self._text('{"do":"say","text":"Here is a cleaner version."}\n{"do":"type","text":"Could you please send me the file when you have a moment? Thank you."}\n')
            elif text.startswith("NOTES REQUEST"):
                self._text('Here are your notes! [happy]\n{"do":"notes_doc","title":"Project sync","markdown":"The team planned the launch.\\n## Decisions\\n- Launch on **Friday**\\n## Action items\\n- Sam sends the deck"}\n')
            elif "COMMAND:" in text and "OUTPUT:" in text:
                if "REFUSED" in text:
                    self._text("I can't run that one. [sorry]\n")
                else:
                    out = text.split("OUTPUT:", 1)[1].strip().split()[0] if text.split("OUTPUT:", 1)[1].strip() else "?"
                    self._text(f"You have {out}% battery. [happy]\n")
            elif "SCREENSHOT" in text and has_image:
                self._text('{"do":"say","text":"Found it!"}\n{"do":"click","x":100,"y":100,"button":"left","double":false}\n')
            elif "CONTINUE:" in text and "loop" in text:
                self._text('Picking it back up.\n{"do":"look"}\n')
            elif instr.startswith("loop"):
                self._text('Looking around.\n{"do":"look"}\n')
            elif "memorize" in instr:
                self._text('Noted! [happy]\n{"do":"remember","text":"' + instr.split("memorize", 1)[1].strip().replace('"', "") + '"}\n')
            elif "battery" in instr:
                self._text('Checking.\n{"do":"run","command":"(Get-CimInstance Win32_Battery).EstimatedChargeRemaining"}\n')
            elif "wipe" in instr:
                self._text('Hmm.\n{"do":"run","command":"Remove-Item C:/temp -Recurse"}\n')
            elif "open the readme" in instr:
                self._text('Opening it.\n{"do":"open_path","path":"' + os.path.abspath(__file__).replace("\\", "/") + '"}\n')
            elif "thank" in instr:
                self._text('{"do":"say","text":"Anytime! That was fun.","feel":"love"}\n')
            elif instr.startswith("fail"):
                error = "fake failure"
            elif "slow" in instr:
                self._text('{"do":"say","text":"Writing a long one."}\n{"do":"type","text":"' + "slow words " * 60 + '"}\n', per=0.25, size=4)
            elif "write" in instr:
                self._text('{"do":"say","text":"Ooh, a note for Sam!","feel":"excited"}\n{"do":"open","app":"Notepad","new_window":true}\n{"do":"type","text":"Hey Sam, the projector idea is happening.\\nMore soon."}\n')
            elif "professional" in instr:
                self._text('{"do":"say","text":"Let me see what you picked."}\n{"do":"read_selection"}\n')
            elif "click" in instr:
                self._text('{"do":"say","text":"Let me look."}\n{"do":"look"}\n')
            elif "snap" in instr or "left" in instr:
                self._text('{"do":"say","text":"Sliding it over."}\n{"do":"snap","window":1,"where":"left"}\n')
            else:
                self._text('{"do":"say","text":"fake answer to: ' + instr[:40].replace('"', "") + '"}\n')
            if error:
                self._emit({"type": "result", "subtype": "error_during_execution", "is_error": True, "result": error,
                            "usage": {"input_tokens": 10, "output_tokens": 0}})
            else:
                self._emit({"type": "result", "subtype": "success", "is_error": False, "result": "",
                            "usage": {"input_tokens": 400, "cache_read_input_tokens": 2000 * self.turns, "output_tokens": 30}})
        self.alive = False
        self.outq.put(None)
