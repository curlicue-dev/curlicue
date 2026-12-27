"""Saved jobs, events, snapshots and undo."""
import shutil
import tempfile
import unittest
from pathlib import Path

from harness.snapshots import Snapshots, SnapshotError
from harness.store import Store
from tests.helpers import SandboxTest


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.store = Store(self.folder / "t.db")

    def tearDown(self):
        self.store.close()
        shutil.rmtree(self.folder)

    def test_job_steps_events(self):
        listener = self.store.listen()
        job = self.store.add_job("make a game\nplease", "C:\\x", persistence="quick")
        self.store.update_job(job, state="planning", brief="b")
        saved = self.store.job(job)
        self.assertEqual((saved["title"], saved["state"], saved["brief"], saved["persistence"]), ("make a game", "planning", "b", "quick"))
        a = self.store.add_step(job, "A", "do a")
        b = self.store.add_step(job, "B", "do b", depends=[a])
        c = self.store.add_step(job, "C", "do c", depends=[b])
        self.store.update_step(b, state="passed", summary="done")
        self.assertEqual(self.store.step(b)["summary"], "done")
        self.store.delete_step(b)
        self.assertEqual(self.store.step(c)["depends"], [a])
        self.store.event(job, "note", {"x": 1}, a)
        self.assertEqual(self.store.events(job, step_id=a)[0]["data"], {"x": 1})
        self.assertGreater(listener.qsize(), 6)

    def test_settings(self):
        self.store.set_settings({"web": True, "nonsense": 1})
        self.assertTrue(self.store.settings()["web"])
        self.assertNotIn("nonsense", self.store.settings())


class SnapshotTests(SandboxTest):
    def test_undo_and_undo_the_undo(self):
        snaps = Snapshots(self.folder)
        try:
            (self.folder / "a.txt").write_text("one")
            first = snaps.save("first")
            self.assertEqual(snaps.save("again"), first)
            (self.folder / "a.txt").write_text("two")
            (self.folder / "sub").mkdir()
            (self.folder / "sub" / "néw file.txt").write_text("new")
            self.assertEqual(sorted(c["action"] for c in snaps.changes_to(first)), ["will be deleted", "will change back"])
            undo = snaps.restore(first)
            self.assertEqual((self.folder / "a.txt").read_text(), "one")
            self.assertFalse((self.folder / "sub").exists())
            snaps.restore(undo["before"])
            self.assertEqual((self.folder / "a.txt").read_text(), "two")
            self.assertEqual((self.folder / "sub" / "néw file.txt").read_text(), "new")
            self.assertFalse((self.folder / ".git").exists())
            with self.assertRaises(SnapshotError):
                snaps.restore("--help")
        finally:
            shutil.rmtree(snaps.data, onexc=lambda f, p, e: (Path(p).chmod(0o600), f(p)))

    def test_files_hidden_by_gitignore_can_be_undone(self):
        snaps = Snapshots(self.folder)
        try:
            for path, text in ((".gitignore", "secret.txt\ndata/\n"), ("secret.txt", "one"), ("data/a.csv", "1"), ("node_modules/x/i.js", "x"), ("old.txt", "caf\xe9")):
                (self.folder / path).parent.mkdir(parents=True, exist_ok=True)
                (self.folder / path).write_bytes(text.encode("cp1252"))
            first = snaps.save("first")
            (self.folder / "secret.txt").write_text("two")
            (self.folder / "data" / "a.csv").unlink()
            snaps.save("second")
            self.assertEqual({(c["path"], c["action"]) for c in snaps.between(first)}, {("secret.txt", "changed"), ("data/a.csv", "deleted")})
            self.assertEqual(snaps.file_at(first, "old.txt"), "café")
            snaps.restore(first)
            self.assertEqual(((self.folder / "secret.txt").read_text(), (self.folder / "data" / "a.csv").read_text()), ("one", "1"))
            self.assertTrue((self.folder / "node_modules" / "x" / "i.js").exists())
        finally:
            shutil.rmtree(snaps.data, onexc=lambda f, p, e: (Path(p).chmod(0o600), f(p)))


if __name__ == "__main__":
    unittest.main()
