"""Everything Claude Hands does to the screen, straight through Win32 (ctypes): no helper programs,
so nothing waits on a process start.

Coordinates are PHYSICAL screen pixels everywhere (the process is per-monitor DPI aware): on this
laptop the screen is 1920x1200 even though Windows shows 1280x800 at 150%.

Windows that tile flush: a modern window's GetWindowRect includes an invisible resize border
(~7 px at 100%), so snapping uses the visible frame (DWM extended frame bounds) and adds the border
back when placing the window.
"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

# Physical pixels everywhere. Qt sets the same mode later; if it is already set this call just fails.
try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # PER_MONITOR_AWARE_V2
except Exception:
    pass

ULONG_PTR = ctypes.c_size_t
LONG_PTR = ctypes.c_ssize_t
HWND = wt.HWND

# ------------------------------------------------------------------ signatures ---
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, HWND, wt.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(wt.RECT), wt.LPARAM)


def _sig(fn, res, *args):
    fn.restype = res
    fn.argtypes = list(args)
    return fn


_sig(user32.EnumWindows, wt.BOOL, WNDENUMPROC, wt.LPARAM)
_sig(user32.IsWindow, wt.BOOL, HWND)
_sig(user32.IsWindowVisible, wt.BOOL, HWND)
_sig(user32.IsIconic, wt.BOOL, HWND)
_sig(user32.IsZoomed, wt.BOOL, HWND)
_sig(user32.GetWindowTextLengthW, ctypes.c_int, HWND)
_sig(user32.GetWindowTextW, ctypes.c_int, HWND, wt.LPWSTR, ctypes.c_int)
_sig(user32.GetClassNameW, ctypes.c_int, HWND, wt.LPWSTR, ctypes.c_int)
_sig(user32.GetWindowLongPtrW, LONG_PTR, HWND, ctypes.c_int)
_sig(user32.SetWindowLongPtrW, LONG_PTR, HWND, ctypes.c_int, LONG_PTR)
_sig(user32.GetWindow, HWND, HWND, wt.UINT)
_sig(user32.GetAncestor, HWND, HWND, wt.UINT)
_sig(user32.GetWindowRect, wt.BOOL, HWND, ctypes.POINTER(wt.RECT))
_sig(user32.GetWindowThreadProcessId, wt.DWORD, HWND, ctypes.POINTER(wt.DWORD))
_sig(user32.GetForegroundWindow, HWND)
_sig(user32.SetForegroundWindow, wt.BOOL, HWND)
_sig(user32.BringWindowToTop, wt.BOOL, HWND)
_sig(user32.SwitchToThisWindow, None, HWND, wt.BOOL)
_sig(user32.ShowWindow, wt.BOOL, HWND, ctypes.c_int)
_sig(user32.SetWindowPos, wt.BOOL, HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT)
_sig(user32.PostMessageW, wt.BOOL, HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
_sig(user32.AttachThreadInput, wt.BOOL, wt.DWORD, wt.DWORD, wt.BOOL)
_sig(user32.MonitorFromWindow, wt.HMONITOR, HWND, wt.DWORD)
_sig(user32.MonitorFromPoint, wt.HMONITOR, wt.POINT, wt.DWORD)
_sig(user32.EnumDisplayMonitors, wt.BOOL, wt.HDC, ctypes.c_void_p, MONITORENUMPROC, wt.LPARAM)
_sig(user32.GetAsyncKeyState, ctypes.c_short, ctypes.c_int)
_sig(user32.MapVirtualKeyW, wt.UINT, wt.UINT, wt.UINT)
_sig(user32.VkKeyScanW, ctypes.c_short, wt.WCHAR)
_sig(user32.GetSystemMetrics, ctypes.c_int, ctypes.c_int)
_sig(user32.GetCursorPos, wt.BOOL, ctypes.POINTER(wt.POINT))
_sig(user32.OpenClipboard, wt.BOOL, HWND)
_sig(user32.CloseClipboard, wt.BOOL)
_sig(user32.EmptyClipboard, wt.BOOL)
_sig(user32.GetClipboardData, wt.HANDLE, wt.UINT)
_sig(user32.SetClipboardData, wt.HANDLE, wt.UINT, wt.HANDLE)
_sig(user32.IsClipboardFormatAvailable, wt.BOOL, wt.UINT)
_sig(user32.GetClipboardSequenceNumber, wt.DWORD)
_sig(user32.CountClipboardFormats, ctypes.c_int)
_sig(user32.SetWindowDisplayAffinity, wt.BOOL, HWND, wt.DWORD)
_sig(user32.PeekMessageW, wt.BOOL, ctypes.c_void_p, HWND, wt.UINT, wt.UINT, wt.UINT)
_sig(user32.GetWindowPlacement, wt.BOOL, HWND, ctypes.c_void_p)
_sig(user32.SetWindowPlacement, wt.BOOL, HWND, ctypes.c_void_p)
_sig(user32.AllowSetForegroundWindow, wt.BOOL, wt.DWORD)
_sig(kernel32.GetCurrentThreadId, wt.DWORD)
_sig(kernel32.GetCurrentProcessId, wt.DWORD)
_sig(kernel32.OpenProcess, wt.HANDLE, wt.DWORD, wt.BOOL, wt.DWORD)
_sig(kernel32.CloseHandle, wt.BOOL, wt.HANDLE)
_sig(kernel32.QueryFullProcessImageNameW, wt.BOOL, wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD))
_sig(kernel32.GlobalAlloc, wt.HGLOBAL, wt.UINT, ctypes.c_size_t)
_sig(kernel32.GlobalLock, wt.LPVOID, wt.HGLOBAL)
_sig(kernel32.GlobalUnlock, wt.BOOL, wt.HGLOBAL)
_sig(kernel32.GlobalFree, wt.HGLOBAL, wt.HGLOBAL)
_sig(dwmapi.DwmGetWindowAttribute, ctypes.c_long, HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD)


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]


_sig(user32.GetMonitorInfoW, wt.BOOL, wt.HMONITOR, ctypes.POINTER(MONITORINFO))


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [("length", wt.UINT), ("flags", wt.UINT), ("showCmd", wt.UINT),
                ("ptMinPosition", wt.POINT), ("ptMaxPosition", wt.POINT), ("rcNormalPosition", wt.RECT)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wt.DWORD), ("u", _INPUTUNION)]


_sig(user32.SendInput, wt.UINT, wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int)

# ------------------------------------------------------------------- constants ---
GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, WS_EX_NOACTIVATE = 0x80, 0x40000, 0x08000000
WS_EX_TRANSPARENT, WS_EX_LAYERED = 0x20, 0x80000
GW_OWNER = 4
SW_MAXIMIZE, SW_MINIMIZE, SW_RESTORE, SW_SHOWNOACTIVATE, SW_SHOWMINNOACTIVE = 3, 6, 9, 4, 7
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x1, 0x2, 0x4, 0x10, 0x20
WM_CLOSE = 0x0010
MONITOR_DEFAULTTONEAREST, MONITOR_DEFAULTTOPRIMARY = 2, 1
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE, KEYEVENTF_SCANCODE = 0x1, 0x2, 0x4, 0x8
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x1, 0x2, 0x4
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP, MOUSEEVENTF_WHEEL = 0x8, 0x10, 0x800
MOUSEEVENTF_VIRTUALDESK, MOUSEEVENTF_ABSOLUTE = 0x4000, 0x8000
CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002
WDA_EXCLUDEFROMCAPTURE = 0x11
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79

VK_SHIFT, VK_CONTROL, VK_MENU, VK_LWIN, VK_RWIN = 0x10, 0x11, 0x12, 0x5B, 0x5C
VK_LSHIFT, VK_RSHIFT, VK_LCONTROL, VK_RCONTROL, VK_LMENU, VK_RMENU = 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5
VK_RETURN, VK_TAB, VK_ESCAPE = 0x0D, 0x09, 0x1B
VK_MASK = 0xE8          # unassigned: pressed while Alt is held so letting go of Alt does not open a menu

SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Windows.UI.Core.CoreWindow",
                "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland", "XamlExplorerHostIslandWindow"}
SKIP_TITLES = {"Program Manager", "Windows Input Experience", "Microsoft Text Input Application",
               "Setup", "Windows Shell Experience Host"}

# Friendly names for common programs, by exe.
APP_NAMES = {
    "chrome": "Google Chrome", "msedge": "Microsoft Edge", "firefox": "Firefox", "brave": "Brave",
    "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint", "outlook": "Outlook", "olk": "Outlook",
    "onenote": "OneNote", "ms-teams": "Microsoft Teams", "teams": "Microsoft Teams", "explorer": "File Explorer",
    "code": "Visual Studio Code", "notepad": "Notepad", "spotify": "Spotify", "discord": "Discord",
    "obsidian": "Obsidian", "claude": "Claude", "windowsterminal": "Terminal", "wt": "Terminal",
    "cmd": "Command Prompt", "powershell": "Windows PowerShell", "pwsh": "PowerShell", "taskmgr": "Task Manager",
    "slack": "Slack", "zoom": "Zoom", "vlc": "VLC media player", "blender": "Blender", "anki": "Anki",
    "systemsettings": "Settings", "calculatorapp": "Calculator", "photos": "Photos", "mspaint": "Paint",
    "snippingtool": "Snipping Tool", "whatsapp": "WhatsApp", "telegram": "Telegram", "steam": "Steam",
}
OWN_PID = os.getpid()


# ------------------------------------------------------------------ small helpers ---
def _text(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _class(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def pid_of(hwnd) -> int:
    pid = wt.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


_exe_cache: dict[int, str] = {}


def exe_of_pid(pid: int) -> str:
    if pid in _exe_cache:
        return _exe_cache[pid]
    name = ""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if h:
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wt.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                name = os.path.basename(buf.value)
        finally:
            kernel32.CloseHandle(h)
    if len(_exe_cache) > 500:
        _exe_cache.clear()
    _exe_cache[pid] = name
    return name


def app_name(exe: str, title: str) -> str:
    stem = os.path.splitext(exe)[0].lower()
    if stem == "applicationframehost":          # a Store app: its title is its name
        return title.split(" - ")[-1].strip() or "App"
    if stem in APP_NAMES:
        return APP_NAMES[stem]
    if stem:
        return stem[:1].upper() + stem[1:]
    return "App"


def window_rect(hwnd) -> tuple[int, int, int, int]:
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def frame_rect(hwnd) -> tuple[int, int, int, int]:
    """The visible frame (without the invisible resize border)."""
    r = wt.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(r), ctypes.sizeof(r)) == 0:
        return r.left, r.top, r.right - r.left, r.bottom - r.top
    return window_rect(hwnd)


def is_cloaked(hwnd) -> bool:
    v = wt.DWORD(0)
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(v), ctypes.sizeof(v)) == 0:
        return v.value != 0
    return False


def exstyle(hwnd) -> int:
    return int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))


# --------------------------------------------------------------------- monitors ---
def monitors() -> list[dict]:
    """[{index, x, y, w, h, work:(x,y,w,h), primary}] in physical pixels, primary first."""
    out = []

    def cb(hmon, hdc, lprc, lparam):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            m, w = mi.rcMonitor, mi.rcWork
            out.append({"handle": int(hmon), "x": m.left, "y": m.top, "w": m.right - m.left, "h": m.bottom - m.top,
                        "work": (w.left, w.top, w.right - w.left, w.bottom - w.top), "primary": bool(mi.dwFlags & 1)})
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
    out.sort(key=lambda m: (not m["primary"], m["x"], m["y"]))
    for i, m in enumerate(out):
        m["index"] = i + 1
    return out


def monitor_of(hwnd) -> dict:
    h = int(user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST) or 0)
    mons = monitors()
    for m in mons:
        if m["handle"] == h:
            return m
    return mons[0] if mons else {"index": 1, "x": 0, "y": 0, "w": 1920, "h": 1080, "work": (0, 0, 1920, 1040), "primary": True}


def monitor_at(x: int, y: int) -> dict:
    for m in monitors():
        if m["x"] <= x < m["x"] + m["w"] and m["y"] <= y < m["y"] + m["h"]:
            return m
    return monitors()[0]


# ---------------------------------------------------------------------- windows ---
def is_app_window(hwnd) -> bool:
    if not user32.IsWindowVisible(hwnd) or is_cloaked(hwnd):
        return False
    ex = exstyle(hwnd)
    owner = user32.GetWindow(hwnd, GW_OWNER)
    if (ex & WS_EX_TOOLWINDOW) and not (ex & WS_EX_APPWINDOW):
        return False
    if owner and not (ex & WS_EX_APPWINDOW):
        return False
    if _class(hwnd) in SKIP_CLASSES:
        return False
    title = _text(hwnd)
    if not title.strip() or title in SKIP_TITLES:
        return False
    _x, _y, w, h = window_rect(hwnd)
    if (w <= 1 or h <= 1) and not user32.IsIconic(hwnd):
        return False
    return True


def list_windows(include_own: bool = False) -> list[dict]:
    """Top-level app windows, front to back."""
    hwnds = []

    def cb(hwnd, _lp):
        hwnds.append(hwnd)
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    out = []
    for hwnd in hwnds:
        try:
            if not is_app_window(hwnd):
                continue
            pid = pid_of(hwnd)
            if pid == OWN_PID and not include_own:
                continue
            out.append(describe(hwnd, pid))
        except Exception:
            continue
    return out


def describe(hwnd, pid: int | None = None) -> dict:
    pid = pid if pid is not None else pid_of(hwnd)
    exe = exe_of_pid(pid)
    title = _text(hwnd)
    state = "minimized" if user32.IsIconic(hwnd) else "maximized" if user32.IsZoomed(hwnd) else "normal"
    rect = frame_rect(hwnd) if state != "minimized" else (0, 0, 0, 0)
    mon = monitor_of(hwnd)
    return {"hwnd": int(hwnd), "title": title, "exe": exe, "app": app_name(exe, title), "pid": pid,
            "rect": rect, "state": state, "screen": mon["index"]}


def foreground() -> int:
    return int(user32.GetForegroundWindow() or 0)


def root_of(hwnd) -> int:
    r = user32.GetAncestor(hwnd, 3)        # GA_ROOTOWNER
    return int(r or hwnd or 0)


def ensure_message_queue():
    """AttachThreadInput needs the calling thread to have a message queue; a plain Python thread has none
    until it touches one."""
    msg = ctypes.create_string_buffer(64)
    user32.PeekMessageW(msg, None, 0, 0, 0)


def force_foreground(hwnd, timeout: float = 0.6) -> bool:
    """Bring a window to the front even when this process is in the background. Windows refuses a plain
    SetForegroundWindow from a background process; sharing the front window's input state lifts that."""
    hwnd = int(hwnd)
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if foreground() == hwnd:
        return True
    ensure_message_queue()
    me = kernel32.GetCurrentThreadId()
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    if fg_tid and fg_tid != me:
        attached = bool(user32.AttachThreadInput(me, fg_tid, True))
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(me, fg_tid, False)
    end = time.time() + timeout
    tried_switch = False
    while time.time() < end:
        if foreground() == hwnd:
            return True
        if not tried_switch and time.time() > end - timeout / 2:
            user32.SwitchToThisWindow(hwnd, True)
            tried_switch = True
        time.sleep(0.02)
    return foreground() == hwnd


def placement(hwnd) -> WINDOWPLACEMENT:
    wp = WINDOWPLACEMENT()
    wp.length = ctypes.sizeof(WINDOWPLACEMENT)
    user32.GetWindowPlacement(hwnd, ctypes.byref(wp))
    return wp


def set_placement(hwnd, wp: WINDOWPLACEMENT) -> bool:
    wp.length = ctypes.sizeof(WINDOWPLACEMENT)
    return bool(user32.SetWindowPlacement(hwnd, ctypes.byref(wp)))


def place_frame(hwnd, x: int, y: int, w: int, h: int, activate: bool = False) -> tuple[int, int, int, int]:
    """Put a window's VISIBLE frame at x,y,w,h. Un-maximizes first. Returns the frame it ended at."""
    if user32.IsIconic(hwnd) or user32.IsZoomed(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE if activate else SW_SHOWNOACTIVATE)
        time.sleep(0.05)
    ox, oy, ow, oh = window_rect(hwnd)
    fx, fy, fw, fh = frame_rect(hwnd)
    left, top = fx - ox, fy - oy                      # invisible border on each side
    right, bottom = (ox + ow) - (fx + fw), (oy + oh) - (fy + fh)
    flags = SWP_NOZORDER | (0 if activate else SWP_NOACTIVATE)
    user32.SetWindowPos(hwnd, None, int(x - left), int(y - top), int(w + left + right), int(h + top + bottom), flags)
    return frame_rect(hwnd)


SNAP = {
    "left": (0, 0, .5, 1), "right": (.5, 0, .5, 1), "top": (0, 0, 1, .5), "bottom": (0, .5, 1, .5),
    "top-left": (0, 0, .5, .5), "top-right": (.5, 0, .5, .5), "bottom-left": (0, .5, .5, .5),
    "bottom-right": (.5, .5, .5, .5), "left-third": (0, 0, 1 / 3, 1), "center-third": (1 / 3, 0, 1 / 3, 1),
    "middle-third": (1 / 3, 0, 1 / 3, 1), "right-third": (2 / 3, 0, 1 / 3, 1), "left-two-thirds": (0, 0, 2 / 3, 1),
    "right-two-thirds": (1 / 3, 0, 2 / 3, 1), "full": (0, 0, 1, 1), "center": (.15, .1, .7, .8),
}
SNAP_ALIASES = {"left half": "left", "right half": "right", "top half": "top", "bottom half": "bottom",
                "upper left": "top-left", "upper right": "top-right", "lower left": "bottom-left",
                "lower right": "bottom-right", "middle": "center", "centre": "center", "fill": "full",
                "whole screen": "full", "middle third": "center-third", "top left": "top-left",
                "top right": "top-right", "bottom left": "bottom-left", "bottom right": "bottom-right",
                "left third": "left-third", "right third": "right-third", "center third": "center-third",
                "left two thirds": "left-two-thirds", "right two thirds": "right-two-thirds"}


def snap_rect(where: str, mon: dict) -> tuple[int, int, int, int] | None:
    key = SNAP_ALIASES.get(where.strip().lower(), where.strip().lower()).replace(" ", "-")
    if key not in SNAP:
        return None
    fx, fy, fw, fh = SNAP[key]
    wx, wy, ww, wh = mon["work"]
    x0, y0 = wx + round(fx * ww), wy + round(fy * wh)
    x1, y1 = wx + round((fx + fw) * ww), wy + round((fy + fh) * wh)
    return x0, y0, x1 - x0, y1 - y0


def maximize(hwnd):
    user32.ShowWindow(hwnd, SW_MAXIMIZE)


def minimize(hwnd):
    user32.ShowWindow(hwnd, SW_SHOWMINNOACTIVE)


def restore(hwnd):
    user32.ShowWindow(hwnd, SW_RESTORE)


def close(hwnd):
    """Asks the window to close, like clicking its X: unsaved work still gets its "save?" question."""
    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)


def exclude_from_capture(hwnd) -> bool:
    """Screenshots (and screen shares) leave this window out, so Claude never sees its own overlay."""
    try:
        return bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def make_noactivate(hwnd):
    """Clicks and showing never take focus from the app you are working in."""
    ex = exstyle(hwnd)
    user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)


# ------------------------------------------------------------------------ input ---
def key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


MODIFIERS = (VK_LSHIFT, VK_RSHIFT, VK_LCONTROL, VK_RCONTROL, VK_LMENU, VK_RMENU, VK_LWIN, VK_RWIN)


def wait_modifiers_released(timeout: float = 1.5) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if not any(key_down(k) for k in MODIFIERS):
            return True
        time.sleep(0.02)
    return False


def _send(inputs: list[INPUT]) -> int:
    if not inputs:
        return 0
    arr = (INPUT * len(inputs))(*inputs)
    return int(user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)))


EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0x6F, 0x90,
            VK_RCONTROL, VK_RMENU, 0xAD, 0xAE, 0xAF, 0xB0, 0xB1, 0xB2, 0xB3}


def _key_input(vk: int, up: bool) -> INPUT:
    i = INPUT()
    i.type = INPUT_KEYBOARD
    i.ki.wVk = vk
    i.ki.wScan = user32.MapVirtualKeyW(vk, 0) & 0xFF
    i.ki.dwFlags = (KEYEVENTF_KEYUP if up else 0) | (KEYEVENTF_EXTENDEDKEY if vk in EXTENDED else 0)
    return i


def _unicode_input(code_unit: int, up: bool) -> INPUT:
    i = INPUT()
    i.type = INPUT_KEYBOARD
    i.ki.wVk = 0
    i.ki.wScan = code_unit
    i.ki.dwFlags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0)
    return i


def tap_mask_key():
    """Pressed while Right Alt is held for talking, so letting go of Alt does not open the app's menu bar."""
    _send([_key_input(VK_MASK, False), _key_input(VK_MASK, True)])


KEY_NAMES = {
    "ctrl": VK_CONTROL, "control": VK_CONTROL, "shift": VK_SHIFT, "alt": VK_MENU, "win": VK_LWIN,
    "windows": VK_LWIN, "super": VK_LWIN, "cmd": VK_CONTROL, "meta": VK_LWIN,
    "enter": VK_RETURN, "return": VK_RETURN, "tab": VK_TAB, "esc": VK_ESCAPE, "escape": VK_ESCAPE,
    "space": 0x20, "spacebar": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "insert": 0x2D,
    "home": 0x24, "end": 0x23, "pageup": 0x21, "pgup": 0x21, "pagedown": 0x22, "pgdn": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "printscreen": 0x2C, "menu": 0x5D,
    "apps": 0x5D, "capslock": 0x14, "numlock": 0x90,
    "volume_up": 0xAF, "volumeup": 0xAF, "volume_down": 0xAE, "volumedown": 0xAE, "mute": 0xAD,
    "volume_mute": 0xAD, "play_pause": 0xB3, "playpause": 0xB3, "play": 0xB3, "pause": 0xB3,
    "next": 0xB0, "next_track": 0xB0, "previous": 0xB1, "prev": 0xB1, "previous_track": 0xB1, "stop": 0xB2,
    "plus": 0xBB, "minus": 0xBD, "comma": 0xBC, "period": 0xBE, "dot": 0xBE, "slash": 0xBF,
    "semicolon": 0xBA, "quote": 0xDE, "backslash": 0xDC, "backtick": 0xC0, "bracketleft": 0xDB,
    "bracketright": 0xDD, "equals": 0xBB,
}
for _n in range(1, 25):
    KEY_NAMES[f"f{_n}"] = 0x6F + _n
MOD_VKS = {VK_CONTROL, VK_SHIFT, VK_MENU, VK_LWIN}
BLOCKED_COMBOS = {"ctrl+alt+delete", "ctrl+alt+del"}


def parse_combo(combo: str) -> list[int] | None:
    """"ctrl+shift+t" -> [VK_CONTROL, VK_SHIFT, 0x54]. None when a part is not a key."""
    combo = combo.strip().lower().replace(" ", "")
    if not combo or combo in BLOCKED_COMBOS:
        return None
    parts = [p for p in combo.replace("++", "+plus").split("+") if p]
    vks = []
    for p in parts:
        if p in KEY_NAMES:
            vks.append(KEY_NAMES[p])
        elif len(p) == 1:
            if "a" <= p <= "z" or "0" <= p <= "9":
                vks.append(ord(p.upper()))
            else:
                r = user32.VkKeyScanW(p)
                if r == -1:
                    return None
                if r & 0x100:
                    vks.append(VK_SHIFT)
                vks.append(r & 0xFF)
        else:
            return None
    return vks or None


def press_combo(combo: str, repeat: int = 1) -> bool:
    vks = parse_combo(combo)
    if not vks:
        return False
    mods = [v for v in vks if v in MOD_VKS]
    keys = [v for v in vks if v not in MOD_VKS] or []
    if not keys:                                   # "win" alone, "alt" alone
        keys, mods = mods[-1:], mods[:-1]
    for _ in range(max(1, min(int(repeat or 1), 50))):
        seq = [_key_input(m, False) for m in mods]
        for k in keys:
            seq += [_key_input(k, False), _key_input(k, True)]
        seq += [_key_input(m, True) for m in reversed(mods)]
        _send(seq)
        time.sleep(0.012)
    return True


def type_text(text: str, newline: str = "shift+enter", should_stop=lambda: False) -> int:
    """Types text into whatever has focus. Returns characters typed.
    newline: "enter" in editors (Word, Notepad); "shift+enter" elsewhere, so a line break in a chat box
    does not send the message."""
    typed = 0
    batch: list[INPUT] = []

    def flush():
        nonlocal batch
        if batch:
            _send(batch)
            batch = []
            time.sleep(0.003)

    for ch in text:
        if should_stop():
            break
        if ch == "\r":
            continue
        if ch == "\n":
            flush()
            press_combo(newline)
            typed += 1
            continue
        if ch == "\t":
            flush()
            press_combo("tab")
            typed += 1
            continue
        data = ch.encode("utf-16-le")
        for k in range(0, len(data), 2):
            cu = data[k] | (data[k + 1] << 8)
            batch += [_unicode_input(cu, False), _unicode_input(cu, True)]
        typed += 1
        if len(batch) >= 48:
            flush()
    flush()
    return typed


# ------------------------------------------------------------------------ mouse ---
def _abs_point(x: int, y: int) -> tuple[int, int]:
    vx, vy = user32.GetSystemMetrics(SM_XVIRTUALSCREEN), user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw, vh = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN), user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    return round((x - vx) * 65535 / max(1, vw - 1)), round((y - vy) * 65535 / max(1, vh - 1))


def _mouse(flags: int, x: int | None = None, y: int | None = None, data: int = 0) -> INPUT:
    i = INPUT()
    i.type = INPUT_MOUSE
    if x is not None and y is not None:
        ax, ay = _abs_point(x, y)
        i.mi.dx, i.mi.dy = ax, ay
        flags |= MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK
    i.mi.mouseData = ctypes.c_ulong(data & 0xFFFFFFFF).value
    i.mi.dwFlags = flags
    return i


def cursor() -> tuple[int, int]:
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def click(x: int, y: int, button: str = "left", double: bool = False):
    down, up = (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP) if button == "right" else (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP)
    _send([_mouse(0, x, y)])
    time.sleep(0.03)
    for _ in range(2 if double else 1):
        _send([_mouse(down, x, y), _mouse(up, x, y)])
        time.sleep(0.05)


def drag(x0: int, y0: int, x1: int, y1: int, steps: int = 24):
    _send([_mouse(0, x0, y0)])
    time.sleep(0.04)
    _send([_mouse(MOUSEEVENTF_LEFTDOWN, x0, y0)])
    time.sleep(0.08)
    for s in range(1, steps + 1):
        t = s / steps
        _send([_mouse(0, round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t))])
        time.sleep(0.012)
    time.sleep(0.06)
    _send([_mouse(MOUSEEVENTF_LEFTUP, x1, y1)])


def scroll(direction: str, amount: int = 5, at: tuple[int, int] | None = None):
    clicks = max(1, min(int(amount or 5), 40))
    delta = 120 if direction in ("up", "left") else -120
    if at:
        _send([_mouse(0, *at)])
    for _ in range(clicks):
        _send([_mouse(MOUSEEVENTF_WHEEL, data=delta)])
        time.sleep(0.01)


# -------------------------------------------------------------------- clipboard ---
def _open_clipboard(tries: int = 25) -> bool:
    for _ in range(tries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def get_clipboard_text() -> str | None:
    if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
        return None
    if not _open_clipboard():
        return None
    try:
        h = user32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return None
        p = kernel32.GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            kernel32.GlobalUnlock(h)
    finally:
        user32.CloseClipboard()


def set_clipboard_text(text: str) -> bool:
    data = (text or "").encode("utf-16-le") + b"\x00\x00"
    if not _open_clipboard():
        return False
    try:
        user32.EmptyClipboard()
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            return False
        p = kernel32.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        kernel32.GlobalUnlock(h)
        if not user32.SetClipboardData(CF_UNICODETEXT, h):
            kernel32.GlobalFree(h)
            return False
        return True
    finally:
        user32.CloseClipboard()


def clipboard_seq() -> int:
    return int(user32.GetClipboardSequenceNumber())


def copy_selection(timeout: float = 0.8) -> str | None:
    """The selected text in the window in front (Ctrl+C), with the clipboard's text put back after.
    None when nothing was selected or the app did not copy."""
    old = get_clipboard_text()
    seq = clipboard_seq()
    wait_modifiers_released()
    press_combo("ctrl+c")
    end = time.time() + timeout
    while time.time() < end and clipboard_seq() == seq:
        time.sleep(0.02)
    if clipboard_seq() == seq:
        return None
    time.sleep(0.03)
    text = get_clipboard_text()
    if old is not None:
        set_clipboard_text(old)
    return text


def paste_text(text: str) -> bool:
    old = get_clipboard_text()
    if not set_clipboard_text(text):
        return False
    wait_modifiers_released()
    press_combo("ctrl+v")
    time.sleep(0.25)
    if old is not None:
        set_clipboard_text(old)
    return True


# ---------------------------------------------------------------- known folders ---
class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]


def _guid(s: str) -> _GUID:
    import uuid
    u = uuid.UUID(s)
    g = _GUID()
    g.Data1, g.Data2, g.Data3 = u.time_low, u.time_mid, u.time_hi_version
    for i, b in enumerate(u.bytes[8:]):
        g.Data4[i] = b
    return g


KNOWN_FOLDERS = {"Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
                 "Downloads": "374DE290-123F-4565-9164-39C4925E467B", "Pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
                 "Music": "4BD8D571-6D19-48D3-BE97-422220080E43", "Videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC"}


def known_folder(name: str) -> str:
    """The real path of Desktop, Documents and the rest (they are often moved into OneDrive)."""
    try:
        shell32 = ctypes.WinDLL("shell32")
        ole32 = ctypes.WinDLL("ole32")
        p = ctypes.c_wchar_p()
        if shell32.SHGetKnownFolderPath(ctypes.byref(_guid(KNOWN_FOLDERS[name])), 0, None, ctypes.byref(p)) == 0:
            path = p.value
            ole32.CoTaskMemFree(p)
            return path
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), name)


# ------------------------------------------------------------------- screenshot ---
def screenshot(screen: dict | None = None, max_w: int = 1280, max_h: int = 800) -> dict:
    """{"jpeg": bytes, "origin": (x, y), "scale": phys_px_per_shot_px, "size": (w, h)} of one screen."""
    from PIL import ImageGrab
    mon = screen or monitor_of(foreground() or 0)
    x, y, w, h = mon["x"], mon["y"], mon["w"], mon["h"]
    img = ImageGrab.grab(bbox=(x, y, x + w, y + h), all_screens=True)
    scale = max(w / max_w, h / max_h, 1.0)
    if scale > 1.0:
        img = img.resize((round(w / scale), round(h / scale)))
    import io
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=78)
    return {"jpeg": buf.getvalue(), "origin": (x, y), "scale": scale, "size": img.size}
