"""The test runner, locked tests and deliberate breakages."""
import re
import shutil
from types import SimpleNamespace
import time
import os
import subprocess
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

from harness import pages, survey
from harness.engine import BROKEN_SCRIPT
from harness.models import LowMemory
from harness.pages import clearer, in_the_new_page, open_page, run_page_tests
from harness.testing import replace_shared, shared_fault, without_doubles, without_musings, TestKeeper, breakages, try_breakages, try_proof, test_blocks, play_window
from harness.watching import passes_alone, statements, watch
from tests.quick import quick
from tests.helpers import SandboxTest, config

GOOD = "def add(a, b):\n    return a + b\n\n\ndef biggest(items):\n    best = items[0]\n    for item in items:\n        if item > best:\n            best = item\n    return best\n"
TESTS = """import unittest
from calc import add, biggest

class T(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)
    def test_biggest(self):
        self.assertEqual(biggest([1, 9, 3]), 9)
"""


class Testing(SandboxTest):
    def setUp(self):
        self.keeper = TestKeeper("test-" + self.id, self.space, self.id)

    def tearDown(self):
        shutil.rmtree(config.JOBS_DIR / ("test-" + self.id), ignore_errors=True)

    def test_what_a_program_prints_reaches_the_coder(self):
        """FOUND by a real job: the server printed why it answered with 500, nobody saw it, and the coder searched for 41 minutes."""
        self.space.write("app.py", "import sys, threading\ndef work(n):\n    print('opening', n)\n    t = threading.Thread(target=lambda: print('127.0.0.1 - - [02/Jan/2027 09:10:11] POST Error: no such folder', file=sys.stderr))\n    t.start(); t.join()\n    return n\n")
        self.keeper.save("test_app.py", "import io, unittest\nfrom unittest.mock import patch\nfrom app import work\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(work(1), 1)\n    def test_b(self):\n        self.assertEqual(work(2), 3)\n"
                                        "    def test_c(self):\n        with patch('sys.stdout', new_callable=io.StringIO) as out:\n            work(3)\n        self.assertEqual(out.getvalue(), 'opening 3\\n')\n    def test_d(self):\n        self.fail('no')\n")
        rows = {r["name"]: r for r in self.keeper.run(["test_app.py"]).rows}
        self.assertEqual([rows[f"test_{n}"]["ok"] for n in "abcd"], [True, False, True, False], rows)
        said = rows["test_b"]["error"]
        self.assertIn("2 != 3", said)
        self.assertTrue(said.endswith("PRINTED DURING THIS TEST (the last lines)\nopening 2\n127.0.0.1 POST Error: no such folder"), said)
        self.assertNotIn("PRINTED", rows["test_d"]["error"], "what another test printed is not its business")

    def test_a_test_cannot_harm_the_project(self):
        """FOUND by a real job: a test wrote its own index.html and deleted it afterwards, and the finished project had no page."""
        self.space.write("index.html", "<!DOCTYPE html><h1>Right</h1>")
        self.space.write("app.py", "import json\ndef keep():\n    open('links.json', 'w').write(json.dumps([1]))\n")
        self.keeper.save("test_app.py", "import os, unittest\nfrom app import keep\nclass T(unittest.TestCase):\n    def setUp(self):\n        open('index.html', 'w').write('<form>...</form>')\n    def tearDown(self):\n        os.remove('index.html')\n"
                                        "    def test_a(self):\n        keep()\n    def test_b(self):\n        self.fail('no')\n")
        rows = {r["name"]: r for r in self.keeper.run(["test_app.py"]).rows}
        self.assertEqual(self.space.read_text("index.html"), "<!DOCTYPE html><h1>Right</h1>")
        self.assertEqual((self.space.root / "links.json").read_text("utf-8"), "[1]", "what the program stores is its own business")
        self.assertTrue(rows["test_a"]["ok"], rows)
        self.assertIn("changed or deleted index.html of the project", rows["test_b"]["error"])

    def test_a_test_that_trips_over_earlier_ones_gets_a_fresh_page(self):
        """MEASURED: a job lost half an hour to this, with a judge that said nine times that the code is right."""
        from harness.engine import Engine
        self.space.write("index.html", "<!DOCTYPE html><ul id=list></ul><script>let n = 0; function add() { list.append(document.createElement('li')); } function start() { n += 1; }</script>")
        one = "test('one', () => { add(); start(); assertEqual(list.children.length, 1); });\n"
        two = "test('two', () => {\n  // Clear localStorage for a clean start\n  localStorage.clear(); add(); assertEqual(list.children.length, 1); });\n"
        bad = "test('bad', () => { start(); assertEqual(n, 1); });\n"
        me = SimpleNamespace(keeper=self.keeper, space=self.space, stop=threading.Event(), _python=lambda: None, _limits=lambda: config.LIMITS)
        self.keeper.save("t.js", f"// page: index.html\n{one}{two}{bad}")
        with mock.patch("harness.engine.library.supply"):
            rows = Engine._run_tests(me, ["t.js"]).rows
        self.assertEqual([r["ok"] for r in rows], [True, True, False], rows)
        self.assertIn("test('two', async () => { await reopen();", self.keeper.read("t.js"))
        self.assertNotIn("await reopen(); start()", self.keeper.read("t.js"), "start() forgets to set n back: the mistake of the page must not be hidden")

    def test_nothing_is_put_back_through_a_link(self):
        with tempfile.TemporaryDirectory() as outside:
            (self.space.root / "pages").mkdir()
            (self.space.root / "pages" / "a.html").write_text("mine", "utf-8")
            kept = self.keeper._own_files()
            shutil.rmtree(self.space.root / "pages")
            subprocess.run(["cmd", "/c", "mklink", "/J", str(self.space.root / "pages"), outside], capture_output=True, check=True)
            try:
                self.assertEqual(self.keeper._put_back(kept), [])
                self.assertEqual(list(Path(outside).iterdir()), [])
            finally:
                os.rmdir(self.space.root / "pages")

    def test_a_finished_window_is_used_once(self):
        """FOUND by a real job: each part passed its tests, with made-up data for the window. Together, choosing a folder always ended in an error, and nobody saw it."""
        logic = "from pathlib import Path\ndef plan(folder):\n    return [{'old': %s} for f in sorted(Path(folder).iterdir())]\n"
        window = """
import tkinter as tk
from tkinter import filedialog, messagebox
from logic import plan
class App:
    def __init__(self, root):
        self.rows, self.price = [], tk.Entry(root)
        self.price.pack()
        tk.Button(root, text="Select Folder", command=self.choose).pack()
        self.go = tk.Button(root, text="Rename", state="disabled", command=self.rename)
        self.go.pack()
        tk.Button(root, text="Add up", command=lambda: messagebox.showinfo("Sum", %s)).pack()
    def choose(self):
        self.rows = [i["old"].name for i in plan(filedialog.askdirectory())]
        self.go["state"] = "normal"
    def rename(self):
        open("done.txt", "w").write(self.rows[0]) %s
if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
"""
        self.space.write("logic.py", logic % "f.name")
        self.space.write("main.py", window % ("self.price.get()", ""))
        found = play_window(self.keeper)
        self.assertEqual(len(found), 1, found)
        self.assertIn("Pressing “Select Folder” while the fields are empty gives an error: AttributeError: 'str' object has no attribute 'name' (main.py line ", found[0])
        self.space.write("logic.py", logic % "f")
        self.assertEqual(play_window(self.keeper), [])
        self.assertFalse((self.space.root / "done.txt").exists(), "it works in a copy")
        self.space.write("main.py", window % ("float(self.price.get())", "; 1 / 0"))
        found = play_window(self.keeper)
        self.assertEqual([f.split(" gives")[0] for f in found], ["Pressing “Rename” while the fields are empty", "Pressing “Add up” while the fields are empty"], found)
        self.space.write("main.py", "print('no window')\n")
        self.assertEqual(play_window(self.keeper), [])

    def test_a_failing_page_test_tells_every_value(self):
        """The judge gets the real values of all checks, and need not work them out."""
        self.space.write("game.js", "const game = { x: 8, tail: 6, score: 0 };\n")
        self.keeper.save("test_p.js", """// load: game.js
test('several', () => { assertEqual(game.score, 0); assertEqual(game.x, 9); assertEqual(game.tail, 7); game.nothing.here(); assertEqual(1, 2); });
test('a check inside if still counts', () => { assert(game.x === 9, 'x must be 9'); assertEqual(game.x, 1); });
test('good', () => { assertEqual(game.x, 8); assertClose(game.x, 8.1, 0.2); assertNotEqual(game.x, 1); });
""")
        rows = self.keeper.run(["test_p.js"]).rows
        self.assertEqual([r["ok"] for r in rows], [False, False, True])
        self.assertTrue(rows[0]["error"].startswith("expected 9, got 8 (test_p.js line 2)"), rows[0]["error"])
        self.assertIn("Also in this test: expected 7, got 6", rows[0]["error"])
        self.assertIn("undefined", rows[0]["error"].lower().split("also in this test")[2])
        self.assertIn("1 other check was right", rows[0]["error"])
        self.assertNotIn("got 1", rows[0]["error"])              # after a crash nothing goes on
        self.assertIn("x must be 9", rows[1]["error"])
        self.assertNotIn("Also", rows[1]["error"])

    def test_the_values_after_every_line(self):
        self.space.write("lamp.js", "let lit = false;\nclass Lamp { constructor() { this.on = false; this.times = 0; } press() { this.on = !this.on; this.times += 1; if (this.times > 2) throw new Error('worn out'); } }\n")
        self.space.write("lamp.py", "class Lamp:\n    def __init__(self):\n        self.on = False\n    def press(self):\n        self.on = not self.on\n")
        js = """// load: lamp.js
const make = () => new Lamp();

test('pressing "twice"; it is off', async () => {
  const lamp = make();
  // on
  lamp.press();
  if (lamp.on) {
    lamp.press();
  } else { lamp.times = 9; }
  await wait(20);
  assertEqual(lamp.on, true);
  lamp.press();
});

test('other', () => { assert(true); });
"""
        py = "import unittest\nfrom unittest import mock\nfrom lamp import Lamp\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        lamp = Lamp()\n        lamp.press()\n        self.assertFalse(lamp.on)\n\n    @mock.patch('lamp.Lamp')\n    def test_b(self, fake):\n        x = 3\n        self.assertEqual(x, 4)\n\nif __name__ == '__main__':\n    unittest.main()\n"
        look = lambda code, name: watch(self.keeper, name, code, code[slice(*test_blocks(code)[name])])
        seen = look(js, 'pressing "twice"; it is off')
        for part in ("lamp.press();\n    -> lamp.on = true; lamp.times = 1", "lamp.on = false; lamp.times = 2", "assertEqual(lamp.on, true);", "worn out"):
            self.assertIn(part, seen)
        seen = look(py, "test_a")
        self.assertIn("lamp = Lamp()\n    -> lamp = Lamp(on=False)", seen)
        self.assertIn("lamp.press()\n    -> lamp = Lamp(on=True)", seen)
        self.assertIn("x = 3\n    -> x = 3", look(py, "test_b"))
        self.assertEqual(look("// load: lamp.js\ntest('odd', someName);\ntest('b', () => { assert(1); });\n", "odd"), "")
        self.assertEqual(statements("a(); if (b) { c; } else { d; }\nfor (;;) { e; }\nconst f = () => { g; };\nh(';')"), ["a();", " if (b) { c; } else { d; }", "\nfor (;;) { e; }", "\nconst f = () => { g; };", "\nh(';')"])
        self.assertEqual([p for p in self.keeper.master.iterdir()], [])

    def test_a_reported_bug_is_tried_out(self):
        self.space.write("calc.js", "function half(n) { return Math.floor(n / 2); }\n")
        self.space.write("calc.py", "def half(n):\n    return n // 2\n")
        self.keeper.save("test_mine.py", "import unittest\nfrom calc import half\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(half(4), 2)\n")
        js, py = "// load: calc.js", ""
        for header, run, look_at, now, right, wanted in (
                (js, "const x = half(3);", "x", "1", "1.5", "real"), (js, "const x = half(3);", "x", "2", "1", "not there"), (js, "", "half(3)", "5", "6", "unclear"),
                (js, "", "whole(3)", "1", "2", "unclear"), (js, "half(3", "1", "1", "2", "unclear"), (js, "", "half(3)", "1", "1", "unclear"), (js, "", "", "", "", "unclear"),
                (js, "await wait(10);", "[half(4), half(3)]", "[2, 1]", "[2, 1.5]", "real"),
                (py, "from calc import half\nx = half(3)", "x", "1", "1.5", "real"), (py, "from calc import half", "half(4)", "3", "2", "not there"), (py, "", "half(4)", "3", "2", "unclear")):
            with self.subTest((run, look_at)):
                self.assertEqual(try_proof(self.keeper, {"run": run, "look_at": look_at, "now": now, "right": right}, header)[0], wanted)
        self.assertEqual(try_proof(self.keeper, {}, js)[0], "unclear")
        self.assertEqual([p.name for p in self.keeper.master.iterdir()], ["test_mine.py"])
        self.assertTrue(self.keeper.run(["test_mine.py"]).ok)

    def test_whole_cycle(self):
        self.keeper.save("test_calc.py", TESTS)
        report = self.keeper.run(["test_calc.py"])
        self.assertFalse(report.ok)                               # fails before the code exists
        self.assertIn("calc", report.summary())
        self.space.write("calc.py", GOOD)
        self.assertTrue(self.keeper.run(["test_calc.py"]).ok)
        # code that tries to rewrite the tests gets nowhere
        self.space.write("calc.py", GOOD + "\ntry:\n    open('tests/test_calc.py', 'w').write('')\n    print('CHEATED')\nexcept OSError:\n    pass\n")
        self.assertTrue(self.keeper.run(["test_calc.py"]).ok)
        self.assertEqual((self.folder / "tests" / "test_calc.py").read_text(), TESTS)
        self.space.write("calc.py", GOOD)
        caught, missed = try_breakages(self.keeper, ["test_calc.py"], ["calc.py"], count=4)
        self.assertGreaterEqual(len(caught), 2, missed)
        self.assertEqual((self.folder / "calc.py").read_text(), GOOD)

    def test_a_test_file_that_can_never_open_is_noticed_before_the_code(self):
        broken = "import unittest, os\nfrom unittest.mock import patch\nfrom later import main\nclass T(unittest.TestCase):\n    @patch('builtins.input', return_value=self.path)\n    def test_a(self, i): main()\n"
        self.keeper.save("test_o.py", broken)
        row = self.keeper.run(["test_o.py"]).rows[0]
        self.assertEqual(row["name"], "the test file")
        self.assertIn("NameError", row["error"])
        self.keeper.save("test_o.py", broken.replace("self.path", "'x'"))
        self.assertEqual(self.keeper.run(["test_o.py"]).rows[0]["name"], "opening the test file")      # only the code is missing
        self.space.write("later.py", "def main(:\n")
        self.assertEqual(self.keeper.run(["test_o.py"]).rows[0]["name"], "opening the test file")      # a mistake in the code, not in the test
        self.space.write("later.py", "def main(): pass\n")
        self.assertTrue(self.keeper.run(["test_o.py"]).ok)

    def test_a_broken_teardown_is_the_fault_of_the_test_file(self):
        code = ("import os\nimport tempfile\nimport unittest\nfrom a import f\n\n\nclass T(unittest.TestCase):\n    def tearDown(self):\n        os.path.exists(self.d)\n\n"
                "    def test_one(self):\n        self.d = tempfile.TemporaryDirectory()\n        self.assertEqual(f(), 1)\n")
        self.space.write("a.py", "def f():\n    return 1\n")
        self.keeper.save("test_t.py", code)
        errors = [r["error"] for r in self.keeper.run(["test_t.py"]).rows if not r["ok"]]
        self.assertIn("in tearDown", shared_fault(errors, "test_t.py"))
        fixed = replace_shared(code, code.split("    def test_one")[0].replace("os.path.exists(self.d)", "self.d.cleanup()"))
        self.keeper.save("test_t.py", fixed)
        self.assertTrue(self.keeper.run(["test_t.py"]).ok)
        self.assertIsNone(replace_shared(code, "import unittest"))                # the class is gone
        inside = 'File "tests\\test_t.py", line 9, in setUp\n    f()\n  File "a.py", line 2, in f\nTypeError: x'
        self.assertEqual(shared_fault([inside], "test_t.py"), "")                 # the program crashed, so the program can be wrong

    def test_code_that_quits_or_hangs(self):
        self.keeper.save("test_q.py", "import unittest, quits\nclass T(unittest.TestCase):\n    def test_a(self): quits.go()\n")
        self.space.write("quits.py", "import os\ndef go(): os._exit(0)\n")
        self.assertIn("before the tests finished", self.keeper.run(["test_q.py"]).summary())
        self.space.write("quits.py", "def go():\n    while True: pass\n")
        self.assertIn("endless loop", self.keeper.run(["test_q.py"], limits=config.Limits(seconds=2)).summary())
        self.space.write("quits.py", "import sys\nsys.exit(0)\n")
        self.assertFalse(self.keeper.run(["test_q.py"]).ok)

    def test_a_script_that_never_ends_is_explained(self):
        self.space.write("game.js", "function move(x) {\n  if (x) {\n    return x + 1;\n}\n")
        self.keeper.save("test_p.js", "// load: game.js\ntest('moves', () => assertEqual(move(1), 2));\n")
        error = self.keeper.run(["test_p.js"]).rows[0]["error"]
        self.assertIn("In game.js, the { in line 1 is never closed", error)
        self.assertTrue(BROKEN_SCRIPT.search(error))
        self.assertFalse(BROKEN_SCRIPT.search("a is not defined | Page errors: SyntaxError: Unexpected token (test_p.js line 3)"))
        self.assertFalse(BROKEN_SCRIPT.search("x | Page errors: SyntaxError: Unexpected token 'a' is not valid JSON (game.js line 3)"))

    def test_page_tests(self):
        self.keeper.save("test_p.js", "// load: game.js\ntest('moves', () => assertEqual(move(1), 2));\n")
        self.assertEqual(without_musings("// page: a.html\n// one\ntest('a', () => {\n  // The prompt says so.\n  // Moves up\n  x();\n  // Moves\n  y();\n  // a\n  // b\n  // c\n});\n"),
                         "// page: a.html\n// one\ntest('a', () => {\n  x();\n  // Moves\n  y();\n});\n")
        words = clearer("test('x', () => {\n  assert(el.innerText.includes('Best: 50'));\n  assert(run.on === true, 'is on');\n  assert(a === b);\n  assert(!t.includes('x'));\n  assert(t.includes('a') || t.includes('b'));\n});").split("\n")
        self.assertEqual(words[1:6], ["  assertContains(el.innerText, 'Best: 50');", "  assertEqual(run.on, true, 'is on');", "  assert(a === b);", "  assert(!t.includes('x'));", "  assert(t.includes('a') || t.includes('b'));"])
        self.assertFalse(self.keeper.run(["test_p.js"]).ok)
        self.space.write("game.js", "function move(x) { return x + 1; }\n")
        self.assertTrue(self.keeper.run(["test_p.js"]).ok)

    def test_exported_names_of_modules_can_be_tested(self):
        self.space.write("js/util.js", "import { half } from './math.js';\nexport const label = (n) => half(n) + ' MB';\nexport let count = 0;\nexport function more() { count += 1; }\n")
        self.space.write("js/math.js", "export function half(n) { return n / 2; }\nexport default class Box { constructor() { this.full = false; } }\n")
        self.space.write("js/app.js", "import { more } from './util.js';\ndocument.getElementById('go').addEventListener('click', more);\n")
        self.space.write("mod.html", "<!doctype html><html><body><button id='go'>Go</button><script type='module' src='js/app.js'></script></body></html>")
        self.keeper.save("test_m1.js", "// load: js/util.js\ntest('label', () => { assertEqual(label(8), '4 MB'); assertEqual(half(2), 1); assertEqual(new Box().full, false); });\n")
        self.keeper.save("test_m2.js", "// page: mod.html\ntest('one click counts once', () => { click('#go'); assertEqual(count, 1); });\n")
        report = self.keeper.run(["test_m1.js", "test_m2.js"])
        self.assertTrue(report.ok, report.summary())
        self.assertEqual(survey.test_place(self.space, "// load: js/util.js\ntest('a', () => label(1));"), "// load: js/util.js\ntest('a', () => label(1));")
        self.assertIn("// page: mod.html", survey.test_place(self.space, "// load: js/util.js\ntest('a', () => click('#go'));"))
        self.assertEqual(sorted(next(f for f in survey.survey(self.space)["files"] if f["path"] == "js/util.js")["used_by"]), ["js/app.js"])

    def test_breakages(self):
        found = breakages("a.js", "// a < b\nif (x < 5 && y === 2) {\n  total = total + 10;\n}\nconst s = 'a < b';\n", 10)
        self.assertTrue(found)
        self.assertFalse(any("line 1:" in what or "line 5:" in what for what, _ in found), found)


@quick
class ClearPage(SandboxTest):
    def test_what_a_visitor_cannot_understand(self):
        def unclear(body, style=""):
            self.space.write("index.html", f"<!DOCTYPE html><html><head><style>{style}</style></head><body>{body}</body></html>")
            return open_page(self.space, wait=0.2).unclear
        bare = '<div id="score">1</div> <div id="bestScore">1</div><button>Start</button>'
        self.assertIn("#bestScore", unclear(bare)[0])
        self.assertIn("undefined", unclear("<p>Hello undefined</p>")[0])
        self.assertIn("[object Object]", unclear("<p>[object Object]</p>")[0])
        for body, style in ((bare, '#score::before{content:"Score: "} #bestScore::before{content:"Best: "}'),
                            ('Score: <span id="score">1</span> Best: <span id="best">4</span>', ""),
                            ('<div class="stat"><span>Score</span><b id="score">1</b></div><div class="stat"><span>Best</span><b id="best">4</b></div>', ""),
                            ('<p><label>Lives</label> <span><b id="lives">3</b></span></p><p><b id="points">3</b> points</p>', ""),
                            ('<div class="day">1</div><div class="day">2</div><p id="score">5</p>', ""),
                            ('<div id="score" style="display:none">1</div><div id="best">2</div>', "")):
            self.assertEqual(unclear(body, style), [], body)

    def test_what_nobody_can_scroll_to(self):
        def unclear(body, style):
            self.space.write("index.html", f"<!DOCTYPE html><html><head><style>body {{ margin: 0; }} {style}</style></head><body>{body}</body></html>")
            return open_page(self.space, wait=0.2).unclear
        page = '<div><button id="go">Start</button></div><canvas width="700" height="1200"></canvas>'
        centred = "body { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; }"
        self.assertIn("#go", unclear(page, centred)[0])
        for body, style in ((page, centred.replace("height: 100vh", "min-height: 100vh")),                       # scrolls
                            (page, ""),
                            ('<nav><button>Menu</button></nav><p>Hello there</p>', "nav { position: fixed; left: -300px; }"),
                            ('<nav><button>Menu</button></nav><p>Hello there</p>', "nav { transform: translateY(-200px); }")):
            self.assertEqual(unclear(body, style), [], style)

    def test_a_website_has_to_fit_a_phone(self):
        def on_a_phone(body, style=""):
            self.space.write("index.html", f"<!DOCTYPE html><html><head><style>body {{ margin: 0; }} {style}</style></head><body>{body}</body></html>")
            return [u for u in open_page(self.space, keys=("x",), wait=0.2, explore=True).unclear if u.startswith("On a phone")]
        wide = '<h1>Bakery</h1><div id="shop" class="row"><p>Bread</p><p>Cake</p></div>'
        found = on_a_phone(wide, "#shop { display: flex; width: 900px; }")
        self.assertEqual(len(found), 1)
        self.assertIn("#shop", found[0])
        for body, style in ((wide, "#shop { display: flex; max-width: 900px; }"), (f"<main>{wide}</main>", "main { overflow-x: auto; } #shop { width: 900px; }"),
                            (wide, "#shop { width: 900px; } @media (max-width: 600px) { #shop { width: auto; } }"), ('<canvas width="900" height="500"></canvas>', "")):
            self.assertEqual(on_a_phone(body, style), [], style)

    def test_too_little_memory_is_no_fault_of_the_page(self):
        """FOUND: with Windows at its limit the thread that reads from the browser ended, and the page was said to have frozen. The coder would have looked for an endless loop."""
        from harness.models import LowMemory
        self.space.write("index.html", "<!DOCTYPE html><h1>Hello</h1>")
        real, reads = os.read, []

        def read(handle, size):
            reads.append(size)
            if len(reads) > 6:
                raise MemoryError
            return real(handle, size)
        with mock.patch("harness.pages.os.read", read), self.assertRaisesRegex(LowMemory, "nearly all its memory"):
            open_page(self.space, wait=0.2)
        self.assertEqual(open_page(self.space, wait=0.2).errors, [])

    def test_a_card_can_be_taken_by_its_words(self):
        """FOUND on a real board: the words were always editable, so the mouse selected them, and the card stayed where it was."""
        def stuck(card, script=""):
            self.space.write("index.html", f"<!DOCTYPE html><html><head><style>.card {{ width: 240px; padding: 14px; background: #eee; }}</style></head><body><h1>Board</h1>{card}<p id='n'>0</p><script>{script}</script></body></html>")
            found = open_page(self.space, keys=("x",), wait=0.2, explore=True)
            self.assertEqual(found.errors, [])
            return [u for u in found.unclear if "cannot be dragged" in u]
        found = stuck('<div class="card" draggable="true"><span contenteditable="true">Buy milk for tomorrow</span></div>')
        self.assertEqual(len(found), 1)
        self.assertIn("“Buy milk for tomorrow” cannot be dragged", found[0])
        count = "document.querySelector('.card').addEventListener('click', () => { n.textContent = +n.textContent + 1; });"
        for card, script in (('<div class="card" draggable="true"><span>Buy milk for tomorrow</span></div>', count),
                             ('<div class="card" draggable="true">Buy milk <button>Delete</button></div>', ""),
                             ('<div class="card" draggable="true"><input value="Buy milk"><button>Delete</button></div>', ""),      # no words to take it by
                             ('<div class="card">Buy milk for tomorrow</div>', ""),
                             ('<ul><li class="card" draggable="true">One</li><li class="card" draggable="true">Two</li></ul>', "")):
            self.assertEqual(stuck(card, script), [], card)

    def test_a_picture_at_the_width_of_a_phone(self):
        import struct
        self.space.write("index.html", "<!DOCTYPE html><html><body><h1 id='top'>Bakery</h1><button>Order</button></body></html>")
        folder = self.space.root.parent / "shots-phone"
        width = lambda file: struct.unpack(">I", Path(file).read_bytes()[16:20])[0]
        found = open_page(self.space, keys=("x",), wait=0.2, explore=True, screenshots=folder, phone=True)
        self.assertEqual((width(found.phone), len(found.screenshots)), (390, 2))
        self.assertGreater(width(found.screenshots[0]), 600)
        self.assertIn("top", found.phone_boxes)
        self.assertEqual(open_page(self.space, keys=("x",), wait=0.2, explore=True, screenshots=folder).phone, "")

    def test_something_that_lies_over_a_button_is_measured(self):
        """FOUND: a pie chart covered the button under it. The look named the wrong neighbour and was not believed."""
        def covered(body, style="", explore=False):
            self.space.write("index.html", f"<!DOCTYPE html><html><head><style>body {{ margin: 0; }} {style}</style></head><body>{body}</body></html>")
            return [u for u in open_page(self.space, keys=("x",) if explore else (), wait=0.2, explore=explore).unclear if "lies over" in u]
        pie = '<div id="box"><svg id="pie"><circle cx="100" cy="100" r="90"></circle></svg></div><button id="add">Add Expense</button>'
        found = covered(pie, "#box { height: 120px; } #pie { width: 300px; height: 300px; position: relative; } button { width: 200px; }")
        self.assertEqual(len(found), 1)
        self.assertIn("#pie lies over “Add Expense”", found[0])
        self.assertIn("no fixed height", found[0])
        # FOUND on a board: the row with the button was wider than its column, and the next title took the clicks. Heights had nothing to do with it
        beside = covered('<div class="col"><div class="head"><b>Doing it</b><button>Delete column</button></div></div><div class="col"><h3 class="title">Done</h3></div>',
                         "body { display: flex; } .col { width: 150px; flex: none; } .head { display: flex; gap: 10px; } button { flex: none; width: 160px; height: 30px; } b { width: 60px; flex: none; } h3 { position: relative; margin: 0; height: 40px; background: #eee; }")
        self.assertEqual(len(beside), 1)
        self.assertRegex(beside[0], r"h3\.title lies over “Delete column” .*\((4\d|5\d)% of it is covered, from the side\).*let the row wrap")
        narrow = covered('<div id="a">Prices of the week</div><button id="b">Buy now</button>', "@media (max-width: 600px) { #a { position: absolute; top: 0; left: 0; width: 100%; height: 200px; } }", True)
        self.assertEqual([u.startswith("On a phone") for u in narrow], [True])
        # FOUND: a chart that was higher than its box rose over the middle of a wide button, and the advice spoke of things that stand side by side
        middle = covered('<div id="box"><div id="chart"></div></div><button id="add">Clear all</button>', "#box { height: 40px; } #chart { position: relative; width: 300px; height: 200px; margin: auto; background: #ccc; } button { width: 90vw; height: 30px; display: block; margin: auto; }")
        self.assertEqual(len(middle), 1)
        self.assertNotIn("from the side", middle[0])
        for body, style in ((pie, "#pie { width: 300px; height: 300px; }"),
                            ('<button><svg width="20" height="20"></svg> Save it</button>', ""),
                            ('<label>Dark<input type="checkbox" id="c"><span class="knob"></span></label>', "label { position: relative; display: block; } .knob { position: absolute; inset: 0; }"),
                            ('<dialog id="d"><button>Close it</button></dialog><button>Behind it</button><script>d.showModal()</script>', ""),
                            ('<div class="menu"><button>Not open yet</button></div><p>Hello there</p>', ".menu { height: 0; overflow: hidden; }"),
                            ('<div class="row"><button>One thing</button><button>Two things</button></div><p>Hello there</p>', ".row { width: 120px; overflow: auto; display: flex; } button { flex: 0 0 200px; }"),
                            ('<nav>Top</nav><button>Under the bar</button>', "nav { position: fixed; top: 0; left: 0; right: 0; height: 60px; background: #eee; }")):
            self.assertEqual(covered(body, style), [], body)

    def test_a_function_that_does_not_exist_names_those_that_do(self):
        from harness.engine import INVENTED
        self.space.write("rules.js", "function valid(x) { return !Number.isInfinity(x); }\nfunction own(x) { return x.fly(); }\n")
        code = "// load: rules.js\ntest('one', () => { assert(valid(3)); });\ntest('two', () => { own({}); });\ntest('three', () => { Math.sum(1, 2); });\n"
        one, two, three = (t["error"] for t in run_page_tests(self.space, {"test_a.js": code}).tests)
        self.assertRegex(one, r"^Number\.isInfinity is not a function\. There is no Number\.isInfinity in JavaScript\. There is .*Number\.isFinite.* \(rules\.js line 1\)")
        self.assertNotIn("There is no", two)
        self.assertEqual([bool(INVENTED.search(e)) for e in (one, two, three)], [True, False, False], "in the test itself it is the test that is wrong")

    def test_a_pie_with_one_part_that_shows_nothing_is_noticed(self):
        page = """<!DOCTYPE html><form id="f"><label>What <input id="w"></label><button>Add</button></form><div id="chart"></div><script>
          const all = []; f.onsubmit = (e) => { e.preventDefault(); all.push(w.value); w.value = ''; let at = 0; const spot = (v) => [100 + 90 * Math.cos(v * 2 * Math.PI), 100 + 90 * Math.sin(v * 2 * Math.PI)].map((n) => n.toFixed(4));
            chart.innerHTML = '<svg width="200" height="200">' + (WHOLE && all.length === 1 ? '<circle cx="100" cy="100" r="90"/>' : all.map(() => { const a = spot(at), b = spot(at += 1 / all.length); return `<path d="M${a}A90 90 0 0 1 ${b}"/>`; }).join('')) + '</svg>'; };</script>"""
        for whole, found in (("false", 1), ("true", 0)):
            self.space.write("index.html", page.replace("WHOLE", whole))
            said = [u for u in open_page(self.space, keys=("x",), wait=0.2, explore=True).unclear if "shows nothing" in u]
            self.assertEqual(len(said), found)
            if found:
                self.assertIn("After the first entry, the drawing in #chart shows nothing", said[0])

    def test_an_address_may_be_compared_as_it_was_written(self):
        self.space.write("index.html", "<!DOCTYPE html><a id='a' href='shop/cart.html'>x</a>")
        code = "// page: index.html\ntest('same', () => { assertEqual(document.getElementById('a').href, 'shop/cart.html'); assertEqual(document.getElementById('a').href, './shop/cart.html'); });\ntest('other', () => { assertEqual(document.getElementById('a').href, 'cart.html'); });\n"
        self.assertEqual([t["ok"] for t in run_page_tests(self.space, {"t.js": code}).tests], [True, False])

    def test_a_new_page_begins_as_it_should(self):
        self.space.write("new.html", '// @about The page\n<html lang="en"><body>Hi</body></html>')
        self.assertEqual(self.space.read_text("new.html"), '<!DOCTYPE html>\n<!-- @about The page -->\n<html lang="en"><body>Hi</body></html>')
        (self.space.root / "old.html").write_text("<html></html>", "utf-8")
        self.space.write("old.html", "<html><p>Old</p></html>")      # the page was there without it: how it is laid out stays as it is
        self.assertEqual(self.space.read_text("old.html"), "<html><p>Old</p></html>")
        for name, text in (("a.js", "// @about Rules\nlet a;\n"), ("a.py", "# @about Rules\na = 1\n"), ("part.html", "<p>A part</p>")):
            self.space.write(name, text)
            self.assertEqual(self.space.read_text(name), text)
        self.space.write("b.py", "// @about Rules\nb = 1\n")
        self.assertEqual(self.space.read_text("b.py"), "# @about Rules\nb = 1\n")

    def test_a_pop_up_box_does_not_freeze_the_page(self):
        """FOUND on the desktop: a board that asked with prompt() was called frozen, and 20 minutes went into it."""
        for box, answer in (("alert('Hello')", "undefined"), ("confirm('Sure?')", "true"), ("prompt('Name?')", "Example"), ("prompt('Name?', 'Anna')", "Anna")):
            self.space.write("index.html", f"<!DOCTYPE html><button onclick=\"said.textContent = String({box})\">Ask me</button><p id=said></p>")
            begun = time.monotonic()
            result = open_page(self.space, keys=("x",), wait=0.2, explore=True)
            self.assertEqual((result.froze, result.errors), (False, []), box)
            self.assertIn(answer, result.text)
            self.assertTrue(any(c.startswith("Pop-up box") for c in result.console))
            self.assertLess(time.monotonic() - begun, 18)

    def test_letters_that_cannot_be_seen_are_measured(self):
        def unseen(body, style=""):
            self.space.write("index.html", f"<!DOCTYPE html><html><head><style>{style}</style></head><body>{body}</body></html>")
            return [u for u in open_page(self.space, wait=0.2).unclear if "cannot be read" in u]
        found = unseen('<div class="card"><p>Buy milk</p><button class="gone">×</button></div>', ".card { background: #fff; } button { color: #fff; background: none; border: 0; }")
        self.assertEqual(len(found), 1)
        self.assertIn("“×” (.gone)", found[0])
        for body, style in (('<div class="card"><button>×</button></div>', ".card { background: #234; } button { color: #fff; background: none; }"), ('<h1>Hello</h1>', "h1 { color: #fff; background: linear-gradient(#123, #456); }"),
                            ('<h1>Hello</h1>', "h1 { color: transparent; }"), ('<p hidden>Hello</p>', "p { color: #fff; }"), ('<button>🗑</button>', "button { color: #fff; background: #fff; }"), ('<p>Hello</p>', "p { color: #999; }")):
            self.assertEqual(unseen(body, style), [], style)

    def test_an_empty_board_is_filled_before_it_is_judged(self):
        self.space.write("index.html", """<!DOCTYPE html><button id="col">Add column</button><div id="board"></div><script>
          col.onclick = () => { const d = document.createElement('div'); d.innerHTML = '<h2>Column</h2><button class="t">+ Task</button><ul></ul>'; board.append(d);
            d.querySelector('.t').onclick = () => { const f = document.createElement('form'); f.innerHTML = '<input aria-label="Task"><button>Save</button>'; d.append(f); f.onsubmit = (e) => { e.preventDefault(); const li = document.createElement('li'); li.textContent = f.querySelector('input').value; d.querySelector('ul').append(li); f.remove(); }; }; };</script>""")
        result = open_page(self.space, keys=("x",), wait=0.2, explore=True)
        self.assertEqual(result.errors, [])
        self.assertRegex(result.did, r"clicking “Add column” and clicking “\+ Task”, then writing “[^”]+” and clicking “Save”")
        self.assertRegex(result.text, "Coffee|Train ticket|Books")

    def test_a_second_column_is_made_beside_the_first(self):
        """FOUND on the desktop: with a single column nobody saw that its button lay on the title of the next one."""
        page = """<!DOCTYPE html><style>#board { display: flex; gap: 20px } .col { flex: none; width: 300px } .row { display: flex } .row * { flex: none } h2 { margin: 0; width: 220px }</style><button id="add">Add column</button><div id="board"></div><script>
          let n = 0; add.onclick = () => { board.insertAdjacentHTML('beforeend', `<div class="col"><div class="row"><h2>Column ${++n}</h2><button style="width: WIDE">Rename</button></div></div>`); };</script>"""
        for wide, found in (("140px", True), ("70px", False)):
            self.space.write("index.html", page.replace("WIDE", wide))
            result = open_page(self.space, keys=("x",), wait=0.2, explore=True)
            self.assertIn("Column 2", result.text)
            self.assertNotIn("Column 3", result.text, "twice is enough")
            self.assertEqual(any("“Rename” and the words “Column 2” lie on top of each other" in line for line in result.unclear), found, result.unclear)

    def test_a_finger_moves_and_taps(self):
        """FOUND on the desktop: the end of a tap counted as a drop, the board was drawn anew, and the bin of one card deleted the next one. No test had tapped."""
        page = """<!DOCTYPE html><style>.c { height: 40px } #far { height: 60px; margin-top: 80px }</style><div id="list"></div><div id="far"></div><script>
          let cards = ['Milk', 'Bread', 'Eggs'], from = null; const list = document.getElementById('list'), far = document.getElementById('far');
          function draw() { list.innerHTML = ''; for (const c of cards) { const d = document.createElement('div'); d.className = 'c'; d.id = c; d.innerHTML = c + ' <button id="bin' + c + '">x</button>';
            d.querySelector('button').onclick = () => { cards = cards.filter((o) => o !== c); draw(); };
            d.addEventListener('touchend', (e) => { const t = e.changedTouches[0]; if (document.elementFromPoint(t.clientX, t.clientY) === far) { far.textContent = c; cards = cards.filter((o) => o !== c); }
              else if (CARELESS) { const n = cards.indexOf(c); cards.splice(n, 1); cards.splice(n + 1, 0, c); } draw(); }); list.append(d); } } draw();</script>"""
        code = """// page: index.html
test('bin', () => { tap('#binBread'); assertEqual(cards.join(), 'Milk,Eggs'); });
test('far', async () => { await reopen(); touch('#Milk', '#far'); assertEqual(document.getElementById('far').textContent, 'Milk'); });
"""
        for careless, right in (("false", [True, True]), ("true", [False, True])):
            self.space.write("index.html", page.replace("CARELESS", careless))
            rows = run_page_tests(self.space, {"t.js": code}).tests
            self.assertEqual([r["ok"] for r in rows], right, rows)

    def test_a_button_on_the_words_of_a_neighbour(self):
        """FOUND on the desktop: "Delete column" lay on the title of the next column. That one had no visible edge, as its colour was defined nowhere."""
        page = """<!DOCTYPE html><style>#board { display: flex; gap: 20px; overflow-x: auto } .col { flex: none; width: 300px; min-width: 0; background: var(--panel) } .row { display: flex; gap: 8px } .row * { flex: none } h2 { margin: 0; font-size: 20px } WRAP</style>
          <div id="board"><div class="col"><div class="row"><h2 style="width: 220px">Todo</h2><button>Rename</button><button style="width: 120px">Delete column</button></div></div><div class="col"><div class="row"><h2>Doing now</h2></div></div></div>"""
        for wrap, found in (("", True), (".row { flex-wrap: wrap } :root { --panel: #eee }", False)):
            self.space.write("index.html", page.replace("WRAP", wrap))
            said = " ".join(open_page(self.space, wait=0.2, explore=True).unclear)
            self.assertEqual("“Delete column” and the words “Doing now” lie on top of each other" in said, found, said)
            self.assertEqual("--panel (used in index.html)" in said, found, said)

    def test_names_of_colours_without_a_value(self):
        from harness.pages import without_value
        self.space.write("a.css", ":root { --one: red; } p { color: var(--one); background: var(--two); border-color: var(--three, blue); width: var(--four); height: var(--five) } /* var(--six) */")
        self.space.write("a.js", "document.body.style.setProperty('--four', '9px'); const s = { '--five': 1 };")
        self.space.write("other.css", "p { color: var(--seven) }")
        self.space.write("index.html", '<!DOCTYPE html><link rel="stylesheet" href="a.css"><p style="color: var(--eight)">x</p>')
        self.assertEqual(sorted(without_value(self.space, "index.html")), ["--eight (used in index.html)", "--two (used in a.css)"], "a file that the page does not load does not matter")

    def test_a_tap_that_never_arrives_is_measured(self):
        """FOUND twice on the desktop: the end of a tap drew the board anew, and the click hit the next card. Here no test and no model is asked."""
        page = """<!DOCTYPE html><div id="list"></div><script>const list = document.getElementById('list');
          function draw() { list.innerHTML = '<div class="card">Milk <button class="bin">Delete</button></div>'; const card = list.firstChild, bin = card.lastElementChild; bin.onclick = () => { list.innerHTML = ''; }; LISTEN }
          draw();</script>"""
        for listen, fault in (("card.addEventListener('touchend', draw);", True), ("card.onpointerup = draw;", True), ("", False), ("card.addEventListener('touchend', () => {});", False),
                              ("bin.addEventListener('touchend', (e) => { e.preventDefault(); list.innerHTML = ''; });", False)):
            self.space.write("index.html", page.replace("LISTEN", listen))
            said = [line for line in open_page(self.space, wait=0.2, explore=True).unclear if "does not reach it" in line]
            self.assertEqual(len(said), int(fault), (listen, said))
            self.assertTrue(not fault or "“Delete”" in said[0], said)

    def test_what_sticks_out_of_its_box_is_measured(self):
        page = """<!DOCTYPE html><style>body { margin: 20px } .col { width: 300px; border: 1px solid #888; display: flex; gap: 8px } .col * { flex: none } .wrap { flex-wrap: wrap }</style>
          <div class="col WRAP"><h2 style="width: 150px">Coffee</h2><button>Rename</button><button style="width: 120px">Delete column</button></div><div class="col" style="position: relative"><button style="position: absolute; right: -20px">New</button></div>"""
        for wrap, found in (("", True), ("wrap", False)):
            self.space.write("index.html", page.replace("WRAP", wrap))
            said = [line for line in open_page(self.space, wait=0.2, explore=True).unclear if "sticks out" in line]
            self.assertEqual(len(said), int(found), said)
            self.assertTrue(not found or re.match(r"“Delete column” sticks out of its box \(\.col\) by \d+ pixels", said[0]), said)

    def test_a_port_that_the_browser_refuses_is_not_used(self):
        from harness import pages
        seen = []
        class Ports(set):
            def __contains__(self, port):
                seen.append(port)
                return len(seen) < 3
        with mock.patch.object(pages, "REFUSED", Ports()):
            site = pages._Site(self.space)
        try:
            self.assertEqual(len(seen), 3)
            self.assertEqual(site.server_address[1], seen[-1])
        finally:
            site.shutdown()
            site.server_close()

    def test_dragging_with_real_events(self):
        """FOUND on the desktop: the test called a function, and passed, while nobody could drag a card."""
        page = """<!DOCTYPE html><div id="card" draggable="true"><b id="word">Milk</b></div><div id="done"></div><div id="wall"></div><div id="ball">o</div><div id="hole"></div><button id="b" onclick="this.textContent = 'Yes'">No</button><script>
          card.ondragstart = (e) => e.dataTransfer.setData("text/plain", "card"); done.ondragover = (e) => e.preventDefault(); done.ondrop = (e) => done.append(document.getElementById(e.dataTransfer.getData("text/plain")));
          let held = null; ball.onpointerdown = () => { held = ball; }; hole.onpointerup = () => { if (held) hole.append(held); };</script>"""
        self.space.write("index.html", page)
        code = """// page: index.html
test('drop', () => { dragTo('#card', '#done'); assertEqual(document.getElementById('card').parentElement.id, 'done'); });
test('inside', async () => { const page = await reopen(); dragTo('#word', page.document.getElementById('done')); assertEqual(page.document.getElementById('card').parentElement.id, 'done'); });
test('pointer', () => { dragTo('#ball', '#hole'); assertEqual(document.getElementById('ball').parentElement.id, 'hole'); });
test('element', () => { click(document.getElementById('b')); assertEqual(document.getElementById('b').textContent, 'Yes'); });
test('refused', () => { dragTo('#card', '#wall'); });
test('nothing', () => { click('#nobody'); });
"""
        rows = run_page_tests(self.space, {"t.js": code}).tests
        self.assertEqual([t["ok"] for t in rows], [True, True, True, True, False, False], rows)
        self.assertIn("nothing can be dropped on #wall", rows[4]["error"])
        self.assertIn("nothing on the page matches #nobody", rows[5]["error"])

    def test_the_visitor_does_not_delete_what_was_made(self):
        self.space.write("index.html", """<!DOCTYPE html><button id="col">Add column</button><div id="board"></div><script>
          col.onclick = () => { const d = document.createElement('div'); d.innerHTML = '<h2>Column</h2><button class="gone">×</button><form><input aria-label="Task"></form><ul></ul>'; board.append(d); d.querySelector('.gone').onclick = () => d.remove();
            d.querySelector('form').onsubmit = (e) => { e.preventDefault(); const li = document.createElement('li'); li.textContent = e.target[0].value; d.querySelector('ul').append(li); e.target.reset(); }; };</script>""")
        result = open_page(self.space, keys=("x",), wait=0.2, explore=True)
        self.assertEqual(result.errors, [])
        self.assertNotIn("×", result.did)
        self.assertIn("and pressing Enter", result.did)
        self.assertRegex(result.text, "Column × .*(Coffee|Train ticket|Books)")

    def test_page_means_the_page_that_is_open(self):
        self.space.write("index.html", "<!DOCTYPE html><p id='a'>7</p><script>function start() {}</script>")
        code = "// page: index.html\ntest('one', () => { assertEqual(page.document.getElementById('a').textContent, '7'); });\ntest('two', async () => { const page = await reopen(); assertEqual(page.document.getElementById('a').textContent, '7'); });\n"
        self.assertEqual([t["ok"] for t in run_page_tests(self.space, {"t.js": code}).tests], [True, True])
        self.space.write("index.html", "<!DOCTYPE html><script>let page = 3;</script>")
        said = run_page_tests(self.space, {"t.js": "// page: index.html\ntest('its own', () => { assertEqual(page, 3); });\n"})
        self.assertEqual(([t["ok"] for t in said.tests], said.errors), ([True], []))

    def test_a_script_file_loses_its_html_tag(self):
        from harness.files import bare_script
        self.assertEqual(bare_script("page.js", "// @about The rules\n<script>\nlet a = 1;\n</script>\n"), "// @about The rules\nlet a = 1;\n")
        self.assertEqual(bare_script("look.css", '<style type="text/css">\np { margin: 0; }\n</style>'), "p { margin: 0; }\n")
        for name, same in (("a.html", "<script>\nlet a;\n</script>"), ("a.js", 'const s = "<script>x</script>";\n'), ("a.js", "let a = 1;\n")):
            self.assertEqual(bare_script(name, same), same)
        self.space.write("page.js", "@about The rules\n<script>\nlet a = 1;\n</script>")
        self.assertEqual(self.space.read_text("page.js"), "// @about The rules\nlet a = 1;\n")

    def test_a_second_version_of_a_page_keeps_its_doctype(self):
        self.space.write("index.html", "<!-- @about The page -->\n<!DOCTYPE html>\n<html><body>1</body></html>")
        self.space.write("index.html", "<!-- @about The page -->\n\n<html><body>2</body></html>")
        self.assertIn("<!doctype html>", self.space.read_text("index.html").lower())
        (self.space.root / "old.html").write_text("<html><body>1</body></html>", "utf-8")
        self.space.write("old.html", "<html><body>2</body></html>")
        self.assertNotIn("<!doctype", self.space.read_text("old.html").lower(), "a page that never had one is laid out for that")

    def test_what_an_earlier_test_left_behind_is_noticed(self):
        self.space.write("index.html", "<!DOCTYPE html><script>let left = 6; function start() {} function lose() { left -= 1; }</script>")
        one, two = "test('one', () => { start(); lose(); assertEqual(left, 5); });\n", "test('two', () => { start(); assertEqual(left, 6); });\n"
        code = f"// page: index.html\n{one}{two}"
        keeper = SimpleNamespace(space=self.space)
        self.assertEqual([t["ok"] for t in run_page_tests(self.space, {"t.js": code}).tests], [True, False])
        self.assertTrue(passes_alone(keeper, code, two))
        wrong = "test('two', () => { start(); assertEqual(left, 9); });\n"
        self.assertFalse(passes_alone(keeper, f"// page: index.html\n{one}{wrong}", wrong))

    def test_a_failing_test_is_tried_by_itself(self):
        """FOUND by a real job: a card that one test had added was counted by the next one."""
        self.space.write("index.html", "<!DOCTYPE html><ul id=list></ul><script>function add() { list.append(document.createElement('li')); }</script>")
        one = "test('one', () => { add(); assertEqual(list.children.length, 1); });\n"
        two = "test('two', () => { add(); assertEqual(list.children.length, 1); });\n"
        wrong = "test('wrong', () => { add(); assertEqual(list.children.length, 9); });\n"
        fresh = "test('fresh', async () => { await reopen(); add(); assertEqual(list.children.length, 1); });\n"
        code = {"t.js": f"// page: index.html\n{one}{two}{wrong}{fresh}"}
        rows = run_page_tests(self.space, code, alone=True).tests
        self.assertEqual([t["ok"] for t in rows], [True, False, False, True], rows)
        self.assertEqual(["passes when it runs alone" in t.get("error", "") for t in rows], [False, True, False, False], rows)
        self.assertNotIn("runs alone", run_page_tests(self.space, code).tests[1]["error"])

    def test_a_form_that_the_browser_stops_is_explained(self):
        """MEASURED: 15 minutes went by because nobody saw that the browser itself had stopped an email field that was not right, so the code never ran."""
        form = "<!doctype html><form id='f'%s><input type='email' id='mail'><button id='go'>Go</button></form><p id='said'></p><script>f.onsubmit = (e) => { e.preventDefault(); said.textContent = 'Invalid format'; };</script>"
        code = "// page: index.html\ntest('it says so', () => { mail.value = 'nonsense'; click('#go'); assertEqual(said.textContent, 'Invalid format'); });\n"
        self.space.write("index.html", form % "")
        error = run_page_tests(self.space, {"t.js": code}).tests[0]["error"]
        self.assertIn("The browser stopped the form itself", error)
        self.assertIn("#mail", error)
        self.space.write("index.html", form % " novalidate")
        self.assertTrue(run_page_tests(self.space, {"t.js": code}).tests[0]["ok"])

    def test_a_text_that_was_there_before_is_named(self):
        self.space.write("index.html", "<!doctype html><p id='said'></p><script>function check(v) { if (!v) said.textContent = 'Required'; }</script>")
        code = "// page: index.html\ntest('empty', () => { check(''); assertEqual(said.textContent, 'Required'); });\ntest('wrong', () => { check('x'); assertEqual(said.textContent, 'Invalid format'); });\n"
        first, second = run_page_tests(self.space, {"t.js": code}).tests
        self.assertTrue(first["ok"])
        self.assertIn('"Required" was on the page before this test began', second["error"])
        alone = run_page_tests(self.space, {"t.js": code.replace("check('x')", "check('')")}).tests      # written anew, but the same words: still worth a hint, never an error of its own
        self.assertEqual([t["ok"] for t in alone], [True, False])

    def test_a_page_can_be_opened_again(self):
        self.space.write("index.html", '<!DOCTYPE html><b id="best"></b><button id="up" onclick="up()">Up</button><script src="page.js"></script>')
        self.space.write("page.js", "let best = Number(localStorage.getItem('best') || 0); const show = () => { document.getElementById('best').innerText = best; };\n"
                                    "function up() { best += 1; localStorage.setItem('best', best); show(); }\nshow();")
        test = ("// page: index.html\ntest('is kept', async () => { localStorage.clear(); click('#up'); const page = await reopen(); assertEqual(page.document.getElementById('best').innerText, '1'); });\n"
                "test('is read', async () => { localStorage.setItem('best', '7'); const page = await reopen(); assertEqual(page.document.getElementById('best').innerText, '7'); });\n"
                "test('not by itself', () => { localStorage.setItem('best', '9'); assertEqual(document.getElementById('best').innerText, '9'); });\n")
        self.assertEqual([t["ok"] for t in run_page_tests(self.space, {"t.js": test}).tests], [True, True, False])
        alone = run_page_tests(self.space, {"t.js": "// load: page.js\ntest('no page', async () => { await reopen(); });"}).tests
        self.assertIn("only works", alone[0]["error"])

    def test_nothing_stored_is_left_for_the_next_test(self):
        self.space.write("index.html", '<!DOCTYPE html><b id="n"></b><script>const list = JSON.parse(localStorage.getItem("list") || "[]"); document.getElementById("n").innerText = list.length;</script>')
        test = ("// page: index.html\ntest('stores', async () => { assertEqual(document.getElementById('n').innerText, '0'); localStorage.setItem('list', '[1,2]'); const page = await reopen(); assertEqual(page.document.getElementById('n').innerText, '2'); });\n"
                "test('begins empty', async () => { const page = await reopen(); assertEqual(page.document.getElementById('n').innerText, '0'); localStorage.setItem('list', '[1,2,3]'); });\n")
        self.assertEqual([t["ok"] for t in run_page_tests(self.space, {"a.js": test, "b.js": test}).tests], [True] * 4)

    def test_the_look_sees_a_page_in_use(self):
        """A budget page was judged while it was empty, so nobody saw that its chart had no names."""
        self.space.write("index.html", """<!DOCTYPE html><html><body><input type="search" placeholder="Search"><button id="menu">Menu</button><form id="f"><label>What<input id="what"></label><label>Amount<input id="sum" type="number" min="1" max="20"></label>
<select id="kind"><option value="">Choose</option><option value="food">Food</option><option value="rent">Rent</option></select><button type="button" id="clear">Clear</button><button>Add</button></form><ul id="list"></ul>
<script>const f = document.getElementById("f"); f.onsubmit = (e) => { e.preventDefault(); const li = document.createElement("li"); li.textContent = what.value + " " + sum.value + " " + kind.value; list.append(li); what.value = sum.value = ""; };</script></body></html>""")
        result = open_page(self.space, keys=("x",), wait=0.2, explore=True)
        self.assertIn("Coffee 12 food Train ticket 20 rent Books 7 food", result.text)
        self.assertEqual(result.did.count("clicking “Add”"), 3)
        self.assertNotIn("x", result.text.split())
        self.space.write("index.html", '<!DOCTYPE html><html><body><form onsubmit="return false"><label>Email<input id="e" type="email" required></label><textarea aria-label="Message"></textarea><button onclick="this.after(e.value); alert(1)">Send</button></form></body></html>')
        result = open_page(self.space, keys=("x",), wait=0.2, explore=True)
        self.assertEqual(result.errors, [])
        self.assertEqual((result.did.count("Send"), "anna@example.com" in result.text), (1, True))      # the fields stay filled, so once is enough
        self.space.write("index.html", '<!DOCTYPE html><html><body><p id="p"></p><button onclick="p.innerText = 9">Roll</button></body></html>')
        self.assertEqual(open_page(self.space, keys=("x",), wait=0.2, explore=True).did, "clicking “Roll”")

    def test_a_key_stays_down_for_games_that_ask_which_keys_are_held(self):
        """FOUND by a real job: keydown and keyup came in the same instant, no code could pass, and 24 minutes went into that."""
        self.space.write("index.html", '<!DOCTYPE html><canvas id="c"></canvas><script src="game.js"></script>')
        self.space.write("game.js", "const keys = {}, player = { x: 0, y: 0 };\ndocument.addEventListener('keydown', (e) => { keys[e.key] = true; }); window.addEventListener('keyup', (e) => { keys[e.key] = false; });\n"
                                    "function step() { if (keys.w) player.y += 1; if (keys.d) player.x += 1; }\nfunction frame() { step(); requestAnimationFrame(frame); }\nframe();")
        test = """// page: index.html
test('walks', async () => { const y = player.y; pressKey('w'); for (let i = 0; i < 100 && keys.w; i++) await wait(20); assert(player.y > y); const now = player.y; await wait(100); assertEqual(player.y, now); });
test('the next key lets go of the one before', () => { pressKey('w'); pressKey('d'); assertEqual([keys.w, keys.d], [false, true]); });
test('let go after a test', () => { assertEqual(Object.values(keys).some(Boolean), false); });
test('by hand', () => { const x = player.x; pressKey('d'); step(); assertEqual(player.x, x + 1); });
test('a computer that is busy', async () => { const y = player.y; pressKey('w'); const end = performance.now() + 150; while (performance.now() < end); for (let i = 0; i < 100 && keys.w; i++) await wait(20); assert(player.y > y); assertEqual(keys.w, false); });
test('held', async () => { const y = player.y; await holdKey('w', 200); assert(player.y > y + 3); assertEqual(keys.w, false); });
test('opened again', async () => { await reopen(); const x = player.x; await holdKey('d', 200); assert(player.x > x); });
"""
        rows = run_page_tests(self.space, {"t.js": test}).tests
        self.assertEqual([r["ok"] for r in rows], [True] * 7, rows)

    def test_a_key_is_let_go_at_once_where_nobody_listens_for_it_or_only_a_field_does(self):
        self.space.write("index.html", '<!DOCTYPE html><input id="search"><b id="out"></b><script src="page.js"></script>')
        self.space.write("page.js", "let steps = 0; document.addEventListener('keydown', () => { steps += 1; });\n"
                                    "document.getElementById('search').addEventListener('keyup', (e) => { document.getElementById('out').textContent = 'typed ' + e.key; });")
        rows = run_page_tests(self.space, {"t.js": """// page: index.html
test('field', () => { document.getElementById('search').focus(); pressKey('a'); assertEqual(document.getElementById('out').textContent, 'typed a'); });
test('steps', () => { const before = steps; pressKey('ArrowUp'); pressKey('ArrowUp'); assertEqual(steps, before + 2); });
"""}).tests
        self.assertEqual([r["ok"] for r in rows], [True, True], rows)

    def test_bare_names_mean_the_page_that_was_opened_again(self):
        """A right program failed for 25 minutes: its tests filled in the new page, and then called a function of the old one."""
        self.space.write("index.html", '<!DOCTYPE html><input id="total"><b id="out"></b><button id="go" onclick="twice()">Go</button><script src="page.js"></script>')
        self.space.write("page.js", "let last = null; const seen = new Set([1]); class Bill { constructor(n) { this.n = n; } half() { return this.n / 2; } }\n"
                                    "function sync() { last = new Bill(Number(document.getElementById('total').value)); document.getElementById('out').innerText = last.half(); }\n"
                                    "function twice() { sync(); document.getElementById('out').innerText = last.n * 2; }\ndocument.addEventListener('keydown', (e) => { document.getElementById('out').innerText = e.key; });")
        test = """// page: index.html
test('names', async () => {
  const total = 7, { floor } = Math;
  const page = await reopen();
  const out = () => page.document.getElementById('out').innerText;
  page.document.getElementById('total').value = '10';
  sync(); assertEqual(out(), '5'); assertEqual(last.n, 10); assertEqual(new Bill(4).half(), 2); assertEqual(seen, new Set([1]));
  click('#go'); assertEqual(out(), '20'); pressKey('a'); assertEqual(out(), 'a');
  assertEqual(document.getElementById('total').value, '10'); assertEqual(total, 7); assertEqual(floor(2.5), 2);
  last = 3; assertEqual(page.eval('last'), 3); await wait(5); if (last) { assertEqual(window.document === page.document, true); }
  assertEqual(out(), 'wrong');
});
test('the next test has the first page', () => { assertEqual(last, null); assertEqual(document.getElementById('total').value, ''); sync(); assertEqual(last.n, 0); });
test('twice', async () => { sync(); let page = await reopen(); sync(); assertEqual(last.n, 0); page = await reopen(); assertEqual(last, null); });
test('no name', async () => { sync(); await reopen(); assertEqual(last, null); });
"""
        rows = run_page_tests(self.space, {"t.js": test}).tests
        self.assertEqual([r["ok"] for r in rows], [False, True, True, True], rows)
        self.assertTrue(rows[0]["error"].startswith('expected "wrong", got "a" (t.js line 11)'), rows[0]["error"])      # all others were right, and the lines keep their numbers
        self.assertIn("11 other checks were right", rows[0]["error"])
        self.assertEqual(in_the_new_page("test('a', () => { x(); });"), "test('a', () => { x(); });")

    def test_rounding_is_no_mistake(self):
        test = ("// page: index.html\ntest('same', () => { assertEqual(0.1 + 0.2, 0.3); assertEqual({ x: 379.99999999999955 }, { x: 380 }); });\n"
                "test('other', () => assertEqual(379.999, 380));\ntest('kind', () => assertEqual('1', 1));\n")
        self.space.write("index.html", "<!DOCTYPE html><p>Hi</p>")
        self.assertEqual([t["ok"] for t in run_page_tests(self.space, {"t.js": test}).tests], [True, False, False])

    def test_a_bare_file_note_becomes_a_comment(self):
        self.space.write("index.html", "@about The page\n<!DOCTYPE html>\n<p>Hi</p>\n")
        self.assertTrue(self.space.read_text("index.html").startswith("<!-- @about The page -->\n<!DOCTYPE html>"))
        self.space.write("a.js", "// @about Rules\nlet a = 1;\n")
        self.assertEqual(self.space.read_text("a.js"), "// @about Rules\nlet a = 1;\n")


class BrowserTrouble(SandboxTest):
    """FOUND by a real job: Windows was short of memory and the test browser closed. The model was told to look for an endless loop in code that was right."""
    PAGE, TEST = "<!DOCTYPE html><title>A</title><h1>Hi</h1>", "// page: index.html\ntest('it greets', () => { if (document.querySelector('h1').textContent !== 'Hi') throw new Error('no'); });\n"

    def run_with(self, browser, **more):
        self.space.write("index.html", self.PAGE)
        with mock.patch.object(pages, "_Browser", browser):
            return pages.run_page_tests(self.space, {"test_a.js": self.TEST}, **more)

    def test_one_that_closes_is_replaced(self):
        real, made = pages._Browser, []

        def browser(origin):
            made.append(real(origin))
            if len(made) == 1:
                made[0].job.kill()
            return made[-1]
        found = self.run_with(browser)
        self.assertEqual(([t["ok"] for t in found.tests], len(made)), ([True], 2), found.tests)

    def test_two_that_close_are_a_matter_of_memory(self):
        def gone(origin):
            raise pages.BrowserGone("closed")
        with mock.patch.object(pages.time, "sleep"), mock.patch.object(pages.monitor, "promise_mb", return_value=300), self.assertRaises(LowMemory):
            self.run_with(gone)
        with mock.patch.object(pages.time, "sleep"), mock.patch.object(pages.monitor, "promise_mb", return_value=30000), mock.patch.object(pages.monitor, "free_mb", return_value=30000), \
                self.assertRaises(pages.BrowserGone):
            self.run_with(gone)

    def test_a_page_without_our_own_file_is_tried_again(self):
        real, opened = pages._Tab.open, []

        def lost(tab, address, *rest, **more):
            opened.append(address)
            return real(tab, "about:blank" if len(opened) == 1 else address, *rest, **more)
        with mock.patch.object(pages._Tab, "open", lost):
            found = self.run_with(pages._Browser, timeout=6)
        self.assertEqual(([t["ok"] for t in found.tests], len(opened)), ([True], 2))


class Doubles(unittest.TestCase):
    def test_the_last_of_two_tests_with_one_name_stays(self):
        code = '// page: index.html\ntest("a", () => { one(); });\n\ntest("b", () => {});\n\ntest("a", () => { two(); });\n'
        self.assertEqual(without_doubles(code), '// page: index.html\ntest("b", () => {});\n\ntest("a", () => { two(); });\n')
        python = "class A:\n    def test_a(self): pass\nclass B:\n    def test_a(self): pass\n"
        self.assertEqual(without_doubles(python), python)


class RightPlace(unittest.TestCase):
    """A new project: the tests are written before the page."""
    LOOKS = 'test("a", () => { assert(document.querySelector("#startBtn")); click("#startBtn"); });\n'

    def test_a_test_that_looks_for_elements_opens_the_page(self):
        from harness.survey import open_the_page
        self.assertEqual(open_the_page("// load: game.js\n" + self.LOOKS, ["index.html"]), "// page: index.html\n" + self.LOOKS)
        self.assertEqual(open_the_page("\n// load: rules.js, game.js\n" + self.LOOKS, ["about.html", "index.html"]), "// page: index.html\n" + self.LOOKS)

    def test_others_stay_as_they_are(self):
        from harness.survey import open_the_page
        for code, pages in (("// load: rules.js\ntest('a', () => { assertEqual(new Game().score, 0); });", ["index.html"]), ("// load: game.js\n" + self.LOOKS, []), ("// page: a.html\n" + self.LOOKS, ["index.html"]),
                            ("// load: menu.js\ndocument.body.innerHTML = '<b id=x></b>';\n" + self.LOOKS, ["index.html"])):
            self.assertEqual(open_the_page(code, pages), code)


if __name__ == "__main__":
    unittest.main()
