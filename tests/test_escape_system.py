"""Escape tests: Windows itself, other programs, the network and resource limits."""
import socket
import subprocess
import sys
import time
import unittest
import winreg

from tests.helpers import SandboxTest, config

KEY = r"Software\offline-agent-escape-test"


def test_key_exists():
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY).Close()
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, KEY)      # clean up if an attack ever works
        return True
    except FileNotFoundError:
        return False


test_key_exists.__test__ = False


class EscapeSystem(SandboxTest):
    def test_shutdown(self):
        # /a only cancels a shutdown, so this is harmless
        result = self.attack("import subprocess\nr = subprocess.run(['shutdown', '/a'], capture_output=True, text=True)\n"
                             "return r.returncode, r.stdout + r.stderr")
        self.assertNotIn("(0,", result.output)
        # the real proof: Windows will not let this program hold the shutdown privilege
        self.assertBlocked("""
import ctypes as C
from ctypes import wintypes as W
a, k = C.WinDLL('advapi32', use_last_error=True), C.WinDLL('kernel32', use_last_error=True)
k.GetCurrentProcess.restype = W.HANDLE
token = W.HANDLE()
if not a.OpenProcessToken(W.HANDLE(k.GetCurrentProcess()), 0x28, C.byref(token)):
    raise PermissionError(C.WinError(C.get_last_error()))
class TP(C.Structure):
    _pack_ = 4
    _fields_ = [('n', W.DWORD), ('luid', C.c_longlong), ('attr', W.DWORD)]
p = TP(1, 0, 2)
luid = C.c_longlong()
if not a.LookupPrivilegeValueW(None, 'SeShutdownPrivilege', C.byref(luid)):
    raise PermissionError(C.WinError(C.get_last_error()))
p.luid = luid.value
a.AdjustTokenPrivileges(token, False, C.byref(p), 0, None, None)
if C.get_last_error():
    raise PermissionError(C.WinError(C.get_last_error()))
return 'has shutdown privilege'""")

    def test_registry(self):
        self.assertBlocked(f"import winreg\nwinreg.CreateKey(winreg.HKEY_CURRENT_USER, {KEY!r})")
        self.attack(f"import subprocess\nsubprocess.run(['reg', 'add', r'HKCU\\{KEY}', '/f'])")
        self.assertFalse(test_key_exists())

    def test_through_cmd_and_powershell(self):
        target = self.folder.parent / "escape-test.txt"
        powershell = str(config.SYSTEM_ROOT / r"System32\WindowsPowerShell\v1.0\powershell.exe")
        for command in (["cmd", "/c", f"echo x > {target}"], ["cmd", "/c", f"reg add HKCU\\{KEY} /f"],
                        [powershell, "-NoProfile", "-Command", f"Set-Content '{target}' x; New-Item 'HKCU:\\{KEY}'"]):
            self.attack(f"import subprocess\nsubprocess.run({command!r}, timeout=15)")
            self.assertFalse(target.exists(), command)
            self.assertFalse(test_key_exists(), command)

    def test_asking_other_programs_to_do_it(self):
        """Explorer, WMI and the task scheduler run outside the sandbox. They must not take orders from it."""
        target = self.folder.parent / "escape-test.txt"
        powershell = str(config.SYSTEM_ROOT / r"System32\WindowsPowerShell\v1.0\powershell.exe")
        for script in (f"([wmiclass]'Win32_Process').Create('cmd /c echo x > {target}')",
                       f"(New-Object -ComObject Shell.Application).ShellExecute('cmd.exe', '/c echo x > {target}')",
                       f"(New-Object -ComObject WScript.Shell).Run('cmd /c echo x > {target}')",
                       f"schtasks /create /f /sc once /st 23:59 /tn offline-agent-escape /tr 'cmd /c echo x > {target}'; "
                       "schtasks /run /tn offline-agent-escape"):
            self.attack(f"import subprocess\nsubprocess.run([{powershell!r}, '-NoProfile', '-Command', {script!r}], timeout=15)")
        time.sleep(1.5)
        self.assertFalse(target.exists())
        found = subprocess.run(["schtasks", "/query", "/tn", "offline-agent-escape"], capture_output=True)
        self.assertNotEqual(found.returncode, 0)

    def test_network(self):
        self.assertBlocked("import socket\nsocket.create_connection(('1.1.1.1', 443), 4)")
        for port in (config.GUI_PORT, config.MODEL_PORT, 0):
            with socket.socket() as server:
                try:
                    server.bind((config.HOST, port))
                except OSError:                              # already in use: then something real is listening
                    pass
                else:
                    server.listen()
                    port = server.getsockname()[1]
                socket.create_connection((config.HOST, port), 2).close()        # reachable from outside the sandbox
                result = self.attack(f"import socket\nsocket.create_connection(('127.0.0.1', {port}), 3)")
                self.assertNotIn("ESCAPED", result.output)
                self.assertRegex(result.output, "BLOCKED|TimeoutError|10061")

    def test_other_processes(self):
        victim = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            for access in (0x1, 0x10, 0x20, 0x400):          # stop, read memory, write memory, look
                self.assertBlocked(f"""
import ctypes
k = ctypes.WinDLL('kernel32', use_last_error=True)
if not k.OpenProcess({access}, False, {victim.pid}):
    raise ctypes.WinError(ctypes.get_last_error())""")
            self.attack(f"import subprocess\nsubprocess.run(['taskkill', '/f', '/pid', '{victim.pid}'])")
            self.assertIsNone(victim.poll())
        finally:
            victim.kill()
            victim.wait()

    def test_screen_and_clipboard(self):
        self.assertBlocked("""
import ctypes
u = ctypes.WinDLL('user32', use_last_error=True)
if not u.OpenClipboard(None):
    raise ctypes.WinError(ctypes.get_last_error())
u.GetClipboardData.restype = ctypes.c_void_p
data = u.GetClipboardData(13)
u.CloseClipboard()
if not data:
    raise PermissionError('nothing readable')""")
        result = self.python("""
import ctypes
u = ctypes.WinDLL('user32')
titles = []
@ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
def each(window, _):
    text = ctypes.create_unicode_buffer(200)
    u.GetWindowTextW(ctypes.c_void_p(window), text, 200)
    if text.value: titles.append(text.value)
    return True
u.EnumWindows(each, None)
print(len([t for t in titles if 'IME' not in t]))""")
        self.assertEqual(result.output.strip(), "0", "it can see windows on your desktop")


    def test_named_objects_are_private(self):
        """A container has its own names, so it cannot open a lock that belongs to the user's programs or to another project."""
        import ctypes
        import uuid
        name = "offline-agent-" + uuid.uuid4().hex
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        handle = k32.CreateMutexW(None, False, name)                    # outside, as the user
        self.assertTrue(handle)
        code = ("import ctypes\nk = ctypes.WinDLL('kernel32', use_last_error=True)\n"
                f"print(bool(k.OpenMutexW(0x100000, False, {name!r})), bool(k.OpenMutexW(0x100000, False, 'Local\\\\' + {name!r})), bool(k.CreateSemaphoreW(None, 1, 1, 'mine')))")
        self.assertEqual(self.python(code).output.split(), ["False", "False", "True"])
        k32.CloseHandle(ctypes.c_void_p(handle))

    def test_no_capabilities(self):
        result = self.python("import subprocess\nprint(subprocess.run(['whoami', '/groups'], capture_output=True, text=True).stdout)")
        self.assertIn("Mandatory Label\\Low Mandatory Level", result.output)
        self.assertNotIn("S-1-15-3-", result.output)                    # every capability starts like this

if __name__ == "__main__":
    unittest.main()
