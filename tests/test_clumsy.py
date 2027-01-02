"""What nobody expected still gets an answer, in words for everybody."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import files
from harness.local_site import LocalHandler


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


if __name__ == "__main__":
    unittest.main()
