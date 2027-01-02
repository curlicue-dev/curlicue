"""Live readings for the gauges: RAM, GPU memory, pagefile, power, disk, and which model programs are running."""
import ctypes as C
import functools
import shutil
import threading
import time
import uuid
import winreg
from ctypes import wintypes as W

import config

k32 = C.WinDLL("kernel32", use_last_error=True)
pdh = C.WinDLL("pdh")
psapi = C.WinDLL("psapi", use_last_error=True)

MODEL_PROGRAMS = ("llama-server.exe", "llama-cli.exe", "llama-bench.exe", "sd-cli.exe", "sd-server.exe")


class _Memory(C.Structure):
    _fields_ = [("length", W.DWORD), ("load", W.DWORD)] + [(n, C.c_ulonglong) for n in (
        "total", "available", "total_commit", "available_commit", "total_virtual", "available_virtual", "extended")]


class _Power(C.Structure):
    _fields_ = [("ac", C.c_ubyte), ("flag", C.c_ubyte), ("percent", C.c_ubyte), ("saver", C.c_ubyte),
                ("left", W.DWORD), ("full", W.DWORD)]


class _Process(C.Structure):
    _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("pid", W.DWORD), ("heap", C.c_size_t), ("module", W.DWORD),
                ("threads", W.DWORD), ("parent", W.DWORD), ("priority", C.c_long), ("flags", W.DWORD),
                ("name", W.WCHAR * 260)]


class _Value(C.Structure):
    _fields_ = [("status", W.DWORD), ("value", C.c_double)]


class _Counters(C.Structure):
    _fields_ = [("cb", W.DWORD), ("faults", W.DWORD)] + [(n, C.c_size_t) for n in (
        "peak_ws", "ws", "a", "b", "c", "d", "pagefile", "peak_pagefile", "private")]


class _Item(C.Structure):
    _fields_ = [("name", W.LPWSTR), ("value", _Value)]


k32.CreateToolhelp32Snapshot.restype = W.HANDLE
k32.OpenProcess.restype = W.HANDLE
for _f in (k32.Process32FirstW, k32.Process32NextW):
    _f.argtypes = [W.HANDLE, C.POINTER(_Process)]
k32.CloseHandle.argtypes = [W.HANDLE]
k32.QueryFullProcessImageNameW.argtypes = [W.HANDLE, W.DWORD, W.LPWSTR, C.POINTER(W.DWORD)]
psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, C.c_void_p, W.DWORD]
pdh.PdhOpenQueryW.argtypes = [W.LPCWSTR, C.c_size_t, C.POINTER(W.HANDLE)]
pdh.PdhAddEnglishCounterW.argtypes = [W.HANDLE, W.LPCWSTR, C.c_size_t, C.POINTER(W.HANDLE)]
pdh.PdhCollectQueryData.argtypes = [W.HANDLE]
pdh.PdhGetFormattedCounterArrayW.argtypes = [W.HANDLE, W.DWORD, C.POINTER(W.DWORD), C.POINTER(W.DWORD), C.c_void_p]


def stay_awake(on):
    """Tells Windows whether this PC may go to sleep by itself. It counts for the thread that says it, and ends with that. The screen may go dark all the same."""
    C.windll.kernel32.SetThreadExecutionState(C.c_uint32(0x80000001 if on else 0x80000000))


def free_mb():
    memory = _Memory(C.sizeof(_Memory))
    k32.GlobalMemoryStatusEx(C.byref(memory))
    return memory.available // 2**20


def promise_mb():
    """How much memory Windows may still promise: all of it together may not go over the RAM and the page file, whether it is used or not. What stands on the graphics card counts too.
    FOUND on a real computer: 16 GB of RAM were free, this was used up, and four models in a row ended with words about the graphics card."""
    memory = _Memory(C.sizeof(_Memory))
    k32.GlobalMemoryStatusEx(C.byref(memory))
    return memory.available_commit // 2**20 + _may_grow(memory.total // 2**20, (memory.total_commit - memory.total) // 2**20)


def _may_grow(ram, now):
    """MB that the page file may still get bigger by itself. FOUND: it went from 10 to 20 GB when it was needed, and what Windows could still give was told 8 GB too low."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management") as key:
            return page_room(winreg.QueryValueEx(key, "PagingFiles")[0], ram, now, lambda place: [n // 2**20 for n in shutil.disk_usage(place)[::2]])
    except (OSError, ValueError, TypeError):
        return 0


def page_room(rows, ram, now, drive):
    """rows: as in the registry, "C:\\pagefile.sys 10000 20000". Without numbers, with 0 0 or with "?:" Windows chooses: three times the RAM at most, and an eighth of the drive.
    drive: (MB in all, MB free) of one."""
    most = 0
    for row in rows:
        path, *sizes = row.rsplit(" ", 2) if row.count(" ") >= 2 else [row]
        whole, free = drive("C:\\" if path.startswith("?") else path[:3])
        fixed = int(sizes[1]) if sizes else 0
        most += min(fixed or min(max(3 * ram, 4096), whole // 8), now + free)
    return max(0, most - now)


def processes():
    """[(pid, parent pid, name)] of everything running."""
    snapshot, entry, rows = k32.CreateToolhelp32Snapshot(2, 0), _Process(), []
    entry.size = C.sizeof(entry)
    more = k32.Process32FirstW(snapshot, C.byref(entry))
    while more:
        rows.append((entry.pid, entry.parent, entry.name))
        more = k32.Process32NextW(snapshot, C.byref(entry))
    k32.CloseHandle(snapshot)
    return rows


def model_programs(ours=()):
    """Model programs that the harness did not start."""
    return [(pid, name) for pid, _, name in processes() if name.lower() in MODEL_PROGRAMS and pid not in ours]


def process_mb(pid):
    handle = k32.OpenProcess(0x1000, False, pid)
    if not handle:
        return 0
    counters = _Counters(C.sizeof(_Counters))
    psapi.GetProcessMemoryInfo(handle, C.byref(counters), C.sizeof(counters))
    k32.CloseHandle(handle)
    return counters.private / 2**20


class _Counter:
    """Sums a Windows performance counter over all its instances."""

    def __init__(self, path):
        self.query, self.counter = W.HANDLE(), W.HANDLE()
        self.lock = threading.Lock()
        self.ok = (pdh.PdhOpenQueryW(None, 0, C.byref(self.query)) == 0 and
                   pdh.PdhAddEnglishCounterW(self.query, path, 0, C.byref(self.counter)) == 0)

    def read(self):
        """The sum, or None when Windows does not say."""
        rows = self.each()
        return sum(value for _, value in rows) if rows else None

    def each(self):
        """[(what, value)]"""
        if not self.ok:
            return None
        with self.lock:
            pdh.PdhCollectQueryData(self.query)
            size, count = W.DWORD(0), W.DWORD(0)
            pdh.PdhGetFormattedCounterArrayW(self.counter, 0x200, C.byref(size), C.byref(count), None)
            if not size.value:
                return None
            buffer = C.create_string_buffer(size.value)
            if pdh.PdhGetFormattedCounterArrayW(self.counter, 0x200, C.byref(size), C.byref(count), buffer):
                return None
            items = C.cast(buffer, C.POINTER(_Item))
            return [(items[i].name, items[i].value.value) for i in range(count.value)]


DISPLAY = "4d36e968-e325-11ce-bfc1-08002be10318"           # what Windows calls graphics chips
_gpu = _Counter(r"\GPU Adapter Memory(*)\Total Committed")


def gpu_mb():
    value = _gpu.read()
    return None if value is None else round(value / 2**20)


class _Device(C.Structure):
    _fields_ = [("size", W.DWORD), ("kind", C.c_byte * 16), ("node", W.DWORD), ("more", C.c_void_p)]


def working():
    """The registry numbers of the graphics chips that are in the computer and not switched off, or None when Windows does not say.
    The registry also keeps every card that was ever in this computer: after a change of cards the old one would count."""
    try:
        setup, nodes = C.WinDLL("setupapi"), C.WinDLL("cfgmgr32")
        setup.SetupDiGetClassDevsW.restype = C.c_void_p
        setup.SetupDiGetClassDevsW.argtypes = [C.c_void_p, W.LPCWSTR, W.HWND, W.DWORD]
        setup.SetupDiEnumDeviceInfo.argtypes = [C.c_void_p, W.DWORD, C.c_void_p]
        setup.SetupDiGetDeviceRegistryPropertyW.argtypes = [C.c_void_p, C.c_void_p, W.DWORD, C.c_void_p, C.c_void_p, W.DWORD, C.c_void_p]
        setup.SetupDiDestroyDeviceInfoList.argtypes = [C.c_void_p]
        kind = (C.c_byte * 16).from_buffer_copy(uuid.UUID(DISPLAY).bytes_le)
        every = setup.SetupDiGetClassDevsW(kind, None, None, 2)                  # 2: only what is there
    except (OSError, AttributeError):
        return None
    if every in (None, C.c_void_p(-1).value):
        return None
    numbers, one, place = set(), _Device(C.sizeof(_Device)), C.create_unicode_buffer(300)
    try:
        for i in range(64):
            if not setup.SetupDiEnumDeviceInfo(every, i, C.byref(one)):
                break
            state, problem = W.ULONG(0), W.ULONG(0)
            if nodes.CM_Get_DevNode_Status(C.byref(state), C.byref(problem), one.node, 0) == 0 and problem.value in (22, 43):
                continue                                                         # switched off by someone, or stopped by Windows because it failed
            if setup.SetupDiGetDeviceRegistryPropertyW(every, C.byref(one), 9, None, place, C.sizeof(place), None):      # 9: where its driver stands in the registry
                number = place.value.rpartition("\\")[2]
                if number.isdigit():
                    numbers.add(int(number))
    finally:
        setup.SetupDiDestroyDeviceInfoList(every)
    return numbers or None


def graphics():
    """[(name, MB of its own memory)] of the graphics chips, from the registry. A chip that shares the computer's memory has little or none of its own."""
    found, place = [], f"SYSTEM\\CurrentControlSet\\Control\\Class\\{{{DISPLAY}}}"
    for number in sorted(working() or range(12)):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{place}\\{number:04}") as key:
                name = str(winreg.QueryValueEx(key, "DriverDesc")[0])
                try:
                    size = winreg.QueryValueEx(key, "HardwareInformation.qwMemorySize")[0]
                    size = int.from_bytes(size, "little") if isinstance(size, bytes) else int(size)
                except (OSError, ValueError):
                    size = 0
                if "Basic Display" not in name and "Virtual" not in name:
                    found.append((name, size // 2**20))
        except OSError:
            continue
    return found


_card, _by_program = _Counter(r"\GPU Adapter Memory(*)\Dedicated Usage"), _Counter(r"\GPU Process Memory(*)\Dedicated Usage")
_shared = _Counter(r"\GPU Process Memory(*)\Shared Usage")
HELD_MB, _held = 1000, {"least": 0, "again": 0.0}      # what Windows keeps of a card that cannot be looked at
CARD_MB = 3500                       # a chip with this much memory of its own is a graphics card; others use the computer's memory
NAMES = {"llama-server.exe": "The model", "sd-cli.exe": "The picture model", "curlicue.exe": "Curlicue", "msedge.exe": "Edge", "msedgewebview2.exe": "Edge parts in apps", "chrome.exe": "Chrome", 
         "vmmem": "Linux (WSL)", "vmmemwsl": "Linux (WSL)", "code.exe": "VS Code", "pycharm64.exe": "PyCharm", "pythonw.exe": "Python"}


@functools.cache
def own_card():
    """MB of the biggest graphics card, or 0 when the chip shares the computer's memory."""
    from harness import share                                    # it asks this file too
    most = max((mb for name, mb in graphics() if not share.built_in(name)), default=0)
    return most if most >= CARD_MB else 0


def small_card():
    """Is there a graphics card too small to count on, such as a 2 GB one in a laptop? The model programs choose it all the same, before the chip in the processor."""
    from harness import share
    return not own_card() and any(900 <= mb < CARD_MB and "intel" not in name.lower() and not share.built_in(name) for name, mb in graphics())


def _per_program(counter):
    """[(process number, bytes)]"""
    return [(int(what.split("_")[1]), size) for what, size in counter.each() or [] if what.startswith("pid_")]


def _of_windows(handle, name):
    """Is this program a part of Windows? Those are not counted one by one: the window shows them, and what Windows itself keeps, as Windows."""
    if name.lower() in NAMES or name.lower() in MODEL_PROGRAMS:
        return False
    if name.lower() in ("msmpeng.exe", "nissrv.exe", "securityhealthservice.exe"):
        return True
    path, size = C.create_unicode_buffer(1024), W.DWORD(1024)
    if not k32.QueryFullProcessImageNameW(handle, 0, path, C.byref(size)):
        return True                                              # only parts of Windows are closed to us in this way
    return path.value.lower().startswith(str(config.SYSTEM_ROOT).lower() + "\\")


def users(many=5):
    """Which programs use the most memory: {"ram": [[name, MB]], "gpu": [...]}, the small ones together as Other. What is missing from the total is Windows.
    gpu only for a card with memory of its own."""
    rows = processes()
    names, up, ram, card = {pid: name for pid, _, name in rows}, {pid: parent for pid, parent, _ in rows}, {}, {}
    apps = set()
    # Without a card of its own a chip borrows RAM, and Windows does not count that as the program's
    lent = {} if own_card() else dict(_per_program(_shared))
    def called(pid):
        name, over = names[pid].lower(), pid
        while names.get(over, "").lower() == "msedgewebview2.exe":
            over = up.get(over)                          # parts of a window count for the app that the window belongs to
        return NAMES["curlicue.exe"] if names.get(over, "").lower() == "curlicue.exe" else NAMES.get(name, names[pid].removesuffix(".exe").capitalize())
    for pid, name in names.items():
        handle = k32.OpenProcess(0x1000, False, pid) if pid else None
        if not handle:
            continue
        counters = _Counters(C.sizeof(_Counters))
        psapi.GetProcessMemoryInfo(handle, C.byref(counters), C.sizeof(counters))
        windows = _of_windows(handle, name)
        k32.CloseHandle(handle)
        if windows:
            continue
        apps.add(pid)
        # What several copies of a program share would count for each of them. A model's file does count, because it fills memory
        size = max(counters.ws, lent.get(pid, 0)) if name.lower() in MODEL_PROGRAMS else min(counters.ws, counters.private)
        ram[called(pid)] = ram.get(called(pid), 0) + size / 2**20
    for pid, size in _per_program(_by_program) if own_card() else []:
        if pid in apps:
            card[called(pid)] = card.get(called(pid), 0) + size / 2**20
    def top(found):
        rows = sorted(([name, round(mb)] for name, mb in found.items()), key=lambda row: -row[1])
        rest = sum(mb for _, mb in rows[many:])
        return rows[:many] + ([["Other", rest]] if rest else [])

    return {"ram": top(ram), "gpu": top(card)}


def _card_used():
    rows = _card.each()
    return round(max(value for _, value in rows) / 2**20) if rows else None


def free_of(kind):
    """MB that are free now, of RAM or of a graphics card's own memory."""
    return max(0, own_card() - (_card_used() or 0)) if kind == "VRAM" else free_mb()


def model_use():
    """(MB of the card, MB of the computer's memory that the card borrows) of the models that run now, or None without a card of its own or when Windows does not say."""
    if not own_card():
        return None
    names = {pid: name.lower() for pid, _, name in processes()}
    return tuple(round(sum(size for pid, size in _per_program(counter) if names.get(pid) in MODEL_PROGRAMS) / 2**20) for counter in (_by_program, _shared))


def held_mb():
    """MB of the card that Windows and the open programs keep. The least that was seen since the start, so that a game does not change what is suggested. Looked up once a minute."""
    if time.monotonic() >= _held["again"]:
        _held["again"] = time.monotonic() + 60
        used, ours = _card_used(), model_use()
        if used and ours is not None:
            _held["least"] = min(_held["least"] or 1e9, max(500, min(2500, used - ours[0])))
    return _held["least"] or HELD_MB


def card_room(total, held=None):
    """MB for a model on a card with so much memory. MEASURED on a card of 16 GB: 900 MB can never be used, and Windows kept 1.6 to 2.2 GB of the rest.
    Whoever asks fills nine tenths of a room at most, and that last tenth is already there for Windows."""
    most, held = total - 900, min(HELD_MB, total / 10) if held is None else held      # Windows keeps less of a small card
    return round(min(most, (most - held) / 0.9))


def model_room():
    """MB that a model may take on this computer, and whether the graphics chip has memory of its own."""
    memory = _Memory(C.sizeof(_Memory))
    k32.GlobalMemoryStatusEx(C.byref(memory))
    total, own = memory.total // 2**20, own_card()
    if own:
        return card_room(own, held_mb()), True
    from harness import share
    total += max((mb for name, mb in graphics() if share.built_in(name)), default=0)      # set aside for the chip, and then Windows does not count it
    return min(config.GPU_LIMIT_MB or share.limit() or total * 0.5, max(total * 0.7, total - 8192)), False      # half: what Windows lets such a chip have when nobody changed it


class _LastInput(C.Structure):
    _fields_ = [("size", C.c_uint), ("time", C.c_uint)]


def away(seconds):
    """Has nobody used mouse or keys for so long? A film or a game over the whole screen counts as somebody."""
    last, screen = _LastInput(C.sizeof(_LastInput)), C.c_int(0)
    if not C.windll.user32.GetLastInputInfo(C.byref(last)):
        return False
    if C.windll.shell32.SHQueryUserNotificationState(C.byref(screen)) == 0 and screen.value in (2, 3, 4):      # busy, a full screen game, a presentation
        return False
    return ((k32.GetTickCount() - last.time) & 0xFFFFFFFF) >= seconds * 1000


def reading():
    memory = _Memory(C.sizeof(_Memory))
    k32.GlobalMemoryStatusEx(C.byref(memory))
    power = _Power()
    k32.GetSystemPowerStatus(C.byref(power))
    return {
        "time": time.time(),
        "ram_total": memory.total // 2**20,
        "ram_free": memory.available // 2**20,
        "gpu_used": _card_used() if own_card() else gpu_mb(),
        "gpu_own": bool(own_card()),
        "gpu_total": own_card() or config.GPU_LIMIT_MB,
        "gpu_own": bool(own_card()),
        "commit_used": (memory.total_commit - memory.available_commit) // 2**20,
        "commit_total": memory.total_commit // 2**20,
        "disk_free": round(shutil.disk_usage(config.AI_DIR).free / 2**30, 1),
        "plugged_in": power.ac == 1,
        "battery": power.percent if power.percent <= 100 else None,
    }
