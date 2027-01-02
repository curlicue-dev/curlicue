"""Changing a project that was there before: reading it, being careful with it, leaving notes and undoing it."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from tests.quick import quick
from harness import notes, survey
from harness.engine import Engine
from harness.files import Workspace
from harness.sandbox import sid_text
from tests.test_engine import EngineTest, write

SHOP = '''"""Prices for a small shop."""
TAX = 0.1


def net(items):
    # adds up the prices
    return sum(items)


def total(items):
    return net(items) * (1 + TAX)


def label(name):
    return "Café " + name
'''
MAIN = "import shop\n\n\ndef main():\n    print(shop.total([1, 2]))\n\n\nif __name__ == '__main__':\n    main()\n"
OLD_TESTS = '''import unittest
import helpers
import shop


class Old(unittest.TestCase):
    def test_net(self):
        self.assertEqual(shop.net(helpers.PRICES), 6)

    def test_total(self):
        self.assertAlmostEqual(shop.total([10]), 11)

    def test_label(self):
        self.assertEqual(shop.label("x"), "Caf\\xe9 x")

    def test_always_failed(self):
        self.assertEqual(shop.net([]), 1)


def test_plain_function():
    assert shop.TAX == 0.1
'''
STEP = {"title": "Discount", "goal": "In shop.py, total() now takes a discount between 0 and 1 and lowers the price by it.", "files": ["shop.py"], "depends": [], "role": "code", "test": "python",
        "interface": "changed: total(items, discount=0) returns the net sum times (1 - discount) times 1.1.", "must": ["total([10], 0.5) is 5.5", "total([10]) is still 11"], "big": False}
NEW_TESTS = '''import unittest
from shop import total


class New(unittest.TestCase):
    def test_discount(self):
        self.assertAlmostEqual(total([10], 0.5), 5.5)

    def test_no_discount(self):
        self.assertAlmostEqual(total([10]), 11)
'''


def edit(path, find, replace):
    return f'<edit path="{path}">\n<find>\n{find}\n</find>\n<replace>\n{replace}\n</replace>\n</edit>'


def tests_for(messages, title):
    return write(messages[0]["content"].rpartition('<write path="')[2].split('"')[0], NEW_TESTS)


@quick
class Existing(EngineTest):
    def project(self):
        folder = Path(tempfile.mkdtemp(dir=config.PROJECTS_DIR, prefix="_old-"))
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "tests").mkdir()
        (folder / "shop.py").write_bytes(("# -*- coding: cp1252 -*-\n" + SHOP).replace("\n", "\r\n").encode("cp1252"))
        (folder / "main.py").write_text(MAIN, newline="\n")
        (folder / "tests" / "test_shop.py").write_text(OLD_TESTS, newline="\n")
        (folder / "tests" / "helpers.py").write_text("PRICES = [1, 2, 3]\n")
        (folder / "notes.txt").write_text("mine")
        return folder

    def run_job(self, folder, scripts, request="Let total take a discount"):
        self.begin({"plan": {"steps": [STEP]}, "write_tests": tests_for, "understand": {"title": "Discount", "brief": "total gets a discount", "assumptions": [], "questions": [], "faults": []}, **scripts})
        before = {f.relative_to(folder).as_posix(): f.read_bytes() for f in folder.rglob("*") if f.is_file()}
        self.submit(request, folder=str(folder))
        self.wait("approval")
        self.engine.approve()
        return before, self.wait("finished", "failed")

    def events(self, kind):
        return [e["data"] for e in self.engine.store.events(self.jobs[-1], kinds=(kind,))]

    def test_a_careful_change(self):
        folder, heard = self.project(), []

        def code(messages, title):
            heard.append(messages[-1]["content"])
            return [write("shop.py", "def total(items, discount=0):\n    return sum(items) * (1 - discount) * 1.1"),            # loses net, label and TAX
                    "<done>\nready\n</done>",                                                                                     # nothing was changed
                    edit("shop.py", "    return sum(items)", "    return sum(items) + 0 * len(items)\n\n\ndef unused():\n    return 1"),
                    edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0):\n    return net(items) * (1 - discount) * (1 + TAX)"),
                    edit("shop.py", '"Café " + name', '"Cafe " + name'),                                                          # breaks an old test
                    "<done>\nDiscount added.\n</done>",
                    edit("shop.py", '"Cafe " + name', '"Café " + name'),
                    "<done>\nDiscount added.\n</done>"][len(heard) - 1]

        def describe(messages, title):
            return {"files": [{"path": p, "about": f"About {p}", "parts": [{"name": "unused", "does": "Gives one."}, {"name": "main", "does": "Never asked for."}]} for p in ("shop.py", "main.py")]}
        checked = []

        def audit(messages, title):
            checked.append(messages[-1]["content"])
            return {"verdict": "ok", "problems": []}
        before, job = self.run_job(folder, {"code": code, "describe_files": describe, "audit_tests": audit})
        self.assertEqual(job["state"], "finished", job.get("report"))
        found = self.events("surveyed")[0]
        self.assertEqual(found["tests"], {"passed": 4, "total": 5})
        self.assertIn("- test_no_discount: passes", checked[0])                 # whoever checks the tests sees what the old code gives
        self.assertIn("- test_discount: fails", checked[0])
        self.assertEqual(len(checked), 1)                        # test_no_discount passes but is not called "still", so somebody has to read them
        self.assertIn("take out things that were there", heard[1])
        self.assertIn("label", heard[1])
        self.assertIn("have not changed any file", heard[2])
        self.assertIn("broke something that worked before", heard[6])
        self.assertIn("test_label", heard[6])
        self.assertNotIn("test_always_failed", heard[6])
        # the file keeps its encoding, its line endings and everything nobody asked to change
        now = (folder / "shop.py").read_bytes()
        self.assertIn("Café".encode("cp1252"), now)
        self.assertEqual(now.count(b"\n"), now.count(b"\r\n"))
        self.assertIn(b"# Gives one.\r\ndef unused", now)
        self.assertEqual((folder / "main.py").read_bytes(), before["main.py"])           # was not part of the change
        self.assertEqual((folder / "tests" / "test_shop.py").read_bytes(), before["tests/test_shop.py"])
        # the report and the notes
        report = job["report"]
        self.assertEqual(report["old_tests"], {"passed": 4, "total": 4, "updated": 0})
        self.assertEqual([c["path"] for c in report["changes"]], ["shop.py"])
        page, log = ((folder / "agent-notes" / n).read_text("utf-8") for n in ("MAP.md", "LOG.md"))
        self.assertIn("### shop.py\n\nPrices for a small shop.", page)
        self.assertIn("About main.py", page)
        self.assertIn("`total(items, discount=0)`", page)
        self.assertIn("**Asked:** Let total take a discount", log)
        self.assertIn("`shop.py` changed", log)
        # permissions are handed back, and one undo brings back every byte
        listed = subprocess.run(["icacls", str(folder), "/T"], capture_output=True, text=True).stdout
        self.assertNotIn(sid_text(str(folder)), listed)
        self.engine.undo(job["first_snapshot"])
        after = {f.relative_to(folder).as_posix(): f.read_bytes() for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts}
        self.assertEqual(after, before)

    def test_an_outdated_test_is_updated_and_reported(self):
        folder, turn = self.project(), []

        def code(messages, title):
            turn.append(1)
            return [edit("shop.py", "TAX = 0.1", "TAX = 0.2"), edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0):\n    return net(items) * (1 - discount) * (1 + TAX)"),
                    "<done>\nok\n</done>", "<done>\nok\n</done>"][len(turn) - 1]

        def judge(messages, title):
            return {"expected": "11", "asked": "tax 20", "verdict": "outdated", "reason": "The tax is 20 percent now.",
                    "corrected_test": "def test_total(self):\n    self.assertAlmostEqual(shop.total([10]), 12)" if "“test_total”" in messages[-1]["content"] else ""}
        new = NEW_TESTS.replace("5.5", "6").replace("11", "12")
        before, job = self.run_job(folder, {"code": code, "judge_old_test": judge, "write_tests": lambda m, t: tests_for(m, t).replace(NEW_TESTS, new)}, "Make the tax 20 percent and add a discount")
        self.assertEqual(job["state"], "finished", self.events("attempt_failed"))
        self.assertIn("shop.total([10]), 12", (folder / "tests" / "test_shop.py").read_text())
        self.assertEqual({(e["test"], e["corrected"]) for e in self.events("old_test")}, {("test_total", True), ("test_plain_function", False)})
        self.assertEqual(job["report"]["old_tests"], {"passed": 3, "total": 3, "updated": 1})
        self.assertEqual(sum("expected the old behaviour" in w for w in job["report"]["warnings"]), 2)

    def test_a_test_with_the_same_result_is_not_outdated(self):
        """The model may call a test outdated and only change how it is set up. The user's test then stays as it is, and the code is corrected."""
        folder, turn = self.project(), []

        def code(messages, title):
            turn.append(messages[-1]["content"])
            return [edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0.5):\n    return net(items) * (1 - discount) * (1 + TAX)"),
                    "<done>\nok\n</done>", edit("shop.py", "discount=0.5", "discount=0"), "<done>\nok\n</done>"][len(turn) - 1]

        def judge(messages, title):
            return {"expected": "11", "asked": "a discount", "verdict": "outdated", "reason": "There is a discount now.",
                    "corrected_test": "def test_total(self):\n    self.assertAlmostEqual(shop.total([10]), 11)\n    shop.total([10], 0)"}
        only_new = NEW_TESTS.split("    def test_no_discount")[0] + "    def test_none(self):\n        self.assertAlmostEqual(total([10], 0), 11)\n"
        before, job = self.run_job(folder, {"code": code, "judge_old_test": judge, "write_tests": lambda m, t: tests_for(m, t).replace(NEW_TESTS, only_new)})
        self.assertEqual(job["state"], "finished")
        self.assertIn("Keep that way working", turn[2])
        self.assertEqual((folder / "tests" / "test_shop.py").read_bytes(), before["tests/test_shop.py"])
        self.assertEqual(job["report"]["old_tests"], {"passed": 4, "total": 4, "updated": 0})

    def test_a_new_way_is_accepted_after_a_real_try(self):
        """The coder could not keep the old way working. Then the test is set up in the new way, and the report says so."""
        folder, turn = self.project(), []

        def code(messages, title):
            turn.append(messages[-1]["content"])
            return edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0.5):\n    return net(items) * (1 - discount) * (1 + TAX)") if len(turn) == 1 else "<done>\nok\n</done>"

        def judge(messages, title):
            return {"expected": "11", "asked": "a discount", "verdict": "outdated", "reason": "There is a discount now.",
                    "corrected_test": "def test_total(self):\n    none = 0\n    self.assertAlmostEqual(shop.total([10]), 11) if none else None\n    self.assertAlmostEqual(shop.total([10], none), 11)\n"
                    "    # self.assertAlmostEqual(shop.total([10]), 11)".replace("    self.assertAlmostEqual(shop.total([10]), 11) if none else None\n", "")}
        only_new = NEW_TESTS.split("    def test_no_discount")[0] + "    def test_none(self):\n        self.assertAlmostEqual(total([10], 0), 11)\n"
        with mock.patch.object(Engine, "_same_result", staticmethod(lambda old, new: True)):
            before, job = self.run_job(folder, {"code": code, "judge_old_test": judge, "write_tests": lambda m, t: tests_for(m, t).replace(NEW_TESTS, only_new)})
        self.assertEqual(job["state"], "finished")
        self.assertIn("self.assertAlmostEqual(shop.total([10]), 11)", turn[2])           # it was shown the test
        self.assertIn("none = 0", (folder / "tests" / "test_shop.py").read_text())
        self.assertTrue(any("prepared in another way" in w for w in job["report"]["warnings"]), job["report"]["warnings"])

    def test_code_that_cannot_run_is_read_instead(self):
        folder = self.project()
        (folder / "shop.py").write_text("import not_here_at_all\n\n\ndef total(items):\n    return sum(items)\n")
        reviewed = []

        def review(messages, title):
            reviewed.append(messages[-1]["content"])
            return {"traced": [], "events": [], "problems": []}
        _, job = self.run_job(folder, {"code": lambda m, t: edit("shop.py", "def total(items):", "def total(items, discount=0):") if len(m) == 2 else "<done>\nok\n</done>", "review_code": review})
        self.assertEqual(job["state"], "finished")
        self.assertTrue(any("not_here_at_all" in w for w in job["report"]["warnings"]))
        self.assertIn("+def total(items, discount=0):", reviewed[0])
        self.assertNotIn("tests_written", self.kinds())

    def test_a_reported_fault_is_shown_to_everybody(self):
        folder, seen = self.project(), {}

        def note_it(role, reply):
            def answer(messages, title):
                seen[role] = str(messages[-1]["content"])
                return reply(messages, title) if callable(reply) else reply
            return answer
        fault = {"steps": "ask for total([10], 0.5)", "now": "it crashes", "right": "5.5"}
        _, job = self.run_job(folder, {"understand": {"title": "Discount", "brief": "total gets a discount", "assumptions": [], "questions": [], "faults": [fault]},
                                       "plan": note_it("plan", {"steps": [STEP]}), "write_tests": note_it("write_tests", tests_for), "review_code": note_it("review_code", {"traced": [], "events": [], "problems": []}),
                                       "code": lambda m, t: edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0):\n    return net(items) * (1 - discount) * (1 + TAX)") if len(m) == 2 else "<done>\nok\n</done>"})
        self.assertEqual(job["state"], "finished")
        for role in ("plan", "write_tests", "review_code"):
            self.assertIn("Do: ask for total([10], 0.5)", seen[role], role)

    def test_a_problem_without_a_fix_is_no_problem(self):
        from harness.engine import NO_FIX
        for text in ("None. The logic correctly prevents this.", "none", "No change needed", "N/A", "", "Nothing to do"):
            self.assertTrue(NO_FIX.match(text), text)
        for text in ("Not all rows are counted: use >=", "Nobody clears the timer: call clearTimeout", "Use None instead of 0", "Normalise the name"):
            self.assertFalse(NO_FIX.match(text), text)

    def test_a_look_that_reads_the_question_is_not_believed(self):
        from harness.engine import echoed
        page = "3D Maze Use WASD or Arrow Keys to move and look around."
        cluttered = "The page is cluttered with a massive block of instructional and technical text that looks like raw prompt data rather than a finished user interface."
        fact = "The screenshot shows a large, dense block of technical text including headings like 'Step: Raycasting Engine and Gameplay', 'Goal:', 'Files:', 'Interface:', 'CORRECTIONS', and 'Must be true:'."
        for claim, visible, no in ((cluttered, page, True), (fact, page, True), (cluttered, page + " Goal: Files: Interface: Must be true: CORRECTIONS your prompt", False), ("The instruction text overlaps the button", page, False),
                                   ("The page shows raw JSON data", page, False), ("The Goal: label has no number", page, False), ("The prompt field is too narrow", page, False)):
            self.assertEqual(echoed(claim, visible), no, claim)

    def test_corrections_of_a_plan_reach_their_step_and_its_statements(self):
        """The plan of a real job, word for word. The wrong sums cost both steps a new round of tests and two long checks."""
        from harness.planner import corrected, meant_for
        found = ["1: With bill 100, percent 15, and people 4, get_individual_share() returns '$25.00' - individual share should be (100 + 15) / 4 = 28.75, not 25.00",
                 "1: With bill 100, percent 10, and people 4, get_individual_share() returns '$25.00' - individual share should be (100 + 10) / 4 = 27.50, not 25.00",
                 "2: After clicking calculate_btn with bill 100, percent 15, and people 4, result_label shows '$25.00 Per Person' - should show '$28.75 Per Person'",
                 "3: BRIEF says 'Display total bill' but Step 2 only mentions updating result_label with tip and share"]
        self.assertEqual(meant_for(found, 1, 2), found[:2])
        self.assertEqual(meant_for(found, 2, 2), found[2:])
        self.assertEqual(meant_for(["1. Step 2 has no end.", "2. Step 1 is fine but slow."], 2, 2), ["1. Step 2 has no end."])      # only a list with numbers
        logic = ["With bill 100, percent 15, and people 4, calculate_tip() returns '$15.00'.", "With bill 100, percent 15, and people 4, get_individual_share() returns '$25.00'.",
                 "With bill 100, percent 10, and people 4, calculate_tip() returns '$10.00' and get_individual_share() returns '$25.00'."]
        self.assertEqual(corrected(logic, found[:2]), [logic[0], logic[1].replace("25.00", "28.75"), logic[2].replace("25.00", "27.50")])
        window = ["After clicking calculate_btn with bill 100, percent 15, and people 4, result_label shows '$15.00 Total Tip' and '$25.00 Per Person'.", "After clicking clear_btn, bill_entry is empty."]
        self.assertEqual(corrected(window, found[2:]), [window[0].replace("$25.00", "$28.75"), window[1]])
        for must, problem in ((["With 3 apples, total is 5."], "With 4 apples, total is 5, but it should be 6, not 5"), (["x is 5 and y is 5 with 2 steps."], "With 2 steps x is 5, should be 6, not 5"),
                              (["At level 1.5 speed is 15."], "At level 1.5 speed is 5, it should be 6, not 5"), (["The start is 5."], "The name is missing")):
            self.assertEqual(corrected(must, [problem]), must)

    def test_a_function_that_is_replaced_by_accident(self):
        from harness.engine import replaced_function
        two = "function handleDrop(e) { go(e); }\nfunction handleDropLogic(a, b) {}\n"
        for code, name in ((two + "// for tests\nwindow.handleDrop = handleDropLogic;\n", "handleDrop"), (two + "window.handleDrop = handleDrop;\n", ""), (two + "window.drop = handleDropLogic;\n", ""),
                           ("export " + two + "window.handleDrop = handleDropLogic;\n", ""), ("function a() {}\nconst b = 1;\nwindow.a = b;\n", ""), (two + "if (window.handleDrop == handleDropLogic) go();\n", "")):
            self.assertEqual(replaced_function(code), name, code)

    def test_a_point_that_is_no_bug_by_its_own_words(self):
        """All of these come from one real job, or are their neighbours that must stay."""
        from harness.engine import no_bug
        for wrong, fix, none in (("share() returns '$25.00' but should return '$28.75'", "The code calculates correctly (115/4=28.75), but the test expectations in the project state it returns '$25.00' which contradicts the actual calculation", True),
                                 ("total_bill is defined but never used in any calculation or display", "Remove the unused total_bill property to avoid confusion", True),
                                 ("The total is not shown", "Add a total_bill property that returns bill + tip", False),
                                 ("Half cents are lost", "The code works correctly for whole numbers, but it must round to cents", False),
                                 ("stop() is never called, so the old timer runs on", "Call stop() in start()", False),
                                 ("The listener is not removed", "Remove the listener when the game ends", False),
                                 ("It says the wrong day", "It is right only in winter: use the local time", False)):
            self.assertEqual(no_bug({"file": "a.py", "wrong": wrong, "fix": fix}), none, fix)

    def test_a_small_clear_change_is_checked_less(self):
        folder = self.project()
        new = NEW_TESTS.replace("test_no_discount", "test_total_still_adds_tax")
        code = lambda m, t: edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0):\n    return net(items) * (1 - discount) * (1 + TAX)") if len(m) == 2 else "<done>\nok\n</done>"
        write_new = lambda m, t: tests_for(m, t).replace(NEW_TESTS.strip(), new.strip())
        _, job = self.run_job(folder, {"code": code, "write_tests": write_new})
        self.assertEqual(job["state"], "finished")
        self.assertTrue(job["simple"])
        self.assertNotIn("audit_tests", [e["role"] for e in self.events("model_call")])
        self.assertEqual(job["report"]["old_tests"]["passed"], 4)                        # the old tests always run

    def test_a_test_that_depends_on_chance_blames_nobody(self):
        folder = self.project()
        # fails on every odd run, like a game with food in random places
        (folder / "tests" / "test_luck.py").write_text("import pathlib, unittest\n\n\nclass Luck(unittest.TestCase):\n    def test_luck(self):\n        f = pathlib.Path(__file__).parent.parent / 'runs.txt'\n"
                                                       "        n = int(f.read_text()) if f.exists() else 0\n        f.write_text(str(n + 1))\n        self.assertEqual(n % 2, 1)\n")
        _, job = self.run_job(folder, {"code": lambda m, t: edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0):\n    return net(items) * (1 - discount) * (1 + TAX)") if len(m) == 2 else "<done>\nok\n</done>"})
        self.assertEqual(job["state"], "finished")
        self.assertIn("passes only sometimes", job["facts"])
        self.assertIn("test_luck", job["facts"])
        self.assertNotIn("old_test", self.kinds())               # nobody was asked to judge it

    def test_the_page_is_looked_at_once_and_complaints_are_checked(self):
        folder = Path(tempfile.mkdtemp(dir=config.PROJECTS_DIR, prefix="_old-"))
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "index.html").write_text("<!doctype html>\n<html><body>\n<h1>Shop</h1>\n<ul id='list'></ul>\n</body></html>\n")
        one = {**STEP, "title": "Heading", "goal": "The heading of index.html says My shop.", "files": ["index.html"], "test": "none", "must": []}
        two = {**one, "title": "List", "goal": "The list of index.html shows apples."}
        looked, facts = [], []

        def code(messages, title):
            if len(messages) > 2:
                return "<done>\nok\n</done>"
            return edit("index.html", "<h1>Shop", "<h1>My shop") if title == "Heading" else edit("index.html", "'></ul>", "'><li>Apples</li></ul>")

        def look(messages, title):
            looked.append(title)
            return {"seen": "a page", "verdict": "fix", "problems": ["The list is empty."]}

        def check(messages, title):
            facts.append(str(messages[-1]["content"]))
            return {"checked": [{"fact": "The list says Apples.", "true": False}]}
        _, job = self.run_job(folder, {"plan": {"steps": [one, two]}, "code": code, "look": look, "look_check": check}, "Say My shop and list apples")
        self.assertEqual(job["state"], "finished")
        self.assertEqual(looked, ["List"])                       # not after the first step, when the list is not there yet
        self.assertIn('ul#list', facts[0])
        self.assertIn('says \\"Apples\\"' if '\\"Apples' in facts[0] else 'says "Apples"', facts[0])
        self.assertNotIn("attempt_failed", self.kinds())

    def test_a_second_look_asks_for_what_the_first_one_found(self):
        """FOUND by a real job: the first look missed a word on how to start, the second had forgotten that and passed the page."""
        folder = Path(tempfile.mkdtemp(dir=config.PROJECTS_DIR, prefix="_old-"))
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "index.html").write_text("<!doctype html>\n<html><body>\n<h1>Snake</h1>\n</body></html>\n")
        step = {**STEP, "title": "Heading", "goal": "index.html says how to start.", "files": ["index.html"], "test": "none", "must": []}
        asked, heads = [], ["Snake", "Snake!", "Snake, a game", "Press a key to start"]

        def code(messages, title):
            if len(messages) > 2:
                return "<done>\nok\n</done>"
            now = re.search("<h1>(.*?)</h1>", (folder / "index.html").read_text())[1]
            return edit("index.html", f"<h1>{now}", f"<h1>{heads[heads.index(now) + 1]}")

        def look(messages, title):
            asked.append(str(messages[-1]["content"]))
            return [{"seen": "a page", "verdict": "fix", "problems": ["Nothing says how to start."]}, {"seen": "a page", "still": [1, 7], "verdict": "ok", "problems": ["matter of taste"]}, {"seen": "a page", "still": [], "verdict": "ok", "problems": []}][len(asked) - 1]
        _, job = self.run_job(folder, {"plan": {"steps": [step]}, "code": code, "look": look, "look_check": lambda *_: {"checked": [{"fact": "It says Snake.", "true": True}]}}, "Say how to start")
        self.assertEqual(job["state"], "finished")
        self.assertEqual(["Nothing says how to start." in a for a in asked], [False, True, True])
        self.assertEqual([(e["verdict"], e["problems"]) for e in self.events("looked")], [("fix", ["Nothing says how to start."])] * 2 + [("ok", [])])
        self.assertIn("Press a key to start", (folder / "index.html").read_text())

    def test_a_second_request_to_a_finished_job(self):
        folder = self.project()
        turn = []

        def code(messages, title):
            turn.append(title)
            if title == "Discount":
                return edit("shop.py", "def total(items):\n    return net(items) * (1 + TAX)", "def total(items, discount=0):\n    return net(items) * (1 - discount) * (1 + TAX)") if len(messages) == 2 else "<done>\nok\n</done>"
            return edit("main.py", "[1, 2]", "[1, 2, 3]") if len(messages) == 2 else "<done>\nok\n</done>"
        more = {**STEP, "title": "More prices", "goal": "main.py prints the total of three prices instead of two.", "files": ["main.py"], "test": "none", "must": []}
        asked = []

        def message(messages, title):
            asked.append(messages[-1]["content"])
            return {"reply": "On it.", "note": "", "steps": [more]}
        self.run_job(folder, {"code": code, "message": message})
        self.engine.message("Print three prices in main.py")
        job = self.wait("finished")
        self.assertIn("shop.total([1, 2])", asked[0])                                    # it was shown the real code
        self.assertIn("[1, 2, 3]", (folder / "main.py").read_text())
        self.assertEqual((folder / "agent-notes" / "LOG.md").read_text("utf-8").count("\n## "), 2)


class Reading(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.space = Workspace(self.folder)

    def put(self, **files):
        for name, text in files.items():
            path = self.folder / name.replace("__", "/").replace("_dot_", ".")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")

    def test_parts_and_links(self):
        self.put(index_dot_html="<!doctype html>\n<html><body>\n<p id=\"score\"></p>\n<script src=\"js/rules.js\"></script>\n<script>\n  let speed = 5;\n  function go() {\n    make();\n  }\n</script></body></html>",
                 js__rules_dot_js="// @about The rules\n// makes one\nfunction make(a, b) {\n  return 1;\n}\nclass Game {\n  // one move\n  step(n) {\n    if (n) {\n    }\n  }\n}\nconst add = (a) => {\n  return a;\n};\n",
                 app__core_dot_py="import os, numpy\nfrom . import tools\n# @note Keep in step with tools\n\n\nclass A(dict):\n    def b(self, x=1):\n        \"\"\"Does b.\"\"\"\n", app__tools_dot_py="X = 1\n", app____init___dot_py="")
        (self.folder / "app" / "__init__.py").write_text("")
        found = {f["path"]: f for f in survey.survey(self.space)["files"]}
        page, rules, core = found["index.html"], found["js/rules.js"], found["app/core.py"]
        self.assertEqual([(p["name"], p["line"]) for p in page["parts"]], [("#score", 3), ("speed", 6), ("go", 7)])
        self.assertEqual([(p["name"], p["parent"], p["about"]) for p in rules["parts"]], [("make", "", "makes one"), ("Game", "", ""), ("step", "Game", "one move"), ("add", "", "")])
        self.assertEqual((rules["about"], rules["used_by"], page["uses"]), ("The rules", ["index.html"], ["js/rules.js"]))
        self.assertEqual((core["parts"][1]["about"], core["uses"], core["notes"]), ("Does b.", ["app/tools.py"], ["Keep in step with tools"]))
        whole = survey.survey(self.space)
        self.assertEqual(list(whole["packages"]), ["numpy"])
        self.assertIn("numpy", survey.cannot_run(whole, ["app/core.py"], config.SANDBOX_PYTHON))
        self.assertEqual(survey.cannot_run(whole, ["js/rules.js"], config.SANDBOX_PYTHON), "")
        self.assertEqual(survey.page_for(whole, ["js/rules.js"]), "index.html")

    def test_tests_open_the_page_when_a_script_needs_it(self):
        self.put(index_dot_html='<!doctype html>\n<body><p id="score"></p><script src="rules.js"></script><script src="game.js"></script><script src="maths.js"></script></body>\n',
                 rules_dot_js="class SnakeGame {\n  move() {\n  }\n}\n", game_dot_js="function start() {\n  return new SnakeGame();\n}\n", maths_dot_js="function twice(a) {\n  return a * 2;\n}\n")
        place = lambda script, code="test('x', () => assert(true));": survey.test_place(self.space, f"// load: {script}\n{code}").split("\n")[0]
        self.assertEqual(place("game.js"), "// page: index.html")                        # needs a class from rules.js
        self.assertEqual(place("rules.js"), "// load: rules.js")
        self.assertEqual(place("maths.js"), "// load: maths.js")
        self.assertEqual(place("maths.js", "test('x', () => document.getElementById('score'));"), "// page: index.html")
        self.assertEqual(place("new.js"), "// load: new.js")

    def test_big_projects_stay_within_limits(self):
        for n in range(120):
            self.put(**{f"part{n}_dot_py": "\n".join(f"def job_{n}_{i}(a):\n    return {i}\n" for i in range(30))})
        self.put(speed_dot_py="def speed_of_snake():\n    return 5\n" + "\n".join(f"def other_{i}():\n    return {i}\n" for i in range(900)))
        found = survey.survey(self.space)
        self.assertEqual(survey.rank(self.space, found, "make the snake faster, more speed")[0], "speed.py")
        self.assertEqual(survey._comment_above(["# ------------ models", "class A:"], 2), "")
        self.assertEqual(survey.words_in("sizes") , survey.words_in("size"))
        text = survey.map_text(found, 4000, ["speed.py"])
        self.assertLessEqual(len(text), 4000)
        self.assertIn("speed_of_snake", text)
        view = survey.code_view(self.space, ["speed.py", "part1.py"], 5000, "speed_of_snake")
        self.assertLessEqual(len(view), 5100)
        self.assertIn("return 5", view)

    def test_notes_only_add_comments(self):
        for name, text, top in (("a.py", "#!/usr/bin/env python\nx = 1\n", 1), ("a.js", "'use strict';\nlet x = 1;\n", 0), ("a.css", '@charset "utf-8";\nbody { }\n', 1), ("a.html", "<!DOCTYPE html>\n<html></html>\n", 1)):
            new = notes.with_about(name, text, "What it is for */ -->")
            self.assertIn("@about What it is for", new.split("\n")[top])
            self.assertTrue(notes.same_code(name, text, new), name)
            self.assertEqual(survey.about_of(name, new), ("What it is for", "header"))
            self.assertEqual(notes.with_about(name, new, "Other").count("@about"), 1)
        self.assertEqual(notes.with_about("a.py", '"""Mine."""\n', "Other"), '"""Mine."""\n')
        log = notes.add_to_log(notes.add_to_log("", "## one\n"), "## two\n")
        self.assertLess(log.index("## two"), log.index("## one"))


if __name__ == "__main__":
    unittest.main()
