"""Speech for Claude Hands: the microphone, Whisper (engine.py), and the optional wake word.

Runs as a child process in its own Python environment (requirements-speech.txt: numpy, sounddevice,
faster-whisper, and openvino-genai for Intel GPUs). The app itself runs on a lighter Python with none of
that. Which Python and where the models live are settings (speech_python, speech_models).

Protocol: JSON lines both ways.
  in   {"cmd": "start"}                 start recording (hold-to-talk pressed); keeps the last 0.4 s too
       {"cmd": "stop", "id": 7}         stop and transcribe -> {"final": "...", "id": 7}
       {"cmd": "cancel"}                stop and throw away
       {"cmd": "wake", "on": true, "word": "claude"}   listen for the wake word
       {"cmd": "notes", "on": true}     note-taker mode: everything said is transcribed and sent as notes
       {"cmd": "keep_open", "seconds": 300}           how long the mic stays open after talking
       {"cmd": "file", "path": "x.wav", "id": 3}      transcribe a 16 kHz mono WAV (tests)
       {"cmd": "wake_file", "path": "x.wav"}          feed a WAV through the wake-word listener (tests)
       {"cmd": "quit"}
  out  {"ready": true, "engine": "Arc GPU - large-v3-turbo", "load_s": 1.2}
       {"mic": "open" | "closed" | "error", "device": "...", "error": "..."}
       {"level": 0.42}                  while recording (about 16 a second), for the waveform
       {"partial": "open spo"}          words so far, while recording
       {"final": "open spotify", "id": 7, "secs": 0.31, "audio_s": 1.8}
       {"wake": "armed"}                the wake word alone: the next thing said is the command
       {"wake": "timeout"}              armed, but nothing followed
       {"wake_cmd": "open spotify", "heard": "Claude, open Spotify."}
       {"note": "so the midterm covers chapters 3 to 5", "at": 1765480000.0}    note-taker mode
       {"error": "..."}                 fatal, then exit

Wake-word log: %USERPROFILE%\\.claudehands\\asr\\wake.log keeps the last few hundred utterances the listener
cut out of the room, each with its length, loudness, its FIRST THREE WORDS only, and what was decided
(ignored / armed / command). Enough to see why "Claude" was missed or something else woke it, without
keeping what people said.
"""
from __future__ import annotations

import json
import os
import queue
import re
import sys
import threading
import time
import wave
from pathlib import Path

HOME = Path(os.environ.get("CLAUDEHANDS_HOME") or (Path.home() / ".claudehands"))
RUNTIME = HOME / "asr"
RUNTIME.mkdir(parents=True, exist_ok=True)
WAKE_LOG = RUNTIME / "wake.log"
sys.path.insert(0, str(Path(__file__).resolve().parent))      # engine.py sits beside this file

_PROTO = sys.stdout
sys.stdout = sys.stderr          # anything that prints goes to stderr; stdout is the protocol channel
_out_lock = threading.Lock()

SR = 16000
BLOCK = 480                      # 30 ms
PREROLL_S = 0.4
POSTROLL_S = 0.15
PARTIAL_EVERY_S = 0.7

WAKE_VARIANTS = {
    "claude": {"claude", "claud", "cloud", "clod", "clawed", "clyde", "klaud", "klaus", "claudes", "claude's", "clad",
               "claudia", "clode", "clowd", "cloudy", "glad", "clot", "clawd", "klode"},
    "buddy": {"buddy", "buddie", "body", "bodie", "budd"},
    "computer": {"computer", "compute"},
    "hands": {"hands", "hand"},
}
LEADERS = {"hey", "hi", "ok", "okay", "yo", "oh", "a", "uh", "um", "so", "alright", "and", "hello", "yeah", "hm", "hmm"}
END_SILENCE_FRAMES = 30          # 0.9 s of quiet ends an utterance (0.7 s cut natural pauses in half)
MIN_VOICE = 0.006                # quietest frame that can count as speech (raised voices across a room are ~0.01)


def wlog(msg: str) -> None:
    try:
        if WAKE_LOG.exists() and WAKE_LOG.stat().st_size > 120_000:
            lines = WAKE_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-300:]
            WAKE_LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with open(WAKE_LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except Exception:
        pass


def first_words(text: str, n: int = 3) -> str:
    words = text.split()
    return " ".join(words[:n]) + (" ..." if len(words) > n else "")


def emit(obj: dict) -> None:
    with _out_lock:
        _PROTO.write(json.dumps(obj) + "\n")
        _PROTO.flush()


def level_of(x) -> float:
    import numpy as np
    rms = float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0
    if rms <= 1e-5:
        return 0.0
    db = 20 * np.log10(rms)
    return max(0.0, min(1.0, (db + 58) / 46))


class Speech:
    def __init__(self, engine):
        import numpy as np
        self.np = np
        self.eng = engine
        self.eng_lock = threading.Lock()
        self.stream = None
        self.mic_lock = threading.Lock()
        self.ring = np.zeros(int(PREROLL_S * SR), dtype=np.float32)
        self.ring_pos = 0
        self.rec = None                  # list of chunks while recording
        self.rec_started = 0.0
        self.keep_open = 300.0
        self.last_used = time.time()
        self.wake_on = False
        self.notes_on = False
        self.wake_word = "claude"
        self.wake_q: queue.Queue = queue.Queue(maxsize=400)
        self.lvl_count = 0
        self.partial_busy = False
        threading.Thread(target=self._housekeeping, daemon=True).start()
        threading.Thread(target=self._wake_loop, daemon=True).start()

    # ----------------------------------------------------------------- the mic ---
    def open_mic(self) -> bool:
        with self.mic_lock:
            if self.stream is not None:
                return True
            try:
                import sounddevice as sd
                self.stream = sd.InputStream(samplerate=SR, channels=1, dtype="float32", blocksize=BLOCK,
                                             callback=self._callback)
                self.stream.start()
                try:
                    dev = sd.query_devices(kind="input")["name"]
                except Exception:
                    dev = "microphone"
                emit({"mic": "open", "device": dev})
                return True
            except Exception as e:  # noqa
                self.stream = None
                emit({"mic": "error", "error": f"{type(e).__name__}: {e}"})
                return False

    def close_mic(self):
        with self.mic_lock:
            s, self.stream = self.stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            except Exception:
                pass
            emit({"mic": "closed"})

    def _callback(self, indata, frames, time_info, status):
        x = indata[:, 0].copy()
        rec = self.rec
        if rec is not None:
            rec.append(x)
            self.lvl_count += 1
            if self.lvl_count % 2 == 0:
                emit({"level": round(level_of(x), 3)})
        else:
            n = len(x)
            end = self.ring_pos + n
            if end <= len(self.ring):
                self.ring[self.ring_pos:end] = x
            else:
                k = len(self.ring) - self.ring_pos
                self.ring[self.ring_pos:] = x[:k]
                self.ring[:n - k] = x[k:]
            self.ring_pos = end % len(self.ring)
        if (self.wake_on or self.notes_on) and rec is None:
            try:
                self.wake_q.put_nowait(x)
            except queue.Full:
                pass

    def _housekeeping(self):
        while True:
            time.sleep(2)
            if (self.stream is not None and self.rec is None and not self.wake_on and not self.notes_on
                    and self.keep_open >= 0 and time.time() - self.last_used > self.keep_open):
                self.close_mic()

    # ------------------------------------------------------------ hold to talk ---
    def start(self):
        if not self.open_mic():
            return
        pre = self.np.concatenate((self.ring[self.ring_pos:], self.ring[:self.ring_pos]))
        self.rec_started = time.time()
        self.rec = [pre]
        self.last_used = time.time()
        threading.Thread(target=self._partials, daemon=True).start()

    def _audio(self):
        chunks = list(self.rec or [])
        return self.np.concatenate(chunks) if chunks else self.np.zeros(0, self.np.float32)

    def _partials(self):
        last = ""
        while self.rec is not None:
            time.sleep(PARTIAL_EVERY_S)
            if self.rec is None:
                break
            audio = self._audio()
            if len(audio) < 0.6 * SR or not self.eng_lock.acquire(blocking=False):
                continue
            try:
                if self.rec is None:
                    break
                text = self.eng.text(audio[-int(20 * SR):]).strip()
            except Exception:
                text = ""
            finally:
                self.eng_lock.release()
            if text and text != last and self.rec is not None:
                last = text
                emit({"partial": text})

    def stop(self, rid):
        if self.rec is None:
            emit({"final": "", "id": rid, "secs": 0, "audio_s": 0})
            return
        time.sleep(POSTROLL_S)                 # the last syllable is still in the driver's buffer
        audio = self._audio()
        self.rec = None
        self.last_used = time.time()
        self.transcribe(audio, rid)

    def cancel(self):
        self.rec = None
        self.last_used = time.time()

    def transcribe(self, audio, rid):
        audio_s = round(len(audio) / SR, 2)
        if len(audio) < 0.25 * SR:
            emit({"final": "", "id": rid, "secs": 0, "audio_s": audio_s})
            return
        t = time.perf_counter()
        with self.eng_lock:
            try:
                text = self.eng.text(audio).strip()
            except Exception as e:  # noqa
                emit({"final": "", "id": rid, "warn": f"{type(e).__name__}: {e}", "audio_s": audio_s})
                return
        emit({"final": clean(text), "id": rid, "secs": round(time.perf_counter() - t, 2), "audio_s": audio_s})

    # --------------------------------------------------------------- wake word ---
    def set_wake(self, on: bool, word: str):
        self.wake_word = (word or "claude").strip().lower()
        if bool(on) != self.wake_on:
            wlog(f"wake word {'ON' if on else 'off'} ({self.wake_word})")
        self.wake_on = bool(on)
        if on:
            self.open_mic()
        elif not self.notes_on:
            while not self.wake_q.empty():
                try:
                    self.wake_q.get_nowait()
                except queue.Empty:
                    break

    def set_notes(self, on: bool):
        if bool(on) != self.notes_on:
            wlog(f"notes {'ON' if on else 'off'}")
        self.notes_on = bool(on)
        if on:
            self.open_mic()

    def _wake_loop(self):
        """Cuts the open mic into utterances by loudness, transcribes each on this laptop, and passes on
        only what starts with the wake word. Nothing else leaves this process."""
        np = self.np
        floor = 0.004
        seg = []
        pre = []
        silent = 0
        voiced = 0
        peak = 0.0
        armed_until = 0.0
        while True:
            try:
                x = self.wake_q.get(timeout=0.5)
            except queue.Empty:
                if armed_until and time.time() > armed_until:
                    armed_until = 0.0
                    emit({"wake": "timeout"})
                continue
            rms = float(np.sqrt(np.mean(np.square(x))))
            speech = rms > max(MIN_VOICE, floor * 3.0)
            if not speech:
                floor = 0.97 * floor + 0.03 * rms if rms < floor * 2.5 else floor * 1.002
            if armed_until:
                emit({"level": round(level_of(x), 3)})
            if seg:
                seg.append(x)
                peak = max(peak, rms)
                if speech:
                    silent = 0
                    voiced += 1
                else:
                    silent += 1
                if silent >= END_SILENCE_FRAMES or len(seg) >= 500:      # 0.9 s quiet, or 15 s
                    audio = np.concatenate(seg)
                    seg, silent = [], 0
                    stats = f"{len(audio) / SR:4.1f}s peak {peak:.3f} floor {floor:.4f}"
                    if voiced >= 10:                         # 0.3 s of real voice
                        armed_until = self._wake_segment(audio, armed_until, stats)
                    else:
                        wlog(f"{stats}  too short, skipped")
                    voiced = 0
                    peak = 0.0
            elif speech:
                seg = pre + [x]
                pre = []
                voiced = 1
                silent = 0
                peak = rms
            else:
                pre.append(x)
                if len(pre) > 10:
                    pre.pop(0)
            if armed_until and time.time() > armed_until and not seg:
                armed_until = 0.0
                emit({"wake": "timeout"})

    def _wake_segment(self, audio, armed_until: float, stats: str = "") -> float:
        if self.rec is not None:                 # hold-to-talk is in use: it wins
            wlog(f"{stats}  skipped (hold-to-talk in use)")
            return armed_until
        t = time.perf_counter()
        with self.eng_lock:
            try:
                text = clean(self.eng.text(audio).strip())
            except Exception as e:  # noqa
                wlog(f"{stats}  transcription failed: {type(e).__name__}")
                return armed_until
        secs = time.perf_counter() - t
        if not text:
            wlog(f"{stats}  no words ({secs:.2f}s)")
            return armed_until
        if armed_until and self.wake_on and time.time() <= armed_until + 1.0:
            wlog(f"{stats}  COMMAND after the wake word: \"{first_words(text)}\" ({secs:.2f}s)")
            emit({"wake_cmd": text, "heard": text})
            return 0.0
        rest = after_wake_word(text, self.wake_word) if self.wake_on else None
        if rest is None:
            if self.notes_on:                   # note-taker mode: everything that is not a command is a note
                wlog(f"{stats}  note ({len(text.split())} words, {secs:.2f}s)")
                emit({"note": text, "at": time.time()})
                return armed_until
            wlog(f"{stats}  ignored, no wake word: \"{first_words(text)}\" ({secs:.2f}s)")
            return armed_until
        if rest:
            wlog(f"{stats}  COMMAND: \"{first_words(text)}\" ({secs:.2f}s)")
            emit({"wake_cmd": clean(rest), "heard": text})
            return 0.0
        wlog(f"{stats}  ARMED: \"{first_words(text)}\" ({secs:.2f}s)")
        emit({"wake": "armed"})
        return time.time() + 7.0


def clean(text: str) -> str:
    t = (text or "").strip()
    if re.fullmatch(r"[\s.,!?]*(thank you|thanks for watching|you)[.!]?", t, re.I):
        return ""                                     # Whisper's words for silence
    return t


def after_wake_word(text: str, word: str) -> str | None:
    """"Claude, open Spotify." -> "open Spotify."; "Claude." -> ""; anything else -> None."""
    variants = WAKE_VARIANTS.get(word, {word})
    tokens = list(re.finditer(r"[A-Za-z']+", text))
    for i, m in enumerate(tokens[:4]):
        w = m.group(0).lower()
        if w in variants or (len(word) >= 5 and _close(w, word)):
            if all(t.group(0).lower() in LEADERS for t in tokens[:i]):
                return text[m.end():].lstrip(" ,.!?-:;").strip()
        if w not in LEADERS:
            break
    return None


def _close(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] <= 1


def read_wav(path: str):
    import numpy as np
    with wave.open(path, "rb") as f:
        n, ch, sw, rate = f.getnframes(), f.getnchannels(), f.getsampwidth(), f.getframerate()
        raw = f.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16 if sw == 2 else np.uint8).astype(np.float32)
    a = a / 32768.0 if sw == 2 else (a - 128) / 128.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    if rate != SR:
        idx = np.arange(0, len(a), rate / SR)
        a = np.interp(idx, np.arange(len(a)), a).astype(np.float32)
    return a.astype(np.float32)


def check() -> int:
    """--check: can this build load everything speech needs? (No model, no microphone.) One JSON line on stdout."""
    out = {"ok": False}
    try:
        import engine
        engine._stub_pyav()
        import numpy  # noqa: F401
        import sounddevice
        out["mics"] = sum(1 for d in sounddevice.query_devices() if d.get("max_input_channels", 0) > 0)
        import ctranslate2
        out["cpu"] = "ctranslate2 " + ctranslate2.__version__
        from faster_whisper import WhisperModel  # noqa: F401
        from faster_whisper.vad import get_speech_timestamps, VadOptions
        get_speech_timestamps(numpy.zeros(16000, numpy.float32), VadOptions())
        out["vad"] = True
        try:
            import openvino
            import openvino_genai  # noqa: F401
            out["gpu"] = openvino.Core().available_devices
        except Exception as e:  # noqa
            out["gpu"] = f"unavailable: {type(e).__name__}: {e}"
        out["ok"] = True
    except Exception as e:  # noqa
        out["error"] = f"{type(e).__name__}: {e}"
    emit(out)
    return 0 if out["ok"] else 1


def main() -> int:
    if "--check" in sys.argv:
        return check()
    try:
        from engine import load_engine
        t = time.perf_counter()
        eng = load_engine(os.environ.get("CLAUDEHANDS_ASR_ENGINE", "auto"),
                          os.environ.get("CLAUDEHANDS_ASR_GPU_MODEL", "large-v3-turbo"),
                          os.environ.get("CLAUDEHANDS_ASR_CPU_MODEL", "base.en"))
    except Exception as exc:  # noqa
        emit({"error": f"speech engine failed to start: {type(exc).__name__}: {exc}"})
        return 1
    sp = Speech(eng)
    emit({"ready": True, "engine": eng.label, "load_s": round(time.perf_counter() - t, 2)})

    def warm_loop():          # keep the model paged in, so the first command after a quiet spell is not slow
        while True:
            time.sleep(120)
            if hasattr(eng, "warm") and sp.eng_lock.acquire(blocking=False):
                try:
                    eng.warm()
                except Exception:
                    pass
                finally:
                    sp.eng_lock.release()
    threading.Thread(target=warm_loop, daemon=True).start()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        cmd = msg.get("cmd")
        try:
            if cmd == "start":
                sp.start()
            elif cmd == "stop":
                threading.Thread(target=sp.stop, args=(msg.get("id"),), daemon=True).start()
            elif cmd == "cancel":
                sp.cancel()
            elif cmd == "wake":
                sp.set_wake(bool(msg.get("on")), str(msg.get("word") or "claude"))
            elif cmd == "notes":
                sp.set_notes(bool(msg.get("on")))
            elif cmd == "keep_open":
                sp.keep_open = float(msg.get("seconds", 300))
            elif cmd == "file":
                sp.transcribe(read_wav(msg["path"]), msg.get("id"))
            elif cmd in ("wake_file", "notes_file"):
                a = read_wav(msg["path"])
                if cmd == "notes_file":
                    sp.notes_on = True
                else:
                    sp.wake_on = True
                for k in range(0, len(a), BLOCK):
                    sp.wake_q.put(a[k:k + BLOCK])
                    time.sleep(0.002)
                silence = sp.np.zeros(BLOCK, sp.np.float32)
                for _ in range(40):
                    sp.wake_q.put(silence)
            elif cmd == "quit":
                break
        except Exception as e:  # noqa
            emit({"warn": f"{cmd}: {type(e).__name__}: {e}"})
    sp.close_mic()
    return 0


if __name__ == "__main__":
    sys.exit(main())
