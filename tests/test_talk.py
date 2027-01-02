"""The Chat section: conversations are saved, can be answered again, renamed and deleted."""
import os
import base64
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import voice, web_search
from harness.models import LowMemory, ModelError, ModelManager, Reply
from harness.files import CommandError
from harness.connectors import Connectors
from harness.easel import ImageRoom
from harness.private import PrivateRoom
from harness.talk import TalkRoom

PICTURE = "data:image/png;base64,iVBORw0KGgo="


class Talking(unittest.TestCase):
    def setUp(self):
        count = mock.patch.object(ModelManager, "count_tokens", lambda _, messages, thinking=False, tools=None: len(str(messages)) // 4)      # no server runs here
        count.start()
        self.addCleanup(count.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name in ("PRIVATE_DIR", "LOGS_DIR", "TALKS_DIR"):
            patch = mock.patch.object(config, name, Path(folder.name) / name)
            patch.start()
            self.addCleanup(patch.stop)
        ready = [{**c, "ready": True} for c in TalkRoom.choices()]      # the example's models are made up, so their files do not exist
        patch = mock.patch.object(TalkRoom, "choices", staticmethod(lambda: ready))
        patch.start()
        self.addCleanup(patch.stop)
        self.room, self.asked = TalkRoom(), []
        self.room.models.load = lambda *_, **__: None
        self.room.models.chat = self.reply

    def reply(self, messages, **_):
        self.asked.append(messages)
        self.room._from_model("stream", {"part": "reply", "text": f"answer {len(self.asked)}"})

    def say(self, text, name="", **more):
        name = self.room.send(text, "big", name, **more)["id"]
        self.room.thread.join(10)
        return name

    def test_a_conversation_is_saved_and_goes_on(self):
        name = self.say("Hello there")
        self.say("And again", name)
        self.assertEqual([m["role"] for m in self.asked[1]], ["system", "user", "assistant", "user"])
        other = TalkRoom()                                       # as after a restart
        self.assertEqual([e["text"] for e in other.view(name)["talk"]["entries"]], ["Hello there", "answer 1", "And again", "answer 2"])
        self.assertEqual([t["title"] for t in other.list()], ["Hello there"])

    def test_a_link_that_nobody_opened_is_named(self):
        """Without that, models describe a page from its address alone."""
        name = self.say("What does https://a.example/boats say?")
        self.assertIn("its page was not opened", str(self.asked[-1][-1]["content"]))
        self.say("Thanks", name)
        self.assertNotIn("its page was not opened", str(self.asked[-1][-1]["content"]))
        with mock.patch("harness.web_search.look_up", return_value=([], ["The page does not answer"])):
            self.say("And https://a.example/cats ?", search=True)
        self.assertIn("was not opened: The page does not answer", str(self.asked[-1][-1]["content"]))
        with mock.patch("harness.web_search.look_up", return_value=([{"title": "Cats", "address": "https://a.example/cats", "text": "They purr."}], [])):
            self.say("And https://a.example/cats ?", search=True)
        self.assertIn("They purr.", str(self.asked[-1][-1]["content"]))
        self.assertNotIn("not opened", str(self.asked[-1][-1]["content"]))

    def test_every_answer_to_a_question_stays(self):
        name = self.say("Hello there")
        last = lambda: self.room.view(name)["talk"]["entries"][-1]
        for _ in range(2):
            self.room.again(name, "big")
            self.room.thread.join(10)
        entry = last()
        self.assertEqual((entry["text"], entry["at"], [e["text"] for e in entry["others"]]), ("answer 3", 2, ["answer 1", "answer 2"]))
        self.assertNotIn("others", entry["others"][1])
        self.assertEqual([m["content"] for m in self.asked[-1] if m["role"] != "system"], ["Hello there"], "the model does not see its other answers")
        self.room.flip(name, 1, 0)
        entry = last()
        self.assertEqual((entry["text"], entry["at"], [e["text"] for e in entry["others"]]), ("answer 1", 0, ["answer 2", "answer 3"]))
        self.say("Go on", name)
        self.assertEqual([m["content"] for m in self.asked[-1] if m["role"] == "assistant"], ["answer 1"])
        self.room.flip(name, 1, 2)
        self.assertEqual(self.room.view(name)["talk"]["entries"][1]["text"], "answer 3")
        for index, to in ((1, 3), (1, -1), (3, 0), (9, 0), (0, 0)):
            with self.assertRaises(CommandError):
                self.room.flip(name, index, to)

    def test_an_answer_that_failed_hides_nothing(self):
        name = self.say("Hello there")
        good, self.room.models.chat = self.room.models.chat, mock.Mock(side_effect=ModelError("It broke."))
        self.room.again(name, "big")
        self.room.thread.join(10)
        entry = self.room.view(name)["talk"]["entries"][-1]
        self.assertEqual((entry["text"], [e["text"] for e in entry["others"]]), ("", ["answer 1"]))
        self.room.flip(name, 1, 0)
        entry = self.room.view(name)["talk"]["entries"][-1]
        self.assertEqual((entry["text"], entry["others"]), ("answer 1", []))
        self.room.models.chat = good

    def test_only_so_many_answers_stay(self):
        name = self.say("Hello there")
        for _ in range(10):
            self.room.again(name, "big")
            self.room.thread.join(10)
        entry = self.room.view(name)["talk"]["entries"][-1]
        self.assertEqual((entry["text"], entry["at"], len(entry["others"]), entry["others"][0]["text"]), ("answer 11", 7, 7, "answer 4"))

    def test_a_model_without_room_can_be_tried_again(self):
        """The window hears which model it was, and the same question is answered once there is room."""
        told, full = [], [True]
        def load(*_, **__):
            if full[0]:
                raise LowMemory("Too little memory. Close other apps, then press Resume.", "Big one", 9000)
        for room in (self.room, PrivateRoom()):
            told.clear(); self.asked.clear(); full[0] = True
            self.room, room.tell, room.models.load, room.models.chat = room, told.append, load, self.reply
            name = self.say("Hello there")
            self.assertEqual([m for m in told if m["type"] == "low-memory"], [{"type": "low-memory", "model": "Big one", "needs": 9000, "kind": "RAM", "room": room.kind}])
            self.assertEqual(room.entries[-1]["note"], "Too little memory. Close other apps, then try again.")
            full[0] = False
            room.try_again()
            room.thread.join(10)
            self.assertEqual([(e["text"], e.get("note")) for e in room.entries], [("Hello there", None), ("answer 1", None)])
            with self.assertRaises(CommandError):
                room.try_again()                                 # once is enough
        full[0] = True
        self.say("A secret")
        room.fire()
        with self.assertRaises(CommandError):                    # what was wiped does not come back
            room.try_again()
        self.assertEqual(room.entries, [])

    def test_a_deleted_chat_is_not_tried_again(self):
        def load(*_, **__):
            raise LowMemory("Too little memory.", "Big one", 9000)
        self.room.models.load = load
        name = self.say("Hello there")
        self.room.delete(name)
        with self.assertRaises(CommandError):
            self.room.try_again()
        self.assertEqual(self.room.list(), [])

    def test_messages_can_be_deleted_rolled_back_and_put_back(self):
        texts = lambda name: [e["text"] for e in TalkRoom().view(name)["talk"]["entries"]]      # as it is on disk
        name = self.say("One")
        self.say("Two", name)
        full = ["One", "answer 1", "Two", "answer 2"]
        self.room.cut(name, 1)
        self.assertEqual(texts(name), ["One", "Two", "answer 2"])
        self.say("Three", name)
        self.assertEqual([m["role"] for m in self.asked[-1]], ["system", "user", "assistant", "user"])      # the two sides still take turns
        with self.assertRaises(CommandError):                    # it went on since then
            self.room.cut(name, 0, back=True)
        name = self.say("One")
        self.say("Two", name)
        full = texts(name)
        self.room.cut(name, 2, after=True)
        self.assertEqual(texts(name), full[:2])
        self.room.cut(name, 0, back=True)
        self.assertEqual(texts(name), full)
        self.room.cut(name, 0, after=True)                       # all of it
        self.assertEqual(texts(name), [])
        self.assertEqual(self.say("Anew", name), name)
        for wrong in (-1, 9):
            with self.assertRaises(CommandError):
                self.room.cut(name, wrong)
        self.room.working = True
        with self.assertRaises(CommandError):
            self.room.cut(name, 0)
        self.room.working = False
        private = PrivateRoom()
        private.entries = [{"who": "you", "text": "a"}, {"who": "model", "text": "b"}]
        private.cut(1)
        private.cut(0, back=True)
        private.cut(0, after=True)
        self.assertEqual(private.entries, [])
        private.fire()
        with self.assertRaises(CommandError):                    # wiping also wipes what Undo knew
            private.cut(0, back=True)

    def test_two_conversations_stay_apart(self):
        first, second = self.say("One"), self.say("Two")
        self.say("One more", first)
        self.assertEqual(len(self.room.view(first)["talk"]["entries"]), 4)
        self.assertEqual(len(self.room.view(second)["talk"]["entries"]), 2)
        self.assertNotIn("Two", str(self.asked[2]))

    def test_answer_again(self):
        name = self.say("Hello")
        self.room.again(name, "big")
        self.room.thread.join(10)
        self.assertEqual([e["text"] for e in self.room.view(name)["talk"]["entries"]], ["Hello", "answer 2"])

    def test_words_put_in_its_mouth(self):
        name = self.say("Which colour is the sky?")
        self.room.edit(name, 1, "The sky is green.")
        self.say("Why?", name)
        self.assertEqual(self.asked[1][2], {"role": "assistant", "content": "The sky is green."})
        self.assertTrue(TalkRoom().view(name)["talk"]["entries"][1]["edited"])

    def test_a_changed_question_is_answered_again(self):
        name = self.say("One")
        self.say("Two", name)
        self.room.edit(name, 0, "Uno", "big")
        self.room.thread.join(10)
        self.assertEqual([e["text"] for e in self.room.view(name)["talk"]["entries"]], ["Uno", "answer 3"])

    def notes(self, *answers):
        """The model's answers in JSON when it is asked about the memory. Every other question gets a normal answer."""
        answers = list(answers)

        def reply(messages, schema=None, **_):
            if not schema:
                return self.reply(messages)
            self.asked.append(messages)
            self.room._from_model("stream", {"part": "reply", "text": "this must not be shown"})
            return mock.Mock(text=answers.pop(0))
        self.room.models.chat = reply
        return answers

    def test_remember_and_forget(self):
        self.room.set_memory(["Likes tea.", "Has a red bike."])
        self.notes('{"add": ["The cat is called Biscuit."], "remove": []}', '{"add": [], "remove": [2, 9]}')
        name = self.say("Remember that my cat is called Biscuit")
        self.assertEqual(self.room.memory(), ["Likes tea.", "Has a red bike.", "The cat is called Biscuit."])
        self.assertIn("Biscuit", self.asked[1][0]["content"])                                      # the answer knows it already
        self.say("Please forget my bike", name)
        self.assertEqual(self.room.memory(), ["Likes tea.", "The cat is called Biscuit."])
        entries = TalkRoom().view(name)["talk"]["entries"]
        self.assertEqual((entries[1]["memory"]["added"], entries[3]["memory"]["removed"]), (["The cat is called Biscuit."], ["Has a red bike."]))
        self.assertNotIn("must not be shown", str(entries))

    def test_it_only_makes_notes_by_itself_when_the_button_is_on(self):
        left = self.notes('{"add": ["Works as a baker."], "remove": []}')
        self.say("I work as a baker")
        self.say("Do you remember what I do?")                   # a question, not an order
        self.assertEqual((self.room.memory(), len(left)), ([], 1))
        self.say("I work as a baker", notes=True)
        self.assertEqual(self.room.memory(), ["Works as a baker."])

    def test_search_only_goes_out_when_asked(self):
        self.room.set_memory(["Secret fact."])
        with mock.patch.object(web_search, "look_up", return_value=([{"title": "Cup final", "address": "https://a.example/x", "text": "They won 2-1.", "date": ""}], [])) as look:
            self.say("Who won the cup?")
            look.assert_not_called()
            self.notes('{"searches": [{"where": "news", "words": "cup final"}]}')
            name = self.say("Who won the cup?", search=True)
            look.assert_called_once_with([("news", "cup final")])
            self.assertNotIn("Secret", str(self.asked[-2]))                                        # the memory stays out of the search
            self.assertIn("They won 2-1.", self.asked[-1][-1]["content"])
            self.assertTrue(self.asked[-1][-1]["content"].endswith("Who won the cup?"))
            self.assertEqual(self.room.view(name)["talk"]["entries"][1]["search"]["sources"][0]["title"], "Cup final")
            self.say("Read https://b.example/page.", search=True)
            look.assert_called_with([("page", "https://b.example/page")])
        self.say("Thanks", name)
        self.assertNotIn("They won", str(self.asked[-1]))

    def test_searches_from_a_model_that_keeps_to_no_schema(self):
        with mock.patch.object(web_search, "look_up", return_value=([], [])) as look:
            self.notes('Here you are:\n```json\n{"searches": [{"where": "facts", "words": "moon"}]}\n```')
            self.say("Tell me about the moon", search=True)
            look.assert_called_with([("facts", "moon")])
            for odd in ("No idea", "{}", '{"searches": [3]}'):
                self.notes(odd)
                entry = self.room.view(self.say("Tell me about the moon", search=True))["talk"]["entries"][1]
                look.assert_called_with([("news", "Tell me about the moon"), ("facts", "Tell me about the moon")])
                self.assertEqual(entry["search"]["words"], ["Tell me about the moon"])      # and it is not named twice

    def test_a_failed_search_still_gives_an_answer(self):
        self.notes('{"searches": [{"where": "facts", "words": "moon"}]}')
        with mock.patch.object(web_search, "look_up", return_value=([], ["No connection."])):
            entry = self.room.view(self.say("Tell me about the moon", search=True))["talk"]["entries"][1]
        self.assertEqual((entry["search"]["problem"], entry["text"][:6]), ("No connection.", "answer"))

    def connected(self, *replies):
        """A chat with one connector, and a model that says these things: a text, or {tool: its input} for calls."""
        row = {"key": "mcp-0000000a", "name": "Notes", "state": "ready", "tools": [{"name": "find", "description": "Finds a note"}], "always": []}
        self.used, left, room = [], list(replies), self.room
        room.connectors = Connectors(folder=config.TALKS_DIR)
        room.connectors.rows = [row]
        room.connectors.call = lambda r, tool, values, stop=None: (self.used.append((tool["name"], values)), ("The key is under the mat.", True))[1]
        room.models.count_tokens, room.models.key = lambda *_, **__: 100, "big"
        self.addCleanup(setattr, room.models, "key", None)

        def chat(messages, extra=None, **_):
            self.asked.append(messages)
            self.told = extra
            said = left.pop(0)
            if isinstance(said, str):
                room._from_model("stream", {"part": "reply", "text": said})
                return Reply(said)
            return Reply("", calls=[{"id": "c1", "name": extra["tools"][0]["function"]["name"] if k == "find" else k, "arguments": v if isinstance(v, str) else json.dumps(v)} for k, v in said.items()])
        room.models.chat = chat
        return row

    def answer(self, text, verdict):
        name = self.room.send(text, "big", tools=["mcp-0000000a"])["id"]
        for _ in range(200):
            calls = self.room.view(name)["talk"]["entries"][1].get("calls", [])
            if calls and calls[-1]["state"] == "asking":
                self.room.allow("an older one", "always")
                self.assertEqual(self.used, [])
                self.room.allow(calls[-1]["id"], verdict) if verdict else self.room.halt()
                break
            time.sleep(0.01)
        self.room.thread.join(10)
        return self.room.view(name)["talk"]["entries"][1]

    def test_a_connector_is_used_only_when_allowed(self):
        row = self.connected({"find": {"words": "key"}}, "It is under the mat.")
        entry = self.answer("Where is the key?", "once")
        self.assertEqual((self.used, entry["text"], entry["calls"][0]["state"], row["always"]), ([("find", {"words": "key"})], "It is under the mat.", "done", []))
        self.assertEqual([m["role"] for m in self.asked[-1][-2:]], ["assistant", "tool"])
        self.assertIn("under the mat", self.asked[-1][-1]["content"])

    def test_no_means_no(self):
        self.connected({"find": {}}, "Then I cannot say.")
        entry = self.answer("Where is the key?", "no")
        self.assertEqual((self.used, entry["calls"][0]["state"], entry["text"]), ([], "refused", "Then I cannot say."))
        self.assertIn("did not allow", self.asked[-1][-1]["content"])

    def test_stop_while_it_asks(self):
        self.connected({"find": {}}, "Never said.")
        entry = self.answer("Where is the key?", "")
        self.assertEqual((self.used, entry["note"], entry["calls"][0]["state"], len(self.asked)), ([], "Stopped.", "refused", 1))

    def test_always_is_remembered_and_nonsense_is_survived(self):
        row = self.connected({"find": "not json"}, {"no_such_tool": {}}, {"find": {"a": 1}}, "Done.")
        row["always"] = ["find"]
        self.room.send("Go", "big", tools=["mcp-0000000a"])
        self.room.thread.join(10)
        self.assertEqual((len(self.used), self.room.entries[-1]["text"]), (1, "Done."))

    def test_it_does_not_call_for_ever(self):
        row = self.connected(*[{"find": {}}] * self.room.ROUNDS, "Enough.")
        row["always"] = ["find"]
        self.room.send("Go", "big", tools=["mcp-0000000a"])
        self.room.thread.join(10)
        self.assertEqual((len(self.used), self.told["tool_choice"], self.room.entries[-1]["text"]), (self.room.ROUNDS, "none", "Enough."))

    def test_connectors_that_are_off_are_not_mentioned(self):
        self.connected("Hello.")
        self.room.models.chat = self.reply
        self.say("Hello")
        self.assertNotIn("find", str(self.asked[-1]))

    def test_it_says_when_it_did_not_search(self):
        self.notes('{"searches": []}')
        with mock.patch.object(web_search, "look_up") as look:
            entry = self.room.view(self.say("Hello", search=True))["talk"]["entries"][1]
        look.assert_not_called()
        self.assertEqual((entry["search"]["words"], "nothing to look up" in entry["search"]["problem"]), ([], True))
        self.assertNotIn("found nothing", str(self.asked[-1]))

    def test_compact_goes_on_in_a_new_chat(self):
        name = self.say("My first question " + "x" * 9000)
        self.say("The last one", name)
        self.room.models.chat = lambda messages, **_: (self.asked.append(messages), mock.Mock(text="It was about x."))[1]
        new = self.room.compact(name, "big")["id"]
        self.room.thread.join(10)
        entries = TalkRoom().view(new)["talk"]["entries"]
        self.assertEqual([e["text"] for e in entries], ["It was about x.", "The last one", "answer 2"])
        self.assertEqual(len(TalkRoom().view(name)["talk"]["entries"]), 4)                         # the old one is untouched
        self.room.models.chat = self.reply
        self.say("Go on", new)
        self.assertIn("It was about x.", self.asked[-1][1]["content"])

    def test_a_compact_that_fails_leaves_only_the_old_chat(self):
        name = self.say("One")
        self.say("Two", name)
        self.room.models.chat = mock.Mock(side_effect=ModelError("broken"))
        self.room.compact(name, "big")
        self.room.thread.join(10)
        self.assertEqual([t["id"] for t in self.room.list()], [name])
        self.assertFalse(self.room.working)

    def full(self):
        name = self.say("My dog is called Rufus. " + "a" * 1000)
        for letter in "bcdefgh":
            with mock.patch.object(self.room, "_fits_after_summing_up", return_value=False):
                try:
                    self.say(letter * 30000, name)
                except CommandError:
                    return name
        self.fail("It never got full.")

    def settle(self):
        end = time.monotonic() + 30
        while (self.room.queue or self.room.working) and time.monotonic() < end:
            time.sleep(0.05)
        self.assertFalse(self.room.queue or self.room.working)

    def test_a_message_to_a_full_chat_goes_on_in_a_new_part(self):
        name = self.full()
        before = self.room.view(name)["talk"]["entries"]
        self.room.models.chat = lambda messages, **_: (self.asked.append(messages), mock.Mock(text="The dog is Rufus." if "Sum up" in str(messages) else "Rufus."))[1]
        new = self.room.send("What is my dog called? " + "z" * 30000, "big", name)["id"]
        self.assertNotEqual(new, name)
        self.settle()
        entries = self.room.view(new)["talk"]["entries"]
        self.assertTrue(entries[0]["summary"])
        self.assertEqual(entries[-2]["text"][:22], "What is my dog called?")
        self.assertIn("The dog is Rufus.", str(self.asked[-1]))
        self.assertEqual(self.room.view(name)["talk"]["entries"], before, "the old part is untouched")

    def test_a_message_is_not_lost_when_summing_up_fails(self):
        name = self.full()
        self.room.models.chat = mock.Mock(side_effect=ModelError("broken"))
        self.room.send("What is my dog called? " + "z" * 30000, "big", name)
        self.settle()
        self.assertEqual([t["id"] for t in self.room.list()], [name])
        last = self.room.view(name)["talk"]["entries"][-2:]
        self.assertEqual(last[0]["text"][:22], "What is my dog called?")
        self.assertIn("could not be summed up", last[1]["note"])

    def test_what_never_fits_is_refused_at_once(self):
        name = self.full()
        with self.assertRaises(CommandError):
            self.room.send("z" * 2_000_000, "big", name)
        self.assertEqual(len(self.room.list()), 1)
        self.room.working = True
        with self.assertRaises(CommandError):                    # the model is busy: nothing is begun behind the user's back
            self.room.send("z" * 30000, "big", name)
        self.room.working = False

    def test_it_says_why_an_answer_was_stopped(self):
        """FOUND: an answer that went round in circles just ended, and a card that makes a model write only @@@@ looked like a broken Curlicue."""
        for text, thinking, told in (("@" * 1300, "", "graphics card"), ("", "G G " * 400, "graphics card"), ("The dog ran home. " * 80, "", "other words"), ("All good.", "", None)):
            def chat(messages, **_):
                reply = Reply(text)
                reply.thinking, reply.finish = thinking, "loop" if told else "stop"
                return reply
            self.room.models.chat = chat
            entry = self.room.view(self.say("Hello"))["talk"]["entries"][-1]
            self.assertIn(told, entry["note"]) if told else self.assertNotIn("note", entry)

    def test_a_full_chat_takes_no_more_but_can_be_compacted(self):
        self.room._fits_after_summing_up = lambda *_: False
        name = self.say("a" * 1000)
        for letter in "bcdefgh":
            try:
                self.say(letter * 30000, name)
            except CommandError as error:
                self.assertIn("Compact", str(error))
                break
        else:
            self.fail("It never got full.")
        used, choice = self.room.view(name)["used"], self.room.choices()[0]
        self.assertTrue(choice["room"] * 0.6 < used["tokens"] <= choice["room"])
        self.assertAlmostEqual(sum(n for _, n in used["parts"]), used["tokens"], delta=5)
        self.room.models.chat = lambda messages, **_: (self.asked.append(messages), mock.Mock(text="Letters."))[1]
        new = self.room.compact(name, "big")["id"]
        self.room.thread.join(10)
        self.assertLess(self.room.view(new)["used"]["tokens"], 9000)

    def test_a_smaller_model_gets_the_newest_part(self):
        self.room.models.key, self.room.models.count_tokens = "big", lambda messages, _: sum(len(m["content"]) for m in messages) // 3
        self.room._check_room = lambda *_: None
        name, limit = self.say("a" * 1000), config.MODELS["big"].context - config.REPLY_ROOM["big"]
        for letter in "bcdefgh":
            self.say(letter * 30000, name)
        self.assertLess(sum(len(m["content"]) for m in self.asked[-1]) // 3, limit)
        self.assertTrue(self.room.view(name)["talk"]["entries"][-1]["dropped"])

    def test_what_had_to_go_is_looked_up_again(self):
        self.room.models.key, self.room.models.count_tokens = "big", lambda messages, _: sum(len(m["content"]) for m in messages) // 3
        self.room._check_room = lambda *_: None
        name = self.say("My sister Ada has a parrot called Biscuit, and the vet is Doctor Lind.")
        for letter in "bcdefgh":
            self.say(f"{letter} " * 15000, name)
        self.say("What is the parrot of my sister called?", name)
        last, limit = self.asked[-1], config.MODELS["big"].context - config.REPLY_ROOM["big"]
        self.assertNotIn("Biscuit", "".join(m["content"] for m in last[:-1]))
        self.assertIn("Biscuit", last[-1]["content"])
        self.assertIn("does not fit in your memory", last[-1]["content"])
        self.assertLess(sum(len(m["content"]) for m in last) // 3, limit)
        starts = []
        for n in range(4):                                       # the beginning stays the same for a while, so it is not read again each time
            self.say(f"Short question {n}", name)
            starts.append(self.asked[-1][1]["content"][:20])
        self.assertLessEqual(len(set(starts)), 2)

    def test_details_from_before_a_summary_are_looked_up(self):
        name = self.say("My sister Ada has a parrot called Biscuit, and the vet is Doctor Lind.")
        self.say("Thanks", name)
        self.room.models.chat = lambda messages, **_: (self.asked.append(messages), mock.Mock(text="They talked about a family."))[1]
        new = self.room.compact(name, "big")["id"]
        self.room.thread.join(10)
        talk = self.room._load(new)
        self.room.open, self.room.entries, self.room.gone = talk, [talk["entries"][0], {"who": "you", "text": "What is the parrot of my sister called?"}, {"who": "model", "text": ""}], []
        self.assertIn("Biscuit", self.room._earlier())
        self.room.entries[1]["text"] = "Write a poem about the sea"
        self.assertEqual(self.room._earlier(), "")

    def slowly(self):
        """The model waits until the test lets it answer."""
        go = threading.Semaphore(0)

        def reply(messages, **_):
            go.acquire(timeout=10)
            return self.reply(messages)
        self.room.models.chat = reply
        return go

    def until(self, true):
        end = time.time() + 30
        while not true():
            self.assertLess(time.time(), end, "It took too long.")
            time.sleep(0.02)

    def test_messages_wait_for_their_turn(self):
        go = self.slowly()
        first = self.room.send("One", "big")["id"]
        self.room.send("Two", "big", first)
        other = self.room.send("Three", "big")["id"]
        gone = self.room.send("Four", "big", other)["id"]
        self.assertEqual({t["id"]: t["state"] for t in self.room.list()}, {first: "running", other: "queued"})
        waiting = self.room.view(gone)["queued"]
        self.assertEqual([q["text"] for q in waiting], ["Three", "Four"])
        self.room.unqueue(waiting[1]["key"])
        for _ in range(3):
            go.release()
        self.until(lambda: not self.room.queue and not self.room.working and len(self.asked) == 3)
        self.assertEqual([e["text"] for e in self.room.view(first)["talk"]["entries"]], ["One", "answer 1", "Two", "answer 2"])
        self.assertEqual([e["text"] for e in self.room.view(other)["talk"]["entries"]], ["Three", "answer 3"])
        self.assertEqual({t["state"] for t in self.room.list()}, {""})

    def test_a_message_also_waits_for_the_other_sections(self):
        busy = mock.Mock(working=True, queue=[])
        self.room.others = [busy]
        name = self.room.send("After the picture", "big")["id"]
        time.sleep(0.5)
        self.assertEqual(self.room.list()[0]["state"], "queued")
        busy.working = False
        self.until(lambda: self.asked and not self.room.working)
        self.assertEqual(len(self.room.view(name)["talk"]["entries"]), 2)

    def test_closing_keeps_what_was_waiting(self):
        go = self.slowly()
        name = self.room.send("One", "big")["id"]
        self.room.send("Two", "big", name)
        go.release()
        self.room.close()
        entries = TalkRoom().view(name)["talk"]["entries"]
        self.assertEqual((entries[2]["text"], len(entries)), ("Two", 4))

    def test_a_note_that_goes_wrong_does_not_spoil_the_answer(self):
        self.notes("no JSON at all")
        name = self.say("Remember my name")
        entry = self.room.view(name)["talk"]["entries"][1]
        self.assertTrue(entry["memory"]["problem"] and entry["text"].startswith("answer"))

    def test_copy_search_and_pin(self):
        name = self.say("Bananas and pears")
        self.say("Cherries", name)
        other = self.room.branch(name, 1)["id"]
        self.assertEqual((len(self.room.view(other)["talk"]["entries"]), len(self.room.view(name)["talk"]["entries"])), (2, 4))
        self.assertEqual([r["id"] for r in self.room.search("cherries PEARS")], [name])
        self.room.pin(name, True)
        self.assertEqual(self.room.list()[0]["id"], name)

    def test_files_and_instructions(self):
        self.room.set_instructions("Answer in rhyme.")
        self.say("What does this do?", files=[{"name": "a.py", "text": "print(1)"}])
        self.assertIn("Answer in rhyme.", self.asked[0][0]["content"])
        self.assertIn("File a.py:\n```\nprint(1)\n```", self.asked[0][1]["content"])
        with self.assertRaises(CommandError):
            self.room.send("Too much", "big", files=[{"name": "b.txt", "text": "x" * 500_000}])

    def test_another_model_describes_pictures(self):
        blind = next(c["key"] for c in self.room.choices() if not c["sees"])
        eye = next(c["key"] for c in self.room.choices() if c["sees"])
        with self.assertRaises(CommandError):                    # no model file is there, so none can describe it
            self.room.send("What is this?", blind, images=[PICTURE])
        loaded, asked = [], []

        def answer(messages, **_):
            asked.append(messages)
            self.room._from_model("stream", {"part": "reply", "text": "words"})
            return Reply(" A red fox. ")
        self.room.models.load, self.room.models.chat = lambda key, **_: loaded.append(key), answer
        with mock.patch("harness.room.eyes", lambda: [eye]):
            name = self.room.send("What is this?", blind, images=[PICTURE, PICTURE])["id"]
            self.room.thread.join(10)
            mine, its = self.room.view(name)["talk"]["entries"]
            self.assertEqual((loaded[0], loaded[-1], len(asked)), (eye, blind, 3))
            self.assertEqual((mine["seen"]["told"], len(mine["images"]), its["text"]), (["A red fox."] * 2, 1, "words"))      # the description is no answer
            self.assertIn("What is this?", str(asked[0]))
            self.assertIn("described it to you:\nA red fox.", asked[2][-1]["content"])
            self.assertNotIn("base64", str(asked[2]))
            self.room.again(name, blind)
            self.room.thread.join(10)
            self.assertEqual(len(asked), 4)                      # described only once
            self.room.edit(name, 0, "Which colour?", blind)
            self.room.thread.join(10)
            self.assertIn("Which colour?", str(asked[4]))        # but again for another question

    def test_several_pictures(self):
        sees = next(c["key"] for c in self.room.choices() if c["sees"])
        self.room.send("Compare them", sees, images=[PICTURE, PICTURE])
        self.room.thread.join(10)
        self.assertEqual(str(self.asked[-1][-1]).count("base64"), 2)
        for bad in ([PICTURE] * 9, ["https://example.com/a.png"], [7]):
            with self.assertRaises(CommandError):
                self.room.send("x", sees, images=bad)

    def test_rename_and_delete(self):
        name = self.say("Hello")
        self.room.rename(name, "  My   chat ")
        self.assertEqual(self.room.list()[0]["title"], "My chat")
        self.room.delete(name)
        self.assertEqual((self.room.list(), [r["title"] for r in self.room.deleted()]), ([], ["My chat"]))
        self.room.restore(name)
        self.assertEqual(([r["title"] for r in self.room.list()], self.room.deleted()), (["My chat"], []))
        self.room.delete(name)
        gone = config.TALKS_DIR / "deleted" / f"{name}.json"
        os.utime(gone, (0, 0))
        self.assertEqual((self.room.deleted(), gone.exists()), ([], False))      # for good after 30 days
        for bad in (name, "../../config", "..\\x"):
            with self.assertRaises(CommandError):
                self.room.view(bad)

    def test_pictures(self):
        self.say("What is this?", image=PICTURE)
        self.assertEqual(self.asked[0][1]["content"][0]["image_url"]["url"], PICTURE)
        for model, image in (("small", PICTURE), ("big", "https://example.com/a.png")):
            with self.assertRaises(CommandError):
                self.room.send("What is this?", model, image=image)

    def test_a_long_conversation_loses_its_oldest_part(self):
        entries = [{"who": who, "text": f"{i} " + "x" * 9000} for i in range(12) for who in ("you", "model")] + [{"who": "you", "text": "the last question"}]
        sent = self.room._messages(entries, "big")
        self.assertEqual((sent[0]["role"], sent[1]["role"], sent[-1]["content"]), ("system", "user", "the last question"))
        self.assertLess(sum(len(m["content"]) for m in sent), config.MODELS["big"].context * 2 + 1000)

    def test_one_section_at_a_time(self):
        fun = PrivateRoom()
        self.room.others = [fun]
        fun.working = True
        with self.assertRaises(CommandError):
            self.room.check_free()
        self.room.send("Hello", "big")
        time.sleep(0.4)
        self.assertEqual((self.asked, len(self.room.queue)), ([], 1))
        self.room.close()


class Pictures(unittest.TestCase):
    def test_make_two_and_delete_one(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(config, "PICTURES_DIR", Path(folder)):
            room, seeds = ImageRoom(), []

            def paint(prompt, output, *_, seed=0, **__):
                seeds.append(seed)
                output = output.with_name(f"{seed}.png") if output.exists() else output
                output.write_bytes(b"x")
                return {"seconds": 1}
            room.models.make_image = paint
            with mock.patch.object(config.PictureModel, "ready", lambda _: True):
                room.make("a lighthouse", count=2, seed=5)
                room.thread.join(10)
            self.assertEqual((seeds, len(room.pictures()), room.problem, room.working), ([5, 6], 2, "", False))
            room.delete([room.pictures()[0]["name"]])
            self.assertEqual(len(room.pictures()), 1)
            for bad in ("../x.png", "nothing.png"):
                with self.assertRaises(CommandError):
                    room.data(bad)


class Listening(unittest.TestCase):
    def test_only_recordings_are_accepted(self):
        with mock.patch.object(voice, "ready", lambda: True), mock.patch.object(voice.subprocess, "run") as run:
            for bad in ("not base64!", "aGVsbG8gdGhlcmU=", None):
                with self.assertRaises(CommandError):
                    voice.listen(bad)
            run.assert_not_called()

    def test_the_recording_never_touches_the_drive(self):
        """And no path of the user is given to the program: it cannot open one with an ö in it."""
        recording = b"RIFF\0\0\0\0WAVEfmt "
        with tempfile.TemporaryDirectory(suffix="Jörg Иван") as folder, mock.patch.object(config, "VOICE_DIR", Path(folder)), mock.patch.object(config, "WHISPER_MODEL", Path(folder) / "listen.bin"), \
                mock.patch.object(voice, "ready", lambda: True), mock.patch.object(voice.subprocess, "run", return_value=mock.Mock(returncode=0, stdout=b" Hello there.\n [BLANK_AUDIO]\n")) as run:
            self.assertEqual(voice.listen(base64.b64encode(recording).decode()), "Hello there.")
            command, how = run.call_args.args[0], run.call_args.kwargs
            self.assertEqual((how["input"], how["cwd"]), (recording, Path(folder)))
            self.assertTrue(" ".join(command[1:]).isascii(), command)
            self.assertIn("-of", command)                        # without it nothing comes back
            run.return_value.stdout = b"\n[00:00:00.000 --> 00:00:04.000]   Hello there.\n[00:00:04.000 --> 00:00:06.000]   [BLANK_AUDIO]\n[01:02:03.500 --> 01:02:09.000]   Good bye.\n"
            self.assertEqual(voice.listen(base64.b64encode(recording).decode(), times=True), [[0, "Hello there."], [3723, "Good bye."]])
            self.assertEqual(list(Path(folder).glob("*")), [])


if __name__ == "__main__":
    unittest.main()
