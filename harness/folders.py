"""Folders that the user asks questions about in Chat: documents are read once, and for each question the passages that fit are looked up.

Nothing here goes online, and no document is changed. The texts lie beside the chats and not in them, so they are never synced. A folder is read
again when it is used, and only what is new or changed. PDFs are read in the window, where the program for them is (ui/js/folders.js).
"""
import base64
import contextlib
import hashlib
import itertools
import json
import math
import os
import re
import secrets
import shutil
import threading
import time
from array import array
from collections import Counter, defaultdict
from pathlib import Path

import config
from harness import documents, reading
from harness.files import CommandError, keep as keep_file

KINDS = {".pdf", ".docx", ".odt", ".rtf", ".pptx", ".odp", ".xlsx", ".ods", ".epub", ".eml", ".txt", ".md", ".csv", ".tsv", ".html", ".htm", ".mht", ".json", ".xml", ".srt", ".vtt", ".tex", ".log", ".ipynb",
         ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".php", ".rb", ".sql", ".css", ".yaml", ".yml", ".toml", ".ini"}
SKIPPED = {"node_modules", "__pycache__", "venv", "site-packages", "appdata", "$recycle.bin", "dist", "build"}
SECRET = re.compile(r"(^|[-_. ])(passwords?|secrets?|credentials?|id_rsa|id_ed25519)([-_. ]|$)", re.I)      # a file of passwords is nothing to ask about
FILES, LETTERS, ONE, BIGGEST, FOLDERS = 2000, 12_000_000, 400_000, 30 * 2**20, 30      # files of a folder, letters of all and of one, bytes of one, folders


def _terms(text, asked=False):
    """As in reading.py, and words of three letters too: in a whole folder "due" or "tax" can say a lot. asked: without the words that only make a question."""
    words = [w for w in reading.WORD.findall(text.lower()) if len(w) == reading.SMALL and w.isascii() and w.isalpha()]
    found = reading.terms(text) + words
    if not asked:
        return found
    plain = {t for w in reading.WORD.findall(text.lower()) if w in reading.PLAIN for t in reading.terms(w)} | FILLING
    return [t for t in found if t not in plain] or found


FILLING = set("the and for are was you how who why all any can did does get got had has her him his its not now our out she too use way what when which will with your whom whose where there their they them this that".split())


class Index:
    """Finds the passages that fit. The same way to rank as in reading.py, but ready for many questions."""

    def __init__(self, texts):
        self.rows, self.sizes, self.terms = [], array("I"), defaultdict(lambda: array("I"))
        for name, text in texts:
            for n, piece in enumerate(reading.pieces(text)):
                count = Counter(_terms(f"{Path(name).stem} {piece}" if not n else piece))
                for term, many in count.items():
                    self.terms[term].extend((len(self.rows), many))
                self.sizes.append(sum(count.values()))
                self.rows.append((name, n, piece))
        self.usual = sum(self.sizes) / max(1, len(self.sizes)) or 1

    def find(self, wanted, letters):
        """([(file, number, passage)] in the order of the documents, [files, the best first])."""
        own, every = self._best(wanted[:1]), self._best(wanted)
        best = list(dict.fromkeys(i for pair in itertools.zip_longest(own, every) for i in pair if i is not None))[:60]      # what fits the question itself always gets in: words that a model added once pushed it out
        order, taken, left, files = [], set(), letters, []
        for place, i in enumerate(best):                         # around the best ones the sentence often goes on
            order += [i, *(j for j in (i + 1, i - 1) if place < 4 and 0 <= j < len(self.rows) and self.rows[j][0] == self.rows[i][0])]
        for i in dict.fromkeys(order):
            if len(self.rows[i][2]) <= left:
                taken.add(i)
                left -= len(self.rows[i][2])
                if self.rows[i][0] not in files:
                    files.append(self.rows[i][0])
        return [self.rows[i] for i in sorted(taken)], files

    def _best(self, wanted):
        """Numbers of passages, the best first."""
        weight, scores = {}, defaultdict(float)
        for words, much in wanted:
            for term in _terms(words, asked=True):
                weight[term] = max(weight.get(term, 0), much * (0.25 if term.endswith("*") else 1))
        for term, much in weight.items():
            found = self.terms.get(term, ())
            rare = math.log(1 + (len(self.rows) - len(found) / 2 + 0.5) / (len(found) / 2 + 0.5))
            for at in range(0, len(found), 2):
                i, many = found[at], found[at + 1]
                scores[i] += much * rare * many * 2.2 / (many + 1.2 * (0.25 + 0.75 * self.sizes[i] / self.usual))
        return sorted(scores, key=lambda i: -scores[i])[:60]


class Folders:
    def __init__(self, tell=lambda message: None, home=None):
        self.tell, self.home, self.lock = tell, Path(home or config.DATA_DIR / "folders"), threading.RLock()
        self.reading, self.index, self.closing = {}, None, False      # reading: {id: how far}. index: (id, state, Index) of the folder that was asked last

    # ------------------------------------------------------------ what is kept
    def _file(self, which):
        if not re.fullmatch(r"[0-9a-f]{12}", str(which)):
            raise CommandError("That folder is not in the list any more.")
        return self.home / which / "folder.json"

    def load(self, which):
        try:
            row = json.loads(self._file(which).read_text("utf-8"))
            if all(isinstance(row[k], kind) for k, kind in (("id", str), ("name", str), ("path", str), ("files", dict))) and all(f["state"] for f in row["files"].values()):
                return {**row, "used": row.get("used") or 0}
            raise ValueError
        except (OSError, ValueError, KeyError, TypeError):       # one damaged folder must not hide all others
            raise CommandError("That folder is not in the list any more.") from None

    def _save(self, row):
        file = self._file(row["id"])
        (file.parent / "texts").mkdir(parents=True, exist_ok=True)
        keep_file(file, json.dumps(row, ensure_ascii=False))

    def _text(self, which, name):
        return self._file(which).parent / "texts" / (hashlib.sha256(name.encode()).hexdigest()[:32] + ".txt")

    def view(self):
        rows = []
        for file in sorted(self.home.glob("*/folder.json")) if self.home.is_dir() else ():
            with contextlib.suppress(CommandError):
                row = self.load(file.parent.name)
                files = row["files"].values()
                rows.append({"id": row["id"], "name": row["name"], "path": row["path"], "there": Path(row["path"]).is_dir(), "files": sum(f["state"] == "read" for f in files), "pdfs": sum(f["state"] == "pdf" for f in files),
                             "unread": [[n, f["why"]] for n, f in row["files"].items() if f["state"] == "unread"][:50], "more": row.get("more", 0), "part": self.reading.get(row["id"]), "used": row.get("used", 0)})
        return sorted(rows, key=lambda r: -r["used"])

    def _show(self):
        self.tell({"type": "folders", "folders": self.view()})

    # ------------------------------------------------------------ the list
    def add(self, path):
        place = Path(path)
        if not place.is_dir():
            raise CommandError("That folder is not there.")
        place = place.resolve()
        windows = Path(os.environ.get("SystemRoot", r"C:\Windows")).resolve()
        if place == Path(place.anchor) or place == Path.home().resolve() or place.is_relative_to(windows):
            raise CommandError("That is too much at once. Choose a folder with documents in it.")
        known = next((r for r in self.view() if Path(r["path"]) == place), None)
        if not known and len(self.view()) >= FOLDERS:
            raise CommandError("There are many folders in the list already. Take one out first.")
        which = known["id"] if known else secrets.token_hex(6)
        if not known:
            self._save({"id": which, "name": place.name, "path": str(place), "files": {}, "used": time.time()})
        self.look(which)
        return which

    def drop(self, which):
        """Forgets a folder. The documents themselves are not touched."""
        with self.lock:
            place = self._file(which).parent
            self.reading.pop(which, None)
            if self.index and self.index[0] == which:
                self.index = None
            for turn in range(40):                               # FOUND in a test: Windows or a virus scanner can hold a file for a moment, and then all of it silently stayed
                shutil.rmtree(place, ignore_errors=True)
                if not place.exists():
                    break
                time.sleep(0.05)
        self._show()
        if place.exists():
            raise CommandError("Windows still holds a file of that list. Try again in a moment.")

    # ------------------------------------------------------------ reading
    def look(self, which):
        """Reads what is new or changed, in the background."""
        with self.lock:
            row = self.load(which)
            if which not in self.reading:
                if not Path(row["path"]).is_dir():
                    raise CommandError(f"The folder {row['name']} is not where it was: {row['path']}")
                self.reading[which] = 0.0
                threading.Thread(target=self._look, args=(which,), daemon=True).start()

    @staticmethod
    def found(place):
        """{name: (time of change, bytes)} of the documents in it, and how many were too many."""
        files, more = {}, 0
        for folder, inner, names in os.walk(place):              # it does not follow links out of the folder
            inner[:] = sorted(d for d in inner if d.lower() not in SKIPPED and not d.startswith("."))
            for name in sorted(names):
                file = Path(folder, name)
                if file.suffix.lower() not in KINDS or name.startswith(("~$", ".")) or SECRET.search(file.stem):
                    continue
                try:
                    about = file.stat(follow_symlinks=False)
                except OSError:
                    continue
                if file.is_symlink():
                    continue
                if len(files) >= FILES:
                    more += 1
                else:
                    files[file.relative_to(place).as_posix()] = (round(about.st_mtime, 2), about.st_size)
        return files, more

    def _look(self, which):
        try:
            row = self.load(which)
            place, old, new = Path(row["path"]), row["files"], {}
            there, row["more"] = self.found(place)
            size, told = 0, time.monotonic()
            for n, (name, (changed, many)) in enumerate(there.items()):
                if self.closing or which not in self.reading:
                    return
                before = old.get(name)
                if before and [before["changed"], before["bytes"]] == [changed, many] and before["state"] != "pdf":
                    new[name] = before
                else:
                    new[name] = {"changed": changed, "bytes": many, **self._read(which, place, name, many, LETTERS - size)}
                size += new[name].get("letters", 0)
                self.reading[which] = round((n + 1) / len(there), 3)
                if time.monotonic() - told > 0.5:
                    told = time.monotonic()
                    self._show()
            for name in old.keys() - new.keys():
                self._text(which, name).unlink(missing_ok=True)
            with self.lock:
                if which in self.reading:
                    row["files"], row["looked"] = new, time.time()
                    self._save(row)
        except (CommandError, OSError):
            pass                                                 # it was taken out, or is not there just now: what was read before stays
        finally:
            self.reading.pop(which, None)
            self._show()

    def _read(self, which, place, name, many, letters):
        if many > BIGGEST:
            return {"state": "unread", "why": "too big"}
        if letters < 1000:
            return {"state": "unread", "why": "the folder holds more text than fits"}
        if name.lower().endswith(".pdf"):
            return {"state": "pdf"}
        try:
            return self._keep(which, name, documents.read(name, (place / name).read_bytes()))
        except CommandError as error:
            return {"state": "unread", "why": str(error)}
        except OSError:
            return {"state": "unread", "why": "it could not be opened"}

    def _keep(self, which, name, text):
        text = text[:ONE]
        file = self._text(which, name)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, "utf-8")
        return {"state": "read", "letters": len(text)}

    # ------------------------------------------------------------ PDFs, which the window reads
    def next_pdf(self):
        """One that nobody has read yet: {"id", "file", "data"}, or nothing."""
        for row in self.view():
            if not row["pdfs"] or not row["there"] or row["part"] is not None:
                continue
            full = self.load(row["id"])
            for name, f in full["files"].items():
                if f["state"] == "pdf":
                    try:
                        return {"id": row["id"], "folder": row["name"], "file": name, "left": row["pdfs"], "data": base64.b64encode((Path(full["path"]) / name).read_bytes()).decode()}
                    except OSError:
                        self.told(row["id"], name, "", "it could not be opened")
        return {}

    def told(self, which, name, text, why=""):
        """What the window read in a PDF."""
        with self.lock:
            row = self.load(which)
            if row["files"].get(name, {}).get("state") != "pdf":
                return                                           # changed or gone meanwhile
            room = LETTERS - sum(f.get("letters", 0) for f in row["files"].values())
            row["files"][name].update({"state": "unread", "why": why or ("the folder holds more text than fits" if room < 1000 else "no text in it")} if why or room < 1000 or not text.strip() else self._keep(which, name, text))
            self._save(row)
        self._show()

    # ------------------------------------------------------------ questions
    def ready(self, which):
        """The row and its index, built when it is asked about for the first time."""
        row = self.load(which)
        state = hashlib.sha256(json.dumps(row["files"], sort_keys=True).encode()).hexdigest()
        with self.lock:
            if not self.index or self.index[:2] != (which, state):
                self.index = None                                # the old one makes room first
                texts = []
                for name, f in row["files"].items():
                    if f["state"] == "read":
                        with contextlib.suppress(OSError):
                            texts.append((name, self._text(which, name).read_text("utf-8")))
                self.index = (which, state, Index(texts))
            row["used"] = time.time()
            self._save(row)
            return row, self.index[2]

    def close(self):
        self.closing, self.index = True, None
