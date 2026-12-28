"""Ask from any program: copy something twice, quickly (Ctrl+C, C), and it is in Curlicue.
Off until it is switched on. Windows says when something was copied. Only then, and for less than a second, this looks at two keys: Ctrl and C.
What was copied is read only after the second press. It is not saved here: it becomes part of a chat, and only if it is sent."""
import ctypes
import threading
import time
from ctypes import wintypes

CTRL, C = 0x11, 0x43
QUICK, LETTERS = 0.6, 200_000
_CHANGED, _END, _NOBODY = 0x031D, 0x0012, -3                  # WM_CLIPBOARDUPDATE, WM_QUIT, HWND_MESSAGE
_PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class _Class(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("proc", _PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HANDLE),
                ("cursor", wintypes.HANDLE), ("brush", wintypes.HANDLE), ("menu", wintypes.LPCWSTR), ("name", wintypes.LPCWSTR)]


def down(key):
    return bool(ctypes.WinDLL("user32").GetAsyncKeyState(key) & 0x8000)


def pressed_again(down=down, clock=time.monotonic, sleep=time.sleep):
    """Something was just copied. Is C pressed once more, with Ctrl still held?"""
    end, was = clock() + QUICK, down(C)
    while clock() < end and down(CTRL):
        now = down(C)
        if now and not was:
            return True
        was = now
        sleep(0.008)
    return False


def copied():
    """The text that was copied, or ""."""
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user.GetClipboardData.restype = kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalLock.argtypes = kernel.GlobalUnlock.argtypes = (ctypes.c_void_p,)
    for _ in range(12):                                          # another program may have it open for a moment
        if user.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return ""
    try:
        held = user.GetClipboardData(13)                         # text, in Unicode
        place = held and kernel.GlobalLock(held)
        if not place:
            return ""
        try:
            return ctypes.wstring_at(place)
        finally:
            kernel.GlobalUnlock(held)
    finally:
        user.CloseClipboard()


class Anywhere:
    def __init__(self, show, ours=lambda: False, again=pressed_again, read=copied, where=lambda: None):
        """show(): there is something to fetch. ours(): is our own window in front? Then two copies are just two copies. where(): the window that it came from, to go back to."""
        self.show, self.ours, self.again, self.read, self.where = show, ours, again, read, where
        self.home = None
        self.lock, self.text, self.thread, self.number, self.last = threading.Lock(), "", None, 0, -9.0

    def take(self):
        """What came, once. Then it is forgotten here."""
        with self.lock:
            text, self.text = self.text, ""
        return text

    def changed(self):
        """Something was copied somewhere."""
        if time.monotonic() - self.last < 1 or self.ours() or not self.again():
            return False
        time.sleep(0.12)                                         # the second copy has to be there
        text = self.read().replace("\r\n", "\n").strip()
        self.last = time.monotonic()
        if not text:
            return False
        with self.lock:
            self.text, self.home = text[:LETTERS], self.where()
        self.show()
        return True

    def switch(self, on):
        if on and not self.thread:
            ready = threading.Event()
            self.thread = threading.Thread(target=self._listen, args=(ready,), daemon=True)
            self.thread.start()
            ready.wait(3)
        elif not on and self.thread:
            ctypes.WinDLL("user32").PostThreadMessageW(wintypes.DWORD(self.number), _END, wintypes.WPARAM(0), wintypes.LPARAM(0))
            self.thread.join(3)
            self.thread = None
            self.take()

    def _listen(self, ready):
        """A window that nobody sees: Windows tells it about each copy."""
        user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
        self.number = kernel.GetCurrentThreadId()
        user.DefWindowProcW.restype, user.DefWindowProcW.argtypes = ctypes.c_ssize_t, (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user.CreateWindowExW.restype = wintypes.HWND
        user.CreateWindowExW.argtypes = (wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, *[ctypes.c_int] * 4, wintypes.HWND, wintypes.HANDLE, wintypes.HINSTANCE, ctypes.c_void_p)

        def hear(window, message, a, b):
            if message == _CHANGED:
                try:
                    self.changed()
                except OSError:                                  # the next copy will do
                    pass
                return 0
            return user.DefWindowProcW(window, message, a, b)
        name, kind = f"CurlicueCopies{self.number}", _Class()
        kind.proc, kind.name = _PROC(hear), name
        user.RegisterClassW(ctypes.byref(kind))
        window = user.CreateWindowExW(0, name, None, 0, 0, 0, 0, 0, wintypes.HWND(_NOBODY), None, None, None)
        try:
            user.AddClipboardFormatListener(wintypes.HWND(window))
            message = wintypes.MSG()
            user.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)      # from here on it can be told to end
            ready.set()
            while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                user.DispatchMessageW(ctypes.byref(message))
        finally:
            user.RemoveClipboardFormatListener(wintypes.HWND(window))
            user.DestroyWindow(wintypes.HWND(window))
            user.UnregisterClassW(name, None)
