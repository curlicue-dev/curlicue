"""Makes the file that can be sent to somebody: Curlicue with its own Python, for a computer that has neither Python nor Git. And a small one
with the app alone, from which the copies that are out there update themselves. Both belong to a release on GitHub (see AGENTS.md).
It holds exactly what git has at the last commit, so nothing private can get in. Usage: python tools/pack.py [folder for the file]"""
import hashlib
import io
import json
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
import config                                               # noqa: E402

PYTHON = "3.13.17"
SOURCE = f"https://www.python.org/ftp/python/{PYTHON}"
LEFT_OUT = ("Doc/", "libs/", "include/", "__install__.json", "Lib/idlelib/", "Lib/turtledemo/")

START = r"""@echo off
cd /d "%~dp0"
if not exist "python\pythonw.exe" (
  echo Please unpack the whole zip first: right-click it and choose "Extract All...".
  echo Then open "Install Curlicue" in the folder that you get.
  pause
  exit /b 1
)
start "" "python\pythonw.exe" "app\setup_window.py" %*
"""

GUIDE = """Curlicue {version}
{line}

Your own AI, on your own Windows PC.


INSTALL

1. Unpack the whole zip: right-click it, then "Extract All...".
2. Open the new folder and double-click "Install Curlicue".
   Windows may warn you, because the file is not signed:
   click "More info", then "Run anyway". Only do that if you
   got this file from somebody you trust.
3. Wait a few minutes. It downloads llama.cpp (about 30 MB),
   the program that runs models.
4. Curlicue opens, helps you pick a first model for your graphics
   card, and downloads it (2 to 26 GB).

Afterwards Curlicue is in the Start menu, and you can delete this
folder and the zip.


YOU NEED

- Windows 10 or 11, 64-bit
- 8 GB of memory at the very least, 16 GB is better
- A graphics card helps a lot. Without one it works, but slowly.


GOOD TO KNOW

- Chats and pictures stay on your computer.
- It looks for new versions by itself, and installs them when you
  open it. Settings has a switch for that. Running the installer of
  a newer file works too. Chats, models and settings stay.
- The installer shows where the app and your models go, and you can
  change both. If you do not: the app is in
  %LOCALAPPDATA%\\Programs\\Curlicue, and models and chats are in
  C:\\Curlicue (or on another disk, if C: is nearly full).
- To remove Curlicue: Windows Settings, Apps, Curlicue, Uninstall.
  Your chats, pictures and models stay until you delete their
  folder.
"""


def get(address):
    with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue"}), timeout=60) as answer:
        return answer.read()


def python():
    """The complete Python for Windows from python.org, checked against the sum that they give. Kept, so that the next time is quick."""
    kept = config.DATA_DIR / "pack" / f"python-{PYTHON}-amd64.zip"
    address = f"{SOURCE}/{kept.name}"
    wanted = next(v["hash"]["sha256"] for v in json.loads(get(f"{SOURCE}/windows-{PYTHON}.json"))["versions"] if v["url"] == address)
    if not kept.exists() or hashlib.sha256(kept.read_bytes()).hexdigest() != wanted:
        data = get(address)
        if hashlib.sha256(data).hexdigest() != wanted:
            sys.exit("Python arrived damaged. Try again.")
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(data)
    return kept


def build(out, runtime):
    """Writes the file and answers its path."""
    git = lambda *words: subprocess.run([str(config.GIT) if config.GIT.exists() else "git", "-c", "core.autocrlf=false", *words], cwd=HOME, capture_output=True, check=True).stdout
    if git("status", "--porcelain").strip():
        sys.exit("Commit the changes first: only what git has is packed.")
    top, out = f"Curlicue-{config.VERSION}", Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{top}-windows.zip"
    windows = lambda text: text.replace("\n", "\r\n").encode("ascii")
    small = zipfile.ZipFile(out / f"{top}-update.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9)
    with small, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr(f"{top}/START HERE.txt", windows(GUIDE.format(version=config.VERSION, line="=" * (9 + len(config.VERSION)))))
        z.writestr(f"{top}/Install Curlicue.cmd", windows(START))
        with zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", "HEAD"))) as app:
            for name in app.namelist():
                if not name.endswith("/"):
                    z.writestr(f"{top}/app/{name}", app.read(name))
                    small.writestr(f"app/{name}", app.read(name))
        with zipfile.ZipFile(runtime) as own:
            for name in own.namelist():
                if not name.endswith("/") and not name.startswith(LEFT_OUT):
                    z.writestr(f"{top}/python/{name}", own.read(name))
    return target


if __name__ == "__main__":
    file = build(sys.argv[1] if len(sys.argv) > 1 else config.DATA_DIR / "pack", python())
    print(f"{file}\n{file.stat().st_size / 2**20:.0f} MB, sha256 {hashlib.sha256(file.read_bytes()).hexdigest()}")
