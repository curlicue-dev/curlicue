"""The Copilot key opens Curlicue, if the user wants that.
The key presses Win, Shift and F23, and Windows keeps that for itself. So Windows is told to take F23 for F24 (its own table for keys, the "Scancode Map"), and Win+Shift+F24 is free.
The table belongs to the whole computer: Windows asks for permission, and it counts from the next restart. Other entries in it stay as they are. Nothing here watches what is typed."""
import ctypes
import struct
import threading
import time
import winreg
from ctypes import wintypes

from harness.files import CommandError

F23, F24 = 0x6E, 0x76                                        # what a keyboard says for these keys
PLACE, NAME = r"SYSTEM\CurrentControlSet\Control\Keyboard Layout", "Scancode Map"
_KEYS, _HOTKEY, _END = (0x8 | 0x4 | 0x4000, 0x87), 0x0312, 0x0012      # Win, Shift, not again while held; F24


def entries(table):
    """[(from, to)] of such a table."""
    if not table:
        return []
    if len(table) < 16 or len(table) % 4:
        raise ValueError("not a table of keys")
    many = struct.unpack_from("<I", table, 8)[0]
    if not 1 <= many <= (len(table) - 12) // 4:
        raise ValueError("not a table of keys")
    return [(old, new) for new, old in (struct.unpack_from("<HH", table, 12 + 4 * i) for i in range(many - 1))]


def table(rows):
    """The other way round. Without entries there is no table."""
    return struct.pack("<III", 0, 0, len(rows) + 1) + b"".join(struct.pack("<HH", new, old) for old, new in rows) + bytes(4) if rows else b""


def changed(now, on):
    """The table with our entry, or without it. The others stay."""
    rows = entries(now)
    if on and any(old == F23 and new != F24 for old, new in rows):
        raise CommandError("Another program already gave this key something else to do. Undo it there first.")
    return table([r for r in rows if r != (F23, F24)] + ([(F23, F24)] if on else []))


def read():
    """(the table, when something beside it was last written)"""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PLACE) as key:
        at = winreg.QueryInfoKey(key)[2] / 1e7 - 11_644_473_600
        try:
            return bytes(winreg.QueryValueEx(key, NAME)[0] or b""), at
        except FileNotFoundError:
            return b"", at


def there():
    """Windows has a page of settings for the key on computers that have one. It is no proof: an outer keyboard may have the key as well."""
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\BrandedKey"))
        return True
    except OSError:
        return False


def _started():
    tick = ctypes.WinDLL("kernel32").GetTickCount64
    tick.restype = ctypes.c_ulonglong
    return time.time() - tick() / 1000


class _Order(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("mask", wintypes.ULONG), ("window", wintypes.HWND), ("verb", wintypes.LPCWSTR), ("file", wintypes.LPCWSTR), ("words", wintypes.LPCWSTR), ("folder", wintypes.LPCWSTR),
                ("show", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("ids", ctypes.c_void_p), ("class_", wintypes.LPCWSTR), ("root", wintypes.HKEY), ("hot", wintypes.DWORD), ("icon", wintypes.HANDLE), ("process", wintypes.HANDLE)]


def write(new):
    """Through Windows' own tool for this, which asks for permission. False if the answer was no."""
    words = f'add "HKLM\\{PLACE}" /v "{NAME}" /t REG_BINARY /d {new.hex()} /f' if new else f'delete "HKLM\\{PLACE}" /v "{NAME}" /f'
    folder = ctypes.create_unicode_buffer(260)
    ctypes.WinDLL("kernel32").GetSystemDirectoryW(folder, 260)
    shell, kernel = ctypes.WinDLL("shell32", use_last_error=True), ctypes.WinDLL("kernel32")
    order = _Order(mask=0x40, verb="runas", file=folder.value + "\\reg.exe", words=words, show=0)
    order.size = ctypes.sizeof(order)
    if not shell.ShellExecuteExW(ctypes.byref(order)):
        return False
    kernel.WaitForSingleObject(wintypes.HANDLE(order.process), 20_000)
    kernel.CloseHandle(wintypes.HANDLE(order.process))
    return True


class CopilotKey:
    def __init__(self, show, read=read, write=write, there=there, started=_started):
        self.show, self.read, self.write, self.there, self.started = show, read, write, there, started
        self.thread, self.number, self.free = None, 0, True

    def on(self):
        try:
            return (F23, F24) in entries(self.read()[0])
        except (OSError, ValueError):
            return False

    def view(self):
        on = self.on()
        try:
            new = self.read()[1] > self.started()
        except OSError:
            new = False
        return {"there": on or self.there(), "on": on, "restart": on and new, "taken": on and not self.free}

    def switch(self, on):
        try:
            now = self.read()[0]
            new = changed(now, on)
        except ValueError:
            raise CommandError("The table of keys of this computer is damaged, so it was left as it is.") from None
        except OSError:
            raise CommandError("The table of keys of this computer could not be read.") from None
        if new != now:
            self.write(new)
            if self.read()[0] != new:
                raise CommandError("Windows did not change the key, so everything is as it was.")
        self.listen(on)
        return self.view()

    def listen(self, on):
        if on and not self.thread:
            ready = threading.Event()
            self.thread = threading.Thread(target=self._listen, args=(ready,), daemon=True)
            self.thread.start()
            ready.wait(3)
        elif not on and self.thread:
            ctypes.WinDLL("user32").PostThreadMessageW(wintypes.DWORD(self.number), _END, wintypes.WPARAM(0), wintypes.LPARAM(0))
            self.thread.join(3)
            self.thread = None

    def _listen(self, ready):
        user, message = ctypes.WinDLL("user32"), wintypes.MSG()
        self.number = ctypes.WinDLL("kernel32").GetCurrentThreadId()
        user.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # from here on it can be told to end
        self.free = bool(user.RegisterHotKey(None, 1, *_KEYS))
        ready.set()
        try:
            while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                if message.message == _HOTKEY:
                    self.show()
        finally:
            user.UnregisterHotKey(None, 1)
