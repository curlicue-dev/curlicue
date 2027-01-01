"""Topics of Chat: what belongs together, and instructions that count only there."""
import tempfile
import unittest
from pathlib import Path

from harness.files import CommandError
from harness.topics import Topics
from tests import test_talk


class Lists(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.topics = Topics(Path(box.name) / "a" / "topics.json")

    def test_a_chat_is_in_one_topic(self):
        flat, work = self.topics.save("My  flat", "I rent."), self.topics.save("Work")
        self.topics.put(["a", "b"], flat)
        self.topics.put(["b"], work)
        self.assertEqual([(t["name"], t["chats"]) for t in self.topics.view()], [("My flat", ["a"]), ("Work", ["b"])])
        self.topics.follow("a", "a2")
        self.topics.follow("nowhere", "x")
        self.assertEqual(self.topics.of("a2")["id"], flat)
        self.topics.put(["a"], "")
        self.assertIsNone(self.topics.of("a"))
        self.topics.save("Flat", "I own.", "f1", flat)
        self.assertEqual((self.topics.of("a2")["text"], self.topics.of("a2")["folder"]), ("I own.", "f1"))
        self.topics.drop(flat)
        self.assertEqual([t["name"] for t in self.topics.view()], ["Work"])

    def test_what_cannot_be(self):
        one = self.topics.save("One")
        for name, text, which in (("", "", ""), ("one", "", ""), ("x" * 61, "", ""), ("x", "x" * 8001, ""), ("x", "", "gone")):
            with self.subTest(name[:5]), self.assertRaises(CommandError):
                self.topics.save(name, text, "", which)
        with self.assertRaises(CommandError):
            self.topics.put(["a"], "gone")
        self.assertEqual([t["id"] for t in self.topics.view()], [one])
        self.topics.file.write_text("{broken", "utf-8")
        self.assertEqual(self.topics.view(), [])


class InChats(unittest.TestCase):
    setUp, reply = test_talk.Talking.setUp, test_talk.Talking.reply

    def test_its_instructions_count_from_the_first_answer_on(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.room.topics = Topics(Path(box.name) / "topics.json")
        flat = self.room.topics.save("My flat", "I rent a flat in Leipzig.")
        first = self.room.send("Hello", "big", topic=flat)["id"]
        self.room.thread.join(10)
        self.assertIn("topic “My flat”", self.asked[-1][0]["content"])
        self.assertIn("Leipzig", self.asked[-1][0]["content"])
        self.assertEqual(self.room.topics.of(first)["id"], flat)
        self.room.send("Hello", "big")
        self.room.thread.join(10)
        self.assertNotIn("Leipzig", self.asked[-1][0]["content"])
        copy = self.room.branch(first, 1)["id"]
        self.assertEqual(self.room.topics.of(copy)["id"], flat)


if __name__ == "__main__":
    unittest.main()
