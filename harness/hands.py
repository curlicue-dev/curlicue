"""What a model can do on this computer in the Computer side of the Agent section: files, commands, programs and web pages.

This is outside of the sandbox, with the rights of the user. So need() says for every use of a tool whether the user is asked first, and closed()
names the places that stay closed, asked or not. A file that is changed is kept as it was, so that the user can take the change back.
"""
import ctypes
import difflib
import functools
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import config
from harness import documents, monitor, web_search
from harness.desk import Desk
from harness.files import RESERVED, SKIP_FOLDERS, CommandError, decode, inside, real
from harness.models import Stopped
from harness.sandbox import NO_WINDOW, Job
from harness.surf import Surfer

BIGGEST, WRITES, KEPT_DAYS = 50_000_000, 2_000_000, 30           # bytes read, letters written, days that an old version is kept
SLOWEST = 120                                                    # seconds for a command
TEXT, NUMBER, YES = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
KNOWN = {"Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7", "Downloads": "374DE290-123F-4565-9164-39C4925E467B",
         "Pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB", "Music": "4BD8D571-6D19-48D3-BE97-422220080E43", "Videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC"}
SECRET = re.compile(r"^(\.env(\..*)?|id_(rsa|dsa|ecdsa|ed25519).*|.*\.(pem|key|pfx|p12|kdbx|ppk|ovpn)|\.netrc|_netrc|\.git-credentials|credentials(\.json)?)$", re.I)
# What cannot be taken back, or speaks for the user, is asked each time. Words of the languages that Windows is used in most
GRAVE = re.compile(r"\b(send|reply all|pay|buy|purchase|place order|order now|check ?out|subscribe|donate|transfer|delete|remove|erase|format|reset|uninstall|install|publish|post|tweet|share|submit|confirm|sign up|create account|accept|agree|allow|"
                   r"grant|permanently|discard|don.t save|senden|kaufen|bezahlen|bestellen|löschen|entfernen|veröffentlichen|bestätigen|zustimmen|installieren|envoyer|payer|acheter|commander|supprimer|publier|confirmer|accepter|installer|"
                   r"enviar|pagar|comprar|eliminar|borrar|publicar|confirmar|aceptar|instalar|invia|paga|acquista|elimina|pubblica|conferma|accetta|installa|verzenden|betalen|kopen|verwijderen|excluir|aceitar)\b", re.I)
TALKS = re.compile(r"\b(outlook|olk|thunderbird|whatsapp|telegram|signal|discord|slack|teams|ms-teams|messenger|gmail|mail|inbox|instagram|linkedin|facebook|reddit|imessage|phonelink|phoneexperiencehost)\b", re.I)
SHELLS = {"windowsterminal", "powershell", "powershell_ise", "pwsh", "cmd", "conhost", "openconsole", "wsl", "mintty", "bash", "regedit"}
VAULTS = re.compile(r"1password|keepass|bitwarden|dashlane|lastpass|nordpass|proton ?pass|credential|sechealthui|windows security|password manager", re.I)
ADDRESS = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/[^\s<>\"')\]]*)?", re.I)


def _tool(name, about, needed=(), /, **values):
    return {"type": "function", "function": {"name": name, "description": about, "parameters": {"type": "object", "properties": values, "required": list(needed)}}}


TOOLS = [
    _tool("look_in", "Lists a folder: names, sizes and dates.", ["folder"], folder=TEXT),
    _tool("find_files", "Finds files and folders by words in their names, the newest first. days: only what changed in the last so many days. ending: such as pdf.", ["words"], words=TEXT, folder=TEXT, ending=TEXT, days=NUMBER),
    _tool("find_text", "Finds a piece of text inside the text files of a folder.", ["text", "folder"], text=TEXT, folder=TEXT),
    _tool("read_file", "Reads a file: text, Word, Excel, PowerPoint and more. Long files come in parts.", ["path"], path=TEXT, part=NUMBER),
    _tool("write_file", "Writes a whole text file. add: puts the text at the end of what is there.", ["path", "text"], path=TEXT, text=TEXT, add=YES),
    _tool("change_file", "Replaces one piece of a text file. old must stand in it exactly once.", ["path", "old", "new"], path=TEXT, old=TEXT, new=TEXT),
    _tool("make_folder", "Makes a folder.", ["path"], path=TEXT),
    _tool("move", "Moves or renames files or folders. Many at once: a list of {from, to}. to is the full new path with the name.", ["moves"], moves={"type": "array", "items": {"type": "object", "properties": {"from": TEXT, "to": TEXT}, "required": ["from", "to"]}}),
    _tool("copy", "Copies a file or folder. to is the full new path with the name.", ["from", "to"], **{"from": TEXT, "to": TEXT}),
    _tool("to_bin", "Puts files or folders in the recycle bin.", ["paths"], paths={"type": "array", "items": TEXT}),
    _tool("run_command", f"Runs a PowerShell command and answers what it printed. At most {SLOWEST} seconds. why: a few words for the user. Only for what the other tools cannot do.", ["command", "why"], command=TEXT, why=TEXT),
    _tool("open_for_user", "Opens a file, a folder, a program from the Start menu by its name, or a web address, on the screen of the user.", ["what"], what=TEXT),
    _tool("about_computer", "Tells the time, the version of Windows, free memory, free space on the drives, the battery and which programs use the most memory."),
    _tool("web_search", "Searches the web. Answers short texts with their addresses.", ["words"], words=TEXT, news=YES),
    _tool("open_page", "Opens a web page in a hidden browser. Answers its text and its links, buttons and fields, each with a number.", ["address"], address=TEXT),
    _tool("read_more", "Shows another part of the open page.", ["part"], part=NUMBER),
    _tool("open_link", "Opens the link with this number on the open page.", ["number"], number=NUMBER),
    _tool("press", "Presses the button with this number on the open page.", ["number"], number=NUMBER),
    _tool("fill_in", "Writes in the field with this number, or picks a choice. enter: presses Enter afterwards.", ["number", "text"], number=NUMBER, text=TEXT, enter=YES),
]
SCREEN = _tool("look_at_screen", "Takes a picture of the screen of the user and shows it to you.")


def desk_tools(sees):
    """The screen, the mouse and the keyboard. Only a model that sees can name a spot that has no number."""
    spot = {"x": NUMBER, "y": NUMBER} if sees else {}
    where = " Or x and y, from 0 to 1000 across and down the screen, for what has no number." if sees else ""
    return [
        _tool("see_window", "Shows which windows are open, and what is in the one in front: each button, link and field with a number. window: brings the one with these words in its title to the front first.", window=TEXT),
        _tool("click", f"Clicks on the thing with this number, or with exactly this name.{where} double: twice, such as on a file. right: for its menu.", number=NUMBER, name=TEXT, **spot, double=YES, right=YES),
        _tool("type_text", "Types on the keyboard. number: clicks in this field first. replace: instead of what is there. enter: presses Enter at the end, only when that is needed.", ["text"], text=TEXT, number=NUMBER, replace=YES, enter=YES),
        _tool("press_keys", "Presses keys together, such as ctrl+s, alt+left, enter or f5.", ["keys"], keys=TEXT),
        _tool("scroll", "Turns the mouse wheel in the window. times: about 5 for one page. number: over this thing.", up=YES, times=NUMBER, number=NUMBER),
        *([_tool("drag", "Holds the mouse button down from one spot to another. All from 0 to 1000 across and down the screen.", ["x", "y", "x2", "y2"], x=NUMBER, y=NUMBER, x2=NUMBER, y2=NUMBER)] if sees else []),
        _tool("wait", "Waits until something has loaded, and looks at the window again.", ["seconds"], seconds=NUMBER),
    ]


DESK = {t["function"]["name"] for t in desk_tools(True)}
NAMES = {t["function"]["name"] for t in [*TOOLS, SCREEN]} | DESK
LOCAL = {"look_in", "find_files", "find_text", "read_file", "run_command", "about_computer", "look_at_screen", *DESK}      # after these it knows something private


NOTHING = "Nothing in this list changed."


def labelled(things):
    """Gives a field without a name the words that stand beside or above it, as a person reads it. Many programs do not say which label belongs to which field."""
    words = [t for t in things if t["type"] == "text" and t["name"].strip() and "w" in t]
    for f in things:
        if f["type"] not in ("field", "text area", "list to choose from") or "w" not in f or f["name"] and f["name"] != f.get("value"):
            continue
        near = []
        for t in words:
            if abs((t["y"] + t["h"] / 2) - (f["y"] + min(f["h"], 40) / 2)) < 16 and -6 <= f["x"] - (t["x"] + t["w"]) < 260:
                near.append((f["x"] - (t["x"] + t["w"]), t["n"] if "n" in t else 0, t))
            elif -6 <= f["y"] - (t["y"] + t["h"]) < 30 and t["x"] < f["x"] + f["w"] and t["x"] + t["w"] > f["x"] and abs(t["x"] - f["x"]) < 60:
                near.append((60 + f["y"] - (t["y"] + t["h"]), t["n"] if "n" in t else 0, t))      # beside it counts more than above it
        if near:
            label = min(near, key=lambda row: row[:2])[2]
            f["name"], label["label"] = _short(label["name"].strip().rstrip(":*").strip(), 60), True


def folders():
    """The folders everybody knows, where they really are: OneDrive moves some of them."""
    found = {}
    for name, number in KNOWN.items():
        spot = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.create_string_buffer(uuid.UUID(number).bytes_le), 0, None, ctypes.byref(spot)) == 0:
            found[name] = Path(spot.value)
        ctypes.windll.ole32.CoTaskMemFree(spot)
    return found


@functools.lru_cache(1)
def programs():
    """What the Start menu holds: (name, how Windows calls it)."""
    ask = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; ConvertTo-Json -Compress @(Get-StartApps | Select-Object Name, AppID)"
    try:
        ran = subprocess.run([str(config.SYSTEM_ROOT / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", ask], capture_output=True, stdin=subprocess.DEVNULL, timeout=30, creationflags=NO_WINDOW)
        return [(a["Name"], a["AppID"]) for a in json.loads(ran.stdout.decode("utf-8", "replace"))]
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return []


def closed(path, write=False):
    """Why this place stays closed, or "". The path is the real one."""
    home = real(Path.home())
    if SECRET.match(path.name):
        return "it may hold a password or a key"
    if inside(path, home):
        first = path.relative_to(home).parts[:1] if path != home else ()
        if first and (first[0].startswith(".") or first[0].lower() == "appdata"):
            return "programs keep their settings and passwords there"
    elif inside(path, home.parent):
        return "it belongs to another user" if path != home.parent else ""
    for place in (config.DATA_DIR, config.PROJECT_DIR, config.APPS_DIR):
        if inside(path, real(place)):
            return "it is a part of Curlicue"
    if write:
        for place in (config.SYSTEM_ROOT, r"C:\Program Files", r"C:\Program Files (x86)", r"C:\ProgramData"):
            if inside(path, real(place)):
                return "it is a part of Windows or of a program"
        for place in config.model_folders():
            if inside(path, real(place)):
                return "the models are there"
        if path in (home, home.parent) or path == Path(path.anchor):
            return "that is too much at once"
    return ""


def _short(text, most=90):
    text = " ".join(str(text).split())
    return text if len(text) <= most else text[:most - 1] + "…"


def _sum(file):
    return hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else ""


class Hands:
    """For one chat. own: the folder where the model may write without asking. old: where earlier versions are kept."""

    def __init__(self, own, old, stop, letters=6000, desk=None):
        self.own, self.old, self.stop, self.letters = real(own), Path(old), stop, letters
        self.known, self.private = set(), False                  # web addresses that it did not make up, and whether it has seen something of this computer
        self.places, self.surfer = folders(), Surfer(stop)
        self.desk, self.view, self.more = desk or Desk(stop), {}, False      # view: the window as it was shown last. more: another order for the screen follows at once
        self.undo = self.picture = ""                            # of the last tool: what takes it back, and what it saw

    def close(self):
        self.surfer.close()
        self.desk.close()

    # ------------------------------------------------------------ places
    def path(self, text, write=False):
        text = os.path.expandvars(str(text or "").strip().strip('"')).replace("/", "\\")
        if not text or text == ".":
            place = self.own
        else:
            if text.startswith("\\\\"):
                raise CommandError("Network folders are not allowed.")
            if ":" in text[2:] or re.search(r'[<>|?*\x00-\x1f]', text) or re.match(r"[A-Za-z]:(?!\\)", text):
                raise CommandError(f"{_short(text)} is not a path.")
            first, _, rest = text.partition("\\")
            place = Path.home() / rest if first == "~" else self.places[first.capitalize()] / rest if first.capitalize() in self.places else Path(text) if Path(text).is_absolute() else self.own / text
        place = real(place)
        if str(place).startswith("\\\\") or any(part.split(".")[0].rstrip().upper() in RESERVED for part in place.parts[1:]):
            raise CommandError(f"{_short(text)} is not allowed.")
        if why := closed(place, write):
            raise CommandError(f"{place} is closed: {why}. Tell the user if you need it, and do not look for another way.")
        return place

    def told(self, place):
        """How a place is named for the user."""
        for name, folder in {**self.places, "Its folder": self.own}.items():
            if inside(place, real(folder)):
                return " › ".join([name, *place.relative_to(real(folder)).parts])
        return str(place)

    def _plain(self, text):
        """The same for what a model wrote. Only a full path is long enough to be made shorter."""
        try:
            return self.told(Path(text)) if Path(str(text)).is_absolute() else str(text)
        except (OSError, TypeError, ValueError):
            return str(text)

    # ------------------------------------------------------------ who is asked
    def words(self, name, d):
        """What it does, for the user."""
        at = lambda key: _short(self._plain(d.get(key, "")), 70)
        moves = d.get("moves") if isinstance(d.get("moves"), list) else []
        return {"look_in": f"Looking in {at('folder')}", "find_files": f"Finding files: {at('words') or at('ending')}", "find_text": f"Finding “{at('text')}”", "read_file": f"Reading {at('path')}", "write_file": f"Writing {at('path')}",
                "change_file": f"Changing {at('path')}", "make_folder": f"Making the folder {at('path')}", "move": f"Moving {len(moves)} items" if len(moves) != 1 else f"Moving {_short(self._plain(dict(moves[0]).get('from', '')), 70)}", "copy": f"Copying {at('from')}",
                "to_bin": f"To the recycle bin: {_short(', '.join(map(self._plain, d.get('paths') or [])), 70)}", "run_command": at("why") or "Running a command", "open_for_user": f"Opening {at('what')}", "about_computer": "Looking at this computer",
                "look_at_screen": "Looking at the screen", "web_search": f"Searching: {at('words')}", "open_page": f"Reading {at('address')}", "read_more": "Reading on", "open_link": "Following a link", "press": "Pressing a button",
                "fill_in": f"Writing “{at('text')}”", "see_window": f"Going to {at('window')}" if d.get("window") else "Looking at the window", "click": f"Clicking {self._called(d)}", "type_text": f"Typing “{at('text')}”",
                "press_keys": f"Pressing {at('keys')}", "scroll": "Scrolling up" if d.get("up") else "Scrolling", "drag": "Dragging", "wait": "Waiting"}[name]

    def need(self, name, d):
        """What the user has to allow before this happens, or None. rule: what "for this chat" then covers; without one it is asked each time."""
        ask = lambda title, detail="", rule="", kind="text": {"title": title, "detail": str(detail)[:6000], "rule": rule, "kind": kind}
        if name in ("write_file", "change_file"):
            file, (before, after) = self.path(d["path"], True), self._change(name, d)
            if inside(file, self.own):
                return None
            lines = [x for x in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=2)][2:] if before else after.splitlines()
            return ask(f"{'Change' if before else 'Write'} {self.told(file)}", "\n".join(lines[:200]), f"write {file.parent}", "diff" if before else "text")
        if name in ("make_folder", "copy"):
            place = self.path(d["path" if name == "make_folder" else "to"], True)
            return None if inside(place, self.own) else ask(f"{'Make the folder' if name == 'make_folder' else 'Copy to'} {self.told(place)}", "" if name == "make_folder" else f"From {self.path(d['from'])}", f"write {place.parent}")
        if name == "move":
            pairs = self._moves(d)
            if all(inside(p, self.own) for pair in pairs for p in pair):
                return None
            return ask(f"Move {len(pairs)} {'item' if len(pairs) == 1 else 'items'}", "\n".join(f"{self.told(a)}\n   → {self.told(b)}" for a, b in pairs))
        if name == "to_bin":
            paths = self._thrown(d)
            return ask(f"Put {len(paths)} {'item' if len(paths) == 1 else 'items'} in the recycle bin", "\n".join(self.told(p) for p in paths))
        if name == "run_command":
            return ask(_short(d["why"]) or "Run a command", str(d["command"]), f"run {d['command']}", "command")
        if name == "open_for_user":
            what, _ = self._opened(d["what"])
            return ask(f"Open {_short(what)}", what)
        if name == "look_at_screen":
            return ask("Look at your screen", "It sees everything that is on the screen now.", "screen")
        if name == "open_page" and self.private and self._address(d["address"]) not in self.known:      # an address can carry away what it has read
            return ask(f"Open {urlsplit(self._address(d['address'])).hostname}", f"{self._address(d['address'])}\n\nThe model wrote this address itself, and it has seen things on this computer.")
        if name in DESK:
            return self._grave(name, d, ask) or ask("Use your mouse and keyboard", "It sees what is in your windows, and clicks and types for you. It asks again before it sends, buys, deletes or installs something. Move the mouse to take over.", "hands", "screen")
        if name in ("press", "fill_in"):
            here = self._here()
            return ask(f"{'Press a button' if name == 'press' else 'Write in a field'} on {urlsplit(here['address']).hostname}", f"{here['things'].get(int(d['number']), 'Number ' + str(d['number']))}{chr(10) + chr(10) + str(d['text']) if name == 'fill_in' else ''}\n\n{here['address']}", f"act {urlsplit(here['address']).hostname}")
        return None

    def _grave(self, name, d, ask):
        """The question for what is asked each time, or None."""
        view, thing = self.view, self._thing(d.get("number"))
        where = f"in {_short(view.get('title') or view.get('program') or 'this window', 60)}"
        program = str(view.get("program", "")).lower()
        talks = TALKS.search(f"{program} {view.get('title', '')}")
        if name in ("click", "drag"):
            hit = thing or (self.desk.ask("at", x=int(d["x"]), y=int(d["y"])) if "x" in d and "y" in d else {})
            if GRAVE.search(hit.get("name", "")) and hit.get("type") not in ("text", "field", "text area", "tab", "column"):
                return ask(f"{'Press' if name == 'click' else 'Drag'} “{_short(hit['name'], 50)}” {where}")
        if name == "type_text":
            text = str(d["text"])
            if program in SHELLS or view.get("class") == "#32770" and view.get("title") == "Run":
                return ask(f"Type a command {where}", text, kind="command")
            if d.get("enter") and talks:
                return ask(f"Type this and press Enter {where}", text)
            if d.get("enter") and (found := ADDRESS.fullmatch(text.strip())) and re.search(r"[/?]..", text.split("://")[-1]) and self._address(found[0]) not in self.known:
                return ask(f"Open {urlsplit(self._address(text)).hostname}", f"{text}\n\nThe model wrote this address itself, and it has seen things on this computer.")
        if name == "press_keys":
            keys = re.sub(r"\s", "", str(d["keys"]).lower())
            if keys in ("win+r", "win+x", "delete", "del", "shift+delete", "shift+del", "ctrl+enter", "control+enter", "alt+s") or keys in ("enter", "return", "ctrl+v") and (program in SHELLS or keys != "ctrl+v" and talks):
                return ask(f"Press {keys} {where}")
            if keys in ("enter", "return", "space") and (focus := next((t for t in view.get("things", ()) if t.get("focus")), None)) and focus["type"] in ("button", "link") and GRAVE.search(focus["name"]):
                return ask(f"Press “{_short(focus['name'], 50)}” {where}")
        return None

    # ------------------------------------------------------------ doing it
    def do(self, name, d):
        """Answers text for the model. Call need() first, and ask."""
        self.undo = self.picture = ""
        if name in LOCAL:
            self.private = True
        text = getattr(self, f"_{name}")(d)
        if self.stop.is_set():
            raise Stopped()
        return text

    def _parts(self, text, part, more):
        parts = max(1, -(-len(text) // self.letters))
        here = min(max(1, int(part or 1)), parts)
        return text[(here - 1) * self.letters:here * self.letters] + (f"\n\n(Part {here} of {parts}. {more})" if parts > 1 else "")

    def _look_in(self, d):
        place = self.path(d["folder"])
        if not place.is_dir():
            raise CommandError("There is no such folder.")
        rows = []
        for entry in sorted(os.scandir(place), key=lambda e: (not e.is_dir(), e.name.lower())):
            try:
                info = entry.stat()
                if info.st_file_attributes & 6 or closed(real(entry.path)):       # hidden or of the system
                    continue
                rows.append(f"{entry.name}\\" if entry.is_dir() else f"{entry.name}  {info.st_size:,} bytes  {time.strftime('%Y-%m-%d %H:%M', time.localtime(info.st_mtime))}")
            except OSError:
                continue
        return f"{place}\n" + ("\n".join(rows[:300]) + (f"\n({len(rows) - 300} more)" if len(rows) > 300 else "") if rows else "(It is empty.)")

    def _walk(self, place, seconds=10):
        """Every file and folder below, but not what is closed, hidden or linked from elsewhere."""
        end = time.monotonic() + seconds
        for folder, names, files in os.walk(place):
            if self.stop.is_set():
                raise Stopped()
            if time.monotonic() > end:
                return
            names[:] = [n for n in names if n not in SKIP_FOLDERS and not n.startswith((".", "$")) and not (p := Path(folder, n)).is_junction() and not p.is_symlink() and not closed(p)]
            yield from ((Path(folder, n), True) for n in names)
            yield from ((Path(folder, n), False) for n in files if not SECRET.match(n))

    def _find_files(self, d):
        words, ending, found = str(d.get("words", "")).lower().replace("*", " ").split(), str(d.get("ending") or "").lower().strip("*. "), []
        since = time.time() - int(d["days"]) * 86400 if d.get("days") else 0
        places = [self.path(d["folder"])] if d.get("folder") else list(dict.fromkeys(real(p) for p in [*self.places.values(), self.own] if p.is_dir()))
        for place in places:
            for file, folder in self._walk(place, 10 if len(places) == 1 else 4):
                if all(w in file.name.lower() for w in words) and (not ending or (not folder and file.suffix.lower() == "." + ending)):
                    try:
                        info = file.stat()
                    except OSError:
                        continue
                    if info.st_mtime >= since:
                        found.append((info.st_mtime, f"{file}{chr(92) if folder else f'  {info.st_size:,} bytes'}  {time.strftime('%Y-%m-%d', time.localtime(info.st_mtime))}"))
        found.sort(reverse=True)
        return "\n".join(row for _, row in found[:60]) + (f"\n({len(found) - 60} more. Use more words, or a folder.)" if len(found) > 60 else "") if found else "Nothing was found. Try fewer words, or another folder."

    def _find_text(self, d):
        wanted, rows = str(d["text"]).lower(), []
        if len(wanted) < 2:
            raise CommandError("Look for at least two letters.")
        for file, folder in self._walk(self.path(d["folder"])):
            try:
                if folder or file.stat().st_size > WRITES or b"\0" in (data := file.read_bytes())[:2000]:
                    continue
            except OSError:
                continue
            for n, line in enumerate(decode(data)[0].splitlines(), 1):
                if wanted in line.lower():
                    rows.append(f"{file}, line {n}: {_short(line, 200)}")
                    if len(rows) >= 50:
                        return "\n".join(rows) + "\n(There may be more.)"
        return "\n".join(rows) or "It stands in no text file there. Word, Excel and PDF files are not searched."

    def _read_file(self, d):
        file = self.path(d["path"])
        if file.is_dir():
            raise CommandError("That is a folder. Use look_in.")
        if not file.is_file():
            raise CommandError("There is no such file. Use find_files or look_in to find its exact name.")
        if file.stat().st_size > BIGGEST:
            raise CommandError("That file is too big to read.")
        return self._parts(pdf(file) if file.suffix.lower() == ".pdf" else documents.read(file.name, file.read_bytes()), d.get("part"), "Ask for another part to read on.")

    def _change(self, name, d):
        """(before, after) of a text file."""
        file = self.path(d["path"], True)
        if file.is_dir():
            raise CommandError("That is a folder.")
        before = ""
        if file.is_file():
            data = file.read_bytes()
            if len(data) > WRITES or b"\0" in data[:4000]:
                raise CommandError("That is not a text file, so it cannot be written this way.")
            before = decode(data)[0].replace("\r\n", "\n")
        if name == "change_file":
            old = str(d["old"]).replace("\r\n", "\n")
            if not file.is_file():
                raise CommandError("There is no such file.")
            if not old or before.count(old) != 1:
                raise CommandError(f"The old text stands {before.count(old) if old else 0} times in the file. It must be there exactly once: read the file and copy a longer piece.")
            return before, before.replace(old, str(d["new"]).replace("\r\n", "\n"))
        text = str(d["text"]).replace("\r\n", "\n")
        if len(text) > WRITES:
            raise CommandError("That is too long for one file.")
        return before, before + ("" if before.endswith("\n") or not before else "\n") + text if d.get("add") else text

    def _write_file(self, d, name="write_file"):
        file, (_, after) = self.path(d["path"], True), self._change(name, d)
        data = file.read_bytes() if file.is_file() else None
        code = decode(data)[1] if data else "utf-8"
        if data and b"\r\n" in data:
            after = after.replace("\n", "\r\n")
        try:
            new = after.encode(code)
        except UnicodeEncodeError:
            new = after.encode("utf-8")
        file.parent.mkdir(parents=True, exist_ok=True)
        half = file.with_name(f".{file.name}.{secrets.token_hex(3)}.saving")
        try:
            half.write_bytes(new)
            half.replace(file)
        finally:
            half.unlink(missing_ok=True)
        self.undo = self._keep({"kind": "write", "path": str(file), "sum": _sum(file)}, data)
        return f"Saved: {file}"

    def _change_file(self, d):
        return self._write_file(d, "change_file")

    def _make_folder(self, d):
        place = self.path(d["path"], True)
        place.mkdir(parents=True, exist_ok=True)
        return f"The folder is there: {place}"

    def _whole(self, place):
        """Something that is moved or thrown away must not hold a closed place, and not be one of the folders of Windows."""
        if not place.exists():
            raise CommandError(f"There is no {place}.")
        if place == self.own or any(inside(real(p), place) for p in [*self.places.values(), config.AI_DIR, config.DATA_DIR, config.PROJECT_DIR, *config.model_folders()]):
            raise CommandError(f"{place} has to stay where it is.")
        return place

    def _moves(self, d):
        pairs = [(self._whole(self.path(m["from"], True)), self.path(m["to"], True)) for m in d["moves"]]
        pairs = [(a, b / a.name if b.is_dir() and b != a else b) for a, b in pairs]
        if not 0 < len(pairs) <= 500:
            raise CommandError("Move between 1 and 500 things at once.")
        if len({str(b).lower() for _, b in pairs}) < len(pairs):
            raise CommandError("Two things would get the same name.")
        for a, b in pairs:
            if b.exists() and str(a).lower() != str(b).lower():
                raise CommandError(f"There is something at {b} already.")
            if inside(b, a) and b != a:
                raise CommandError("A folder cannot go into itself.")
        return pairs

    def _move(self, d):
        done = []
        try:
            for a, b in self._moves(d):
                b.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(a, b)
                done.append([str(a), str(b)])
        finally:
            if done:
                self.undo = self._keep({"kind": "move", "pairs": done})
        return f"Moved {len(done)}."

    def _copy(self, d):
        a, b = self.path(d["from"]), self.path(d["to"], True)
        if not a.exists():
            raise CommandError("There is nothing to copy.")
        if b.is_dir() and not a.is_dir():
            b = b / a.name
        if b.exists() or inside(b, a):
            raise CommandError(f"There is something at {b} already." if b.exists() else "A folder cannot go into itself.")
        if a.is_dir():
            shutil.copytree(a, b, ignore=lambda folder, names: [n for n in names if closed(Path(folder, n))])
        else:
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(a, b)
            self.undo = self._keep({"kind": "write", "path": str(b), "sum": _sum(b)}, None)
        return f"Copied to {b}"

    def _thrown(self, d):
        paths = [self._whole(self.path(p, True)) for p in d["paths"]]
        if not 0 < len(paths) <= 500:
            raise CommandError("Name between 1 and 500 things.")
        return paths

    def _to_bin(self, d):
        paths = self._thrown(d)
        recycle(paths)
        return f"{len(paths)} in the recycle bin. The user can bring them back from there."

    def _run_command(self, d):
        """With the rights of the user, but without a window. It ends after a while, and so does everything it started."""
        self.own.mkdir(parents=True, exist_ok=True)
        said, job, began = tempfile.TemporaryFile(), Job(), time.monotonic()
        keep = {k: v for k, v in os.environ.items() if not k.upper().startswith("CURLICUE_")}
        begin = "$ProgressPreference='SilentlyContinue'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; $OutputEncoding=[Text.Encoding]::UTF8;\n"
        try:
            process = job.popen([str(config.SYSTEM_ROOT / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", begin + str(d["command"])],
                                cwd=self.own, env=keep, stdin=subprocess.DEVNULL, stdout=said, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
            while process.poll() is None:
                if self.stop.is_set():
                    raise Stopped()
                if time.monotonic() - began > SLOWEST:
                    break
                time.sleep(0.05)
            late = process.poll() is None
        finally:
            job.kill()
            job.close()
            process.wait(5)
        said.seek(0)
        text = re.sub(r"\x1b\[[0-9;]*m", "", said.read(4_000_000).decode("utf-8", "replace")).strip()
        said.close()
        if len(text) > self.letters:
            text = f"{text[:self.letters * 2 // 3]}\n(… a part was left out …)\n{text[-self.letters // 3:]}"
        return (f"It took more than {SLOWEST} seconds, so it was ended.\n" if late else "" if not process.returncode else f"It ended with the error code {process.returncode}.\n") + (text or "It printed nothing.")

    def _opened(self, what):
        """(what is opened, how it is told to Windows)."""
        text = str(what).strip().strip('"')
        if re.match(r"https?://", text, re.I) or (ADDRESS.fullmatch(text) and not re.search(r"\.(exe|lnk|txt|pdf|docx?|xlsx?|png|jpe?g|md|csv|html?)$", text, re.I) and "\\" not in text):
            address = self._address(text)
            return address, address
        if "\\" not in text and "/" not in text and not (self.own / text).exists():
            wanted = text.lower().removesuffix(".exe")
            found = sorted((a for a in programs() if wanted in a[0].lower() and "uninstall" not in a[0].lower()), key=lambda a: (len(a[0]), a[0]))
            if not found:
                raise CommandError("There is no program with that name in the Start menu. For a file use its whole path.")
            return found[0][0], "shell:AppsFolder\\" + found[0][1]
        place = self.path(text)
        if not place.exists():
            raise CommandError("There is no such file or program. For a program use its name in the Start menu.")
        return str(place), str(place)

    def _open_for_user(self, d):
        what, how = self._opened(d["what"])
        os.startfile(how)
        if self.desk.process:                                    # it works on the screen, so it wants to go on there
            self.stop.wait(2.5)
            return f"Opened: {what}\n{self._look()}"
        return f"Opened on the screen of the user: {what}"

    def _about_computer(self, _):
        now, version = monitor.reading(), __import__("sys").getwindowsversion()
        drives = [f"{chr(n)}: {shutil.disk_usage(f'{chr(n)}:{chr(92)}').free / 2**30:.0f} GB free of {shutil.disk_usage(f'{chr(n)}:{chr(92)}').total / 2**30:.0f}" for n in range(67, 91) if ctypes.windll.kernel32.GetDriveTypeW(f"{chr(n)}:\\") == 3]
        rows = [f"It is {time.strftime('%A %d %B %Y, %H:%M')}.", f"Windows {11 if version.build >= 22000 else 10}, build {version.build}.", f"Memory: {now['ram_free'] / 1024:.1f} GB free of {now['ram_total'] / 1024:.1f}.", f"Drives: {', '.join(drives)}.",
                f"Battery: {now['battery']}%, {'plugged in' if now['plugged_in'] else 'not plugged in'}." if now["battery"] is not None else "It has no battery.",
                "Programs that use the most memory: " + ", ".join(f"{name} {mb / 1024:.1f} GB" for name, mb in monitor.users(12)["ram"]) + "."]
        return "\n".join(rows)

    # ------------------------------------------------------------ the screen, the mouse and the keyboard
    def _thing(self, number):
        return next((t for t in self.view.get("things", ()) if t["n"] == number), {}) if number is not None else {}

    def _called(self, d):
        """The name of what gets the click, for the user."""
        return f"“{_short(name, 50)}”" if (name := self._thing(d.get("number")).get("name")) else "on the screen"

    def _see_window(self, d):
        if words := str(d.get("window") or "").lower().strip():
            rows = [w for w in self.desk.ask("windows")["windows"] if not w["own"]]
            found = next((w for w in rows if words in w["title"].lower()), None) or next((w for w in rows if words in w["program"].lower()), None)
            if not found and "curlicue" in words:
                raise CommandError("That is Curlicue itself, where the user talks with you. You cannot see it or press anything in it. The user has to do that.")
            if not found:
                raise CommandError("There is no such window. These are open: " + "; ".join(f"{_short(w['title'], 60)} ({w['program']})" for w in rows) + ". To start a program use open_for_user.")
            self._open_to_it(found)
            self.desk.ask("front", window=found["window"])
            time.sleep(0.3)
        return self._look()

    @staticmethod
    def _open_to_it(window):
        if VAULTS.search(f"{window.get('program', '')} {window.get('title', '')}"):
            raise CommandError("That window holds passwords or protects this computer, so it is closed for you. Tell the user if you need it.")

    def meant(self, name, d):
        """(the tool, its words). The tools for web pages and for windows are alike. With a window in front and no page open, only one of them can be meant."""
        if name == "click" and d.get("name") and not self._thing(d.get("number")):      # before anybody is asked, so that the question is about the right button
            d = {**{k: v for k, v in d.items() if k != "number"}, **self._named(str(d["name"]))}
        if not self.view or self.surfer.tab:
            return name, d
        if name in ("press", "tap", "left_click", "double_click") and "number" in d:
            return "click", {"number": d["number"], **({"double": True} if name == "double_click" else {})}
        if name == "fill_in" and "text" in d:
            return "type_text", {**d, "replace": True}
        return name, d

    def _look(self, most=7000):
        """What the window in front shows, in words."""
        self.view = {}
        view = self.desk.ask("see")
        self._open_to_it(view)
        self.view, rows, last = view, [], ""
        others = [f"{_short(w['title'], 60)} ({w['program']})" for w in self.desk.ask("windows")["windows"] if not w["own"] and w["window"] != view["window"]]
        labelled(view["things"])
        for t in view["things"]:
            if t.get("label"):                                   # MEASURED: a model typed into the words beside the field
                continue
            if t["type"] == "text" and t["name"] and t["name"] in last:      # the words on a button come a second time by themselves
                continue
            marks = [m for m, on in (("a password: only the user types here", t.get("secret")), ("chosen", t.get("on")), ("not chosen", t.get("on") is False), ("has the keyboard", t.get("focus")), ("switched off", t.get("off"))) if on]
            if not t["name"] and not t.get("value") and "w" in t and view.get("w"):      # without a name its place has to do
                marks.append(f"{('at the top', 'in the middle', 'at the bottom')[min(2, max(0, (t['y'] + t['h'] // 2 - view['y']) * 3 // view['h']))]}, {('left', 'centre', 'right')[min(2, max(0, (t['x'] + t['w'] // 2 - view['x']) * 3 // view['w']))]}")
            rows.append(f"[{t['n']}] {t['type']} “{t['name']}”" + (f" holds “{t['value']}”" if t.get("value") else "") + (f" ({', '.join(marks)})" if marks else ""))
            last = t["name"]
        left = min(most, self.letters)
        if sum(map(len, rows)) > left:                           # long texts are the first to be made shorter, then what stands far down
            rows = [_short(r, 160) for r in rows]
        shown = []
        for row in rows:
            left -= len(row) + 1
            if left < 0:
                shown.append(f"({len(rows) - len(shown)} more further down. Scroll, or use the keyboard.)")
                break
            shown.append(row)
        return f"In front: {view['title']} ({view['program']})\n" + ("\n".join(shown) or "(It shows nothing that can be read. Use the keyboard" + (", or look_at_screen.)" if shown else ".)")) + ("\n\nAlso open: " + "; ".join(others[:12]) if others else "")

    grid = b""                                                   # how the window looked before the last order

    def _after(self, seconds=0.6):
        """Every order for the screen answers with what came of it, so the model does not have to ask."""
        if self.more:
            return "Done."
        time.sleep(seconds)
        was, what = self._state(), self._look()
        same = ""
        if was and was == self._state():
            before, now = self.grid, self._grid()
            other = len(before) == len(now) > 0 and sum(abs(a - b) > 12 for a, b in zip(before, now)) > 1
            same = f"\n\n{NOTHING} " + ("But the window does look different, so it may have worked. It can also be a video that goes on. Look at the screen if you can, before you say that it is done." if other else
                                       "It looks the same as well, so it probably did not work." if before and now else "Some things cannot be seen here, like the tick in a few older programs.") + " Do not do the same again: a second click could take it back. Tell the user if you cannot see whether it worked."
        return "Done. Now it looks like this, with new numbers:\n" + what + same

    def _state(self):
        """What the window shows, without where the keyboard is."""
        things = self.view.get("things")
        return things and [self.view.get("window"), *((t["type"], t["name"], *map(t.get, ("value", "on", "off", "x", "y"))) for t in things)]

    def _named(self, words):
        """{"number": n} of the one thing that is called like this, or {}. A name lasts longer than a number, which is new after every look."""
        words, things = words.strip().casefold(), [t for t in self.view.get("things", ()) if t["name"].strip()]
        for fits in (lambda n: n == words, lambda n: n.startswith(words), lambda n: words in n):
            found = [t for t in things if fits(t["name"].strip().casefold())]
            pressed = [t for t in found if t["type"] != "text"] or found      # the words on a button stand in the list too
            if pressed:
                return {"number": pressed[0]["n"]} if len(pressed) == 1 else {}
        return {}

    def _grid(self):
        """What the window looks like, very small, or b"". Only ever compared, and never kept."""
        try:
            return bytes.fromhex(self.desk.ask("grid").get("grid", ""))
        except (CommandError, ValueError):
            return b""

    def _spot(self, d):
        if d.get("number") is not None:
            if not self._thing(int(d["number"])):
                raise CommandError("There is no such number in the newest list. Use see_window, or click by name.")
            return {"n": int(d["number"])}
        if "x" in d and "y" in d:
            return {"x": min(1000, max(0, int(d["x"]))), "y": min(1000, max(0, int(d["y"])))}
        if d.get("name"):
            raise CommandError(f"Not exactly one thing here is called “{_short(str(d['name']), 50)}”. Use its number.")
        raise CommandError("Say the number of the thing.")

    def _click(self, d):
        self.grid = self._grid()
        self.desk.ask("click", **self._spot(d), double=bool(d.get("double")), right=bool(d.get("right")))
        return self._after()

    def _type_text(self, d):
        text = str(d["text"])
        if len(text) > 8000:
            raise CommandError("That is too long to type. Write it in a file and open that.")
        if d.get("number") is not None and (thing := self._thing(int(d["number"]))).get("type") in ("text", "button", "link", "picture", "tab", "column"):
            fields = ", ".join(f"[{t['n']}] “{_short(t['name'], 40)}”" for t in self.view.get("things", ()) if t["type"] in ("field", "text area", "number"))
            raise CommandError(f"Number {d['number']} is a {thing['type']}, nothing can be typed there. " + (f"The fields are: {fields[:600]}" if fields else "There is no field in the list."))
        talks = bool(TALKS.search(f"{self.view.get('program', '')} {self.view.get('title', '')}"))      # there Enter sends, so a new line needs Shift
        self.desk.ask("type", text=text, **(self._spot(d) if d.get("number") is not None else {}), over=bool(d.get("replace")), enter=bool(d.get("enter")), soft=talks)
        return self._after(1.0 if d.get("enter") else 0.3)

    def _press_keys(self, d):
        self.grid = self._grid()
        self.desk.ask("keys", keys=str(d["keys"]))
        return self._after()

    def _scroll(self, d):
        self.desk.ask("scroll", up=bool(d.get("up")), times=int(d.get("times") or 5), **(self._spot(d) if d.get("number") is not None else {}))
        return self._after(0.4)

    def _drag(self, d):
        spots = {k: min(1000, max(0, int(d[k]))) for k in ("x", "y", "x2", "y2")}
        self.grid = self._grid()
        self.desk.ask("drag", **spots)
        return self._after()

    def _wait(self, d):
        self.stop.wait(min(20, max(1, int(d["seconds"]))))
        return self._after(0)

    def _look_at_screen(self, _):
        self.picture = self.desk.ask("shot")["picture"] if self.desk.process else screen()
        return "The picture of the screen follows."

    # ------------------------------------------------------------ the web
    @staticmethod
    def _address(text):
        text = str(text).strip()
        return urlsplit(text if "://" in text else "https://" + text)._replace(fragment="").geturl().rstrip("/")

    def learn(self, text):
        """Addresses that the user wrote, or that a search found, can be opened without asking."""
        self.known |= {self._address(a.rstrip(".,;:!?")) for a in ADDRESS.findall(text)}

    def _here(self):
        said = self.surfer.look() if self.surfer.tab else ""
        if not self.surfer.tab:
            raise CommandError("No page is open.")
        return {"address": (said.splitlines() + ["", ""])[1], "things": {int(n): words for n, words in re.findall(r"^\[(\d+)\] (.+)$", said, re.M)}}

    def _web_search(self, d):
        found, problems = web_search.look_up([("news" if d.get("news") else "facts", str(d["words"])[:200])])
        for row in found:
            self.known.add(self._address(row["address"]))
        return "\n\n".join(f"{r['title']} {r.get('date', '')}\n{r['address']}\n{r['text']}" for r in found)[:self.letters] or (problems or ["Nothing was found."])[0]

    def _open_page(self, d):
        return self.surfer.open(d["address"])

    def _read_more(self, d):
        return self.surfer.look(int(d["part"]))

    def _open_link(self, d):
        return self.surfer.follow(int(d["number"]))

    def _press(self, d):
        return self.surfer.click(int(d["number"]))

    def _fill_in(self, d):
        return self.surfer.type(int(d["number"]), d["text"], bool(d.get("enter")))

    # ------------------------------------------------------------ taking it back
    def _keep(self, what, before=None):
        key = f"{int(time.time())}-{secrets.token_hex(6)}"
        folder = self.old / key
        folder.mkdir(parents=True, exist_ok=True)
        if before is not None:
            (folder / "before").write_bytes(before)
        (folder / "what.json").write_text(json.dumps(what), "utf-8")
        return key


def take_back(old, key):
    """Undoes one change. Refuses when somebody has changed it since."""
    folder = Path(old) / str(key)
    if not re.fullmatch(r"\d+-[0-9a-f]{12}", str(key)) or not (folder / "what.json").is_file():
        raise CommandError("That is too long ago to undo.")
    what = json.loads((folder / "what.json").read_text("utf-8"))
    if what["kind"] == "write":
        file, before = Path(what["path"]), folder / "before"
        if _sum(file) != what["sum"]:
            raise CommandError(f"{file.name} was changed since then, so it stays as it is.")
        if before.is_file():
            shutil.copyfile(before, file)
        else:
            recycle([file])
    else:
        for a, b in what["pairs"]:
            if not Path(b).exists() or Path(a).exists() and a.lower() != b.lower():
                raise CommandError("Something was moved or renamed since then, so it stays as it is.")
        for a, b in reversed(what["pairs"]):
            Path(a).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(b, a)
    shutil.rmtree(folder, ignore_errors=True)


def tidy(old):
    """Forgets versions that are older than a month."""
    for folder in Path(old).glob("*-*") if Path(old).is_dir() else ():
        if folder.name.split("-")[0].isdigit() and int(folder.name.split("-")[0]) < time.time() - KEPT_DAYS * 86400:
            shutil.rmtree(folder, ignore_errors=True)


PDF_PAGE = """<!doctype html><meta charset="utf-8"><script type="module">
import * as library from "/pdf.js"; library.GlobalWorkerOptions.workerSrc = "/pdf.worker.js";
try { const doc = await library.getDocument({ url: "/doc.pdf", useWasm: false, wasmUrl: "/", disableFontFace: true, enableXfa: false }).promise, parts = []; let size = 0, n = 1;
  for (; n <= doc.numPages && size < 400000; n++) { const page = await doc.getPage(n); let text = "", low = null; for (const i of (await page.getTextContent()).items) { if (i.str === undefined) continue; const y = i.transform[5];
    if (low !== null && text && !text.endsWith("\\n") && Math.abs(y - low) > 14) text += "\\n"; text += i.str + (i.hasEOL ? "\\n" : ""); if (i.str.trim()) low = y; } parts.push(`[Page ${n}]\\n${text.trim()}`); size += text.length; page.cleanup(); }
  window.found = { text: parts.join("\\n\\n") + (n <= doc.numPages ? `\\n[Only ${n - 1} of ${doc.numPages} pages.]` : ""), words: size };
} catch (error) { window.found = { problem: error.name === "PasswordException" ? "It has a password." : "It may be damaged." }; }</script>"""


def pdf(file):
    """The words of a PDF file. A hidden browser without a way online reads it, because the file may come from anywhere."""
    from harness.files import Workspace
    from harness.pages import PageResult, _Browser, _Site, _Tab
    with tempfile.TemporaryDirectory(prefix="curlicue-", ignore_cleanup_errors=True) as box:
        for name in ("pdf.js", "pdf.worker.js", "jbig2_nowasm_fallback.js", "openjpeg_nowasm_fallback.js"):
            shutil.copyfile(config.PROJECT_DIR / "ui" / "pdf" / name, Path(box, name))
        shutil.copyfile(file, Path(box, "doc.pdf"))
        Path(box, "index.html").write_text(PDF_PAGE, "utf-8")
        site = _Site(Workspace(Path(box)))
        browser = None
        try:
            browser = _Browser(site.origin)
            tab, end = _Tab(browser, PageResult(), site), time.monotonic() + 60
            tab.open(site.origin)
            while time.monotonic() < end and not tab.evaluate("Boolean(window.found)"):
                tab.pump(0.1)
            found = json.loads(tab.evaluate("JSON.stringify(window.found || {problem: 'It took too long.'})") or "{}")
        finally:
            if browser:
                browser.close()
            site.shutdown()
            site.server_close()
    if not found.get("text") or found.get("problem"):
        raise CommandError(f"That PDF cannot be read. {found.get('problem', '')}")
    if found["words"] < 10:
        raise CommandError("That PDF is a scan: it holds pictures of pages and no words.")
    return found["text"]


class _Shell(ctypes.Structure):
    _fields_ = [("window", ctypes.c_void_p), ("what", ctypes.c_uint), ("start", ctypes.c_wchar_p), ("to", ctypes.c_wchar_p), ("flags", ctypes.c_ushort), ("broken", ctypes.c_int), ("names", ctypes.c_void_p), ("title", ctypes.c_wchar_p)]


def recycle(paths):
    """Into the recycle bin, or not at all: what does not fit there is not deleted for good."""
    text = "\0".join(map(str, paths)) + "\0\0"
    order = _Shell(None, 3, ctypes.cast(ctypes.create_unicode_buffer(text), ctypes.c_wchar_p), None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, 0, None, None)      # with undo, without questions, and stop when it would destroy
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(order)) or order.broken or any(Path(p).exists() for p in paths):
        raise CommandError("Windows could not put that in the recycle bin.")


def screen():
    """The main screen as a PNG for a model, not wider than 1600 dots."""
    code = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; Add-Type 'using System.Runtime.InteropServices; public class D { [DllImport(\"user32.dll\")] public static extern bool SetProcessDPIAware(); }'; [void][D]::SetProcessDPIAware();"
            "$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; $a=New-Object Drawing.Bitmap $b.Width,$b.Height; $g=[Drawing.Graphics]::FromImage($a); $g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size);"
            "$w=[Math]::Min(1600,$b.Width); $s=New-Object Drawing.Bitmap $a,$w,([int]($b.Height*$w/$b.Width)); $light=0; for($x=5;$x -lt $w;$x+=40){for($y=5;$y -lt $s.Height;$y+=40){$c=$s.GetPixel($x,$y); if($c.R+$c.G+$c.B -gt 12){$light++}}}; if(!$light){'black'; exit}; $m=New-Object IO.MemoryStream; $s.Save($m,[Drawing.Imaging.ImageFormat]::Png); [Convert]::ToBase64String($m.ToArray())")
    from harness.desk import compiler_world
    with compiler_world() as world:
        done = subprocess.run([str(config.SYSTEM_ROOT / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", code], capture_output=True, text=True, timeout=40, creationflags=NO_WINDOW, env=world)
    if done.stdout.strip() == "black":
        raise CommandError("The screen is black: it is off, or this computer is locked.")
    if done.returncode or len(done.stdout) < 1000:
        raise CommandError("The screen could not be seen.")
    return "data:image/png;base64," + done.stdout.strip()
