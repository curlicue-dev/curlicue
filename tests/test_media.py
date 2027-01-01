"""Changing pictures and making videos, with a stand-in for the program that draws."""
import base64
import json
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import config
from harness import easel
from harness.easel import ImageRoom, check_more
from harness.files import CommandError
from harness.models import ModelError, drawing, rounds
from harness.private import PrivateRoom

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nrest").decode()
PAINTER = config.PictureModel("painter", "Painter", (("--model", Path("p")),), 8)
EDITOR = replace(PAINTER, key="editor", name="Editor", edit="reference")
MOVER = replace(PAINTER, key="mover", name="Mover", makes="video", steps=6)


class Commands(unittest.TestCase):
    def line(self, kind, width=512, height=512, **more):
        return " ".join(drawing(kind, "a cat", "out", width, height, 7, **more)[0])

    def test_a_picture_is_made_as_before(self):
        line = self.line(PAINTER)
        self.assertTrue("-W 512 -H 512 -s 7 -o out" in line and "--params-backend disk" in line)
        for word in (" -i ", " -r ", "--strength", "-M", "--vae-tiling"):
            self.assertNotIn(word, line)
        self.assertIn("--vae-tiling", self.line(PAINTER, 1024, 1024))

    def test_changing_a_picture(self):
        self.assertIn("-i a.png --strength 0.80 --mask m.png", self.line(PAINTER, start="a.png", mask="m.png"))
        self.assertIn("--strength 0.30", self.line(PAINTER, start="a.png", strength=0.3))
        line = self.line(EDITOR, start="a.png", mask="m.png")
        self.assertTrue("-r a.png" in line and "-i " not in line and "--mask" not in line)

    def test_a_video(self):
        line = self.line(MOVER, 832, 480, start="a.png", seconds=3)
        self.assertIn("-W 832 -H 480", line)
        self.assertIn("-M vid_gen --video-frames 49 --fps 16 -i a.png", line)
        self.assertNotIn("--strength", line)
        self.assertEqual([MOVER.frames(s) for s in (2, 3, 5)], [33, 49, 81])
        self.assertEqual(replace(MOVER, fps=24, frame_step=8).frames(5), 121)

    def test_own_settings_win(self):
        line = self.line(replace(MOVER, flags=("--offload-to-cpu", "--vae-tiling", "--attn-type", "diffusion=sage")))
        self.assertEqual((line.count("--vae-tiling"), line.count("--attn-type"), "--params-backend" in line), (1, 1, False))

    def test_the_number_of_steps(self):
        self.assertEqual(rounds(PAINTER), {8})
        self.assertTrue({4, 5} <= rounds(PAINTER, "a.png", 0.6))
        self.assertIn(3, rounds(replace(MOVER, flags=("--high-noise-steps", "3"))))


class Wishes(unittest.TestCase):
    def test_what_fits_a_model(self):
        self.assertEqual([check_more(PAINTER, PNG, mask, strength)["strength"] for mask, strength in (("", None), (PNG, None), (PNG, 0.5))], [0.8, 0.9, 0.5])
        self.assertNotIn("strength", check_more(EDITOR, PNG, PNG, 0.4))
        self.assertEqual(check_more(MOVER, seconds=4.8), {"seconds": 5})
        self.assertEqual(check_more(PAINTER), {})
        for kind, start in ((replace(PAINTER, edit=""), PNG), (replace(MOVER, begins="words"), PNG), (replace(MOVER, begins="picture"), ""), (PAINTER, "data:image/png;base64,AAAA"), (PAINTER, "C:/secret.png")):
            with self.subTest(kind=kind.name, start=start[:20]), self.assertRaises(CommandError):
                check_more(kind, start)

    def test_settings_that_do_not_exist(self):
        table = {"name": "x", "files": [], "steps": 4}
        self.assertEqual(config._build(config.PictureModel, "x", {**table, "makes": "video", "seconds": [1, 2]}).seconds, (1, 2))
        for wrong in ({"makes": "movie"}, {"edit": "yes"}, {"begins": "end"}):
            with self.assertRaises(ValueError):
                config._build(config.PictureModel, "x", {**table, **wrong})


class Rooms(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.home, self.seen = Path(holder.name), []
        for what in ((config, "PICTURES_DIR", self.home / "pictures"), (config, "PRIVATE_DIR", self.home / "private"), (config, "PICTURE_MODELS", {"painter": PAINTER, "mover": MOVER}), (config, "PICTURES", "painter"),
                     (config.PictureModel, "ready", lambda _: True)):
            patch = mock.patch.object(*what)
            patch.start()
            self.addCleanup(patch.stop)
        (self.home / "pictures").mkdir()

    def paint(self, prompt, output, width, height, start=None, seconds=0, **_):
        self.seen.append((width, height, start and start.read_bytes()[:4], start, seconds))
        output.write_bytes(b"0123456789")
        return {"seconds": 1}

    def test_a_picture_model_is_refused_for_a_video(self):
        for kind, makes in ((PAINTER, "video"), (MOVER, "picture")):
            with self.assertRaisesRegex(Exception, f"Choose a model for {makes}s"):
                check_more(kind, PNG, makes=makes)
        self.assertIn("seconds", check_more(MOVER, PNG, makes="video"))

    def test_pictures_wait_for_their_turn(self):
        room, go, made = ImageRoom(), threading.Semaphore(0), []

        def slowly(prompt, output, *_, **more):
            if not go.acquire(timeout=10):
                raise AssertionError("never let go")
            made.append(prompt)
            if prompt == "the second one":
                raise ModelError("The program stopped.")
            output.write_bytes(b"0123456789")
            return {"seconds": 1}
        room.models.make_image = slowly
        self.assertEqual(room.make("the first one", "painter", wait=True)["queued"], "")
        with self.assertRaisesRegex(CommandError, "busy"):
            room.make("without a place in the line", "painter")
        keys = [room.make(f"the {n} one", "painter", wait=True)["queued"] for n in ("second", "third", "fourth", "fifth")]
        self.assertEqual([(q["prompt"], q["video"]) for q in room.view()["queued"]], [(f"the {n} one", False) for n in ("second", "third", "fourth", "fifth")])
        gone, back = room.unqueue(keys[1]), room.unqueue(keys[3])
        self.assertIsNone(room.unqueue(keys[1]))
        room.requeue(*back)
        self.assertEqual((gone[0], [q["prompt"] for q in room.queue]), (1, ["the second one", "the fourth one", "the fifth one"]))
        for _ in range(4):
            go.release()
        end = time.time() + 15
        while (room.queue or room.working) and time.time() < end:
            time.sleep(0.05)
        self.assertEqual(made, ["the first one", "the second one", "the fourth one", "the fifth one"])      # a failure and a removal do not hold up the rest
        self.assertIn("stopped", room.problem)                   # and it can still be read

    def test_edit_and_video(self):
        room = ImageRoom()
        room.models.make_image = self.paint
        room.make("at night", "painter", start=PNG)
        room.thread.join(10)
        room.make("it waves", "mover", "wide", 4, size="medium", start=PNG, seconds=3)
        room.thread.join(10)
        self.assertEqual([s[:3] for s in self.seen], [(512, 512, b"\x89PNG"), (832, 480, b"\x89PNG")])
        self.assertFalse(any(s[3].exists() for s in self.seen))
        kinds = {Path(p["name"]).suffix: p for p in room.pictures()}
        self.assertTrue(kinds[".png"]["edited"] and "edited" not in kinds[".webm"])
        self.assertEqual(kinds[".webm"]["seconds_long"], 3)
        room.delete([kinds[".webm"]["name"]])
        self.assertEqual(sorted(p.name for p in (self.home / "pictures").iterdir() if p.is_dir()), ["deleted"])      # it can come back for 30 days
        self.assertEqual(len([p for p in (self.home / "pictures").iterdir() if p.is_file()]), 2)

    def test_private_mode_leaves_nothing(self):
        room = PrivateRoom()
        room.models.make_image = self.paint
        room.make("it waves", "mover", start=PNG)
        room.thread.join(10)
        name = room.easel()["pictures"][0]["name"]
        self.assertTrue(name.endswith(".webm") and room.data[name] == b"0123456789")
        self.assertEqual([f for f in self.home.rglob("*") if f.is_file()], [])

    def test_the_agent_never_gets_the_video_model(self):
        self.assertEqual(config.PICTURE_MODELS.get(config.PICTURES).makes, "picture")
        self.assertEqual([p["makes"] for p in easel.painters()], ["picture", "video"])


if __name__ == "__main__":
    unittest.main()
