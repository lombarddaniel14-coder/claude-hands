"""Instant commands: the common ones are understood on this laptop, with no round trip to Claude.

"open spotify", "snap chrome left", "maximize this", "next song", "press enter", "undo" are done
in well under a tenth of a second after the words are known. Anything that does not match one of
these patterns exactly goes to Claude, so a strict miss costs about a second, never a wrong action.
"""
from __future__ import annotations

import re

from . import winapi as w

LEAD = re.compile(r"^(?:(?:hey|ok|okay|um+|uh+|so|and|now|alright|all right|please|can you|could you|would you|"
                  r"will you|i want you to|go ahead and|just)\s+)+")
TAIL = re.compile(r"(?:\s+(?:please|for me|now|thanks|thank you|right now|real quick))+$")
THIS = r"(?:this|it|this window|the window|that|that window|the current window|current window)"

NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "a couple": 2, "a few": 3}

WHERE = {
    "left": "left", "the left": "left", "left side": "left", "the left side": "left", "left half": "left",
    "the left half": "left", "right": "right", "the right": "right", "right side": "right",
    "the right side": "right", "right half": "right", "the right half": "right",
    "top": "top", "the top": "top", "top half": "top", "bottom": "bottom", "the bottom": "bottom",
    "bottom half": "bottom", "top left": "top-left", "the top left": "top-left", "top right": "top-right",
    "the top right": "top-right", "bottom left": "bottom-left", "the bottom left": "bottom-left",
    "bottom right": "bottom-right", "the bottom right": "bottom-right", "center": "center", "the center": "center",
    "the middle": "center", "middle": "center", "centre": "center", "the centre": "center",
}

KEYS = {
    "enter": "enter", "return": "enter", "escape": "esc", "tab": "tab", "space": "space", "backspace": "backspace",
    "delete": "delete", "save": "ctrl+s", "save it": "ctrl+s", "save this": "ctrl+s", "copy": "ctrl+c",
    "copy that": "ctrl+c", "copy this": "ctrl+c", "paste": "ctrl+v", "paste it": "ctrl+v", "cut": "ctrl+x",
    "select all": "ctrl+a", "new tab": "ctrl+t", "open a new tab": "ctrl+t", "close tab": "ctrl+w",
    "close the tab": "ctrl+w", "close this tab": "ctrl+w", "reopen tab": "ctrl+shift+t", "reopen the tab": "ctrl+shift+t",
    "refresh": "f5", "reload": "f5", "refresh the page": "f5", "go back": "alt+left", "back": "alt+left",
    "go forward": "alt+right", "forward": "alt+right", "next tab": "ctrl+tab", "previous tab": "ctrl+shift+tab",
    "redo": "ctrl+y", "find": "ctrl+f", "zoom in": "ctrl+plus", "zoom out": "ctrl+minus", "reset zoom": "ctrl+0",
    "full screen": "f11", "fullscreen": "f11", "print": "ctrl+p", "new window": "ctrl+n",
}

MEDIA = {
    "play": "play_pause", "pause": "play_pause", "play music": "play_pause", "pause music": "play_pause",
    "pause the music": "play_pause", "resume": "play_pause", "resume music": "play_pause", "stop the music": "play_pause",
    "play pause": "play_pause", "next song": "next", "next track": "next", "skip": "next", "skip song": "next",
    "skip this song": "next", "skip this": "next", "previous song": "previous", "previous track": "previous",
    "last song": "previous", "go back a song": "previous", "volume up": "volume_up", "turn it up": "volume_up",
    "louder": "volume_up", "turn up the volume": "volume_up", "turn the volume up": "volume_up",
    "volume down": "volume_down", "turn it down": "volume_down", "quieter": "volume_down",
    "turn down the volume": "volume_down", "turn the volume down": "volume_down", "mute": "mute", "unmute": "mute",
}


def normalize(text: str) -> str:
    t = (text or "").lower().strip()
    t = t.replace("’", "'").replace("-", " ")
    t = re.sub(r"[.!?,;:\"]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    for _ in range(3):
        t = LEAD.sub("", t).strip()
        t = TAIL.sub("", t).strip()
    return t


def is_cancel(text: str) -> bool:
    return normalize(text) in ("stop", "cancel", "never mind", "nevermind", "forget it", "abort", "stop it")


class FastPath:
    def __init__(self, apps):
        self.apps = apps

    def _window_ref(self, words: str, windows: list[dict]):
        """"this" -> "focused"; "chrome" -> the open Chrome window's name. None if no open window matches."""
        if re.fullmatch(THIS, words):
            return "focused"
        want = re.sub(r"[^a-z0-9 ]+", " ", words).strip()
        want = re.sub(r"^(?:the|my)\s+", "", want)
        want = re.sub(r"\s+(?:window|app)$", "", want).strip()
        if not want:
            return None
        for x in windows:
            name = re.sub(r"[^a-z0-9 ]+", " ", x["app"].lower()).strip()
            if name == want or name.split(" ")[-1] == want and len(want) > 3:
                return x["app"]
        return None

    def parse(self, text: str, windows: list[dict] | None = None) -> list[dict] | None:
        """Actions for a command that is certainly one of the common ones; None means ask Claude."""
        t = normalize(text)
        if not t or len(t) > 60:
            return None
        windows = windows if windows is not None else w.list_windows()

        if t in ("undo", "undo that", "undo it", "put it back", "put them back", "go back to how it was"):
            return [{"do": "undo"}]
        if t in ("close yourself", "hide yourself", "hide", "go away", "get out of the way", "minimize yourself",
                 "close claude hands", "hide claude hands", "disappear", "go hide", "bye", "goodbye", "go to sleep"):
            return [{"do": "self", "what": "hide"}]
        if t in ("quit yourself", "quit claude hands", "exit claude hands", "shut yourself off", "shut yourself down",
                 "turn yourself off", "close yourself completely"):
            return [{"do": "self", "what": "quit"}]
        if t in ("come back", "show yourself", "where are you", "appear"):
            return [{"do": "self", "what": "show"}]
        if t in ("stop listening", "pause yourself", "pause listening"):
            return [{"do": "self", "what": "pause"}]
        if t in ("take notes", "start taking notes", "take notes for me", "notetaker mode", "note taker mode",
                 "switch to notetaker mode", "switch to note taker mode", "go into notetaker mode", "notes mode",
                 "start notes", "start notetaker mode", "start note taker mode", "turn on notetaker mode"):
            return [{"do": "notes", "what": "start"}]
        if t in ("stop taking notes", "stop notes", "stop notetaker mode", "stop note taker mode", "end notes",
                 "turn off notetaker mode", "you can stop taking notes"):
            return [{"do": "notes", "what": "stop"}]
        if t in ("give me the notes", "give me my notes", "make the notes", "make me the notes", "make my notes",
                 "write up the notes", "type up the notes", "notes please", "make a doc of the notes",
                 "make the notes doc", "make a doc with the notes", "put the notes in a doc", "can i have the notes",
                 "make me a doc with the notes"):
            return [{"do": "notes", "what": "make"}]
        if t in KEYS:
            return [{"do": "key", "keys": KEYS[t]}]
        m = re.fullmatch(r"(?:press|hit|push)\s+(?:the\s+)?(.+?)(?:\s+key)?(?:\s+(\w+)\s+times)?", t)
        if m:
            k = m.group(1).replace(" ", "+").replace("control", "ctrl")
            reps = NUM_WORDS.get(m.group(2) or "", None) or (int(m.group(2)) if (m.group(2) or "").isdigit() else 1)
            if w.parse_combo(k) is not None:
                return [{"do": "key", "keys": k, "repeat": reps}]
            return None
        if t in MEDIA:
            return [{"do": "media", "key": MEDIA[t]}]
        if t in ("show desktop", "show the desktop", "show me the desktop", "minimize everything",
                 "minimize all", "minimize all windows", "hide everything"):
            return [{"do": "show_desktop"}]
        m = re.fullmatch(r"scroll\s+(up|down)(?:\s+(a lot|a bit|a little))?", t)
        if m:
            amt = {"a lot": 15, "a bit": 3, "a little": 3}.get(m.group(2) or "", 6)
            return [{"do": "scroll", "dir": m.group(1), "amount": amt}]

        # maximize / minimize / restore / close [this | <open app>]
        m = re.fullmatch(r"(maximize|maximise|minimize|minimise|restore|close|hide|full ?size)\s*(.*)", t)
        if m:
            verb = {"maximise": "maximize", "minimise": "minimize", "hide": "minimize", "fullsize": "maximize",
                    "full size": "maximize"}.get(m.group(1), m.group(1))
            rest = m.group(2).strip() or "this"
            if verb == "close" and re.fullmatch(r"(?:the\s+)?(?:tab|this tab)", rest):
                return [{"do": "key", "keys": "ctrl+w"}]
            ref = self._window_ref(rest, windows)
            if ref is None:
                return None
            return [{"do": verb, "window": ref}]

        # snap / move / put <this | app> (to the) <where>
        m = re.fullmatch(r"(?:snap|move|put|send|throw|push)\s+(.+?)\s+(?:to|on|over to|onto|in)\s+(.+?)(?:\s+of the screen|\s+side of the screen)?", t)
        if m:
            where = WHERE.get(m.group(2).strip())
            if not where:
                return None
            ref = self._window_ref(m.group(1).strip(), windows)
            if ref is None:
                return None
            return [{"do": "snap", "window": ref, "where": where}]
        m = re.fullmatch(r"(?:snap|move)\s+(left|right)", t)
        if m:
            return [{"do": "snap", "window": "focused", "where": m.group(1)}]

        # switch to / go to <open app>
        m = re.fullmatch(r"(?:switch to|go to|bring up|show me|show|focus|focus on|jump to|pull up)\s+(.+)", t)
        if m:
            ref = self._window_ref(m.group(1).strip(), windows)
            if ref and ref != "focused":
                return [{"do": "focus", "window": ref}]
            app = self.apps.find(m.group(1), strict=True)
            if app and m.group(1).strip() not in ("the desktop", "desktop"):
                return [{"do": "open", "app": app["name"]}]
            return None

        # open / launch / start <installed app>
        m = re.fullmatch(r"(?:open|open up|launch|start|start up|run|fire up)\s+(.+)", t)
        if m:
            target = m.group(1).strip()
            if re.search(r"\b(new|tab|file|folder|document|email|link|website|page|search)\b", target):
                return None          # "open a new tab", "open my downloads folder": Claude knows better
            app = self.apps.find(target, strict=True)
            if app:
                return [{"do": "open", "app": app["name"]}]
            return None
        return None
