"""Whole jobs with the fake model. The engine, sandbox, tests and browser are all real."""
from types import SimpleNamespace
from unittest.mock import patch
import threading
import sqlite3
import contextlib
import dataclasses
import re
import shutil
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

from tests.quick import quick
from tests.helpers import config
from harness import pages, scheduler
from harness.commands import CommandError
from harness.engine import PHONE, AttemptFailed, Engine, add_tests, forgot_random, sort_out
from harness.files import Workspace
from harness.fake_model import STEPS, FakeModels, write
from harness.models import LowMemory
from harness.sandbox import sid_text, _icacls
from harness.snapshots import Snapshots
from harness.store import Store

PY_STEP = {"title": "Adder", "goal": "Make calc.py with an add function that adds two numbers.", "files": ["calc.py"], "depends": [], "role": "code",
           "test": "python", "interface": "calc.py: add(a, b) returns the sum", "must": ["add(2, 3) is 5"], "big": False}
PY_TEST = "import unittest\nfrom calc import add\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"


def test_script(messages, title):
    return write(messages[0]["content"].rpartition('<write path="')[2].split('"')[0], PY_TEST)


test_script.__test__ = False


def _remove(folder):
    data = Snapshots(folder).data
    shutil.rmtree(folder, ignore_errors=True)
    if data.exists():
        shutil.rmtree(data, onexc=lambda f, p, e: (Path(p).chmod(0o600), f(p)))


def setUpModule():
    """A run that was cut off leaves its folders behind. Nothing but these tests makes folders with that name."""
    for old in config.PROJECTS_DIR.glob("zz-test-job*"):
        with contextlib.suppress(FileNotFoundError):             # another group of these tests, which runs beside this one, was quicker
            if time.time() - old.stat().st_mtime > 3 * 3600:
                _remove(old)


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.jobs, self.folders = [], []
        self.engine = None

    def tearDown(self):
        if self.engine:
            self.engine.shut_down()
            self.engine.store.close()
        for job in self.jobs:
            shutil.rmtree(config.JOBS_DIR / job, ignore_errors=True)
        for folder in self.folders:
            _remove(folder)
        shutil.rmtree(self.temp, ignore_errors=True)

    def begin(self, scripts=None, delay=0.0):
        self.engine = Engine(Store(self.temp / "t.db"), FakeModels(scripts=scripts, delay=delay))
        self.engine.start()
        return self.engine

    def submit(self, text="zz test job", **options):
        job = self.engine.submit(text, **options)
        self.jobs.append(job)
        self.folders.append(Path(self.engine.current()["folder"]))
        return job

    def wait(self, *states, seconds=480):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            job = self.engine.current()
            if job["state"] in states:
                return job
            if job["state"] == "waiting" and "waiting" not in states:
                self.fail(job["waiting_for"])
            time.sleep(0.05)
        self.fail(f"still {self.engine.current()['state']}, wanted {states}")

    def kinds(self):
        return [e["kind"] for e in self.engine.store.events(self.jobs[-1])]


@quick
class Memory(EngineTest):
    def test_a_short_shortage_passes_by_itself(self):
        times = []

        def tests(messages, title):
            times.append(1)
            if len(times) < 3:
                raise LowMemory("Memory is nearly full. Close other apps, then press Resume.")
            return test_script(messages, title)
        with mock.patch("harness.engine.MEMORY_PAUSE", 0.05):
            self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": lambda m, t: write("calc.py", "def add(a, b):\n    return a + b") if len(m) == 2 else "<done>\nok\n</done>"})
            self.submit()
            self.wait("approval")
            self.engine.approve()
            job = self.wait("finished")
        self.assertEqual(sum("carries on by itself" in e["data"]["text"] for e in self.engine.store.events(job["id"], kinds=("warning",))), 1)

    def test_a_long_shortage_asks_the_user(self):
        def tests(messages, title):
            raise LowMemory("Memory is nearly full. Close other apps, then press Resume.")
        with mock.patch("harness.engine.MEMORY_PAUSE", 0.01):
            self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests})
            self.submit()
            self.wait("approval")
            self.engine.approve()
            self.assertIn("Close other apps", self.wait("waiting")["waiting_for"])


@quick
class FullDrive(EngineTest):
    def test_the_job_waits_and_goes_on(self):
        """FOUND by reading: with a full drive the halt could not be written down either. The worker ended, and the job said "working" until Curlicue was opened again."""
        full, tries = threading.Event(), []

        def tests(messages, title):
            tries.append(1)
            if len(tries) == 1:
                full.set()
            return test_script(messages, title)
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": lambda m, t: write("calc.py", "def add(a, b):\n    return a + b") if len(m) == 2 else "<done>\nok\n</done>"})
        store, real = self.engine.store, self.engine.store._run

        def run(sql, *values):
            if full.is_set() and not sql.startswith("SELECT"):
                raise sqlite3.OperationalError("database or disk is full")
            return real(sql, *values)
        with mock.patch("harness.engine.AGAIN", 0.05), mock.patch.object(store, "_run", run):
            self.submit()
            self.wait("approval")
            self.engine.approve()
            self.assertTrue(full.wait(20))
            time.sleep(0.5)
            self.assertTrue(self.engine.thread.is_alive())
            full.clear()
            job = self.wait("waiting")
            self.assertEqual(job["waiting_for"], "The drive is full, so nothing can be saved. Make some room, then press Resume.")
            self.engine.resume()
            self.wait("finished")


class OtherModels(EngineTest):
    def test_the_user_changes_the_models_while_it_runs(self):
        """The next reply already comes from the new model, in the middle of a step, and only this job has it."""
        other = "small"                                          # the second coder starts as another one, so nothing else brings it in
        asked = []

        def code(messages, title):
            asked.append(self.engine.models.key)
            if len(asked) == 1:
                self.engine.set_models({"coder": other, "nonsense": other})
                return write("calc.py", "def add(a, b):\n    return a - b")
            return write("calc.py", "def add(a, b):\n    return a + b") if len(asked) == 2 else "<done>\nok\n</done>"
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        usual = self.engine.cast.coder
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((asked[0], set(asked[1:])), (usual, {other}))
        self.assertEqual(job["models"], {"coder": other})
        self.assertEqual(scheduler.cast().coder, usual)
        self.assertEqual(sum("You changed the models. Writes the code:" in e["data"]["text"] for e in self.engine.store.events(job["id"], kinds=("note",))), 1)
        with self.assertRaises(CommandError):
            self.engine.set_models({"coder": "gone"})


@quick
class Line(EngineTest):
    def until(self, true, seconds=20):
        end = time.monotonic() + seconds
        while not true():
            self.assertLess(time.monotonic(), end, "It took too long.")
            time.sleep(0.05)

    def test_jobs_wait_for_their_turn(self):
        self.begin({"plan": {"steps": [PY_STEP]}})
        engine, now = self.engine, lambda: (self.engine.current() or {}).get("request")
        self.assertFalse(engine.busy())
        self.submit("zz first job")
        self.wait("approval")
        self.assertTrue(engine.busy())
        second, third, fourth = (engine.line_up(f"zz {n} job") for n in ("second", "third", "fourth"))
        gone = engine.unqueue(third)
        self.assertEqual((gone[0], engine.unqueue(third)), (1, None))
        back = engine.unqueue(second)
        engine.requeue(*back)
        self.assertEqual([q["request"] for q in Engine(Store(self.temp / "t.db"), FakeModels()).waiting], ["zz second job", "zz fourth job"])      # closing the app does not lose them
        time.sleep(1.5)
        self.assertEqual(now(), "zz first job")                  # it asks something, so it is still open
        engine.free = lambda: False                              # a picture is being made
        engine.close_job()
        time.sleep(1.5)
        self.assertIsNone(now())
        engine.free = lambda: True
        self.until(lambda: now() == "zz second job")
        self.folders.append(Path(engine.current()["folder"]))
        self.wait("approval")
        engine.store.update_job(engine.job_id, state="finished", finished=time.time())
        engine._poke()
        self.until(lambda: now() == "zz fourth job")
        self.folders.append(Path(engine.current()["folder"]))
        self.assertEqual(engine.waiting, [])
        with self.assertRaises(CommandError):
            engine.line_up("  ")


@quick
class SnakeJob(EngineTest):
    def test_snake_from_request_to_report(self):
        self.begin()
        self.submit("zz make a snake game")
        job = self.wait("approval")
        self.assertIn("Hitting a wall ends the game", [a["text"] for a in job["assumptions"]])
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual([s["state"] for s in self.engine.store.steps(job["id"])], ["passed", "passed"])
        self.assertEqual(job["report"]["tests"], {"passed": 9, "total": 9})
        kinds = self.kinds()
        for kind in ("tests_written", "tests_checked", "tests_run", "breakages", "looked", "picture", "snapshot", "report"):
            self.assertIn(kind, kinds)
        folder = Path(job["folder"])
        self.assertTrue((folder / "index.html").exists())
        # permissions are handed back at the end
        import subprocess
        listed = subprocess.run(["icacls", str(folder)], capture_output=True, text=True).stdout
        self.assertNotIn(sid_text(str(folder)), listed)
        # undo everything
        self.engine.undo(job["first_snapshot"])
        self.assertFalse((folder / "index.html").exists())


@quick
class Recovery(EngineTest):
    def test_fail_replan_give_up_and_skip(self):
        second = {**PY_STEP, "title": "Uses it", "goal": "Make more.py which uses the add function from calc.py twice.", "files": ["more.py"], "depends": [1]}
        self.begin({"plan": {"steps": [PY_STEP, second]}, "write_tests": test_script, "code": lambda m, t: "<done>\nfinished\n</done>"})
        self.submit(persistence="normal")
        self.wait("approval")
        self.engine.approve()
        job = self.wait("failed")
        first, second = self.engine.store.steps(job["id"])
        self.assertEqual((first["state"], first["attempts"], first["replans"], second["state"]), ("failed", 5, 2, "skipped"))
        self.assertEqual(len(job["report"]["failed"]), 2)

    def test_split_after_failures(self):
        a = {**PY_STEP, "title": "Part one", "goal": "Create the module calc.py containing only an adding function."}
        b = {**PY_STEP, "title": "Part two", "goal": "Write notes.txt that explains how adding works here.", "files": ["notes.py"], "depends": [1], "test": "none"}
        tries = {"n": 0}

        def code(messages, title):
            turn = sum(m["role"] == "assistant" for m in messages)
            if title == PY_STEP["title"]:
                return "<done>\nno\n</done>"
            path, body = ("calc.py", "def add(a, b):\n    return a + b") if title == "Part one" else ("notes.py", "# adding")
            return write(path, body) if turn == 0 else "<done>\nmade it\n</done>"
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code,
                    "replan": {"cause": "too much", "action": "split", "approach": "smaller", "interface": "", "must": [], "steps": [a, b]}})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        steps = {s["title"]: s for s in self.engine.store.steps(job["id"])}
        self.assertEqual([steps[t]["state"] for t in ("Adder", "Part one", "Part two")], ["passed"] * 3)
        self.assertEqual(steps["Part one"]["parent"], steps["Adder"]["id"])


@quick
class Control(EngineTest):
    def test_questions_edit_pause_stop_and_crash(self):
        self.begin({"filter_question": {"ask": True, "reason": "matters", "default": "walls"}, "plan": {"steps": [PY_STEP]}, "write_tests": test_script,
                    "code": lambda m, t: write("calc.py", "def add(a, b):\n    return a + b") if len(m) < 3 else "<done>\nok\n</done>"}, delay=0.004)
        self.submit()
        job = self.wait("asking")
        self.assertEqual(len(job["questions"]), 1)
        self.engine.answer({"0": "Yes, through walls"})
        # the fake asks the same question again; it must not be repeated to the user
        job = self.wait("approval")
        self.assertEqual(job["answers"][0]["answer"], "Yes, through walls")
        step = self.engine.store.steps(job["id"])[0]
        self.engine.edit_step(step["id"], {"title": "Adding machine"})
        self.assertEqual(self.engine.store.step(step["id"])["title"], "Adding machine")
        with self.assertRaises(CommandError):
            self.engine.resume()
        self.engine.approve()
        self.wait("working")
        self.engine.pause()
        self.wait("paused")
        self.engine.resume()
        self.wait("working")
        self.engine.stop_now()
        self.wait("stopped")
        # a second engine opens the same database, as after a crash
        self.engine.store.update_job(job["id"], state="working")
        self.engine.store.update_step(step["id"], state="running")
        self.engine.closing = True
        self.engine.thread.join(5)
        self.engine.store.close()
        old = self.engine
        self.engine = Engine(Store(self.temp / "t.db"), old.models)
        self.engine.start()
        job = self.wait("finished")
        self.assertEqual(self.engine.store.steps(job["id"])[0]["state"], "passed")
        # a message to a finished job starts it again
        self.engine.message("Thanks!")
        self.wait("working", "finishing")
        self.wait("finished")
        self.assertIn("say", self.kinds())


@quick
class Repeats(EngineTest):
    def test_the_final_check_sees_where_the_wishes_stand_in_the_code(self):
        """MEASURED: it saw only the names of the files, and called a file type missing that the program could read from the start."""
        with tempfile.TemporaryDirectory() as folder:
            space = Workspace(folder)
            space.write("rename.py", '"""Renames photos."""\n# @about Renames the holiday photos\nENDINGS = {".jpg", ".heic"}\n\ndef rename(photos):\n    return photos\n')
            space.write("tests/test_rename.py", "# holiday\n", allow_locked=True)
            said = Engine._in_the_code(SimpleNamespace(space=space), {"request": "Rename my holiday photos by date, HEIC and JPG too.", "brief": "A program that should rename photos."})
            self.assertIn('- heic: rename.py line 3: ENDINGS = {".jpg", ".heic"}', said)
            self.assertNotIn("holiday", said, "the note at the top of a file and the tests prove nothing")
            self.assertEqual(Engine._in_the_code(SimpleNamespace(space=space), {"request": "A game of chess", "brief": None}), "")

    def test_a_decision_against_the_request_is_turned_round(self):
        """FOUND by a real job: "by the date they were taken" became the date of the file, because "reading it requires other libraries"."""
        wrong, right = "The file date is used, as the other needs a library.", "As you asked: date they were taken"
        briefs = []
        self.begin({"understand": {"title": "Photos", "brief": "Renames photos.", "assumptions": ["Names use dashes.", wrong],
                                   "questions": [{"question": "Read the photo, or use the file date?", "default": "Use the file date.", "why": "x"}]},
                    "filter_question": lambda m, t: self.fail("It asked about what was just settled."),
                    "assumptions": {"against": [{"number": 2, "asked": "date they were taken"}, {"number": 1, "asked": "words that nobody said"}, {"number": 9, "asked": "photos"}]},
                    "plan": lambda messages, title: briefs.append(str(messages[-1]["content"])) or {"steps": [PY_STEP]}})
        self.submit("Rename my photos by the date they were taken")
        job = self.wait("approval")
        self.assertEqual([a["text"] for a in job["assumptions"]], ["Names use dashes.", right])
        self.assertIn(right, briefs[0])
        self.assertIn("def taken(path)", briefs[0])
        self.assertIn(f"This idea is wrong, do not follow it: {wrong}", briefs[0])

    def test_the_answer_to_a_question_that_nobody_was_asked_is_checked_too(self):
        """FOUND by a real job: the request named 10, 15 or 20 percent, and the default of a question let in any percentage. Plan, tests and code then contradicted each other."""
        wrong, briefs, seen = "Allow custom tip percentages.", [], []

        def against(messages, title):
            seen.append(str(messages[-1]["content"]))
            return {"against": []}                               # a small model notices it once in four times
        self.begin({"understand": {"title": "Tips", "brief": "Works out tips.", "assumptions": ["Amounts have two decimals."], "questions": [{"question": "Allow custom tip percentages?", "default": "", "why": "x"}]},
                    "filter_question": {"ask": False, "reason": "usual", "default": wrong}, "assumptions": against,
                    "plan": lambda messages, title: briefs.append(str(messages[-1]["content"])) or {"steps": [PY_STEP]}})
        self.submit("A tip calculator: I choose 10, 15 or 20 percent")
        job = self.wait("approval")
        self.assertEqual([a["text"] for a in job["assumptions"]], ["Amounts have two decimals.", "As you asked: 10, 15 or 20 percent"])
        self.assertEqual(len(seen), 2, "one short call for all of them")
        self.assertIn(f"This idea is wrong, do not follow it: {wrong}", briefs[0])

    def test_a_window_that_ends_in_errors_is_not_finished(self):
        """FOUND by a real job: all tests passed, the Agent said finished, and the first button always ended in an error."""
        shown = []

        def code(messages, title):
            said = messages[-1]["content"]
            window = "import tkinter as tk\n\ndef add(a, b):\n    return a + b\n\nif __name__ == '__main__':\n    root = tk.Tk()\n    tk.Button(root, text='Sum', command=lambda: print(%s)).pack()\n    root.mainloop()\n"
            if "every button pressed" in said:
                shown.append(said)
                return write("calc.py", window % "add(1, 2)")
            return write("calc.py", window % "add(1)") if len(messages) == 2 else "<done>\nok\n</done>"
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(len(shown), 1)
        self.assertIn("Pressing “Sum” gives an error: TypeError: add() missing 1 required positional argument", shown[0])
        self.assertIn("add(1, 2)", (Path(job["folder"]) / "calc.py").read_text())

    def test_a_fault_that_the_look_names_is_mended_even_if_it_says_ok(self):
        """FOUND by a real job: it named a message far away from its field, called the page ok, and nobody heard of it again."""
        asked, checks, fault, taste = [], [], "The word Required is far away from its field.", "It could be warmer."

        def look(messages, title):
            asked.append(str(messages[-1]["content"]))
            return {"seen": "a page", "verdict": "ok", "still": [], "problems": [fault, taste]}
        def check(messages, title):
            checks.append(str(messages[-1]["content"]))
            return {"checked": [{"fact": "It is 300 pixels below.", "true": True}, {"fact": "A matter of taste.", "true": False}]}
        self.begin({"look": look, "look_check": check})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        looked = [e["data"] for e in self.engine.store.events(job["id"], kinds=("looked",))]
        self.assertEqual([(e["verdict"], e["problems"]) for e in looked], [("fix", [fault]), ("ok", [fault, taste])], "it is worked on once, and not for ever")
        self.assertIn(fault, asked[1])
        self.assertNotIn("Measured in the page", asked[1], "the look judges with its own eyes")
        errors = [str(e["data"]) for e in self.engine.store.events(job["id"]) if "does not look right" in str(e["data"])]
        self.assertTrue(any(f"{fault} (Measured in the page: It is 300 pixels below.)" in e for e in errors), "the coder hears where it is")
        self.assertEqual(checks[0].count("image_url"), asked[0].count("image_url"), "the check sees what the look saw")

    def test_a_measured_fault_gets_one_more_turn_and_an_opinion_does_not(self):
        """FOUND by a real job: the repair after the first look made the page wider than a phone, and the last look only warned."""
        wide, taste = "On a phone (390 pixels wide) the page is wider than the screen.", "It could be warmer."

        def again(looks, measured=(), opinion=()):
            """Whether a step that was looked at so often before goes back to the coder, and what the user is told."""
            me, step = mock.MagicMock(), {"id": "s", "title": "Page", "goal": "", "summary": "", "looks": looks, "complaints": ["Nothing can be added."]}
            me._open_page.return_value = mock.MagicMock(unclear=list(measured), played=[], phone="", boxes="", text="", screenshots=["1.png"])
            me._pages_of.return_value, me.store.steps.return_value, me.store.events.return_value = ["index.html"], [], []
            me.ask_json.return_value = {"seen": "", "problems": list(opinion), "verdict": "fix" if opinion else "ok"}
            me.store.step.return_value = {"look_problem": "x"}
            with mock.patch("harness.engine.step_text", return_value=""):
                try:
                    Engine._phase_look(me, {"id": "j", "brief": ""}, step)
                    back = False
                except AttemptFailed:
                    back = True
            return back, [c.args[2]["text"] for c in me.store.event.call_args_list if c.args[1] == "warning"]
        self.assertEqual(again(1, [wide]), (True, []))
        for what in (again(2, [wide]), again(1, [], [taste])):      # the third look is the last one, whatever it finds
            self.assertEqual((what[0], len(what[1])), (False, 1), "and the user is told")
        self.assertEqual(again(1), (False, []))

    def test_looking_again_and_again_is_stopped(self):
        """A model that only looks gets told to act, and the attempt ends long before the command limit."""
        told = []

        def code(messages, title):
            told.append("no file has changed since" in messages[-1]["content"])
            if len(messages) == 2:                               # each attempt starts by making a wrong file
                return write("calc.py", "def add(a, b):\n    return a - b")
            if sum(told) >= 6:
                return write("calc.py", "def add(a, b):\n    return a + b") if told[-1] else "<done>\nok\n</done>"
            return '<read path="calc.py"/>'
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        step = self.engine.store.steps(job["id"])[0]
        self.assertEqual(step["state"], "passed")
        self.assertGreater(step["attempts"], 1)
        self.assertLess(len(told), 25)

    def test_saving_the_same_file_again_is_no_progress(self):
        """A rewritten file is tested at once, and saving identical content counts as repeating."""
        asked = []

        def code(messages, title):
            asked.append(messages[-1]["content"])
            if "All 1 tests passed" in asked[-1]:
                return "<done>\nok\n</done>"
            right = sum("Nothing changed" in a for a in asked) >= 2
            return write("calc.py", f"def add(a, b):\n    return a {'+' if right else '-'} b")
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(self.engine.store.steps(job["id"])[0]["attempts"], 1)
        self.assertIn("The tests were run for you. 0 of 1", asked[1])
        self.assertIn("You already did this", asked[2])
        self.assertLessEqual(len(asked), 5)

    def test_a_story_instead_of_a_command(self):
        """After a reply without a command, the next one is forced to start with a command."""
        asked = []

        def code(messages, title):
            asked.append(messages[-1]["content"])
            return "Let me think about this. " * 200 if len(asked) == 1 else write("calc.py", "def add(a, b):\n    return a + b") if len(asked) == 2 else "<done>\nok\n</done>"
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        real, used = self.engine.models.chat, []
        self.engine.models.chat = lambda *a, **k: (used.append(k.get("grammar")) if k.get("role") == "code" else None, real(*a, **k))[1]
        self.submit()
        self.wait("approval")
        self.engine.approve()
        self.wait("finished")
        self.assertEqual([bool(u) for u in used[:3]], [False, True, False])
        self.assertIn("There was no command", asked[1])

    def test_a_wrong_test_is_found_and_corrected(self):
        """A test that keeps failing is judged by itself, and only that test changes."""
        extra = "\n    def test_wrong(self):\n        self.assertEqual(add(2, 2), 5)\n\n    def test_zero(self):\n        self.assertEqual(add(0, 0), 0)\n"

        def tests(messages, title):
            return test_script(messages, title).replace("\n</write>", extra + "</write>")
        asked = []

        def code(messages, title):
            asked.append(messages[-1]["content"])
            return "<done>\nok\n</done>" if "Use done now" in asked[-1] else write("calc.py", f"def add(a, b):\n    return a + b\n# {len(asked)}")
        judge = {"expected": "2 + 2 = 4", "wrong": "test", "reason": "2 + 2 is 4.", "corrected_test": "def test_wrong(self):\n    self.assertEqual(add(2, 2), 4)", "hint": ""}
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": code, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(self.engine.store.steps(job["id"])[0]["attempts"], 1)
        self.assertEqual(job["report"]["tests"]["passed"], 3)
        self.assertIn("2 + 2 is 4", asked[-1])

    def test_two_wrong_tests_are_judged_in_one_call(self):
        """One is wrong and one is right. Both are decided with one question, and only the wrong one changes."""
        extra = "\n    def test_wrong(self):\n        self.assertEqual(add(2, 2), 5)\n\n    def test_text(self):\n        self.assertEqual(add('2', 2), 4)\n\n    def test_zero(self):\n        self.assertEqual(add(0, 0), 0)\n"
        tests = lambda m, t: test_script(m, t).replace("\n</write>", extra + "</write>")
        judged, asked = [], []

        def judge(messages, title):
            judged.append(messages[-1]["content"])
            return {"tests": [{"name": "test_text", "expected": "4", "wrong": "code", "reason": "Text must work too.", "corrected_test": "", "hint": "Use int()."},
                              {"name": "test_wrong", "expected": "4", "wrong": "test", "reason": "2 + 2 is 4.", "corrected_test": "def test_wrong(self):\n    self.assertEqual(add(2, 2), 4)", "hint": ""}]}

        def code(messages, title):
            asked.append(messages[-1]["content"])
            if "Use done now" in asked[-1]:
                return "<done>\nok\n</done>"
            return write("calc.py", f"def add(a, b):\n    return {'int(a) + int(b)' if 'Use int()' in asked[-1] else 'a + b'}\n# {len(asked)}")
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": code, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((len(judged), job["report"]["tests"]["passed"]), (1, 4))
        self.assertIn("TEST 2", judged[0])
        self.assertIn("judge every test on its own", judged[0].lower())

    def test_the_same_slip_in_other_tests_is_corrected_at_once(self):
        """FOUND by a real job: four tests used a name that did not exist, and the judge was asked about one after the other, with the coder in between."""
        words = ("one", "two", "three", "four", "five")
        extra = "".join(f"\n    def test_{w}(self):\n        self.assertEqual(add(page, 2), 4)\n" for w in words) + "\n    def test_sum(self):\n        self.assertEqual(add(1, 1), 2)\n"
        tests = lambda m, t: test_script(m, t).replace("\n</write>", extra + "</write>")
        judged, asked = [], []

        def judge(messages, title):
            said = messages[-1]["content"]
            judged.append(said)
            names = [w for w in words if f"def test_{w}(self)" in said.split("\nTEST 1\n")[-1]]
            return {"tests": [{"name": f"test_{w}", "expected": "4", "wrong": "test", "reason": "There is no page.", "corrected_test": f"def test_{w}(self):\n    self.assertEqual(add(2, 2), 4)", "hint": ""} for w in names]}

        def code(messages, title):
            asked.append(messages[-1]["content"])
            return "<done>\nok\n</done>" if "Use done now" in asked[-1] else write("calc.py", f"def add(a, b):\n    return a + b\n# {len(asked)}")
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": code, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((len(judged), job["report"]["tests"]["passed"]), (2, 7))
        self.assertIn("failed with the same words", judged[1])
        self.assertLess(len(asked), 5)

    def test_no_test_is_judged_while_the_program_does_not_start(self):
        self.begin({"judge_test": lambda m, t: self.fail("It was judged.")})
        step = {"id": "none", "title": "a", "files": ["app.js"], "test": "page", "_failing": {"adds": "add is not defined (test_x.js line 4) | Page errors: SyntaxError: Unexpected end of input (app.js line 90). In app.js, the comment that starts in line 4 is never closed with */"}}
        with mock.patch("harness.engine.test_blocks", lambda code: {"adds": (0, 1)}), mock.patch("harness.engine.step_context", lambda *a, **k: ""), mock.patch.object(self.engine, "_luck", lambda *a: ""), \
                mock.patch.object(self.engine, "_fix_shared", lambda *a: False), mock.patch.object(self.engine, "keeper", mock.Mock(read=lambda f: "x"), create=True), mock.patch.object(self.engine, "space", None, create=True), \
                mock.patch("harness.engine.test_file_name", lambda s: "test_x.js"), mock.patch.object(self.engine.store, "steps", lambda j: []):
            said = self.engine._judge_tests({"id": "none"}, step, ["adds"])
        self.assertIn("does not even start", said)
        self.assertIn("starts in line 4", said)

    def test_the_reviewer_sends_bugs_back(self):
        reviews, told = [], []

        def review(messages, title):
            reviews.append(messages[-1]["content"])
            return {"traced": [], "events": [], "problems": [{"file": "calc.py", "wrong": "Adding text fails.", "fix": "Turn both into numbers."}] if len(reviews) == 1 else []}

        def code(messages, title):
            told.append(messages[1]["content"])
            if len(messages) > 2:
                return "<done>\nok\n</done>"
            fixed = "Adding text fails." in told[-1]
            return write("calc.py", "# a note\n" * 30 + "def add(a, b):\n    return " + ("float(a) + float(b)" if fixed else "a + b"))
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code, "review_code": review})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(len(reviews), 2)
        self.assertIn("float(a)", reviews[1])
        self.assertNotIn("AN EARLIER REVIEW ASKED", reviews[0])
        self.assertRegex(reviews[1], "AN EARLIER REVIEW ASKED[^\\n]*\\n- calc.py: Adding text fails. Fix: Turn both into numbers.")
        self.assertIn("float(a)", (Path(job["folder"]) / "calc.py").read_text())

    def test_a_decision_against_the_reviewer_is_remembered(self):
        """FOUND by a real job: a review wanted an enemy at the start, a test forbade it, and the judge was asked four times."""
        reviews, judged = [], []

        def review(messages, title):
            reviews.append(messages[-1]["content"])
            settled = "“test_add” is right" in reviews[-1] and "is not a bug" in reviews[-1]
            return {"traced": [], "events": [], "problems": [] if settled else [{"file": "calc.py", "wrong": "The sum is one too small.", "fix": "Add one more."}]}

        def judge(messages, title):
            judged.append(1)
            return {"expected": "5", "wrong": "code", "reason": "2 + 3 is 5.", "corrected_test": "", "hint": "Take the extra one out."}

        def code(messages, title):
            said, good = messages[-1]["content"], "# a note\n" * 30 + "def add(a, b):\n    return a + b"
            if "leave that point out" in said:
                return write("calc.py", good + "\n")
            if "Add one more." in messages[1]["content"] and len(messages) == 2:
                return write("calc.py", good + " + 1")
            if "Add one more." in messages[1]["content"] and not judged:
                return "<problem>\nThe reviewer wants one more, and test_add forbids it.\n</problem>"
            return "<done>\nok\n</done>" if len(messages) > 2 else write("calc.py", good)
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code, "review_code": review, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((len(judged), len(reviews)), (1, 2))
        self.assertEqual(job["report"]["tests"]["passed"], 1)

    def test_answers_that_stay_unusable_end_the_waiting(self):
        """It went round for ever: every reply counted as a success, also one that could not be used."""
        asked = []
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "audit_tests": lambda m, t: asked.append(1) or {"nonsense": 1}})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        self.assertIn("did not give a usable answer", self.wait("waiting", "finished", seconds=60)["waiting_for"])
        self.assertEqual(len(asked), 9)

    def test_a_plan_that_cannot_be_refined_is_used_as_it_is(self):
        """FOUND with a real model: the plan was good, no answer to "refine" was usable, and the job planned anew for an hour."""
        plans, asked = [], []
        self.begin({"plan": lambda m, t: plans.append(1) or {"steps": [PY_STEP]}, "refine": lambda m, t: asked.append(1) or {"nonsense": 1}, "write_tests": test_script})
        job = self.submit()
        self.wait("approval", seconds=60)
        self.assertEqual((len(plans), len(asked)), (1, 3))
        self.assertTrue(any("used as it is" in str(e) for e in self.engine.store.events(self.engine.current()["id"])))

    def test_good_answers_between_the_bad_ones_do_not_hide_them(self):
        plans, asked = [], []
        self.begin({"plan": lambda m, t: plans.append(1) or {"steps": [PY_STEP]}, "check_plan": lambda m, t: asked.append(1) or {"nonsense": 1}})
        self.submit()
        self.assertIn("“check_plan”", self.wait("waiting", "approval", seconds=90)["waiting_for"])
        self.assertEqual((len(plans), len(asked)), (3, 9))

    def test_a_reported_bug_that_is_not_there_is_dropped(self):
        proof = lambda look_at, now, right: {"run": "from calc import add" if look_at else "", "look_at": look_at, "now": now, "right": right}
        reviews, told = [], []

        def review(messages, title):
            reviews.append(1)
            bugs = [("Zero is wrong.", proof("add(0, 0)", "1", "0")), ("Text fails.", proof("add('1', '2')", "'12'", "3")), ("Too slow.", proof("", "", ""))] if len(reviews) == 1 else []
            return {"traced": [], "events": [], "problems": [{"file": "calc.py", "wrong": w, "fix": "Do it.", "proof": p} for w, p in bugs]}

        def code(messages, title):
            told.append(messages[1]["content"])
            if len(messages) > 2:
                return "<done>\nok\n</done>"
            return write("calc.py", "# a note\n" * 30 + "def add(a, b):\n    return " + ("float(a) + float(b)" if "Text fails." in told[-1] else "a + b"))
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code, "review_code": review, "prove": {"reason": "I misread it.", "bug": "not there", "proof": proof("", "", "")}})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        sent = next(t for t in told if "Text fails." in t)
        self.assertNotIn("Zero is wrong.", sent)
        self.assertIn("Too slow.", sent)                          # nothing could be tried out, so it stays
        self.assertIn("Tried out in the real program", sent)
        self.assertEqual([p.name for p in (Path(job["folder"]) / "tests").iterdir() if "proof" in p.name], [])

    def test_a_repair_that_does_nothing_is_noticed(self):
        """FOUND by a real job: after a pause the snake jumped at once. The review saw it, the repair did nothing, and all tests were green."""
        step = {"id": "s1", "test": "python", "files": ["game.py"], "proofs": [{"wrong": "game.py: the timer runs on", "proof": {"run": "from game import timer", "look_at": "timer()", "now": "5", "right": "0"}, "said": 0}]}
        store = SimpleNamespace(step=lambda _: step, update_step=lambda _, **new: step.update(new))
        answers = iter([("real", "timer() is 5, and should be 0")] * 3 + [("not there", "timer() is 0")])
        me = SimpleNamespace(store=store, keeper=SimpleNamespace(read=lambda name: ""), stop=None, _python=lambda: None, _limits=lambda: None)
        with mock.patch("harness.engine.try_proof", lambda *a: next(answers)):
            said = Engine._still_there(me, step)
            self.assertIn("is still there", said)
            self.assertIn("timer() is 5, and should be 0", said)
            self.assertTrue(Engine._still_there(me, step))
            self.assertEqual(Engine._still_there(me, step), "", "said twice is enough")
            step["proofs"][0]["said"] = 0
            self.assertTrue(Engine._still_there(me, step))
            self.assertEqual(Engine._still_there(me, step), "", "it is mended")
        step["proofs"] = []
        self.assertEqual(Engine._still_there(me, step), "")

    def test_a_rounding_error_has_to_show_in_the_real_program(self):
        bug = {"file": "a.js", "wrong": "0.01 with 15% returns 0.015000000000000002 instead of 0.015", "fix": "Use toFixed(2)", "proof": {"run": "", "look_at": "", "now": "", "right": ""}}
        self.assertEqual([len(part) for part in sort_out([dict(bug)], lambda proof: ("unclear", "x"), None)], [0, 1])
        self.assertEqual([len(part) for part in sort_out([dict(bug)], lambda proof: ("real", "x"), None)], [1, 0])
        self.assertEqual([len(part) for part in sort_out([{**bug, "wrong": "100 gives 1000.50 and not 100.5"}], lambda proof: ("unclear", "x"), None)], [1, 0])

    def test_a_page_for_a_phone_is_looked_at_on_a_phone(self):
        for wish, phone in (("A tip calculator for my phone", 1), ("A tracker that works well on a phone", 1), ("A mobile page for a bakery", 1), ("A quiz for iPhone", 1),
                            ("An address book for phone numbers", 0), ("Contacts with name, phone and email", 0), ("A snake game", 0), ("A list of repairs for the phone shop", 0)):
            self.assertEqual(bool(PHONE.search(wish)), bool(phone), wish)
        asked, checked = [], []
        self.begin({"look": lambda messages, title: asked.append(messages[-1]["content"]) or {"seen": "x", "problems": ["Too narrow"], "still": [], "verdict": "ok"},
                    "look_check": lambda messages, title: checked.append(messages[-1]["content"]) or {"checked": [{"fact": "It fits.", "true": False}]}})
        real = pages.open_page

        def with_phone(*a, phone=False, **k):                    # the page here is a game on a canvas, and those are not photographed at 390. test_testing has a real one
            result = real(*a, **k)
            if phone and result.screenshots:
                result.phone, result.phone_boxes = result.screenshots[0], "#start 390"
            return result
        with mock.patch("harness.engine.PHONE", re.compile("")), mock.patch.object(pages, "open_page", with_phone):
            self.submit()
            self.wait("approval")
            self.engine.approve()
            job = self.wait("finished")
        for said in (asked[0], checked[0]):
            self.assertEqual(str(said).count("image_url"), str(asked[0]).count("image_url"))
            self.assertIn("390 pixels wide", str(said))
        self.assertIn("THE SAME ELEMENTS ON THE PHONE", str(checked[0]))
        self.assertIn("first on a wide screen", str(asked[0]))

    def test_models_without_eyes_finish_a_page(self):
        """FOUND by a real job: everything was built and every test passed, and then "The model keeps failing", for ever."""
        asked = []
        self.begin({"look": lambda messages, title: asked.append(title) or {"seen": "x", "problems": [], "verdict": "ok"}})
        blind = {k: dataclasses.replace(m, mmproj=None) for k, m in config.MODELS.items()}
        with mock.patch.object(config, "MODELS", blind):
            self.submit()
            self.wait("approval")
            self.engine.approve()
            job = self.wait("finished")
        self.assertEqual(asked, [])
        self.assertEqual(sum("None of this job's models can see pictures" in str(e["data"].get("text", "")) for e in self.engine.store.events(job["id"], kinds=("warning",))), 1)

    def test_a_bug_is_only_dropped_after_a_second_look(self):
        bug = lambda: {"file": "a.js", "wrong": "w", "fix": "f", "proof": {"run": "bad", "look_at": "x", "now": "1", "right": "0"}}
        better = {"run": "good", "look_at": "x", "now": "1", "right": "0"}
        look = lambda proof: ("real", "x is 1") if proof["run"] == "good" else ("not there", "x is 0")
        kept, cleared = sort_out([bug()], look, lambda question: {"reason": "wrong key", "bug": "there", "proof": better})
        self.assertEqual((len(kept), cleared), (1, []))
        self.assertIn("after good: x is 1", kept[0]["shown"])
        kept, cleared = sort_out([bug()], look, lambda question: {"reason": "", "bug": "there", "proof": bug()["proof"]})
        self.assertEqual((kept, len(cleared)), ([], 1))
        kept, cleared = sort_out([bug()], look, lambda question: {"reason": "misread", "bug": "not there", "proof": {}})
        self.assertEqual((kept, len(cleared)), ([], 1))
        self.assertEqual(len(sort_out([bug()], lambda proof: ("unclear", ""), None)[0]), 1)

    def test_wandering_around_ends(self):
        """Every search is new, so nothing repeats, but it still may not go on for ever."""
        asked = []

        def code(messages, title):
            asked.append(messages[-1]["content"])
            if len(messages) == 2:
                return write("calc.py", "def add(a, b):\n    return a - b")
            if "looked around enough" in asked[-1]:
                return write("calc.py", "def add(a, b):\n    return a + b")
            return "<done>\nok\n</done>" if "All 1 tests" in asked[-1] else f'<search text="word{len(asked)}"/>'
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(self.engine.store.steps(job["id"])[0]["attempts"], 1)
        self.assertLess(len(asked), 10)

    def test_a_wrong_plan_is_corrected(self):
        """The plan asks for the impossible, so no code can pass. Re-planning corrects the plan and the tests are written again."""
        plan = {"cause": "2 + 3 is not 6.", "action": "fix_plan", "approach": "Expect 5.", "steps": [],
                "interface": "calc.py defines a function add(a, b), which returns the sum of the two numbers.", "must": ["add(2, 3) returns the number 5"]}
        wrong = {**PY_STEP, "must": ["add(2, 3) returns the number 6"]}

        def tests(messages, title):
            right = "returns the number 5" in messages[-1]["content"]
            return test_script(messages, title).replace("add(2, 3), 5", "add(2, 3), " + ("5" if right else "6"))
        code = lambda m, t: "<done>\nok\n</done>" if len(m) > 2 else write("calc.py", "def add(a, b):\n    return a + b\n")
        self.begin({"plan": {"steps": [wrong]}, "write_tests": tests, "code": code, "replan": plan})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        step = self.engine.store.steps(job["id"])[0]
        self.assertEqual((step["state"], step["must"], job["report"]["tests"]["passed"]), ("passed", plan["must"], 1))

    def test_complaining_after_everything_passes_ends(self):
        said = []

        def code(messages, title):
            said.append(messages[-1]["content"])
            if len(messages) == 2:
                return write("calc.py", "def add(a, b):\n    return a + b")
            return "<done>\nok\n</done>" if "nothing left to decide" in said[-1] else "<problem>\nThe test looks wrong.\n</problem>"
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(job["report"]["tests"]["passed"], 1)
        self.assertEqual(len(said), 3)

    def test_after_a_refused_done_the_older_tests_run_too(self):
        """FOUND by a real job: "All 6 tests passed. Use done now." Then done ran all 14 and was refused, and that went round for half an hour."""
        second = {**PY_STEP, "title": "Doubler", "goal": "Make double.py and keep calc.py.", "files": ["double.py"], "depends": [1], "interface": "double.py: double(n)", "must": ["double(4) is 8"]}
        said = []

        def tests(messages, title):
            name = messages[0]["content"].rpartition('<write path="')[2].split('"')[0]
            return write(name, PY_TEST if not (self.folders[-1] / "calc.py").exists() else "import unittest\nfrom double import double\n\nclass T(unittest.TestCase):\n    def test_double(self):\n        self.assertEqual(double(4), 8)\n")

        def code(messages, title):
            if not any(s["state"] == "passed" for s in self.engine.store.steps(self.engine.current()["id"])):      # still the first step
                return write("calc.py", "def add(a, b):\n    return a + b") if len(messages) == 2 else "<done>\nok\n</done>"
            said.append(messages[-1]["content"])
            return [write("double.py", "def double(n):\n    return n * 2"), write("calc.py", "def add(a, b):\n    return 0"), "<done>\nok\n</done>",
                    write("double.py", "def double(n):\n    return 2 * n"), "<test/>", write("calc.py", "def add(a, b):\n    return a + b"), "<test/>", "<done>\nok\n</done>"][min(len(said), 8) - 1]
        self.begin({"plan": {"steps": [PY_STEP, second]}, "write_tests": tests, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        told = [s for s in said if "this step broke something that worked before, so done would be refused" in s]
        self.assertEqual((bool(told), job["report"]["tests"]["passed"]), (True, 2), [s[:300] for s in said])
        self.assertNotIn("Use done now", told[0])

    def test_an_edit_that_changes_nothing_runs_the_tests(self):
        said = []

        def code(messages, title):
            said.append(messages[-1]["content"])
            edit = lambda old, new: f'<edit path="calc.py">\n<find>\n{old}\n</find>\n<replace>\n{new}\n</replace>\n</edit>'
            replies = [write("calc.py", "def add(a, b):\n    return a - b"), edit("    return a - b", "    return a + b"), edit("    return a + b", "    return a + b")]
            return replies[len(said) - 1] if len(said) <= 3 else "<done>\nok\n</done>"
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual(job["report"]["tests"]["passed"], 1)
        self.assertIn("nothing would change", said[3])
        self.assertIn("The tests were run for you", said[3])
        self.assertIn("Use done now", said[3])

    def test_an_old_test_that_passed_by_luck_is_corrected_after_two_votes(self):
        old = 'test("best stays", () => {\n  start();\n  game.move();\n  assertEqual(game.best, 5);\n});\n'
        good = 'test("best stays", () => {\n  start();\n  game.food = { x: 0, y: 0 };\n  game.move();\n  assertEqual(game.best, 5);\n});'

        def judge(corrected, votes, mine=True):
            files, events, asked, votes = {"test_a.js": old}, [], [], list(votes)

            def ask(role, model, question, answer, *rest, **more):
                asked.append(role)
                return {"expected": "", "asked": "", "verdict": votes.pop(0), "reason": "The food was in the way.", "corrected_test": corrected}
            store = SimpleNamespace(step=lambda i: {}, update_step=lambda *a, **k: None, event=lambda *a: events.append(a[2]))
            keeper = SimpleNamespace(read=files.get)
            me = SimpleNamespace(store=store, keeper=keeper, cast=SimpleNamespace(coder="", planner="", second_coder=""), ask_json=ask, _diff=lambda *a: "", _changes=lambda s: [], _same_result=Engine._same_result, _only_adds=Engine._only_adds,
                                 _python=lambda: "", _limits=lambda: None, stop=None)
            step = {"id": 1, "title": "t", "start": "", "files": [], "goal": "", "interface": "", "must": [], "test": "js"}
            with patch("harness.engine.watching.watch", return_value=""), patch("harness.engine.step_text", return_value=""):
                left = Engine._judge_old(me, {"id": "j", "request": "r"}, step, [{"file": "test_a.js", "name": "best stays", "error": "expected 5, got 6"}],
                                         keeper.read if mine else (lambda f: files[f]), files.__setitem__, lambda f, n: True)
            return left, files["test_a.js"], asked, events
        left, kept, asked, events = judge(good, ["lucky", "lucky"])
        self.assertEqual((left, len(asked), events[0]["corrected"]), ("", 2, True))
        self.assertIn("game.food", kept)
        for corrected, votes in ((good, ["lucky", "broken"]), (good.replace("5)", "6)"), ["lucky", "lucky"]), (good.replace("  game.move();\n", ""), ["lucky", "lucky"])):      # no second vote, another result expected, or a line left out
            left, kept, asked, events = judge(corrected, votes)
            self.assertIn("broke something", left)
            self.assertEqual(kept, old)
        self.assertEqual(judge(good, ["broken"], mine=False)[2], ["judge_old_test"])      # the user's own tests have no such verdict

    def test_changes_that_never_help_end_the_try(self):
        tries = []

        def code(messages, title):
            if len(messages) == 2:
                tries.append(0)
                return write("calc.py", f"def add(a, b):\n    return a * b * 64{'0' * len(tries)}")
            tries[-1] += 1
            size = lambda n: f"    return a * b * {n}"
            now = [m["content"] for m in messages if m["role"] == "assistant"][-1]
            old = 64 * 10 ** len(tries) if tries[-1] == 1 else 1000 * len(tries) + tries[-1] - 1
            return f'<edit path="calc.py">\n<find>\n{size(old)}\n</find>\n<replace>\n{size(1000 * len(tries) + tries[-1])}\n</replace>\n</edit>'
        judge = lambda m, t: {"expected": "5", "wrong": "code", "reason": "2 + 3 is 5.", "corrected_test": "", "hint": "Add."}
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": test_script, "code": code, "judge_test": judge})
        self.submit(persistence="quick")
        self.wait("approval")
        self.engine.approve()
        self.wait("finished", "failed")
        failed = [e["data"]["error"] for e in self.engine.store.events(self.engine.job_id) if e["kind"] == "attempt_failed"]
        self.assertIn("Many changes in a row did not help", failed[0])
        self.assertLess(max(tries), 16)

    def test_promised_randomness_is_checked(self):
        step = {"interface": "newFood(): puts food on a random free square."}
        self.assertTrue(forgot_random(step, {"rules.js": "this.food = free[0];"}))
        self.assertFalse(forgot_random(step, {"rules.js": "this.food = free[Math.floor(Math.random() * free.length)];"}))
        self.assertFalse(forgot_random({"interface": "add(a, b)"}, {"calc.py": "x = 1"}))

    def test_small_edits_without_progress_call_the_judge(self):
        judged, said = [], []

        def judge(messages, title):
            judged.append(title)
            return {"expected": "5", "wrong": "test", "reason": "2 + 3 is 5.", "corrected_test": "def test_add(self):\n    self.assertEqual(add(2, 3), 5)", "hint": ""}

        def code(messages, title):
            said.append(messages[-1]["content"])
            if "corrected" in said[-1] or "All 1 tests" in said[-1]:
                return "<done>\nok\n</done>"
            return write("calc.py", f"def add(a, b):\n    return a + b      # try {len(said)}")
        tests = lambda m, t: test_script(m, t).replace("add(2, 3), 5", "add(2, 3), 6")
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": code, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((len(judged), job["report"]["tests"]["passed"]), (1, 1))
        self.assertLess(len(said), 10)

    def test_a_corrected_test_is_only_changed_again_after_two_votes(self):
        """A real judge turned a right test into one that demanded the bug, after it had corrected that test well the first time."""
        answers = [("test", 5), ("test", 6), ("code", 0)]
        asked, repaired = [], []

        def judge(messages, title):
            wrong, value = answers[min(len(asked), 2)]
            asked.append(wrong)
            return {"expected": "a sum", "wrong": wrong, "reason": f"Because of {value}.", "corrected_test": f"def test_add(self):\n    self.assertEqual(add(2, 3), {value})" if value else "", "hint": "Add, do not multiply."}

        def code(messages, title):
            last = messages[-1]["content"]
            if "Use done now" in last:
                return "<done>\nok\n</done>"
            if repaired:
                return "<test/>"
            if "Add, do not multiply" in last:
                repaired.append(1)
                return write("calc.py", "def add(a, b):\n    return a + b")
            return write("calc.py", f"def add(a, b):\n    return a * b      # {len(messages)}")
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": lambda m, t: test_script(m, t).replace("add(2, 3), 5", "add(2, 3), 4"), "code": code, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        written = [e["data"]["code"] for e in self.engine.store.events(job["id"]) if e["kind"] == "tests_written"]
        self.assertEqual(asked, ["test", "test", "code"])
        self.assertIn("add(2, 3), 5", written[-1])
        self.assertEqual(job["report"]["tests"]["passed"], 1)

    def test_being_stuck_calls_the_judge(self):
        """The coder never complains about the wrong test. It only looks around, and that is enough."""
        judge = {"expected": "2 + 3 = 5", "wrong": "test", "reason": "2 + 3 is 5.", "corrected_test": "def test_add(self):\n    self.assertEqual(add(2, 3), 5)", "hint": ""}

        def code(messages, title):
            if len(messages) == 2:
                return write("calc.py", "def add(a, b):\n    return a + b")
            return "<done>\nok\n</done>" if "Use done now" in messages[-1]["content"] else '<read path="calc.py"/>'
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": lambda m, t: test_script(m, t).replace("add(2, 3), 5", "add(2, 3), 6"), "code": code, "judge_test": judge})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((self.engine.store.steps(job["id"])[0]["attempts"], job["report"]["tests"]["passed"]), (1, 1))

    def test_the_checker_corrects_a_test_itself(self):
        rounds = []

        def tests(messages, title):
            rounds.append(1)
            return test_script(messages, title).replace("add(2, 3), 5", "add(2, 3), 6")
        audit = {"verdict": "fix", "problems": [{"test": "test_add", "wrong": "2 + 3 is 5", "corrected_test": "def test_add(self):\n    self.assertEqual(add(2, 3), 5)"}]}
        code = lambda m, t: "<done>\nok\n</done>" if len(m) > 2 else write("calc.py", "def add(a, b):\n    return a + b")
        self.begin({"plan": {"steps": [PY_STEP]}, "write_tests": tests, "code": code, "audit_tests": audit})
        self.submit()
        self.wait("approval")
        self.engine.approve()
        job = self.wait("finished")
        self.assertEqual((len(rounds), job["report"]["tests"]), (1, {"passed": 1, "total": 1}))

    def test_added_tests_do_not_replace_the_old_ones(self):
        both = add_tests(PY_TEST, "import unittest\nfrom calc import add\n\nclass T(unittest.TestCase):\n    def test_zero(self):\n        self.assertEqual(add(0, 0), 0)\n\nif __name__ == '__main__':\n    unittest.main()")
        names = {}
        exec(compile(both.replace("from calc import add", "add = lambda a, b: a + b"), "t", "exec"), names)
        self.assertTrue(hasattr(names["T"], "test_add") and hasattr(names["TMore"], "test_zero"))
        self.assertNotIn("__main__", both)
        old, new = "// page: index.html\ntest('a', f)\n", "// page: index.html\ntest('b', f)"
        self.assertEqual(add_tests(old, new), "// page: index.html\ntest('a', f)\n\ntest('b', f)\n")
        self.assertEqual(add_tests(old, old), old)

    def test_files_that_were_shown(self):
        text = "FILES\n\nCONTENT OF a.js\nlet a\n\nTHE TESTS FOR THIS STEP (tests/test_x.js, locked)\ntest()"
        self.assertTrue(Engine._was_shown(text, "a.js"))
        self.assertTrue(Engine._was_shown(text, "tests/test_x.js"))
        self.assertFalse(Engine._was_shown(text, "b.js"))
        self.assertFalse(Engine._was_shown(text, ""))


if __name__ == "__main__":
    unittest.main()
