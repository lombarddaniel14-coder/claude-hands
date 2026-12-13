"""Where Claude Hands keeps things.

Everything lives in C:\\Users\\<you>\\.claudehands: a plain folder in the profile, outside OneDrive
and outside AppData (a new AppData folder made from some launchers lands in private storage on
this machine).

    settings.json     settings (also: user_name, speech_python, speech_models, folders)
    history.jsonl     every command: what you said, what it did, how long it took
    apps.json         the Start menu's app list (refreshed in the background)
    asr\\             the speech worker's logs (wake.log: what the wake-word listener decided)
    logs\\app.log     what happened, newest at the bottom

Tests point CLAUDEHANDS_HOME at a throwaway folder.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import threading

_lock = threading.Lock()


def home() -> str:
    return os.environ.get("CLAUDEHANDS_HOME") or os.path.join(os.path.expanduser("~"), ".claudehands")


def settings_path() -> str:
    return os.path.join(home(), "settings.json")


def history_path() -> str:
    return os.path.join(home(), "history.jsonl")


def apps_path() -> str:
    return os.path.join(home(), "apps.json")


def log_path() -> str:
    return os.path.join(home(), "logs", "app.log")


def app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.join(sys._MEIPASS, "app")  # type: ignore[attr-defined]
    return os.path.dirname(os.path.abspath(__file__))


def install_dir() -> str:
    """The folder the exe sits in (packaged), or the project folder (from source)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(app_dir())


def asr_script() -> str:
    """The speech worker. Packaged: beside the exe (asr\\asr_worker.py). From source: the project's asr\\."""
    return os.path.join(install_dir(), "asr", "asr_worker.py")


def speech_python(settings: dict | None = None) -> str:
    """The Python environment the speech worker runs in (requirements-speech.txt). A setting, so an
    existing Whisper environment can be reused; default %USERPROFILE%\\.claudehands\\speech-venv."""
    p = os.environ.get("CLAUDEHANDS_SPEECH_PYTHON") or (settings or {}).get("speech_python")
    return p or os.path.join(home(), "speech-venv", "Scripts", "python.exe")


def bundled_speech() -> str:
    """The speech worker as its own program: a release (the Setup) ships it in speech\\ beside the
    exe, so speech works with no Python installed."""
    return os.path.join(install_dir(), "speech", "Claude Hands Speech.exe")


def speech_command(settings: dict | None = None) -> list[str] | None:
    """How to start the speech worker, or None when there is no way (speech stays off).
    A Python speech environment set in settings comes first, then the packaged worker, then the
    default environment (%USERPROFILE%\\.claudehands\\speech-venv)."""
    script = asr_script()
    chosen = os.environ.get("CLAUDEHANDS_SPEECH_PYTHON") or (settings or {}).get("speech_python")
    if chosen and os.path.isfile(chosen) and os.path.isfile(script):
        return [chosen, "-u", script]
    if os.path.isfile(bundled_speech()):
        return [bundled_speech()]
    py = speech_python(settings)
    if os.path.isfile(py) and os.path.isfile(script):
        return [py, "-u", script]
    return None


def speech_models(settings: dict | None = None) -> str:
    """Where speech models are kept (and downloaded to the first time)."""
    p = os.environ.get("CLAUDEHANDS_SPEECH_MODELS") or (settings or {}).get("speech_models")
    return p or os.path.join(home(), "models")


def load_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, type(default)) else default
    except Exception:
        return default


def save_json(path: str, data) -> bool:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path)
        return True
    except Exception as e:  # noqa
        log(f"could not save {os.path.basename(path)}: {e!r}")
        return False


def trace(text: str):
    """Breadcrumbs (logs\\trace.log, small, rotating): what ran just before a crash. Never what was said."""
    try:
        p = os.path.join(home(), "logs", "trace.log")
        with _lock:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if os.path.exists(p) and os.path.getsize(p) > 300_000:
                os.replace(p, p[:-4] + ".old.log")
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"{dt.datetime.now():%H:%M:%S.%f}"[:-3] + f" [{threading.current_thread().name}] {text}\n")
    except Exception:
        pass


def log(text: str):
    try:
        p = log_path()
        with _lock:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if os.path.exists(p) and os.path.getsize(p) > 1_000_000:
                os.replace(p, p[:-4] + ".old.log")     # keep one older file, never grow without end
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
    except Exception:
        pass
