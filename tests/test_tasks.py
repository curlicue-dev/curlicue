"""Planned tasks: when they run, what they may do, how they give way, and what they tell. The model is made up, and nothing goes online."""
import json
import tempfile
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import tasks
from harness.files import CommandError
from harness.models import ModelError, Stopped
from harness.room import Room
from harness.tasks import Tasks, check_when, next_time

stamp = lambda *when: datetime(*when).timestamp()
NOON = stamp(2027, 3, 3, 12, 0)                              # a Wednesday
SOON = {"kind": "every", "minutes": 60}


def say(text="", *calls):
    return Bag(text=text, calls=[{"id": f"c{n}", "name": name, "arguments": json.dumps(values)} for n, (name, values) in enumerate(calls)], speed=9)


class Model:
    """Says what is in its list, one after the other."""
    def __init__(self, catalogue, *says):
        self.catalogue, self.says, self.heard, self.loaded, self.hold = catalogue, list(says), [], [], None

    def load(self, key, stop=None):
        self.loaded.append(key)

    def unload(self):
        self.loaded.append(None)

    def count_tokens(self, messages, thinking=False, tools=None):
        return sum(len(str(m["content"])) for m in messages) // 4

    def chat(self, messages, stop=None, **more):
        self.heard.append((json.loads(json.dumps(messages)), more))
        if self.hold:
            self.hold.set()
            stop.wait(10)
            raise Stopped()
        answer = self.says.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class When(unittest.TestCase):
    def test_days_and_hours(self):
        plan = {"kind": "days", "time": "07:30", "days": [0, 2]}
        self.assertEqual(next_time(plan, NOON), stamp(2027, 3, 8, 7, 30))        # the next Monday, because today's has passed
        self.assertEqual(next_time(plan, stamp(2027, 3, 3, 7, 0)), stamp(2027, 3, 3, 7, 30))
        self.assertEqual(next_time({"kind": "every", "minutes": 90}, NOON), NOON + 5400)
        self.assertEqual(next_time({"kind": "once", "at": NOON + 5}, NOON), NOON + 5)
        self.assertIsNone(next_time({"kind": "once", "at": NOON}, NOON))

    def test_the_last_day_of_a_short_month(self):
        plan = {"kind": "month", "time": "09:00", "day": 31}
        self.assertEqual(next_time(plan, stamp(2027, 2, 1, 0, 0)), stamp(2027, 2, 28, 9, 0))
        self.assertEqual(next_time(plan, stamp(2026, 12, 31, 10, 0)), stamp(2027, 1, 31, 9, 0))

    def test_the_clock_stays_the_same_through_a_year(self):
        after, plan = NOON, {"kind": "days", "time": "07:30", "days": list(range(7))}
        for _ in range(370):                                     # also when the clocks change, wherever this runs
            after = next_time(plan, after)
            self.assertEqual(datetime.fromtimestamp(after).strftime("%H:%M"), "07:30")

    def test_what_is_refused(self):
        for bad in ({}, {"kind": "every", "minutes": 1}, {"kind": "days", "time": "25:00", "days": [1]}, {"kind": "days", "time": "08:00", "days": []}, {"kind": "once", "at": NOON - 1},
                    {"kind": "month", "time": "08:00", "day": 40}, {"kind": "every", "minutes": "x"}, {"kind": "hourly"}):
            with self.subTest(bad), self.assertRaises(CommandError):
                check_when(bad, NOON)
        self.assertEqual(check_when({"kind": "days", "time": "08:00", "days": [3, 3, 9, 1], "more": 1}, NOON), {"kind": "days", "time": "08:00", "days": [1, 3]})


class TasksTest(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        good, plain = self.box / "good.gguf", self.box / "plain.gguf"
        good.write_bytes(b"x")
        plain.write_bytes(b"x")
        models = {"good": config.Model("good", "Good", good, 32768, chat_about="x"), "plain": config.Model("plain", "Plain", plain, 32768, chat_about="x")}
        for change in (mock.patch.object(config, "MODELS", models), mock.patch.object(tasks, "_uses_tools", lambda path, when: Path(path).name == "good.gguf")):
            change.start()
            self.addCleanup(change.stop)
        self.notes, self.box_models = [], models
        self.room = self.make()

    def make(self, *says, links=None):
        room = Tasks(lambda _: None, None, links, lambda *words: self.notes.append(words), self.box / "data", self.box / "files")
        room.models = Model(self.box_models, *says)
        self.addCleanup(room.shut)
        return room

    def plan(self, room=None, **more):
        return (room or self.room).save({"name": "News", "prompt": "Find news", "model": "good", "when": SOON, "uses": [], **more})["id"]

    def finish(self, room=None):
        self.assertTrue((room or self.room)._join(10))

    def test_a_run_from_start_to_finish(self):
        self.room.models.says = [say("", ("write_file", {"name": "log.csv", "text": "a,1"})), say("", ("write_file", {"name": "log.csv", "text": "b,2", "add": True}), ("read_file", {"name": "log.csv"})), say("**Two** [rows](https://a.example)")]
        key = self.plan(uses=["files"])
        self.room.run(key)
        self.finish()
        run = self.room.tasks[0]["runs"][0]
        self.assertEqual((run["state"], run["text"], len(run["steps"])), ("done", "**Two** [rows](https://a.example)", 3))
        self.assertEqual((self.room.folder(key) / "log.csv").read_text(), "a,1\nb,2")
        self.assertIn("a,1\nb,2", self.room.models.heard[-1][0][-1]["content"])
        self.assertEqual(self.notes, [("News", "Two rows")])     # without the signs of Markdown
        self.assertIsNone(self.room.models.loaded[-1])           # the memory is given back
        self.assertEqual(self.make().tasks[0]["runs"][0]["text"], run["text"])      # and it is all there next time

    def test_only_the_tools_that_were_switched_on(self):
        self.room.models.says = [say("", ("web_search", {"words": "x"}), ("open_page", {"address": "https://example.com"})), say("ok")]
        with mock.patch.object(tasks.web_search, "look_up", side_effect=AssertionError("went online")), mock.patch.object(tasks.Surfer, "open", side_effect=AssertionError("went online")):
            self.room.run(self.plan(uses=["files"]))
            self.finish()
        messages, more = self.room.models.heard[-1]
        self.assertEqual({t["function"]["name"] for t in more["extra"]["tools"]}, {"list_files", "read_file", "write_file"})
        self.assertTrue(all("no tool with that name" in m["content"] for m in messages if m["role"] == "tool"))

    def test_files_stay_in_their_folder(self):
        key = self.plan()
        for name in ("../a.txt", "C:/a.txt", "sub/a.txt", "a.exe", "con.txt", ".hidden.txt", "a.txt:b.txt", ""):
            with self.subTest(name), self.assertRaises(CommandError):
                self.room._own({"id": key}, "write_file", {"name": name, "text": "x"}, None, 1000)

    def test_a_reminder_needs_no_model(self):
        self.room.run(self.plan(model="", prompt="Water the plants", name="Plants"))
        self.finish()
        self.assertEqual((self.notes, self.room.models.loaded), ([("Plants", "Water the plants")], []))

    def test_nothing_new_is_not_told(self):
        self.room.models.says = [say("The price is 5"), say("**NOTHING NEW**.")]
        key = self.plan(tell="news")
        for _ in range(2):
            self.room.run(key)
            self.finish()
        self.assertEqual([r["state"] for r in self.room.tasks[0]["runs"]], ["done", "same"])
        self.assertEqual(len(self.notes), 1)
        self.assertIn("The price is 5", self.room.models.heard[1][0][1]["content"])      # it can compare

    def test_a_failure_is_told_and_the_next_run_stays_planned(self):
        self.room.models.says = [ModelError("Memory ran out")]
        self.plan()
        self.room.tasks[0]["next"] = 5
        self.room.look(now=time.time())
        self.finish()
        self.assertEqual((self.room.tasks[0]["runs"][0]["state"], self.notes), ("failed", [("News did not work", "Memory ran out")]))
        self.assertGreater(self.room.tasks[0]["next"], time.time())

    def test_a_missed_one_runs_once(self):
        self.room.models.says = [say("one"), say("two")]
        self.plan()
        self.room.tasks[0]["next"] = time.time() - 9 * 86400
        self.room.look()
        self.finish()
        self.room.look()
        self.finish()
        self.assertEqual(len(self.room.tasks[0]["runs"]), 1)

    def test_it_waits_for_quiet(self):
        self.room.models.says = [say("done")]
        other = Room()
        self.room.others, other.working = [other], True
        self.plan()
        self.room.tasks[0]["next"], now = 5, time.time()
        self.room.look(now)
        other.working = False
        self.room.look(now + 30)
        self.assertFalse(self.room.tasks[0]["runs"])             # the user may only be reading the answer
        self.room.look(now + 61)
        self.finish()
        self.assertEqual(self.room.tasks[0]["runs"][0]["state"], "done")

    def test_it_makes_room_and_begins_again(self):
        self.room.models.hold = holding = threading.Event()
        other = Room()
        other.others = [self.room]
        self.room.run(self.plan())
        self.assertTrue(holding.wait(10))
        other.check_free()                                       # the user sends a message: no error, and the model is free
        self.assertEqual((self.room.working, self.room.tasks[0]["runs"], self.room.tasks[0]["again"], self.notes), (False, [], True, []))
        self.room.models.hold, self.room.models.says = None, [say("done")]
        self.room.look(time.time() + 61)
        self.finish()
        self.assertEqual((self.room.tasks[0]["runs"][0]["state"], self.room.tasks[0]["again"]), ("done", False))

    def test_stop(self):
        self.room.models.hold = holding = threading.Event()
        key = self.plan()
        self.room.run(key)
        holding.wait(10)
        for refused in (lambda: self.room.delete(key), lambda: self.plan(id=key), lambda: self.room.run(key)):
            with self.assertRaises(CommandError):
                refused()
        self.room.halt()
        self.finish()
        self.assertEqual((self.room.tasks[0]["runs"][0]["state"], self.notes), ("stopped", []))
        self.assertFalse(self.room.tasks[0]["again"])

    def test_it_ends_after_too_long(self):
        self.room.models.hold = threading.Event()
        with mock.patch.object(tasks, "LONGEST", 0.3):
            self.room.run(self.plan())
            self.finish()
        self.assertEqual(self.room.tasks[0]["runs"][0]["state"], "stopped")
        self.assertEqual(len(self.notes), 1)

    def test_connectors_only_with_what_is_always_allowed(self):
        row, used = {"key": "home", "name": "Home", "state": "ready", "always": ["read"]}, []
        links = Bag(rows=[row], functions=lambda uses: ([{"type": "function", "function": {"name": n}} for n in ("home_read", "home_wipe")], {"home_read": (row, {"name": "read"}), "home_wipe": (row, {"name": "wipe"})}),
                    allowed=lambda r, tool: tool["name"] in r["always"], call=lambda r, tool, values, stop: (used.append(tool["name"]) or "21 degrees", True))
        room = self.make(say("", ("home_read", {}), ("home_wipe", {})), say("It is 21"), links=links)
        room.run(self.plan(room, uses=["home"]))
        self.finish(room)
        self.assertEqual(used, ["read"])
        self.assertEqual([t["function"]["name"] for t in room.models.heard[0][1]["extra"]["tools"]], ["home_read"])

    def test_long_answers_make_room(self):
        self.room.models.says = [*(say("", ("read_file", {"name": "big.txt"})) for _ in range(12)), say("done")]
        key = self.plan(uses=["files"])
        self.room.folder(key).mkdir(parents=True)
        (self.room.folder(key) / "big.txt").write_text("word " * 20000)
        self.room.run(key)
        self.finish()
        self.assertEqual(self.room.tasks[0]["runs"][0]["state"], "done")
        self.assertTrue(all(self.room.models.count_tokens(m) < 32768 for m, _ in self.room.models.heard))

    def test_it_never_goes_on_for_ever(self):
        self.room.models.says = [say("still", ("list_files", {})) for _ in range(tasks.ROUNDS + 1)]
        self.room.run(self.plan(uses=["files"]))
        self.finish()
        self.assertEqual(self.room.models.heard[-1][1]["extra"]["tool_choice"], "none")

    def test_what_cannot_be_saved(self):
        for bad in ({"prompt": " "}, {"model": "nobody"}, {"model": "plain", "uses": ["search"]}, {"when": {}}, {"id": "gone"}):
            with self.subTest(bad), self.assertRaises(CommandError):
                self.plan(**bad)
        self.plan(uses=["act", "nonsense"])
        self.assertEqual(self.room.tasks[0]["uses"], ["act", "browse"])

    def test_switch_and_delete(self):
        key = self.plan()
        self.room.switch(key, False)
        self.assertEqual((self.room.any_on(), self.room.tasks[0]["next"]), (False, None))
        self.room.switch(key, True)
        self.assertTrue(self.room.any_on())
        self.room.delete(key)
        self.assertEqual(self.make().tasks, [])

    def test_a_damaged_list_is_kept_aside(self):
        self.plan()
        self.room.file.write_text("{oh", "utf-8")
        self.assertEqual(self.make().tasks, [])
        self.assertTrue(self.room.file.with_suffix(".damaged").exists())

    def test_a_run_that_was_cut_off_by_the_computer(self):
        self.plan()
        self.room.tasks[0]["runs"] = [{"id": "a", "start": 5, "end": None, "state": "running", "text": "", "steps": []}]
        self.room._save()
        self.assertEqual(self.make().tasks[0]["runs"][0]["state"], "failed")


if __name__ == "__main__":
    unittest.main()
