"""Prompts that the user saved. In Chat they come up when a message begins with "/"."""
import json
import secrets
import threading

from harness.files import CommandError, keep as keep_file, own

NAME, TEXT, MOST = 60, 8000, 200                                # letters of a name and of a text, and how many there can be


class Prompts:
    def __init__(self, file):
        self.file, self.lock = file, threading.Lock()

    def view(self):
        """For reading. Before a change it is _rows."""
        try:
            return self._rows()
        except CommandError:                                     # another program has it just now
            return []

    def _rows(self):
        return [r for r in own(self.file, []) if isinstance(r, dict) and all(isinstance(r.get(k), str) for k in ("id", "name", "text"))]

    def _keep(self, rows):
        rows.sort(key=lambda r: r["name"].casefold())
        self.file.parent.mkdir(parents=True, exist_ok=True)
        keep_file(self.file, json.dumps(rows, indent=1, ensure_ascii=False))
        return rows

    def save(self, name, text, which=""):
        """A new one, or a change to the one with this id."""
        name, text = " ".join(str(name).split()).lstrip("/"), str(text).strip()
        if not name or not text:
            raise CommandError("A prompt needs a name and a text.")
        if len(name) > NAME or len(text) > TEXT:
            raise CommandError(f"That is too long. A name has up to {NAME} letters, a prompt up to {TEXT:,}.")
        with self.lock:
            rows = self._rows()
            if any(r["name"].casefold() == name.casefold() and r["id"] != which for r in rows):
                raise CommandError(f"There is a prompt called {name} already.")
            old = next((r for r in rows if r["id"] == which), None)
            if which and not old:
                raise CommandError("That prompt is gone.")
            if old:
                old.update(name=name, text=text)
            elif len(rows) >= MOST:
                raise CommandError(f"There are {MOST} prompts already. Delete one first.")
            else:
                rows.append({"id": secrets.token_hex(6), "name": name, "text": text})
            return self._keep(rows)

    def drop(self, which):
        with self.lock:
            return self._keep([r for r in self._rows() if r["id"] != which])
