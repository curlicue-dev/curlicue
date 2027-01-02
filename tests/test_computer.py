"""The Computer side: what a model may do on this computer, who is asked first, and taking changes back. The model is made up and works in a folder of its own."""
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import computer, hands
from harness.computer import Computer
from harness.files import CommandError, real
from harness.hands import Hands, closed, take_back
from harness.models import ModelError, Reply
from tests.test_tasks import Model, say


class Case(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = real(box.name)
        self.own, self.docs, self.old = self.box / "own", self.box / "Documents", self.box / "old"
        self.own.mkdir()
        self.docs.mkdir()
        for target, name, new in ((hands, "folders", lambda: {"Documents": self.docs}), (hands, "recycle", self.throw), (hands, "closed", lambda place, write=False: "" if place.name != "locked.txt" else "it is locked")):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.thrown = []

    def throw(self, paths):
        for p in paths:
            self.thrown.append(p)
            p.unlink()


class Places(unittest.TestCase):
    def test_what_stays_closed(self):
        home = real(Path.home())
        for place in (home / ".ssh" / "id_rsa", home / "AppData" / "Roaming" / "x.txt", home / "Documents" / ".env", home / "Documents" / "bank.kdbx", home.parent / "Somebody" / "x.txt", config.DATA_DIR / "x.json", home / ".gitconfig"):
            with self.subTest(place):
                self.assertTrue(closed(real(place)))
        self.assertEqual(closed(home / "Documents" / "letter.txt", True), "")
        for place in (Path(r"C:\Windows\System32\x.dll"), Path(r"C:\Program Files\x\y.exe"), home, Path("C:\\")):
            with self.subTest(place):
                self.assertTrue(closed(place, True))


class Doing(Case):
    def hands(self, **more):
        made = Hands(self.own, self.old, threading.Event(), **more)
        self.addCleanup(made.close)
        return made

    def test_paths(self):
        h = self.hands()
        self.assertEqual(h.path("a.txt"), self.own / "a.txt")
        self.assertEqual(h.path("Documents/a.txt"), self.docs / "a.txt")
        for bad in (r"\\server\share\x", "C:x.txt", "a.txt:hidden", "con.txt", "a?b", r"\\?\C:\x"):
            with self.subTest(bad), self.assertRaises(CommandError):
                h.path(bad)
        with self.assertRaisesRegex(CommandError, "locked"):
            h.path("Documents/locked.txt")

    def test_who_is_asked(self):
        h = self.hands()
        (self.docs / "a.txt").write_text("one\ntwo\n")
        self.assertIsNone(h.need("write_file", {"path": "x.txt", "text": "hello"}))
        self.assertIsNone(h.need("look_in", {"folder": "Documents"}))
        asked = h.need("change_file", {"path": "Documents/a.txt", "old": "two", "new": "three"})
        self.assertEqual((asked["title"], asked["kind"]), ("Change Documents › a.txt", "diff"))
        self.assertIn("-two\n+three", asked["detail"])
        self.assertEqual(h.need("run_command", {"command": "Get-Date", "why": "The time"})["detail"], "Get-Date")
        self.assertEqual(h.need("to_bin", {"paths": ["Documents/a.txt"]})["rule"], "")      # asked each time
        self.assertTrue(h.need("move", {"moves": [{"from": "Documents/a.txt", "to": "Documents/b.txt"}]}))

    def test_made_up_addresses_after_it_saw_something(self):
        h = self.hands()
        h.learn("look at example.com/news please")
        self.assertIsNone(h.need("open_page", {"address": "https://other.org/?q=secret"}))      # it knows nothing yet
        h.do("look_in", {"folder": "."})
        self.assertIsNone(h.need("open_page", {"address": "example.com/news"}))
        self.assertIn("other.org", h.need("open_page", {"address": "https://other.org/?q=secret"})["title"])

    def test_files_and_back(self):
        h, a = self.hands(), self.docs / "a.txt"
        a.write_bytes(b"one\r\ntwo\r\n")
        h.do("change_file", {"path": str(a), "old": "two", "new": "zwei"})
        self.assertEqual(a.read_bytes(), b"one\r\nzwei\r\n")
        key = h.undo
        a.write_text("mine")
        with self.assertRaisesRegex(CommandError, "changed since"):
            take_back(self.old, key)
        a.write_bytes(b"one\r\nzwei\r\n")
        take_back(self.old, key)
        self.assertEqual(a.read_bytes(), b"one\r\ntwo\r\n")
        h.do("write_file", {"path": "Documents/new.txt", "text": "x"})
        take_back(self.old, h.undo)
        self.assertEqual(self.thrown, [self.docs / "new.txt"])
        h.do("move", {"moves": [{"from": "Documents/a.txt", "to": "Documents/deep/b.txt"}]})
        self.assertTrue((self.docs / "deep" / "b.txt").exists())
        take_back(self.old, h.undo)
        self.assertTrue(a.exists())
        with self.assertRaises(CommandError):
            take_back(self.old, "../../x")

    def test_move_never_writes_over_something(self):
        h = self.hands()
        for name in ("a.txt", "b.txt"):
            (self.docs / name).write_text(name)
        with self.assertRaisesRegex(CommandError, "already"):
            h.need("move", {"moves": [{"from": "Documents/a.txt", "to": "Documents/b.txt"}]})
        with self.assertRaisesRegex(CommandError, "has to stay"):
            h.need("to_bin", {"paths": ["Documents"]})

    def test_find_and_read(self):
        h = self.hands(letters=100)
        (self.docs / "tax 2026.txt").write_text("rent 900\n" + "x" * 300)
        self.assertIn("tax 2026.txt", h.do("find_files", {"words": "2026 tax"}))
        self.assertIn("line 1: rent 900", h.do("find_text", {"text": "RENT", "folder": "Documents"}))
        self.assertIn("Part 1 of 4", h.do("read_file", {"path": "Documents/tax 2026.txt"}))
        self.assertIn("Memory:", h.do("about_computer", {}))

    def test_short_names_for_places(self):
        self.assertEqual(self.hands().words("read_file", {"path": str(self.docs / "a.txt")}), "Reading Documents › a.txt")
        self.assertEqual(self.hands().words("read_file", {"path": "Documents/a.txt"}), "Reading Documents/a.txt")
        self.hands().words("to_bin", {"paths": [None, 5]})         # a model may send anything

    def test_what_is_opened(self):
        h, did = self.hands(), []
        (self.docs / "a.txt").write_text("x")
        with mock.patch.object(hands, "programs", lambda: [("Uninstall Paint", "u"), ("Paint 3D", "p3"), ("Paint", "p")]), mock.patch.object(hands.os, "startfile", did.append):
            for what in ("paint", "Documents/a.txt", "example.com/x"):
                self.assertTrue(h.need("open_for_user", {"what": what}))      # the user is always asked
                h.do("open_for_user", {"what": what})
            with self.assertRaisesRegex(CommandError, "no program"):
                h.need("open_for_user", {"what": "nonsense"})
        self.assertEqual(did, ["shell:AppsFolder\\p", str(self.docs / "a.txt"), "https://example.com/x"])

    def test_a_command(self):
        h = self.hands()
        self.assertIn("Grüße 42", h.do("run_command", {"command": "\"Grüße $(40+2)\"", "why": "x"}))
        self.assertIn("error code 3", h.do("run_command", {"command": "exit 3", "why": "x"}))
        with mock.patch.object(hands, "SLOWEST", 1):
            began = time.monotonic()
            self.assertIn("more than 1 seconds", h.do("run_command", {"command": "Start-Sleep 30", "why": "x"}))
            self.assertLess(time.monotonic() - began, 10)


class Reading(unittest.TestCase):
    def test_a_field_is_called_what_stands_beside_it(self):
        thing = lambda kind, name, x, y, w=300, h=30, **more: {"type": kind, "name": name, "x": x, "y": y, "w": w, "h": h, **more}
        things = [thing("text", "Subject:", 20, 64, 60, 20), thing("field", "", 90, 60), thing("text", "To", 20, 24, 60, 20), thing("field", "anna@example.com", 90, 20, value="anna@example.com"),
                  thing("text", "Your message *", 90, 100, 120, 18), thing("text area", "", 90, 120, 300, 200), thing("field", "Search", 90, 400), thing("field", "", 500, 400), thing("button", "", 90, 450)]
        hands.labelled(things)
        self.assertEqual([t["name"] for t in things if t["type"] != "text"], ["Subject", "To", "Your message", "Search", "", ""])
        self.assertTrue(all(t["label"] for t in things if t["type"] == "text"))      # so they are not listed as things of their own

    def test_nothing_is_typed_into_a_button(self):
        h = Hands(Path("."), Path("."), threading.Event(), desk=mock.Mock())
        h.view = {"title": "Mail", "things": [{"n": 1, "type": "button", "name": "Send"}, {"n": 2, "type": "field", "name": "Subject"}]}
        with self.assertRaisesRegex(CommandError, r"is a button.*\[2\] “Subject”"):
            h._type_text({"number": 1, "text": "Hello"})
        h.desk.ask.assert_not_called()

    def test_a_call_written_as_an_answer_is_not_shown(self):
        self.assertEqual(computer.CALL.sub("", "Saved.\n<tool_call>\n<function=press>\n</function>\n</tool_call>").strip(), "Saved.")
        self.assertEqual(computer.CALL.sub("", "<tool_call>\n<function=press>"), "")

    def test_the_tools_for_pages_and_windows_are_told_apart(self):
        h = mock.Mock(view={"title": "Mail"}, surfer=mock.Mock(tab=None))
        meant = lambda *a: hands.Hands.meant(h, *a)
        self.assertEqual(meant("press", {"number": 7}), ("click", {"number": 7}))
        self.assertEqual(meant("fill_in", {"number": 2, "text": "x"}), ("type_text", {"number": 2, "text": "x", "replace": True}))
        self.assertEqual(meant("press_keys", {"keys": "enter"}), ("press_keys", {"keys": "enter"}))
        h.surfer.tab = object()                                  # a page is open, so it can be meant
        self.assertEqual(meant("press", {"number": 7}), ("press", {"number": 7}))


class Talking(Case):
    def setUp(self):
        super().setUp()
        there = Bag(exists=lambda: True, stat=lambda: Bag(st_mtime=1))
        options = Bag(key="m", name="M", path=there, context=32_768, mmproj=None, chat_about="x", thinks=1000, effort="", efforts=(), native="")
        for target, name, new in ((config, "MODELS", {"m": options}), (computer, "_uses_tools", lambda *_: True), (computer.effort, "asked", lambda think, options: {})):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.room = Computer(folder=self.box / "chats", files=self.own, results=self.box / "tests.json")

    def ask(self, *says, text="do it", key=""):
        self.room.models = Model({"m": config.MODELS["m"]}, *says)
        return self.room.send(text, "m", key=key)["id"]

    def test_undo_without_an_open_chat_is_answered(self):
        for key in ("", "gone"):
            with self.assertRaises(computer.CommandError):
                self.room.undo(key, "x")

    def until(self, what):
        end = time.monotonic() + 10
        while not what():
            self.assertLess(time.monotonic(), end, self.room.view(self.room.now))
            time.sleep(0.01)

    def done(self, key):
        self.room.thread.join(10)
        return self.room.view(key)["chat"]["entries"]

    def test_step_by_step(self):
        key = self.ask(say("I will write it.", ("write_file", {"path": "note.txt", "text": "milk"})), say("It is in note.txt."))
        last = self.done(key)[-1]
        self.assertEqual((self.own / "note.txt").read_text(), "milk")
        self.assertEqual((last["text"], [s.get("say") or s["state"] for s in last["steps"]]), ("It is in note.txt.", ["I will write it.", "ok"]))
        self.assertEqual(self.room.how, "ready")
        self.assertEqual(self.room.chats()[0]["title"], "do it")
        self.room.undo(key, last["steps"][1]["undo"])
        self.assertTrue(self.thrown and self.room.view(key)["chat"]["entries"][-1]["steps"][1]["undone"])
        self.assertEqual(len(self.room.chats()), 1)              # it stays in the list
        self.ask(say("Fine."), text="thanks", key=key)           # it goes on, and knows what it did
        self.assertEqual(len(self.done(key)), 4)
        self.assertIn("the user took it back", str(self.room.models.heard[0][0]))

    def test_it_cannot_say_that_it_did_something_when_it_did_nothing(self):
        """FOUND by the first real talk: "I have skipped the ad for you", five times, and no tool was used."""
        key = self.ask(say("I have written the note for you."), say("", ("write_file", {"path": "note.txt", "text": "milk"})), say("The note is written."))
        last = self.done(key)[-1]
        self.assertEqual(last["text"], "The note is written.")
        self.assertNotIn("note", last)
        self.assertEqual([s for s in last["steps"] if s.get("say")], [])      # what was not true is not read out either
        self.assertIn("You have used no tool", str(self.room.models.heard[1][0]))
        last = self.done(self.ask(say("I'll take a look at the page now."), say("I've turned the volume down.")))[-1]
        self.assertEqual(last["note"], computer.UNTOUCHED)       # said again: then the app says it

    def test_what_counts_as_saying_that(self):
        room = self.room
        room.entries = [{"who": "model", "steps": []}]
        for text in ("I have skipped the ad for you.", "I've just lowered the volume slightly.", "I’ll select that one for you now.", "Let me try that.", "Sure! I'm going to close it now.", "I've noted that."):
            self.assertTrue(room._nothing_done(text), text)
        for text in ("It is 5 o'clock.", "I cannot move it.", "I have found four videos.", "Which one should I open?", "I'll open it once you have signed in.", "I have not closed it.", "You can close it yourself."):
            self.assertFalse(room._nothing_done(text), text)
        room.entries[0]["steps"] = [{"tool": "see_window", "state": "ok"}, {"tool": "click", "state": "bad"}]
        self.assertTrue(room._nothing_done("I have closed it."))
        room.entries[0]["steps"].append({"tool": "click", "state": "ok"})
        self.assertFalse(room._nothing_done("I have closed it."))

    def test_yes_for_the_chat_and_no(self):
        write = lambda n: say("", ("write_file", {"path": f"Documents/{n}.txt", "text": "x"}))
        key = self.ask(write(1), write(2), say("", ("to_bin", {"paths": ["Documents/1.txt"]})), say("Done."))
        self.until(lambda: self.room.asking)
        self.assertFalse((self.docs / "1.txt").exists())         # nothing happens before the answer
        self.assertEqual(self.room.view(key)["asking"]["title"], "Write Documents › 1.txt")
        with self.assertRaises(CommandError):
            self.room.answer("wrong", True)
        self.room.answer(self.room.asking["id"], True, always=True)
        self.until(lambda: self.room.asking)                     # the second one was not asked about, the bin is
        self.assertTrue((self.docs / "2.txt").exists())
        self.room.answer(self.room.asking["id"], False, note="keep it")
        last = self.done(key)[-1]
        self.assertEqual([s["state"] for s in last["steps"]], ["ok", "ok", "no"])
        self.assertTrue((self.docs / "1.txt").exists())
        self.assertIn("keep it", self.room.models.heard[-1][0][-1]["content"])

    def test_a_no_is_asked_once_and_said_by_the_app(self):
        """MEASURED: a model asked the same three times, and then said "sent successfully". What was not done must not depend on the model."""
        bin_ = say("", ("to_bin", {"paths": ["Documents/a.txt"]}))
        (self.docs / "a.txt").write_text("x")
        key = self.ask(bin_, bin_, say("All done, the file is gone."))
        self.until(lambda: self.room.asking)
        title = self.room.asking["title"]
        self.room.answer(self.room.asking["id"], False)
        last = self.done(key)[-1]                                # the second time it is not asked, so nothing waits
        self.assertEqual([s["state"] for s in last["steps"]], ["no", "no"])
        self.assertEqual(last["note"], f"You said no, so this was not done: {title}.")
        self.assertIn("no to exactly this", self.room.models.heard[-1][0][-1]["content"])

    def test_without_enter_the_words_are_still_typed(self):
        """MEASURED: a model typed every field with Enter, and after a no the mail stayed empty."""
        typed = []
        step, h = {}, mock.Mock(letters=5000, undo="", picture="", view={}, surfer=mock.Mock(tab=None))
        h.meant = lambda name, d: (name, d)
        h.words = lambda name, d: "Typing"
        h.need = lambda name, d: {"title": "Type this and press Enter", "rule": "", "kind": "text", "detail": ""} if d.get("enter") else {"title": "Use your mouse and keyboard", "rule": "hands"}
        self.room.now, self.room.allowed = "a" * 12, {"a" * 12: {"hands"}}      # allowed for the chat
        h.do = lambda name, d: typed.append(d) or "Done."
        self.room.chat = {"id": "a" * 12, "live": True, "entries": []}
        self.room.entries, self.room.refused, self.room.hands = [{"who": "model", "steps": []}], {}, None
        self.room._ask = lambda ask, step, stop: {"yes": False, "note": ""}
        said, _ = self.room._use("type_text", '{"text": "Hello", "number": 1, "enter": true}', h, threading.Event(), {})
        self.assertEqual(typed, [{"text": "Hello", "number": 1, "enter": False}])
        self.assertIn("without it", said)
        self.assertEqual(self.room.entries[-1]["steps"][-1]["state"], "ok")

    def test_stop_while_it_asks(self):
        key = self.ask(say("", ("run_command", {"command": "Get-Date", "why": "time"})))
        self.until(lambda: self.room.asking)
        self.room.halt()
        last = self.done(key)[-1]
        self.assertEqual((last["note"], last["steps"][0]["state"], self.room.asking), ("Stopped.", "stopped", None))

    def test_mistakes_of_the_model(self):
        key = self.ask(say("", ("nonsense", {})), say("", ("look_in", {})), say("", ("read_file", {"path": "gone.txt"})), *[say("", ("look_in", {"folder": "."}))] * 4, say("Sorry."))
        last = self.done(key)[-1]
        self.assertEqual([s["state"] for s in last["steps"]], ["bad", "bad", "ok", "ok", "ok"])
        self.assertIn("three times", self.room.models.heard[-1][0][-1]["content"])

    def test_it_ends_when_it_only_repeats_itself(self):
        """MEASURED with a small model: it called the same tool about forty times, and its last words were the call once more."""
        look = say("", ("look_in", {"folder": "."}))
        last = self.done(self.ask(*[look] * 6, say("<tool_call>\n<function=look_in>\n</function>\n</tool_call>")))[-1]
        self.assertEqual((len(last["steps"]), self.room.how), (3, "ready"))
        self.assertIn("could not finish", last["text"])
        self.assertEqual(self.room.models.heard[-1][1]["extra"]["tool_choice"], "none")

    def trial(self, chat):
        """Tests the one model there is, with a stand-in for it."""
        self.said, self.loaded = [], []
        self.room.tell = self.said.append
        self.room.models = Bag(key="m", load=lambda key, stop=None: self.loaded.append(key), unload=lambda: self.loaded.append(None), chat=chat, catalogue=config.MODELS)
        self.room.test(["m"])
        self.room.thread.join(20)
        return self.room.tests().get("m")

    def test_models_are_scored(self):
        score = self.trial(lambda *_, **__: Reply("I will do it", finish="stop", speed=9))
        self.assertEqual((score["of"], score["score"], score["speed"], self.loaded, self.room.working), (16, 0, 9, ["m", None], False))      # only talking about it is not doing it
        self.assertIsNone(self.room.view()["testing"])
        self.assertGreater(len({m["testing"]["doing"] for m in self.said if m.get("testing")}), 7)

    def test_a_model_that_fails_the_test_is_told_and_not_kept(self):
        def chat(*_, **__):
            raise ModelError("It stopped")
        self.assertIsNone(self.trial(chat))
        self.assertIn("It stopped", self.room.view()["problem"])
        for keys in ([], ["nobody"]):
            with self.assertRaises(CommandError):
                self.room.test(keys)

    def test_a_black_screen_is_said(self):
        with mock.patch.object(hands.subprocess, "run", lambda *_, **__: Bag(returncode=0, stdout="black\n")), self.assertRaisesRegex(CommandError, "off, or"):
            hands.screen()

    def test_chats_are_kept_and_deleted(self):
        key = self.ask(say("Hello."))
        self.done(key)
        again = Computer(folder=self.box / "chats", files=self.own, results=self.box / "tests.json")
        self.assertEqual(again.view(key)["chat"]["entries"][-1]["text"], "Hello.")
        again.delete(key)
        self.assertEqual(again.chats(), [])
        self.assertIsNone(again.view("../../x")["chat"])


if __name__ == "__main__":
    unittest.main()
