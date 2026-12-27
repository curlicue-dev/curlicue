"""Save points and undo, using git with its data kept OUTSIDE the project folder.

If the data were inside, the AI could edit git's config or hooks, and git would then run them outside the sandbox.
"""
import hashlib
import os
import subprocess
from pathlib import Path

import config
from harness.files import MAX_SAVED_BYTES, SKIP_FOLDERS, Workspace, decode
from harness.sandbox import NO_WINDOW

IGNORED = "node_modules/\n.venv/\nvenv/\n__pycache__/\n*.pyc\n.git/\n*.saving\ntarget/\nobj/\n"
MAX_IGNORED = 2000                                              # files that the project's own .gitignore leaves out, but undo must know


class SnapshotError(Exception):
    pass


class Snapshots:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.data = config.SNAPSHOTS_DIR / (hashlib.sha256(str(self.folder).lower().encode()).hexdigest()[:16] + ".git")
        if not (self.data / "HEAD").exists():
            self.data.mkdir(parents=True, exist_ok=True)
            self._git("init", "--quiet")
            (self.data / "info").mkdir(exist_ok=True)
            (self.data / "info" / "exclude").write_text(IGNORED, "utf-8")
            (self.data / "folder.txt").write_text(str(self.folder), "utf-8")

    def _git(self, *args, raw=False, env=None):
        environment = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        environment.update(GIT_DIR=str(self.data), GIT_WORK_TREE=str(self.folder), GIT_CONFIG_GLOBAL=os.devnull,
                           GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", **(env or {}))
        done = subprocess.run(
            [str(config.GIT), "-c", "core.hooksPath=NUL", "-c", "core.fsmonitor=false", "-c", "core.autocrlf=false",
             "-c", "core.safecrlf=false", "-c", "core.quotepath=false", "-c", "core.longpaths=true",
             "-c", "user.name=offline-agent", "-c", "user.email=offline-agent@localhost", "-c", "gc.auto=0", *args],
            cwd=self.folder, env=environment, capture_output=True, creationflags=NO_WINDOW)
        if done.returncode:
            raise SnapshotError(f"Snapshot failed: {done.stderr.decode('utf-8', 'replace').strip()[:300]}")
        return done.stdout if raw else done.stdout.decode("utf-8", "replace")

    def _too_big(self):
        return [f.relative_to(self.folder).as_posix() for f in Workspace(self.folder).walk()
                if f.stat().st_size > MAX_SAVED_BYTES]

    def _add(self):
        """Stages everything, also what the project's own .gitignore hides, because the AI could change that too."""
        big = self._too_big()
        self._git("add", "--all", "--", ".", *[f":(exclude,literal){name}" for name in big])
        if not any(True for _ in self.folder.rglob(".gitignore")):
            return
        hidden = self._git("ls-files", "--others", "--ignored", "--exclude-per-directory=.gitignore", "-z").split("\0")
        hidden = [n for n in hidden if n and n not in big and not n.endswith((".pyc", ".saving"))
                  and not any(part.lower() in SKIP_FOLDERS for part in n.split("/")[:-1])]
        for start in range(0, min(len(hidden), MAX_IGNORED), 100):
            self._git("add", "--force", "--", *[f":(literal){n}" for n in hidden[start:start + 100]])

    def save(self, label):
        """Saves the folder as it is now. Returns the snapshot's id (the same id if nothing changed)."""
        self._add()
        head = self.latest()
        if head and not self._git("diff", "--cached", "--name-only", head).strip():
            return head
        self._git("commit", "--quiet", "--allow-empty", "--no-verify", "-m", label[:200])
        return self._git("rev-parse", "HEAD").strip()

    def latest(self):
        try:
            return self._git("rev-parse", "--verify", "--quiet", "HEAD").strip() or None
        except SnapshotError:
            return None

    def list(self, limit=200):
        if not self.latest():
            return []
        rows = self._git("log", f"-{limit}", "--format=%H%x1f%ct%x1f%s").splitlines()
        return [dict(zip(("id", "time", "label"), (p[0], int(p[1]), p[2]))) for p in (r.split("\x1f") for r in rows)]

    @staticmethod
    def _check_id(snapshot):
        if not (isinstance(snapshot, str) and len(snapshot) == 40 and all(c in "0123456789abcdef" for c in snapshot)):
            raise SnapshotError("That is not a snapshot.")
        return snapshot

    def changes_to(self, snapshot):
        """What restoring this snapshot would change: [{"path", "action"}]."""
        self._check_id(snapshot)
        self._add()
        rows = self._git("diff", "--cached", "--no-renames", "--name-status", "-z", snapshot).split("\0")
        words = {"A": "will be deleted", "D": "will come back", "M": "will change back", "T": "will change back"}
        return [{"path": path, "action": words.get(kind[:1], "will change back")} for kind, path in zip(rows[::2], rows[1::2])]

    def file_at(self, snapshot, path):
        self._check_id(snapshot)
        try:
            data = self._git("show", f"{snapshot}:{path}", raw=True)
        except SnapshotError:
            return None
        return None if b"\0" in data[:4096] else decode(data)[0].replace("\r\n", "\n")

    def bytes_at(self, snapshot, path):
        self._check_id(snapshot)
        try:
            return self._git("show", f"{snapshot}:{path}", raw=True)
        except SnapshotError:
            return None

    def between(self, old, new="HEAD"):
        """What changed: [{"path", "action", "added", "removed"}]."""
        old = self._check_id(old)
        kinds = self._git("diff", "--no-renames", "--name-status", "-z", old, new).split("\0")
        kinds = dict(zip(kinds[1::2], kinds[::2]))
        rows = []
        for row in self._git("diff", "--no-renames", "--numstat", "-z", old, new).split("\0"):
            if row.count("\t") >= 2:
                added, removed, path = row.split("\t", 2)
                rows.append({"path": path, "action": {"A": "added", "D": "deleted"}.get(kinds.get(path, "M")[:1], "changed"),
                             "added": int(added) if added.isdigit() else 0, "removed": int(removed) if removed.isdigit() else 0})
        return rows

    def restore(self, snapshot):
        """Puts the folder back. Always saves the current state first, so an undo can itself be undone."""
        changes = self.changes_to(snapshot)
        before = self.save("Before undo")
        space = Workspace(self.folder, locked=())
        targets = [(c, space.resolve(c["path"], write=True)) for c in changes]      # checks every path first
        for change, file in targets:
            if change["action"] == "will be deleted":
                file.unlink(missing_ok=True)
                parent = file.parent
                while parent != self.folder and not any(parent.iterdir()):
                    parent.rmdir()
                    parent = parent.parent
            else:
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(self._git("show", f"{snapshot}:{change['path']}", raw=True))
        self.save(f"Undo to {snapshot[:7]}")
        return {"before": before, "changes": changes}
