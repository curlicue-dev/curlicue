"""What nobody expected still gets an answer, in words for everybody."""
import os
import http.client
import io
import sqlite3
import subprocess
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
            left = [Path(folder) / f"list.json.{ending}" for ending in ("0a1b2c.new", "mine.new")]
            for other in left:
                other.write_text("half a ch", "utf-8")
                os.utime(other, (1, 1))
            files.sweep(folder)                                  # only what keep() left
            self.assertEqual([other.exists() for other in left], [False, True])
            left[1].unlink()

            def half(path, *more, **options):
                """A file that takes two letters, and then the drive is full."""
                out = open(path, *more, **options)
                write = out.write

                def full(text):
                    write(text[:2])
                    out.flush()
                    raise OSError(28, "No space left on device")
                box = mock.MagicMock(wraps=out, write=full)
                box.__enter__.return_value, box.__exit__.side_effect = box, lambda *_: out.close()
                return box
            with mock.patch.object(files, "open", half, create=True), self.assertRaises(OSError):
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



class AModelEndsInTheMiddle(unittest.TestCase):
    def test_the_reason_is_said(self):
        """FOUND on a real computer: "stopped before it was done. WinError 10054", twice in a row."""
        models = ModelManager.__new__(ModelManager)
        models.process, models.key, model = mock.Mock(), "m", mock.Mock(needs_free_mb=5000)
        models.promise = models.least_promise = 1 << 30
        model.name = "Big One"
        with mock.patch.object(ModelManager, "_log_tail", return_value="tail"), mock.patch("harness.models.monitor.own_card", return_value=True):
            for said, kind, words in (("ggml_vulkan: ErrorOutOfDeviceMemory", LowMemory, "graphics card ran full"), ("bye", ModelError, "ended in the middle")):
                with mock.patch.object(ModelManager, "_said", return_value=said):
                    error = models._broke_off(model, ConnectionResetError(10054, "x"))
                self.assertIsInstance(error, kind)
                self.assertIn(words, str(error))
            models.process.wait.side_effect = subprocess.TimeoutExpired("x", 2)      # it still runs
            self.assertIn("stopped before it was done", str(models._broke_off(model, OSError("x"))))


class WindowsPromisesNoMore(unittest.TestCase):
    """FOUND on a real computer: 16 GB of RAM were free, and four models in a row ended with words about the graphics card. The page file was too small."""

    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.models = ModelManager.__new__(ModelManager)
        self.models.catalogue, self.models.process = {}, mock.Mock()
        for key, size, sees in (("big", 17, True), ("middle", 7, True), ("blind", 9, False)):
            file = Path(box.name) / key
            with open(file, "wb") as f:
                f.truncate(size * 2**20)
            self.models.catalogue[key] = mock.Mock(key=key, path=file, mmproj=file if sees else None)
            self.models.catalogue[key].name = key.capitalize()

    def why(self, promise, least, card=16000, key="big"):
        self.models.promise, self.models.least_promise, self.models.key = promise, least, key
        with mock.patch("harness.models.monitor.own_card", return_value=card), mock.patch.object(ModelManager, "_said", return_value="ErrorOutOfDeviceMemory"):
            return self.models._broke_off(self.models.catalogue[key], ConnectionResetError(10054, "x"))

    def test_it_is_told_apart_from_a_full_card(self):
        error = self.why(1020, 900)                              # the files here are tiny: 34 MB and the 1000 that come on top
        self.assertEqual((error.kind, error.needs), ("PROMISE", 0))
        self.assertIn("page file", str(error))
        self.assertEqual(self.why(9000, 5000).kind, "VRAM")
        self.assertEqual(self.why(9000, 200).kind, "PROMISE")    # it ran out on the way
        self.assertIn("used all of it", str(self.why(9000, 200)))                            # and no numbers that say it would have fitted
        self.assertNotEqual(self.why(1020, 900, card=0).kind, "PROMISE")

    def test_the_program_says_it_itself_and_goes_on_running(self):
        """FOUND in a report: "could not finish its answer. (got exception: bad allocation)"."""
        self.models.promise, self.models.least_promise = 30000, 2000
        model = self.models.catalogue["big"]
        with mock.patch.object(ModelManager, "unload") as gone, mock.patch("harness.models.monitor.own_card", return_value=16000), mock.patch("harness.models.monitor.promise_mb", return_value=9000):
            self.assertIsNone(self.models._ran_out(model, {"message": "something else"}))
            gone.assert_not_called()
            error = self.models._ran_out(model, {"code": 500, "message": "got exception: bad allocation"})
            gone.assert_called_once()
        self.assertEqual((error.kind, error.needs), ("PROMISE", 0))
        self.assertIn("2.0 GB", str(error))
        self.assertIn("bad allocation", error.detail)

    def test_it_keeps_less_when_little_is_left(self):
        model = self.models.catalogue["big"]
        model.engine, model.program = "", None
        with mock.patch("harness.workshop.knows", return_value=True) as knows:
            self.models.promise = 50000
            self.assertEqual(self.models._modest(model, []), [])
            self.models.promise = 8000
            self.assertEqual(self.models._modest(model, []), ["--ctx-checkpoints", "4"])
            self.assertEqual(self.models._modest(model, ["--ctx-checkpoints", "9"]), [])
            knows.return_value = False                           # an older program would not start with it
            self.assertEqual(self.models._modest(model, []), [])

    def test_a_model_that_fits_is_named(self):
        self.models.catalogue["big"].path.open("r+b").truncate(900 * 2**20)
        self.assertIn("Middle fits.", str(self.why(1900, 1800)))      # not the blind one: the big one sees

    def test_windows_says_how_much(self):
        from harness import monitor
        now = monitor.reading()
        with mock.patch.object(monitor, "_may_grow", return_value=0):
            self.assertLess(abs(monitor.promise_mb() - (now["commit_total"] - now["commit_used"])), 2000)
        self.assertGreaterEqual(monitor.promise_mb() + 2000, now["commit_total"] - now["commit_used"])

    def test_the_page_file_may_grow(self):
        """MEASURED on a real computer: set to 10,000 to 20,000 MB, 12,100 of them there, and 7.9 GB more could still come."""
        from harness.monitor import page_room
        big, full = (lambda place: (1_000_000, 200_000)), (lambda place: (1_000_000, 500))
        for rows, now, drive, more in ((["c:\\pagefile.sys 10000 20000"], 12100, big, 7900), (["c:\\pagefile.sys 10000 10000"], 10000, big, 0), ([], 0, big, 0),
                                       (["?:\\pagefile.sys"], 12100, big, 83900), (["C:\\pagefile.sys 0 0"], 12100, full, 500)):
            self.assertEqual(page_room(rows, 32000, now, drive), more, rows)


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
