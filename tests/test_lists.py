"""Our small lists: what is there stays, whatever happens to the file."""
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import connectors, lend, phone, saved_prompts, tasks, topics
from harness.files import CommandError, keep
from harness.store import Store

HOURLY = {"kind": "every", "minutes": 60}


def held():
    """Another program has the file, for longer than anybody waits."""
    return mock.patch("pathlib.Path.read_text", side_effect=PermissionError(13, "in use"))


class Lists(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.folder = Path(box.name)
        quick = mock.patch("harness.files.time.sleep")
        quick.start()
        self.addCleanup(quick.stop)

    def saved(self, name):
        return json.loads((self.folder / name).read_text("utf-8"))

    def small(self):
        return (("topics.json", topics.Topics(self.folder / "topics.json"), lambda o, name: o.save(name)),
                ("prompts.json", saved_prompts.Prompts(self.folder / "prompts.json"), lambda o, name: o.save(name, "text")))

    def test_a_held_file_is_not_an_empty_one(self):
        """FOUND: a topic that was saved while another program had the file took the place of all the others."""
        for file, room, add in self.small():
            with self.subTest(file):
                for n in range(5):
                    add(room, f"T{n}")
                one = room.view()[0]["id"]
                with held():
                    self.assertEqual(room.view(), [])
                    self.assertRaisesRegex(CommandError, "nothing was changed", add, room, "new")
                    self.assertRaisesRegex(CommandError, "nothing was changed", room.drop, one)
                self.assertEqual(len(self.saved(file)), 5)
                add(room, "new")
                self.assertEqual(len(self.saved(file)), 6)

    def test_a_damaged_file_is_laid_aside(self):
        for file, room, add in self.small():
            for broken in ('[{"id": "a", "na', "\0" * 40, '{"no": "list"}'):
                with self.subTest(file=file, broken=broken):
                    (self.folder / file).write_text(broken, "utf-8")
                    add(room, "new")
                    self.assertEqual([r["name"] for r in self.saved(file)], ["new"])
                    self.assertEqual((self.folder / file).with_suffix(".damaged").read_text("utf-8"), broken)

    def test_a_list_that_was_held_at_the_start_is_never_written_over(self):
        room = tasks.Tasks(folder=self.folder, files=self.folder / "out")
        room.save({"prompt": "Water the plants", "when": HOURLY})
        links = connectors.Connectors(folder=self.folder)
        links.add("Notes", "https://example.com/mcp")
        door = phone.Phone.__new__(phone.Phone)
        door.file, door.unread, door.saved = self.folder / "phone.json", False, {"on": True, "key": "k" * 43, "awake": False, "phones": [], "sender": ""}
        door._keep()
        before = {n: (self.folder / n).read_bytes() for n in ("tasks.json", "connectors.json", "phone.json")}
        with held():
            late, links2 = tasks.Tasks(folder=self.folder, files=self.folder / "out"), connectors.Connectors(folder=self.folder)
            door.saved = door._read()
        for do in (lambda: late.save({"prompt": "new", "when": HOURLY}), lambda: links2.add("New", "https://example.org/mcp"), lambda: door._keep(on=True)):
            self.assertRaisesRegex(CommandError, "Nothing is lost", do)
        self.assertEqual({n: (self.folder / n).read_bytes() for n in before}, before)
        self.assertEqual((late.tasks, links2.rows), ([], []))

    def test_the_key_for_other_programs_survives_a_held_file(self):
        room = lend.Lend.__new__(lend.Lend)
        room.file = self.folder / "lend.json"
        room._keep(key="curlicue-abc", on=True)
        with held():
            self.assertRaises(CommandError, lambda: room._keep(on=False))
        self.assertEqual(self.saved("lend.json"), {"key": "curlicue-abc", "on": True})

    def test_what_a_full_drive_refused_is_not_half_there(self):
        room = tasks.Tasks(folder=self.folder, files=self.folder / "out")
        for name in ("a", "b"):
            room.save({"prompt": name, "when": HOURLY})
        links, first = connectors.Connectors(folder=self.folder), room.tasks[0]["id"]
        full = OSError(28, "No space left on device")
        with mock.patch.object(tasks, "keep_file", side_effect=full), mock.patch.object(connectors, "keep_file", side_effect=full):
            for do in (lambda: room.save({"prompt": "c", "when": HOURLY}), lambda: room.save({"id": first, "prompt": "z", "when": HOURLY}), lambda: room.switch(first, False),
                       lambda: room.delete(first), lambda: links.add("Notes", "https://example.com/mcp")):
                self.assertRaises(OSError, do)
        self.assertEqual(([(t["prompt"], t["on"]) for t in room.tasks], links.rows), ([("a", True), ("b", True)], []))
        self.assertEqual(self.saved("tasks.json")["tasks"], room.tasks)

    def test_the_text_is_on_the_drive_before_the_old_one_goes(self):
        """After a power cut a file must be the old one or the new one, and not one full of zeros."""
        file, done, sync, move = self.folder / "a.json", [], os.fsync, os.replace
        file.write_text("old", "utf-8")
        with mock.patch("harness.files.os.fsync", lambda number: (done.append("text"), sync(number))), mock.patch("harness.files.os.replace", lambda a, b: (done.append("name"), move(a, b))):
            keep(file, "one\ntwo")
        self.assertEqual((done, file.read_text("utf-8")), (["text", "name"], "one\ntwo"))
        with mock.patch("harness.files.os.fsync", side_effect=OSError(28, "No space left on device")):
            self.assertRaises(OSError, keep, file, "new")
        self.assertEqual((file.read_text("utf-8"), [f.name for f in self.folder.iterdir()]), ("one\ntwo", ["a.json"]))
        with mock.patch("harness.files.os.fsync", side_effect=OSError(22, "not on this drive")):
            keep(file, "new")
        self.assertEqual(file.read_text("utf-8"), "new")

    def test_a_refused_change_does_not_come_along_with_the_next(self):
        store = Store(self.folder / "h.db")
        self.addCleanup(store.close)
        pages = store.db.execute("PRAGMA page_count").fetchone()[0]
        store.db.execute(f"PRAGMA max_page_count={pages}")       # a full drive, for this file only
        with self.assertRaisesRegex(sqlite3.OperationalError, "full"):
            store.add_job("x" * 50000, self.folder)
        self.assertFalse(store.db.in_transaction)
        store.db.execute("PRAGMA max_page_count=1000000")
        store.set_settings({"theme": "light"})
        self.assertEqual((store.settings()["theme"], store.db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]), ("light", 0))


if __name__ == "__main__":
    unittest.main()
