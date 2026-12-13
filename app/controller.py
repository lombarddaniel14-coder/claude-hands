"""The conductor: the talk key, speech, the instant path, Claude and the executor, and what the little guy
on screen shows (his mood, his chat bubble, his reactions to your words).

Lifecycle of one command:
    words (hold-to-talk, wake word, or the typed box)
      -> instant path (fastpath.py) if it is one of the common commands  -> executor
      -> otherwise Claude (brain.py), whose actions stream into the executor as they are written
         (read_selection / look come back as a second message to Claude, up to MAX_ROUNDS)
      -> steps appear in the overlay as they happen; the glow shows where on screen
Everything from other threads arrives through queues drained here every 15 ms.

Her modes (each survives a restart, see memory.State): note-taker, watch mode (watcher.py: silent, a "!"
over her head when she spots something), and the timer (she holds it up; when it ends she waves until
you click her). "Keep going" picks up the task that was cut off (open_task), even after a restart.
"""
from __future__ import annotations

import base64
import gc
import json
import os
import queue
import random
import re
import threading
import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from . import characters, paths
from . import winapi as w
from .actions import Executor
from .apps import Apps
from .brain import Brain, account, turn_text
from .fastpath import FastPath, is_cancel, normalize
from .memory import Memory, State
from .speech import Speech
from .watcher import Watcher

MAX_ROUNDS = 12         # looks and reads within one command; past that she stops and you say "keep going"
STUCK_S = 75            # a round with no answer from Claude by then is ended with a message
TIMER_MAX_S = 60 * 60
OPEN_TASK_S = 3 * 3600  # how long an unfinished task can be picked up with "keep going"
CARRY_S = 4 * 3600      # how far back a fresh conversation is told about
CONTINUE = re.compile(r"^(?:(?:ok|okay|alright|yes|yeah|yep|sure|now|so|please|and|claude|go ahead and|can you|could you|"
                      r"just|then)\s+)*(?:keep going|keep looking|keep working|keep at it|keep it going|continue|carry on|"
                      r"go on|resume|proceed|finish (?:it|that|up|the task|what you were doing|the job|it off)|"
                      r"you can continue|don't stop|dont stop|do the rest|pick (?:it|that) back up|"
                      r"pick up where you left off|where were we|try again|go again|try that again|keep trying)\b")
TALK_KEYS = {"ralt": w.VK_RMENU, "rctrl": w.VK_RCONTROL}
TAP_S = 0.28            # shorter than this is a tap: open the typing box
SHOW_LISTEN_S = 0.16    # wait this long before showing "listening", so a tap does not flash it
DEFAULTS = {
    "model": "smart", "talk_key": "ralt", "wake": False, "wake_word": "claude", "spotlight": True,
    "start_with_windows": False, "keep_mic_open_s": 300, "paused": False, "told_tray": False,
    "buddy_size": "m", "hide_idle": False, "buddy_pos": None, "greeted": False,
    "character": "",      # "" = the Claude guy; otherwise a folder in .claudehands\characters
}
SIZES = {"s": 64, "m": 84, "l": 112}
SLEEP_AFTER_S = 10 * 60   # he dozes off after ten quiet minutes, and wakes when you talk
FEELS = {"happy", "excited", "love", "laughing", "sorry", "curious", "thinking"}
FEEL_MOOD = {"curious": "confused", "thinking": "thinking"}
# instant commands never reach Claude, so his line comes from here
INSTANT_LINES = {
    "open": ["On it!", "Opening it up!", "Coming right up!"], "focus": ["Here you go!", "Switching!"],
    "snap": ["Scooting it over!", "Moving it!", "There we go."], "move": ["Moving it!"],
    "maximize": ["Making it big!"], "minimize": ["Tucking it away."], "restore": ["Bringing it back."],
    "close": ["Closing it."], "show_desktop": ["Clearing the screen!"], "media": ["You got it ♪", "On it ♪"],
    "key": ["Done!", "Pressed it."], "scroll": ["Scrolling!"], "undo": ["Putting it back!"],
    "self": ["Okay!"], "notes": ["Okay!"], "remember": ["Got it!"], "forget": ["Okay."], "recall": ["Let me think..."],
    "timer": [""], "watch": [""],
}
NOTES_MAX_WORDS = 40_000      # about four hours of talking
NOTES_PROMPT = """NOTES REQUEST: below is what was said while you were in note-taker mode ({span}, {words} words, transcribed on the PC, so expect some misheard words). Write clear, well-organized notes from it.
Reply with your bubble line, then ONE action line:
{{"do":"notes_doc","title":"<short title for these notes>","markdown":"<the notes in Markdown>"}}
The notes: a 2-3 sentence summary, then ## sections for the main topics with - bullet points, then ## Action items (to-dos, deadlines, who does what) and ## Open questions, only if there are any. Keep names, numbers and dates exactly. Use only what is in the transcript; never invent facts. Do not copy the transcript: it is attached under your notes automatically.
TRANSCRIPT:
{transcript}"""
SELF_LINES = {"hide": "Okay, out of your way! Hold Right Alt to bring me back.", "show": "I'm back!",
              "pause": "I'll stop listening. Right-click me to turn me back on.", "resume": "Listening again!",
              "quit": "Bye for now!"}
# your words -> his reaction while you are still talking
WORD_REACTIONS = [
    (re.compile(r"\b(thanks|thank you|thx|love (it|you|this|that)|awesome|amazing|perfect|nice one|good job|great job|you rock|good boy)\b", re.I), "emote", "heart"),
    (re.compile(r"\b(music|song|spotify|playlist|volume|play some)\b", re.I), "emote", "music"),
    (re.compile(r"\b(write|note|email|draft|essay|reply|message|text (him|her|my|to))\b", re.I), "emote", "pencil"),
    (re.compile(r"^(hi|hello|hey|yo|sup|good (morning|afternoon|evening))\b", re.I), "react", "wave"),
    (re.compile(r"\b(oops|uh oh|oh no|ugh)\b", re.I), "emote", "sweat"),
    (re.compile(r"(\?\s*$)|^(what|how|why|who|when|where|which)\b", re.I), "emote", "question"),
]
EXAMPLES = [
    "Put Chrome on the left and Spotify on the right",
    "Open Notepad and write a packing list for a beach trip",
    "Make this sound more professional",
    "Set a timer for 25 minutes",
    "Watch me code",
    "Remember that my gate is B12",
    "Keep going",
    "Next song",
]


class JobState:
    def __init__(self, jid: int, text: str, source: str):
        self.id = jid
        self.text = text
        self.source = source            # voice | wake | typed
        self.route = ""                 # instant | claude
        self.t0 = time.time()
        self.first_step = 0.0
        self.steps: list[dict] = []
        self.rounds = 0
        self.expect_obs = 0
        self.obs: list[dict] = []
        self.turn_done = False
        self.said = ""
        self.error = ""
        self.finished = False
        self.cancelled = False
        self.claude_secs = None
        self.task = ""                  # "keep going": the instruction being continued
        self.asked_at = 0.0             # when the latest round went to Claude (the stuck check counts from here)
        self.cut_off = False            # stopped after MAX_ROUNDS: "keep going" picks it up
        self.silent = False             # a mode switch: no bubble, she just does it
        self.carried_steps: list[str] = []


class Controller(QObject):
    changed = Signal()
    stepAdded = Signal(str, bool)
    spot = Signal(float, float, float, float, bool)     # x, y, w, h (physical px), is it a click point
    glow = Signal(float, float, float, float, bool)     # the same, in the glow window's own coordinates
    showCommandBox = Signal()
    hideCommandBox = Signal()
    openHome = Signal()
    overlayVeil = Signal(bool)
    react = Signal(str)          # a one-off move: hop, bighop, nod, wave, shake, perk, blink
    emoteNow = Signal(str)       # a little symbol over his head: heart, music, question, sweat, sparkle, pencil
    bubbleReset = Signal()       # a new command: clear the steps in his bubble
    menuRequested = Signal()
    talkingChanged = Signal()    # its own signal: the bubble flips it many times a second while writing
    characterChanged = Signal()
    quitRequested = Signal()

    def __init__(self, test_mode: bool = False):
        super().__init__()
        self.test_mode = test_mode
        self.settings = dict(DEFAULTS)
        self.settings.update(paths.load_json(paths.settings_path(), {}))
        self._load_character()
        self.memory = Memory()
        self.state = State()
        self.events: queue.Queue = queue.Queue()
        self._lock = threading.RLock()
        self.apps = Apps()
        self.fast = FastPath(self.apps)
        self.executor = Executor(self.apps, self.events.put)
        self.executor.shot_guard = self._shot_guard
        self.executor.memory = self.memory
        from . import apps as apps_mod
        apps_mod.USER_FOLDERS.update({str(k): str(v) for k, v in (self.settings.get("folders") or {}).items()})
        self.brain = Brain(self._on_action, self.events.put, model=self.settings["model"], app_names=self.apps.names(),
                           user_name=str(self.settings.get("user_name") or ""), places=places_text(self.settings),
                           carry=lambda: self._carry)
        self.watcher = Watcher(self.events.put, model=self.settings["model"], user_name=str(self.settings.get("user_name") or ""))
        self.speech = Speech(self.settings)
        self.speech.keep_open = int(self.settings.get("keep_mic_open_s", 300))
        self.speech.wake = (bool(self.settings["wake"]), self.settings["wake_word"])
        self.jobs: dict[int, JobState] = {}
        self.queued: list[tuple[str, str]] = []
        self.next_id = 1
        self.current: JobState | None = None
        self._history: list[dict] = self._load_history()
        self._phase = "hidden"
        self._heard = ""
        self._level = 0.0
        self._steps: list[dict] = []
        self._message = ""
        self._claude = {"ready": False, "warming": False, "error": "", "model": self.settings["model"]}
        self._account = {"ok": None, "message": "Checking your Claude sign-in"}
        self._typing_chars = 0
        self.focus_before_box = 0
        # talk key
        self.k_down = False
        self.k_t0 = 0.0
        self.k_chord = False
        self.k_listening = False
        self.esc_down = False
        self.speech_rid = 0
        self.awaiting_final = 0
        self.hide_at = 0.0
        # the little guy
        self._bubble_kind = ""
        self._bubble_text = ""
        self._talking = False
        self._look = [0.0, 0.0]
        self.look_until = 0.0
        self._feel = ""
        self.feel_until = 0.0
        self._error_mood = "sorry"
        self._typing_now = False
        self.last_activity = time.time()
        self._last_mood = "idle"
        self._fired: set[str] = set()
        self.screen_scale = 1.0
        self.hidden_by_voice = False     # "go away": hidden until you talk to him again
        self.notes_on = False            # note-taker mode
        self.notes: list[tuple[float, str]] = []
        self.notes_started = 0.0
        self.notes_txt = ""
        self._resume_notes = False
        # the timer: she holds it up; when it ends she waves until you click her
        self.timer_end = 0.0
        self.timer_total = 0
        self.timer_done = False
        # watch mode
        self.watch_on = False
        self.watch_focus = ""
        self.watch_busy = False
        self.watch_offline = False
        self.watch_comments: list[dict] = []
        # continuity: the task that was cut off, and what a fresh conversation is told
        self.open_task: dict | None = None
        self._carry = ""

        self._later: list[tuple[float, object]] = []      # (when, function): run from the drain timer
        self._gc_ticks = 0
        self._restore_state()

        self.timer = QTimer(self)
        self.timer.setInterval(15)
        self.timer.timeout.connect(self._drain)
        self.timer.start()
        self.keys = QTimer(self)
        self.keys.setInterval(25)
        self.keys.timeout.connect(self._poll_keys)
        if not test_mode:
            self.keys.start()

    # ---------------------------------------------------------------- start up ---
    def start(self):
        self.apps.refresh_async()
        self.brain.start()
        self.speech.start()
        threading.Thread(target=self._check_account, daemon=True).start()
        self.later(4.0, self._apps_to_brain)

    def later(self, secs: float, fn):
        """Runs fn on this (the window's) thread after secs. Used instead of QTimer.singleShot(ms, fn):
        handing Qt short-lived Python functions is one of the crash suspects."""
        self._later.append((time.time() + secs, fn))

    def _apps_to_brain(self):
        names = self.apps.names()
        if names and names != self.brain.app_names:
            self.brain.set_apps(names)
        if not self.apps.refreshed:
            self.later(4.0, self._apps_to_brain)

    def _check_account(self):
        self._account = account()
        self.events.put(("account", self._account))

    def shutdown(self):
        try:
            self.timer.stop()
            self.keys.stop()
        except Exception:
            pass
        # a deliberate quit ends the modes that listen or look; a crash never gets here, so they come back
        if self.notes_on:
            self._save_notes_state(on=False)
        if self.watch_on:
            self.state.set("watch", None)
        self.watcher.stop()
        self.brain.stop()
        self.speech.stop()

    # ------------------------------------------------------------- properties ---
    def _get_phase(self): return self._phase
    def _get_heard(self): return self._heard
    def _get_level(self): return self._level
    def _get_steps(self): return self._steps
    def _get_message(self): return self._message
    def _get_history(self): return self._history[-60:][::-1]
    def _get_settings(self): return dict(self.settings)
    def _get_examples(self): return EXAMPLES
    def _get_bubble_kind(self): return self._bubble_kind
    def _get_bubble_text(self): return self._bubble_text
    def _get_talking(self): return self._talking
    def _get_look(self): return list(self._look)
    def _get_buddy_size(self): return SIZES.get(self.settings.get("buddy_size", "m"), 84) * self.screen_scale

    def _load_character(self):
        self.character = characters.load(str(self.settings.get("character") or ""))
        self._char_json = json.dumps(self.character) if self.character else ""
        self._char_list = [{"value": "", "label": "Claude"}] + characters.all_characters()

    def _get_character_json(self): return self._char_json
    def _get_character_list(self): return self._char_list

    def _get_notes_on(self): return self.notes_on
    def _get_note_count(self): return len(self.notes)
    def _get_timer_end(self): return self.timer_end * 1000.0
    def _get_timer_total(self): return self.timer_total * 1000.0
    def _get_timer_done(self): return self.timer_done
    def _get_watch_on(self): return self.watch_on
    def _get_watch_busy(self): return self.watch_busy
    def _get_watch_unread(self): return sum(1 for c in self.watch_comments if not c.get("read"))
    def _get_memory_list(self): return self.memory.texts()

    def _get_mood(self):
        now = time.time()
        p = self._phase
        if p == "acting":               # while he works, his face shows the work (the keyboard when typing)
            return "typing" if self._typing_now else "working"
        if self.timer_done and p in ("hidden", "say", "done"):
            return "alarm"                      # the timer ended: she waves until you click her
        if self._feel and now < self.feel_until:
            return self._feel
        if p in ("listening", "armed"):
            return "listening"
        if p == "thinking":
            return "thinking"
        if p == "acting":
            return "typing" if self._typing_now else "working"
        if p == "done":
            return "happy"
        if p == "error":
            return self._error_mood
        if self.watch_on and p in ("hidden", "say"):
            return "watching"                   # magnifying glass up, looking over your shoulder
        if self.notes_on and p in ("hidden", "say", "listening") and not (p == "listening" and self.k_down):
            return "notes"                      # glasses on, pen moving
        if self.timer_end and p in ("hidden", "say"):
            return "timer"                      # holding the timer up
        if p == "hidden" and now - self.last_activity > SLEEP_AFTER_S:
            return "sleepy"
        return "idle"

    def _get_status(self):
        c = self._claude
        a = self._account
        if a.get("ok") is False:
            claude, cnote = "error", a.get("message", "")
        elif c.get("error"):
            claude, cnote = "error", c["error"]
        elif c.get("ready"):
            claude, cnote = "ready", ("Sonnet" if c.get("model") == "smart" else "Haiku") + " is warm"
        else:
            claude, cnote = "warming", "Waking Claude up"
        sp = self.speech
        speech = sp.state
        snote = sp.note if sp.state != "ready" else ("Arc GPU" if "GPU" in sp.engine else "Processor")
        return {"claude": claude, "claudeNote": cnote, "speech": speech, "speechNote": snote,
                "plan": a.get("plan", ""), "accountNote": a.get("message", ""),
                "paused": bool(self.settings.get("paused")), "wake": bool(self.settings.get("wake"))}

    phase = Property(str, _get_phase, notify=changed)
    heard = Property(str, _get_heard, notify=changed)
    level = Property(float, _get_level, notify=changed)
    steps = Property("QVariantList", _get_steps, notify=changed)
    message = Property(str, _get_message, notify=changed)
    history = Property("QVariantList", _get_history, notify=changed)
    settingsMap = Property("QVariantMap", _get_settings, notify=changed)
    status = Property("QVariantMap", _get_status, notify=changed)
    examples = Property("QVariantList", _get_examples, constant=True)
    mood = Property(str, _get_mood, notify=changed)
    bubbleKind = Property(str, _get_bubble_kind, notify=changed)
    bubbleText = Property(str, _get_bubble_text, notify=changed)
    talking = Property(bool, _get_talking, notify=talkingChanged)
    look = Property("QVariantList", _get_look, notify=changed)
    buddySize = Property(float, _get_buddy_size, notify=changed)
    notesOn = Property(bool, _get_notes_on, notify=changed)
    noteCount = Property(int, _get_note_count, notify=changed)
    timerEnd = Property(float, _get_timer_end, notify=changed)        # ms since 1970; 0 = no timer running
    timerTotal = Property(float, _get_timer_total, notify=changed)
    timerDone = Property(bool, _get_timer_done, notify=changed)
    watchOn = Property(bool, _get_watch_on, notify=changed)
    watchBusy = Property(bool, _get_watch_busy, notify=changed)
    watchUnread = Property(int, _get_watch_unread, notify=changed)
    memoryList = Property("QVariantList", _get_memory_list, notify=changed)
    characterJson = Property(str, _get_character_json, notify=characterChanged)    # a string: the safest hand-off
    characterList = Property("QVariantList", _get_character_list, notify=characterChanged)

    # ------------------------------------------------------------ the little guy ---
    def _bubble(self, kind: str, text: str = "", reset: bool = False):
        if reset:
            self.bubbleReset.emit()
        self._bubble_kind = kind
        self._bubble_text = text
        self.changed.emit()

    def _set_feel(self, feel: str, secs: float = 2.4):
        if feel not in FEELS:
            return
        self._feel = FEEL_MOOD.get(feel, feel)
        self.feel_until = time.time() + secs
        if feel == "excited":
            self.react.emit("bighop")
            self.emoteNow.emit("sparkle")
        elif feel == "love":
            self.emoteNow.emit("heart")
        elif feel == "laughing":
            self.react.emit("shake")
        elif feel == "happy":
            self.react.emit("hop")
        elif feel == "sorry":
            self.emoteNow.emit("sweat")
        elif feel == "curious":
            self.emoteNow.emit("question")
        self.changed.emit()

    def _react_words(self, text: str, final: bool = False):
        for rx, kind, name in WORD_REACTIONS:
            if name in self._fired or (name == "question" and not final):
                continue
            if rx.search(text or ""):
                self._fired.add(name)
                if kind == "emote":
                    self.emoteNow.emit(name)
                    if name == "heart":
                        self._set_feel("love", 1.8)
                else:
                    self.react.emit(name)
                return

    @Slot(bool)
    def setTalking(self, on: bool):
        if on != self._talking:
            self._talking = on
            self.talkingChanged.emit()

    def set_look(self, x: float, y: float, secs: float = 1.6):
        self._look = [max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y))]
        self.look_until = time.time() + secs
        self.changed.emit()

    @Slot()
    def showMenu(self):
        self.menuRequested.emit()

    @Slot()
    def clickedBuddy(self):
        self.last_activity = time.time()
        if self._phase in ("thinking", "acting", "listening"):
            self.react.emit("nod")
            return
        if self.timer_done:                 # the timer's wave: a click puts her back to normal
            self._timer_dismiss()
            return
        if self._get_watch_unread():        # watch mode spotted something: show it
            self._watch_show_next()
            return
        self.openCommandBox()

    @Slot()
    def greet(self):
        """He says hi: when the program starts, or when the Desktop shortcut is opened while he is running."""
        self.last_activity = time.time()
        self.hidden_by_voice = False
        key = "Right Ctrl" if self.settings.get("talk_key") == "rctrl" else "Right Alt"
        if not self.settings.get("greeted"):
            line = f"Hi! I'm Claude. Hold {key} and tell me what to do. Click me to type, right-click for settings."
            self.settings["greeted"] = True
            paths.save_json(paths.settings_path(), self.settings)
        else:
            line = random.choice([f"Hey! Hold {key} and talk to me.", "I'm here! What should we do?", f"Ready when you are. Hold {key}."])
        if self.current and not self.current.finished:
            return
        self.react.emit("wave")
        self._heard = ""
        self._bubble("claude", line, reset=True)
        self._message = line
        self._set_phase("say", hold=min(9.0, 2.6 + 0.05 * len(line)))

    def _set_phase(self, phase: str, hold: float = 0.0):
        self._phase = phase
        self.hide_at = time.time() + hold if hold else 0.0
        if phase == "hidden":
            self._bubble_kind = ""
        self.changed.emit()

    # --------------------------------------------------------------- settings ---
    @Slot(str, "QVariant")
    def setSetting(self, key: str, value):
        if key not in DEFAULTS:
            return
        self.settings[key] = value
        paths.save_json(paths.settings_path(), self.settings)
        if key == "model":
            self._claude["ready"] = False
            self.brain.set_model(str(value))
            self.watcher.set_model(str(value))
        elif key in ("wake", "wake_word"):
            self.speech.set_wake(bool(self.settings["wake"]) and not self.settings.get("paused"), self.settings["wake_word"])
        elif key == "paused":
            self.speech.set_wake(bool(self.settings["wake"]) and not value, self.settings["wake_word"])
        elif key == "start_with_windows":
            set_autostart(bool(value))
        elif key == "keep_mic_open_s":
            self.speech.set_keep_open(int(value))
        elif key == "character":
            self._load_character()
            self.characterChanged.emit()
            self.later(0.4, lambda: self.react.emit("wave"))
        self.changed.emit()

    def save_position(self, pos: dict):
        self.settings["buddy_pos"] = pos
        paths.save_json(paths.settings_path(), self.settings)

    # ---------------------------------------------------------------- talk key ---
    def _poll_keys(self):
        if self.settings.get("paused"):
            return
        vk = TALK_KEYS.get(self.settings.get("talk_key", "ralt"), w.VK_RMENU)
        down = w.key_down(vk)
        now = time.time()
        if down and not self.k_down:
            self.k_down, self.k_t0, self.k_chord, self.k_listening = True, now, False, False
            if vk == w.VK_RMENU:
                w.tap_mask_key()          # so letting go of Alt does not open the app's menu bar
            self.speech.begin()
            self.brain.prewarm()
        elif down and self.k_down:
            if not self.k_chord and self._other_key_down(vk):
                self.k_chord = True        # Right Alt + something: a shortcut, not a command
                self.speech.cancel()
                if self.k_listening:
                    self._set_phase("hidden")
            elif not self.k_chord and not self.k_listening and now - self.k_t0 >= SHOW_LISTEN_S:
                self.k_listening = True
                self._begin_listening()
        elif not down and self.k_down:
            self.k_down = False
            if self.k_chord:
                return
            if now - self.k_t0 < TAP_S:
                self.speech.cancel()
                if self.k_listening:
                    self._set_phase("hidden")
                self.openCommandBox()
            else:
                self._end_listening()
        # Esc stops whatever is running
        esc = w.key_down(w.VK_ESCAPE)
        if esc and not self.esc_down and self._phase in ("thinking", "acting", "listening"):
            self.cancel()
        self.esc_down = esc

    def _other_key_down(self, talk_vk: int) -> bool:
        skip = {talk_vk, w.VK_MENU, w.VK_CONTROL, w.VK_MASK, 0x01, 0x02, 0x04, 0x05, 0x06}
        if talk_vk == w.VK_RMENU:
            skip.add(w.VK_LCONTROL)       # AltGr layouts report a left Ctrl with Right Alt
        for k in range(0x08, 0xFF):
            if k not in skip and w.key_down(k):
                return True
        return False

    def _begin_listening(self):
        self.last_activity = time.time()
        self._fired = set()
        if self.timer_done:
            self._timer_dismiss(quiet=True)
        if self.speech.state != "ready":
            self._heard = ""
            self._message = ("My ears are still warming up. Tap Right Alt to type instead."
                             if self.speech.state == "loading" else
                             (self.speech.note or "Speech is off.") + " Tap Right Alt to type.")
            self._error_mood = "sorry"
            self._bubble("claude", self._message, reset=True)
            self._set_phase("error", hold=3.5)
            return
        self._heard = ""
        self._message = ""
        self._steps = []
        self._level = 0.0
        self._feel = ""
        self.hidden_by_voice = False
        self._bubble("you", "", reset=True)
        self.react.emit("perk")
        self._set_phase("listening")

    def _end_listening(self):
        if self.speech.state != "ready":
            return
        self.speech_rid += 1
        self.awaiting_final = self.speech_rid
        self.speech.end(self.speech_rid)
        self._bubble("claude", "")
        self._set_phase("thinking")

    @Slot()
    def openCommandBox(self):
        if self.timer_done:
            self._timer_dismiss(quiet=True)
        fg = w.foreground()
        if fg and w.pid_of(fg) != w.OWN_PID:
            self.focus_before_box = w.root_of(fg)
        self.showCommandBox.emit()

    @Slot(str)
    def submitTyped(self, text: str):
        self.hideCommandBox.emit()
        text = (text or "").strip()
        target = self.focus_before_box
        self.focus_before_box = 0
        if not text:
            if target:
                w.force_foreground(target)
            return
        if target and not self.test_mode:
            w.force_foreground(target)
        self.run(text, source="typed")

    @Slot()
    def cancelTyped(self):
        self.hideCommandBox.emit()
        if self.focus_before_box and not self.test_mode:
            w.force_foreground(self.focus_before_box)
        self.focus_before_box = 0

    # -------------------------------------------------------------- a command ---
    @Slot(str)
    def run(self, text: str, source: str = "typed"):
        text = (text or "").strip()
        if not text:
            self._didnt_catch()
            return
        if is_cancel(text):
            self.cancel()
            return
        if self.current and not self.current.finished:
            # "open Notepad" then "snap it left": the second waits its turn, it never cancels the first.
            self.queued.append((text, source))
            return
        self._start(text, source)

    def _start(self, text: str, source: str):
        paths.trace(f"start job {self.next_id} ({source})")
        jid = self.next_id
        self.next_id += 1
        job = JobState(jid, text, source)
        with self._lock:
            self.jobs[jid] = job
        self.current = job
        # Hand the work off first; the overlay catches up a frame later.
        windows = w.list_windows()
        actions = None if source == "internal" else self.fast.parse(text, windows)
        self.executor.begin(jid, windows)
        if source == "internal" and text == "__notes__":
            job.text = "make the notes"
            job.route = "claude"
            job.rounds = 1
            job.asked_at = time.time()
            self.brain.hold = True
            self.brain.ask(jid, self._notes_request())
            text = job.text
        elif actions:
            job.route = "instant"
            job.silent = all(a.get("do") in ("timer", "watch") and a.get("what") in ("start", "stop") for a in actions)
            for a in actions:
                self.executor.push(jid, a)
            self.executor.end(jid)
        else:
            job.route = "claude"
            context = self._context()
            cont = self._continue_context(job)
            if cont:
                context.insert(0, cont)
            msg = turn_text(text, windows, w.monitors(), self.executor._front(), context=context)
            job.rounds = 1
            job.asked_at = time.time()
            self.brain.hold = True
            self.brain.ask(jid, msg)
        self._heard = text
        self._steps = []
        self._message = ""
        self._typing_chars = 0
        self._typing_now = False
        self._feel = ""
        self.last_activity = time.time()
        if job.silent:                       # a mode switch: no bubble, no fuss
            self._heard = ""
            self._bubble("", "", reset=True)
            self._set_phase("hidden")
            return
        self._react_words(text, final=True)
        line = random.choice(INSTANT_LINES.get(actions[0].get("do"), ["On it!"])) if actions else ""
        self._bubble("claude", line, reset=True)
        self._set_phase("thinking")

    def _didnt_catch(self):
        self._heard = ""
        self._feel = ""
        self._message = random.choice(["Sorry, I didn't catch that.", "Hmm? Say that again?", "I missed that one."])
        self._error_mood = "confused"
        self._bubble("claude", self._message, reset=True)
        self.emoteNow.emit("question")
        self._set_phase("error", hold=2.6)

    def _next_queued(self):
        if self.queued and (self.current is None or self.current.finished):
            text, source = self.queued.pop(0)
            self._start(text, source)

    def _on_action(self, jid: int, a: dict):
        """On Claude's reader thread: hand the action straight to the executor."""
        with self._lock:
            job = self.jobs.get(jid)
            if job is None or job.cancelled:
                return
            if a.get("do") in ("read_selection", "look", "run", "read_clipboard"):
                job.expect_obs += 1
        self.executor.push(jid, a)

    @Slot()
    def cancel(self, quiet: bool = False):
        job = self.current
        if self.k_down:
            self.speech.cancel()
        self.queued.clear()
        if job and not job.finished:
            job.cancelled = True
            job.finished = True
            self.executor.cancel(job.id)
            if job.route == "claude":
                self.brain.cancel(job.id)
            self.executor.end(job.id)
            self._record(job)
        self.awaiting_final = 0
        self._typing_now = False
        if not quiet:
            self._message = "Stopped"
            self._bubble("claude", random.choice(["Okay, stopped.", "Stopping!", "Got it, I'll stop."]))
            self._set_feel("sorry", 1.6)
            self._set_phase("done", hold=1.8)

    # ------------------------------------------------------------------- queues ---
    def _drain(self):
        n = 0
        if self._later:
            now = time.time()
            due = [fn for when, fn in self._later if when <= now]
            if due:
                self._later = [(when, fn) for when, fn in self._later if when > now]
                for fn in due:
                    try:
                        fn()
                    except Exception as e:  # noqa
                        paths.log(f"controller: later() failed {e!r}")
        # Python's cleanup of reference cycles runs here, on the window's thread, never on a worker thread
        # (automatic collection is switched off in main.py): cycles can hold Qt objects, and Qt objects must
        # only ever be destroyed on this thread.
        c0, c1, c2 = gc.get_count()
        if c0 > 700:
            self._gc_ticks += 1
            gc.collect(2 if self._gc_ticks % 100 == 0 else 1 if self._gc_ticks % 10 == 0 else 0)
        while n < 200:
            try:
                ev = self.events.get_nowait()
            except queue.Empty:
                break
            n += 1
            try:
                self._event(ev)
            except Exception as e:  # noqa
                paths.log(f"controller: event {ev[0]} failed {e!r}")
        while n < 400:
            try:
                m = self.speech.q.get_nowait()
            except queue.Empty:
                break
            n += 1
            self._speech_event(m)
        if self.timer_end and time.time() >= self.timer_end:
            self._timer_ring()
        if self._resume_notes and self.speech.state == "ready":
            self._resume_notes = False
            self._notes_action("resume")
        job = self.current
        if job and not job.finished and job.route == "claude" and not job.turn_done and time.time() - (job.asked_at or job.t0) > STUCK_S:
            # Claude went quiet: never leave the overlay spinning
            paths.log(f"job {job.id}: no answer from Claude in {STUCK_S}s")
            job.error = "Claude didn't answer in time. Try again."
            job.turn_done = True
            self.brain.cancel(job.id)
            self.executor.end(job.id)
        if self.queued and (self.current is None or self.current.finished):
            self._next_queued()
        if self.hide_at and time.time() >= self.hide_at:
            self.hide_at = 0.0
            if self._phase in ("done", "error", "say", "armed"):
                self._phase = "hidden"
                self._bubble_kind = ""
                self.changed.emit()
        now = time.time()
        if self.look_until and now > self.look_until:
            self.look_until = 0.0
            self._look = [0.0, 0.0]
            self.changed.emit()
        mood = self._get_mood()
        if mood != self._last_mood:          # time-based changes: a feeling wearing off, dozing off
            self._last_mood = mood
            self.changed.emit()
        # quick while something is happening, relaxed when idle (saves battery in the tray)
        idle = self._phase == "hidden" and (self.current is None or self.current.finished) and not self.k_down
        idle = idle and not (self.timer_end and self.timer_end - time.time() < 2)
        want = 60 if idle else 15
        if self.timer.interval() != want:
            self.timer.setInterval(want)

    def _speech_event(self, m: dict):
        if "level" in m:
            if self._phase in ("listening", "armed"):
                self._level = float(m["level"])
                self.changed.emit()
        elif "partial" in m:
            if self._phase == "listening":
                if len(m["partial"].split()) > len(self._heard.split()):
                    self.react.emit("nod")             # a little nod for every new word
                self._heard = m["partial"]
                self._bubble("you", self._heard)
                self._react_words(self._heard)
        elif "final" in m:
            if m.get("id") != self.awaiting_final:
                return
            self.awaiting_final = 0
            text = (m.get("final") or "").strip()
            paths.log(f"speech: heard {len(text.split())} words in {m.get('secs')}s ({m.get('audio_s')}s of audio)")
            if not text:
                self._didnt_catch()
                return
            self.run(text, source="voice")
        elif m.get("wake") == "armed":
            self._heard = ""
            self._steps = []
            self._message = ""
            self._fired = set()
            self.last_activity = time.time()
            self.hidden_by_voice = False
            self.react.emit("perk")
            self._bubble("claude", random.choice(["Yes?", "I'm listening!", "Hm?"]), reset=True)
            self._set_phase("armed", hold=6.5)
            self.brain.prewarm()
        elif m.get("wake") == "timeout":
            if self._phase == "armed":
                self._set_phase("hidden")
        elif "note" in m:
            if self.notes_on and m["note"].strip():
                self._add_note(float(m.get("at") or time.time()), m["note"].strip())
        elif "wake_cmd" in m:
            self.hidden_by_voice = False
            self._fired = set()
            self.react.emit("perk")
            self.run(m["wake_cmd"], source="wake")
        elif "state" in m or "mic" in m:
            if m.get("mic") == "error":
                self._message = "Couldn't open the microphone: " + str(m.get("error", ""))[:120]
                self._set_phase("error", hold=4.0)
            self.changed.emit()

    def _shot_guard(self, hide: bool):
        """On the executor's thread: ask the window to hide (or bring back) the overlay, and wait for it."""
        done = threading.Event()
        self.events.put(("shot_guard", hide, done))
        done.wait(0.5)

    def _event(self, ev: tuple):
        kind = ev[0]
        if kind not in ("step", "typing"):
            paths.trace(f"event {kind} {ev[1] if len(ev) > 1 and isinstance(ev[1], (int, bool)) else ''}")
        if kind == "shot_guard":
            self.overlayVeil.emit(bool(ev[1]))
            if ev[1]:
                self.later(0.09, ev[2].set)    # a frame or two for the screen to update
            else:
                ev[2].set()
            return
        if kind == "brain":
            self._claude = ev[1]
            self.changed.emit()
            return
        if kind == "account":
            self.changed.emit()
            return
        if kind == "spot":
            sp = ev[1]
            if self.settings.get("spotlight", True) and isinstance(sp, dict):
                if sp.get("rect"):
                    x, y, ww, hh = (float(v) for v in sp["rect"])
                    self.spot.emit(x, y, ww, hh, False)
                elif sp.get("point"):
                    x, y = (float(v) for v in sp["point"])
                    self.spot.emit(x, y, 0.0, 0.0, True)
            return
        if kind == "self":
            self._self_action(ev[2])
            return
        if kind == "notes":
            self._notes_action(ev[2])
            return
        if kind == "watch":
            self._watch_event(ev[1], ev[2])
            return
        jid = ev[1]
        job = self.jobs.get(jid)
        if kind == "memory":
            info = ev[2]
            if job is not None and not job.cancelled and (job.route == "instant" or not info.get("ok")):
                job.said = info.get("line") or ""
                if job is self.current:
                    self._message = job.said
                    self._bubble("claude", job.said)
                    if not info.get("ok"):
                        self._set_feel("sorry")
            self.changed.emit()
            return
        if kind == "timer":
            self._timer_action(job, ev[2])
            return
        if kind == "watch_cmd":
            self._watch_cmd(job, ev[2].get("what", "start"), ev[2].get("focus", ""))
            return
        if kind == "step":
            st = ev[2]
            if job is None and jid == 0:           # undo, outside a job
                self._steps = (self._steps + [st])[-4:]
                self.changed.emit()
                return
            if job is None or job.cancelled:
                return
            if not job.first_step:
                job.first_step = st.get("t") or time.time()     # when it happened on screen
            job.steps.append(st)
            if job.silent:
                return
            if job is self.current:
                self._steps = (self._steps + [st])[-4:]
                if self._phase in ("thinking", "listening"):
                    self._phase = "acting"
                if st.get("kind") == "type":
                    self._typing_now = False
                if not st["ok"]:
                    self.emoteNow.emit("sweat")
                self.changed.emit()
                self.stepAdded.emit(st["text"], bool(st["ok"]))
        elif kind == "typing":
            if job is self.current and job and not job.cancelled:
                self._typing_chars = ev[2]
                self._typing_now = True
                if self._phase != "acting":
                    self._phase = "acting"
                self.changed.emit()
        elif kind == "say":
            if job is None or job.cancelled:
                return
            job.said = ev[2]
            if job is self.current:
                self._message = ev[2]
                self._bubble("claude", ev[2])
                if len(ev) > 3 and ev[3]:
                    self._set_feel(str(ev[3]))
                if self._phase == "thinking":
                    self._phase = "acting"
                self.changed.emit()
        elif kind == "observe":
            if job is None or job.cancelled:
                return
            with self._lock:
                job.obs.append(ev[2])
                job.expect_obs = max(0, job.expect_obs - 1)
            self._maybe_continue(job)
        elif kind == "turn_end":
            info = ev[2]
            if job is None or job.cancelled:
                return
            job.turn_done = True
            job.claude_secs = info.get("secs")
            if not info.get("ok"):
                job.error = info.get("error") or "Claude didn't answer."
            self._maybe_continue(job)
        elif kind == "job_done":
            if job is None:
                return
            if job.route == "claude":
                self.brain.release()
            if not job.finished:
                job.finished = True
                self._record(job)
            if job is self.current and not job.cancelled:
                self._finish_view(job)

    def _self_action(self, what: str):
        """Things he does to himself: hide until spoken to, come back, stop listening, quit."""
        self._bubble("claude", SELF_LINES.get(what, "Okay!"))
        if what == "hide":
            self.react.emit("wave")
            self.later(1.8, lambda: self._set_hidden(True))
        elif what == "show":
            self._set_hidden(False)
            self.react.emit("hop")
        elif what == "pause":
            self.setSetting("paused", True)
        elif what == "resume":
            self.setSetting("paused", False)
        elif what == "quit":
            self.react.emit("wave")
            self.later(1.6, self.quitRequested.emit)

    # ------------------------------------------------------------ continuity ---
    def _restore_state(self):
        """What was going on before the program last stopped: the timer, the unfinished task, note-taker
        and watch mode (the last two come back only after a crash: a deliberate quit switches them off)."""
        now = time.time()
        t = self.state.get("timer") or {}
        if t.get("end"):
            end = float(t["end"])
            if end > now:
                self.timer_end, self.timer_total = end, int(t.get("total") or 0)
            elif now - end < 30 * 60:
                self.timer_done, self.timer_total = True, int(t.get("total") or 0)
            else:
                self.state.set("timer", None)
        ot = self.state.get("open_task")
        if isinstance(ot, dict) and now - float(ot.get("t") or 0) < OPEN_TASK_S:
            self.open_task = ot
        n = self.state.get("notes") or {}
        txt = n.get("txt") or ""
        if txt and os.path.isfile(txt) and not n.get("made") and now - float(n.get("started") or 0) < 12 * 3600:
            self.notes_txt, self.notes_started = txt, float(n.get("started") or now)
            self.notes = self._read_transcript(txt, self.notes_started)
            if n.get("on") and now - self.notes_started < 3 * 3600:
                self._resume_notes = True            # it crashed mid-meeting: keep listening once speech is up
        wt = self.state.get("watch") or {}
        if wt.get("on"):
            self.later(6.0, lambda f=str(wt.get("focus") or ""): self._watch_cmd(None, "start", f, quiet=True))
        self._update_carry()

    @staticmethod
    def _read_transcript(path: str, started: float) -> list[tuple[float, str]]:
        out = []
        base = time.localtime(started)
        day0 = time.mktime((base.tm_year, base.tm_mon, base.tm_mday, 0, 0, 0, 0, 0, -1))
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    m = re.match(r"\[(\d\d):(\d\d):(\d\d)\] (.*)", line.rstrip("\n"))
                    if m:
                        at = day0 + int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
                        if at < started - 60:
                            at += 86400                      # past midnight
                        out.append((at, m.group(4)))
        except Exception as e:  # noqa
            paths.log(f"notes: could not read the transcript back {e!r}")
        return out

    def _context(self) -> list[str]:
        """What she is doing right now, for Claude: her modes, what to remember, what watch mode saw."""
        user = str(self.settings.get("user_name") or "the user")
        modes = []
        if self.notes_on:
            modes.append(f"note-taker mode is on ({len(self.notes)} lines so far)")
        if self.watch_on:
            modes.append("watch mode is on" + (f" (watching for: {self.watch_focus})" if self.watch_focus else ""))
        if self.timer_end:
            left = max(0, int(self.timer_end - time.time()))
            modes.append(f"a timer is running: {left // 60} min {left % 60} s left of {self.timer_total // 60} min")
        elif self.timer_done:
            modes.append("the timer just ended (you are waving)")
        out = []
        if modes:
            out.append("YOU: " + "; ".join(modes))
        mem = self.memory.block(user)
        if mem:
            out.append(mem)
        recent = [c for c in self.watch_comments if time.time() - c.get("t", 0) < 3600][-4:]
        if recent:
            out.append("WATCH COMMENTS (what watch mode spotted on their screen):\n"
                       + "\n".join(f"- {c['at']} in {c.get('app') or 'a window'}: {c['text']}" for c in recent))
        return out

    def _continue_context(self, job: JobState) -> str:
        """ "keep going": which task, how far it got, how it stopped."""
        if not CONTINUE.match(normalize(job.text)):
            return ""
        task = self.open_task if self.open_task and time.time() - float(self.open_task.get("t") or 0) < OPEN_TASK_S else None
        if task is None:
            last = next((h for h in reversed(self._history) if h.get("route") == "claude"), None)
            if not last:
                return ""
            try:
                age = time.time() - time.mktime(time.strptime(last["at"], "%Y-%m-%d %H:%M:%S"))
            except Exception:
                age = 1e9
            if age > 30 * 60:
                return ""
            task = {"text": last.get("task") or last["text"], "steps": last.get("steps") or [], "said": last.get("said") or "",
                    "why": "it ended" + (f" with: {last['error']}" if last.get("error") else "")}
        job.task = task["text"]
        job.carried_steps = list(task.get("steps") or [])
        done = "; ".join((task.get("steps") or [])[-8:]) or "nothing yet"
        said = f' Your last line was "{task["said"]}".' if task.get("said") else ""
        return (f'CONTINUE: they want you to pick up "{task["text"]}" ({task.get("why") or "it was cut off"}). '
                f"Done so far: {done}.{said} Carry on from there; look at the screen first if you need to.")

    def _track_task(self, job: JobState):
        """Keeps the unfinished task (and saves it, so "keep going" works after a restart)."""
        if job.route != "claude" or job.source == "internal":
            return
        steps = (job.carried_steps + [s["text"] for s in job.steps])[-10:]
        text = job.task or job.text
        unfinished = job.cut_off or (job.error and job.steps) or (job.cancelled and job.steps)
        if unfinished:
            why = ("it was cut off after many steps" if job.cut_off else "you stopped it" if job.cancelled
                   else f"it stopped with an error: {job.error}")
            self.open_task = {"text": text, "steps": steps, "said": job.said, "why": why, "t": time.time()}
            self.state.set("open_task", self.open_task)
        elif self.open_task and job.task and job.task == self.open_task.get("text") and not job.error:
            self.open_task = None                       # finished it
            self.state.set("open_task", None)

    def _update_carry(self):
        """For a fresh Claude conversation (after a recycle or a restart): the last few commands."""
        rows = []
        now = time.time()
        for h in self._history[-8:]:
            try:
                age = now - time.mktime(time.strptime(h["at"], "%Y-%m-%d %H:%M:%S"))
            except Exception:
                continue
            if age > CARRY_S or h.get("text", "").startswith("__"):
                continue
            how = ("cut off (unfinished)" if h.get("cut_off") else "stopped" if h.get("cancelled")
                   else f"error: {h['error']}" if h.get("error") else "done")
            did = "; ".join((h.get("steps") or [])[:6])
            rows.append(f'- {h["at"][11:16]} "{h["text"][:140]}"' + (f' -> you said "{h["said"][:120]}"' if h.get("said") else "")
                        + (f" | did: {did}" if did else "") + f" | {how}")
        rows = rows[-6:]
        text = ""
        if rows:
            text = "EARLIER (your conversation was restarted; this happened just before, oldest first):\n" + "\n".join(rows)
        if self.open_task and now - float(self.open_task.get("t") or 0) < OPEN_TASK_S:
            text = (text or "EARLIER:") + f'\nUNFINISHED TASK: "{self.open_task["text"][:200]}" ({self.open_task.get("why", "")})'
        self._carry = text

    # ------------------------------------------------------------------ timer ---
    @Slot(int)
    def startTimer(self, minutes: int):
        self._timer_start(int(minutes) * 60)

    @Slot()
    def stopTimer(self):
        self._timer_stop()

    def _timer_action(self, job, info: dict):
        what = info.get("what")
        line = ""
        if what == "start":
            secs = int(info.get("seconds") or 0)
            if secs > TIMER_MAX_S:
                line = "Timers go up to an hour for now, so I set 60 minutes."
            secs = self._timer_start(secs)
            step = f"Timer: {secs // 60} min" if secs >= 60 else f"Timer: {secs} s"
        elif what == "stop":
            had = bool(self.timer_end or self.timer_done)
            self._timer_stop()
            step = "Timer stopped" if had else "No timer was running"
        else:
            if self.timer_end:
                left = max(0, int(self.timer_end - time.time()))
                line = (f"{-(-left // 60)} minutes left." if left >= 90 else f"{left} seconds left.") + f" ({self.timer_total // 60} min timer)"
            elif self.timer_done:
                line = "Time's up! Click me to stop."
            else:
                line = "No timer running. Right-click me, then Timer."
            step = ""
        if job is not None:
            if step:
                job.steps.append({"text": step, "ok": True, "kind": "timer", "t": time.time()})
            if line:
                job.said = line
                if job is self.current:
                    self._message = line
                    self._bubble("claude", line)

    def _timer_start(self, secs: int) -> int:
        secs = max(10, min(TIMER_MAX_S, int(secs or 0)))
        self.timer_end = time.time() + secs
        self.timer_total = secs
        self.timer_done = False
        self.hidden_by_voice = False
        self.state.set("timer", {"end": self.timer_end, "total": secs})
        self.react.emit("nod")
        paths.log(f"timer: {secs} s")
        self.changed.emit()
        return secs

    def _timer_stop(self):
        self.timer_end = 0.0
        self.timer_done = False
        self.state.set("timer", None)
        self.changed.emit()

    def _timer_ring(self):
        """Time's up: no sound, no pop-up. She waves (and keeps waving) until you click her."""
        self.timer_end = 0.0
        self.timer_done = True
        self.hidden_by_voice = False
        self.state.set("timer", {"end": time.time(), "total": self.timer_total})
        paths.log("timer: done")
        self.react.emit("wave")
        self.emoteNow.emit("sparkle")
        self.changed.emit()

    def _timer_dismiss(self, quiet: bool = False):
        self.timer_done = False
        self.state.set("timer", None)
        self.last_activity = time.time()
        if not quiet:
            self.react.emit("hop")
            self.emoteNow.emit("heart")
        self.changed.emit()

    # ------------------------------------------------------------- watch mode ---
    @Slot()
    def toggleWatch(self):
        self._watch_cmd(None, "stop" if self.watch_on else "start", "")

    def _watch_cmd(self, job, what: str, focus: str = "", quiet: bool = False):
        line = ""
        if what == "start":
            self.watch_focus = focus.strip()
            self.watch_offline = False
            self.watcher.start(self.watch_focus)
            self.watch_on = True
            self.hidden_by_voice = False
            self.state.set("watch", {"on": True, "focus": self.watch_focus})
            if not quiet:
                self.react.emit("perk")
                if not self.settings.get("watch_told"):
                    line = "Watching quietly. When I spot something, a ! shows over my head: click me to see it."
                    self.settings["watch_told"] = True
                    paths.save_json(paths.settings_path(), self.settings)
            step = "Watch mode on"
        elif what == "stop":
            was = self.watch_on
            self.watcher.stop()
            self.watch_on = False
            self.watch_busy = False
            self.state.set("watch", None)
            for c in self.watch_comments:
                c["read"] = True
            step = "Watch mode off" if was else "Watch mode was off"
        else:
            unread = [c for c in self.watch_comments if not c.get("read")]
            if unread:
                line = " ".join(c["text"] for c in unread[-3:])
                for c in self.watch_comments:
                    c["read"] = True
            elif self.watch_comments:
                line = "Nothing new. Last thing I spotted: " + self.watch_comments[-1]["text"]
            else:
                line = ("Nothing so far. A ! shows over my head when I spot something." if self.watch_on
                        else "I'm not watching. Say \"watch me\" and I will.")
            step = ""
        if job is not None:
            if step:
                job.steps.append({"text": step, "ok": True, "kind": "watch", "t": time.time()})
            if line:
                job.said = line
                if job is self.current:
                    self._message = line
                    self._bubble("claude", line)
        elif line:
            self._bubble("claude", line, reset=True)
            self._set_phase("say", hold=min(9.0, 2.6 + 0.05 * len(line)))
        self.changed.emit()

    def _watch_event(self, kind: str, payload):
        if not self.watch_on:
            return
        if kind == "checking":
            self.watch_busy = bool(payload)
            if payload:
                self.watch_offline = False
        elif kind == "comment":
            item = dict(payload)
            item["t"] = time.time()
            self.watch_comments = (self.watch_comments + [item])[-30:]
            self.react.emit("perk")
            self.emoteNow.emit("bang")
            paths.log(f"watch: spotted something in {item.get('app') or 'a window'}")
        elif kind == "offline":
            if not self.watch_offline:
                self.watch_offline = True
                self.emoteNow.emit("sweat")
        self.changed.emit()

    def _watch_show_next(self):
        unread = [c for c in self.watch_comments if not c.get("read")]
        if not unread:
            return
        c = unread[0]
        c["read"] = True
        more = len(unread) - 1
        line = c["text"] + (f"  ({more} more: click again)" if more else "")
        self._heard = ""
        self._message = line
        self._bubble("claude", line, reset=True)
        self._set_feel("curious", 1.6)
        self._set_phase("say", hold=min(12.0, 3.0 + 0.06 * len(line)))

    # ----------------------------------------------------------------- memory ---
    @Slot(str)
    def forgetMemory(self, text: str):
        self.memory.forget(text)
        self.changed.emit()

    # ------------------------------------------------------------ note-taker ---
    def notes_folder(self) -> str:
        return str(self.settings.get("notes_folder") or os.path.join(w.known_folder("Documents"), "Claude Hands Notes"))

    @Slot()
    def toggleNotes(self):
        self._notes_action("stop" if self.notes_on else "start")

    def _notes_action(self, what: str):
        if what == "start":
            if self.notes_on:
                self._bubble("claude", f"Already taking notes ({len(self.notes)} so far).")
                return
            if self.speech.state != "ready":
                self._bubble("claude", "My ears aren't ready yet, so I can't take notes. Try again in a moment.")
                self._set_feel("sorry")
                return
            self.notes_on = True
            self.notes = []
            self.notes_started = time.time()
            os.makedirs(self.notes_folder(), exist_ok=True)
            self.notes_txt = os.path.join(self.notes_folder(), time.strftime("%Y-%m-%d %H.%M transcript.txt"))
            self.speech.set_notes(True)
            self._save_notes_state(on=True)
            self._bubble("claude", "Glasses on, taking notes! Let everyone know I'm listening. "
                                   "Say \"give me the notes\" when you're done.")
            self.emoteNow.emit("pencil")
            paths.log("notes: on")
        elif what == "resume":                       # after a crash: same transcript, same lines
            if self.notes_on or self.speech.state != "ready":
                return
            self.notes_on = True
            self.speech.set_notes(True)
            self._save_notes_state(on=True)
            self.emoteNow.emit("pencil")
            paths.log(f"notes: back on after a restart ({len(self.notes)} lines kept)")
        elif what == "stop":
            was = self.notes_on
            self._notes_off()
            self._bubble("claude", f"Stopped taking notes. {len(self.notes)} lines saved; say \"give me the notes\" for the doc."
                         if was else "I wasn't taking notes.")
        elif what == "make":
            self._notes_off()
            if not self.notes:
                self._bubble("claude", "I haven't heard anything to take notes on yet. Say \"take notes\" first.")
                self._set_feel("curious")
                return
            self._save_notes_state(on=False, made=True)
            self.queued.append(("__notes__", "internal"))
        self.changed.emit()

    def _notes_off(self):
        if self.notes_on:
            self.notes_on = False
            self.speech.set_notes(False)
            self._save_notes_state(on=False)
            paths.log(f"notes: off, {len(self.notes)} lines")

    def _save_notes_state(self, on: bool, made: bool = False):
        self.state.set("notes", {"on": on, "txt": self.notes_txt, "started": self.notes_started, "made": made})

    def _add_note(self, at: float, text: str):
        self.notes.append((at, text))
        try:
            with open(self.notes_txt, "a", encoding="utf-8") as f:       # nothing is lost if the PC restarts
                f.write(f"[{time.strftime('%H:%M:%S', time.localtime(at))}] {text}\n")
        except Exception as e:  # noqa
            paths.log(f"notes: could not save a line {e!r}")
        self.react.emit("scribble")
        if len(self.notes) % 6 == 1:
            self.emoteNow.emit("pencil")
        self.changed.emit()

    def _notes_request(self) -> str:
        lines = [f"[{time.strftime('%H:%M', time.localtime(at))}] {t}" for at, t in self.notes]
        words = sum(len(t.split()) for _, t in self.notes)
        kept = lines
        if words > NOTES_MAX_WORDS:                 # keep the most recent part
            kept, n = [], 0
            for line in reversed(lines):
                n += len(line.split())
                if n > NOTES_MAX_WORDS:
                    break
                kept.insert(0, line)
        start = time.strftime("%H:%M", time.localtime(self.notes[0][0]))
        end = time.strftime("%H:%M", time.localtime(self.notes[-1][0]))
        span = f"{start} to {end}, {time.strftime('%A %d %B %Y', time.localtime(self.notes[0][0]))}"
        self.executor.notes_source = {"lines": lines, "folder": self.notes_folder(),
                                      "subtitle": f"Notes from {span}, taken by Claude Hands"}
        return NOTES_PROMPT.format(span=span, words=words, transcript="\n".join(kept))

    def _set_hidden(self, on: bool):
        self.hidden_by_voice = on
        if on:
            self._bubble_kind = ""
        self.changed.emit()

    def _maybe_continue(self, job: JobState):
        """After Claude's turn ends: send back what it asked to see, or close the job."""
        with self._lock:
            if not job.turn_done or job.expect_obs > 0:
                return
            obs, job.obs = job.obs, []
        if job.error or not obs:
            self.executor.end(job.id)
            return
        if job.rounds >= MAX_ROUNDS:
            job.cut_off = True               # not an error: "keep going" picks it up from here
            self.executor.end(job.id)
            return
        job.rounds += 1
        job.turn_done = False
        job.asked_at = time.time()
        content = []
        for o in obs:
            if o["kind"] == "selection":
                if o.get("text"):
                    content.append({"type": "text", "text": "SELECTED TEXT:\n" + o["text"][:12000]})
                else:
                    content.append({"type": "text", "text": "SELECTED TEXT: (nothing was selected)" + (" " + o["note"] if o.get("note") else "")})
            elif o["kind"] == "clipboard":
                content.append({"type": "text", "text": "CLIPBOARD:\n" + (o.get("text") or "(empty)")[:12000]})
            elif o["kind"] == "run":
                content.append({"type": "text", "text": f"COMMAND: {o.get('command', '')}\nOUTPUT:\n{o.get('output', '')}"})
            elif o["kind"] == "look":
                if o.get("jpeg"):
                    wpx, hpx = o.get("size", (0, 0))
                    content.append({"type": "text", "text": f"SCREENSHOT ({wpx}x{hpx} pixels; click and drag use these pixels). Now finish the instruction."})
                    content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                                "data": base64.b64encode(o["jpeg"]).decode("ascii")}})
                else:
                    content.append({"type": "text", "text": "SCREENSHOT: (failed)"})
        windows = w.list_windows()
        content.append({"type": "text", "text": turn_text(job.task or job.text, windows, w.monitors(), self.executor._front()).replace(
            "INSTRUCTION:", "SAME INSTRUCTION (continue it):", 1)})
        self.executor.begin(job.id, windows)    # new numbering for the windows Claude now sees
        self.brain.ask(job.id, content)

    def _finish_view(self, job: JobState):
        """The command is over: his last line stays up long enough to read, with a face to match."""
        self._typing_now = False
        self.last_activity = time.time()
        read = lambda text: min(9.0, max(2.6, 1.4 + 0.05 * len(text or "")))  # noqa: E731
        if job.silent:
            if job.said:
                self._set_phase("say", hold=read(job.said))
            else:
                self._set_phase("hidden")
            return
        if job.cut_off and not job.error:
            self._feel = ""
            line = random.choice(["That's a long one. Say \"keep going\" and I'll carry on.",
                                  "Lots of steps! Say \"keep going\" and I'll keep at it."])
            self._message = line
            self._bubble("claude", line)
            self._set_feel("curious")
            self._set_phase("say", hold=read(line))
            return
        if job.error or (job.steps and all(not s["ok"] for s in job.steps)):
            self._feel = ""
        if job.error:
            self._message = job.error
            self._error_mood = "sorry"
            self._bubble("claude", job.error)
            self.emoteNow.emit("sweat")
            self._set_phase("error", hold=read(job.error) + 1.0)
        elif job.steps and all(not s["ok"] for s in job.steps):
            self._error_mood = "sorry"
            if not job.said:
                self._bubble("claude", random.choice(["Hmm, that didn't work.", "Sorry, I couldn't do that one."]))
            self._set_phase("error", hold=read(self._bubble_text))
        elif not job.steps:                      # he only talked: an answer, or "that wasn't for me"
            self._message = job.said
            self._set_phase("say", hold=read(job.said))
        else:
            if not self._bubble_text:
                self._bubble("claude", random.choice(["Done!", "All set!", "There you go!"]))
            self.react.emit("hop")
            self.emoteNow.emit("sparkle")
            self._set_phase("done", hold=read(self._bubble_text))

    # ------------------------------------------------------------------ history ---
    def _load_history(self) -> list[dict]:
        out = []
        try:
            with open(paths.history_path(), encoding="utf-8") as f:
                for line in f.readlines()[-200:]:
                    try:
                        out.append(json.loads(line))
                    except Exception:
                        pass
        except FileNotFoundError:
            pass
        except Exception as e:  # noqa
            paths.log(f"history: could not read {e!r}")
        return out

    def _record(self, job: JobState):
        secs = round((job.first_step or time.time()) - job.t0, 2)
        entry = {"at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(job.t0)), "text": job.text,
                 "source": job.source, "route": job.route, "steps": [s["text"] for s in job.steps][:12],
                 "ok": not job.error and not job.cancelled and (not job.steps or any(s["ok"] for s in job.steps)),
                 "said": job.said, "error": job.error, "cancelled": job.cancelled, "first_s": secs}
        if job.cut_off:
            entry["cut_off"] = True
        if job.task:
            entry["task"] = job.task
        self._history.append(entry)
        self._history = self._history[-200:]
        try:
            os.makedirs(paths.home(), exist_ok=True)
            with open(paths.history_path(), "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:  # noqa
            paths.log(f"history: could not save {e!r}")
        paths.log(f"job {job.id} {job.route} {'ok' if entry['ok'] else 'not ok'}"
                  f"{' (cut off: keep going)' if job.cut_off else ''}: first step {secs}s, {len(job.steps)} steps")
        self._track_task(job)
        self._update_carry()
        self.changed.emit()

    @Slot()
    def clearHistory(self):
        """Moves the history file aside (kept, never deleted) and starts a fresh list."""
        p = paths.history_path()
        if os.path.exists(p):
            os.replace(p, p.replace(".jsonl", time.strftime("-until-%Y%m%d-%H%M%S.jsonl")))
        self._history = []
        self.changed.emit()

    @Slot()
    def showHome(self):
        self.openHome.emit()


def places_text(settings: dict) -> str:
    """The main folders, so Claude knows where to look for files (the real paths: often inside OneDrive)."""
    lines = ["PLACES", f"Home: {os.path.expanduser('~')}"]
    for name in ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos"):
        lines.append(f"{name}: {w.known_folder(name)}")
    for name, p in (settings.get("folders") or {}).items():
        lines.append(f"FOLDERS {name}: {p}")
    return "\n".join(lines)


def set_autostart(on: bool):
    """Start with Windows (HKCU Run), only for the installed program."""
    import sys
    import winreg
    if not getattr(sys, "frozen", False):
        return
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    try:
        if on:
            winreg.SetValueEx(key, "Claude Hands", 0, winreg.REG_SZ, f'"{sys.executable}" --tray')
        else:
            try:
                winreg.DeleteValue(key, "Claude Hands")
            except FileNotFoundError:
                pass
    finally:
        winreg.CloseKey(key)
