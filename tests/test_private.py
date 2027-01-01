"""Private mode: nothing is written down, nothing of the user's saved things goes in, and wiping leaves nothing."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import config
from harness.models import ModelManager, Reply
from harness import easel, web_search
from harness.easel import SIZES, size_of
from harness.files import CommandError
from harness.private import PrivateRoom
from harness.room import QuietModels
from harness.talk import TalkRoom

PNG = b"\x89PNG a picture"
SECRET = "the owl is called Barnaby"


class Private(unittest.TestCase):
    def setUp(self):
        count = mock.patch.object(ModelManager, "count_tokens", lambda _, messages, thinking=False: len(str(messages)) // 4)      # no server runs here
        count.start()
        self.addCleanup(count.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.told, self.sent = Path(folder.name), [], []
        for name in ("PRIVATE_DIR", "LOGS_DIR", "CHATS_DIR", "TALKS_DIR", "PICTURES_DIR", "JOBS_DIR", "VOICE_DIR"):
            self.patch(config, name, self.folder / name)
        self.patch(config.PictureModel, "ready", lambda _: True)
        self.painter = next(iter(config.PICTURE_MODELS))
        self.room = PrivateRoom(self.told.append)
        self.model = next(c["key"] for c in self.room.choices() if c["sees"])
        choices = [{**c, "ready": True} for c in self.room.choices()]
        self.patch(self.room, "choices", lambda: choices)
        self.patch(self.room.models, "load", lambda *_, **__: None)
        self.patch(self.room.models, "chat", self.answer)
        self.patch(self.room.models, "make_image", self.paint)

    def patch(self, *what):
        patch = mock.patch.object(*what)
        patch.start()
        self.addCleanup(patch.stop)

    def answer(self, messages, **_):
        self.sent.append(messages)
        self.room._from_model("stream", {"part": "reply", "text": "Fine."})

    def paint(self, prompt, output, *_, stop=None, **__):
        output.write_bytes(PNG)
        return {"seconds": 1}

    def finish(self):
        self.room.thread.join(10)

    def files(self):
        return [f for f in self.folder.rglob("*") if f.is_file()]

    def test_a_better_description_leaves_nothing_behind(self):
        self.patch(easel, "writers", lambda: [{"key": self.model, "sees": False}])
        self.patch(self.room.models, "chat", lambda messages, **_: Reply("Better words", finish="stop"))
        self.room.improve(SECRET, "draw")
        self.finish()
        self.assertEqual(self.room.easel()["better"], {"text": "Better words", "of": SECRET})
        self.assertEqual(self.files(), [])
        self.room.fire()
        self.assertIsNone(self.room.better)

    # ------------------------------------------------------------ every model
    def test_every_model_of_the_chat_is_there_and_the_private_ones_only_here(self):
        mine, theirs = {c["key"] for c in PrivateRoom.choices()}, {c["key"] for c in TalkRoom.choices()}
        self.assertLessEqual(theirs, mine)
        self.assertEqual({c["key"] for c in PrivateRoom.choices() if c.get("only")}, set(config.PRIVATE_MODELS))
        self.assertFalse(theirs & set(config.PRIVATE_MODELS))
        self.assertLessEqual(mine, set(self.room.models.catalogue))

    # ------------------------------------------------------------ talking
    def test_a_chat_is_never_written_down(self):
        self.room.send(SECRET, self.model, files=[{"name": "a.txt", "text": SECRET}])
        self.finish()
        self.room.again(self.model)
        self.finish()
        self.room.edit(0, SECRET + "!", self.model)
        self.finish()
        self.room.edit(1, "Changed")
        entries = self.room.view()["talk"]["entries"]
        self.assertEqual(([e["text"] for e in entries], len(self.sent), self.files()), ([SECRET + "!", "Changed"], 3, []))
        self.room.fire()
        self.assertEqual((self.room.view()["talk"]["entries"], self.room.view()["holds"], self.files()), ([], False, []))

    def test_the_saved_memory_and_instructions_stay_out_and_nothing_goes_online(self):
        TalkRoom.set_memory([SECRET])
        TalkRoom.set_instructions(SECRET)
        before = {f: f.read_bytes() for f in self.files()}
        with mock.patch.object(web_search, "look_up") as search:
            self.room.send("Remember that I like tea. What is the news?", self.model)
            self.finish()
        search.assert_not_called()
        self.assertNotIn("Barnaby", json.dumps(self.sent))
        self.assertEqual({f: f.read_bytes() for f in self.files()}, before)

    def test_carrying_on_with_a_saved_chat_leaves_that_one_alone(self):
        saved, name = TalkRoom(), "0" * 16
        saved._save({"id": name, "title": "Owls", "updated": 1, "entries": [{"who": "you", "text": "Owls?"}, {"who": "model", "model": "M", "text": "Yes."}]})
        before = saved._file(name).read_bytes()
        self.room.carry_on(saved.copy(name))
        self.room.send(SECRET, self.model)
        self.finish()
        self.assertEqual(len(self.room.entries), 4)
        self.assertIn("Owls?", json.dumps(self.sent))
        self.assertEqual((saved._file(name).read_bytes(), len(self.files())), (before, 1))
        self.assertEqual(saved.search("Barnaby"), [])

    def test_what_cannot_be_sent_is_not_kept(self):
        for text, model, more in (("", self.model, {}), ("Hi", "nothing", {}), ("Hi", self.model, {"image": "data:text/html;base64,AAAA"}), ("x" * 4_000_000, self.model, {})):
            with self.assertRaises(CommandError):
                self.room.send(text, model, **more)
        self.assertEqual((self.room.entries, self.sent), ([], []))

    def test_wiping_in_the_middle_of_an_answer(self):
        started = threading.Event()

        def slow(messages, stop=None, **_):
            started.set()
            stop.wait(5)
            self.room._from_model("stream", {"part": "reply", "text": SECRET})
        with mock.patch.object(self.room.models, "chat", slow):
            self.room.send("Hello", self.model)
            self.assertTrue(started.wait(5))
            self.room.fire()
        self.assertEqual((self.room.entries, self.room.working), ([], False))

    # ------------------------------------------------------------ drawing
    def test_a_picture_only_lives_in_memory_and_wiping_takes_it(self):
        self.room.make("a lighthouse", count=2, seed=5, shape="wide", size="large")
        self.finish()
        view = self.room.easel()
        self.assertEqual(([p["seed"] for p in view["pictures"]], view["working"], view["problem"], self.files()), ([6, 5], False, "", []))
        self.assertEqual(self.room.data[view["pictures"][0]["name"]], PNG)
        self.room.delete(view["pictures"][0]["name"])
        self.assertEqual((len(self.room.pictures), len(self.room.data)), (1, 1))
        self.room.fire()
        self.assertEqual((self.room.easel()["pictures"], self.room.data, self.files()), ([], {}, []))

    def test_wiping_in_the_middle_of_a_picture(self):
        started = threading.Event()

        def slow(prompt, output, *_, stop=None, **__):
            output.write_bytes(PNG)
            started.set()
            stop.wait(5)
            return {"seconds": 1}
        with mock.patch.object(self.room.models, "make_image", slow):
            self.room.make("a lighthouse", count=3)
            self.assertTrue(started.wait(5))
            with self.assertRaises(CommandError):
                self.room.make("another")
            self.room.fire()
            self.finish()
        self.assertEqual((self.room.pictures, self.room.data, self.files(), self.room.working), ([], {}, [], False))

    def test_a_crash_leaves_a_picture_that_goes_at_the_next_start(self):
        config.PRIVATE_DIR.mkdir()
        (config.PRIVATE_DIR / "old.png").write_bytes(PNG)
        PrivateRoom()
        self.assertEqual(self.files(), [])

    def test_sizes_fit_in_memory(self):
        for name, shapes in SIZES.items():
            for wide, tall in shapes.values():
                self.assertLessEqual(wide * tall, 1024 * 1024)
                self.assertEqual((wide % 64, tall % 64), (0, 0))
        self.assertEqual((size_of("large"), size_of("wide")), ((1024, 1024), (768, 512)))
        with self.assertRaises(CommandError):
            size_of("round", "small")

    # ------------------------------------------------------------ the rest of the app
    def test_the_agent_goes_first(self):
        agent = mock.Mock()
        agent.current.return_value = {"state": "working"}
        self.room.agent = agent
        for ask in (lambda: self.room.send("Hello", self.model), lambda: self.room.make("a lighthouse")):
            with self.assertRaises(CommandError):
                ask()
        self.assertEqual((self.room.entries, self.room.working, self.room.easel()["problem"]), ([], False, ""))

    def test_what_runs_outside_is_never_cut_off(self):
        """Planned tasks and tests give way to a question in Chat, and not to one in private mode."""
        outside = mock.Mock(working=True, queue=[], gives_way=True)
        self.room.others = [outside]
        for ask in (lambda: self.room.send("Hello", self.model), lambda: self.room.make("a red door", self.painter)):
            with self.assertRaisesRegex(CommandError, "not cut off"):
                ask()
        self.room.fire()
        for what in (outside.step_aside, outside.halt, outside.release, outside.stop.set, outside.models.unload):
            what.assert_not_called()
        outside.working = False
        self.room.send("Hello", self.model)
        self.finish()
        self.assertEqual(self.room.entries[-1]["text"], "Fine.")

    def test_quiet_models_have_no_log(self):
        self.assertTrue(QuietModels.quiet)
        self.assertEqual(QuietModels(print, {})._log_tail("x"), "")


if __name__ == "__main__":
    unittest.main()
