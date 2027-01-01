"""Sets up Curlicue on this computer: py -3.13 install.py

It makes the Python environment, the folders and an entry in the Start menu, copies Python for the sandbox, and downloads llama.cpp, the
program that runs models, from its official page. What is there already stays as it is, so running it again does no harm.

  --amd      the build for newer Radeon cards (ROCm) instead of the one that works on most cards (Vulkan)
  --nvidia   the build for NVIDIA cards (CUDA)
  --offline  download nothing

The file that is made for sending (tools/pack.py) brings its own Python and starts this by itself with --packed: then the app is first
copied to a place of its own, so that the unpacked folder can be thrown away. With --window it talks to setup_window.py: a line that
starts with @part says how far a download is, and one with @ask is a question, answered with y or n.
  --place=FOLDER   where the app goes, instead of the usual place
  --home=FOLDER    where models, chats and pictures go
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME))                            # the packed Python does not look here by itself
from harness import trust  # noqa: E402

trust.use()
def spare(folder, names):
    """What the sandbox's Python does not need. Only the Scripts folder at the top: environments are made from Lib/venv/scripts."""
    return [n for n in names if n in ("site-packages", "Doc", "test", "__pycache__") or (n == "Scripts" and Path(folder) == Path(sys.base_prefix))]


RELEASES = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=10"
WINDOW = "--window" in sys.argv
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
    have = 0
    with ask(asset["browser_download_url"]) as answer, open(file, "wb") as out:
        while piece := answer.read(2**20):
            seen.update(piece)
            out.write(piece)
            have += len(piece)
            if WINDOW:
                print(f"@part {have / max(1, asset['size']):.3f}")
    if asset.get("digest") != f"sha256:{seen.hexdigest()}":
        raise SystemExit("The download is damaged or was changed. Run this again.")
    with zipfile.ZipFile(file) as packed:
        packed.extractall(folder / "unpacked")               # leaves out ".." and drive letters by itself


def _note():
    """Remembers where the app went, for the installer of a newer version."""
    return Path(os.environ["LOCALAPPDATA"]) / "Curlicue" / "place.txt"


def usual():
    return Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Curlicue"


def place():
    """Where a packed copy goes: over the one that is there, or to the usual place."""
    try:
        before = Path(_note().read_text("utf-8").strip())
        if before.is_absolute() and (before / "app" / "main.py").exists():
            return before
    except (OSError, ValueError):
        pass
    return usual()


def remember(target):
    if target != usual() or _note().exists():
        _note().parent.mkdir(parents=True, exist_ok=True)
        _note().write_text(str(target), "utf-8")


def file_system(folder):
    import ctypes
    kind = ctypes.create_unicode_buffer(40)
    return kind.value if ctypes.windll.kernel32.GetVolumeInformationW(Path(folder).anchor, None, 0, None, None, None, kind, 40) else ""


def suits(folder):
    """What is wrong with a folder for the app or for the models, or "". A folder with other things in it is never used as it is, see inside()."""
    folder = Path(folder)
    if not folder.is_absolute() or str(folder).startswith("\\\\"):
        return "Choose a folder on a disk of this computer."
    if HOME.parent == folder or HOME.parent in folder.parents:
        return "That is the unpacked folder, which you can throw away later. Choose another one."
    if file_system(folder) not in ("NTFS", "ReFS"):
        return "Curlicue needs a disk with the Windows file system (NTFS). Choose another disk."
    there = next(p for p in (folder, *folder.parents) if p.exists())
    try:
        with tempfile.TemporaryFile(dir=there):
            return ""
    except OSError:
        return "Windows does not let Curlicue write there. Choose another folder."


def inside(folder):
    """The folder that was picked, or a new one in it when other things are there already."""
    folder = Path(folder)
    try:
        own = folder.name.lower() == "curlicue" or not folder.exists() or not any(folder.iterdir())
    except OSError:
        own = False
    return folder if own else folder / "Curlicue"


def option(name):
    """The value of --name=value, or ""."""
    return next((a.partition("=")[2] for a in sys.argv[1:] if a.startswith(f"--{name}=")), "")


def carefully(source, target):
    """Copies one file so that there is always a whole one, the old or the new."""
    fresh = f"{target}.new"
    shutil.copyfile(source, fresh)
    os.replace(fresh, target)


def settle(source, target):
    """Copies a packed copy (the folders app and python) to its own place, over an older one. What belongs to this computer stays."""
    keep = {"machine.toml", "linked.json"}
    new = {p.relative_to(source / "app").as_posix() for p in (source / "app").rglob("*") if p.is_file()}
    listed = target / "files.json"                           # what the version before this one brought, so that nothing old stays behind
    try:
        old = set(json.loads(listed.read_text("utf-8")))
    except (OSError, ValueError):
        old = set()
    shutil.copytree(source / "app", target / "app", dirs_exist_ok=True, copy_function=carefully)
    if not (target / "python" / "python.exe").exists():
        shutil.copytree(source / "python", target / "python", dirs_exist_ok=True)
    home = (target / "app").resolve()
    for name in old - new - keep:
        file = (home / name).resolve()
        if file.is_relative_to(home):
            file.unlink(missing_ok=True)
    listed.write_text(json.dumps(sorted(new)), "utf-8")
    return target / "python" / "python.exe", target / "app" / "install.py"


def choose_home(disks):
    """A folder for models and chats: on C:, unless that is nearly full and another disk has much more room. disks: {"C:\\": free bytes}"""
    best, first = max(disks, key=disks.get), "C:\\" if "C:\\" in disks else next(iter(disks))
    return Path(best if disks[first] < 60 * 2**30 and disks[best] > 2 * disks[first] else first) / "Curlicue"


def disks():
    import ctypes
    found = {}
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        if ctypes.windll.kernel32.GetDriveTypeW(f"{letter}:\\") == 3:       # built in: not a stick, not the network
            try:
                found[f"{letter}:\\"] = shutil.disk_usage(f"{letter}:\\").free
            except OSError:
                pass
    return found


def free(folder):
    """Bytes that are free on the disk of a folder that may not exist yet."""
    try:
        return shutil.disk_usage(Path(folder).anchor).free
    except OSError:
        return 0


def agreed(question):
    try:
        if WINDOW:
            print(f"@ask {question}")
            return input().strip().lower() == "y"
        return input(f"{question} [Y/n] ").strip().lower() in ("", "y", "yes")
    except EOFError:
        return False


def winget(name, what, page):
    """Installs a program with the installer of Windows. Older ones do not have that: then the page of the program opens."""
    print(f"Installing {what}")
    done = subprocess.run(["winget", "install", "-e", "--id", name, "--accept-source-agreements", "--accept-package-agreements"],
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL if WINDOW else None) if shutil.which("winget") else None
    if not done or done.returncode:
        os.startfile(page)
        agreed(f"Please install {what} from the page that has just opened. Go on when that is done.")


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
    kinds, packed = [a for a in sys.argv[1:] if a in BUILDS], "--packed" in sys.argv
    if len(kinds) > 1 or {a.partition("=")[0] for a in sys.argv[1:]} - {*BUILDS, "--offline", "--packed", "--window", "--place", "--home"}:
        raise SystemExit(__doc__)
    target = Path(option("place") or place())
    if packed and HOME.parent.resolve() != target.resolve():
        for folder in filter(None, (target, option("home"))):
            if wrong := suits(folder):
                raise SystemExit(f"{folder}: {wrong}")
        print(f"Copying Curlicue to {target}")
        try:
            program, script = settle(HOME.parent, target)
            remember(target)
        except PermissionError as error:
            raise SystemExit(f"{error.filename} is in use. Close Curlicue and run this again.") from None
        raise SystemExit(subprocess.run([str(program), str(script), *sys.argv[1:]], cwd=target).returncode)
    if packed and not (HOME / "machine.toml").exists():
        home = Path(option("home") or choose_home(disks()))
        (HOME / "machine.toml").write_text(f"# Made by the installer. profiles/example.toml shows what else can be in here.\n[folders]\nhome = {json.dumps(str(home), ensure_ascii=False)}\n", "utf-8")
        print(f"Models, chats and pictures will be in {home}")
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
        half = config.SANDBOX_PYTHON.parent.with_name("python313.new")      # it gets its name when it is whole, so that a broken-off copy is made again
        shutil.copytree(sys.base_prefix, half, dirs_exist_ok=True, ignore=spare)
        if config.SANDBOX_PYTHON.parent.exists():
            shutil.copytree(half, config.SANDBOX_PYTHON.parent, dirs_exist_ok=True)
            shutil.rmtree(half, ignore_errors=True)
        else:
            half.replace(config.SANDBOX_PYTHON.parent)
    if not config.LLAMA_SERVER.exists() and "--offline" not in sys.argv:
        usual = config.APPS_DIR / "llama.cpp"
        if config.LLAMA_SERVER.parent != usual or usual.exists():
            print(f"Left alone: {config.LLAMA_SERVER} is missing, but it is not a new, usual folder.")
        else:
            try:
                llama(usual, kinds[0] if kinds else "")
            except (SystemExit, OSError, ValueError, zipfile.BadZipFile) as error:      # no reason to stop: the app fetches it when it is needed
                print(f"llama.cpp could not be fetched now ({error}).\nThat is no problem: Curlicue gets it by itself when you choose your first model.")
    if config.LLAMA_SERVER.exists() and subprocess.run([str(config.LLAMA_SERVER), "--version"], capture_output=True).returncode == 0xC0000135:
        print("llama.cpp needs a part of Windows that is missing here: the Visual C++ runtime, from Microsoft.")
        if packed and agreed("Install it now? Windows will ask for permission."):
            winget("Microsoft.VCRedist.2015+.x64", "the Visual C++ runtime", "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist")
    if packed and not config.GIT.exists() and agreed("Git is missing. The agent uses it to undo its work, and Sync needs it. Chat works without it. Install Git now?"):
        winget("Git.Git", "Git", "https://git-scm.com/download/win")
    print("Trying out the app")
    if subprocess.run([str(python), "main.py", "--check"], cwd=HOME).returncode:
        raise SystemExit("The app does not start. What it says is above.")
    subprocess.run([str(python), "-m", "harness.taskbar"], cwd=HOME, check=True)
    if packed:
        import uninstall
        uninstall.enter(config.VERSION)                      # in the list of apps in Windows
    print("\nWhat is here:")
    for what, there, how in (("Edge, for the window", config.EDGE.exists(), "comes with Windows"), ("Git, for updates, sync and undo", config.GIT.exists(), "winget install -e --id Git.Git"),
                             ("llama.cpp, for models", config.LLAMA_SERVER.exists(), "run this again without --offline"), ("Python for the sandbox", config.SANDBOX_PYTHON.exists(), "run this again"),
                             ("stable-diffusion.cpp, for pictures", config.SD_CLI.exists(), "comes with your first picture model, under Models"), ("Voice", config.WHISPER.exists() and config.SPEECH_ENGINE.exists(), "optional, see docs/SETUP.md")):
        print(f"  {'yes' if there else 'no ':4} {what}" + ("" if there else f" ({how})"))
    if config.LLAMA_SERVER.exists():
        done = subprocess.run([str(config.LLAMA_SERVER), "--list-devices"], capture_output=True, text=True, errors="replace")
        devices = re.findall(r"^\s+(\w+\d+: .+)$", done.stdout + done.stderr, re.M)
        print("\nGraphics that llama.cpp sees:\n  " + ("\n  ".join(devices) or "none: update the graphics driver"))
        if len(devices) > 1:
            print("There is more than one. Models should use only the big one: see “Two graphics chips” in docs/SETUP.md.")
    print("\nReady. Open Curlicue from the Start menu.")
    if packed and agreed("Open it now?"):
        subprocess.Popen([str(python.with_name("pythonw.exe")), "main.py"], cwd=HOME, creationflags=subprocess.DETACHED_PROCESS)


if __name__ == "__main__":
    main()
