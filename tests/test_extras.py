"""The tools of Chat: the model only hears about those that are on, what it makes stays in its box, and the cards count right."""
import json
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import config
from harness.models import ModelManager, Reply
from harness import extras
from harness.files import CommandError, Workspace
from harness.pages import run_page_tests
from harness.private import PrivateRoom
from harness.talk import TalkRoom


class Tools(unittest.TestCase):
    def setUp(self):
        count = mock.patch.object(ModelManager, "count_tokens", lambda _, messages, thinking=False: len(str(messages)) // 4)      # no server runs here
        count.start()
        self.addCleanup(count.stop)
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name)
        for name in ("PRIVATE_DIR", "LOGS_DIR", "TALKS_DIR", "PROJECTS_DIR"):
            self.patch(config, name, self.home / name)

    def patch(self, *what):
        patch = mock.patch.object(*what)
        patch.start()
        self.addCleanup(patch.stop)

    def room(self, kind):
        ready = [{**c, "ready": True} for c in kind.choices()]
        self.patch(kind, "choices", staticmethod(lambda: ready))
        room, asked = kind(), []
        room.models.load = lambda *_, **__: None
        room.models.chat = lambda messages, **_: asked.append(messages[0]["content"]) or room._from_model("stream", {"part": "reply", "text": "ok"})
        return room, asked

    def test_the_cooking_view_cannot_be_stretched_by_a_long_step(self):
        style = (Path(__file__).resolve().parent.parent / "ui/css/cards.css").read_text("utf-8")
        self.assertRegex(style, r"\.cook \{[^}]*grid-template: [^;}]*/ minmax\(0, 1fr\)")
        self.assertRegex(style, r"\.cook-middle \{[^}]*grid-template-columns: \d+px minmax\(0, 1fr\) \d+px")

    def test_the_bell_of_a_timer(self):
        with tempfile.TemporaryDirectory() as home:
            source = (config.UI_DIR / "js" / "sound.js").read_text("utf-8")
            (Path(home) / "sound.js").write_text(re.sub(r"^export ", "", source, flags=re.M), "utf-8")
            check = """// load: sound.js
test("it rings and then dies out", () => {
  const data = new Float32Array(44100 * 2.6); ringOf(data, 44100);
  const loudest = (from, to) => data.slice(from * 44100, to * 44100).reduce((most, v) => Math.max(most, Math.abs(v)), 0);
  if (!(data.every(Number.isFinite))) throw new Error("not so");
  if (!(loudest(0, 1.3) > 0.4 && loudest(0, 2.6) <= 0.501)) throw new Error("not so");
  if (!(loudest(2.4, 2.6) < 0.005)) throw new Error("not so");
});"""
            rows = run_page_tests(Workspace(Path(home)), {"test_sound.js": check}, 30).tests
        self.assertEqual([(r["name"], r["error"]) for r in rows if not r["ok"]], [])
        self.assertEqual(len(rows), 1)

    def test_the_tools_menu_stays_on_the_page_while_you_switch(self):
        root = Path(__file__).resolve().parent.parent / "ui/js"
        self.assertEqual((root / "tools.js").read_text("utf-8").count('class: "menu-list"'), 1)
        self.assertIn("toolbox.node.before(", (root / "talk.js").read_text("utf-8"))
        self.assertNotIn("controls.replaceChildren", (root / "talk.js").read_text("utf-8"))

    def test_the_examples_of_a_tool_push_down_only_what_is_under_them(self):
        root = Path(__file__).resolve().parent.parent / "ui"
        page, style = (root / "js/talk.js").read_text("utf-8"), (root / "css/talk.css").read_text("utf-8")
        self.assertIn('h("div", { class: "under" }, starters, launch)', page)
        self.assertRegex(style, r"\.talk-main\.fresh \.air \{ flex: 1 1 0; \}")
        self.assertRegex(style, r"\.talk-main\.fresh \.under \{ --under: \d+px; flex: 1 1 calc")      # a fixed share, whatever is in it
        self.assertNotRegex(style, r"\.talk-main\.fresh[^{]*\{[^}]*margin-(top|bottom): auto")

    def test_only_what_is_on_is_told(self):
        room, asked = self.room(TalkRoom)
        for tools in ((), ("recipes",), ("sums", "pages", "nonsense"), "pages"):
            room.send("Hello", "big", tools=tools)
            room.thread.join(10)
        self.assertNotIn("```", asked[0])
        self.assertTrue("```recipe" in asked[1] and "```html" not in asked[1])
        self.assertTrue(asked[2].index("```html") < asked[2].index("```sums"))
        self.assertEqual(asked[3], asked[0])

    def test_an_answer_may_use_all_that_is_left(self):
        room, _ = self.room(TalkRoom)
        limits, ends = [], iter(("stop", "length"))
        room.models.count_tokens = lambda *_: 3000
        room.models.chat = lambda *_, max_tokens=0, **__: limits.append(max_tokens) or room._from_model("stream", {"part": "reply", "text": "ok"}) or Reply("ok", finish=next(ends))
        made = room.send("Hello", "big")
        room.thread.join(10)
        self.assertEqual(limits, [config.MODELS["big"].context - 3100])
        self.assertNotIn("note", room.entries[-1])
        room.send("More", "big", made["id"])
        room.thread.join(10)
        self.assertIn("stops here", room.entries[-1]["note"])

    def test_private_mode_has_no_programs(self):
        room, asked = self.room(PrivateRoom)
        room.send("Hello", "big", tools=("code", "charts"))
        room.thread.join(10)
        self.assertTrue("```chart" in asked[0] and "```python" not in asked[0])
        self.assertNotIn("code", [t["key"] for t in extras.choices(private=True)])
        self.assertIn("code", [t["key"] for t in extras.choices()])

    def test_every_tool_fits_in_a_small_model(self):
        self.assertLess(sum(t["cost"] for t in extras.choices()), 1100)

    def test_a_page_stays_in_its_box(self):
        for part in ("sandbox allow-scripts", "default-src 'none'", "form-action 'none'", "frame-ancestors 'self'"):
            self.assertIn(part, extras.PAGE_POLICY)
        for bad in ("allow-same-origin", "allow-top-navigation", "allow-popups", "connect-src", "http"):
            self.assertNotIn(bad, extras.PAGE_POLICY)
        self.assertTrue(extras.dressed("<!DOCTYPE html><html><head><title>a</title>").startswith("<!DOCTYPE html><html><head><script>"))
        self.assertTrue(extras.dressed("<p>Hi").endswith("<p>Hi"))

    def test_saving_a_page(self):
        names = [extras.keep_page("<p>1</p>", title).name for title in ("Star Catcher!", "Star Catcher", "../../evil", "", "con")]
        self.assertEqual(names, ["star-catcher", "star-catcher-2", "evil", "page", "con-page"])
        self.assertEqual((config.PROJECTS_DIR / "evil" / "index.html").read_text("utf-8"), "<p>1</p>")
        with self.assertRaises(CommandError):
            extras.keep_page(" ", "x")

    @unittest.skipUnless(config.SANDBOX_PYTHON.exists(), "needs the sandbox's Python")
    def test_running_a_program(self):
        config.PROJECTS_DIR.mkdir()
        good = extras.run_python("print(sum(range(101)))")
        self.assertEqual((good["output"].strip(), good["good"]), ("5050", True))
        bad = extras.run_python(f"open(r'{self.home / 'stolen.txt'}', 'w')")
        self.assertFalse(bad["good"] or (self.home / "stolen.txt").exists() or (config.PROJECTS_DIR / "_chat-code").exists())

    @unittest.skipUnless(config.SANDBOX_PYTHON.exists(), "needs the sandbox's Python")
    def test_a_program_that_asks(self):
        config.PROJECTS_DIR.mkdir()
        heard = []
        def until(true, seconds=15):
            end = time.monotonic() + seconds
            while not true() and time.monotonic() < end:
                time.sleep(0.02)
            return true()
        self.assertNotIn("live", extras.start_python("print(1)", heard.append))
        which = extras.start_python("name = input('Who? ')\nn = int(input('How many? '))\nprint(f'{name} x{n * 2}')", heard.append)["live"]
        self.assertTrue(until(lambda: heard and heard[-1]["output"] == "Who? "))
        extras.type_in(which, "Zoë\nand more")                  # one line stays one line
        self.assertTrue(until(lambda: heard[-1]["output"].endswith("How many? ")))
        extras.type_in(which, "21")
        self.assertTrue(until(lambda: heard[-1].get("done")))
        self.assertEqual((heard[-1]["good"], heard[-1]["output"]), (True, "Who? Zoë and more\nHow many? 21\nZoë and more x42\n"))
        with self.assertRaises(CommandError):
            extras.type_in(which, "late")
        waits = extras.start_python("input('Forgotten? ')", heard.append)["live"]
        self.assertTrue(until(lambda: heard[-1]["output"] == "Forgotten? "))
        after = extras.start_python("input('Next? ')", heard.append)["live"]      # the new one takes its place
        self.assertTrue(until(lambda: heard[-1].get("output") == "Next? "))
        self.assertEqual([m["stopped"] for m in heard if m["id"] == waits and m.get("done")], ["you pressed Stop"])
        extras.type_in(after)
        self.assertTrue(until(lambda: heard[-1].get("done")))

    def test_every_kind_is_in_the_list_at_the_end(self):
        """Small models follow what stands last: it says which block is for what, and that the rest is plain text."""
        self.assertEqual(set(extras.FOR), set(extras.TOOLS))
        end = extras.teach(("pages", "maps")).split("WHICH KIND: ")[1]
        self.assertTrue(end.index("```map") < end.index("```html") < end.index("plain text"))
        self.assertNotIn("```sums", end)
        self.assertNotIn("WHICH KIND", extras.teach(("maps",)))

    def test_the_cards_count_right(self):
        """The part of cards.js that calculates, as a plain script in the hidden browser."""
        source = (config.UI_DIR / "js" / "cards.js").read_text("utf-8")
        source = re.sub(r"^import [^\n]+\n", "", source, flags=re.M)
        source = re.sub(r"^export ", "", source, flags=re.M)
        (self.home / "cards.js").write_text("const state = {}, on = () => {}; const matchMedia = () => ({}); const h = () => ({}), icon = h, svg = h, inline = h;\n" + source, "utf-8")
        same = lambda name, code, answer: f"test({json.dumps(name)}, () => assertEqual(JSON.stringify({code}), {json.dumps(json.dumps(answer, separators=(',', ':'), ensure_ascii=False), ensure_ascii=False)}));"
        value = 'const value = (text, given) => { const rows = lines(text); const all = worth(rows, given); return rows.map((r) => all.get(r.name.toLowerCase())).map((v) => v instanceof Error ? "wrong" : Math.round(v * 1000) / 1000); };'
        tests = ["// load: cards.js", value,
                 same("amounts", '[scaled("1 1/2 cups", 2), scaled("200-250 g", 2), scaled("½ tsp", 3), scaled("2 tins (400 g each)", 2), scaled("a pinch", 2), scaled("0.5 l", 0.5), scaled("1 to 2", 3)]', ["3 cups", "400-500 g", "1½ tsp", "4 tins (400 g each)", "a pinch", "¼ l", "3 to 6"]),
                 same("one bar too many in an ingredient", '["1 | cup | water", "200 g | rice", "2 | egg | beaten", "salt", "1 | tbsp | oil |", "3 |"].map(good)', [["1 cup", "water"], ["200 g", "rice"], ["2", "egg, beaten"], ["", "salt"], ["1 tbsp", "oil"], ["3", ""]]),
                 same("order of signs", 'value("a = 2 + 3 * 4\\nb = (2 + 3) * 4\\nc = 2 ^ 3 ^ 2\\nd = -2 ^ 2\\ne = 10 - 4 - 3")', [14, 20, 512, -4, 3]),
                 same("names with spaces, in any order", 'value("fuel cost = distance / 100 * use per 100 km * 2\\ndistance = 640 | km\\nuse per 100 km = 7.5 | litres")', [96, 640, 7.5]),
                 same("percent and money", 'value("price = $1,200 | $\\ntip = 10%\\ntotal = price * (1 + tip)\\nhalf = price * 50%")', [1200, 0.1, 1320, 600]),
                 same("names with underscores", '[value("fuel_cost = trip_km * 2\\ntrip km = 4"), lines("fuel_cost = trip_km * 2 | $").map((r) => [r.name, r.rule])]', [[8, 4], [["fuel cost", "trip km * 2"]]]),
                 same("functions", 'value("a = max(1, 5, 3)\\nb = round(2.678, 1)\\nc = sqrt(81) + min(2, 1)")', [5, 2.7, 10]),
                 same("interest", 'value("a = grow(1200, 4, 5)\\nrate = 5 | %\\nb = save(300, rate, 10)\\nc = pay(20000, 7%, 5)\\nd = until(5000, 5000 * 2, 6)\\ne = save(100, 0, 1)\\nf = pay(1200, 0, 1)\\ng = grow(100, -50, 1)")',
                      [1459.983, 5, 46584.684, 396.024, 11.896, 1200, 100, 50]),
                 same("a rate in other words is the same rate", '["r = 5 | %\\nx = grow(100, r, 1)", "r = 5%\\nx = grow(100, r, 1)", "r = 0.05\\nx = grow(100, r, 1)", "r = 5\\nx = grow(100, r / 100, 1)", "r = 0.25 | %\\nx = grow(100, r, 1)", "x = grow(100, 5)"].map((t) => value(t).at(-1))', [105, 105, 105, 105, 100.25, "wrong"]),
                 same("a result in the place of the unit", 'lines("a = 2 * 3 | 450\\nb = 4 | (4%)\\nc = 5 | %\\nd = 6 | $\\ne = 7 | $/l").map((r) => r.unit)', ["", "", "%", "$", "$/l"]),
                 same("a formula without a name is the answer", 'lines("title: Savings\\nsave(300, 5, 10) | $\\nnote (see above)").map((r) => [r.name, r.rule, r.unit])', [["Result", "save(300, 5, 10)", "$"]]),
                 same("a name that is given again counts from there on", 'value("rent = 100\\nyears = 1\\na = grow(rent, 10, years)\\nyears = 2\\nb = grow(rent, 10, years)\\nx = 3\\nx = x * 2\\ny = x")', [100, 1, 110, 2, 121, 3, 6, 6]),
                 same("and has a name of its own", 'lines("Years = 1\\nyears = 2\\nb = years * 2").map((r) => [r.name, r.rule])', [["Years", "1"], ["years (2)", "2"], ["b", "years (2) * 2"]]),
                 same("lines for several years show their own year", 'value("rent = 1200\\nrate = 4\\nyears = 1\\nrent after 1 year = grow(rent, rate, years)\\nrent after 2 years = grow(rent, rate, years)\\nrent after 3 years = grow(rent, rate, years)").slice(3)', [1248, 1297.92, 1349.837]),
                 same("two loans or one line stay as they are", 'lines("years = 7\\nvalue 1 = grow(5, 4, years)\\nother 2 = grow(5, 4, years)\\neach month 1 = pay(9, 4, years)\\neach month 2 = pay(9, 4, years)").slice(1).map((r) => r.rule.slice(-6))', ["years)"] * 4),
                 same("amounts that a model already worked out are not worked out twice", '[already(["625 g", "7.5", "1.25 l"], 4, 10, "250 g flour, 3 eggs, 500 ml milk for 4, I need 10"), already(["250 g", "3", "500 ml"], 4, 10, "250 g flour, 3 eggs, 500 ml milk for 4, I need 10"), already(["250 g"], 4, 10, ""), already(["250 g"], 4, 4, "100")]', [True, False, False, False]),
                 same("mistakes are said and stop nothing", 'value("a = b\\nb = a\\nc = 1 / 0\\nd = window.close()\\ne = 4 + 1")', ["wrong", "wrong", "wrong", "wrong", 5]),
                 same("a changed number", 'value("a = 2\\nb = a * 10", { a: 5 })', [5, 50]),
                 same("charts", '(({ type, series, labels }) => [type, labels.length, series.map((s) => s.values)])(plot("type: pie\\nlabels: A, B, C\\nX: 1,200, 90, -3.5\\nnote: hello"))', ["share", 3, [[1200, 90, -3.5]]]),
                 same("the right answer of a quiz is the one that was written as right", 'questions(pairs("q: Largest?\\nright: Jupiter\\nwrong: Mars\\nwrong: Saturn\\nwhy: Jupiter wins.\\nq: Half")).map((q) => [q.answers.length, q.answers.filter((a) => a.right).map((a) => a.text), q.doubtful])', [[3, ["Jupiter"], False]]),
                 same("the right answers are not all in the same place", 'new Set(questions(pairs([..."abcdefghijkl"].map((x) => `q: ${x}?\\nright: yes ${x}\\nwrong: no ${x}\\nwrong: never ${x}`).join("\\n"))).map((q) => q.answers.findIndex((a) => a.right))).size', 3),
                 same("a mark that the explanation contradicts is told", 'questions(pairs("q: Deepest?\\na: Pacific\\na*: Indian\\nwhy: The Pacific goes down 11 km.")).map((q) => [q.answers[1].right, q.doubtful])', [[True, True]]),
                 same("a question that is being written is not shown yet", 'questions(pairs("q: Largest?\\nright: Jupiter\\nwrong: Mars"), true).length', 0),
                 same("but its words are known", '(({ next }) => [next.ask, next.answers.length])(questions(pairs("q: Largest?\\nright: Jupiter\\nwrong: Mars"), true))', ["Largest?", 2]),
                 same("what is sent at the end", 'report("Sky", questions(pairs("q: Largest?\\na*: Jupiter\\na: Mars\\nq: Red?\\na: Venus\\na*: Mars\\nq: Ours?\\na*: Earth\\na: Pluto")), { 0: 0, 1: 0 }).split("\\n\\n").slice(0, 4)',
                      ["I finished the quiz “Sky” with 1 of 3 right.", "1. Largest?\nI said Jupiter: right.", "2. Red?\nI said Venus: wrong, the quiz says Mars.", "3. Ours?\nNot answered. The quiz says Earth."]),
                 same("the window reads the same back, to show it as a card", '(({ title, won, rows, ask }) => [title, won, rows.map((r) => [r.state, r.mine, r.right, r.doubtful]), ask.length > 5])(readReport(report("Sky: a “test”", questions(pairs("q: Largest?\\na*: Jupiter\\na: Mars\\nq: Red? 1. Really: yes.\\na: St. Venus\\na*: Mr. Mars\\nwhy: St. Venus is.\\nq: Ours?\\na*: Earth\\na: Pluto")), { 0: 0, 1: 0 })))',
                      ["Sky: a “test”", 1, [["right", "Jupiter", "Jupiter", False], ["wrong", "St. Venus", "Mr. Mars", True], ["skipped", "", "Earth", False]], True]),
                 same("what a step uses", """((names) => ["Fry the garlic and onion in the oil.", "Add the chicken and one clove.", "Pour in the stock, then the tomatoes.", "Set the table.", "Boil the eggplant."].map((t) => usedIn(t, names)))(["cloves of garlic, crushed", "red onion", "olive oil", "chicken thighs", "chicken stock", "ripe tomato", "large eggs"])""",
                      [[0, 1, 2], [0], [4, 5], [], []]),
                 same("which chicken and which pepper", """((names) => ["Pat the chicken dry, then rub with salt and pepper.", "Toss in the bell pepper.", "Pour in the cream."].map((t) => usedIn(t, names)))(["boneless, skinless chicken thighs", "red bell pepper (about 1/4)", "salt and black pepper", "cream (or light chicken stock)"])""",
                      [[0, 2], [1], [3]]),
                 same("the message for a swap", 'swapWords("200 g butter", "Cake", 4).startsWith("I don\'t have 200 g butter for “Cake”.") && swapWords("a", "b", 4).endsWith("for 4.")', True),
                 same("another question under a result, or none", '((text) => { const { fixed } = readReport(text); return [readReport(`${fixed}\\n\\nWhy?\\n\\nReally?`).ask, readReport(fixed).ask, readReport(fixed).rows.length]; })(report("Sky", questions(pairs("q: Ours?\\na*: Earth\\na: Pluto")), { 0: 0 }))', ["Why?\n\nReally?", "", 1]),
                 same("another message is no result", '[readReport("I finished the quiz, it was fun.\\n\\n1. a\\n\\nb"), readReport("")]', [None, None])]
        rows = run_page_tests(Workspace(self.home), {"test_cards.js": "\n".join(tests)}, 30).tests
        self.assertEqual(([(r["name"], r["error"]) for r in rows if not r["ok"]], len(rows)), ([], 31))


if __name__ == "__main__":
    unittest.main()
