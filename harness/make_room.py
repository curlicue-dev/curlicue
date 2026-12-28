"""Finds the apps that use the most RAM, or the most memory of the graphics card, and closes those that the user picked, so that a model fits. Nothing is closed by itself."""
import ctypes as C
import os
import time
from ctypes import wintypes as W

from harness import monitor
from harness.files import CommandError

k32 = C.WinDLL("kernel32", use_last_error=True)
user = C.WinDLL("user32", use_last_error=True)
k32.OpenProcess.restype = W.HANDLE
k32.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
k32.TerminateProcess.argtypes = [W.HANDLE, W.UINT]
k32.CloseHandle.argtypes = [W.HANDLE]
k32.ProcessIdToSessionId.argtypes = [W.DWORD, C.POINTER(W.DWORD)]
_EACH = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
user.EnumWindows.argtypes = [_EACH, W.LPARAM]
user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
user.IsWindowVisible.argtypes = [W.HWND]
user.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]

SMALL_MB = 150                       # closing an app that holds less than this does not help
MANY = 6                             # so many are recommended at most
PATIENCE = 5                         # seconds for an app to close by itself before it is ended
END, LOOK = 0x0001, 0x1000           # rights to a program: to end it, and to read what it uses
OPEN_FOR_OTHERS = ("msedgewebview2.exe",)      # parts of other apps: they close together with those
NAMES = {**monitor.NAMES, "msedge.exe": "Edge"}


def _session(pid):
    number = W.DWORD()
    return number.value if k32.ProcessIdToSessionId(pid, C.byref(number)) else None


def ours(rows, me=None):
    """(the programs of this app, with its window and its models; the programs that started it)"""
    me = me or os.getpid()
    parent, name = {pid: up for pid, up, _ in rows}, {pid: n.lower() for pid, _, n in rows}
    mine, starters, at = {me}, set(), parent.get(me)
    while at and at in name and at not in mine | starters:
        # A virtual environment starts Python through a small program of the same name
        (mine if name[at] == name.get(me) and not starters else starters).add(at)
        at = parent.get(at)
    grown = True
    while grown:
        more = {pid for pid, up, _ in rows if up in mine and pid not in mine}
        grown = bool(more)
        mine |= more
    return mine, starters


def _groups(kind="RAM"):
    """{program name: [(pid, MB)]} of what may be closed: apps of this user that are no part of Windows or of Curlicue."""
    card = {}
    for pid, size in monitor._per_program(monitor._by_program) if kind == "VRAM" else []:
        card[pid] = card.get(pid, 0) + size
    rows = monitor.processes()
    mine, starters = ours(rows)
    here, found = _session(os.getpid()), {}
    closed = {name.lower() for pid, _, name in rows if pid in starters}      # closing what started this app could close this app
    for pid, _, name in rows:
        name = name.lower()
        if not pid or pid in mine or name in closed or name in OPEN_FOR_OTHERS or _session(pid) != here:
            continue
        handle = k32.OpenProcess(END | LOOK, False, pid)
        if not handle:
            continue                                             # not ours to close
        try:
            if name in monitor.MODEL_PROGRAMS or not monitor._of_windows(handle, name):
                counters = monitor._Counters(C.sizeof(monitor._Counters))
                monitor.psapi.GetProcessMemoryInfo(handle, C.byref(counters), C.sizeof(counters))
                size = counters.ws if name in monitor.MODEL_PROGRAMS else min(counters.ws, counters.private)
                found.setdefault(name, []).append((pid, (card.get(pid, 0) if kind == "VRAM" else size) / 2**20))
        finally:
            k32.CloseHandle(handle)
    return found


def apps(kind="RAM"):
    """[{key, name, mb}], the biggest first."""
    rows = [{"key": key, "name": NAMES.get(key, key.removesuffix(".exe").capitalize()), "mb": round(sum(mb for _, mb in pids))} for key, pids in _groups(kind).items()]
    return sorted((r for r in rows if r["mb"] >= SMALL_MB), key=lambda r: -r["mb"])[:MANY]


def _ask_to_close(pids):
    """The same as pressing the cross of each window."""
    @_EACH
    def each(window, _):
        owner = W.DWORD()
        user.GetWindowThreadProcessId(window, C.byref(owner))
        if owner.value in pids and user.IsWindowVisible(window):
            asked.append(window)
            user.PostMessageW(window, 0x0010, 0, 0)
        return True

    asked = []
    user.EnumWindows(each, 0)
    return bool(asked)


def close(keys, kind="RAM"):
    """Closes these apps. Returns {"freed": MB, "left": [names that are still open]}."""
    keys, before = {str(k).lower() for k in keys}, monitor.free_of(kind)
    if not keys:
        raise CommandError("Pick an app first.")
    running = lambda: {key: [pid for pid, _ in pids] for key, pids in _groups().items() if key in keys}      # looked up anew: a number can belong to another program by now
    asked = _ask_to_close({pid for pids in running().values() for pid in pids})
    deadline = time.monotonic() + PATIENCE
    while asked and running() and time.monotonic() < deadline:
        time.sleep(0.25)
    for pids in running().values():
        for pid in pids:
            handle = k32.OpenProcess(END, False, pid)
            if handle:
                k32.TerminateProcess(handle, 1)
                k32.CloseHandle(handle)
    deadline = time.monotonic() + 3                              # Windows takes a moment to hand the memory back
    while running() and time.monotonic() < deadline:
        time.sleep(0.2)
    time.sleep(0.7)
    return {"freed": max(0, monitor.free_of(kind) - before), "left": sorted(NAMES.get(key, key.removesuffix(".exe").capitalize()) for key in running())}
