"""Files that are too long for the model: the right passages are found, and nothing of the text is lost on the way."""
import json
import re
import unittest
import unittest.mock

import config
from harness import reading
from harness.models import Reply
from harness.private import PrivateRoom
from tests.test_talk import Talking as Base

BOOK = " ".join([*(f"On day {n} the crew cleaned deck number {n} and sang a song." for n in range(500)),
                 "That evening Captain Morrow hid the silver compass inside the flour barrel.",
                 *(f"On day {n} the wind came from the north and nobody fished." for n in range(500, 1000))])


class Finding(unittest.TestCase):
    def test_no_letter_gets_lost(self):
        for text in (BOOK, "a" * 5000, "word " * 900, "One.\n\nTwo.\n" * 400, "", "short", "\n\n\n", "é ü 漢字。" * 700):
            self.assertEqual("".join(reading.pieces(text)), text if text.strip() else "")
            self.assertEqual("".join(reading.parts(text, 4000)), text if text.strip() else "")
            self.assertLessEqual(max(map(len, reading.pieces(text)), default=0), 2 * reading.PIECE)
            self.assertLessEqual(max(map(len, reading.parts(text, 4000))), 4000 + reading.PIECE)

    def test_the_right_passage_is_found(self):
        chosen, count, fitted = reading.pick([("log.txt", BOOK)], [("Where is the compass?", 1)], 6000)
        text = reading.written([("log.txt", BOOK)], chosen)
        self.assertIn("inside the flour barrel", text)
        self.assertTrue(text.startswith("FILE log.txt\n[passage 1]\nOn day 0"))
        self.assertLessEqual(sum(len(p) for _, _, p in chosen), 6000)
        self.assertTrue(fitted and count > 50)
        self.assertEqual([n for _, n, _ in chosen], sorted(n for _, n, _ in chosen))

    def test_another_form_of_the_word_and_another_file(self):
        files = [("a.txt", BOOK), ("b.txt", "The flat. " + "Nothing much. " * 300 + "Whoever rented it pays on the 3rd. " + "Nothing much. " * 300)]
        chosen, _, fitted = reading.pick(files, [("When is the renting paid?", 1)], 5000)
        self.assertTrue(fitted)
        self.assertIn("pays on the 3rd", reading.written(files, chosen))
        self.assertFalse(reading.pick(files, [("xylophone", 1)], 5000)[2])

    def test_whether_a_question_can_be_about_the_text(self):
        for q in ("Where is the compass?", "Who hid it in the barrels?", "What happened on day 612?"):
            self.assertTrue(reading.mentions(BOOK, q), q)
        for q in ("Thanks! And what is a lighthouse?", "Thank you very much", "Please tell me something about volcanoes"):
            self.assertFalse(reading.mentions(BOOK, q), q)

    def test_how_long_it_still_takes(self):
        self.assertEqual([reading.left(*a) for a in ((9, 0, 9), (10, 1, 2), (20, 2, 6), (60, 6, 20), (100, 4, 20), (20, 1, 5.4))],
                         ["", "", ", about 40 seconds left", ", about 2 minutes left", ", about 7 minutes left", ", about a minute left"])

    def test_which_questions_need_all_of_it(self):
        for q in ("Summarise it in five points.", "summary please", "What is this document about?", "What's it about?", "What are the main points?", "tl;dr", "", "Give me an overview", "Fasse das bitte zusammen", "Fais un résumé"):
            self.assertTrue(reading.whole(q), q)
        for q in ("Where is the compass?", "How much is the rent?", "Is there any warranty?", "What does it say about pets?", "Who are they?", "When does the contract end?"):
            self.assertFalse(reading.whole(q), q)


class Asking(Base):
    def setUp(self):
        super().setUp()
        self.aside, self.enough, self.about = [], True, "document"
        self.room.models.chat = self.reply

    def reply(self, messages, schema=None, **_):
        said = messages[-1]["content"]
        if schema is reading.WORDS:
            return Reply(json.dumps({"about": self.about, "words": ["compass", "barrel"]}))
        if schema is reading.THERE:
            return Reply(json.dumps({"answered": self.enough}))
        if str(said).startswith(("This is part", "This is a part", "These are notes")):
            self.aside.append(said)
            return Reply("Morrow hid the compass." if "Morrow" in said else "NOTHING")
        super().reply(messages)
        return Reply("answer")

    def long(self):
        return [{"name": "log.txt", "text": BOOK * (1 + 4 * config.MODELS["big"].context // len(BOOK))}]

    def last(self, name):
        return self.room.view(name)["talk"]["entries"][-1]

    def test_a_question_gets_the_passages_that_fit(self):
        name = self.say("Where is the compass?", files=self.long())
        sent = self.asked[-1][-1]["content"]
        self.assertIn("flour barrel", sent)
        self.assertIn("log.txt is", sent.replace("The user added the long file log.txt", "log.txt is"))
        self.assertLess(len(sent), config.MODELS["big"].context * 3)
        self.assertEqual((set(self.last(name)["read"]), self.aside), ({"parts", "of"}, []))
        self.say("And who hid it?", name)                        # the next question looks again, and what was looked up before is gone
        self.assertEqual(str(self.asked[-1]).count("[passage 1]"), 1)
        self.assertEqual(self.room.passages, "")

    def test_all_of_it_is_read_when_the_passages_do_not_answer(self):
        self.enough = False
        name = self.say("Did anybody hide something?", files=self.long())
        self.assertGreater(len(self.aside), 1)
        self.assertEqual("".join(re.search(r"log\.txt\.\n\n(.*)\n\n---", a, re.S)[1] for a in self.aside), self.long()[0]["text"])
        self.assertEqual(self.last(name)["read"], {"whole": True})
        self.assertIn("Morrow hid the compass.", self.asked[-1][-1]["content"])
        self.assertNotIn("NOTHING", self.asked[-1][-1]["content"])

    def test_of_a_very_long_file_the_best_parts_are_read(self):
        self.enough = False
        with unittest.mock.patch.object(reading, "PARTS", 2):
            name = self.say("Did anybody hide a compass?", files=self.long())
        self.assertEqual(len(self.aside), 2)
        self.assertTrue(any("Morrow" in a for a in self.aside))
        read = self.last(name)["read"]
        self.assertEqual((read["parts"], read["read"], read["of"] > 2), (2, True, True))
        self.assertIn("the parts that fit best", self.asked[-1][-1]["content"])

    def test_small_talk_is_no_reason_to_read_everything(self):
        self.enough, self.about = False, "something else"
        name = self.say("Thanks! What is a lighthouse?", files=self.long())
        self.assertEqual(self.aside, [])
        self.assertNotIn("read", self.last(name))
        self.assertIn("answer without a word about them", self.asked[-1][-1]["content"])

    def test_the_question_before_goes_along(self):
        heard, reply = [], self.reply
        self.room.models.chat = lambda messages, **more: (heard.append(messages[-1]["content"]), reply(messages, **more))[1]
        self.say("Who has a spare?", self.say("Where are the keys?", files=self.long()))
        self.assertIn("Who has a spare?\n(Just before, they asked: Where are the keys?)", heard[-2])

    def test_notes_for_a_summary_are_made_once(self):
        name = self.say("Summarise it", files=self.long())
        read = len(self.aside)
        self.assertGreater(read, 1)
        self.say("Now an overview for a child", name)
        self.assertEqual(len(self.aside), read)
        self.say("Where is the compass?", name)                  # and they help with every later question
        self.assertIn("NOTES ON ALL OF log.txt", self.asked[-1][-1]["content"])
        self.assertIn("flour barrel", self.asked[-1][-1]["content"])
        self.say("Now an overview for a child", name)
        self.assertIn("Morrow hid the compass.", self.asked[-1][-1]["content"])

    def test_a_short_file_is_sent_as_it_is(self):
        name = self.say("What is it?", files=[{"name": "a.txt", "text": "The rent is 5."}])
        self.assertIn("```\nThe rent is 5.\n```", self.asked[-1][-1]["content"])
        self.assertNotIn("read", self.last(name))

    def test_private_mode_can_do_it_too(self):
        room = PrivateRoom()
        room.models.load, room.models.chat = lambda *_, **__: None, self.reply
        self.room, ready = room, room._choice
        room._choice = lambda model: {**next(c for c in room.choices() if c["key"] == model), "ready": True} if room.choices() else ready(model)
        room.send("Where is the compass?", "big", files=self.long())
        room.thread.join(10)
        self.assertIn("flour barrel", self.asked[-1][-1]["content"])
        self.assertIn("parts", room.entries[-1]["read"])


for name in [n for n in dir(Base) if n.startswith("test_")]:     # those are run in test_talk.py
    setattr(Asking, name, None)
del Base


if __name__ == "__main__":
    unittest.main()
