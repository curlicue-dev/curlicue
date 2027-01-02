"""How much of the computer's memory its graphics chip may use, when it has none of its own, and whether the user could raise that.

Windows and the maker's program set the limit; this only reads it. MEASURED on a laptop: raising it from 57% to 74% made bigger models run on the chip, and much faster.
"""
import ctypes as C
import functools
import os
import re
import subprocess
import uuid
import winreg
from ctypes import wintypes as W
from pathlib import Path

import config
from harness import monitor

INTEL, AMD, NVIDIA = 0x8086, 0x1002, 0x10DE
LEAST_RAM = 10_000                   # MB: with less, Intel does not offer it
DRIVER = (32, 0, 101, 6974)          # Intel's first driver that can do it
MOST, WORTH = 87, 5                  # percent: more cannot be set, and for less than this it is not worth a restart
PROGRAMS = {INTEL: ("Intel/Intel Graphics Software/IntelGraphicsSoftware.exe",), AMD: ("AMD/CNext/CNext/RadeonSoftware.exe",)}
PAGES = {INTEL: "https://www.intel.com/content/www/us/en/support/detect.html", AMD: "https://www.amd.com/en/support", NVIDIA: "https://www.nvidia.com/en-us/drivers/"}
CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


class _Chip(C.Structure):
    _fields_ = [("name", W.WCHAR * 128), ("maker", W.UINT), ("device", W.UINT), ("sub", W.UINT), ("revision", W.UINT), ("own", C.c_size_t), ("system", C.c_size_t), ("shared", C.c_size_t),
                ("luid", C.c_longlong), ("flags", W.UINT)]


def _call(thing, number, *values, types=()):
    table = C.cast(C.cast(thing, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))
    return C.WINFUNCTYPE(C.c_long, C.c_void_p, *types)(table[number])(thing, *values)


@functools.lru_cache(1)
def chips():
    """[(name, maker, MB of its own, MB it may share)] as Windows tells every program. It only changes with a restart."""
    factory, found = C.c_void_p(), []
    try:
        if C.WinDLL("dxgi").CreateDXGIFactory1(C.byref((C.c_ubyte * 16).from_buffer_copy(uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le)), C.byref(factory)) or not factory:
            return ()
        for number in range(16):
            chip, about = C.c_void_p(), _Chip()
            if _call(factory, 12, number, C.byref(chip), types=(W.UINT, C.c_void_p)):
                break
            if not _call(chip, 10, C.byref(about), types=(C.c_void_p,)) and not about.flags & 2:      # 2: no chip, but a program that plays one
                found.append((about.name, about.maker, about.own >> 20, about.shared >> 20))
            _call(chip, 2)
        _call(factory, 2)
    except (OSError, AttributeError, ValueError):
        pass
    return tuple(found)


def limit():
    """MB that a chip without memory of its own may use, or 0 if Windows does not say."""
    return max((own + shared for _, _, own, shared in chips()), default=0)


def _asked(place, name):
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, place) as key:
            return str(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return ""


def _processor():
    return _asked(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")


def _driver(name):
    """The version of the driver of this chip, as numbers."""
    for number in range(12):
        if _asked(f"{CLASS}\\{number:04}", "DriverDesc") == name:
            return tuple(int(n) for n in re.findall(r"\d+", _asked(f"{CLASS}\\{number:04}", "DriverVersion")))
    return ()


def _program(maker):
    return next((p for p in (Path(os.environ.get("ProgramW6432") or "C:/Program Files") / rest for rest in PROGRAMS[maker]) if p.exists()), None)


def built_in(name):
    """Is it a part of the processor? Then memory of its own is only set aside from the computer's memory: 890M, 8060S, or no number at all."""
    return bool(re.search(r"Radeon(\(TM\))?\s+(\d{3,4}[MS]\b|Graphics)", name))


def able(maker, processor):
    """Can its maker's program change the limit? Intel: Core Ultra from series 2. AMD: the Ryzen AI ones."""
    if maker == INTEL:
        return bool(re.search(r"Core\(TM\) Ultra X?\d (?:processor )?[2-9]\d\d", processor, re.I))
    return maker == AMD and bool(re.search(r"Ryzen AI", processor, re.I))


_sees = {}                           # (program, when it was changed): does it find a chip?


def blind():
    """{maker, page} when the program that runs the models finds no graphics chip, or None. Then the processor does all of it, several times slower, and nothing else would say why.
    Mostly the driver is missing or too old. Asked once for each version of the program."""
    program = config.LLAMA_SERVER
    try:
        key = str(program), program.stat().st_mtime_ns
        if key not in _sees:
            ran = subprocess.run([str(program), "--list-devices"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
            rows = ran.stdout.partition("Available devices:")
            if ran.returncode or not rows[1]:                    # an old version, or it does not start at all: that is another trouble
                return None
            _sees[key] = re.search(r"^\s+\w+\d+: ", rows[2], re.M) is not None
    except (OSError, subprocess.SubprocessError):
        return None
    if _sees[key]:
        return None
    maker = next((m for _, m, _, _ in sorted(chips(), key=lambda c: -c[2]) if m in PAGES), 0)
    return {"maker": {INTEL: "Intel", AMD: "AMD", NVIDIA: "NVIDIA"}.get(maker, ""), "page": PAGES.get(maker, "")}


def advice():
    """What the window says about it, or None when there is nothing to gain or no way to do it: {maker, now, to, room, gets, program, old, page}."""
    name, maker, own, shared = max(chips(), key=lambda c: c[2] + c[3], default=("", 0, 0, 0))
    total = monitor.reading()["ram_total"] + (own if built_in(name) else 0)
    if monitor.own_card() or total < LEAST_RAM or not shared or not able(maker, _processor()):
        return None
    now = round(100 * (own + shared) / total)
    rest = max(4096, total * 0.2)                                # Windows and the open programs need something too
    most = min(MOST, int(100 * (total - rest) / total))
    if maker == AMD:                                             # there a part is set aside, and half of what is left is shared as well
        aside = next((n for n in (96, 64, 48, 32, 24, 16, 12, 8, 6, 4) if n * 1024 <= total * 0.5 + 512), 0)
        most = min(most, round(100 * (aside * 1024 + (total - aside * 1024) / 2) / total))
    if most - now < WORTH:
        return None
    return {"maker": "intel" if maker == INTEL else "amd", "now": now, "to": most, "room": own + shared, "gets": round(total * most / 100), "total": total, "aside": aside if maker == AMD else 0,
            "program": bool(_program(maker)), "old": maker == INTEL and bool(_driver(name)) and _driver(name) < DRIVER, "page": PAGES[maker]}


def open_program():
    """The maker's own program, in front of the user. Nothing is changed in it from here."""
    seen = advice()
    place = seen and _program(INTEL if seen["maker"] == "intel" else AMD)
    if not place:
        return False
    os.startfile(place)
    return True
