"""A folder of documents that Chat can be asked about: what is read, what never is, and which passages come back."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                             # noqa: F401  (sets the import path)
import config
from harness import folders
from harness.files import CommandError
from harness.folders import Folders, Index

LEASE = "LEASE\n\nThe tenant is Anna Berg.\n\n" + "The stairs are cleaned every week.\n" * 60 + "\nThe rent is 950 euros and is due on the third of each month.\n" + "The garden is for everybody.\n" * 60


class TheFolder(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.home = Path(box.name).resolve()
        self.place = self.home / "Flat"
        (self.place / "old").mkdir(parents=True)
        (self.place / "node_modules").mkdir()
        for name, text in (("lease.txt", LEASE), ("old/boiler.md", "# Boiler\nThe boiler was repaired in May 2024 by Mr Novak for 310 euros."), ("node_modules/x.txt", "rent"), ("passwords.txt", "hunter2"), ("run.exe", "rent"),
                           (".hidden.txt", "rent"), ("empty.txt", "")):
            (self.place / name).write_text(text, "utf-8")
        (self.place / "bill.pdf").write_bytes(b"%PDF-1.4 x")
        self.said, self.shelf = [], None
        self.shelf = Folders(self.said.append, self.home / "kept")
        self.id = self.shelf.add(self.place)
        self.read()

    def read(self):
        end = time.monotonic() + 15
        while self.shelf.reading and time.monotonic() < end:
            time.sleep(0.02)
        self.assertFalse(self.shelf.reading)

    def test_what_is_read_and_what_is_not(self):
        row = self.shelf.load(self.id)
        self.assertEqual({n: f["state"] for n, f in row["files"].items()}, {"lease.txt": "read", "old/boiler.md": "read", "empty.txt": "unread", "bill.pdf": "pdf"})
        seen = self.shelf.view()[0]
        self.assertEqual((seen["files"], seen["pdfs"], [n for n, _ in seen["unread"]]), (2, 1, ["empty.txt"]))
        self.assertEqual(self.shelf.add(self.place), self.id, "the same folder twice is one")
        self.read()

    def test_the_passages_that_fit(self):
        _, index = self.shelf.ready(self.id)
        chosen, files = index.find([("When is the rent due?", 1)], 2500)
        self.assertEqual(files[0], "lease.txt")
        self.assertIn("due on the third", " ".join(p for _, _, p in chosen))
        chosen, files = index.find([("who mended the heating", 1), ("boiler repaired", 0.6)], 2500)
        self.assertEqual(files[0], "old/boiler.md")
        self.assertLessEqual(sum(len(p) for _, _, p in chosen), 2500)
        self.assertEqual(index.find([("zebra", 1)], 2500), ([], []))
        self.assertEqual(Index([]).find([("rent", 1)], 2500), ([], []))

    def test_extra_words_never_push_out_the_question(self):
        """FOUND with a real model: small files that hold several of its extra words took all the room, and the passage with the rent was not there."""
        small = [(f"note{n}.txt", "Miete Euro Monat Kosten payment amount price") for n in range(30)]
        index = Index([("lease.txt", LEASE), *small])
        chosen, _ = index.find([("How much is the rent and when is it due?", 1), ("Miete Euro Monat Kosten payment amount price", 0.4)], 1200)
        self.assertIn("due on the third", " ".join(p for _, _, p in chosen))

    def test_only_what_changed_is_read_again(self):
        (self.place / "old" / "boiler.md").unlink()
        (self.place / "new.txt").write_text("The cellar key hangs in the kitchen.", "utf-8")
        with mock.patch.object(folders.documents, "read", side_effect=folders.documents.read) as read:
            self.shelf.look(self.id)
            self.read()
        self.assertEqual([c.args[0] for c in read.call_args_list], ["new.txt"])
        _, index = self.shelf.ready(self.id)
        self.assertEqual(index.find([("cellar key", 1)], 2500)[1], ["new.txt"])
        self.assertEqual(index.find([("Novak", 1)], 2500)[1], [])
        self.assertEqual(len(list((self.home / "kept" / self.id / "texts").iterdir())), 2)

    def test_pdfs_are_read_by_the_window(self):
        one = self.shelf.next_pdf()
        self.assertEqual((one["id"], one["file"]), (self.id, "bill.pdf"))
        self.shelf.told(self.id, "bill.pdf", "[Page 1]\nElectricity, 88 euros")
        self.assertEqual(self.shelf.next_pdf(), {})
        self.assertEqual(self.shelf.ready(self.id)[1].find([("electricity", 1)], 2500)[1], ["bill.pdf"])
        self.shelf.look(self.id)
        self.read()
        self.assertEqual(self.shelf.next_pdf(), {}, "read once")
        self.shelf.told(self.id, "lease.txt", "something else")
        self.assertIn("due on the third", self.shelf._text(self.id, "lease.txt").read_text("utf-8"))

    def test_too_much_and_gone(self):
        for wrong in (Path(self.home.anchor), Path.home(), self.home / "nothing"):
            with self.assertRaises(CommandError):
                self.shelf.add(wrong)
        for wrong in ("../../x", "0" * 12, ""):
            with self.assertRaises(CommandError):
                self.shelf.load(wrong)
        self.shelf.drop(self.id)
        self.assertEqual((self.shelf.view(), (self.home / "kept" / self.id).exists(), (self.place / "lease.txt").exists()), ([], False, True))

    def test_it_is_gone_even_when_windows_holds_a_file(self):
        held = open(self.home / "kept" / self.id / "folder.json", "rb")      # no other program can delete it now
        threading.Timer(0.4, held.close).start()
        self.shelf.drop(self.id)
        self.assertEqual((self.shelf.view(), (self.home / "kept" / self.id).exists()), ([], False))

    def test_an_answer_from_the_folder(self):
        from harness.talk import TalkRoom
        room = TalkRoom()
        room.folders, room.folder = self.shelf, self.id
        room.entries = [{"who": "you", "text": "When is the rent due?"}, {"who": "model", "text": ""}]
        room.models.catalogue = {"m": mock.Mock(context=16384, mmproj=None)}
        asked = []
        room._ask_aside = lambda prompt, stop, **more: (asked.append(prompt), '{"about": "document", "words": ["rent", "payment"]}')[1]
        room._read(threading.Event(), "m")
        self.assertIn("due on the third", room.passages)
        self.assertIn("lease.txt", room.passages)
        self.assertEqual(room.entries[-1]["folder"]["files"][0], "lease.txt")
        room.folder, room.passages = "", ""
        room._read(threading.Event(), "m")
        self.assertEqual(room.passages, "", "nobody asked for the folder")

    def test_a_phone_never_reaches_a_folder(self):
        """It asks in a chat that has one. The answer comes without the folder, and the chat keeps it for the PC."""
        from harness.talk import TalkRoom
        with mock.patch.object(config, "TALKS_DIR", self.home / "talks"):
            room = TalkRoom()
            room.folders, room._begin = self.shelf, lambda *_: None
            choice = {"key": "m", "name": "M"}
            talk = {"id": "a" * 16, "title": "x", "created": 1, "updated": 1, "entries": [{"who": "you", "text": "rent?"}]}
            with mock.patch.dict(config.MODELS, {"m": mock.Mock()}), mock.patch("harness.talk.effort.chosen", lambda *_: False):
                room._answer(talk, choice, False, folder=self.id)
                self.assertEqual((room.folder, talk["folder"]), (self.id, self.id))
                room._answer(talk, choice, False)
                self.assertEqual((room.folder, talk["folder"]), ("", self.id))
                room._answer(talk, choice, False, folder="")
            self.assertEqual((room.folder, "folder" in talk), ("", False))


if __name__ == "__main__":
    unittest.main()
