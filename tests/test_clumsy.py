"""What nobody expected still gets an answer, in words for everybody."""
import http.client
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import files
from harness.local_site import LocalHandler
from harness.models import LowMemory, ModelError, ModelManager, NeedsUser
from harness.store import Store


class EveryFaultIsAnswered(unittest.TestCase):
    def test_in_plain_words(self):
        """FOUND by throwing nonsense at every action: a database on a full drive ended the connection, and the window heard nothing."""
        for error, words in ((sqlite3.OperationalError("database or disk is full"), "drive is full"), (sqlite3.OperationalError("database is locked"), "holding on"),
                             (sqlite3.ProgrammingError("type 'dict' is not supported"), "Something in Curlicue broke"), (MemoryError(), "run out of memory"),
                             (AttributeError("'int' object has no attribute 'strip'"), "Something in Curlicue broke"), (OSError(28, "No space left on device"), "drive is full"),
                             (TypeError("x"), "not understood")):
            page, said = mock.Mock(path="/api/add-step"), []
            page._send = lambda code, body: said.append((code, body))

            def work(error=error):
                raise error
            LocalHandler._answer(page, work)
            self.assertEqual(len(said), 1)
            self.assertIn(words, said[0][1]["error"])
            self.assertTrue(said[0][1]["slip"])
            page._slip.assert_called_once()


class AllOrNothing(unittest.TestCase):
    def test_an_end_in_the_middle_leaves_the_old_file(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "list.json"
            files.keep(file, "old")

            def half(self, text, *_):
                self.write_bytes(text.encode()[:2])
                raise OSError(28, "No space left on device")
            with mock.patch.object(Path, "write_text", half), self.assertRaises(OSError):
                files.keep(file, "a new one")
            self.assertEqual((file.read_text("utf-8"), [p.name for p in Path(folder).iterdir()]), ("old", ["list.json"]))
            files.keep(file, "a new one")
            self.assertEqual(file.read_text("utf-8"), "a new one")


class TheHotelAnswers(unittest.TestCase):
    """FOUND by pretending to be in a hotel, where its sign-in page comes in place of every answer: the user read "Expecting value: line 1 column 1"."""
    PAGE = b"<html><title>Welcome</title>Sign in</html>"

    def test_it_is_said_what_to_do(self):
        from harness import trust
        for data in (self.PAGE, b"", b"null", b"[1]", b'{"cut'):
            with self.assertRaises(OSError) as told:
                trust.told(io.BytesIO(data))
            self.assertIn("sign in there", trust.plain(told.exception))
        self.assertEqual((trust.told(b'{"a": 1}'), trust.told(b"[1]", list)), ({"a": 1}, [1]))
        broken = mock.Mock()
        broken.read.side_effect = http.client.IncompleteRead(b"x", 9)
        with self.assertRaises(ConnectionError):
            trust.told(broken)

    def answers(self, kind="text/html"):
        answer = io.BytesIO(self.PAGE)
        answer.url, answer.status, answer.headers = "https://huggingface.co/x", 200, {"Content-Type": kind}
        return answer

    def test_everywhere(self):
        from harness import maps, shop, updater, vault
        from harness.files import CommandError
        with tempfile.TemporaryDirectory() as folder, mock.patch("urllib.request.urlopen", lambda *a, **k: self.answers()), mock.patch.object(maps, "_folder", lambda: Path(folder) / "maps"):
            with self.assertRaises(shop.Lost):
                shop.Shop._ask(mock.Mock(_open=lambda *a, **k: self.answers()), "models")
            with self.assertRaises(CommandError):
                maps.piece(maps.SOURCES[0] + "planet")
            self.assertFalse((Path(folder) / "maps").exists(), "a sign-in page is not kept as a piece of a map")
            new = updater.Updater(folder=Path(folder) / "app", data=folder, tell=lambda m: None, machine=Path(folder) / "m")
            with mock.patch.object(new, "packed", lambda: True):
                self.assertEqual(new.check(), "failed")
            self.assertIn("sign in there", new.state["problem"])
            with self.assertRaises(vault.Unreachable):
                vault._said(self.PAGE)


class WindowsWillNotStartIt(unittest.TestCase):
    def test_it_is_said_in_plain_words(self):
        """FOUND by letting the memory jump up and down: "[WinError 1455] The paging file is too small for this operation to complete"."""
        for code, kind, words in ((1455, LowMemory, "Close other apps"), (8, LowMemory, "Close other apps"), (2, NeedsUser, "virus scanner"), (225, NeedsUser, "virus scanner"),
                                  (5, NeedsUser, "did not let"), (193, ModelError, "could not be started")):
            models, job = ModelManager(), mock.Mock()
            job.popen.side_effect = OSError(0, "x", None, code)
            with self.assertRaises(kind) as told:
                models._start(job, ["C:/apps/llama-server.exe"], "Big", 4000)
            self.assertIn(words, str(told.exception))
            self.assertNotIn("WinError", str(told.exception))
            job.close.assert_called_once()
            self.assertIsNone(models.process)

    def test_a_picture_is_called_a_picture(self):
        """FOUND: "Memory ran out while making a some-model 1024x1024x0", because a name was used twice."""
        import inspect
        code = inspect.getsource(ModelManager)
        self.assertEqual(code.count('what = f"{kind.key}'), 0)
        self.assertEqual(code.count("note_finishing(size"), 1)



class APowerCut(unittest.TestCase):
    """The file with settings and jobs is damaged. FOUND by reading: Curlicue then never opened again."""

    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.file = Path(box.name) / "harness.db"
        store = Store(self.file)
        store.set_settings({"simple": True})
        for number in range(300):
            store._run("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?)", str(number), "t" * 200, "", "", "done", 1, 1, "{}")
        store.close()

    def test_it_opens_again_and_keeps_the_old_file(self):
        good = self.file.read_bytes()
        middle = bytearray(good)
        middle[9 * 4096:10 * 4096] = b"\xa7" * 4096
        for data, kept in ((b"\0" * len(good), 0), (good[:len(good) // 2], 0), (bytes(middle), 1)):
            self.file.write_bytes(data)
            store = Store(self.file)
            self.assertEqual(store.damaged.read_bytes()[:100], data[:100])
            self.assertEqual(store.saved_settings(), {"simple": True} if kept else {})
            self.assertGreaterEqual(len(store._run("SELECT * FROM jobs")), kept)
            store.set_settings({"simple": False})
            store.close()
            store.damaged.unlink()

    def test_a_good_or_a_locked_file_is_left_alone(self):
        store = Store(self.file)
        self.assertIsNone(store.damaged)
        store.close()
        for words in ("database is locked", "database or disk is full"):
            with mock.patch.object(Store, "_open", side_effect=sqlite3.OperationalError(words)), self.assertRaises(sqlite3.OperationalError):
                Store(self.file)
        self.assertEqual([f.name for f in self.file.parent.glob("*damaged*")], [])


if __name__ == "__main__":
    unittest.main()
