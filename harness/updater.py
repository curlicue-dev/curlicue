"""New versions of the app, from the branch `stable` of the repository that this folder was cloned from.

A new version is first unpacked beside the app and started there, without a window. Only a version that really opens is
installed, so a broken one never replaces the one that works. Files with changes of your own are never touched.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import config
from harness.sandbox import NO_WINDOW

BRANCH = "stable"
EVERY = 4 * 3600                     # seconds between two looks
QUIET = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}      # never a sign-in window out of nowhere


class Updater:
    def __init__(self, folder=config.PROJECT_DIR, data=config.DATA_DIR, tell=lambda message: None, machine=config.MACHINE_FILE):
        self.folder, self.tell, self.machine = Path(folder), tell, Path(machine)
        self.file, self.trial = Path(data) / "update.json", Path(data) / "update-trial"
        self.git_program = str(config.GIT) if config.GIT.exists() else shutil.which("git")
        self.lock, self.state = threading.Lock(), {"state": "idle", "problem": "", "news": [], "checked": 0}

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

    def _own_changes(self):
        return bool(self.git("status", "--porcelain", "--untracked-files=no"))

    # ------------------------------------------------------------ what is remembered between two starts
    def _saved(self):
        try:
            return json.loads(self.file.read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, **data):
        self.file.write_text(json.dumps({**self._saved(), **data}), "utf-8")

    # ------------------------------------------------------------ looking
    def view(self):
        version = ""
        if self.possible():
            try:
                version = self.git("log", "-1", "--format=%cd, %h", "--date=format:%d %B %Y")
            except (OSError, subprocess.SubprocessError):
                pass
        return {**self.state, "version": version, "number": config.VERSION, "possible": bool(version)}

    def _show(self, **data):
        self.state = {**self.state, **data}
        self.tell({"type": "update", **self.state})

    def check(self):
        """Looks for a new version, and tries it out. Answers the state: current, ready, broken, changed or failed."""
        if not self.lock.acquire(blocking=False):
            return self.state["state"]
        try:
            if not self.possible():
                self._show(state="off")
                return "off"
            self._show(state="looking", problem="")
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
                result = {"state": "broken", "problem": "The newest version did not start here, so it was skipped. Yours goes on working."}
            else:
                self._show(state="trying")
                problem = self._try(new)
                self._save(**({"bad": new, "why": problem} if problem else {"good": new}))
                result = {"state": "broken", "problem": "The newest version did not start here, so it was skipped. Yours goes on working."} if problem else {"state": "ready"}
            self._show(**{"problem": "", **result, "news": news, "checked": time.time()})
        except subprocess.TimeoutExpired:
            self._show(state="failed", problem="The server took too long to answer.")
        except OSError as error:
            text = str(error)
            offline = "resolve host" in text or "Failed to connect" in text or "unable to access" in text
            self._show(state="failed", problem="No connection to the server." if offline else f"Looking for a new version did not work: {text}")
        finally:
            self.lock.release()
        return self.state["state"]

    def _try(self, commit):
        """Unpacks that version beside the app and starts it without a window. Answers what went wrong, or ""."""
        self._clear()
        data = tempfile.mkdtemp(prefix="curlicue-")
        try:
            self.git("worktree", "add", "--detach", "--force", str(self.trial), commit, seconds=120)
            done = subprocess.run([sys.executable, "main.py", "--check"], cwd=self.trial, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
                                  env={**os.environ, "CURLICUE_MACHINE": str(self.machine), "CURLICUE_DATA": data}, stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)
            return "" if done.returncode == 0 and "This version starts." in done.stdout else (done.stderr or done.stdout).strip()[-1500:] or "It ended without a word."
        except subprocess.TimeoutExpired:
            return "It did not start within 90 seconds."
        finally:
            self._clear()
            shutil.rmtree(data, ignore_errors=True)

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
        good = self._saved().get("good")
        if not good or not self.possible():
            return False
        try:
            if self.git("rev-parse", "HEAD") == good or self._new() != good or self._own_changes():
                return False
            self.git("merge", "--ff-only", "--quiet", good, seconds=60)
            return True
        except (OSError, subprocess.SubprocessError):
            return False

    def watch(self, wanted=lambda: True):
        """Looks now and then, in the background."""
        def run():
            while True:
                if wanted():
                    self.check()
                time.sleep(EVERY)
        threading.Thread(target=run, daemon=True).start()
