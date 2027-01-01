"""Topics of Chat: chats that belong together, with instructions of their own and, if the user likes, a folder of documents. Which chat belongs where is written here and not in
the chat, so sync and the phone know nothing of it."""
import json
import secrets
import threading

from harness.files import CommandError

NAME, TEXT, MOST = 60, 8000, 100                                # letters of a name and of the instructions, and how many topics there can be


class Topics:
    def __init__(self, file):
        self.file, self.lock = file, threading.RLock()

    def view(self):
        try:
            rows = json.loads(self.file.read_text("utf-8"))
            return [r for r in rows if isinstance(r, dict) and all(isinstance(r.get(k), str) for k in ("id", "name", "text", "folder")) and isinstance(r.get("chats"), list)]
        except (OSError, ValueError, TypeError):
            return []

    def _keep(self, rows):
        rows.sort(key=lambda r: r["name"].casefold())
        fresh = self.file.with_suffix(".new")
        self.file.parent.mkdir(parents=True, exist_ok=True)
        fresh.write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
        fresh.replace(self.file)
        return rows

    def save(self, name, text="", folder="", which=""):
        """A new one, or a change to the one with this id. Answers its id."""
        name, text = " ".join(str(name).split()), str(text).strip()
        if not name:
            raise CommandError("Give the topic a name.")
        if len(name) > NAME or len(text) > TEXT:
            raise CommandError(f"That is too long. A name has up to {NAME} letters, the instructions up to {TEXT:,}.")
        with self.lock:
            rows = self.view()
            if any(r["name"].casefold() == name.casefold() and r["id"] != which for r in rows):
                raise CommandError(f"There is a topic called {name} already.")
            old = next((r for r in rows if r["id"] == which), None)
            if which and not old:
                raise CommandError("That topic is gone.")
            if not old:
                if len(rows) >= MOST:
                    raise CommandError(f"There are {MOST} topics already. Delete one first.")
                old = {"id": secrets.token_hex(6), "chats": []}
                rows.append(old)
            old.update(name=name, text=text, folder=str(folder)[:60])
            self._keep(rows)
            return old["id"]

    def drop(self, which):
        """The topic goes, its chats stay."""
        with self.lock:
            self._keep([r for r in self.view() if r["id"] != which])

    def put(self, chats, which):
        """These chats belong to this topic from now on, or to none with ""."""
        with self.lock:
            rows = self.view()
            if which and not any(r["id"] == which for r in rows):
                raise CommandError("That topic is gone.")
            for r in rows:
                r["chats"] = [c for c in r["chats"] if c not in chats] + (list(dict.fromkeys(map(str, chats))) if r["id"] == which else [])
            self._keep(rows)

    def of(self, chat):
        """The topic of a chat, or None."""
        return next((r for r in self.view() if chat in r["chats"]), None)

    def follow(self, old, new):
        """A chat that was made from another one belongs to the same topic."""
        if topic := self.of(old):
            self.put([new], topic["id"])
