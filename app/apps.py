"""The apps on this computer (the Start menu's list), matching a spoken name to one, and opening it.

The list comes from PowerShell's Get-StartApps (about 2 s), cached in apps.json and refreshed in the
background at start, so opening an app never waits for it. Every Start menu app, classic or Store,
opens the same way: shell:AppsFolder\\<AppID>.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import threading
import time

from . import paths

NO_WINDOW = 0x08000000

# What people say -> what the Start menu calls it. Used only when the target is installed.
ALIASES = {
    "chrome": "Google Chrome", "google": "Google Chrome", "google chrome": "Google Chrome",
    "edge": "Microsoft Edge", "word": "Word", "microsoft word": "Word", "excel": "Excel",
    "microsoft excel": "Excel", "powerpoint": "PowerPoint", "power point": "PowerPoint", "outlook": "Outlook",
    "mail": "Outlook", "email": "Outlook", "teams": "Microsoft Teams", "onenote": "OneNote",
    "vs code": "Visual Studio Code", "vscode": "Visual Studio Code", "code": "Visual Studio Code",
    "file explorer": "File Explorer", "explorer": "File Explorer", "files": "File Explorer",
    "my files": "File Explorer", "terminal": "Terminal", "command prompt": "Command Prompt",
    "settings": "Settings", "calculator": "Calculator", "notepad": "Notepad", "note pad": "Notepad",
    "paint": "Paint", "spotify": "Spotify", "discord": "Discord", "obsidian": "Obsidian", "claude": "Claude",
    "task manager": "Task Manager", "snipping tool": "Snipping Tool", "camera": "Camera", "photos": "Photos",
    "clock": "Clock", "calendar": "Calendar", "store": "Microsoft Store", "microsoft store": "Microsoft Store",
    "blender": "Blender", "anki": "Anki",
}
FILLER = re.compile(r"\b(the|app|application|program|my)\b")


def _norm(s: str) -> str:
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = FILLER.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


class Apps:
    def __init__(self):
        self._lock = threading.Lock()
        self.items: list[dict] = paths.load_json(paths.apps_path(), {}).get("apps", []) if os.path.exists(paths.apps_path()) else []
        self.refreshed = 0.0

    # ---------------------------------------------------------------- the list ---
    def refresh_async(self):
        threading.Thread(target=self.refresh, name="apps-refresh", daemon=True).start()

    def refresh(self) -> bool:
        if os.environ.get("CLAUDEHANDS_TEST_APPS"):
            raw = json.loads(os.environ["CLAUDEHANDS_TEST_APPS"])
        else:
            cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                   "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"]
            try:
                p = subprocess.run(cmd, capture_output=True, timeout=40, creationflags=NO_WINDOW)
                raw = json.loads(p.stdout.decode("utf-8", "replace") or "[]")
            except Exception as e:  # noqa
                paths.log(f"apps: could not list the Start menu ({e!r})")
                return False
        if isinstance(raw, dict):
            raw = [raw]
        items = [{"name": str(r.get("Name") or "").strip(), "id": str(r.get("AppID") or "").strip()} for r in raw]
        items = [i for i in items if i["name"] and i["id"] and not self._junk(i)]
        seen, uniq = set(), []
        for i in sorted(items, key=lambda i: i["name"].lower()):
            if i["name"].lower() not in seen:
                seen.add(i["name"].lower())
                uniq.append(i)
        with self._lock:
            self.items = uniq
            self.refreshed = time.time()
        paths.save_json(paths.apps_path(), {"apps": uniq, "at": time.time()})
        return True

    @staticmethod
    def _junk(i: dict) -> bool:
        n = i["name"].lower()
        idl = i["id"].lower()
        if idl.endswith((".url", ".txt", ".chm", ".html", ".htm", ".pdf")) and not idl.startswith("http"):
            return True
        return any(w in n for w in ("uninstall", "readme", "documentation", "release notes", "help and support",
                                    "license", "website"))

    def names(self) -> list[str]:
        with self._lock:
            return [i["name"] for i in self.items]

    # ---------------------------------------------------------------- matching ---
    def find(self, spoken: str, strict: bool = False) -> dict | None:
        """The installed app a spoken name means, or None. strict=True (the instant path) only accepts a
        clear match; Claude passes exact names, so a loose match there is fine."""
        want = _norm(spoken)
        if not want:
            return None
        with self._lock:
            items = list(self.items)
        by_norm = {_norm(i["name"]): i for i in items}
        if want in by_norm:
            return by_norm[want]
        alias = ALIASES.get(want)
        if alias and _norm(alias) in by_norm:
            return by_norm[_norm(alias)]
        # "spotify music" -> Spotify; "blender" -> "Blender 5.3": one name is the other plus words
        starts = [i for n, i in by_norm.items() if n.startswith(want + " ") or want.startswith(n + " ")]
        if len(starts) == 1:
            return starts[0]
        close = difflib.get_close_matches(want, list(by_norm), n=2, cutoff=0.88 if strict else 0.72)
        if close and (len(close) == 1 or difflib.SequenceMatcher(None, want, close[0]).ratio()
                      - difflib.SequenceMatcher(None, want, close[1]).ratio() > 0.06):
            return by_norm[close[0]]
        return None

    # ------------------------------------------------------------------ opening ---
    @staticmethod
    def launch(app: dict) -> bool:
        if os.environ.get("CLAUDEHANDS_TEST_NO_LAUNCH"):
            paths.log(f"(test) would open {app['name']}")
            return True
        try:
            os.startfile("shell:AppsFolder\\" + app["id"])  # noqa: S606 - an installed Start menu app
            return True
        except Exception as e:  # noqa
            paths.log(f"apps: could not open {app['name']}: {e!r}")
            try:
                subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app["id"]], creationflags=NO_WINDOW)
                return True
            except Exception:
                return False


KNOWN_FOLDERS = {
    "downloads": "Downloads", "download": "Downloads", "documents": "Documents", "docs": "Documents",
    "desktop": "Desktop", "pictures": "Pictures", "photos": "Pictures", "music": "Music", "videos": "Videos",
}
SHELL_FOLDERS = {"this pc": "shell:MyComputerFolder", "recycle bin": "shell:RecycleBinFolder"}
USER_FOLDERS: dict[str, str] = {}      # from settings: {"name": "C:\\path"} (e.g. a notes vault)


def open_folder(path: str) -> str | None:
    """Opens a folder in File Explorer. Returns the name shown to the user, or None if it is not a folder."""
    from . import winapi
    key = _norm(path).replace(" folder", "")
    target = None
    if key in KNOWN_FOLDERS:
        target = winapi.known_folder(KNOWN_FOLDERS[key])
    elif key in SHELL_FOLDERS:
        target = SHELL_FOLDERS[key]
    elif key == "home":
        target = os.path.expanduser("~")
    else:
        for name, p in USER_FOLDERS.items():
            if _norm(name) == key:
                target = p
        if target is None:
            p = os.path.expandvars(os.path.expanduser(path.strip().strip('"')))
            if not os.path.isdir(p):
                return None
            target = p
    if os.environ.get("CLAUDEHANDS_TEST_NO_LAUNCH"):
        return path
    try:
        subprocess.Popen(["explorer.exe", target], creationflags=NO_WINDOW)
        return path
    except Exception:
        return None


def open_path(path: str) -> str | None:
    """Opens any file, folder or program with its default app. Returns its name, or None if it does not exist."""
    p = os.path.expandvars(os.path.expanduser((path or "").strip().strip('"')))
    if not p or not os.path.exists(p):
        return None
    if os.environ.get("CLAUDEHANDS_TEST_NO_LAUNCH"):
        return os.path.basename(p.rstrip("\\/")) or p
    try:
        os.startfile(p)  # noqa: S606 - opened on the user's instruction, as the user
        return os.path.basename(p.rstrip("\\/")) or p
    except Exception as e:  # noqa
        paths.log(f"apps: could not open a path: {e!r}")
        return None


URL_SCHEMES = ("http", "https", "mailto", "ms-settings", "spotify", "steam", "discord", "msteams", "zoommtg",
               "ms-windows-store", "ms-clock", "ms-photos", "ms-screenclip", "outlookcal", "slack", "obsidian", "vscode")


def open_url(url: str) -> bool:
    """Web pages and app links (ms-settings:bluetooth, spotify:search:..., mailto:...). Never file:, script
    or data links."""
    url = (url or "").strip()
    m = re.match(r"^([a-z][a-z0-9+.-]*):", url, re.I)
    if not m or m.group(1).lower() not in URL_SCHEMES or re.search(r"\s", url):
        return False
    if os.environ.get("CLAUDEHANDS_TEST_NO_LAUNCH"):
        return True
    try:
        os.startfile(url)  # noqa: S606 - a vetted link scheme
        return True
    except Exception:
        return False
