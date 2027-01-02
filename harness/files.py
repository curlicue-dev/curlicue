"""Path checks and file changes (PLAN.md section 7, layer 1).

Every file command goes through Workspace.resolve(). It follows links to the real location first and only
then checks the folder, so "..", links and junctions cannot lead outside.
"""
import contextlib
import ctypes
import errno
import json
import difflib
import fnmatch
import os
import re
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import config

RESERVED = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$", "CLOCK$",
            *(f"{n}{i}" for n in ("COM", "LPT") for i in "0123456789¹²³")}
MAX_SAVED_BYTES = 25 * 2**20                                      # bigger files are not in save points
SKIP_FOLDERS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".idea", ".vscode", "target", "bin", "obj"}
MAX_READ_CHARS = 24_000
MAX_FILE_BYTES = 2_000_000


def bare_script(name, content):
    """A .js or .css file without the HTML tag around it. MEASURED: a small model put <script> into its .js file, was told of the error in line 2, and saved the same file four times."""
    tag = {".js": "script", ".mjs": "script", ".css": "style"}.get(Path(name).suffix.lower())
    found = tag and re.match(rf"((?:\s*(?://[^\n]*\n|/\*.*?\*/))*\s*)<{tag}\b[^>]*>[ \t]*\n?(.*?)\s*</{tag}>\s*\Z", content, re.S | re.I)
    return f"{found[1]}{found[2]}\n" if found else content


def closed_comments(name, text):
    """Comments of a script or a style sheet that were written the HTML way. MEASURED: one "-->" in place of "*/" made the rest of a script a
    comment. The model looked for the mistake for ten minutes, and right tests were thrown out for it."""
    kind = Path(name).suffix.lower()
    if kind not in (".js", ".mjs", ".css") or "-->" not in text:
        return text
    lines, inside = text.split("\n"), False
    for i, line in enumerate(lines):
        bare = line.strip()
        if not inside and (alone := re.fullmatch(r"<!--(.*?)-->", bare)):
            lines[i] = line[:len(line) - len(line.lstrip())] + (f"/*{alone[1]}*/" if kind == ".css" else f"//{alone[1].rstrip()}")
            continue
        inside = inside or bare.startswith("/*")
        if inside and "*/" in bare:
            inside = False
        elif inside and bare.endswith("-->") and not next((l.strip() for l in lines[i + 1:] if l.strip()), "").startswith("*"):      # an arrow in the middle of a comment stays
            lines[i], inside = line.rstrip()[:-3] + "*/", False
    return "\n".join(lines)


class Refused(Exception):
    """The request breaks a safety rule. Shown in Activity as blocked."""


class CommandError(Exception):
    """An ordinary mistake, explained so the model can fix it."""


def real(path):
    return Path(os.path.realpath(path))


def _key(path):
    return os.path.normcase(str(path)).rstrip("\\")


def usual():
    """The letters that programs without Unicode use on this computer: cp1252 in the west, cp1251 for Russian, cp932 for Japanese."""
    number = ctypes.windll.kernel32.GetACP()
    return "cp1252" if number == 65001 else f"cp{number}"


def _wide(data):
    """Text of Notepad and PowerShell in two bytes a letter, or None."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        with contextlib.suppress(UnicodeDecodeError):
            text = data.decode("utf-16")
            return None if "\0" in text else text


def binary(data):
    """True for a picture, a program and everything else that holds no text."""
    return b"\0" in data[:4096] and _wide(data) is None


def decode(data):
    """(text, encoding). Old files are often not UTF-8, and saving those as UTF-8 would spoil every accent in them."""
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig", "replace"), "utf-8-sig"
    if (text := _wide(data)) is not None:
        return text, "utf-16"
    declared = re.search(rb"""^[ \t]*#.*?coding[:=][ \t]*([-\w.]+)|<meta[^>]+charset=["']?([-\w]+)""", b"\n".join(data[:2000].split(b"\n")[:2]) + b"\n" + (data[:2000] if b"<meta" in data[:2000] else b""), re.M | re.I)
    said = (declared[1] or declared[2]).decode() if declared else ""      # without accents in it, a file does not show its encoding
    for encoding in (said, "utf-8", usual(), "cp1252"):
        try:
            if encoding:
                return data.decode(encoding), encoding
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("latin-1"), "latin-1"


def read(file):
    """One of our own files. MEASURED: while it is being saved, Windows refuses it for a moment, and a good list counted as empty: a folder was gone from the list, and the next save
    would have kept it so."""
    return json.loads(patient(lambda: Path(file).read_text("utf-8")))


def kept(file, usual, sound=lambda found: True):
    """What keep() saved, read again. usual comes back when there is nothing, or when the file is damaged: cut in half, full of zeros after a power cut, or not what it should be.
    FOUND by breaking each of our files in 13 ways: three of them kept Curlicue from opening."""
    try:
        found = read(file)
        return found if type(found) is type(usual) and sound(found) else usual
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return usual


HELD = "Another program is using this list just now, so nothing was changed. Try again in a moment."
UNREAD = "Another program was using this list when Curlicue opened, so it could not be read. Close Curlicue and open it again. Nothing is lost."


def own(file, usual, sound=lambda found: True):
    """A list of ours that is about to be changed and saved again. FOUND: one that another program held for a second counted as empty, and the next save put one topic
    in the place of all. Now a held file is refused, and a damaged one is laid aside."""
    try:
        found = read(file)
        if type(found) is type(usual) and sound(found):
            return found
    except FileNotFoundError:
        return usual
    except OSError:
        raise CommandError(HELD) from None
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        pass
    with contextlib.suppress(OSError):
        swap(file, file.with_suffix(".damaged"))
    return usual


def keep(file, text):
    """Saves a file of our own all or not at all. FOUND: an end at the wrong moment left half a list of downloads, and it was forgotten."""
    fresh = file.with_name(f"{file.name}.{secrets.token_hex(3)}.new")
    try:
        with open(fresh, "w", encoding="utf-8") as out:
            out.write(text)
            out.flush()
            try:                                                 # without this the name can be on the drive before the text is, and a power cut leaves a file full of zeros
                os.fsync(out.fileno())                           # MEASURED: 1 to 4 thousandths of a second
            except OSError as error:                             # a drive that cannot do it. A full one must not count as saved
                if full(error):
                    raise
        swap(fresh, file)
    finally:
        with contextlib.suppress(OSError):
            fresh.unlink(missing_ok=True)


def full(error):
    """Is the drive full? Windows has two numbers of its own for it."""
    return error.errno == errno.ENOSPC or getattr(error, "winerror", 0) in (39, 112)


def swap(fresh, file):
    """FOUND: a file that somebody reads just now, such as a virus scanner, cannot be replaced, and a chat was not saved. It takes a moment."""
    return patient(lambda: os.replace(fresh, file))


def patient(do):
    """Reads, moves or deletes a file, and waits a moment when somebody else has it just now."""
    for wait in (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 0):
        try:
            return do()
        except PermissionError:
            if not wait:
                raise
            time.sleep(wait)


def sweep(folder):
    """At the start: what keep() left when the computer went off in the middle. It may hold a piece of a chat that was deleted since."""
    for place in ("*", "talks/*", "computer/*", "coder/*", "folders/*/*", "sync/*"):
        for file in Path(folder).glob(place + ".new"):
            with contextlib.suppress(OSError):
                if re.search(r"\.[0-9a-f]{6}\.new$", file.name) and time.time() - file.stat().st_mtime > 60:
                    file.unlink()


def inside(path, folder):
    path, folder = _key(path), _key(folder)
    return path == folder or path.startswith(folder + "\\")


def check_project_folder(path):
    """Refuses folders the AI must never be given. Returns the real path."""
    text = str(path).strip().strip('"')
    if not text:
        raise Refused("Choose a folder first.")
    if text.startswith(("\\\\", "//")):
        raise Refused("Network folders are not allowed.")
    if not Path(text).is_absolute():
        raise Refused(f"Use a full path, such as {config.PROJECTS_DIR / 'snake'}.")
    folder = real(text)
    if str(folder).startswith("\\\\"):
        raise Refused("Network folders are not allowed.")
    if folder == Path(folder.anchor):
        raise Refused("A whole drive cannot be a project folder.")
    home = real(Path.home())
    closed = {                                               # nothing inside these either
        "the Windows folder": config.SYSTEM_ROOT,
        "Program Files": Path(r"C:\Program Files"),
        "Program Files (x86)": Path(r"C:\Program Files (x86)"),
        "ProgramData": Path(r"C:\ProgramData"),
        "your AppData folder": home / "AppData",
        "your .ssh folder": home / ".ssh",
        "the harness's own folder": config.PROJECT_DIR,
        "the harness's data": config.DATA_DIR,
        "the AI programs": config.APPS_DIR,
        "the AI models": config.MODELS_DIR,
        "your saved chats": config.AI_DIR / "ui-profile",
        "the benchmarks folder": config.AI_DIR / "benchmarks",
    }
    closed |= {f"your models in {place}": place for place in config.model_folders()[1:]} | {"the AI models": config.model_folders()[0]}
    for name, place in closed.items():
        if inside(folder, real(place)):
            raise Refused(f"{folder} is in {name}, which is off limits.")
        if inside(real(place), folder):
            raise Refused(f"{folder} contains {name}, so it is too broad. Choose a smaller folder.")
    if folder in (home, real(config.AI_DIR)) or folder == real(config.PROJECTS_DIR):
        raise Refused(f"{folder} is too broad. Choose a folder inside it.")
    return folder


@dataclass
class Change:
    """One file change, kept for the before-and-after view."""
    path: str
    action: str
    before: str | None = None
    after: str | None = None

    def diff(self, limit=400):
        lines = list(difflib.unified_diff((self.before or "").splitlines(), (self.after or "").splitlines(),
                                          "before", "after", lineterm="", n=3))[2:]
        return "\n".join(lines[:limit]) + (f"\n... {len(lines) - limit} more lines" if len(lines) > limit else "")


@dataclass
class Workspace:
    root: Path
    extras: list = field(default_factory=list)               # [(Path, "edit" | "read")]
    locked: tuple = ("tests",)                               # folders inside root that models may read, not change
    root_mode: str = "edit"

    def __post_init__(self):
        self.root = real(self.root)
        self.extras = [(real(p), mode) for p, mode in self.extras]

    # ------------------------------------------------------------ the check
    def resolve(self, text, write=False, allow_locked=False):
        text = str(text or "").strip().strip('"').replace("/", "\\")
        if not text or text == ".":
            path = self.root
        else:
            self._check_text(text)
            path = Path(text) if Path(text).is_absolute() else self.root / text
        try:
            path = real(path)
        except (OSError, ValueError) as error:
            raise Refused(f"{text} cannot be resolved: {error}") from None
        mode = next((m for folder, m in [(self.root, self.root_mode), *self.extras] if inside(path, folder)), None)
        if mode is None:
            raise Refused(f"{text} is outside the allowed folders. Use paths inside the project, such as game.js.")
        if write:
            if mode != "edit":
                raise Refused(f"{text} is in a read-only folder.")
            if path == self.root or any(path == folder for folder, _ in self.extras):
                raise Refused("The project folder itself cannot be changed, only what is inside it.")
            if ".git" in (part.lower() for part in path.parts):
                raise Refused("The .git folder cannot be changed.")
            if not allow_locked and any(inside(path, self.root / name) for name in self.locked):
                raise Refused(f"{text} is locked. If you think a test is wrong, say so with the problem command.")
            if path.is_file() and path.stat().st_nlink > 1:
                raise Refused(f"{text} is linked to a file somewhere else, so it cannot be changed.")
        return path

    @staticmethod
    def _check_text(text):
        if text.startswith("\\\\"):
            raise Refused("Network and device paths are not allowed.")
        if text.startswith("\\") or re.match(r"^[A-Za-z]:(?!\\)", text):
            raise Refused("Use a path inside the project, such as game.js.")
        rest = text[2:] if re.match(r"^[A-Za-z]:\\", text) else text
        if ":" in rest:
            raise Refused("Names with ':' are not allowed.")
        if any(ord(c) < 32 for c in text) or re.search(r'[<>|?*"]', rest):
            raise Refused(f"{text!r} contains characters that are not allowed in a file name.")
        for part in rest.split("\\"):
            if part in ("", ".", ".."):
                continue
            if part.split(".")[0].strip().upper() in RESERVED:
                raise Refused(f"{part} is a reserved Windows name.")
            if part != part.rstrip(" ."):
                raise Refused(f"{part!r} ends with a dot or space, which Windows does not allow.")

    def name(self, path):
        """How a path is shown: relative to the project when possible."""
        path = Path(path)
        return path.relative_to(self.root).as_posix() if inside(path, self.root) else str(path)

    # ------------------------------------------------------------ reading
    def walk(self, start=None):
        for folder, folders, names in os.walk(start or self.root):
            folders[:] = sorted(f for f in folders if f.lower() not in SKIP_FOLDERS
                                and not os.path.isjunction(os.path.join(folder, f))
                                and not os.path.islink(os.path.join(folder, f)))
            for name in sorted(names):
                yield Path(folder, name)

    def listing(self, path="", limit=200):
        start = self.resolve(path)
        if start.is_file():
            return f"{self.name(start)}  {start.stat().st_size:,} bytes"
        if not start.exists():
            raise CommandError(f"There is no folder {path}. {self._nearby(path)}")
        rows = []
        for file in self.walk(start):
            if len(rows) == limit:
                rows.append("... more files not shown. List a folder inside this one.")
                break
            try:
                rows.append(f"{self.name(file)}  {file.stat().st_size:,} bytes")
            except OSError:
                continue
        return "\n".join(rows) or "(no files yet)"

    def read_text(self, path):
        file = self.resolve(path)
        if file.is_dir():
            raise CommandError(f"{path} is a folder. Use list to see what is in it.")
        if not file.exists():
            raise CommandError(f"There is no file {path}. {self._nearby(path)}")
        if file.stat().st_size > MAX_FILE_BYTES:
            raise CommandError(f"{path} is too big to open ({file.stat().st_size:,} bytes). Use search instead.")
        data = file.read_bytes()
        if binary(data):
            raise CommandError(f"{path} is not a text file. For a picture, use view_image.")
        return decode(data)[0].replace("\r\n", "\n")

    def read(self, path, first=None, last=None):
        text = self.read_text(path)
        lines = text.split("\n")
        total = len(lines) - (1 if text.endswith("\n") else 0)
        first, last = max(1, first or 1), min(total, last or total)
        if first > max(total, 1):
            raise CommandError(f"{path} only has {total} lines.")
        body = "\n".join(lines[first - 1:last])
        if len(body) > MAX_READ_CHARS:
            body = body[:MAX_READ_CHARS]
            last = first + body.count("\n")
            body += f'\n... cut here. Read on with lines="{last}-{min(total, last + 300)}".'
        return f"{self.name(self.resolve(path))}, lines {first}-{last} of {total}:\n{body}"

    def search(self, text, path="", pattern="*", limit=60):
        if not text:
            raise CommandError("Say what to search for, for example <search text=\"speed\"/>.")
        found = []
        for file in self.walk(self.resolve(path)):
            if not fnmatch.fnmatch(file.name.lower(), pattern.lower()) or file.stat().st_size > MAX_FILE_BYTES or re.search(r"[.-]min\.(js|css)$", file.name):
                continue
            data = file.read_bytes()
            if binary(data):
                continue
            for number, line in enumerate(decode(data)[0].splitlines(), 1):
                if text.lower() in line.lower():
                    found.append(f"{self.name(file)}:{number}: {line.strip()[:200]}")
                    if len(found) == limit:
                        return "\n".join(found) + "\n... more matches not shown."
        return "\n".join(found) or f"Nothing contains {text!r}."

    def _nearby(self, path):
        names = [self.name(f) for f in self.walk()][:500]
        close = difflib.get_close_matches(str(path).replace("\\", "/"), names, 3, 0.5)
        return f"Did you mean {', '.join(close)}?" if close else "Use list to see the files."

    # ------------------------------------------------------------ changing
    def write(self, path, content, allow_locked=False):
        file = self.resolve(path, write=True, allow_locked=allow_locked)
        if file.is_dir():
            raise CommandError(f"{path} is a folder.")
        if len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise CommandError("That is too long for one file. Split it up.")
        note = re.match(r"\s*(//|#)?[ \t]*(@about\s[^\n]*)", content)
        if note:                                                 # MEASURED: the note stood in the HTML as plain text, so visitors saw it. Later also with the // of a script before it
            from harness.notes import MARKS
            before, after = MARKS.get(file.suffix.lower(), ("", ""))
            if not note[1] or before and before.strip() != note[1]:
                content = f"{before}{note[2].strip()}{after}{content[note.end():]}"
        if file.suffix.lower() in (".html", ".htm") and (not file.exists() or "<!doctype" in (self._peek(file) or "")[:400].lower()):      # also when a second version forgets it. Without it a browser lays the page out by the rules of 1998
            content = re.sub(r"\A((?:\s*<!--.*?-->)*\s*)(?=<html\b)", lambda m: f"<!DOCTYPE html>\n{m[1].lstrip()}", content, count=1, flags=re.S | re.I)
        content = closed_comments(file.name, bare_script(file.name, content))
        before = self._peek(file)
        self._save(file, content)
        return Change(self.name(file), "changed" if before is not None else "created", before, content)

    def edit(self, path, find, replace, allow_locked=False, check=None):
        file = self.resolve(path, write=True, allow_locked=allow_locked)
        before = self.read_text(path)
        if not find.strip():
            raise CommandError("The find part is empty. Copy the exact lines you want to change.")
        count = before.count(find)
        if count != 1:
            loose = self._loose_match(before, find) if count == 0 else None
            core = self._without_same_edges(before, find, replace) if count == 0 and loose is None else None
            if core:
                find, replace = core
            elif loose is None:
                raise CommandError(self._edit_help(path, before, find, count))
            else:
                find = loose
        if find == replace:
            raise CommandError("find and replace are the same, so nothing would change: the file says this already. Change something else. If the code is right as it is, use problem to say which test is wrong and why.")
        after = closed_comments(file.name, before.replace(find, replace, 1))
        if check:
            check(after)
        self._save(file, after)
        return Change(self.name(file), "changed", before, after)

    @staticmethod
    def _loose_match(text, find):
        """Same lines apart from spaces at the line ends, and only one such place."""
        lines, wanted = text.split("\n"), [line.rstrip() for line in find.split("\n")]
        starts = [i for i in range(len(lines) - len(wanted) + 1)
                  if [line.rstrip() for line in lines[i:i + len(wanted)]] == wanted]
        if len(starts) != 1:
            return None
        match = "\n".join(lines[starts[0]:starts[0] + len(wanted)])
        return match if text.count(match) == 1 else None

    @classmethod
    def _without_same_edges(cls, text, find, replace):
        """The first and last lines that find and replace share do not change anything, so a slip in them does not matter.

        Takes as few of them away as it can. (find, replace) or None. MEASURED: one skipped comment there cost a whole try."""
        old, new = find.split("\n"), replace.split("\n")
        most = min(len(old), len(new))
        top = next((i for i in range(most) if old[i] != new[i]), most)
        end = next((i for i in range(most - top) if old[-1 - i] != new[-1 - i]), most - top)
        for cut in range(1, top + end + 1):
            for first in range(max(0, cut - end), min(top, cut) + 1):
                last = cut - first
                part = "\n".join(old[first:len(old) - last])
                if len(part.strip()) < 25:                       # too little to be sure of the place
                    continue
                match = part if text.count(part) == 1 else cls._loose_match(text, part)
                if match:
                    return match, "\n".join(new[first:len(new) - last])
        return None

    @staticmethod
    def _edit_help(path, text, find, count):
        if count > 1:
            return (f"The find text appears {count} times in {path}. "
                    "Include a line above or below it, so that it matches only one place.")
        lines, size = text.split("\n"), max(1, find.count("\n") + 1)
        best, score = 0, 0.0
        for start in range(max(1, len(lines) - size + 1)):
            ratio = difflib.SequenceMatcher(None, "\n".join(lines[start:start + size]), find, autojunk=False).quick_ratio()
            if ratio > score:
                best, score = start, ratio
        if score < 0.4:
            return f"The find text is not in {path}. Read the file again and copy the lines exactly."
        near = "\n".join(lines[best:best + size])
        there = {line.strip() for line in lines}
        odd = next((line.strip() for line in find.split("\n") if line.strip() and line.strip() not in there), "")
        if odd:
            near += f"\n\nThis line of your find is nowhere in the file: {odd[:200]}"
        else:                                                    # every line is there, but others stand between them
            near += "\n\nEach line of your find is in the file, but not directly below each other: you skipped lines or changed the spaces. Use fewer lines."
        return (f"The find text is not in {path}. The closest part is lines {best + 1}-{best + size}:\n{near}\n"
                "Copy the lines exactly as they are in the file, including spaces at the start.")

    def move(self, path, to):
        source, target = self.resolve(path, write=True), self.resolve(to, write=True)
        self._refuse_unsaved(source, path)
        if not source.exists():
            raise CommandError(f"There is no file {path}. {self._nearby(path)}")
        if target.exists():
            raise CommandError(f"{to} already exists. Delete it first or choose another name.")
        if source.is_dir() and inside(target, source):
            raise CommandError("A folder cannot be moved into itself.")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(target))
        return Change(f"{self.name(source)} -> {self.name(target)}", "moved")

    def delete(self, path):
        file = self.resolve(path, write=True)
        if not file.exists():
            raise CommandError(f"There is no file {path}. {self._nearby(path)}")
        if any(inside(self.root / name, file) for name in self.locked if (self.root / name).exists()):
            raise Refused(f"{path} contains locked tests.")
        self._refuse_unsaved(file, path)
        before = self._peek(file)
        if file.is_dir():
            if any(f for f in file.rglob(".git")):
                raise Refused(f"{path} contains a .git folder.")
            shutil.rmtree(file)
        else:
            file.unlink()
        return Change(self.name(file), "deleted", before, None)

    @staticmethod
    def _peek(file):
        if not file.is_file() or file.stat().st_size > MAX_FILE_BYTES:
            return None
        data = file.read_bytes()
        return None if binary(data) else decode(data)[0].replace("\r\n", "\n")

    @staticmethod
    def _refuse_unsaved(file, path):
        """Save points leave these out, so losing them could not be undone."""
        inner = file.rglob("*") if file.is_dir() else ()
        if file.name.lower() in SKIP_FOLDERS or any(f.name.lower() in SKIP_FOLDERS for f in inner if f.is_dir()):
            raise Refused(f"{path} holds installed or built files, which undo cannot bring back. Leave it alone.")
        if any(f.stat().st_size > MAX_SAVED_BYTES for f in (file.rglob("*") if file.is_dir() else [file]) if f.is_file()):
            raise Refused(f"{path} is too big for undo, so it may not be moved or deleted.")

    @staticmethod
    def _save(file, content):
        """Keeps the line endings and the encoding that the file already had."""
        file.parent.mkdir(parents=True, exist_ok=True)
        content, encoding = content.replace("\r\n", "\n"), "utf-8"
        if file.is_file():
            data = file.read_bytes()
            old, encoding = decode(data)
            if old.count("\r\n") * 2 > old.count("\n"):
                content = content.replace("\n", "\r\n")
        try:
            data = content.encode(encoding)
        except UnicodeEncodeError:                               # a new character that the old encoding does not have
            data = content.encode("utf-8")
        temporary = file.with_name(file.name + ".saving")
        temporary.write_bytes(data)
        swap(temporary, file)
