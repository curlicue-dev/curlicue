"""Fetching the voice that reads aloud, against made-up downloads. Nothing goes online and nothing is heard."""
import hashlib
import io
import struct
import tarfile
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import mouth, speech
from harness.files import CommandError


class Answer(io.BytesIO):
    status = 200


class Fetching(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home, self.said, self.asked, self.sound, self.broken = Path(holder.name), [], [], struct.pack("<I", 2000) + b"x" * 2000, False
        self.data = {"w": self.wheel("sherpa_onnx/__init__.py"), "c": self.wheel("sherpa_onnx_core.data/a.dll"), "v": self.tar("top/voice.bin", b"voice" * 50_000)}
        note = lambda key, name: {"name": name, "size": len(self.data[key]), "sha256": hashlib.sha256(self.data[key]).hexdigest(), "address": key}
        self.engine, self.voice = self.home / "apps" / "speech" / "engine", self.home / "models" / "speak-light"
        for patch in (mock.patch.object(config, "SPEECH_ENGINE", self.engine), mock.patch.object(config, "SPEECH_LIGHT", self.voice), mock.patch.object(config, "SPEECH_MODEL", self.home / "none"),
                      mock.patch.object(mouth, "WHEELS", (note("w", "engine.whl"), note("c", "core.whl"))), mock.patch.object(mouth, "VOICE", note("v", "voice.tar.bz2")), mock.patch.object(mouth, "possible", lambda: True),
                      mock.patch.object(mouth.VoiceStore, "_open", lambda _, *words: self.answer(*words)), mock.patch.object(mouth.subprocess, "run", lambda *_, **__: mock.Mock(stdout=self.sound))):
            patch.start()
            self.addCleanup(patch.stop)
        self.store = mouth.VoiceStore(self.said.append)

    @staticmethod
    def wheel(name):
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr(name, b"x")
        return box.getvalue()

    @staticmethod
    def tar(name, data):
        box = io.BytesIO()
        with tarfile.open(fileobj=box, mode="w:bz2") as t:
            about = tarfile.TarInfo(name)
            about.size = len(data)
            t.addfile(about, io.BytesIO(data))
        return box.getvalue()

    def answer(self, address, start=0):
        self.asked.append((address, start))
        data = self.data[address]
        if self.broken and address == "v":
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

    def test_everything_lies_in_its_place(self):
        self.assertEqual(speech.voices(), [])
        self.assertEqual(self.get(), "")
        self.assertEqual([name for _, name in speech.voices()], ["Man 1", "Man 2", "Woman 1", "Woman 2"])
        self.assertTrue((self.engine / "sherpa_onnx_core.data" / "a.dll").exists())
        self.assertEqual([p.name for p in (self.home / "models").iterdir()], ["speak-light"], "nothing is left over")
        self.assertEqual({m["type"] for m in self.said}, {"mouth"})
        with self.assertRaises(CommandError):
            self.store.install()

    def test_it_goes_on_where_it_broke_off(self):
        self.broken = True
        self.assertIn("connection", self.get())
        self.assertEqual(self.get(), "")
        self.assertEqual([a for a, _ in self.asked], ["w", "c", "v", "v"])
        self.assertGreater(self.asked[-1][1], 0)

    def test_what_is_wrong_is_never_used(self):
        good, self.data["v"] = self.data["v"], b"w" * len(self.data["v"])
        self.assertIn("damaged", self.get())
        self.data["v"], self.sound = good, b""
        self.assertIn("does not speak", self.get())
        self.assertEqual((self.engine.exists(), self.voice.exists(), speech.voices()), (False, False, []))

    def test_a_folder_of_the_user_stays(self):
        self.voice.mkdir(parents=True)
        (self.voice / "mine.txt").write_text("x")
        self.assertIn("Move it away", self.get())
        self.assertEqual(self.asked, [])


if __name__ == "__main__":
    unittest.main()
