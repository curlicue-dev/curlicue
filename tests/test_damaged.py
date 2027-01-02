"""Every small file that Curlicue keeps, broken in 13 ways. It must start all the same, and every page must answer.

FOUND so: a damaged list of the model finder or of the sync kept Curlicue from opening at all, and one damaged chat hid all others."""
import http.client
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import config
from harness import environments, files, workshop
from harness.engine import Engine
from harness.fake_model import FakeModels
from harness.server import ControlCentre
from harness.store import Store
from harness.talk import TalkRoom
from tests import test_talk

NAMES = """agreed.json claw-tests.json coder-tests.json connectors.json contexts.json device.json finder.json finishes.json folders/0123456789ab/folder.json gentle.txt lend.json loads.json
model-tests.json pack-sizes.json phone.json prompts.json shop-view.json speeds.json sync/agreed.json sync/deleted.json tasks.json topics.json update.json waiting-jobs.json
computer/0123456789ab.json coder/0123456789ab.json talks/0123456789ab.json talks/memory.txt talks/instructions.txt""".split()
DAMAGE = {"empty": b"", "zeros": b"\0" * 300, "half": b'{"a": {"b": [1, 2', "noise": bytes(range(128, 256)) * 3, "null": b"null", "number": b"5", "word": b'"x"', "list": b"[]",
          "list of null": b"[null, 3]", "object": b"{}", "odd object": b'{"id": null, "title": 5, "entries": 7, "x": [1], "made": "y", "changed": null, "updated": null}',
          "object of null": b'{"a": null, "0123456789ab": null, "model": 3}', "object of lists": b'{"a": [], "0123456789ab": [null], "model": {}}'}
PAGES = [p.replace("_", "-") for p in re.findall(r"def get_([a-z_]+)", (config.PROJECT_DIR / "harness" / "server.py").read_text("utf-8")) if p not in ("event", "file", "run", "undo_preview", "lend", "step")]


class Damaged(unittest.TestCase):
    def start(self, data):
        places = {"DATA_DIR": data, "TALKS_DIR": data / "talks"}
        for name, place in places.items():
            change = mock.patch.object(config, name, place)
            change.start()
            self.addCleanup(change.stop)
        for change in (mock.patch.object(workshop, "RESULTS", data / "model-tests.json"), mock.patch.object(environments, "SIZES_FILE", data / "pack-sizes.json")):
            change.start()
            self.addCleanup(change.stop)
        store = Store(data / "harness.db")
        self.addCleanup(store.close)
        models = FakeModels(lambda *_: None, delay=0)
        centre = ControlCentre(store, Engine(store, models, models), port=0)
        threading.Thread(target=centre.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(centre.server_close)
        self.addCleanup(centre.shutdown)
        centre.stopping = True
        return centre

    def test_it_opens_and_every_page_answers(self):
        for kind, data in DAMAGE.items():
            with self.subTest(kind), tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
                for name in NAMES:
                    (Path(folder) / name).parent.mkdir(parents=True, exist_ok=True)
                    (Path(folder) / name).write_bytes(data)
                centre = self.start(Path(folder))
                wrong = []
                line = http.client.HTTPConnection("127.0.0.1", centre.server_address[1], timeout=20)
                for page in PAGES:
                    line.request("GET", "/api/" + page, headers={"Host": centre.address, "Cookie": f"harness={centre.cookie}", "X-Token": centre.token})
                    body = line.getresponse().read()
                    if b'"slip": true' in body:
                        wrong.append((page, body[:200]))
                line.close()
                self.assertEqual(wrong, [])
                self.doCleanups()


class FullDrive(unittest.TestCase):
    setUp, reply, say = test_talk.Talking.setUp, test_talk.Talking.reply, test_talk.Talking.say

    def test_an_answer_is_kept_until_there_is_room(self):
        """FOUND: the drive was full when an answer was done. The window said "working" for ever, and the answer was lost."""
        self.room.AGAIN, real, full = 0.05, files.keep, threading.Event()

        def keep(file, text):
            if full.is_set():
                raise OSError(28, "No space left on device")
            return real(file, text)
        self.room.models.chat = lambda *a, **k: (self.reply(*a, **k), full.set())
        with mock.patch("harness.talk.keep_file", keep):
            name = self.say("Hello there")
            self.assertFalse(self.room.working)
            shown = self.room.view(name)["talk"]["entries"][-1]
            self.assertIn("the drive is full", shown["note"])
            self.room.open, self.room.entries = None, []         # another chat is opened meanwhile
            self.assertEqual(self.room.view(name)["talk"]["entries"][-1]["text"], "answer 1")
            full.clear()
            self.room.saver.join(5)
        self.assertEqual(self.room.unsaved, {})
        kept = TalkRoom().view(name)["talk"]["entries"][-1]
        self.assertEqual((kept["text"], kept.get("note")), ("answer 1", None))


    def test_the_line_goes_on(self):
        """FOUND by pressing everything at random: one waiting message that could not be saved stopped the line for good."""
        real, full, self.room.AGAIN = files.keep, threading.Event(), 0.05

        def keep(file, text):
            if full.is_set():
                raise OSError(28, "No space left on device")
            return real(file, text)
        with mock.patch("harness.talk.keep_file", keep):
            name = self.say("Hello there")
            full.set()
            with self.room.lock:
                item = {"id": name, "model": "big", "thinking": False, "images": [], "files": [], "notes": False, "search": False, "tools": ()}
                for number in "12":
                    self.room._line_up({**item, "key": number, "text": f"Question {number}"})
                runner = self.room.runner
            runner.join(10)
            self.assertEqual(self.room.queue, [])
            full.clear()
            self.room.saver.join(5)
        self.assertEqual([e["text"] for e in TalkRoom().view(name)["talk"]["entries"] if e["who"] == "you"], ["Hello there", "Question 1", "Question 2"])


    def test_a_fault_of_our_own_is_told(self):
        """FOUND by a made-up model that answers nonsense: the work ended, and nobody was told."""
        def odd(*_, **__):
            raise ValueError("odd answer")
        self.room.models.chat = odd
        entry = self.room.view(self.say("Hello there"))["talk"]["entries"][-1]
        self.assertIn("Something in Curlicue broke", entry["note"])
        self.assertIn("odd answer", entry["detail"])


class ReadJustNow(unittest.TestCase):
    def test_a_file_is_saved_while_somebody_reads_it(self):
        """FOUND: Windows does not replace a file that is open, and 14 places gave up at once. Chats were one of them."""
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "chat.json"
            file.write_text("old", "utf-8")
            reader = file.open("rb")
            threading.Timer(0.15, reader.close).start()
            files.keep(file, "new")
            self.assertEqual(file.read_text("utf-8"), "new")

    def test_a_file_that_is_saved_just_now_never_counts_as_empty(self):
        """MEASURED: of files saved without a break, some reads were refused, and a folder was gone from the list for a moment."""
        usual, tries = Path.read_text, []

        def refused(path, *more):
            tries.append(path)
            if len(tries) < 3:
                raise PermissionError(13, "Access is denied")
            return usual(path, *more)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "linked.json"
            file.write_text('{"models": {"m": {}}}', "utf-8")
            for read in (lambda: files.kept(file, {}), lambda: files.read(file), config.linked):
                tries.clear()
                with mock.patch.object(Path, "read_text", refused), mock.patch.object(config, "LINKED_FILE", file):
                    self.assertEqual(read(), {"models": {"m": {}}})

    def test_nobody_reads_our_files_without_patience(self):
        for file in (config.PROJECT_DIR / "harness").glob("*.py"):
            self.assertNotRegex(file.read_text("utf-8"), r"json\.loads\(self\.[^\n]*read_text", file.name)

    def test_nobody_saves_in_an_own_way(self):
        for file in (config.PROJECT_DIR / "harness").glob("*.py"):
            self.assertNotRegex(file.read_text("utf-8"), r"with_suffix\(\"\.(new|saving)\"\)\n[^\n]*write_text", file.name)


if __name__ == "__main__":
    unittest.main()
