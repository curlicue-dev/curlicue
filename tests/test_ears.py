"""Fetching what the microphone needs, against made-up downloads. Nothing goes online and nothing is recorded."""
import hashlib
import io
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import ears, voice
from harness.files import CommandError


class Answer(io.BytesIO):
    status = 200


class Fetching(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home, self.said, self.asked, self.code, self.broken = Path(holder.name), [], [], 0, False
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("Release/whisper-cli.exe", b"program")
            z.writestr("Release/whisper.dll", b"x")
        self.data = {"p": box.getvalue(), "m": b"model" * 90_000}
        note = lambda key, name: {"name": name, "size": len(self.data[key]), "sha256": hashlib.sha256(self.data[key]).hexdigest(), "address": key}
        self.program, self.model = self.home / "apps" / "whisper.cpp" / "Release" / "whisper-cli.exe", self.home / "models" / "listen.bin"
        for patch in (mock.patch.object(config, "APPS_DIR", self.home / "apps"), mock.patch.object(config, "WHISPER", self.program), mock.patch.object(config, "WHISPER_MODEL", self.model),
                      mock.patch.object(ears, "PROGRAM", note("p", "whisper.zip")), mock.patch.object(ears, "MODEL", note("m", "listen.bin")), mock.patch.object(ears.EarStore, "_open", lambda _, *words: self.answer(*words)),
                      mock.patch.object(ears.subprocess, "run", lambda *_, **__: mock.Mock(returncode=self.code))):
            patch.start()
            self.addCleanup(patch.stop)
        self.store = ears.EarStore(self.said.append)

    def answer(self, address, start=0):
        self.asked.append((address, start))
        data = self.data[address]
        if self.broken and address == "m":
            self.broken = False
            return Answer(data[:len(data) // 2])
        answer = Answer(data[start:])
        answer.status = 206 if start else 200
        return answer

    def get(self):
        self.store.install()
        end = time.monotonic() + 20
        while self.store.doing and time.monotonic() < end:
            time.sleep(0.02)
        return self.store.problem

    def test_both_lie_in_their_places(self):
        self.assertFalse(voice.ready())
        self.assertEqual(self.get(), "")
        self.assertTrue(voice.ready())
        self.assertEqual(self.model.read_bytes(), self.data["m"])
        self.assertEqual([p.name for p in (self.home / "apps").iterdir()], ["whisper.cpp"], "nothing is left over")
        self.assertEqual({m["type"] for m in self.said}, {"ears"})
        self.assertIsNone(self.said[-1]["doing"])
        with self.assertRaises(CommandError):
            self.store.install()

    def test_it_goes_on_where_it_broke_off(self):
        self.broken = True
        self.assertIn("connection", self.get())
        self.assertFalse(voice.ready())
        self.assertEqual(self.get(), "")
        self.assertTrue(voice.ready())
        self.assertEqual([a for a, _ in self.asked], ["p", "m", "m"], "the program was there already")
        self.assertGreater(self.asked[-1][1], 0)

    def test_a_wrong_file_is_never_used(self):
        good, self.data["m"] = self.data["m"], b"wrong" * 90_000
        self.assertIn("damaged", self.get())
        self.assertFalse(self.model.exists())
        self.data["m"], self.code = good, 1
        self.assertEqual(self.get(), "", "the program was tried out the first time")

    def test_a_program_that_does_not_start(self):
        self.code = 1
        self.assertIn("does not start", self.get())
        self.assertFalse(self.program.exists())


if __name__ == "__main__":
    unittest.main()
