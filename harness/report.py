"""A report for whoever helps when something does not work. It is only written when the user asks for it, shown in full, and sent only when the user presses Send.
It holds what the computer is made of, and what went wrong lately. No chats, no folders, no names of people, and nothing of private mode."""
import collections
import getpass
import json
import os
import platform
import re
import subprocess
import time
import urllib.error
import urllib.request
import winreg
from pathlib import Path

import config
from harness import monitor
from harness.files import CommandError

SAID = collections.deque(maxlen=10)                              # what went wrong since the app was opened, only in memory
BAD = re.compile(r"\b(error|failed|failure|lost|abort\w*|exception|assert\w*|out of memory|unable|cannot|not supported|invalid)\b", re.I)
_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


def remember(where, what, detail=""):
    text = " ".join(f"{what} {f'({detail})' if detail else ''}".split())[:700]
    if SAID and SAID[-1][1:] == (where, text):                   # the same again
        SAID.pop()
    SAID.append((time.time(), where, text))


def clean(text, home=None, user=None, machine=None):
    """Without what says who somebody is or where their files are."""
    home, user, machine = str(home or Path.home()), user or getpass.getuser(), machine or os.environ.get("COMPUTERNAME", "")
    for way in (home, home.replace("\\", "/"), home.replace("\\", "\\\\")):
        text = re.sub(re.escape(way), "~", text, flags=re.I)
    part = r"(?:(?![a-z]:[\\/])[^\\/\r\n\"'<>|:*?,;])+"                  # one folder: up to a comma, or to the next path
    text = re.sub(rf"(?i)(?:\b[a-z]:|~)(?:[\\/]+{part})*[\\/]+({part})", r"…\\\1", text)       # of a path only the last part
    for name, instead in ((user, "[you]"), (machine, "[this PC]")):
        if len(name) > 2:
            text = re.sub(rf"(?i)(?<!\w){re.escape(name)}(?!\w)", instead, text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[address]", text)
    text = re.sub(r"\b[0-9a-fA-F]{24,}\b|\b(?:gh[pousr]|hf|sk)[_-]\w{12,}", "[key]", text)
    for model in config.PRIVATE_MODELS.values():
        for name in {model.name, model.path.name, model.path.stem}:
            text = text.replace(name, "[a private model]")
    return text


def drivers():
    """[(graphics chip, version of its driver, its date)]"""
    found = []
    for number in sorted(monitor.working() or range(12)):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{_CLASS}\\{number:04}") as key:
                name, version, date = (str(winreg.QueryValueEx(key, k)[0]) for k in ("DriverDesc", "DriverVersion", "DriverDate"))
                if "Basic Display" not in name and "Virtual" not in name:
                    found.append((name, version, date))
        except OSError:
            continue
    return found


def _program():
    try:
        ran = subprocess.run([str(config.LLAMA_SERVER), "--version"], capture_output=True, text=True, errors="replace", timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        found = re.search(r"version:\s*(.+)", ran.stdout + ran.stderr)
        return found[1].strip()[:80] if found else f"does not say its version (ended with {ran.returncode})"
    except FileNotFoundError:
        return "is missing"
    except (OSError, subprocess.SubprocessError) as error:
        return f"does not start: {error}"


def _logs(most=8):
    """The last bad lines of the model program. It only writes a log for the Agent and the tests, never for chats."""
    lines = []
    try:
        files = sorted((f for f in config.LOGS_DIR.glob("*-server.log")), key=lambda f: -f.stat().st_mtime)[:2]
        files += [f for f in (config.LOGS_DIR / "errors.log",) if f.exists()]
        for file in files:
            if time.time() - file.stat().st_mtime > 7 * 86400 or file.name.removesuffix("-server.log") in config.PRIVATE_MODELS:
                continue
            bad_line = re.compile(r"^[\w.]*(Error|Exception)\b") if file.name == "errors.log" else BAD      # of our own mistakes only their last line: above it stands program text
            with file.open("rb") as f:
                f.seek(max(0, file.stat().st_size - 200_000))
                bad = [line.strip()[:220] for line in f.read().decode("utf-8", "replace").splitlines() if bad_line.search(line)]
            lines += list(dict.fromkeys(bad))[-most:]
    except OSError:
        pass
    return lines


def write(results=()):
    reading = monitor.reading()
    rows = [f"Curlicue {config.VERSION}", f"Windows {platform.release()}, build {platform.version()}", f"Memory: {reading['ram_total'] / 1024:.0f} GB, {reading['ram_free'] / 1024:.1f} GB free"]
    sizes = dict(monitor.graphics())
    rows += [f"Graphics: {name}, {sizes.get(name, 0) / 1024:.0f} GB of its own, driver {version} of {date}" for name, version, date in drivers()] or ["Graphics: none found"]
    rows.append(f"llama.cpp {_program()}")
    rows.append("Models: " + ("none" if config.NO_MODELS else "; ".join(f"{m.path.name}{'' if m.path.exists() else ' (missing)'}" for m in config.MODELS.values()) or "none"))
    rows += ["", "What went wrong since it was opened:"] + ([f"- {time.strftime('%H:%M', time.localtime(at))} {where}: {what}" for at, where, what in SAID] or ["- nothing that Curlicue noticed"])
    logs = _logs()
    if logs:
        rows += ["", "Last errors in the logs:"] + [f"- {line}" for line in logs]
    return clean("\n".join(rows))


def send(text, open_=urllib.request.urlopen):
    """What the user read and changed, as it stands there. Gives the number of the report."""
    text = text.strip() if isinstance(text, str) else ""
    if len(text) < 20:
        raise CommandError("The report is empty.")
    if len(text) > 20_000:
        raise CommandError("The report is too long. Take something out.")
    asked = urllib.request.Request(config.REPORT_URL, json.dumps({"text": text, "version": config.VERSION}).encode(), {"Content-Type": "application/json", "User-Agent": "curlicue"}, method="POST")
    try:
        with open_(asked, timeout=20) as reply:
            return int(json.loads(reply.read(2000))["number"])
    except urllib.error.HTTPError as error:
        try:
            why = str(json.loads(error.read(2000))["error"])[:200]
        except (ValueError, KeyError, TypeError, OSError):
            why = "The report was not taken. Try again later."
        raise CommandError(why) from None
    except (OSError, ValueError, KeyError, TypeError):
        raise CommandError("The report could not be sent. Are you online? You can copy it instead.") from None
