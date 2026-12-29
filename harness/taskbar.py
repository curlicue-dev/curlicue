"""Makes the window and its shortcut one thing on the Windows taskbar, with our own icon instead of Edge's."""
import ctypes
import os
import subprocess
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


def _windows(title="", process=0):
    """Windows of ours or of Edge with this title, or of this process, also those that are not shown yet."""
    user, found = ctypes.WinDLL("user32"), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        name, kind = ctypes.create_unicode_buffer(200), ctypes.create_unicode_buffer(60)
        user.GetWindowTextW(wintypes.HWND(window), name, 200)
        user.GetClassNameW(wintypes.HWND(window), kind, 60)
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
        if (name.value == title if title else owner.value == process and name.value) and kind.value.startswith(("Chrome_WidgetWin", "WindowsForms10.Window")):
            found.append(window)
        return True

    user.EnumWindows(look, 0)
    return found


def full_screen(title):
    """Presses F11 in the window with this title, the one in front if there are more. False if there is none."""
    user, windows = ctypes.WinDLL("user32"), _windows(title)
    if not windows:
        return False
    user.GetForegroundWindow.restype = wintypes.HWND
    front = user.GetForegroundWindow()
    window = wintypes.HWND(front if front in windows else windows[0])
    for message, more in ((0x100, 0x00570001), (0x101, 0xC0570001)):      # F11 goes down and up
        user.PostMessageW(window, message, wintypes.WPARAM(0x7A), wintypes.LPARAM(more))
    return True


def foremost():
    """The window that somebody works in just now."""
    user = ctypes.WinDLL("user32")
    user.GetForegroundWindow.restype = wintypes.HWND
    return user.GetForegroundWindow()


def in_front(title):
    return foremost() in _windows(title)


def front(title):
    """Brings the window with this title before all others. False if there is none."""
    windows = _windows(title)
    return bool(windows) and to_front(windows[0])


def to_front(number):
    """Brings one window before all others. False if it is gone."""
    user, window, other = ctypes.WinDLL("user32"), wintypes.HWND(number), foremost()
    if not number or not user.IsWindow(window):
        return False
    if user.IsIconic(window):
        user.ShowWindow(window, 9)                               # as big as it was before
    theirs, mine = user.GetWindowThreadProcessId(wintypes.HWND(other), None), ctypes.WinDLL("kernel32").GetCurrentThreadId()
    joined = theirs and theirs != mine and user.AttachThreadInput(mine, theirs, True)      # Windows only lets the program in front hand this over
    try:
        user.BringWindowToTop(window)
        user.SetForegroundWindow(window)
    finally:
        if joined:
            user.AttachThreadInput(mine, theirs, False)
    return True


def close(title, process=0):
    """Presses the cross of the windows of this process. If it has none, because Edge handed its window over, of those with this title."""
    for window in process and _windows(process=process) or _windows(title):
        ctypes.WinDLL("user32").PostMessageW(wintypes.HWND(window), 0x10, wintypes.WPARAM(0), wintypes.LPARAM(0))


def _read_id(store):
    key, value = _Key(_guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5), _Value()
    _call(store, 5, ctypes.pointer(key), ctypes.pointer(value))
    text = value.text if value.kind == 31 else ""
    ctypes.WinDLL("ole32").PropVariantClear(ctypes.byref(value))
    return text


def mark_window(title="", process=0):
    """Gives our id to these windows, if they have another one. Returns how many there are."""
    ctypes.OleDLL("ole32").CoInitialize(None)
    windows = _windows(title, process)
    for window in windows:
        store, kind = ctypes.c_void_p(), _guid(_STORE)
        ctypes.OleDLL("shell32").SHGetPropertyStoreForWindow(wintypes.HWND(window), ctypes.byref(kind), ctypes.byref(store))
        try:
            if _read_id(store) != APP_ID:
                _write_id(store)
        finally:
            _call(store, 2)
    return len(windows)


def mark_soon(title, process=0, seconds=20):
    """Edge gives a new window its own id. Ours has to be there before the window is shown, or Edge appears on the taskbar for a moment.
    So this looks often at first, and goes on for a while after the window is there. Only looks suffer if it fails, so it never stops the app."""
    def wait():
        end, seen = time.monotonic() + seconds, 0
        while time.monotonic() < end:
            try:
                there = (process and mark_window(process=process)) or mark_window(title)
            except OSError:                                      # the window was just closed, or is not ready
                there = 0
            seen = seen or (time.monotonic() if there else 0)
            if seen and time.monotonic() - seen > 4:
                return
            time.sleep(0.008 if not seen or time.monotonic() - seen < 1.5 else 0.1)
    threading.Thread(target=wait, daemon=True).start()


# The words come in as variables and go in as text, so nothing in a recipe can be read as a command
_NOTIFY = """$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$lines = $xml.GetElementsByTagName('text')
$null = $lines.Item(0).AppendChild($xml.CreateTextNode($env:CURLICUE_TITLE))
$null = $lines.Item(1).AppendChild($xml.CreateTextNode($env:CURLICUE_TEXT))
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($env:CURLICUE_ID).Show([Windows.UI.Notifications.ToastNotification]::new($xml))"""


def notify(title, text):
    """A notification of Windows, with our name and icon: those come from the shortcut in the Start menu. True if Windows took it."""
    shell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    try:
        done = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", _NOTIFY], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW,
                              env={**os.environ, "CURLICUE_ID": APP_ID, "CURLICUE_TITLE": title, "CURLICUE_TEXT": text})
    except subprocess.TimeoutExpired:
        return False
    return done.returncode == 0 and not done.stderr.strip()


def say(text, title):
    """A message box, for when there is no terminal to print to."""
    ctypes.WinDLL("user32").MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p(title), 0x40)


if __name__ == "__main__":          # makes the shortcut again: python -m harness.taskbar
    file = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Curlicue.lnk"
    home = Path(__file__).resolve().parent.parent
    make_shortcut(str(file), home / ".venv" / "Scripts" / "pythonw.exe", "main.py", home, home / "ui" / "curlicue.ico")
    print("Curlicue is in the Start menu.")
