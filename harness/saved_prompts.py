"""Prompts that the user saved. In Chat they come up when a message begins with "/"."""
import json
import secrets
import threading

from harness.files import CommandError

NAME, TEXT, MOST = 60, 8000, 200                                # letters of a name and of a text, and how many there can be


class Prompts:
    def __init__(self, file):
        self.file, self.lock = file, threading.Lock()

    def view(self):
        try:
            rows = json.loads(self.file.read_text("utf-8"))
            return [r for r in rows if isinstance(r, dict) and all(isinstance(r.get(k), str) for k in ("id", "name", "text"))]
        except (OSError, ValueError, TypeError):
            return []

    def _keep(self, rows):
        rows.sort(key=lambda r: r["name"].casefold())
        fresh = self.file.with_suffix(".new")
        self.file.parent.mkdir(parents=True, exist_ok=True)
        fresh.write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
        fresh.replace(self.file)
        return rows

    def save(self, name, text, which=""):
        """A new one, or a change to the one with this id."""
        name, text = " ".join(str(name).split()).lstrip("/"), str(text).strip()
        if not name or not text:
            raise CommandError("A prompt needs a name and a text.")
        if len(name) > NAME or len(text) > TEXT:
            raise CommandError(f"That is too long. A name has up to {NAME} letters, a prompt up to {TEXT:,}.")
        with self.lock:
            rows = self.view()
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
            return self._keep([r for r in self.view() if r["id"] != which])
