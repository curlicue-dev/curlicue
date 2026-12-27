"""Sets up Curlicue on this computer: py -3.13 install.py

It makes the Python environment, the folders and an entry in the Start menu, copies Python for the sandbox, and downloads llama.cpp, the
program that runs models, from its official page. What is there already stays as it is, so running it again does no harm.

  --amd      the build for newer Radeon cards (ROCm) instead of the one that works on most cards (Vulkan)
  --nvidia   the build for NVIDIA cards (CUDA)
  --offline  download nothing
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HOME = Path(__file__).resolve().parent
RELEASES = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"
BUILDS = {"--amd": r"llama-b\d+-bin-win-(rocm|hip)[\w.-]*-x64\.zip", "--nvidia": r"llama-b\d+-bin-win-cuda-[\d.]+-x64\.zip", "": r"llama-b\d+-bin-win-vulkan-x64\.zip"}


def ask(address):
    return urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue"}), timeout=60)


def choose(releases, kind):
    """The files to download from the newest release that has this build. The CUDA build needs a second one with NVIDIA's own files."""
    for release in releases:
        files = {a["name"]: a for a in release["assets"]}
        found = sorted(name for name in files if re.fullmatch(BUILDS[kind], name))
        if found:
            wanted = [files[found[-1]]]
            extra = "cudart-llama-" + found[-1].split("-", 2)[2]
            return release["tag_name"], wanted + ([files[extra]] if extra in files else [])
    raise SystemExit("There is no such build in the newest releases. Download one yourself: github.com/ggml-org/llama.cpp/releases")


def fetch(asset, folder):
    """Downloads one file, compares it with the fingerprint that GitHub gives, and unpacks it."""
    print(f"  {asset['name']}, {asset['size'] / 2**20:.0f} MB")
    file, seen = folder / asset["name"], hashlib.sha256()
    with ask(asset["browser_download_url"]) as answer, open(file, "wb") as out:
        while piece := answer.read(2**20):
            seen.update(piece)
            out.write(piece)
    if asset.get("digest") != f"sha256:{seen.hexdigest()}":
        raise SystemExit("The download is damaged or was changed. Run this again.")
    with zipfile.ZipFile(file) as packed:
        packed.extractall(folder / "unpacked")               # leaves out ".." and drive letters by itself


def llama(target, kind):
    with ask(RELEASES) as answer:
        tag, assets = choose(json.load(answer), kind)
    print(f"Downloading llama.cpp {tag}:")
    with tempfile.TemporaryDirectory(dir=target.parent, ignore_cleanup_errors=True) as box:
        for asset in assets:
            fetch(asset, Path(box))
        program = next((Path(box) / "unpacked").rglob("llama-server.exe"), None)
        if not program:
            raise SystemExit("llama-server.exe is not in that download.")
        shutil.move(program.parent, target)


def main():
    sys.stdout.reconfigure(line_buffering=True)              # in order with what the programs it starts say
    if sys.platform != "win32" or sys.version_info[:2] != (3, 13):
        raise SystemExit("This needs Windows and Python 3.13. Start it with: py -3.13 install.py")
    kinds = [a for a in sys.argv[1:] if a in BUILDS]
    if len(kinds) > 1 or set(sys.argv[1:]) - {*BUILDS, "--offline"}:
        raise SystemExit(__doc__)
    python = HOME / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        print("Making the Python environment")
        subprocess.run([sys.executable, "-m", "venv", str(HOME / ".venv")], check=True)
    sys.path.insert(0, str(HOME))
    import config                                            # makes the folders
    if config.PROBLEM:
        raise SystemExit(config.PROBLEM)
    config.APPS_DIR.mkdir(parents=True, exist_ok=True)
    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    if not config.SANDBOX_PYTHON.exists():
        print("Copying Python for the sandbox")
        shutil.copytree(sys.base_prefix, config.SANDBOX_PYTHON.parent, dirs_exist_ok=True, ignore=shutil.ignore_patterns("site-packages", "Doc", "test", "__pycache__", "Scripts"))
    if not config.LLAMA_SERVER.exists() and "--offline" not in sys.argv:
        usual = config.APPS_DIR / "llama.cpp"
        if config.LLAMA_SERVER.parent != usual or usual.exists():
            print(f"Left alone: {config.LLAMA_SERVER} is missing, but it is not a new, usual folder.")
        else:
            llama(usual, kinds[0] if kinds else "")
    print("Trying out the app")
    if subprocess.run([str(python), "main.py", "--check"], cwd=HOME).returncode:
        raise SystemExit("The app does not start. What it says is above.")
    subprocess.run([str(python), "-m", "harness.taskbar"], cwd=HOME, check=True)
    print("\nWhat is here:")
    for what, there, how in (("Edge, for the window", config.EDGE.exists(), "comes with Windows"), ("Git, for updates, sync and undo", config.GIT.exists(), "winget install -e --id Git.Git"),
                             ("llama.cpp, for models", config.LLAMA_SERVER.exists(), "run this again without --offline"), ("Python for the sandbox", config.SANDBOX_PYTHON.exists(), "run this again"),
                             ("stable-diffusion.cpp, for pictures", config.SD_CLI.exists(), "optional, see docs/SETUP.md"), ("Voice", config.WHISPER.exists() and config.SPEECH_ENGINE.exists(), "optional, see docs/SETUP.md")):
        print(f"  {'yes' if there else 'no ':4} {what}" + ("" if there else f" ({how})"))
    if config.LLAMA_SERVER.exists():
        done = subprocess.run([str(config.LLAMA_SERVER), "--list-devices"], capture_output=True, text=True, errors="replace")
        devices = re.findall(r"^\s+(\w+\d+: .+)$", done.stdout + done.stderr, re.M)
        print("\nGraphics that llama.cpp sees:\n  " + ("\n  ".join(devices) or "none: update the graphics driver"))
        if len(devices) > 1:
            print("There is more than one. Models should use only the big one: see “Two graphics chips” in docs/SETUP.md.")
    print("\nReady. Open Curlicue from the Start menu and go to Models.")


if __name__ == "__main__":
    main()
