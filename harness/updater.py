"""New versions of the app: from the branch `stable` of the repository that this folder was cloned from, or, for a copy that came as a
zip, from the releases on GitHub.

A new version is first unpacked beside the app and started there, without a window. Only a version that really opens is
installed, so a broken one never replaces the one that works. Files with changes of your own are never touched.
"""
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import config
from harness import files, trust
from harness.sandbox import NO_WINDOW

BRANCH = "stable"
RELEASE = "https://api.github.com/repos/curlicue-dev/curlicue/releases/latest"
EVERY, AGAIN = 30 * 60, 2 * 60       # seconds between two looks, and after one that did not work
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}      # never a sign-in window out of nowhere


def number(text):
    """(1, 2, 0) for 1.2.0 and v1.2.0, () for anything else."""
    found = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(text))
    return tuple(map(int, found.groups())) if found else ()


class Updater:
    def __init__(self, folder=config.PROJECT_DIR, data=config.DATA_DIR, tell=lambda message: None, machine=config.MACHINE_FILE):
        self.folder, self.tell, self.machine, self.closing = Path(folder), tell, Path(machine), False
        self.file, self.trial = Path(data) / "update.json", Path(data) / "update-trial"
        self.git_program = str(config.GIT) if config.GIT.exists() else shutil.which("git")
        self.lock, self.state = threading.Lock(), {"state": "idle", "problem": "", "news": [], "checked": 0}
        self.hurry = threading.Event()

    # ------------------------------------------------------------ git
    def git(self, *words, seconds=30, folder=None):
        done = subprocess.run([self.git_program, *words], cwd=folder or self.folder, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=seconds, env={**os.environ, **QUIET}, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
        if done.returncode:
            raise OSError(done.stderr.strip()[-300:] or f"git {words[0]} did not work")
        return done.stdout.strip()

    def possible(self):
        """Only a clone with an origin can be updated."""
        try:
            return bool(self.git_program) and (self.folder / ".git").exists() and bool(self.git("remote", "get-url", "origin"))
        except (OSError, subprocess.SubprocessError):
            return False

    def packed(self):
        """Did this copy come as a zip? Then the installer left a list of its files beside it."""
        return (self.folder.parent / "files.json").exists() and not (self.folder / ".git").exists()

    def _within(self, old, new):
        """Is everything of old also in new?"""
        try:
            self.git("merge-base", "--is-ancestor", old, new)
            return True
        except OSError:
            return False

    def _new(self):
        """The newest version if it can simply follow this one, or "". """
        here, there = self.git("rev-parse", "HEAD"), self.git("rev-parse", "--verify", f"refs/remotes/origin/{BRANCH}")
        return there if here != there and self._within(here, there) else ""

    def _waiting(self):
        """An earlier new version that was tried out and is not in place yet. It stays good while a newer one is fetched, and when that one turns out to be broken."""
        good = self._saved().get("good")
        if not good:
            return False
        if self.packed():
            return number(good) > number(config.VERSION) and (self._next / "app" / "main.py").exists()
        return good != self.git("rev-parse", "HEAD") and self._within(good, f"refs/remotes/origin/{BRANCH}") and self._within("HEAD", good) and not self._own_changes()

    def _skipped(self):
        return {"state": "ready"} if self._waiting() else {"state": "broken", "problem": "The newest version did not start here, so it was skipped. Yours goes on working."}

    def _own_changes(self):
        return bool(self.git("status", "--porcelain", "--untracked-files=no"))

    # ------------------------------------------------------------ what is remembered between two starts
    def _saved(self):
        try:
            return json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, **data):
        files.keep(self.file, json.dumps({**self._saved(), **data}))

    # ------------------------------------------------------------ looking
    def view(self):
        version = ""
        if self.possible():
            try:
                version = self.git("log", "-1", "--format=%cd, %h", "--date=format:%d %B %Y")
            except (OSError, subprocess.SubprocessError):
                pass
        return {**self.state, "version": version, "number": config.VERSION, "possible": bool(version) or self.packed()}

    def _show(self, **data):
        self.state = {**self.state, **data}
        self.tell({"type": "update", **self.state})

    def _looking(self):
        """A version that is ready stays on show meanwhile."""
        if self.state["state"] != "ready":
            self._show(state="looking", problem="")

    def check(self):
        """Looks for a new version, and tries it out. Answers the state: current, ready, broken, changed or failed."""
        if not self.lock.acquire(blocking=False):
            return self.state["state"]
        try:
            if self.packed():
                return self._look_at_releases()
            if not self.possible():
                self._show(state="off")
                return "off"
            self._looking()
            self.git("fetch", "--quiet", "origin", f"+refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}", seconds=120)
            new = self._new()
            news = self.git("log", "--format=%s", "-12", f"HEAD..{new}").splitlines() if new else []
            if not new:
                result = {"state": "current"}
            elif self._own_changes():
                result = {"state": "changed", "problem": "There is a new version, but files of the app were changed on this computer. Commit or undo those first."}
            elif self._saved().get("good") == new:
                result = {"state": "ready"}
            elif self._saved().get("bad") == new:
                result = self._skipped()
            else:
                self._show(state="trying")
                problem = self._try(new)
                self._save(**({"bad": new, "why": problem} if problem else {"good": new}))
                result = self._skipped() if problem else {"state": "ready"}
            self._show(**{"problem": "", **result, "news": news, "checked": time.time()})
        except subprocess.TimeoutExpired:
            self._show(state="failed", problem="The server took too long to answer.")
        except (OSError, http.client.HTTPException, zipfile.BadZipFile, AttributeError, KeyError) as error:      # broken off in the middle, or not what was asked for
            text = str(error)
            offline = "resolve host" in text or "urlopen error" in text or "Failed to connect" in text or "unable to access" in text
            self._show(state="failed", problem="No connection to the server." if offline else f"Looking for a new version did not work. {trust.plain(error)}")
        finally:
            self.lock.release()
        return self.state["state"]

    # ------------------------------------------------------------ a copy that came as a zip
    @staticmethod
    def _open(address):
        return urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue"}), timeout=40)

    def _look_at_releases(self):
        self._looking()
        try:
            with self._open(RELEASE) as answer:
                release = trust.told(answer, most=3_000_000)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            self._show(state="none", news=[], checked=time.time())       # nothing is published there, or not for everybody
            return "none"
        new = ".".join(map(str, number(release.get("tag_name"))))
        file = next((a for a in release.get("assets", []) if a["name"] == f"Curlicue-{new}-update.zip"), None)
        news = [line[2:].replace("**", "") for line in (release.get("body") or "").splitlines() if line.startswith("- ")][:12]
        if number(new) <= number(config.VERSION) or not file:
            result, news = {"state": "current"}, []
        elif self._saved().get("bad") == new:
            result = self._skipped()
        elif self._saved().get("good") == new and (self._next / "app" / "main.py").exists():
            result = {"state": "ready"}
        else:
            self._show(state="trying")
            self._fetch(file)
            problem = self._starts(self._fresh / "app")
            if problem:
                self._save(bad=new, why=problem)
            else:
                self._save(good="")                              # for the moment in which the older one makes room
                shutil.rmtree(self._next, ignore_errors=True)
                self._fresh.replace(self._next)
                self._save(good=new)
            shutil.rmtree(self._fresh, ignore_errors=True)
            result = self._skipped() if problem else {"state": "ready"}
        self._show(**{"problem": "", **result, "news": news, "checked": time.time()})
        return result["state"]

    @property
    def _next(self):
        return self.folder.parent / "next"

    @property
    def _fresh(self):
        return self.folder.parent / "newer"

    def _fetch(self, file):
        """Downloads the new files, compares them with the sum that GitHub gives, and unpacks them beside the app."""
        shutil.rmtree(self._fresh, ignore_errors=True)
        with self._open(file["browser_download_url"]) as answer:
            data = answer.read(200_000_000)
        if file.get("digest") != f"sha256:{hashlib.sha256(data).hexdigest()}":
            raise OSError("the download is damaged or was changed, so it was thrown away")
        self._fresh.mkdir()
        packed = self._fresh / "new.zip"
        packed.write_bytes(data)
        with zipfile.ZipFile(packed) as z:
            z.extractall(self._fresh)                             # leaves out ".." and drive letters by itself
        packed.unlink()

    def _move_in(self):
        """Puts the files that were tried out in place of the old ones. If that is broken off, the next start does it again."""
        good = self._saved().get("good")
        if not good or not (self._next / "app" / "main.py").exists():
            return False
        from install import settle
        try:
            settle(self._next, self.folder.parent)
            self._save(good="")                                  # first this, so that it can never go round in circles
        except OSError:
            return False
        shutil.rmtree(self._next, ignore_errors=True)
        return True

    # ------------------------------------------------------------ trying out
    def _starts(self, folder):
        """Starts the version in that folder without a window. Answers what went wrong, or ""."""
        data = tempfile.mkdtemp(prefix="curlicue-")
        try:
            done = subprocess.run([sys.executable, "main.py", "--check"], cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                                  env={**os.environ, "CURLICUE_MACHINE": str(self.machine), "CURLICUE_DATA": data, "PYTHONDONTWRITEBYTECODE": "1"}, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
            return "" if done.returncode == 0 and "This version starts." in done.stdout else (done.stderr or done.stdout).strip()[-1500:] or "It ended without a word."
        except subprocess.TimeoutExpired:
            return "It did not start within 90 seconds."
        finally:
            shutil.rmtree(data, ignore_errors=True)

    def _try(self, commit):
        """Unpacks that version beside the app and tries it out. Answers what went wrong, or ""."""
        self._clear()
        try:
            self.git("worktree", "add", "--detach", "--force", str(self.trial), commit, seconds=120)
            return self._starts(self.trial)
        finally:
            self._clear()

    def _clear(self):
        if self.trial.exists():
            try:
                self.git("worktree", "remove", "--force", str(self.trial))
            except (OSError, subprocess.SubprocessError):
                shutil.rmtree(self.trial, ignore_errors=True)
        try:
            self.git("worktree", "prune")
        except (OSError, subprocess.SubprocessError):
            pass

    # ------------------------------------------------------------ installing
    def install(self):
        """Puts a version in place that was tried out before. Takes no connection. True if the files changed: then the app must start again."""
        if self.packed():
            return self._move_in()
        good = self._saved().get("good")
        if not good or not self.possible():
            return False
        try:
            if not self._waiting():
                return False
            self.git("merge", "--ff-only", "--quiet", good, seconds=60)
            return True
        except (OSError, subprocess.SubprocessError):
            return False

    def watch(self, wanted=lambda: True, pause=5):
        """Looks now and then, in the background. The clock decides and not a long sleep, so a laptop that was shut looks soon after it wakes up."""
        def run():
            looked = 0
            while not self.closing:
                wait = AGAIN if self.state["state"] == "failed" else EVERY
                if self.hurry.is_set() or not 0 <= time.time() - looked < wait:
                    self.hurry.clear()
                    try:
                        if wanted():
                            self.check()
                    except Exception as error:                   # a strange answer must not end the looking for good
                        self._show(state="failed", problem=f"Looking for a new version did not work. {trust.plain(error)}")
                    looked = time.time()
                self.hurry.wait(pause)
        threading.Thread(target=run, daemon=True).start()

    def soon(self):
        """The window was opened again: look now, unless that was just done."""
        if time.time() - self.state["checked"] > AGAIN:
            self.hurry.set()
