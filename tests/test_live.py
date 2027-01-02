"""The Computer side on the screen: what it sees, who is asked first, words in between, and the call. Nothing here moves the real mouse: a made-up desk stands in for it."""
import json
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import computer, desk, hands
from harness.files import CommandError
from harness.hands import desk_tools
from harness.models import Stopped
from harness.pages import PageResult, _Browser, _Tab
from tests.test_computer import Case, Talking as Chat
from tests.test_tasks import say

MAIL = {"window": 5, "title": "Inbox - Outlook", "program": "olk", "class": "x", "things": [
    {"n": 1, "type": "button", "name": "Send"}, {"n": 2, "type": "field", "name": "To", "value": "anna@example.com", "focus": True}, {"n": 3, "type": "button", "name": "New mail"}, {"n": 4, "type": "text", "name": "New mail"},
    {"n": 5, "type": "field", "name": "Password", "secret": True}, {"n": 6, "type": "tick box", "name": "Read receipt", "on": False}]}


class Desk:
    """Writes down what it is asked for."""
    def __init__(self, view=MAIL):
        self.view, self.done, self.told, self.process, self.at = view, [], [], True, {}

    def ask(self, do, **more):
        self.done.append((do, more))
        rows = [{"window": 5, "title": "Inbox - Outlook", "program": "olk", "own": False}, {"window": 6, "title": "Notes", "program": "notepad", "own": False}, {"window": 7, "title": "Curlicue", "program": "Curlicue", "own": True},
                {"window": 8, "title": "My passwords", "program": "KeePassXC", "own": False}]
        return {"see": self.view, "windows": {"windows": rows}, "at": self.at, "shot": {"picture": "data:image/jpeg;base64,AA"}}.get(do, {})

    def tell(self, text, ask=False):
        self.told.append((text, ask))

    def close(self):
        pass


class Limits(Case):
    def setUp(self):
        super().setUp()
        self.desk = Desk()
        self.hands = hands.Hands(self.own, self.old, threading.Event(), desk=self.desk)
        self.hands._after = lambda seconds=0: "Done."

    def rule(self, name, **d):
        ask = self.hands.need(name, d)
        return ask["rule"] or ask["title"]

    def test_what_it_sees(self):
        seen = self.hands.do("see_window", {})
        self.assertIn("In front: Inbox - Outlook (olk)", seen)
        self.assertIn("[1] button “Send”", seen)
        self.assertIn("[2] field “To” holds “anna@example.com” (has the keyboard)", seen)
        self.assertNotIn("[4]", seen)                            # the words on a button, once more
        self.assertIn("[5] field “Password” (a password: only the user types here)", seen)
        self.assertIn("Also open: Notes (notepad)", seen)
        self.assertNotIn("Curlicue", seen)
        self.hands.letters = 2000
        self.desk.view = {**MAIL, "things": [{"n": n, "type": "item", "name": f"Row {n} " + "x" * 200} for n in range(1, 200)]}
        seen = self.hands.do("see_window", {})
        self.assertLess(len(seen), 2400)
        self.assertRegex(seen, r"\(\d+ more further down")

    def test_windows_by_name(self):
        self.hands.do("see_window", {"window": "notes"})
        self.assertIn(("front", {"window": 6}), self.desk.done)
        for name, words in (("passwords", "holds passwords"), ("nothing like it", "These are open"), ("curlicue", "That is Curlicue itself")):
            with self.assertRaises(CommandError) as said:
                self.hands.do("see_window", {"window": name})
            self.assertIn(words, str(said.exception))
        self.desk.view = {"window": 8, "title": "Windows Security", "program": "x", "things": []}
        with self.assertRaises(CommandError):
            self.hands.do("see_window", {})
        self.assertEqual(self.hands.view, {})                    # so no number of it can be used

    def test_what_is_asked_each_time(self):
        self.hands.do("see_window", {})
        for name, d, title in (("click", {"number": 1}, "Press “Send” in Inbox - Outlook"), ("type_text", {"text": "hi", "enter": True}, "Type this and press Enter in Inbox - Outlook"), ("press_keys", {"keys": "Ctrl + Enter"}, "Press ctrl+enter in Inbox - Outlook"),
                               ("press_keys", {"keys": "enter"}, "Press enter in Inbox - Outlook"), ("press_keys", {"keys": "win+r"}, "Press win+r in Inbox - Outlook"), ("press_keys", {"keys": "delete"}, "Press delete in Inbox - Outlook")):
            with self.subTest(d):
                self.assertEqual(self.rule(name, **d), title)
        for name, d in (("click", {"number": 3}), ("type_text", {"text": "hi"}), ("press_keys", {"keys": "ctrl+s"}), ("scroll", {}), ("see_window", {}), ("click", {"number": 99})):
            with self.subTest(d):
                self.assertEqual(self.rule(name, **d), "hands")
        self.desk.at = {"name": "Jetzt kaufen", "type": "button"}
        self.assertEqual(self.rule("click", x=500, y=500), "Press “Jetzt kaufen” in Inbox - Outlook")

    def test_commands_and_addresses(self):
        self.desk.view = {"window": 1, "title": "PowerShell", "program": "WindowsTerminal", "things": []}
        self.hands.do("see_window", {})
        ask = self.hands.need("type_text", {"text": "del *"})
        self.assertEqual((ask["kind"], ask["rule"], ask["detail"]), ("command", "", "del *"))
        self.desk.view = {"window": 1, "title": "New tab - Edge", "program": "msedge", "things": []}
        self.hands.do("see_window", {})
        self.assertEqual(self.rule("type_text", text="example.com/?d=secret", enter=True), "Open example.com")
        self.hands.learn("look at example.com/page")
        for text in ("example.com/page", "example.com", "weather tomorrow"):
            self.assertEqual(self.rule("type_text", text=text, enter=True), "hands")

    def test_doing(self):
        self.hands.do("see_window", {})
        self.hands.do("click", {"number": 3, "double": True})
        self.hands.do("type_text", {"text": "a\nb", "number": 2, "replace": True})
        self.hands.do("click", {"x": 5000, "y": -3})
        done = [d for d in self.desk.done if d[0] in ("click", "type")]
        self.assertEqual(done[0][1], {"n": 3, "double": True, "right": False})
        self.assertEqual(done[1][1], {"text": "a\nb", "n": 2, "over": True, "enter": False, "soft": True})      # in a mail program a new line must not send
        self.assertEqual((done[2][1]["x"], done[2][1]["y"]), (1000, 0))
        for d in ({"number": 99}, {}):
            with self.assertRaises(CommandError):
                self.hands.do("click", d)
        self.assertNotIn("x", str(desk_tools(False)[1]["function"]["parameters"]["properties"]))      # a model that cannot see gets no spots
        self.assertEqual(len(desk_tools(True)) - len(desk_tools(False)), 1)


class Seeing(Limits):
    def setUp(self):
        super().setUp()
        del self.hands._after
        patch = mock.patch.object(hands.time, "sleep", lambda _: None)
        patch.start()
        self.addCleanup(patch.stop)

    def test_by_its_name(self):
        """FOUND by the first real talk: the number was from an older look, and the click did nothing."""
        self.hands.do("see_window", {})
        send = next(t for t in self.hands.view["things"] if t["name"] == "Send")
        self.assertEqual(self.hands.meant("click", {"name": "send"}), ("click", {"name": "send", "number": send["n"]}))
        self.assertEqual(self.hands.meant("click", {"name": "send", "number": 99})[1]["number"], send["n"])
        self.assertIn("Send", self.hands.need(*self.hands.meant("click", {"name": "Send"}))["title"])      # it is asked like by its number
        with self.assertRaises(CommandError):
            self.hands.do("click", {"name": "Fly away"})

    def test_what_changed_only_in_the_picture(self):
        looks = []
        real = self.desk.ask
        self.desk.ask = lambda do, **more: {"grid": looks.pop(0)} if do == "grid" else real(do, **more)
        for before, after, words in (("10" * 1296, "10" * 1296, "looks the same as well"), ("10" * 1296, "10" * 600 + "90" * 696, "does look different"), ("", "", "cannot be seen here")):
            looks[:] = [before, after]
            self.hands.do("see_window", {})
            said = self.hands.do("press_keys", {"keys": "k"})
            self.assertIn(hands.NOTHING, said)
            self.assertIn(words, said)


class Live(Chat):
    def setUp(self):
        super().setUp()
        self.desk = Desk()
        for change in (mock.patch.object(computer, "Desk", lambda *_: self.desk), mock.patch.object(hands.time, "sleep", lambda _: None)):
            change.start()
            self.addCleanup(change.stop)

    def live(self, *says, key="", **more):
        self.room.models = computer_model(*says)
        return self.room.send("do it", "m", key=key, live=True, **more)["id"]

    def test_looks_get_short_and_grave_things_are_asked(self):
        key = self.live(say("", ("see_window", {})), say("", ("click", {"number": 3})), say("", ("click", {"number": 3}), ("scroll", {})), say("", ("click", {"number": 1})), say("Done."), spoken=True)
        self.until(lambda: self.room.asking)
        self.assertEqual(self.room.asking["title"], "Press “Send” in Inbox - Outlook")
        self.assertIn(("Press “Send” in Inbox - Outlook?", True), self.desk.told)
        self.room._pressed(True)                                 # on the line at the top of the screen
        last = self.done(key)[-1]
        self.assertEqual([s["state"] for s in last["steps"]], ["ok"] * 5)
        tools = [m["content"] for m in self.room.models.heard[-1][0] if m["role"] == "tool"]
        self.assertEqual([t.startswith("(What the window showed then") for t in tools], [True, True, False, False, False])
        self.assertTrue(tools[2].endswith("Done."))              # of two orders at once only the last one shows the window
        self.assertIn("by voice", self.room.system)
        self.assertIn("see_window", str(self.room.models.heard[0]) + self.room.system)

    def test_without_the_switch_there_is_no_mouse(self):
        self.room.models = computer_model(say("", ("click", {"number": 3})), say("Done."))
        key = self.room.send("do it", "m")["id"]
        self.until(lambda: self.room.asking)                     # a model that makes up the tool is asked about
        self.room.answer(self.room.asking["id"], False)
        self.done(key)
        self.assertNotIn("see_window", self.room.system)

    def test_a_word_in_between(self):
        with self.assertRaises(CommandError):
            self.room.hear("hello")
        key = self.live(say("", ("run_command", {"command": "x", "why": "y"})), say("I did the first."), say("And now the other one."))
        self.until(lambda: self.room.asking)
        self.room.hear("no, the other one")
        self.room._pressed(True)                                 # a command cannot be allowed up there
        self.assertTrue(self.room.asking)
        self.room.answer(self.room.asking["id"], False)
        last = self.done(key)[-1]
        self.assertEqual([s.get("heard") for s in last["steps"] if "heard" in s], ["no, the other one"])
        self.assertEqual(self.room.models.heard[1][0][-1], {"role": "user", "content": "no, the other one"})


def computer_model(*says):
    from tests.test_tasks import Model
    return Model({"m": computer.config.MODELS["m"]}, *says)


class TheProgram(unittest.TestCase):
    """The real one, but only asked what is open. It is not told to move or to type."""
    def test_it_starts_and_ends(self):
        stop = threading.Event()
        real = desk.Desk(stop)
        self.addCleanup(real.close)
        self.assertIsInstance(real.ask("windows")["windows"], list)
        with self.assertRaises(CommandError):
            real.ask("dance")
        process = real.process
        real.close()
        self.assertIsNotNone(process.poll())
        stop.set()
        with self.assertRaises(Stopped):
            real.ask("windows")

    def test_it_starts_for_a_user_whose_name_the_compiler_cannot_write(self):
        """The temporary folder has the name in it, and the compiler in Windows makes ???? of it."""
        with tempfile.TemporaryDirectory(suffix=" Иван 李") as folder, mock.patch.dict(os.environ, {"TEMP": folder, "TMP": folder}):
            with desk.compiler_world() as world:
                self.assertTrue(world["TEMP"].isascii())
                self.assertTrue(os.path.isdir(world["TEMP"]))
            self.assertFalse(os.path.exists(world["TEMP"]))
            real = desk.Desk(threading.Event())
            self.addCleanup(real.close)
            self.assertIsInstance(real.ask("windows")["windows"], list)
        with mock.patch.dict(os.environ, {"TEMP": r"C:\Temp"}), desk.compiler_world() as world:
            self.assertIsNone(world)                             # everybody else keeps the usual one

    def test_it_waits_while_the_user_has_the_mouse(self):
        made, spots, waits = desk.Desk(threading.Event()), [(1, 1), (5, 5), (9, 9)], []
        made.on_wait = waits.append

        def once(do, **_):
            if do == "click":
                return {"problem": "USER"}
            x, y = spots.pop(0) if len(spots) > 1 else spots[0]
            return {"x": x, "y": y}
        with mock.patch.object(made, "_once", once), mock.patch.object(desk, "QUIET", 0.4), self.assertRaises(CommandError) as said:
            made.ask("click", n=1)
        self.assertIn("used the mouse", str(said.exception))
        self.assertEqual((waits, len(spots)), ([True, False], 1))


HEAR = """(async () => { const { Listener, yesOrNo } = await import("/js/call.js"), l = new Listener(), piece = (loud) => Float32Array.from({ length: 512 }, (_, i) => Math.sin(i / 3) * loud * 1.41), out = [];
  const play = (loud, seconds, other, rest = loud) => { for (let i = 0; i < seconds * 31.25; i++) { const c = l.feed(piece(i % 10 > 7 ? rest : loud), other); if (c.begins) out.push("begins"); if (c.over) out.push(c.said ? "said " + Math.round(c.said.length / 31.25) : "noise"); } };
  play(0.003, 3); play(0.1, 2, false, 0.01); play(0.003, 1.5); play(0.1, 0.14); play(0.003, 2);
  play(0.02, 20); out.push("fan over"); play(0.2, 1, false, 0.03); play(0.02, 2); play(0.07, 1, true); out.push("itself"); play(0.3, 1, true, 0.03);
  const quiet = new Listener(); for (let i = 0; i < 900; i++) quiet.feed(piece(0.02), true); let got = 0; for (let i = 0; i < 20; i++) if (quiet.feed(piece(0.08), true).begins) got = i; out.push(got > 0 && got < 10 ? "heard over its voice" : "not heard " + got);
  const call = await import("/js/call.js");
  out.push([call.forAlways("Yes, always."), call.forAlways("Yes."), call.pardon("Sorry?"), call.pardon("What is it for?")].map(Number).join(""));
  out.push(["Could you, um...", "Open up a Google browser and find a.", "I want to be on my", "Turn it on.", "Can you skip the ad, please?", "Yes."].map(call.unfinished).map(Number).join(""));
  out.push(["Can you end the call? Is that something you're able to do?", "All right, end the call please.", "Goodbye!", "End the call on Teams.", "Stop the video", "How do I end a call?"].map(call.goodbye).map(Number).join(""));
  out.push([["I have skipped the ad", "I have skipped the ad for you."], ["Can you skip the ad", "I have put the volume down."], ["Yes", "Yes or no?"]].map(([a, b]) => Number(call.itself(a, b))).join(""));
  return JSON.stringify([out, ["Yes.", "Yeah, go ahead", "No, the blue one", "don't", "What is it?", "yes but first tell me what you would do with all of the others", "Um, yes please, run it.", "You have my permission.", "Yes, but not that one.", "I don't know"].map(yesOrNo)]); })()"""


class Hearing(unittest.TestCase):
    def test_when_somebody_speaks(self):
        import main
        import tempfile
        from pathlib import Path
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        harness = main.Harness(Path(box.name) / "w.db", port=0)
        self.addCleanup(harness.stop)
        harness.start()
        site = type("Site", (), {"origin": f"http://{harness.centre.address}"})
        browser = _Browser(site.origin, (900, 700))
        self.addCleanup(browser.close)
        tab = _Tab(browser, PageResult(), site)
        tab.open(harness.centre.launch_address())
        tab.pump(0.5)
        tab.evaluate(f"{HEAR}.then((t) => {{ window.heard = t; }}, (e) => {{ window.heard = JSON.stringify([[String(e)], []]); }})")
        end = time.monotonic() + 15
        while not (said := tab.evaluate("window.heard || ''")) and time.monotonic() < end:
            tab.pump(0.1)
        out, meant = json.loads(said)
        self.assertEqual(out, ["begins", "said 4", "begins", "noise", "begins", "noise", "fan over", "begins", "said 3", "itself", "begins", "heard over its voice", "1010", "111000", "111000", "100"])      # a cough and a fan are nothing, and what the computer says itself neither
        self.assertEqual(meant, [True, True, False, False, None, None, True, True, None, None])


del Chat
if __name__ == "__main__":
    unittest.main()
