"""Puts Strata on this computer with one button, and takes it away again. It goes into a folder of ours, so one that somebody installed by hand is never touched.
We fetch only its command, one version that we know by its checksum. What is newer, and the engine for the graphics card, it fetches itself: it takes only files that its makers signed."""
import hashlib
import http.client
import json
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from harness import strata, trust
from harness.files import CommandError
from harness.sandbox import Job

VERSION = "0.1.100"
PACKED = {"url": f"https://github.com/Niko1221/Strata/releases/download/v0.2.48/strata-control-{VERSION}-windows-x86_64.zip", "bytes": 64_521_326,
          "sha256": "88fe52816d5f88399b0f6284516d57ca2cbd69f98b9beac4f87d1d81e05424e2"}
ROOM_GB = 4                                                      # the command, and the biggest engine packed and unpacked
ENGINES = (("amd", 0.9, 0.9), ("radeon", 0.9, 0.9), ("nvidia", 0.7, 1.3), ("geforce", 0.7, 1.3), ("rtx", 0.7, 1.3), ("intel", 0.1, 0.1), ("arc", 0.1, 0.1))      # what the engine for a card weighs to download, in GB
WRONG = {5: "Strata refused the download, because it was not signed as it should be.", 7: "Strata is running a model. Stop it first, then try again.", 6: "Strata could not fetch its newest version."}


def engine_size(card):
    """What its engine for this card weighs, in words."""
    least, most = next(((a, b) for name, a, b in ENGINES if name in (card or "").lower()), (0.1, 1.3))
    return f"about {least} GB" if least == most else f"{least} to {most} GB"


class StrataStore:
    def __init__(self, tell=lambda message: None, busy=lambda: False):
        self.tell, self.busy = tell, busy
        self.lock, self.quit, self.job = threading.Lock(), threading.Event(), None
        self.doing, self.problem = None, ""                      # {doing, part} while something happens

    def view(self, card=""):
        ours = strata.ours()
        return {"here": strata.program() is not None, "ours": ours is not None and strata.program() == ours, "doing": self.doing, "problem": self.problem, "megabytes": PACKED["bytes"] // 1_000_000, "engine": engine_size(card)}

    def _show(self):
        self.tell({"type": "strata", "doing": self.doing, "problem": self.problem, "here": strata.program() is not None})

    def _step(self, doing, part):
        self.doing = {"doing": doing, "part": round(part, 3)}
        self._show()

    def _begin(self, work, doing):
        with self.lock:
            if self.doing:
                raise CommandError("One moment, it is still busy.")
            self.doing, self.problem = {"doing": doing, "part": 0}, ""
            self.quit.clear()
        self._show()

        def run():
            try:
                work()
            except (CommandError, OSError, zipfile.BadZipFile, subprocess.SubprocessError, http.client.HTTPException) as error:
                self.problem = str(error) if isinstance(error, CommandError) else f"That did not work. {trust.plain(error)}"
            finally:
                self.doing = None
                self._show()
        threading.Thread(target=run, daemon=True).start()

    # ------------------------------------------------------------ the buttons
    def install(self):
        if strata.program():
            raise CommandError("Strata is on this computer already.")
        home = next(p for p in (strata.HOME, *strata.HOME.parents) if p.exists())
        if shutil.disk_usage(home).free < ROOM_GB * 2**30:
            raise CommandError(f"There is too little room on the drive. Strata and its engine need {ROOM_GB} GB for a moment.")
        self._begin(self._install, "Downloading")

    def renew(self):
        """Its newest version, and the newest of the engines that are here."""
        if not strata.ours():
            raise CommandError("This Strata was not installed by Curlicue. Update it the way you installed it.")
        if self.busy():
            raise CommandError("A model is running. Wait until it is done, then try again.")
        self._begin(lambda: self._newest(engine=True), "Looking for a newer one")

    def stop(self):
        self.quit.set()
        if job := self.job:
            job.close()

    def remove(self):
        """Our copy goes, with its engines. The files of models stay."""
        if self.doing or self.busy():
            raise CommandError("One moment, it is still busy.")
        if not strata.ours():
            raise CommandError("This Strata was not installed by Curlicue. Remove it the way you installed it.")
        gone = Path(tempfile.mkdtemp(dir=strata.HOME.parent, prefix="strata-gone-"))
        try:
            strata.HOME.replace(gone / "strata")                 # all or nothing
        except OSError:
            gone.rmdir()
            raise CommandError("A program still uses it. Close what runs with Strata, then try again.") from None
        shutil.rmtree(strata.longer(gone), ignore_errors=True)
        self._show()

    # ------------------------------------------------------------ the work
    def _install(self):
        """Everything happens beside its place. It is put there only when it works."""
        strata.HOME.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=strata.HOME.parent, prefix="strata-new-", ignore_cleanup_errors=True) as folder:
            box, size, sum_, told = Path(folder), 0, hashlib.sha256(), 0
            with self._fetch() as answer, open(box / "packed.zip", "wb") as out:
                while piece := answer.read(2**18):
                    if self.quit.is_set():
                        return
                    out.write(piece)
                    sum_.update(piece)
                    size += len(piece)
                    if size > PACKED["bytes"]:
                        break
                    if time.monotonic() - told > 0.4:
                        told = time.monotonic()
                        self._step("Downloading", size / PACKED["bytes"] * 0.8)
            if sum_.hexdigest() != PACKED["sha256"]:
                raise CommandError("The download arrived damaged and was thrown away. Try it again.")
            self._step("Unpacking", 0.82)
            new = box / "new"
            with zipfile.ZipFile(box / "packed.zip") as z:
                z.extractall(strata.longer(new / "terminal"))
            if not (new / "terminal" / "bin" / "strata.cmd").is_file():      # packed in one folder more
                inner = next((d for d in (new / "terminal").iterdir() if (d / "bin" / "strata.cmd").is_file()), None)
                if not inner:
                    raise CommandError("The download does not look like Strata, so it was thrown away.")
                inner.replace(new / "inner")
                shutil.rmtree(strata.longer(new / "terminal"))
                (new / "inner").replace(new / "terminal")
            self._step("Trying it out", 0.9)
            code, said = self._run(new, "--version")
            if self.quit.is_set():
                return
            if code:
                raise CommandError("It was downloaded but does not start. " + said[-300:])
            if strata.HOME.exists():                             # what was left of an older one
                strata.HOME.replace(box / "old")
            try:
                new.replace(strata.HOME)
            except OSError:
                raise CommandError("The files could not be put in place. Is a virus scanner busy with them? Try it again.") from None
        self._step("Looking for a newer one", 0.94)
        try:
            self._newest(engine=False)
        except (CommandError, OSError, subprocess.SubprocessError):      # then this version does
            pass

    def _newest(self, engine):
        def heard(event):
            if event.get("event") == "progress":
                self._step("Downloading", min(1, max(0, float(event.get("percent") or 0) / 100)))
        code, said = self._run(strata.HOME, "update", "--yes", "--output", "jsonl", *(() if engine else ("--no-engine",)), heard=heard)
        if code and not self.quit.is_set():
            raise CommandError(WRONG.get(code, f"That did not work. {said[-300:]}"))

    def _run(self, home, *words, heard=lambda event: None):
        """Strata, until it ends: (its code, what it said)."""
        said, self.job = [], Job()
        try:
            process = self.job.popen([str(home / "terminal" / "bin" / "strata.cmd"), *words], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=strata.quiet_world(home), creationflags=strata.NO_WINDOW)
            if self.quit.is_set():
                self.job.close()
            with process.stdout as pipe:
                for line in pipe:
                    text = line.decode("utf-8", "replace").strip()
                    try:
                        event = json.loads(text)
                    except ValueError:
                        event = None
                    if isinstance(event, dict):
                        heard(event)
                    elif text:
                        said = [*said[-20:], text]
            return process.wait(timeout=30), " ".join(said)
        finally:
            self.job.close()
            self.job = None

    @staticmethod
    def _fetch():
        return urllib.request.urlopen(urllib.request.Request(PACKED["url"], headers={"User-Agent": "curlicue"}), timeout=40)
