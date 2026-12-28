"""Runs AI-written programs where they can do no harm (PLAN.md section 7, layer 2).

Three walls, all enforced by Windows and not by us:

* AppContainer: the program can only open files that were explicitly shared with it, and has no network.
* Job Object:   caps memory, processes and time. Closing the job kills everything inside it.
* Own desktop:  its windows open on a hidden desktop, so it cannot see your screen or type into your apps.

Nothing here ever uses a shell.
"""
import ctypes as C
import hashlib
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from ctypes import wintypes as W
from dataclasses import dataclass
from pathlib import Path

import config

k32 = C.WinDLL("kernel32", use_last_error=True)
adv = C.WinDLL("advapi32", use_last_error=True)
user = C.WinDLL("user32", use_last_error=True)
userenv = C.WinDLL("userenv", use_last_error=True)
ntdll = C.WinDLL("ntdll")
kernelbase = C.WinDLL("kernelbase", use_last_error=True)

ALL_APP_PACKAGES = "S-1-15-2-1"
NO_WINDOW = 0x08000000


# ---------------------------------------------------------------- Windows structures
class SECURITY_ATTRIBUTES(C.Structure):
    _fields_ = [("nLength", W.DWORD), ("lpSecurityDescriptor", C.c_void_p), ("bInheritHandle", W.BOOL)]


class STARTUPINFO(C.Structure):
    _fields_ = [("cb", W.DWORD), ("lpReserved", W.LPWSTR), ("lpDesktop", W.LPWSTR), ("lpTitle", W.LPWSTR),
                ("dwX", W.DWORD), ("dwY", W.DWORD), ("dwXSize", W.DWORD), ("dwYSize", W.DWORD),
                ("dwXCountChars", W.DWORD), ("dwYCountChars", W.DWORD), ("dwFillAttribute", W.DWORD),
                ("dwFlags", W.DWORD), ("wShowWindow", W.WORD), ("cbReserved2", W.WORD),
                ("lpReserved2", C.c_void_p), ("hStdInput", W.HANDLE), ("hStdOutput", W.HANDLE),
                ("hStdError", W.HANDLE)]


class STARTUPINFOEX(C.Structure):
    _fields_ = [("StartupInfo", STARTUPINFO), ("lpAttributeList", C.c_void_p)]


class PROCESS_INFORMATION(C.Structure):
    _fields_ = [("hProcess", W.HANDLE), ("hThread", W.HANDLE), ("dwProcessId", W.DWORD), ("dwThreadId", W.DWORD)]


class SECURITY_CAPABILITIES(C.Structure):
    _fields_ = [("AppContainerSid", C.c_void_p), ("Capabilities", C.c_void_p), ("CapabilityCount", W.DWORD), ("Reserved", W.DWORD)]


class IO_COUNTERS(C.Structure):
    _fields_ = [(n, C.c_ulonglong) for n in ("ReadOps", "WriteOps", "OtherOps", "ReadBytes", "WriteBytes", "OtherBytes")]


class BASIC_LIMITS(C.Structure):
    _fields_ = [("PerProcessUserTimeLimit", C.c_longlong), ("PerJobUserTimeLimit", C.c_longlong),
                ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", C.c_size_t), ("MaximumWorkingSetSize", C.c_size_t),
                ("ActiveProcessLimit", W.DWORD), ("Affinity", C.c_size_t), ("PriorityClass", W.DWORD),
                ("SchedulingClass", W.DWORD)]


class EXTENDED_LIMITS(C.Structure):
    _fields_ = [("Basic", BASIC_LIMITS), ("IoInfo", IO_COUNTERS), ("ProcessMemoryLimit", C.c_size_t),
                ("JobMemoryLimit", C.c_size_t), ("PeakProcessMemoryUsed", C.c_size_t), ("PeakJobMemoryUsed", C.c_size_t)]


class BASIC_ACCOUNTING(C.Structure):
    _fields_ = [("TotalUserTime", C.c_longlong), ("TotalKernelTime", C.c_longlong),
                ("ThisPeriodTotalUserTime", C.c_longlong), ("ThisPeriodTotalKernelTime", C.c_longlong),
                ("TotalPageFaultCount", W.DWORD), ("TotalProcesses", W.DWORD), ("ActiveProcesses", W.DWORD),
                ("TotalTerminatedProcesses", W.DWORD)]


class ACCOUNTING_IO(C.Structure):
    _fields_ = [("Basic", BASIC_ACCOUNTING), ("Io", IO_COUNTERS)]


for _dll, _name, _res, _args in (
    (k32, "CreateJobObjectW", W.HANDLE, [C.c_void_p, W.LPCWSTR]),
    (k32, "SetInformationJobObject", W.BOOL, [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]),
    (k32, "QueryInformationJobObject", W.BOOL, [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p]),
    (k32, "AssignProcessToJobObject", W.BOOL, [W.HANDLE, W.HANDLE]),
    (k32, "TerminateJobObject", W.BOOL, [W.HANDLE, C.c_uint]),
    (k32, "CloseHandle", W.BOOL, [W.HANDLE]),
    (k32, "CreatePipe", W.BOOL, [C.POINTER(W.HANDLE), C.POINTER(W.HANDLE), C.c_void_p, W.DWORD]),
    (k32, "SetHandleInformation", W.BOOL, [W.HANDLE, W.DWORD, W.DWORD]),
    (k32, "ReadFile", W.BOOL, [W.HANDLE, C.c_void_p, W.DWORD, C.POINTER(W.DWORD), C.c_void_p]),
    (k32, "CreateFileW", W.HANDLE, [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]),
    (k32, "WaitForSingleObject", W.DWORD, [W.HANDLE, W.DWORD]),
    (k32, "GetExitCodeProcess", W.BOOL, [W.HANDLE, C.POINTER(W.DWORD)]),
    (k32, "InitializeProcThreadAttributeList", W.BOOL, [C.c_void_p, W.DWORD, W.DWORD, C.POINTER(C.c_size_t)]),
    (k32, "UpdateProcThreadAttribute", W.BOOL,
     [C.c_void_p, W.DWORD, C.c_size_t, C.c_void_p, C.c_size_t, C.c_void_p, C.c_void_p]),
    (k32, "DeleteProcThreadAttributeList", None, [C.c_void_p]),
    (k32, "GetCurrentProcess", W.HANDLE, []),
    (adv, "OpenProcessToken", W.BOOL, [W.HANDLE, W.DWORD, C.POINTER(W.HANDLE)]),
    (kernelbase, "CreateAppContainerToken", W.BOOL, [W.HANDLE, C.POINTER(SECURITY_CAPABILITIES), C.POINTER(W.HANDLE)]),
    (adv, "CreateProcessAsUserW", W.BOOL,
     [W.HANDLE, W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p, W.BOOL, W.DWORD, C.c_void_p, W.LPCWSTR, C.c_void_p, C.c_void_p]),
    (k32, "CreateProcessW", W.BOOL,
     [W.LPCWSTR, W.LPWSTR, C.c_void_p, C.c_void_p, W.BOOL, W.DWORD, C.c_void_p, W.LPCWSTR, C.c_void_p, C.c_void_p]),
    (k32, "TerminateProcess", W.BOOL, [W.HANDLE, C.c_uint]),
    (k32, "LocalFree", C.c_void_p, [C.c_void_p]),
    (adv, "FreeSid", C.c_void_p, [C.c_void_p]),
    (adv, "ConvertSidToStringSidW", W.BOOL, [C.c_void_p, C.POINTER(W.LPWSTR)]),
    (adv, "ConvertStringSecurityDescriptorToSecurityDescriptorW", W.BOOL,
     [W.LPCWSTR, W.DWORD, C.POINTER(C.c_void_p), C.c_void_p]),
    (userenv, "DeriveAppContainerSidFromAppContainerName", C.c_long, [W.LPCWSTR, C.POINTER(C.c_void_p)]),
    (user, "CreateDesktopW", W.HANDLE, [W.LPCWSTR, C.c_void_p, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]),
    (user, "CloseDesktop", W.BOOL, [W.HANDLE]),
):
    _fn = getattr(_dll, _name)
    _fn.restype, _fn.argtypes = _res, _args


def _check(ok, what):
    if not ok:
        raise OSError(f"{what} failed: {C.WinError(C.get_last_error())}")
    return ok


# ---------------------------------------------------------------- Job Object
class Job:
    """A box for processes. Everything inside dies when it is closed, even if the harness itself crashes."""

    def __init__(self, memory_mb=None, processes=None, restrict_ui=False, below_normal=False):
        self.handle = _check(k32.CreateJobObjectW(None, None), "CreateJobObject")
        limits = EXTENDED_LIMITS()
        flags = 0x2000 | 0x400                      # kill on close, no crash dialogs
        if memory_mb:
            flags |= 0x200
            limits.JobMemoryLimit = memory_mb * 1024 * 1024
        if processes:
            flags |= 0x8
            limits.Basic.ActiveProcessLimit = processes
        if below_normal:
            flags |= 0x20
            limits.Basic.PriorityClass = 0x4000
        limits.Basic.LimitFlags = flags
        _check(k32.SetInformationJobObject(self.handle, 9, C.byref(limits), C.sizeof(limits)), "job limits")
        if restrict_ui:                             # clipboard, log off, display settings, other windows...
            _check(k32.SetInformationJobObject(self.handle, 4, C.byref(W.DWORD(0xFF)), 4), "job UI limits")

    def add(self, process: subprocess.Popen):
        _check(k32.AssignProcessToJobObject(self.handle, int(process._handle)), "AssignProcessToJobObject")

    def popen(self, command, **options):
        """subprocess.Popen, but the program is inside the job before its first instruction runs."""
        options["creationflags"] = options.get("creationflags", 0) | 0x4          # start suspended
        process = subprocess.Popen(command, **options)
        try:
            self.add(process)
        except OSError:
            process.kill()
            raise
        ntdll.NtResumeProcess(W.HANDLE(int(process._handle)))
        return process

    def usage(self):
        info = ACCOUNTING_IO()
        k32.QueryInformationJobObject(self.handle, 8, C.byref(info), C.sizeof(info), None)
        return info.Basic.ActiveProcesses, info.Io.WriteBytes

    def peak_memory(self):
        info = EXTENDED_LIMITS()
        k32.QueryInformationJobObject(self.handle, 9, C.byref(info), C.sizeof(info), None)
        return info.PeakJobMemoryUsed

    def kill(self):
        if self.handle:
            k32.TerminateJobObject(self.handle, 1)

    def close(self):
        if self.handle:
            k32.CloseHandle(self.handle)
            self.handle = None


def _container_token(sid):
    """An AppContainer token with no capabilities, so no network.

    CreateAppContainerProfile is the usual route, but it leaves a folder in AppData and keys in the registry.
    Making the token directly gives the same walls and changes nothing outside our own folders.
    It also gives the container its own private place for named objects, which some compilers need.
    """
    own, boxed = W.HANDLE(), W.HANDLE()
    _check(adv.OpenProcessToken(k32.GetCurrentProcess(), 0xF01FF, C.byref(own)), "OpenProcessToken")
    try:
        _check(kernelbase.CreateAppContainerToken(own, C.byref(SECURITY_CAPABILITIES(sid, None, 0, 0)), C.byref(boxed)), "CreateAppContainerToken")
        return boxed
    finally:
        k32.CloseHandle(own)


# ---------------------------------------------------------------- folder permissions
def container_name(project_id):
    return "offline-agent." + hashlib.sha256(str(project_id).encode()).hexdigest()[:24]


def _derive_sid(name):
    sid = C.c_void_p()
    if userenv.DeriveAppContainerSidFromAppContainerName(name, C.byref(sid)) != 0:
        raise OSError("Could not make the sandbox identity")
    return sid


def sid_text(project_id):
    sid, text = _derive_sid(container_name(project_id)), W.LPWSTR()
    try:
        _check(adv.ConvertSidToStringSidW(sid, C.byref(text)), "ConvertSidToStringSid")
        value = text.value
        k32.LocalFree(text)
        return value
    finally:
        adv.FreeSid(sid)


def _icacls(path, *args):
    done = subprocess.run([str(config.SYSTEM_ROOT / "System32" / "icacls.exe"), str(path), *args, "/Q"],
                          capture_output=True, text=True, errors="replace", creationflags=NO_WINDOW)
    if done.returncode:
        raise OSError(f"Could not set permissions on {path}: {(done.stdout + done.stderr).strip()[:400]}")


def share(path, sid, mode):
    """mode 'edit' lets the sandbox change the folder, 'read' only lets it look."""
    unshare(path, sid)
    _icacls(path, "/grant", f"*{sid}:(OI)(CI)({'M' if mode == 'edit' else 'RX'})")


def lock(path, sid):
    """Makes a folder inside a shared one read-only for the sandbox (locked tests, .git).

    Windows ignores "deny" rules for app containers, so the folder stops inheriting and gets read access only.
    """
    saved = _saved_rights(path)
    if not saved.exists():                                       # after a crash the first copy is the true one
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(_rights(path), "utf-8")
    _icacls(path, "/inheritance:d")
    _icacls(path, "/remove", f"*{sid}")
    _icacls(path, "/grant", f"*{sid}:(OI)(CI)(RX)")


def unlock(path):
    """Back to exactly the rights it had before lock(). Does nothing to a folder that is not locked."""
    saved = _saved_rights(path)
    if saved.exists():
        if os.path.exists(path):
            _set_rights(path, saved.read_text("utf-8"))
        saved.unlink()


FILE_OBJECT, DACL, PROTECTED, UNPROTECTED = 1, 4, 0x80000000, 0x20000000


def _rights(path):
    """A folder's own access rules as text (SDDL)."""
    descriptor, text = C.c_void_p(), C.c_void_p()
    error = adv.GetNamedSecurityInfoW(C.c_wchar_p(str(path)), FILE_OBJECT, DACL, None, None, None, None, C.byref(descriptor))
    if error:
        raise OSError(f"Could not read the permissions of {path} (error {error}).")
    try:
        _check(adv.ConvertSecurityDescriptorToStringSecurityDescriptorW(descriptor, 1, DACL, C.byref(text), None), "reading permissions")
        try:
            return C.wstring_at(text)
        finally:
            k32.LocalFree(text)
    finally:
        k32.LocalFree(descriptor)


def _set_rights(path, rights):
    """Puts back rights from _rights(). icacls /restore would do this too, but only for administrators."""
    flags = rights.removeprefix("D:").split("(")[0]
    own = "".join(rule for rule in re.findall(r"\([^()]*(?:\([^()]*\)[^()]*)*\)", rights) if "ID" not in re.findall("..", rule.split(";")[1]))      # what it inherits comes from the folder above
    descriptor, present, rules, default = C.c_void_p(), W.BOOL(), C.c_void_p(), W.BOOL()
    _check(adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(C.c_wchar_p(f"D:{'P' if 'P' in flags else ''}{own}"), 1, C.byref(descriptor), None), "reading saved permissions")
    try:
        _check(adv.GetSecurityDescriptorDacl(descriptor, C.byref(present), C.byref(rules), C.byref(default)), "reading saved permissions")
        error = adv.SetNamedSecurityInfoW(C.c_wchar_p(str(path)), FILE_OBJECT, DACL | (PROTECTED if "P" in flags else UNPROTECTED), None, None, rules, None)
        if error:
            raise OSError(f"Could not put back the permissions of {path} (error {error}).")
    finally:
        k32.LocalFree(descriptor)


def _saved_rights(path):
    name = hashlib.sha256(os.path.abspath(path).lower().encode()).hexdigest()[:16]
    return config.DATA_DIR / "rights" / f"{name}.txt"


def unshare(path, sid):
    if os.path.exists(path):
        _icacls(path, "/remove", f"*{sid}")


# Since 3.12.4 Python gives a folder made with mode 0o700, as tempfile does, to the Windows user only. That shuts out the
# sandbox that made it. Without that mode the folder gets the rights of the sandbox's own temp folder, like any other.
STARTUP = """import os
_mkdir = os.mkdir


def mkdir(path, mode=0o777, *, dir_fd=None):
    return _mkdir(path, 0o777 if mode == 0o700 else mode, dir_fd=dir_fd)


os.mkdir = mkdir
"""


def prepare_runtime():
    """Lets sandboxes read the private Python copy. Done once; a marker file remembers it."""
    root = config.SANDBOX_PYTHON.parent
    marker = root / ".shared-with-sandbox"
    if not config.SANDBOX_PYTHON.exists():
        raise FileNotFoundError(f"The sandbox needs its own Python at {root}. See README.md.")
    if not marker.exists():
        _icacls(root, "/grant", f"*{ALL_APP_PACKAGES}:(OI)(CI)(RX)")
        marker.write_text("Read-only access given to app containers by the offline agent.\n")
    startup = root / "Lib" / "sitecustomize.py"
    if not startup.exists() or startup.read_text("utf-8") != STARTUP:
        startup.write_text(STARTUP, "utf-8")


# ---------------------------------------------------------------- running things
@dataclass
class Result:
    exit_code: int | None
    output: str
    seconds: float
    stopped: str = ""                # why it was killed, if it was
    peak_mb: int = 0

    @property
    def ok(self):
        return self.exit_code == 0 and not self.stopped


# Python says this on some disks, because a sandbox may not ask Windows where a disk really is. Nothing is wrong then, but it stood in front of every answer
REMARK = re.compile(r"^Failed to find real location of [^\r\n]*(?:\r?\n|\Z)", re.M)


class _Capture:
    """Keeps the start and end of the output, so endless printing cannot fill memory."""

    def __init__(self, limit):
        self.half, self.head, self.tail, self.cut = limit // 2, bytearray(), bytearray(), 0

    def add(self, data):
        room = self.half - len(self.head)
        if room > 0:
            self.head += data[:room]
            data = data[room:]
        self.tail += data
        if len(self.tail) > self.half * 2:
            extra = len(self.tail) - self.half
            self.cut += extra
            del self.tail[:extra]

    def text(self):
        middle = f"\n... {self.cut:,} characters cut ...\n".encode() if self.cut else b""
        return (bytes(self.head) + middle + bytes(self.tail)).decode("utf-8", "replace").replace("\r\n", "\n")


_desktop = None
_desktop_lock = threading.Lock()


def _hidden_desktop():
    global _desktop
    with _desktop_lock:
        if _desktop is None:
            name = f"offline-agent-{os.getpid()}"
            descriptor = C.c_void_p()
            # you, SYSTEM and app containers; low integrity label so the container may open windows on it
            _check(adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(
                "D:(A;;GA;;;OW)(A;;GA;;;SY)(A;;GA;;;IU)(A;;GA;;;AC)S:(ML;;NW;;;LW)", 1, C.byref(descriptor), None),
                "desktop permissions")
            attributes = SECURITY_ATTRIBUTES(C.sizeof(SECURITY_ATTRIBUTES), descriptor, False)
            handle = _check(user.CreateDesktopW(name, None, None, 0, 0x10000000, C.byref(attributes)), "CreateDesktop")
            k32.LocalFree(descriptor)
            _desktop = (name, handle)
        return _desktop[0]


_browser_desktop = None


class Unseen:
    """A hidden browser of our own, on a desktop of its own that nothing in the sandbox can open. Behaves like subprocess.Popen.

    MEASURED: also with --headless Edge tells Windows about its tabs, and every one that was stopped left an empty card
    in Alt+Tab until the next sign-in. On another desktop it cannot tell."""

    def __init__(self, command, handles=(), job=None):
        global _browser_desktop
        with _desktop_lock:
            if _browser_desktop is None:
                name = f"curlicue-pages-{os.getpid()}"
                _browser_desktop = (name, _check(user.CreateDesktopW(name, None, None, 0, 0x10000000, None), "CreateDesktop"))
        startup, info, flags, keep = STARTUPINFOEX(), PROCESS_INFORMATION(), 0x4 | NO_WINDOW, []      # 0x4: starts suspended
        startup.StartupInfo.lpDesktop = "WinSta0\\" + _browser_desktop[0]
        startup.StartupInfo.cb = C.sizeof(startup)
        size = C.c_size_t()
        if handles:                                              # it gets these handles and no others
            k32.InitializeProcThreadAttributeList(None, 1, 0, C.byref(size))
            keep = [C.create_string_buffer(size.value), (W.HANDLE * len(handles))(*handles)]
            _check(k32.InitializeProcThreadAttributeList(keep[0], 1, 0, C.byref(size)), "attribute list")
            _check(k32.UpdateProcThreadAttribute(keep[0], 0, 0x20002, C.byref(keep[1]), C.sizeof(keep[1]), None, None), "process attribute")
            startup.lpAttributeList = C.cast(keep[0], C.c_void_p)
        line = C.create_unicode_buffer(subprocess.list2cmdline([str(part) for part in command]))
        try:
            _check(k32.CreateProcessW(None, line, None, None, bool(handles), flags | 0x80000, None, None, C.byref(startup), C.byref(info)), "Starting the hidden browser")
        finally:
            if handles:
                k32.DeleteProcThreadAttributeList(keep[0])
        k32.CloseHandle(info.hThread)
        self.pid, self._handle = info.dwProcessId, info.hProcess
        try:
            if job:
                job.add(self)
        except OSError:
            self.terminate()
            raise
        ntdll.NtResumeProcess(W.HANDLE(self._handle))

    def poll(self):
        code = W.DWORD()
        if self._handle is None or k32.WaitForSingleObject(self._handle, 0) == 0x102:
            return None
        k32.GetExitCodeProcess(self._handle, C.byref(code))
        return code.value

    def wait(self, timeout=None):
        if k32.WaitForSingleObject(self._handle, 0xFFFFFFFF if timeout is None else int(timeout * 1000)) == 0x102:
            raise subprocess.TimeoutExpired("hidden browser", timeout)
        return self.poll()

    def terminate(self):
        k32.TerminateProcess(self._handle, 1)

    def __del__(self):
        if getattr(self, "_handle", None):
            k32.CloseHandle(self._handle)


def clean_environment(temp, extra=None):
    """Nothing about the user: no profile path, no tokens, no PATH of theirs."""
    root, python = str(config.SYSTEM_ROOT), str(config.SANDBOX_PYTHON.parent)
    env = {
        "SystemRoot": root, "windir": root, "SystemDrive": root[:2], "ComSpec": rf"{root}\System32\cmd.exe",
        "PATH": rf"{python};{root}\System32", "PATHEXT": ".COM;.EXE",
        "TEMP": str(temp), "TMP": str(temp), "HOME": str(temp), "USERPROFILE": str(temp),
        "APPDATA": str(temp), "LOCALAPPDATA": str(temp), "NUMBER_OF_PROCESSORS": "4", "OS": "Windows_NT",
        "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1", "PYTHONUNBUFFERED": "1",
        "MPLBACKEND": "Agg", "SDL_AUDIODRIVER": "dummy",
    }
    env.update(extra or {})
    return env


def run(program, args, project_id, cwd, limits=config.LIMITS, stop: threading.Event | None = None, env=None,
        visible=False, talk=None):
    """Runs one program with a list of arguments. Returns when it and everything it started has ended.
    talk: somebody types while it runs. It gets begin(write) once, and look(text) with all output so far about ten times a second."""
    prepare_runtime()
    program = Path(program)
    if not program.is_absolute() or not program.exists():
        raise FileNotFoundError(f"No such program: {program}")
    temp = config.SANDBOX_DIR / uuid.uuid4().hex[:12]
    temp.mkdir(parents=True)
    sid = _derive_sid(container_name(project_id))
    job = Job(limits.memory_mb, limits.processes, restrict_ui=True, below_normal=True)
    handles, attribute_list = [], None
    try:
        share(temp, sid_text(project_id), "edit")
        inherit = SECURITY_ATTRIBUTES(C.sizeof(SECURITY_ATTRIBUTES), None, True)
        read_end, write_end = W.HANDLE(), W.HANDLE()
        _check(k32.CreatePipe(C.byref(read_end), C.byref(write_end), C.byref(inherit), 0), "CreatePipe")
        k32.SetHandleInformation(read_end, 1, 0)
        nul = k32.CreateFileW("NUL", 0x80000000, 3, C.byref(inherit), 3, 0, None)
        token = _container_token(sid)
        handles = [read_end, nul, token]
        keys, type_end = nul, W.HANDLE()                         # what the program reads as typed in
        if talk:
            keys = W.HANDLE()
            _check(k32.CreatePipe(C.byref(keys), C.byref(type_end), C.byref(inherit), 0), "CreatePipe")
            k32.SetHandleInformation(type_end, 1, 0)
            handles += [keys, type_end]

        size = C.c_size_t()
        k32.InitializeProcThreadAttributeList(None, 2, 0, C.byref(size))
        attribute_list = C.create_string_buffer(size.value)
        _check(k32.InitializeProcThreadAttributeList(attribute_list, 2, 0, C.byref(size)), "attribute list")
        inherited = (W.HANDLE * 2)(write_end, keys)
        jobs = (W.HANDLE * 1)(job.handle)
        for number, value in ((0x20002, inherited), (0x2000D, jobs)):
            _check(k32.UpdateProcThreadAttribute(attribute_list, 0, number, C.byref(value), C.sizeof(value), None, None),
                   "process attribute")

        startup = STARTUPINFOEX()
        startup.StartupInfo.cb = C.sizeof(startup)
        startup.StartupInfo.dwFlags = 0x100
        startup.StartupInfo.hStdInput, startup.StartupInfo.hStdOutput = keys, write_end
        startup.StartupInfo.hStdError = write_end
        if not visible:
            startup.StartupInfo.lpDesktop = "WinSta0\\" + _hidden_desktop()
        startup.lpAttributeList = C.cast(attribute_list, C.c_void_p)
        command = C.create_unicode_buffer(subprocess.list2cmdline([str(program), *map(str, args)]))
        variables = clean_environment(temp, env)
        block = C.create_unicode_buffer("".join(f"{k}={v}\0" for k, v in sorted(variables.items(), key=lambda i: i[0].upper())) + "\0")
        info = PROCESS_INFORMATION()
        started = time.monotonic()
        created = adv.CreateProcessAsUserW(token, str(program), command, None, None, True, 0x80000 | 0x400 | NO_WINDOW,
                                     block, str(cwd), C.byref(startup), C.byref(info))
        error = C.get_last_error()
        k32.CloseHandle(write_end)                                  # so reading ends when the program does
        if not created:
            raise OSError(f"Could not start {program.name} in the sandbox: {C.WinError(error)}")
        k32.CloseHandle(info.hThread)
        handles.append(info.hProcess)

        capture = _Capture(limits.output_chars)

        def reader():
            buffer, count = C.create_string_buffer(65536), W.DWORD()
            while k32.ReadFile(read_end, buffer, 65536, C.byref(count), None) and count.value:
                capture.add(buffer.raw[:count.value])

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        if talk:
            def write(text):
                data = text.encode("utf-8", "replace") + b"\n"
                capture.add(data)                                # as in a terminal: what is typed stands behind the question
                k32.WriteFile(type_end, data, len(data), C.byref(W.DWORD()), None)
            talk.begin(write)
        stopped = ""
        while k32.WaitForSingleObject(info.hProcess, 100) == 0x102:
            if talk:
                talk.look(REMARK.sub("", capture.text()))
            if time.monotonic() - started > limits.seconds:
                stopped = f"it ran longer than {limits.seconds} seconds"
            elif stop is not None and stop.is_set():
                stopped = "you pressed Stop"
            elif job.usage()[1] > limits.written_mb * 1024 * 1024:
                stopped = f"it wrote more than {limits.written_mb} MB to disk"
            if stopped:
                break
        seconds, peak = time.monotonic() - started, job.peak_memory()
        code = W.DWORD()
        if not stopped:
            k32.GetExitCodeProcess(info.hProcess, C.byref(code))
        job.kill()                                                  # including anything it left behind
        deadline = time.monotonic() + 5
        while job.usage()[0] and time.monotonic() < deadline:
            time.sleep(0.02)
        thread.join(3)
        return Result(None if stopped else code.value, REMARK.sub("", capture.text()), round(seconds, 2), stopped, peak // 2**20)
    finally:
        job.kill()
        job.close()
        if attribute_list is not None:
            k32.DeleteProcThreadAttributeList(attribute_list)
        for handle in handles:
            k32.CloseHandle(handle)
        adv.FreeSid(sid)
        away(temp, 3)


def away(folder, seconds=10):
    """Deletes a temporary folder. Windows may hold its files for a moment after the program has ended. Answers whether it is gone."""
    end = time.monotonic() + seconds
    while True:
        shutil.rmtree(folder, ignore_errors=True)
        if not folder.exists():
            return True
        if time.monotonic() > end:
            return False
        time.sleep(0.15)


def tidy(older=86400):
    """What stayed behind because the app was closed or the PC went off in the middle. A folder that a program still uses cannot be renamed, so it stays."""
    for folder in list(config.SANDBOX_DIR.iterdir()) if config.SANDBOX_DIR.is_dir() else ():
        try:
            if folder.is_dir() and time.time() - folder.stat().st_ctime > older:
                away(folder.rename(folder.with_name(f"old-{uuid.uuid4().hex[:12]}")), 1)
        except OSError:
            pass
