"""Hidden browsers stay out of sight: nothing of them is on the user's desktop, so Alt+Tab has nothing to show."""
import ctypes
import subprocess
import time
import unittest
from ctypes import wintypes

import config
from harness.pages import _Browser

user = ctypes.WinDLL("user32")
user.OpenDesktopW.restype = user.GetThreadDesktop.restype = ctypes.c_void_p


def windows(desktop, pid):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(owner))
        if owner.value == pid:
            found.append(window)
        return True

    user.EnumDesktopWindows(ctypes.c_void_p(desktop), look, 0)
    return found


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class Unseen(unittest.TestCase):
    def test_no_window_on_the_desktop_of_the_user(self):
        from harness import sandbox
        browser = _Browser("http://127.0.0.1:9")
        try:
            browser.call("Target.createTarget", url="about:blank")
            time.sleep(0.5)
            self.assertIsNone(browser.process.poll())
            mine = user.GetThreadDesktop(ctypes.WinDLL("kernel32").GetCurrentThreadId())
            self.assertEqual(windows(mine, browser.process.pid), [])
            self.assertTrue(windows(sandbox._browser_desktop[1], browser.process.pid))
        finally:
            browser.close()
        browser.process.wait(25)                                 # a busy computer needs a while
        with self.assertRaises(subprocess.TimeoutExpired):
            other = sandbox.Unseen(["cmd", "/c", "pause"])
            try:
                other.wait(0.2)
            finally:
                other.terminate()


if __name__ == "__main__":
    unittest.main()
