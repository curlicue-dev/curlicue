"""Everything the harness remembers, in one SQLite file.

Every action is saved as an event. The control centre, the timeline and crash recovery all read the same events.
"""
import contextlib
import json
import queue
import sqlite3
import threading
import time
import uuid
from pathlib import Path

import config

STEP_STATES = ("draft", "ready", "queued", "running", "testing", "passed", "failed", "skipped", "replanning")
UNFINISHED = ("draft", "ready", "queued", "running", "testing", "replanning")
SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, title TEXT, request TEXT, folder TEXT, state TEXT, created REAL, finished REAL, data TEXT);
CREATE TABLE IF NOT EXISTS steps(
  id TEXT PRIMARY KEY, job_id TEXT, parent TEXT, position REAL, state TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, step_id TEXT, time REAL, kind TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS steps_job ON steps(job_id);
CREATE INDEX IF NOT EXISTS events_job ON events(job_id, id);
"""


TABLES = ("settings", "jobs", "steps", "events")
DAMAGED = ("not a database", "malformed")                    # never for a file that is only locked, or a full drive


class Store:
    def __init__(self, path=None):
        self.folder = Path(path or config.DATABASE).parent       # a copy for a test has its own, so it never finds the user's sync
        self.damaged = None                                  # where a file is that could not be read any more
        file = Path(path or config.DATABASE)
        try:
            self.db = self._open(file)
        except sqlite3.DatabaseError as error:
            if not any(words in str(error) for words in DAMAGED):
                raise
            self.damaged = self._aside(file)
            self.db = self._open(file)
            self._rescue(self.damaged)
        self.lock = threading.RLock()
        self.listeners = set()
        self.on_broadcast = None                             # the control centre remembers a few of these

    @staticmethod
    def _open(file):
        db = sqlite3.connect(str(file), check_same_thread=False)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=NORMAL")
            db.executescript(SCHEMA)
            db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 1").fetchall()      # there can be very many of those, so only the last
            for table in TABLES[:3]:                         # a damaged file can open all the same, and fail later
                for found, in db.execute(f"PRAGMA quick_check({table})"):
                    if found != "ok":
                        raise sqlite3.DatabaseError(f"malformed: {found}")
        except sqlite3.Error:
            db.close()
            raise
        return db

    @staticmethod
    def _aside(file):
        """A power cut can damage the file, and then Curlicue never opened again. Nothing is deleted: it is kept beside the new one."""
        aside = file.with_name(f"{file.name}.damaged-{time.strftime('%Y%m%d-%H%M%S')}")
        file.replace(aside)
        for end in ("-wal", "-shm"):
            part = file.with_name(file.name + end)
            if part.exists():
                part.replace(aside.with_name(aside.name + end))
        return aside

    def _rescue(self, old):
        """Takes over what can still be read, row by row."""
        try:
            source = sqlite3.connect(str(old))
        except sqlite3.Error:
            return
        try:
            for table, way in ((table, way) for table in TABLES for way in ("", " ORDER BY rowid DESC")):      # from both ends up to the damage
                try:
                    for row in source.execute(f"SELECT * FROM {table}{way}"):
                        self.db.execute(f"INSERT OR IGNORE INTO {table} VALUES({','.join('?' * len(row))})", row)
                except sqlite3.Error:
                    continue
            self.db.commit()
        finally:
            source.close()

    def _run(self, sql, *values):
        with self.lock:
            try:
                cursor = self.db.execute(sql, values)
                rows = cursor.fetchall()
                self.db.commit()
            except sqlite3.Error:                                # what was refused must not come along with the next change
                with contextlib.suppress(sqlite3.Error):
                    self.db.rollback()
                raise
            return rows if rows else cursor.lastrowid if sql.startswith("INSERT") else rows

    def close(self):
        with self.lock:
            self.db.close()

    # ------------------------------------------------------------ live updates
    def listen(self):
        listener = queue.Queue(maxsize=5000)
        with self.lock:
            self.listeners.add(listener)
        return listener

    def forget(self, listener):
        with self.lock:
            self.listeners.discard(listener)

    def broadcast(self, message):
        """Sent to open windows but not saved: live text, gauges, state changes."""
        if self.on_broadcast:
            self.on_broadcast(message)
        with self.lock:
            for listener in list(self.listeners):
                try:
                    listener.put_nowait(message)
                except queue.Full:                           # a window that stopped reading
                    self.listeners.discard(listener)

    def event(self, job_id, kind, data=None, step_id=None):
        """Saved for good, and sent to open windows."""
        now = time.time()
        number = self._run("INSERT INTO events(job_id, step_id, time, kind, data) VALUES(?,?,?,?,?)",
                           job_id, step_id, now, kind, json.dumps(data or {}))
        self.broadcast({"type": "event", "id": number, "job": job_id, "step": step_id, "time": now, "kind": kind,
                        "data": data or {}})
        return number

    def events(self, job_id, after=0, limit=3000, before=None, step_id=None, kinds=None):
        sql, values = "SELECT * FROM events WHERE job_id=? AND id>?", [job_id, after]
        if before:
            sql, values = sql + " AND id<?", values + [before]
        if step_id:
            sql, values = sql + " AND step_id=?", values + [step_id]
        if kinds:
            sql, values = sql + f" AND kind IN ({','.join('?' * len(kinds))})", values + list(kinds)
        rows = self._run(sql + " ORDER BY id DESC LIMIT ?", *values, limit) or []
        return [{"type": "event", "id": r["id"], "job": r["job_id"], "step": r["step_id"], "time": r["time"],
                 "kind": r["kind"], "data": json.loads(r["data"])} for r in reversed(rows)]

    # ------------------------------------------------------------ jobs
    def add_job(self, request, folder, **data):
        job_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        self._run("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)", job_id, request.strip().split("\n")[0][:60], request,
                  str(folder), "understanding", time.time(), None, json.dumps(data))
        self.changed_job(job_id)
        return job_id

    @staticmethod
    def _job(row):
        return {**json.loads(row["data"]), "id": row["id"], "title": row["title"], "request": row["request"],
                "folder": row["folder"], "state": row["state"], "created": row["created"], "finished": row["finished"]}

    def job(self, job_id):
        rows = self._run("SELECT * FROM jobs WHERE id=?", job_id)
        return self._job(rows[0]) if rows else None

    def jobs(self, limit=100):
        return [self._job(r) for r in self._run("SELECT * FROM jobs ORDER BY created DESC LIMIT ?", limit) or []]

    def update_job(self, job_id, **changes):
        with self.lock:
            job = self.job(job_id)
            columns = {k: changes.pop(k) for k in ("title", "folder", "state", "finished") if k in changes}
            data = {k: v for k, v in {**job, **changes}.items()
                    if k not in ("id", "title", "request", "folder", "state", "created", "finished")}
            for name, value in columns.items():
                self._run(f"UPDATE jobs SET {name}=? WHERE id=?", value, job_id)
            self._run("UPDATE jobs SET data=? WHERE id=?", json.dumps(data), job_id)
            self.changed_job(job_id)

    def changed_job(self, job_id):
        self.broadcast({"type": "job", "job": self.job(job_id)})

    def delete_job(self, job_id):
        for table, column in (("events", "job_id"), ("steps", "job_id"), ("jobs", "id")):
            self._run(f"DELETE FROM {table} WHERE {column}=?", job_id)
        self.broadcast({"type": "job-deleted", "id": job_id})

    # ------------------------------------------------------------ steps
    def add_step(self, job_id, title, goal, parent=None, position=None, state="draft", step_id=None, **data):
        with self.lock:
            if position is None:
                position = max((s["position"] for s in self.steps(job_id)), default=0) + 1
            step_id = step_id or f"s{uuid.uuid4().hex[:7]}"
            data = {"title": title, "goal": goal, "files": [], "depends": [], "role": "code", "test": "none", "must": [],
                    "interface": "", "phase": "", "attempts": 0, "replans": 0, "summary": "", "notes": [], "skipped_over": 0, **data}
            self._run("INSERT INTO steps VALUES(?,?,?,?,?,?)", step_id, job_id, parent, position, state, json.dumps(data))
            self.broadcast({"type": "step", "step": self.step(step_id)})
            return step_id

    @staticmethod
    def _step(row):
        return {**json.loads(row["data"]), "id": row["id"], "job": row["job_id"], "parent": row["parent"],
                "position": row["position"], "state": row["state"]}

    def step(self, step_id):
        rows = self._run("SELECT * FROM steps WHERE id=?", step_id)
        return self._step(rows[0]) if rows else None

    def steps(self, job_id):
        return [self._step(r) for r in self._run("SELECT * FROM steps WHERE job_id=? ORDER BY position", job_id) or []]

    def update_step(self, step_id, **changes):
        with self.lock:
            step = self.step(step_id)
            if step is None:
                return None
            for name in ("parent", "position", "state"):
                if name in changes:
                    self._run(f"UPDATE steps SET {name}=? WHERE id=?", changes.pop(name), step_id)
            data = {k: v for k, v in {**step, **changes}.items() if k not in ("id", "job", "parent", "position", "state")}
            self._run("UPDATE steps SET data=? WHERE id=?", json.dumps(data), step_id)
            step = self.step(step_id)
            self.broadcast({"type": "step", "step": step})
            return step

    def delete_step(self, step_id):
        with self.lock:
            step = self.step(step_id)
            if step is None:
                return
            for other in self.steps(step["job"]):
                if other["parent"] == step_id:
                    self.delete_step(other["id"])
                elif step_id in other["depends"]:                # keep the order: inherit what this one waited for
                    depends = [d for d in other["depends"] if d != step_id]
                    self.update_step(other["id"], depends=depends + [d for d in step["depends"] if d not in depends])
            self._run("DELETE FROM steps WHERE id=?", step_id)
            self.broadcast({"type": "step-deleted", "id": step_id, "job": step["job"]})

    # ------------------------------------------------------------ settings
    def saved_settings(self):
        """Only what was ever set here, without the defaults."""
        return {r["key"]: json.loads(r["value"]) for r in self._run("SELECT * FROM settings") or []}

    def settings(self):
        return {**config.DEFAULT_SETTINGS, **self.saved_settings()}

    def set_settings(self, changes):
        for key, value in changes.items():
            if key in config.DEFAULT_SETTINGS:
                self._run("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                          key, json.dumps(value))
        self.broadcast({"type": "settings", "settings": self.settings()})
