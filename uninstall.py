"""Takes a copy that came as a zip off this computer. From the list of apps in Windows only the program goes: chats, pictures and models stay
where they are, and the user is told where that is. From the settings of Curlicue the user can tick what else goes (harness/leaving.py).
A copy from git is never touched: it is not in that list."""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
import winreg
from pathlib import Path

HOME = Path(__file__).resolve().parent
KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Curlicue"
# Waits until this program has ended, because it runs from the folder that goes. The place comes in as a variable, so nothing in its name is read as a command
SWEEP = ('for /l %i in (1,1,40) do @if exist "%CURLICUE_TOP%\\python" (rmdir /s /q "%CURLICUE_TOP%\\app" & rmdir /s /q "%CURLICUE_TOP%\\python" & ping -n 2 127.0.0.1 >nul)'
         ' & del /q "%CURLICUE_TOP%\\files.json" & rmdir "%CURLICUE_TOP%"')


def ours(top):
    """Is this really the folder of an installed copy?"""
    top = Path(top)
    return top.is_absolute() and len(top.parts) > 2 and all((top / name).is_file() for name in ("files.json", "app/main.py", "app/uninstall.py", "python/python.exe")) and not (top / "app" / ".git").exists()


def enter(version, top=HOME.parent, key=KEY):
    """Puts Curlicue in the list of apps. Done again after each update, for the number."""
    if not ours(top):
        return False
    rows = {"DisplayName": "Curlicue", "DisplayVersion": version, "Publisher": "Curlicue", "DisplayIcon": str(top / "app" / "ui" / "curlicue.ico"), "InstallLocation": str(top),
            "UninstallString": f'"{top / "python" / "pythonw.exe"}" "{top / "app" / "uninstall.py"}"', "URLInfoAbout": "https://github.com/curlicue-dev/curlicue"}
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as entry:
        for name, value in rows.items():
            winreg.SetValueEx(entry, name, 0, winreg.REG_SZ, value)
        for name, value in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", 200 * 1024)):
            winreg.SetValueEx(entry, name, 0, winreg.REG_DWORD, value)
    return True


def in_use(top):
    try:
        with open(top / "app" / ".venv" / "Scripts" / "pythonw.exe", "r+b"):
            return False
    except FileNotFoundError:
        return False
    except OSError:
        return True


def points_to(link, top):
    """Does a shortcut lead to this copy? Another one may have made it since."""
    try:
        data = link.read_bytes()
    except OSError:
        return False
    name = str(top) + "\\"                                     # bytes know only A to Z as capitals, so both sides are made small in the same way. FOUND: И against и
    return any(name.encode(code, "replace").lower() in data.lower() for code in ("utf-16-le", "mbcs"))


def remove(top=HOME.parent, key=KEY, menu=None, note=None):
    """The entries first, then the program. Answers the process that sweeps up, or None when this is no installed copy."""
    if not ours(top):
        return None
    menu = menu or Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Curlicue.lnk"
    note = note or Path(os.environ["LOCALAPPDATA"]) / "Curlicue" / "place.txt"
    if points_to(menu, top):
        menu.unlink(missing_ok=True)
    try:
        if Path(note.read_text("utf-8").strip()) == top:
            note.unlink()
    except (OSError, ValueError):
        pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
    except FileNotFoundError:
        pass
    shell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe"
    return subprocess.Popen(f'"{shell}" /d /v:off /c {SWEEP}', cwd=tempfile.gettempdir(), env={**os.environ, "CURLICUE_TOP": str(top)}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW)


def own_things():
    """Where chats, pictures and models are."""
    import tomllib
    try:
        return Path(tomllib.loads((HOME / "machine.toml").read_text("utf-8"))["folders"]["home"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def say(text, buttons=0x40):
    return ctypes.WinDLL("user32").MessageBoxW(None, ctypes.c_wchar_p(text), ctypes.c_wchar_p("Curlicue"), buttons | 0x10000)      # in front of other windows


def begin(kinds, top=HOME.parent):
    """Starts the work beside the app, which then closes."""
    subprocess.Popen([str(top / "python" / "pythonw.exe"), str(top / "app" / "uninstall.py"), "--with=" + json.dumps(list(kinds))], cwd=tempfile.gettempdir(), creationflags=subprocess.DETACHED_PROCESS)


def asked(kinds, top=HOME.parent, tell=say, waits=60):
    """The user has chosen in the app already. It waits until the app is closed, then everything ticked goes, then the program."""
    if not ours(top):
        return None
    until = time.monotonic() + waits
    while in_use(top):
        if time.monotonic() > until:
            if tell("Curlicue is still open. Close it first, then press Try again.\n\nWith Cancel nothing is removed.", 0x5 | 0x30) != 4:
                return None
            until = time.monotonic() + waits
        time.sleep(0.3)
    from harness import leaving
    left = leaving.wipe(kinds)
    done = remove(top)
    tell("Curlicue is removed." + ("\n\nThese could not be deleted, because something still uses them:\n" + "\n".join(left[:8]) + ("\n…" if len(left) > 8 else "") if left else ""))
    return done


def main():
    os.chdir(tempfile.gettempdir())
    if given := next((a[7:] for a in sys.argv[1:] if a.startswith("--with=")), ""):
        return asked(json.loads(given))
    top, things = HOME.parent, own_things()
    if not ours(top):
        return say("This copy was not put here by the installer, so it is left alone.")
    stay = f"\n\nYour chats, pictures and models stay here:\n{things}\nDelete that folder yourself if you do not want them any more." if things and things.exists() else ""
    if say(f"Remove Curlicue from this computer?{stay}", 0x4 | 0x20) != 6:
        return None
    while in_use(top):
        if say("Curlicue is still open. Close it first, then press Try again.", 0x5 | 0x30) != 4:
            return None
    remove(top)
    if stay and say("Curlicue is removed.\n\nOpen the folder with your chats, pictures and models?", 0x4 | 0x40) == 6:
        os.startfile(things)
    elif not stay:
        say("Curlicue is removed.")
    return None


if __name__ == "__main__":
    main()
