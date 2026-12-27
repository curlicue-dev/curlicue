"""Makes the window and its shortcut one thing on the Windows taskbar, with our own icon instead of Edge's."""
import ctypes
import os
import threading
import time
from ctypes import wintypes
from pathlib import Path

APP_ID = "Curlicue.LocalAI"
_LINK, _LINK_ITSELF = "{00021401-0000-0000-C000-000000000046}", "{000214F9-0000-0000-C000-000000000046}"
_FILE, _STORE = "{0000010B-0000-0000-C000-000000000046}", "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Key(ctypes.Structure):
    _fields_ = [("group", _Guid), ("number", wintypes.DWORD)]


class _Value(ctypes.Structure):          # PROPVARIANT that holds a text
    _fields_ = [("kind", wintypes.WORD), ("r1", wintypes.WORD), ("r2", wintypes.WORD), ("r3", wintypes.WORD),
                ("text", wintypes.LPWSTR), ("rest", ctypes.c_void_p)]


def _guid(text):
    found = _Guid()
    ctypes.OleDLL("ole32").CLSIDFromString(ctypes.c_wchar_p(text), ctypes.byref(found))
    return found


def _call(thing, number, *args):
    """Calls method `number` of a Windows object. Raises OSError if it fails."""
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    kinds = [ctypes.c_void_p if arg is None else type(arg) for arg in args]
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kinds)(table[number])(thing, *args)


def _other_side(thing, name):
    found = ctypes.c_void_p()
    guid = _guid(name)
    _call(thing, 0, ctypes.pointer(guid), ctypes.pointer(found))
    return found


def _write_id(store):
    key = _Key(_guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)          # System.AppUserModel.ID
    value = _Value(kind=31, text=APP_ID)          # 31: a text
    _call(store, 6, ctypes.pointer(key), ctypes.pointer(value))
    _call(store, 7)


def make_shortcut(file, program, arguments, folder, icon):
    ole = ctypes.OleDLL("ole32")
    ole.CoInitialize(None)
    link, kind, itself = ctypes.c_void_p(), _guid(_LINK), _guid(_LINK_ITSELF)
    ole.CoCreateInstance(ctypes.byref(kind), None, 1, ctypes.byref(itself), ctypes.byref(link))
    text = ctypes.c_wchar_p
    _call(link, 7, text("Your own AI, on your own computer"))
    _call(link, 9, text(str(folder)))
    _call(link, 11, text(arguments))
    _call(link, 17, text(str(icon)), ctypes.c_int(0))
    _call(link, 20, text(str(program)))
    store, saver = _other_side(link, _STORE), _other_side(link, _FILE)
    _write_id(store)
    _call(saver, 6, text(str(file)), ctypes.c_int(1))
    for thing in (store, saver, link):
        _call(thing, 2)


def _windows(title):
    user, found = ctypes.WinDLL("user32"), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        name, kind = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(60)
        user.GetWindowTextW(wintypes.HWND(window), name, 200)
        user.GetClassNameW(wintypes.HWND(window), kind, 60)
        if name.value == title and kind.value.startswith("Chrome_WidgetWin"):
            found.append(window)
        return True

    user.EnumWindows(look, 0)
    return found


def mark_window(title):
    """Gives our id to the open window with this title. Returns how many there were."""
    ctypes.OleDLL("ole32").CoInitialize(None)
    windows = _windows(title)
    for window in windows:
        store, kind = ctypes.c_void_p(), _guid(_STORE)
        ctypes.OleDLL("shell32").SHGetPropertyStoreForWindow(wintypes.HWND(window), ctypes.byref(kind), ctypes.byref(store))
        _write_id(store)
        _call(store, 2)
    return len(windows)


def mark_soon(title, seconds=20):
    """The window takes a moment to appear. Only looks suffer if this fails, so it never stops the app."""
    def wait():
        end = time.time() + seconds
        while time.time() < end:
            try:
                if mark_window(title):
                    return
            except OSError:
                return
            time.sleep(0.25)
    threading.Thread(target=wait, daemon=True).start()


def say(text, title):
    """A message box, for when there is no terminal to print to."""
    ctypes.WinDLL("user32").MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p(title), 0x40)


if __name__ == "__main__":          # makes the shortcut again: python -m harness.taskbar
    file = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Curlicue.lnk"
    home = Path(__file__).resolve().parent.parent
    make_shortcut(str(file), home / ".venv" / "Scripts" / "pythonw.exe", "main.py", home, home / "ui" / "curlicue.ico")
    print("Curlicue is in the Start menu.")
