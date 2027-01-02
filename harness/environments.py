"""Package packs: downloads wheels once, then makes Python environments from them with no internet (PLAN.md section 11)."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import config
from harness import files
from harness.files import CommandError
from harness.sandbox import ALL_APP_PACKAGES, NO_WINDOW, share

PACKS = {
    "Core": ["numpy", "pillow", "matplotlib", "pytest", "hypothesis", "ruff", "tqdm", "pyyaml", "pydantic", "python-dateutil"],
    "Games": ["pygame-ce", "arcade", "pyglet", "pymunk"],
    "Data": ["pandas", "scipy", "scikit-learn", "sympy", "networkx", "polars", "seaborn", "plotly"],
    "Images": ["opencv-python-headless", "scikit-image", "imageio"],
    "Web": ["flask", "fastapi", "uvicorn", "jinja2", "httpx", "requests", "beautifulsoup4", "lxml"],
    "Documents": ["python-docx", "python-pptx", "openpyxl", "reportlab", "pypdf", "markdown"],
    "Desktop and terminal": ["customtkinter", "rich", "textual", "typer"],
    "Audio": ["sounddevice", "soundfile"],
}
SIZES_FILE = config.DATA_DIR / "pack-sizes.json"
_mending = threading.Lock()


def whole():
    """The sandbox's Python as environments need it. The installer copied it without pip, and until 1.45 also without what venv starts from."""
    python = config.SANDBOX_PYTHON
    if not python.exists():
        raise CommandError("The sandbox's own Python is not on this computer. Run the installer again.")
    with _mending:
        scripts, own = python.parent / "Lib" / "venv" / "scripts", Path(sys.base_prefix) / "Lib" / "venv" / "scripts"
        if not (scripts / "nt" / "venvlauncher.exe").exists() and own.is_dir():
            shutil.copytree(own, scripts, dirs_exist_ok=True)
        if not (python.parent / "Lib" / "site-packages" / "pip" / "__main__.py").exists():      # it comes with Python, so this needs no internet
            done = subprocess.run([str(python), "-m", "ensurepip"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW, timeout=300)
            if done.returncode:
                raise CommandError("pip could not be set up: " + " ".join(done.stderr.strip().splitlines()[-3:])[:500])


def _pip(*args, python=None, timeout=3600):
    if not python:
        whole()
    done = subprocess.run([str(python or config.SANDBOX_PYTHON), "-m", "pip", "--disable-pip-version-check", "--no-input", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW, timeout=timeout,
                          env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})      # package descriptions hold every kind of letter
    if done.returncode:
        raise CommandError("pip could not do that: " + " ".join(done.stderr.strip().splitlines()[-3:])[:500])
    return done.stdout


def packages(packs):
    unknown = [p for p in packs if p not in PACKS]
    if unknown or not packs:
        raise CommandError(f"Unknown pack: {', '.join(unknown)}" if unknown else "Choose at least one pack.")
    return [name for pack in packs for name in PACKS[pack]]


def measure(packs):
    """Asks PyPI how big these packs are, WITHOUT downloading the packages. Needs internet."""
    report = json.loads(_pip("install", "--dry-run", "--ignore-installed", "--only-binary=:all:", "--quiet", "--report", "-", *packages(packs)))
    wheels, total = [], 0
    import urllib.request
    for item in report["install"]:
        url = item["download_info"]["url"]
        size = int(urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20).headers.get("Content-Length", 0))
        wheels.append({"name": item["metadata"]["name"], "version": item["metadata"]["version"], "bytes": size})
        total += size
    return {"files": wheels, "bytes": total}


def saved_sizes():
    return files.kept(SIZES_FILE, {}, lambda s: all(isinstance(size, dict) for size in s.values()))


def downloaded():
    """Names of packages whose wheels are on disk."""
    if not config.WHEELS_DIR.exists():
        return set()
    return {re.sub(r"[-_.]+", "-", f.name.split("-")[0]).lower() for f in config.WHEELS_DIR.glob("*.whl")}


def pack_ready(pack):
    have = downloaded()
    return all(re.sub(r"[-_.]+", "-", name).lower() in have for name in PACKS[pack])


def download(packs):
    """Downloads wheels. Only ever called when the user presses Download and has seen the size.
    pip checks every file against PyPI's published hash and reuses what is already there."""
    config.WHEELS_DIR.mkdir(parents=True, exist_ok=True)
    _pip("download", "--only-binary=:all:", "--dest", str(config.WHEELS_DIR), *packages(packs))


def create(name, packs):
    """Makes an environment offline from downloaded wheels."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,30}", name or ""):
        raise CommandError("Use a short name with letters and numbers.")
    folder = config.ENVIRONMENTS_DIR / name
    if folder.exists():
        raise CommandError(f"There is already an environment called {name}.")
    names = packages(packs) if packs else []
    missing = [p for p in packs if not pack_ready(p)]
    if missing:
        raise CommandError(f"Download these packs first: {', '.join(missing)}.")
    whole()
    config.ENVIRONMENTS_DIR.mkdir(parents=True, exist_ok=True)
    try:
        made = subprocess.run([str(config.SANDBOX_PYTHON), "-m", "venv", str(folder)], creationflags=NO_WINDOW, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if made.returncode:
            raise CommandError("The environment could not be made: " + " ".join((made.stderr or made.stdout).strip().splitlines()[-3:])[:500])
        if names:
            _pip("install", "--no-index", "--find-links", str(config.WHEELS_DIR), *names, python=folder / "Scripts" / "python.exe")
        share(folder, ALL_APP_PACKAGES, "read")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)                # half an environment is worse than none
        raise
    (folder / "packs.json").write_text(json.dumps({"packs": packs, "packages": names}), "utf-8")


def environments():
    if not config.ENVIRONMENTS_DIR.exists():
        return []
    return [{"name": f.parent.name, **json.loads(f.read_text("utf-8"))} for f in sorted(config.ENVIRONMENTS_DIR.glob("*/packs.json"))]


def python_for(name):
    if name:
        python = config.ENVIRONMENTS_DIR / name / "Scripts" / "python.exe"
        if python.exists():
            return python
    return config.SANDBOX_PYTHON


def describe(name):
    """Tells the models exactly which packages they have."""
    found = next((e for e in environments() if e["name"] == name), None) if name else None
    if found and found["packages"]:
        return f"Available packages: the standard library and {', '.join(found['packages'])}. Nothing else is installed."
    return "Only the Python standard library is installed (it includes tkinter). There is no numpy, pygame, requests or any other package."
