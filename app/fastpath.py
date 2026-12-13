"""Instant commands: the common ones are understood on this laptop, with no round trip to Claude.

"open spotify", "snap chrome left", "maximize this", "next song", "press enter", "undo" are done
in well under a tenth of a second after the words are known. The modes (timer, watch, notes) and
"remember that ..." are here too, so they work with no internet (on a plane). Anything that does not match one of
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


NUMS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
        "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
        "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
        "fourty": 40, "fifty": 50, "sixty": 60}
TIMER_STOP = {"stop the timer", "stop timer", "cancel the timer", "cancel timer", "end the timer", "end timer",
              "turn off the timer", "kill the timer", "clear the timer", "dismiss the timer", "timer off",
              "reset the timer", "stop my timer", "cancel my timer", "get rid of the timer"}
TIMER_STATUS = {"how much time is left", "how much time left", "how long is left", "how long left", "time left",
                "how much longer", "how long do i have", "how much time do i have", "how much time do i have left",
                "timer status", "check the timer", "how long is left on the timer", "how much time is on the timer",
                "how much is left on the timer", "how long until the timer ends", "whats left on the timer",
                "what's left on the timer"}
WATCH_START = {"watch me", "watch what i'm doing", "watch what im doing", "watch my screen", "watch my work",
               "watch me work", "commenting mode", "comment mode", "review mode", "watch mode", "watching mode",
               "look over my shoulder", "start watching", "start watching me", "keep an eye on me",
               "keep an eye on my screen", "keep an eye on what i'm doing", "switch to commenting mode",
               "switch to watch mode", "go into watch mode", "go into commenting mode", "enter watch mode",
               "enter commenting mode", "start commenting mode", "start watch mode", "turn on watch mode",
               "turn on commenting mode", "get into commenting mode", "go to commenting mode", "go to watch mode"}
WATCH_FOCUS = {"watch me code": "my code", "watch my code": "my code", "watch me study": "what I'm studying",
               "watch me draw": "my drawing", "watch my drawing": "my drawing", "watch me write": "my writing",
               "watch my writing": "my writing", "watch my prompt": "the prompt I'm writing",
               "watch my prompts": "the prompts I'm writing", "watch me prompt": "the prompts I'm writing"}
WATCH_STOP = {"stop watching", "stop watching me", "stop commenting", "stop commenting mode", "turn off watch mode",
              "turn off commenting mode", "watch mode off", "exit watch mode", "exit commenting mode", "end watch mode",
              "end commenting mode", "you can stop watching", "stop looking over my shoulder", "leave watch mode",
              "leave commenting mode", "stop watch mode"}
WATCH_TELL = {"what did you notice", "what did you spot", "what did you see", "any comments", "do you have any comments",
              "what are your comments", "read me your comments", "tell me what you noticed", "what have you noticed",
              "what was the comment", "whats the comment", "what's the comment", "show me your comments",
              "what did you find", "any notes for me", "what are you seeing"}
RECALL = {"what do you remember", "what did i tell you to remember", "what have i told you to remember",
          "what are you remembering", "what do you have remembered", "list what you remember",
          "what's in your memory", "whats in your memory", "what is in your memory", "show me what you remember",
          "what did i ask you to remember", "what do you remember about me", "tell me what you remember"}
REMEMBER = re.compile(r"^(?:(?:hey|ok|okay|so|and|alright|please|can you|could you|would you|i want you to|"
                      r"i need you to|claude|buddy|computer)[\s,]+)*(?:remember|don't forget|do not forget|dont forget|"
                      r"keep in mind|make a note that|note that)(?:\s+that\b|\s*:)?[\s,:]*(?P<what>.+)$", re.I)
NOT_A_FACT = re.compile(r"^(?:what|when|where|who|why|how|which|if|whether|me|us|this|that|it|to|the time|"
                        r"anything|everything|something)\b", re.I)
FORGET = re.compile(r"^(?:please\s+)?forget\s+(?:about\s+)?(?:that\s+)?(?P<what>.+)$")


def number(words: str) -> float | None:
    """ "25", "twenty five", "an", "half an", "1.5" -> a number; None if it is not one."""
    t = (words or "").strip().replace("-", " ")
    t = re.sub(r"^(?:for|of|about|like)\s+", "", t)
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        return float(t)
    if t in ("half an", "half a", "a half"):
        return 0.5
    if t in ("a quarter of an", "quarter of an", "a quarter"):
        return 0.25
    parts = t.split()
    if parts and all(p in NUMS for p in parts) and len(parts) <= 2:
        return float(sum(NUMS[p] for p in parts))
    return None


def timer_seconds(t: str) -> int | None:
    """ "set a timer for 25 minutes", "25 minute timer", "timer for an hour", "pomodoro" -> seconds."""
    t = re.sub(r"\b(?:study|focus|studying|countdown)\s+timer\b", "timer", t)
    t = re.sub(r"\bcountdown\b", "timer", t)
    if t in ("pomodoro", "start a pomodoro", "pomodoro timer", "start pomodoro", "do a pomodoro"):
        return 25 * 60
    units = r"(?P<u>minutes?|mins?|seconds?|secs?|hours?|hrs?)"
    pats = [
        r"(?:set|start|make|give me|put on|run|do|begin)?\s*(?:me\s+)?(?:(?:a|an|the|my)\s+)?timer\s+(?:for|of|to|at)?\s*(?P<n>.+?)\s+" + units,
        r"(?:set|start|make|give me|put on|run|do|begin)?\s*(?:me\s+)?(?:(?:a|an|the|my)\s+)?(?P<n>.+?)\s*" + units + r"\s+timer",
        r"(?:time me|count down|countdown)\s+(?:for\s+)?(?P<n>.+?)\s+" + units,
        r"(?:set|start)\s+(?:a\s+)?timer\s+(?P<n>\d+)",
    ]
    for pat in pats:
        m = re.fullmatch(pat, t)
        if not m:
            continue
        n = number(m.group("n"))
        if n is None or n <= 0:
            return None
        u = (m.groupdict().get("u") or "minutes")[:3]
        secs = n * (3600 if u in ("hou", "hrs", "hr") or u.startswith("h") else 1 if u.startswith("s") else 60)
        return int(round(secs))
    return None


def parse_memory(text: str) -> list[dict] | None:
    """ "remember that my gate is B12" keeps the words as said (not lowercased)."""
    raw = re.sub(r"\s+", " ", (text or "").replace("’", "'")).strip().rstrip(".!")
    m = REMEMBER.match(raw)
    if m:
        what = m.group("what").strip(" ,:")
        if what and not NOT_A_FACT.match(what) and len(what.split()) >= 2:
            return [{"do": "remember", "text": what}]
    return None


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
        mem = parse_memory(text)
        if mem:
            return mem
        t = normalize(text)
        if not t or len(t) > 70:
            return None
        if t in RECALL:
            return [{"do": "recall"}]
        m = FORGET.fullmatch(t)
        if m and m.group("what") not in ("that", "it", "this", "about it", "what i said", "what i just said"):
            return [{"do": "forget", "text": m.group("what")}]
        if t in TIMER_STOP:
            return [{"do": "timer", "what": "stop"}]
        if t in TIMER_STATUS:
            return [{"do": "timer", "what": "status"}]
        secs = timer_seconds(t)
        if secs:
            return [{"do": "timer", "what": "start", "seconds": secs}]
        if t in WATCH_START:
            return [{"do": "watch", "what": "start"}]
        if t in WATCH_FOCUS:
            return [{"do": "watch", "what": "start", "focus": WATCH_FOCUS[t]}]
        if t in WATCH_STOP:
            return [{"do": "watch", "what": "stop"}]
        if t in WATCH_TELL:
            return [{"do": "watch", "what": "tell"}]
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
