"""How much a model remembers in Chat: the user's choice, what is offered, and that it counts when the model is loaded. And better words for pictures."""
import base64
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import contexts, easel
from harness.easel import ImageRoom
from harness.files import CommandError
from harness.models import ModelError, ModelManager
from harness.talk import TalkRoom

PNG = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n rest").decode()


class Case(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        file, small = self.box / "a.gguf", self.box / "b.gguf"
        file.write_bytes(b"xxx")
        small.write_bytes(b"x")
        self.models = {"a": config.Model("a", "A", file, 16384, chat_about="x", mmproj=small), "b": config.Model("b", "B", small, 8192, chat_about="x"), "work": config.Model("work", "Work", small, 8192)}
        for target, name, new in ((config, "MODELS", self.models), (config, "DATA_DIR", self.box / "data"), (contexts, "trained", lambda m: 65536), (contexts, "tested", lambda key: None)):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)


class Contexts(Case):
    def test_a_choice_is_kept_and_only_for_the_chat(self):
        contexts.choose("a", 32768)
        self.assertEqual((contexts.model("a").context, contexts.Catalogue()["a"].context, config.MODELS["a"].context, contexts.model("b").context), (32768, 32768, 16384, 8192))
        row = next(c for c in TalkRoom.choices() if c["key"] == "a")
        self.assertEqual(row["context"], 32768)
        self.assertGreater(row["room"], 20000)
        contexts.choose("a", 16384)                              # the usual one again: nothing is kept
        self.assertEqual((self.box / "data" / "contexts.json").read_text(), "{}")

    def test_only_what_the_model_was_made_for(self):
        self.assertEqual([o["size"] for o in contexts.options("a")], [4096, 8192, 16384, 32768, 49152, 65536])
        for size in (131072, 5000, 0):
            with self.assertRaises(CommandError):
                contexts.choose("a", size)
        with self.assertRaises(CommandError):
            contexts.choose("nobody", 8192)
        with mock.patch.object(contexts, "trained", lambda m: 0):
            self.assertEqual([o["size"] for o in contexts.options("a")], [16384])      # its file does not say

    def test_what_the_test_found_is_told(self):
        with mock.patch.object(contexts, "tested", lambda key: {"most": 49152, "clear": 32768, "failed": 65536}):
            told = {o["size"]: o["about"] for o in contexts.options("a")}
        self.assertIn("found everything", told[32768])
        self.assertIn("overlooked", told[49152])
        self.assertIn("Did not fit", told[65536])

    def test_the_shortest_still_has_room_for_a_chat(self):
        contexts.choose("a", 4096)
        self.assertGreaterEqual(next(c for c in TalkRoom.choices() if c["key"] == "a")["room"], 2000)

    def test_a_damaged_file_is_no_problem(self):
        (self.box / "data").mkdir()
        for bad in ("{oh", "[1]", '{"a": "x"}'):
            (self.box / "data" / "contexts.json").write_text(bad)
            self.assertEqual(contexts.model("a").context, 16384)

    def test_another_length_loads_the_model_again(self):
        manager = ModelManager()
        manager.catalogue, manager.key, manager.process, manager.context = contexts.Catalogue(), "a", Bag(poll=lambda: None), 16384
        with mock.patch.object(manager, "_keep_open_chat", side_effect=ModelError("loads")):
            manager.load("a")                                    # it is there already
            contexts.choose("a", 32768)
            with self.assertRaisesRegex(ModelError, "loads"):
                manager.load("a")

    def test_too_long_says_what_to_do(self):
        room = TalkRoom()

        def load(*_, **__):
            raise ModelError("Memory ran out.")
        room.models.load, told = load, []
        for size in (16384, 32768):
            contexts.choose("a", size)
            with self.assertRaises(ModelError) as error:
                room._reply(0, threading.Event(), "a", False, False, False)
            told.append("shorter one" in str(error.exception))
        self.assertEqual(told, [False, True])


class BetterWords(Case):
    def setUp(self):
        super().setUp()
        self.room, self.did, self.answer = ImageRoom(), [], "Here is the new description:\n\"A red fox sits in deep snow at dawn.\""
        self.room.models.load = lambda key, stop=None: self.did.append(key)
        self.room.models.unload = lambda: self.did.append(None)
        self.room.models.chat = lambda messages, **_: self.did.append(messages[0]["content"]) or Bag(text=self.answer)

    def test_a_text_model_writes_it_and_makes_room_again(self):
        self.room.improve("a fox  in the snow", "draw")
        self.room.thread.join(10)
        self.assertEqual(self.room.view()["better"], {"text": "A red fox sits in deep snow at dawn.", "of": "a fox in the snow"})
        self.assertEqual((self.did[0], self.did[-1]), ("b", None))      # the smallest that can chat
        self.assertIn("a fox in the snow", self.did[1])

    def test_the_chosen_model_and_the_kind_of_work(self):
        self.room.improve("make it night", "edit", "a", photo=PNG)
        self.room.thread.join(10)
        self.assertEqual(self.did[0], "a")
        self.assertIn("changes it", self.did[1][-1]["text"])

    def test_it_sees_the_picture_and_what_may_change(self):
        for painter, words in (("told", "Rewrite the user's wish"), ("over", "description of the whole picture")):
            with self.subTest(painter), mock.patch.object(config, "PICTURE_MODELS", {"told": Bag(edit="reference", steps=30, flags=()), "over": Bag(edit="start", steps=8, flags=("--cfg-scale", "1.0"))}):
                self.did.clear()
                self.room.improve("make it night", "edit", "b", painter, PNG, PNG)      # b cannot see, so a does it
                self.room.thread.join(10)
                parts = self.did[1]
                self.assertEqual((self.did[0], [p["type"] for p in parts]), ("a", ["image_url", "image_url", "text"]))
                self.assertIn(words, parts[-1]["text"])
                self.assertIn("inside the red line", parts[-1]["text"])
        self.room.improve("make it night", "edit", "", "", PNG)
        self.room.thread.join(10)
        self.assertNotIn("red line", self.did[-2][-1]["text"])   # nothing was painted

    def test_a_few_step_model_is_told_only_what_is_there(self):
        answers = ["A photo of a street with no people.", "A photo of an empty street at dawn, with wet stones."]
        self.room.models.chat = lambda messages, **_: self.did.append([m["content"] for m in messages]) or Bag(text=answers[len([d for d in self.did if isinstance(d, list)]) - 1])
        with mock.patch.object(config, "PICTURE_MODELS", {"fast": Bag(edit="start", steps=8, flags=("--cfg-scale", "1.0")), "slow": Bag(edit="start", steps=30, flags=("--cfg-scale", "4.5"))}):
            self.room.improve("a street with no people", "draw", "", "fast")
            self.room.thread.join(10)
            self.assertEqual(self.room.better["text"], answers[1])
            self.assertIn("You wrote no.", self.did[2][-1])
            self.did.clear()
            self.room.improve("a street with no people", "draw", "", "slow")
            self.room.thread.join(10)
        self.assertEqual(self.room.better["text"], answers[0])   # this one can be told what to leave out
        self.assertNotIn("never write no", self.did[1][0])

    def test_words_in_the_picture_are_kept(self):
        self.assertIn('"OPEN LATE"', easel._wrong("A neon sign says open.", 'a neon sign that says "OPEN LATE"', False))
        self.assertEqual(easel._wrong('A neon sign says "Open late" and "No dogs".', 'a neon sign that says "OPEN LATE"', True), "")

    def test_made_up_writing_is_left_out(self):
        self.answer = 'A photo of three cats at a table. The text "three cats" appears on the left. The room is empty of people. Warm light falls on their fur.'
        with mock.patch.object(config, "PICTURE_MODELS", {"fast": Bag(edit="start", steps=8, flags=("--cfg-scale", "1.0"))}):
            for asked, wanted in (("three cats playing cards", "A photo of three cats at a table. Warm light falls on their fur."), ('three cats and the text "three cats"', self.answer)):
                with self.subTest(asked):
                    self.room.improve(asked, "draw", "", "fast")
                    self.room.thread.join(10)
                    self.assertEqual(self.room.better["text"].replace(" The room is empty of people.", ""), wanted.replace(" The room is empty of people.", ""))
                    self.assertEqual("quotation marks, letter by letter" in self.did[-2][0] if isinstance(self.did[-2], list) else "letter by letter" in self.did[-2], '"' in asked)

    def test_without_a_model_that_sees(self):
        with mock.patch.dict(self.models, {"a": self.models["b"]}), self.assertRaisesRegex(CommandError, "none of your models can see"):
            self.room.improve("make it night", "edit", photo=PNG)
        with self.assertRaisesRegex(CommandError, "Choose a picture"):
            self.room.improve("make it night", "edit")
        for bad in ("nonsense", "data:image/png;base64,AAAA"):
            with self.assertRaises(CommandError):
                self.room.improve("make it night", "edit", photo=bad)

    def test_a_long_text_is_made_shorter(self):
        seen = []
        with mock.patch.object(easel, "improved", lambda models, prompt, *more: seen.append(len(prompt)) or "a short one"):
            self.room.improve("a fox " * 1000, "draw")
            self.room.thread.join(10)
        self.assertEqual((seen, self.room.better["text"]), ([5999], "a short one"))

    def test_an_empty_answer_keeps_the_old_words(self):
        self.answer = "  "
        self.room.improve("a fox", "draw")
        self.room.thread.join(10)
        self.assertIsNone(self.room.better)
        self.assertIn("no answer", self.room.problem)

    def test_what_is_refused(self):
        with self.assertRaisesRegex(CommandError, "few words"):
            self.room.improve("  ")
        with self.assertRaisesRegex(CommandError, "12,001 characters"):
            self.room.improve("x" * 12001)
        with mock.patch.object(config, "PICTURE_MODELS", {"p": mock.Mock()}):
            for words, said in (("x" * 2001, "2,001 characters, and a picture model takes at most 2,000. Press Improve"), ("x" * 12001, "Make it shorter"), ("a", "sentence or two")):
                with self.assertRaisesRegex(CommandError, said):
                    easel.check_picture(words, "p", "square", "small", 1)
            self.assertEqual(len(easel.check_picture("x  " * 1000, "p", "square", "small", 1)[0]), 1999, "only what is left after the spaces counts")
        with mock.patch.object(config, "MODELS", {}), self.assertRaisesRegex(CommandError, "model to talk to"):
            self.room.improve("a fox")
        self.assertEqual([w["key"] for w in easel.writers()], ["b", "a"])


if __name__ == "__main__":
    unittest.main()
