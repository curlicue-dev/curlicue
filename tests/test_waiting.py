"""The window while several pictures are made: one toy for all of them and a bar for the whole, and memory bars that hold long names. In a hidden browser, with made-up pictures."""
import base64
import json
import os
import re
import shutil
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import main
from harness import claw_test, computer as computer_module, monitor, news
from harness.files import CommandError
from harness.pages import Froze, PageResult, _Tab
from tests.quick import Quick as _Browser

OLD_TOYS = 87                                              # how many came before toys noted their version
NAME = "Some-Very-Long-Model-Name-27B-Instruct-Extra-UD-Q4_K_XL-v2-final"

PICTURE = base64.b64decode(claw_test.picture().split(",")[1])
# The board of the Image section by itself, and a plain picture in one colour
STARTER = """(async () => { const { starter } = await import('/js/alter.js'); const s = starter({ changed: () => s.show(true, 1, true), shaped: () => {} }), node = s.node;
  node.style.cssText = 'position:fixed;inset:0;z-index:99;width:600px'; document.body.append(node); s.show(true, 1, true);
  const plate = (colour) => { const c = document.createElement('canvas'); c.width = c.height = 300; const pen = c.getContext('2d'); pen.fillStyle = colour; pen.fillRect(0, 0, 300, 300); return c.toDataURL(); };
  return await """


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class Pen:
    QUICK = """const quick = new Proxy({}, { get: (o, n) => n in o ? o[n] : n === 'getTransform' ? () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }) : n === 'measureText' ? () => ({ width: 9 }) : /^create/.test(String(n)) ? () => ({ addColorStop() {} }) : () => {}, set: (o, n, v) => { o[n] = v; return true; } });
            const go = (t, n, mouse = null) => { for (let k = 0; k < n; k++) t.frame(quick, 1 / 60, { time: k * 16, shape: 0, mouse }); }, until = (t, what, most = 60 * 240) => { let k = 0; while (!what() && k < most) { go(t, 1); k++; } return k / 60; };
            """

    def toy(self, code):
        """Runs code in the page of the app, with TOYS, a pen that draws nowhere anybody sees, and rest(milliseconds).
        Every tenth picture is really painted. The others only go through the motions: shapes that cannot be are still refused."""
        said = json.loads(self.js("(async () => { let turn = 0; const { TOYS } = await import('/js/toys.js'), made = () => document.createElement('canvas').getContext('2d'), pen = made(), dry = made(), rest = (ms) => new Promise((done) => setTimeout(done, ms)), still = ['fill', 'stroke', 'fillRect', 'strokeRect', 'clearRect', 'fillText', 'strokeText', 'drawImage'].forEach((name) => { dry[name] = () => {}; }), frame = (toy, mouse = null) => toy.frame(turn++ %% 10 ? dry : pen, 0.0167, { time: performance.now(), shape: 1, mouse }); %s })().then(JSON.stringify, (e) => JSON.stringify({ broke: `${e.message} ${e.stack}` }))" % code, 150))      # MEASURED: 15 s alone, more than 60 on a busy computer
        self.assertFalse(isinstance(said, dict) and "broke" in said, said)
        return said


class Waiting(Pen, unittest.TestCase):
    maxDiff = 3000

    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        reading = {**monitor.reading(), "gpu_own": True, "gpu_used": 14000, "gpu_total": 16000, "ram_total": 32000, "ram_free": 9000}
        users = {"gpu": [["The model", 13000], ["Other", 300]], "ram": [["The model", 6000], ["Another program with quite a long name as well", 5000], ["Other", 900]]}
        for change in (mock.patch.object(config, "PICTURES_DIR", Path(box.name)), mock.patch.object(config, "TALKS_DIR", Path(box.name) / "talks"), mock.patch.object(config.PictureModel, "ready", lambda _: True), mock.patch.object(monitor, "reading", lambda: reading), mock.patch.object(monitor, "users", lambda: users)):
            change.start()
            self.addCleanup(change.stop)
        harness = main.Harness(Path(box.name) / "w.db", port=0)
        self.addCleanup(harness.stop)
        self.centre = harness.centre
        self.centre.loaded = lambda: NAME
        harness.start()
        harness.store.set_settings({"toured": True})
        result, site = PageResult(), type("Site", (), {"origin": f"http://{self.centre.address}"})
        browser = _Browser(site.origin, (1300, 1000))
        self.addCleanup(browser.close)
        self.tab = _Tab(browser, result, site)
        self.launched = site.origin
        self.tab.open(self.centre.launch_address())
        self.users, self.reading = users, reading
        self.tab.pump(1)

    def js(self, code, seconds=20):
        return self.tab.evaluate(code, seconds)

    def until(self, what, seconds=20):
        """Waits for something on the page, and not a fixed time: a busy computer is slower."""
        end = time.monotonic() + seconds
        while not (found := self.js(f"Boolean({what})")) and time.monotonic() < end:
            self.tab.pump(0.1)
        self.assertTrue(found, what)

    def again(self, rest=0.3):
        """Loads the page anew. FOUND beside many other tests: after a fixed pause the old page was still there, and it got the click."""
        self.js("window.old = true; location.reload(); 1")
        for attempt in range(3):
            try:
                self.until("!window.old && document.querySelector('#nav .link') && document.querySelector('#main > *')")
                break
            except CommandError as error:                        # FOUND: the question came in the moment in which the page changed
                if attempt == 2 or "navigated" not in str(error):
                    raise
        self.tab.pump(rest)

    SECTIONS = {"Chat": [], "Image": [], "Other": [], "Toys": [], "Models": [], "Projects": ["Agent"], "Code": ["Agent"], "Computer": ["Agent"], "Tasks": ["Agent"]}
    GO = """const press = (name) => { const b = [...document.querySelectorAll('#nav .link, #top .sides button')].find((b) => b.textContent.trim() === name); if (!b) throw new Error('no ' + name); b.click(); };
      const frames = async (n) => { for (let k = 0; k < n; k++) await new Promise(requestAnimationFrame); }, later = (ms) => new Promise((r) => setTimeout(r, ms));"""

    def advanced(self, chats=0):
        for k in range(chats):
            self.centre.talk._save({"id": f"{k:016x}", "title": f"A chat about number {k}", "created": k, "updated": 1.7e9 + k * 5000, "entries": [{"who": "you", "text": "Hello"}]})
        quiet = mock.patch.object(self.centre.shop, "search", lambda *_, **__: {"found": []})      # the section Models asks Hugging Face, and no test goes online
        painters = mock.patch.object(self.centre.shop, "_painters", lambda: [])                       # the files of the painters in this test are made up
        for change in (quiet, painters):
            change.start()
            self.addCleanup(change.stop)
        self.js("document.querySelector('.view-switch [data-simple=false]').click()")
        self.again(2.5)                                          # the sections fetch what they will show a moment after the start

    def test_every_section_fits_windows_of_many_sizes(self):
        """FOUND at 900 x 600: no room for the list of chats, which lay on top of the memory, and a menu that began above the window."""
        self.advanced(chats=25)
        for name, before in self.SECTIONS.items():
            self.js(f"(async () => {{ {self.GO} for (const n of {json.dumps([*before, name])}) {{ press(n); await frames(3); }} await later(250); return 1; }})()")
            for wide, high in ((700, 560), (860, 600), (900, 600), (1024, 720), (1280, 720), (1440, 900), (1920, 1080), (3440, 1440)):
                self.tab.call("Emulation.setDeviceMetricsOverride", width=wide, height=high, deviceScaleFactor=1, mobile=False)
                wrong = json.loads(self.js("""(async () => { await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame);
                  const wrong = [], W = innerWidth, box = (e) => e.getBoundingClientRect(), slides = (e) => { for (let p = e.parentElement; p; p = p.parentElement) if (/auto|scroll|hidden/.test(getComputedStyle(p).overflowX) && p.scrollWidth > p.clientWidth + 1) return true; return false; };
                  if (document.documentElement.scrollWidth > W + 1) wrong.push('the page scrolls sideways');
                  for (const e of document.querySelectorAll('#nav button, #top *, #main button, #main input, #main textarea, #main h1, #main h2, #main p')) { const r = box(e); if (r.width && r.height && (r.right > W + 1 || r.left < -1) && !slides(e)) wrong.push('outside: ' + (e.innerText || e.title || e.tagName).slice(0, 40)); }
                  const list = document.querySelector('#nav .talk-list'), foot = document.querySelector('#nav .nav-foot'), last = document.querySelector('#nav .side-foot');
                  if (list && box(list).width) { if (box(list).height < 60) wrong.push('no room for the chats: ' + box(list).height); if (box(last).bottom > box(foot).top + 1) wrong.push('the sidebar lies over itself'); }
                  return JSON.stringify(wrong); })()"""))
                self.assertEqual(wrong, [], (name, wide, high))

    def test_a_wide_table_keeps_its_words_whole(self):
        """FOUND in a small window: "Colu mn num ber". A wide table is moved sideways, and the page is not."""
        table = "| " + " | ".join(f"Column number {n}" for n in range(12)) + " |\n" + "|---" * 12 + "|\n" + "| " + " | ".join("a value with words" for _ in range(12)) + " |"
        self.centre.talk._save({"id": "f" * 16, "title": "Wide", "created": 1, "updated": 1.9e9, "entries": [{"who": "you", "text": "All"}, {"who": "model", "model": "M", "text": table}]})
        self.advanced()
        self.tab.call("Emulation.setDeviceMetricsOverride", width=700, height=560, deviceScaleFactor=1, mobile=False)
        self.js("location.hash = '#/talk'; [...document.querySelectorAll('#nav .talk .name')].find((b) => b.textContent.includes('Wide')).click()")
        until = time.monotonic() + 15
        while time.monotonic() < until and not self.js("document.querySelectorAll('.prose th').length === 12"):
            self.tab.pump(0.1)
        said = json.loads(self.js("""(() => { const word = document.createRange(), cell = document.querySelector('.prose th').firstChild; word.setStart(cell, 0); word.setEnd(cell, 6);
          const box = document.querySelector('.prose .table'); return JSON.stringify([word.getClientRects().length, box.scrollWidth > box.clientWidth, document.documentElement.scrollWidth <= innerWidth]); })()"""))
        self.assertEqual(said, [1, True, True])

    def test_an_open_menu_stays_inside_the_window(self):
        self.advanced()
        look = """(async () => { await new Promise(requestAnimationFrame); await new Promise((r) => setTimeout(r, 250)); const r = document.querySelector('.tools-menu .menu-list').getBoundingClientRect();
          return JSON.stringify([r.width > 200, r.left >= 0, r.top >= 0, r.right <= innerWidth, document.documentElement.scrollWidth <= innerWidth]); })()"""
        size = lambda wide, high: self.tab.call("Emulation.setDeviceMetricsOverride", width=wide, height=high, deviceScaleFactor=1, mobile=False)
        size(1300, 900)
        self.js("document.querySelector('.tools-menu > button').click()")
        self.assertEqual(json.loads(self.js(look)), [True] * 5)
        size(700, 560)                                           # the window is made smaller while the menu is open
        self.assertEqual(json.loads(self.js(look)), [True] * 5)

    def test_nothing_pops_in_when_a_section_opens(self):
        """What a section showed last time, or what was fetched after the start, stands there at once. MEASURED before: 20 to 48 things came late, and the box to type in jumped 323 dots.
        Digits do not count: the free space on the drive stands there, and it changes while other tests write."""
        from harness.server import Handler
        usual = Handler._answer

        def slow(handler, do):
            time.sleep(0.15)
            return usual(handler, do)
        # FOUND: which models are suggested depends on the free space, and on a nearly full drive one more fitted from one second to the next
        space = mock.Mock(total=10**12, used=5 * 10**11, free=5 * 10**11)
        with mock.patch.object(Handler, "_answer", slow), mock.patch("shutil.disk_usage", return_value=space):
            self.advanced(chats=5)
            for name, before in self.SECTIONS.items():
                if name == "Toys":                               # it moves all the time
                    continue
                said = json.loads(self.js(f"(async () => {{ {self.GO} const away = {json.dumps('Toys' if name != 'Chat' else 'Image')}; press(away); await later(500); for (const n of {json.dumps(before)}) {{ press(n); await later(700); }} press({json.dumps(name)});" + """
                  const see = () => new Map([...document.querySelectorAll('#main :is(button, input, textarea, h1, h2, h3, p)')].filter((e) => e.getBoundingClientRect().width && !e.closest('.checking, .line.warn')).map((e, i) => [e.tagName + ' ' + (e.innerText || e.placeholder || e.title || '').trim().slice(0, 40).replace(/[0-9]+/g, '0'), Math.round(e.getBoundingClientRect().top)]));
                  await frames(3); const first = see(); await later(1100); const end = see();
                  return JSON.stringify({ seen: end.size, came: [...end.keys()].filter((k) => !first.has(k) && k !== 'P Nothing found.'), moved: [...end].filter(([k, y]) => first.has(k) && Math.abs(first.get(k) - y) > 2).map(([k, y]) => k + ' ' + (y - first.get(k))) }); })()""", 30))
                self.assertGreater(said["seen"], 2, name)
                self.assertEqual((said["came"], said["moved"]), ([], []), name)

    def test_thoughts_never_break_their_lines_anew(self):
        """A quick model: what was written stays where it stands in its line, also when the oldest words are taken away."""
        said = json.loads(self.js("""(async () => { const { stream } = await import('/js/waiting.js'); const flow = stream(), box = document.createElement('div');
          box.style.cssText = 'position:fixed;inset:0;z-index:99;width:640px;background:#222'; box.append(flow.node); document.body.append(box);
          const words = 'so the user wants something that works and I should think about which of these many ways is good enough here before writing'.split(' ');
          let text = '', n = 0, jumps = 0, most = 0; const was = new Map();
          let frames = 0; const end = performance.now() + 28000;
          while (performance.now() < end && (frames++ < 300 || n - flow.node.querySelectorAll('span').length < 100)) {      // by what was written, not by the clock: a busy computer draws less often
            for (let k = 0; k < 3; k++) text += words[(n * 7 + (n++ >> 3)) % words.length] + ' ';
            flow.set(text); await new Promise(requestAnimationFrame);
            const all = [...flow.node.querySelectorAll('span')]; most = Math.max(most, all.length);
            for (const s of all.slice(-60, -1)) { const x = Math.round(s.getClientRects()[0]?.left ?? -1); if (was.has(s) && was.get(s) !== x) jumps++; was.set(s, x); }
          }
          const gone = n - flow.node.querySelectorAll('span').length; box.remove(); return JSON.stringify({ jumps, most, gone, frames }); })()""", 40))
        self.assertEqual(said["jumps"], 0, said)
        self.assertLess(said["most"], 900)                       # and it does not grow for ever
        self.assertGreater(said["gone"], 50, said)

    def test_a_block_for_every_question_is_one_quiz(self):
        one = lambda n: f"```quiz\ntitle: Question {n}\nq: What is {n}?\nright: Number {n}\nwrong: Nothing\nwhy: It is number {n}.\n```\n"
        show = """(async () => { const { markdown } = await import('/js/markdown.js'), { card, placing } = await import('/js/cards.js'); placing('t' + Math.random()); const box = document.createElement('div');
          box.append(...markdown(%s, (kind, code, busy) => card(kind, code, busy))); const quizzes = [...box.querySelectorAll('div.quiz')].filter((q) => !q.parentElement.closest('div.quiz'));
          return JSON.stringify([quizzes.length, [1, 2, 3].map((n) => box.textContent.includes(`What is ${n}?`)), box.textContent.includes('```')]); })()"""
        for text in ("Here you go:\n\n" + "\n".join(map(one, (1, 2, 3))), one(1) + "\n### Question 2\n\n" + one(2) + one(3) + "\nHave fun!"):
            self.assertEqual(json.loads(self.js(show % json.dumps(text))), [1, [True] * 3, False], text)
        apart = one(1) + "\nNow something quite different, with a long explanation of why it matters so much here.\n\nAnd one more paragraph.\n\n" + one(2)
        self.assertEqual(json.loads(self.js(show % json.dumps(apart)))[0], 2)

    def test_a_block_behind_a_sentence_and_the_numbers_of_sources(self):
        said = json.loads(self.js("""(async () => { const { markdown, cite } = await import('/js/markdown.js'), { pagesOf } = await import('/js/stage.js'); const page = '<!doctype html><title>A</title><p>Hi</p>', kinds = [];
          const draw = (text) => { const box = document.createElement('div'); box.append(...markdown(text, (kind) => { kinds.push(kind); return document.createElement('hr'); })); return box; };
          const glued = 'Here it is.```html\\n' + page + '\\n```', named = '```pages\\n' + page + '\\n```'; const plain = draw(glued).textContent + draw(named).textContent;
          const box = document.createElement('div'); box.append(...markdown('True [1][2], not [7] and `x[1]`.')); cite(box, [{ address: 'https://a.example/', title: 'A' }, { address: 'javascript:1', title: 'B' }]);
          const ended = draw('Look:```html\\n' + page + '```\\n\\nDone.').textContent + draw('```html\\n' + page + '\\n```Enjoy it a lot!').textContent;
          return JSON.stringify([kinds, plain, ended, pagesOf([glued, named, 'Look:```html\\n' + page + '```'].map((text) => ({ who: 'model', text }))).length, [...box.querySelectorAll('a')].map((a) => [a.textContent, a.href]), box.textContent]); })()"""))
        self.assertEqual(said, [["html"] * 4, "Here it is.", "Look:Done.Enjoy it a lot!", 3, [["1", "https://a.example/"]], "True 1[2], not [7] and x[1]."])

    def test_links_in_an_answer(self):
        rows = {"See [the site](https://a.example/x).": [["the site", "https://a.example/x"]],
                "See https://a.example/x, or https://b.example.": [["https://a.example/x", "https://a.example/x"], ["https://b.example", "https://b.example/"]],
                "<https://a.example/x> and (https://b.example/y)": [["https://a.example/x", "https://a.example/x"], ["https://b.example/y", "https://b.example/y"]],
                "[Rust](https://a.example/Rust_(language)) or https://a.example/Rust_(language).": [["Rust", "https://a.example/Rust_(language)"], ["https://a.example/Rust_(language)", "https://a.example/Rust_(language)"]],
                "**https://a.example/a_b_c?q=1&r=2**": [["https://a.example/a_b_c?q=1&r=2", "https://a.example/a_b_c?q=1&r=2"]],
                "`https://a.example` [x](javascript:alert(1)) [y](file:///C:/) https:// http": []}
        found = json.loads(self.js("""(async () => { const { markdown } = await import('/js/markdown.js');
          return JSON.stringify(%s.map((text) => { const box = document.createElement('div'); box.append(...markdown(text)); return [[...box.querySelectorAll('a')].map((a) => [a.textContent, a.href]), box.textContent]; })); })()""" % json.dumps(list(rows))))
        self.assertEqual([links for links, _ in found], list(rows.values()))
        self.assertEqual(found[1][1], "See https://a.example/x, or https://b.example.", "the full stop is still there, outside the link")

    def test_a_recipe_for_more_people_is_worked_out_once(self):
        block = lambda *amounts: "title: Pancakes\nserves: 4\nwanted: 10\n" + "\n".join(f"ingredient: {a} | {n}" for a, n in zip(amounts, ("flour", "eggs", "milk")))
        said = json.loads(self.js("""(async () => { const { card, placing } = await import('/js/cards.js'); placing('t' + Math.random());
          const text = (source) => card('recipe', source, false, { before: () => 'For 4: 250 g flour, 3 eggs, 500 ml milk. I need it for 10.' }).textContent;
          return JSON.stringify([%s, %s].map((s) => { const t = text(s); return [t.includes('Serves 10'), t.includes('625 g'), t.includes('1562')]; })); })()""" % (json.dumps(block("250 g", "3", "500 ml")), json.dumps(block("625 g", "7.5", "1250 ml")))))
        self.assertEqual(said, [[True, True, False]] * 2)

    @unittest.skipUnless(config.SANDBOX_PYTHON.exists(), "needs the sandbox's Python")
    def test_typing_into_a_program(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box, mock.patch.object(config, "PROJECTS_DIR", Path(box)):
            self.js("""(async () => { const { runner } = await import('/js/cards.js'); window.run = runner("name = input('Who? ')\\nprint('Hi', name)", () => {}); run.style.cssText = 'position:fixed;inset:0;z-index:99'; document.body.append(run); run.querySelector('button').click(); })()""")
            def until(code):
                for _ in range(60):
                    self.tab.pump(0.2)
                    if self.js(code):
                        return True
            self.assertTrue(until("run.querySelector('pre')?.textContent === 'Who? '"))
            self.js("run.querySelector('input').value = 'Bo'; run.querySelector('form').requestSubmit()")
            self.assertTrue(until("run.querySelector('pre')?.textContent === 'Who? Bo\\nHi Bo\\n' && !run.querySelector('input') && run.innerText.includes('Done in')"))
            self.js("run.remove()")

    def test_a_video_is_made_by_the_video_model(self):
        """The model of Draw stayed behind Video until the page heard something new, and painted a picture."""
        from harness import easel
        brush = lambda key, makes, begins: {"key": key, "name": key, "about": "", "ready": True, "makes": makes, "edit": "start", "strength": 0.8, "begins": begins, "seconds": [2]}
        asked = []
        with mock.patch.object(easel, "painters", lambda: [brush("still", "picture", ""), brush("film", "video", "both")]), mock.patch.object(self.centre.easel, "make", lambda *a, **k: asked.append((a[1], k.get("makes")))):
            self.tab.open(self.centre.launch_address())
            self.tab.pump(1.2)
            self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Image').click()")
            self.tab.pump(0.8)
            press = lambda name: self.js(f"[...document.querySelectorAll('.easel-room button')].find((b) => b.textContent.trim() === '{name}').click()")
            self.js("const t = document.querySelector('.easel-inner textarea'); t.value = 'a fox runs'; t.dispatchEvent(new Event('input'))")
            for mode, go in (("Video", "Make the video"), ("Draw", "Draw it"), ("Video", "Make the video")):
                press(mode)
                press(go)
                self.tab.pump(0.4)
        self.assertEqual(asked, [("film", "video"), ("still", "picture"), ("film", "video")])

    def test_how_long_the_words_for_a_picture_may_be(self):
        self.tab.open(self.centre.launch_address())
        self.tab.pump(1.2)
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Image').click()")
        self.tab.pump(0.8)
        write = lambda what: json.loads(self.js(f"(() => {{ const t = document.querySelector('.easel-room textarea, .easel-inner textarea'); t.value = {what}; t.dispatchEvent(new Event('input')); const c = document.querySelector('.counted'); return JSON.stringify([c.hidden, c.textContent, c.classList.contains('over')]); }})()"))
        self.assertTrue(write("''")[0])
        self.assertEqual(write("'a fox'"), [False, "5 of 2,000 characters", False])
        hidden, words, over = write("'word '.repeat(500)")
        self.assertEqual((hidden, over, words), (False, True, "2,499 of 2,000 characters. Make it shorter"))
        if os.environ.get("SHOT"):
            self.tab.screenshot(Path(os.environ["SHOT"]) / "counted.png")

    def test_the_wheel_makes_the_plan_bigger(self):
        """What lies under the mouse stays there, pulling moves it, and a pull is not a click."""
        self.tab.open(self.centre.launch_address())
        self.tab.pump(1.2)
        found = json.loads(self.js("""(async () => { const [{ map }, { state }] = await Promise.all([import('/js/map.js'), import('/js/state.js')]);
          const step = (i) => ({ id: `s${i}`, parent: null, role: 'code', test: 'none', state: 'queued', depends: i ? [`s${i - 1}`] : [], title: `Step ${i}`, attempts: 0 });
          state.steps = Array.from({ length: 9 }, (_, i) => step(i)); state.job = { state: 'paused' }; state.events ||= [];
          const view = document.createElement('div'); view.className = 'view'; view.style.cssText = 'position:fixed;left:0;top:0;width:700px;height:500px;z-index:99;background:#111'; document.body.append(view); map(view);
          const node = [...view.querySelectorAll('.node')][3], at = () => { const r = node.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; }, wait = () => new Promise((r) => setTimeout(r, 60));
          await wait(); view.scrollTop = 200; const [x, y, w] = at();
          const wheel = (by, more) => { const e = new WheelEvent('wheel', { deltaY: by, clientX: x, clientY: y, bubbles: true, cancelable: true, ...more }); node.dispatchEvent(e); return e.defaultPrevented; };
          const took = [wheel(-120), wheel(-120), wheel(-120)], left = wheel(-120, { shiftKey: true }), big = at(), button = !view.querySelector('.map-whole').hidden;
          let clicks = 0; node.addEventListener('click', () => clicks++); const point = (kind, px, py, buttons) => node.dispatchEvent(new PointerEvent(kind, { clientX: px, clientY: py, button: 0, buttons, bubbles: true, pointerType: 'mouse' })), was = view.scrollTop;
          point('pointerdown', x, y, 1); point('pointermove', x, y - 60, 1); point('pointerup', x, y - 60, 0); node.click(); const pulled = view.scrollTop - was; await wait(); const before = clicks; SHOT
          for (let i = 0; i < 40; i++) wheel(120); const small = at()[2]; view.querySelector('.map-whole').click(); const again = at()[2], hidden = view.querySelector('.map-whole').hidden; if (!window.keepMap) view.remove();
          return JSON.stringify({ took, left, off: [big[0] - x, big[1] - y], w, big: big[2], button, pulled, before, small, again, hidden }); })()""".replace("SHOT", ""), 30))
        self.assertEqual((found["took"], found["left"], found["button"], found["hidden"]), ([True] * 3, False, True, True))
        self.assertGreater(found["big"], found["w"] * 1.6)
        self.assertLess(max(map(abs, found["off"])), 3, found)
        self.assertAlmostEqual(found["pulled"], 60, delta=2)
        self.assertEqual(found["before"], 0)
        self.assertLess(found["small"], found["w"] * 0.5)
        self.assertAlmostEqual(found["again"], found["w"], delta=1)

    def test_models_for_one_job_and_as_the_usual_ones(self):
        some = next(iter(config.MODELS.values()))
        models = {k: replace(some, key=k, name=n, trial=False, path=Path(__file__), about="Good at many things") for k, n in (("big", "Big Planner 30B"), ("quick", "Quick Coder 12B"), ("other", "Other One 20B"))}
        asked, saved = [], []
        with mock.patch.object(config, "MODELS", models), mock.patch.object(config, "PLANNER", "big"), mock.patch.object(config, "HELPER", "big"), mock.patch.object(config, "CODER", "quick"), mock.patch.object(config, "SECOND_CODER", "big"), \
                mock.patch.object(self.centre.engine, "submit", lambda request, *more, models=None: asked.append(models) or "x"), mock.patch.object(self.centre.shop, "_save", lambda change: saved.append(change({"roles": {}}))):
            self.tab.open(self.centre.launch_address())
            self.tab.pump(1.2)
            self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
            self.tab.pump(0.8)
            shown = lambda: json.loads(self.js("JSON.stringify([...document.querySelectorAll('.cast-one .pick')].map((b) => b.innerText.trim()))"))
            self.assertEqual(shown(), ["Big Planner 30B", "Quick Coder 12B", "Big Planner 30B"])
            choose = lambda n, name: self.js(f"document.querySelectorAll('.cast-one .pick')[{n}].click(); [...document.querySelectorAll('.cast-one')[{n}].querySelectorAll('[role=option]')].find((b) => b.innerText.includes('{name}')).click()")
            choose(1, "Other One")
            self.tab.pump(0.3)
            self.assertEqual(shown()[1], "Other One 20B")
            if os.environ.get("SHOT"):
                self.js("document.querySelectorAll('.cast-one .pick')[2].click()")
                self.tab.pump(0.4)
                self.tab.screenshot(Path(os.environ["SHOT"]))
                self.js("document.querySelectorAll('.cast-one .pick')[2].click()")
            self.js("const t = document.querySelector('.home textarea'); t.value = 'A clock'; [...document.querySelectorAll('.home .composer button')].at(-1).click()")
            self.tab.pump(0.8)
            self.assertEqual((asked, config.CODER), ([{"planner": "big", "coder": "other", "second_coder": "big"}], "quick"))      # for this job only
            self.js("document.querySelector('.cast-one') || [...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
            self.tab.pump(0.5)
            choose(1, "Other One")
            self.js("document.querySelector('.cast-keep button').click()")
            self.tab.pump(0.6)
            self.assertEqual((config.CODER, config.PLANNER, len(saved), self.js("Boolean(document.querySelector('.cast-keep'))")), ("other", "big", 1, False))

    def test_long_names_stay_inside_the_memory_bars(self):
        self.centre.store.broadcast({"type": "gauges", **self.reading, "users": self.users, "loaded": NAME})
        self.centre.users = self.users
        for size in ("262px", "220px"):
            self.js(f"document.querySelector('#nav').style.width = '{size}'")
            self.tab.pump(0.2)
            found = json.loads(self.js("""(() => { const edge = document.querySelector('#nav').getBoundingClientRect().right - 10, all = [...document.querySelectorAll('.memory, .memory *')];
              return JSON.stringify({ names: document.querySelector('.nav-about').innerText.includes('Some-Very'), bars: document.querySelectorAll('.memory').length, out: all.filter((e) => e.getBoundingClientRect().right > edge).length }); })()"""))
            self.assertEqual(found, {"names": True, "bars": 2, "out": 0})
            over = json.loads(self.js("""JSON.stringify([...document.querySelectorAll('.memory')].flatMap((m) => {
              const lines = [...m.querySelectorAll('*')].filter((e) => !e.children.length && (e.textContent.trim() || e.closest('.bar, .stack'))).map((e) => e.getBoundingClientRect()).filter((b) => b.height && b.width).sort((a, b) => a.top - b.top);
              return lines.flatMap((a, n) => lines.slice(n + 1).filter((b) => b.top < a.bottom - 2 && b.left < a.right - 1 && b.right > a.left + 1).map((b) => [Math.round(a.top), Math.round(b.top)])); }))"""))
            self.assertEqual(over, [], "nothing lies over something else")
        if os.environ.get("SHOT"):
            self.tab.screenshot(Path(os.environ["SHOT"]))

    def test_keys_and_menus_of_a_browser_do_nothing(self):
        press = "JSON.stringify([%s].map(([key, more]) => !document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...more }))))"
        gone = "['F12', {}], ['I', { ctrlKey: true, shiftKey: true }], ['u', { ctrlKey: true }], ['j', { ctrlKey: true }], ['p', { ctrlKey: true }], ['f', { altKey: true }]"
        kept = "['c', { ctrlKey: true }], ['v', { ctrlKey: true }], ['f', { ctrlKey: true }], ['a', {}], ['e', { ctrlKey: true, altKey: true }]"
        self.assertEqual(json.loads(self.js(press % gone)), [True] * 6)
        self.assertEqual(json.loads(self.js(press % kept)), [False] * 5)
        click = "(() => { const e = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: 9000, clientY: 9000 }); document.querySelector('%s').dispatchEvent(e); const m = document.querySelector('.copy-menu')?.getBoundingClientRect(); return JSON.stringify([e.defaultPrevented, Boolean(m), !m || m.right < innerWidth && m.bottom < innerHeight]); })()"
        self.assertEqual(json.loads(self.js(click % "#nav")), [True, False, True])
        self.assertEqual(json.loads(self.js(click % "textarea")), [False, False, True])
        self.js("getSelection().selectAllChildren(document.querySelector('.nav-about'))")
        self.assertEqual(json.loads(self.js(click % "#nav")), [True, True, True])

    def test_the_list_of_model_folders(self):
        home = Path(config.PICTURES_DIR) / "f"
        for name in ("now", "before"):
            (home / name / "one").mkdir(parents=True)
        (home / "before" / "one" / "x.gguf").write_bytes(b"x" * 2_000_000)
        with mock.patch.object(config, "MODELS_DIR", home / "before"), mock.patch.object(config, "LINKED_FILE", home / "linked.json"), mock.patch.dict(config.PICTURE_MODELS, clear=True):
            config.LINKED_FILE.write_text(json.dumps({"folders": {"now": str(home / "now"), "all": [str(home / "before"), str(home / "gone")]}}), "utf-8")
            self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Models').click()")
            self.tab.pump(3)
            self.js("document.querySelector('.folders > summary').click()")
            self.tab.pump(0.5)
            text = self.js("document.querySelector('.folders')?.innerText || document.body.innerText.slice(0, 900)")
            for word in ("New models go here", "Not there now", "Choose another folder"):
                self.assertIn(word, text)
            self.assertEqual(self.js("document.querySelectorAll('.folder-row').length"), 3)
            self.assertEqual(self.js("(() => { const box = document.querySelector('.folders').getBoundingClientRect().right + 1; return [...document.querySelectorAll('.folders *')].filter((e) => e.getBoundingClientRect().right > box).length; })()"), 0)
            self.js("document.querySelector('.folders').scrollIntoView({ block: 'end' })")
            if os.environ.get("SHOT"):
                self.tab.pump(0.4)
                self.tab.screenshot(Path(os.environ["SHOT"]))
            self.js("[...document.querySelectorAll('.folder-row button')].find((b) => b.textContent === 'Use for new ones').click()")
            for _ in range(40):                                  # FOUND beside many other tests: after 1.5 seconds it had not arrived yet
                self.tab.pump(0.25)
                if config.model_folders()[0] == home / "before":
                    break
            self.assertEqual(config.model_folders()[0], home / "before")
            self.tab.pump(1)
            self.assertTrue(self.js("document.querySelector('.folders').open"))          # it stays open when the page is drawn again

    def test_four_pictures_have_one_toy_and_a_bar_for_all(self):
        room, go = self.centre.easel, threading.Semaphore(0)

        def paint(prompt, output, *_, stop=None, **__):
            room._from_model("model", {"state": "loading"})
            for step in (1, 2):
                go.acquire(timeout=10)
                room._from_model("model", {"state": "drawing", "step": step, "steps": 2})
            go.acquire(timeout=10)
            output.write_bytes(b"\x89PNG\r\n\x1a\n")
            return {"seconds": 1}
        room.models.make_image = paint
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Image').click()")
        self.tab.pump(0.4)
        room.make("a fox in snow", next(iter(config.PICTURE_MODELS)), count=4)
        seen = []
        for _ in range(40):                                      # a busy computer draws the first bar a little later
            if self.js("!!document.querySelector('.wait-all')?.innerText.trim()"):
                break
            self.tab.pump(0.1)
        for k in range(12):
            until = time.monotonic() + 10                        # FOUND beside many other tests: the page was a step behind, and a picture was never seen
            while time.monotonic() < until and f"{k // 3} of 4 done" not in self.js("document.querySelector('.wait-all')?.innerText || ''"):
                self.tab.pump(0.1)
            self.tab.pump(0.35)
            seen.append(json.loads(self.js("""(() => { const all = document.querySelector('.wait-all'); return JSON.stringify([+all.firstChild.style.getPropertyValue('--part'), all.innerText.split('\\n')[0], document.querySelector('.wait').dataset.run, all.hidden]); })()""")))
            go.release()
        room.thread.join(10)
        parts = [part for part, *_ in seen]
        self.assertEqual(parts, sorted(parts))                   # the bar never goes back
        self.assertGreater(parts[-1], 0.85)
        self.assertEqual(len({run for *_, run, _ in seen}), 1)   # a new run would be a new toy
        self.assertEqual(list(dict.fromkeys(words for _, words, *_ in seen)), [f"{n} of 4 done" for n in range(4)])
        self.assertFalse(any(hidden for *_, hidden in seen))

    def test_the_end_of_a_video_is_no_second(self):
        """After the last step nothing counts any more, and that can take minutes."""
        found = json.loads(self.js("""(async () => { const { waiting } = await import('/js/waiting.js'); const w = waiting({}), pause = (ms) => new Promise((r) => setTimeout(r, ms)), out = []; document.body.append(w.node);
          const left = () => w.node.querySelector('.wait-side .num').textContent, tell = async (meter, run = 'a run') => { w.update(run, { title: 'x', ...meter }); await pause(700); out.push(left()); };
          w.update('a run', { phase: 'drawing', step: 1, steps: 2 }); await pause(400); await tell({ phase: 'drawing', step: 2, steps: 3 }); await tell({ phase: 'finishing', step: 3, steps: 3 }); await tell({ phase: 'finishing', step: 3, steps: 3, left: 240 });
          w.update('another', { phase: 'drawing', step: 1, steps: 3, after: 300, title: 'x' }); await pause(400); await tell({ phase: 'drawing', step: 2, steps: 3, after: 300 }, 'another'); w.node.remove(); return JSON.stringify(out); })()"""))
        self.assertRegex(found[0], r"^about \d+ s for the steps$")
        self.assertRegex(found[1], r"^\d s so far$")
        self.assertEqual(found[2:], ["about 4 min left", "about 5 min left"])

    # ------------------------------------------------------------ gradual changes
    def slowly(self):
        """In slow motion: a busy computer leaves out pictures, and could miss a short change as a whole."""
        self.js("(() => { const real = Element.prototype.animate; window.normal = () => { Element.prototype.animate = real; }; Element.prototype.animate = function (...how) { const run = real.apply(this, how); run.playbackRate = 0.2; return run; }; })()")
        self.addCleanup(self.js, "normal()")

    def at_rest(self, code):
        """Waits until the change is over: until code is true for a moment."""
        for _ in range(60):
            self.tab.pump(0.4)
            if self.js(code):
                return self.tab.pump(0.4)

    def test_the_toy_shrinks_and_the_picture_grows(self):
        room, go = self.centre.easel, threading.Event()

        def paint(prompt, output, *_, stop=None, **__):
            go.wait(10)
            output.write_bytes(PICTURE)
            return {"seconds": 1}
        room.models.make_image = paint
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Image').click()")
        self.tab.pump(0.4)
        room.make("a fox in snow", next(iter(config.PICTURE_MODELS)))
        opened = "(() => { const now = document.querySelector('.easel-now .wait')?.offsetHeight ?? 0, same = now > 200 && now === window.before; window.before = now; return same; })()"
        self.at_rest(opened)
        full = self.js("document.querySelector('.easel-now .wait').offsetHeight")
        self.assertGreater(full, 200)
        self.slowly()
        self.js("window.sizes = []; (function look() { const h = (s) => Math.round(document.querySelector(s)?.getBoundingClientRect().height ?? -1); sizes.push([h('.easel-now .wait'), h('.easel-shown')]); requestAnimationFrame(look); })()")
        go.set()
        room.thread.join(10)
        self.at_rest("sizes.length > 9 && sizes.at(-1)[0] === -1 && sizes.at(-1)[1] > 200 && sizes.slice(-9).every((s) => s[1] === sizes.at(-1)[1])")
        self.js("normal()")
        sizes = json.loads(self.js("JSON.stringify(sizes)"))
        self.assertTrue(any(20 < toy < full - 20 for toy, _ in sizes), "the toy got smaller bit by bit")
        final = sizes[-1][1]
        self.assertEqual(sizes[-1][0], -1)
        self.assertGreater(final, 200)
        self.assertTrue(any(20 < shown < final - 20 for _, shown in sizes), "the picture grew bit by bit")
        # and again: the toy is used a second time, whole
        go.clear()
        room.make("a fox in snow", next(iter(config.PICTURE_MODELS)))
        self.js("window.before = 0")
        self.at_rest(opened)
        self.assertEqual(self.js("document.querySelector('.easel-now .wait').offsetHeight"), full)
        go.set()

    def test_a_long_text_is_pasted_as_a_file(self):
        def until(code):
            end = time.monotonic() + 8
            while time.monotonic() < end and not self.js(f"Boolean({code})"):
                self.tab.pump(0.1)
            self.assertTrue(self.js(f"Boolean({code})"), code)
        name = "f" * 15 + "1"
        self.centre.talk._save({"id": name, "title": "Long", "created": 1, "updated": 2e9, "entries": [{"who": "you", "text": "x", "files": [{"name": "a.pdf", "text": "b", "long": True}]},
            {"who": "model", "text": "One.", "read": {"parts": 9, "of": 41}}, {"who": "you", "text": "All"}, {"who": "model", "text": "Two.", "read": {"whole": True}}]})
        self.addCleanup(self.centre.talk._file(name).unlink, missing_ok=True)
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.js("location.hash = '#/talk'")
        until("[...document.querySelectorAll('.talk button')].some((b) => b.textContent.includes('Long'))")
        self.js("[...document.querySelectorAll('.talk button')].find((b) => b.textContent.includes('Long')).click()")
        until("document.body.textContent.includes('Looked up 9 of 41 passages in the file') && document.body.textContent.includes('Read the whole file, part by part')")
        paste = """(() => { const data = new DataTransfer(); data.setData('text/plain', %s); const box = document.querySelector('textarea[aria-label]'), e = new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true });
          box.dispatchEvent(e); return [e.defaultPrevented, [...document.querySelectorAll('.pill')].filter((p) => p.textContent.includes('Pasted text')).map((p) => p.textContent)]; })()"""
        self.assertEqual(self.js(paste % "'short text'"), [False, []])
        self.assertEqual(self.js(paste % "'word '.repeat(2000)"), [True, ["Pasted text2000 words"]])
        self.js("[...document.querySelectorAll('.pill button')].at(-1).click()")

    def test_a_pdf_is_read_in_the_window(self):
        from tests.test_phone import small_pdf
        pdf = base64.b64encode(small_pdf("The rent is 1850 dollars.", "Cats are allowed.")).decode()
        self.js("location.hash = '#/talk'")
        self.tab.pump(0.5)
        said = json.loads(self.js("""(async () => { const { attach } = await import('/js/attach.js'); const make = (name, type) => new File([Uint8Array.from(atob('%s'), (c) => c.charCodeAt(0))], name, { type });
          const got = await attach(make('a.pdf', 'application/pdf'), { letters: 9000, pictures: 3, tell() {} }), less = await attach(make('a.pdf', ''), { letters: 210, pictures: 3, tell() {} }); return JSON.stringify([got, less.file.text.length < 420]); })()""" % pdf))
        self.assertEqual((said[0]["images"], said[0]["file"]["name"], said[0]["file"]["note"], said[1]), ([], "a.pdf", "2 pages", True))
        self.assertIn("[Page 2]\nCats are allowed.", said[0]["file"]["text"])

    def test_a_link_can_be_read_without_search(self):
        sent = []
        self.centre.talk.send = lambda *a, **k: sent.append(a) or {"id": ""}
        self.js("location.hash = '#/talk'")
        self.tab.pump(0.6)
        typed = "(() => { const box = document.querySelector('.composer textarea'); box.value = '%s'; box.dispatchEvent(new Event('input')); })()"
        pill = "document.querySelector('.composer button.pill')?.innerText.trim() || ''"
        self.js(typed % "What is this?")
        self.assertEqual(self.js(pill), "")
        self.js(typed % "What is https://www.a.example/boats?x=1, please?")
        self.assertEqual(self.js(pill), "Read the page at a.example")
        enter = "document.querySelector('.composer textarea').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }))"
        for press, searched in ((False, False), (True, True)):
            self.js(typed % "What is https://www.a.example/boats?x=1, please?")
            if press:
                self.js("document.querySelector('.composer button.pill').click()")
                self.assertEqual(self.js(pill), "Reads the page at a.example")
            self.js(enter)
            self.tab.pump(0.6)
            self.assertEqual(sent[-1][7], searched)
        self.assertEqual(self.js(pill), "", "it was for that one message")

    def test_topics_hold_chats_together(self):
        for n, title in enumerate(("The lease", "The kitchen", "Something else")):
            self.centre.talk._save({"id": f"{n}" * 16, "title": title, "created": 1, "updated": 2e9 + n, "entries": [{"who": "you", "text": "Hi"}, {"who": "model", "model": "A", "text": "Hello"}]})
        flat = self.centre.topics.save("My flat", "I rent.")
        self.centre.topics.put(["0" * 16, "1" * 16], flat)
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.js("location.hash = '#/talk'")
        self.tab.pump(0.6)
        names = "JSON.stringify([...document.querySelectorAll('.talk-list .talk .name')].map((e) => e.innerText.trim().replace(/\\s+/g, ' ')))"
        press = "document.querySelector('%s').click()"
        self.assertEqual(json.loads(self.js(names))[:2], ["My flat 2", "Something else"])
        self.js(press % ".topic .name")
        self.tab.pump(0.6)
        self.assertEqual(json.loads(self.js(names))[:4], ["My flat 2", "The kitchen", "The lease", "Something else"])
        self.js(press % '[aria-label="New chat in My flat"]')
        self.tab.pump(0.6)
        self.assertIn("My flat", self.js("document.querySelector('.composer button.pill').innerText"))
        self.js("[...document.querySelectorAll('.talk')].find((e) => e.textContent.includes('Something else')).querySelector('[aria-label=\"Move to a topic\"]').click()")
        self.tab.pump(0.4)
        self.js("[...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Move here').click()")
        self.tab.pump(0.8)
        self.assertEqual(len(self.centre.topics.view()[0]["chats"]), 3)
        self.js(press % '[aria-label="Change My flat"]')
        self.tab.pump(0.4)
        self.js("(() => { const b = document.querySelector('#sheet input'); b.value = 'Home'; [...document.querySelectorAll('#sheet button')].find((x) => x.textContent === 'Save').click(); })()")
        self.tab.pump(0.8)
        self.assertEqual(json.loads(self.js(names))[0], "Home 3")
        self.assertEqual(self.js("document.getElementById('sheet').hidden"), True)

    def test_diagrams_are_drawn(self):
        """Most models know Mermaid. What can be read is drawn, and everything else stays as code."""
        said = self.toy("""const { flow, talks, slices, arrange, diagram } = await import('/js/diagram.js'), { card } = await import('/js/cards.js'), size = () => ({ w: 80, t: 40 });
            const a = flow('flowchart TD\\n A([Start]) --> B{"Is it (really) so?"}\\n B -->|Yes| C[One<br/>two] & D\\n B -- No way --> A\\n C -.-> D\\n D ==> E\\n E --- F-1\\n style A fill:#fff\\n subgraph G [My group]\\n F-1 <--> H\\n end');
            const placed = arrange(a, size); let over = 0; placed.nodes.forEach((x, i) => placed.nodes.forEach((y, k) => { if (i < k && Math.abs(x.x - y.x) < 80 && Math.abs(x.y - y.y) < 40) over++; }));
            const many = flow('graph LR\\n' + Array.from({ length: 40 }, (_, i) => `N${i} --> N${(i * 7 + 3) % 40}`).join('\\n')), big = arrange(many, size);
            const t = talks('sequenceDiagram\\n participant A as Ann\\n A->>Bob: Hi: there\\n loop again\\n Bob-->>A: Yes\\n end\\n Note over A,Bob: Fine');
            const bad = ['mindmap\\n  root((Hi))', 'flowchart TD\\n A[never closed --> B', 'graph TD', 'sequenceDiagram\\n what is this', 'flowchart TD\\n ' + Array.from({ length: 90 }, (_, i) => `A${i}`).join('\\n ')].map((x) => diagram(x) === null);
            const evil = card('mermaid', 'flowchart TD\\n A["<img src=x onerror=alert(1)>hello"] --> B'); document.body.append(evil); const safe = !evil.querySelector('img') && evil.textContent.includes('hello'); evil.remove();
            return { nodes: a.nodes.map((n) => [n.id, n.text, n.shape, n.group]), edges: a.edges.map((e) => [e.from, e.to, e.text, e.dashed, e.thick, e.head, e.tail]), groups: a.groups, over, big: [big.nodes.length, big.box.every(Number.isFinite)], t: [t.who.map((w) => w.name), t.rows.length, t.rows[0].text], bad, safe,
                pie: slices('pie showData title Pets\\n "Dogs, big" : 45\\n "Cats" : 30'), half: card('mermaid', 'flowchart TD\\n A[', true).textContent };""")
        self.assertEqual(said["nodes"], [["A", "Start", "pill", -1], ["B", "Is it (really) so?", "choice", -1], ["C", "One\ntwo", "box", -1], ["D", "D", "box", -1], ["E", "E", "box", -1], ["F-1", "F-1", "box", 0], ["H", "H", "box", 0]])
        self.assertEqual(said["edges"], [["A", "B", "", False, False, True, False], ["B", "C", "Yes", False, False, True, False], ["B", "D", "Yes", False, False, True, False], ["B", "A", "No way", False, False, True, False],
                                         ["C", "D", "", True, False, True, False], ["D", "E", "", False, True, True, False], ["E", "F-1", "", False, False, False, False], ["F-1", "H", "", False, False, True, True]])
        self.assertEqual((said["groups"], said["over"], said["big"], said["t"]), (["My group"], 0, [40, True], [["Ann", "Bob"], 5, "Hi: there"]))
        self.assertEqual((said["bad"], said["safe"], said["pie"]), ([True] * 5, True, "title: Pets\ntype: share\nlabels: Dogs  big, Cats\nValue: 45, 30"))
        self.assertIn("Drawing it", said["half"])

    def test_answers_side_by_side(self):
        """Two models on the same question: both can be read next to each other, and the better one goes on in the chat."""
        self.centre.talk._save({"id": "9" * 16, "title": "Two models", "created": 1, "updated": 3e9, "entries": [{"who": "you", "text": "Why is the sky blue?"}, {"who": "model", "model": "A", "text": "Because of the light.", "speed": 20, "others": [{"who": "model", "model": "B", "text": "Short waves scatter **more**."}], "at": 1}]})
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.js("location.hash = '#/talk'")
        self.tab.pump(0.5)
        self.js("import('/js/state.js').then(({ tell }) => tell('go', { to: 'chat', id: '9999999999999999' }))")
        self.tab.pump(0.6)
        self.js("[...document.querySelectorAll('.talks button, .chat-row, .talk-row')].find((b) => b.textContent.includes('Two models'))?.click()")
        self.tab.pump(0.6)
        self.js("document.querySelector('[aria-label=\"See the answers side by side\"]').click()")
        self.tab.pump(0.4)
        seen = json.loads(self.js("JSON.stringify([document.querySelector('.beside-question').textContent, ...[...document.querySelectorAll('.beside section')].map((s) => [s.querySelector('b').textContent, s.className, s.querySelector('.prose').textContent.trim()])])"))
        self.assertEqual(seen, ["Why is the sky blue?", ["B", "", "Short waves scatter more."], ["A", "on", "Because of the light."]])
        self.js("document.querySelector('#sheet [aria-label=Close]').click()")
        mark = "(() => { const p = document.querySelector('%s'); const r = document.createRange(); r.selectNodeContents(p); getSelection().removeAllRanges(); getSelection().addRange(r); p.dispatchEvent(new PointerEvent('pointerup', { bubbles: true })); })()"
        self.js(mark % ".bubble.you")
        self.tab.pump(0.2)
        self.assertFalse(self.js("Boolean(document.querySelector('.ask-about'))"), "only answers are asked about")
        self.js(mark % ".answer .prose p")
        self.tab.pump(0.2)
        self.js("document.querySelector('.ask-about').click()")
        self.assertEqual(json.loads(self.js("(() => { const b = document.querySelector('.composer textarea'), said = [b.value, b.selectionStart === b.value.length, Boolean(document.querySelector('.ask-about'))]; b.value = ''; b.dispatchEvent(new Event('input')); return JSON.stringify(said); })()")),
                         ["About this part of your answer:\n“Because of the light.”\n\n", True, False])
        self.js("document.querySelector('[aria-label=\"See the answers side by side\"]').click()")
        self.tab.pump(0.3)
        self.js("[...document.querySelectorAll('.beside button')].find((b) => b.textContent === 'Use this one').click()")
        self.tab.pump(0.6)
        self.assertEqual([self.centre.talk._load("9" * 16)["entries"][1]["model"], self.js("document.getElementById('sheet').hidden")], ["B", True])

        def again(name, model, *_, **__):                        # a third one answers, and the comparison opens by itself
            talk = self.centre.talk._load(name)
            old = talk["entries"][1]
            talk["entries"][1] = {"who": "model", "model": model, "text": "Blue light is spread out.", "others": [*old.pop("others"), old], "at": 2}
            self.centre.talk._save(talk)
            self.centre.store.broadcast({"type": "talk", "changed": True})
        ready = [{"key": k, "name": k, "about": "", "ready": True, "mb": 0, "thinks": False, "sees": False} for k in ("B", "C")]
        with mock.patch.object(self.centre.talk, "choices", lambda *_, **__: ready), mock.patch.object(self.centre.talk, "again", again):
            self.centre.store.broadcast({"type": "talk", "changed": True})
            self.tab.pump(0.6)
            self.js("document.querySelector('[aria-label=\"See the answers side by side\"]').click()")
            self.tab.pump(0.3)
            self.assertEqual(json.loads(self.js("JSON.stringify([...document.querySelectorAll('.beside-more button')].map((b) => b.textContent))")), ["C", "B again"])
            self.js("document.querySelector('.beside-more button').click()")
            self.tab.pump(1.2)
            self.assertEqual(json.loads(self.js("JSON.stringify([...document.querySelectorAll('.beside section')].map((s) => [s.querySelector('b').textContent, s.className]))")), [["A", ""], ["B", ""], ["C", "on"]])
        self.js("document.querySelector('#sheet [aria-label=Close]').click()")

    def test_saved_prompts_and_earlier_answers(self):
        self.centre.prompts.save("Answer a mail", "Write a friendly answer to {mail}, please")
        self.centre.prompts.save("Shorter", "Make it shorter")
        self.centre.talk._save({"id": "b" * 16, "title": "Two answers", "created": 1, "updated": 2e9, "entries": [{"who": "you", "text": "Hi"}, {"who": "model", "model": "A", "text": "The second one", "others": [{"who": "model", "model": "B", "text": "The first one"}], "at": 1}]})
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.js("location.hash = '#/talk'")
        self.tab.pump(0.5)
        typed = "(() => { const box = document.querySelector('.composer textarea'); box.focus(); box.value = '%s'; box.dispatchEvent(new Event('input')); })()"
        names = "JSON.stringify([...document.querySelectorAll('.slash:not([hidden]) .menu-name')].map((e) => e.textContent))"
        key = "document.querySelector('.composer textarea').dispatchEvent(new KeyboardEvent('keydown', { key: '%s', bubbles: true, cancelable: true }))"
        self.js(typed % "/")
        self.tab.pump(0.5)
        self.assertEqual(json.loads(self.js(names)), ["Answer a mail", "Shorter", "Change the list"])
        self.js(typed % "/mail")
        self.assertEqual(json.loads(self.js(names)), ["Answer a mail", "Change the list"])
        self.js(key % "Enter")
        box = json.loads(self.js("(() => { const b = document.querySelector('.composer textarea'); return JSON.stringify([b.value, b.value.slice(b.selectionStart, b.selectionEnd)]); })()"))
        self.assertEqual(box, ["Write a friendly answer to {mail}, please", "{mail}"], "it is not sent, and the blank is marked")
        self.assertEqual(json.loads(self.js(names)), [])
        self.js(typed % "/usr/bin is a folder")
        self.assertEqual(json.loads(self.js(names)), [])
        self.js(typed % "")
        self.js("[...document.querySelectorAll('.talk')].find((e) => e.textContent.includes('Two answers')).querySelector('button, a')?.click() ?? [...document.querySelectorAll('.talk')].find((e) => e.textContent.includes('Two answers')).click()")
        self.tab.pump(0.6)
        self.assertEqual(self.js("document.querySelector('.answer .prose').innerText.trim() + document.querySelector('.flip').innerText.trim()"), "The second one2 of 2")
        self.js("document.querySelector('.flip button').click()")
        self.tab.pump(0.6)
        self.assertEqual(self.js("document.querySelector('.answer .prose').innerText.trim() + document.querySelector('.flip').innerText.trim()"), "The first one1 of 2")

    def test_a_long_recording_is_written_down_with_times(self):
        """Eleven minutes: three parts, each cut where it is quiet, and the times of the second part count from the beginning of the recording."""
        heard = []

        def listen(sound, times=False):
            heard.append((len(sound) * 3 // 4 - 44) / 32000)
            return [[0, f"Part {len(heard)}."], [10, "More."], [40, "Later."]]
        with mock.patch("harness.voice.listen", listen):
            said = self.js("""(async () => { const { attach } = await import('/js/attach.js'), { pack } = await import('/js/voice.js'), n = 660 * 16000, s = new Float32Array(n), told = [];
                for (let i = 0; i < n; i++) s[i] = (i / 16000 > 290 && i / 16000 < 291) || (i / 16000 > 580 && i / 16000 < 581) ? 0 : Math.sin(i / 9) * .4;
                const file = new File([Uint8Array.from(atob(pack(s)), (c) => c.charCodeAt(0))], "talk.wav"), got = await attach(file, { letters: 9000, pictures: 0, tell: (t) => told.push(t), hears: true });
                let stopped = 0; const none = await attach(file, { letters: 9000, pictures: 0, tell: () => {}, hears: true, wanted: () => { stopped++; return false; } });
                return JSON.stringify([got.file.text, told, stopped, none]); })()""", 90)
        text, told, stopped, none = json.loads(said)
        first, second = heard[0], heard[0] + heard[1]
        self.assertTrue(290 < first < 291 and 580 < second < 581, heard)
        self.assertEqual(text.splitlines(), ["What is said in this recording of 11:00, with the time each part begins at:", "[0:00] Part 1. More.", "[0:40] Later.", "[4:50] Part 2. More.", "[5:30] Later.", "[9:40] Part 3. More.", "[10:20] Later."])
        self.assertEqual((told[1], told[2][:28], stopped, none, len(heard)), ("Listening, 0 of 11 minutes", "Listening, 5 of 11 minutes", 1, {"images": []}, 4))

    def test_a_long_talk_becomes_a_recording_and_is_not_lost(self):
        """A made tone is the microphone, and the clock is put forward instead of waiting four minutes."""
        def until(code):
            end = time.monotonic() + 10
            while time.monotonic() < end and not self.js(f"Boolean({code})"):
                self.tab.pump(0.1)
            self.assertTrue(self.js(f"Boolean({code})"), code)

        def goto(name):
            self.js("[...document.querySelectorAll('nav button')].find((b) => b.textContent.trim() === '%s').click()" % name.title().replace("Talk", "Chat"))
            until("document.querySelector('.talk-box')" if name == "talk" else "!document.querySelector('.talk-box')")
        ears = mock.patch("harness.voice.listen", lambda sound, times=False: [[0, "We begin."]] if times else "a few words")
        ready = mock.patch("harness.voice.ready", lambda: True)
        with ears, ready:
            goto("toys")                                         # Chat asks again whether speech is understood
            goto("talk")
            self.tab.pump(0.5)
            self.js("""(() => { const c = new AudioContext(), o = c.createOscillator(), to = c.createMediaStreamDestination(); o.connect(to); o.start(); window.ahead = 0; const now = performance.now.bind(performance); performance.now = () => now() + window.ahead;
              navigator.mediaDevices.getUserMedia = async () => to.stream.clone(); })()""")
            pills = "[...document.querySelectorAll('.added .pill')].map((p) => p.textContent).join('|')"
            self.js("document.querySelector('.talk-box .mic').click()")
            until("document.querySelector('.talk-box .mic.on')")
            self.js("window.ahead += 250000")
            until(f"{pills}.includes('Press the microphone to end it')")
            self.assertRegex(self.js(pills), r"^4:1\d\. Press")
            self.js("document.querySelector('.talk-box .mic').click()")
            until(f"/^Recording \\d+ \\w+ \\d\\d\\.\\d\\d\\.webm$/.test({pills})")
            self.js("document.querySelector('.added .pill .icon').click(); document.querySelector('.talk-box .mic').click()")      # the next one, and somebody goes to another section
            until("document.querySelector('.talk-box .mic.on')")
            self.js("window.ahead += 90000")
            goto("toys")
            self.tab.pump(1.5)
            goto("talk")
            until(f"{pills}.includes('Write down the recording')")

    def test_what_the_model_reads_of_a_file_can_be_seen_and_saved(self):
        self.centre.talk._save({"id": "c" * 16, "title": "A meeting", "created": 1, "updated": 2e9, "entries": [{"who": "you", "text": "Sum it up", "files": [{"name": "meeting.m4a", "text": "[0:00] We begin."}]}, {"who": "model", "model": "A", "text": "It began."}]})
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.js("location.hash = '#/talk'")
        for there, press in (("[...document.querySelectorAll('.talk')].find((e) => e.textContent.includes('A meeting'))", "?.querySelector('button, a')"),
                             ("document.querySelector('.mine button.file')", ""), ("document.querySelector('#sheet .file-text')", None)):
            for _ in range(100):
                if self.js(f"!!{there}"):
                    break
                self.tab.pump(0.2)
            if press is not None:
                self.js(f"{there}{press}.click()")
        self.assertEqual(self.js("document.querySelector('#sheet h2').innerText + ' ' + document.querySelector('#sheet .file-text').innerText"), "meeting.m4a [0:00] We begin.")
        self.js("window.saved = null; HTMLAnchorElement.prototype.click = function () { window.saved = this.download; }; [...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Save as text').click()")
        self.assertEqual(self.js("window.saved"), "meeting.txt")

    def test_a_folder_is_asked_with_its_pdf(self):
        from tests.test_phone import small_pdf
        place = Path(tempfile.mkdtemp()) / "Flat papers"
        self.addCleanup(shutil.rmtree, place.parent, True)
        place.mkdir()
        (place / "notes.txt").write_text("The key hangs in the kitchen.", "utf-8")
        (place / "lease.pdf").write_bytes(small_pdf("The rent is 1850 dollars."))
        self.js("location.hash = '#/talk'")
        self.tab.pump(0.5)
        folders = self.centre.folders
        which = folders.add(place)
        end = time.monotonic() + 15
        while time.monotonic() < end and (folders.reading or not (row := folders.view()[0])["files"] == 2):
            self.tab.pump(0.1)                                   # the window reads the PDF by itself
        self.assertEqual((folders.view()[0]["files"], folders.view()[0]["pdfs"]), (2, 0))
        self.assertEqual(folders.ready(which)[1].find([("rent", 1)], 2500)[1], ["lease.pdf"])
        self.js("document.querySelector('.composer [aria-label=Folder]').click()")
        self.tab.pump(0.5)
        self.assertIn("2 documents", self.js("document.querySelector('#sheet').innerText"))
        self.js("[...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Ask it').click()")
        self.tab.pump(0.5)
        self.assertEqual(self.js("document.querySelector('.composer [aria-label=Folder]').getAttribute('aria-pressed')"), "true")
        self.assertIn("Flat papers", self.js("document.querySelector('.composer .pill').innerText"))

    def test_a_deleted_chat_shrinks_away_where_it_was(self):
        for n in range(4):
            self.centre.talk._save({"id": f"{n:016x}", "title": f"Chat {n}", "created": n + 1, "updated": 2e9 - n, "entries": [{"who": "you", "text": "x"}]})
        self.centre.store.broadcast({"type": "talk", "changed": True})
        self.tab.pump(0.6)
        titles = "JSON.stringify([...document.querySelectorAll('.talk')].map((e) => [e.innerText.trim(), Math.round(e.getBoundingClientRect().height)]))"
        before = json.loads(self.js(titles))
        self.assertEqual([t for t, _ in before], [f"Chat {n}" for n in range(4)])
        self.slowly()
        self.js("window.sizes = []; (function look() { sizes.push([...document.querySelectorAll('.talk')].map((e) => [e.innerText.trim(), Math.round(e.getBoundingClientRect().height)])); requestAnimationFrame(look); })(); document.querySelector('[aria-label=\"Delete Chat 1\"]').click()")
        self.at_rest("sizes.at(-1).length === 3")
        sizes = json.loads(self.js("JSON.stringify(sizes)"))
        self.assertEqual([t for t, _ in sizes[-1]], ["Chat 0", "Chat 2", "Chat 3"])
        between = [row for row in sizes if len(row) == 4 and 2 < row[1][1] < before[1][1] - 2]
        self.assertTrue(between)
        self.assertTrue(all([t for t, _ in row] == [f"Chat {n}" for n in range(4)] for row in between))

    def test_the_models_section_says_that_it_is_checking(self):
        go, view = threading.Event(), self.centre.shop.view
        broken = [True]

        def slow(results):
            go.wait(10)
            if broken:
                raise CommandError("The folder is gone.")
            with mock.patch.dict(config.PICTURE_MODELS, clear=True):
                return view(results)
        self.centre.shop.view = slow
        self.again()                                             # nothing was fetched ahead yet
        look = "JSON.stringify([Boolean(document.querySelector('.shop-part .checking')?.offsetWidth), document.querySelectorAll('.card-soon').length])"

        def shows(what):
            until = time.monotonic() + 15                        # a busy computer draws it a little later
            while json.loads(self.js(look)) != what and time.monotonic() < until:
                self.tab.pump(0.1)
            self.assertEqual(json.loads(self.js(look)), what)
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Models').click()")
        shows([True, 2])
        go.set()
        shows([False, 0])                                        # it did not work: that is said, with a way to try again
        self.assertIn("The folder is gone.", self.js("document.querySelector('.shop-inner').innerText"))
        go.clear()
        broken.clear()
        self.js("[...document.querySelectorAll('.shop-part button')].find((b) => b.textContent === 'Try again').click()")
        shows([True, 2])
        go.set()
        shows([False, 0])

    def test_the_best_model_for_the_computer_stands_first(self):
        test = lambda score, each: {"version": claw_test.VERSION, "score": score, "right": 9, "of": 16, "jobs": [{"name": "Finds a free time", "points": 3, "ok": score > 50}], "speed": 20, "first": 30, "each": each, "sees": None, "think": False, "time": 1}
        old = {**test(99, 1), "version": 1}
        models = {k: config.Model(k, k.title(), Path(__file__), 32768, chat_about="x") for k in ("weak", "strong", "fresh", "older")}
        computer = self.centre.computer
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.addCleanup(setattr, computer, "results", computer.results)
        computer.results = Path(box.name) / "claw-tests.json"    # never the results of this computer
        (Path(box.name) / "claw-tests.json").write_text(json.dumps({"weak": test(31, 9), "strong": test(82, 20), "older": old}), "utf-8")
        with mock.patch.object(config, "MODELS", models), mock.patch.object(computer_module, "fits", lambda key: ""):
            self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
            self.js("[...document.querySelectorAll('.sides button')].find((b) => b.textContent === 'Computer').click()")
            self.tab.pump(0.8)
            self.js("document.querySelector('.computer .controls button').click()")
            self.tab.pump(0.2)
            rows = json.loads(self.js("JSON.stringify([...document.querySelectorAll('.claw-models button')].map((b) => b.innerText.replace(/\\s+/g, ' ')))"))
            chosen = self.js("document.querySelector('.claw-models [aria-pressed=true] b').textContent")
            tasks = self.js("fetch('/api/tasks').then((r) => r.json()).then((v) => JSON.stringify(v.models.map((m) => [m.key, m.score])))")
        self.assertEqual([r.split(" ")[0] for r in rows], ["Strong", "Weak", "Fresh", "Older"])
        self.assertEqual(chosen, "Strong")
        self.assertTrue("Best at this" in rows[0] and rows[0].endswith("82"), rows)
        self.assertTrue(rows[1].endswith("31") and "Not tested yet" in rows[3], rows)      # the older test was easier: it does not count
        self.assertEqual(dict(json.loads(tasks)), {"weak": 31, "strong": 82, "fresh": None, "older": None})

    def test_pictures_open_and_several_go_and_come_back(self):
        names = [f"2026-01-0{n} 10.00.00.png" for n in (4, 3, 2, 1)]
        for name in names:
            (config.PICTURES_DIR / name).write_bytes(PICTURE)
            (config.PICTURES_DIR / name).with_suffix(".json").write_text(json.dumps({"prompt": f"Picture {name[8:10]}"}), "utf-8")
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Image').click()")
        self.tab.pump(0.8)
        there = "JSON.stringify([...document.querySelectorAll('.wall .bare')].map((b) => b.dataset.id))"
        self.assertEqual(json.loads(self.js(there)), names)
        self.js("document.querySelectorAll('.wall .bare')[1].click()")
        self.tab.pump(0.3)
        self.assertIn("2 of 4", self.js("document.querySelector('.viewer').innerText"))
        press = "[...document.querySelectorAll('%s button')].find((b) => b.innerText.trim() === '%s').click()"
        self.js("document.querySelector('.viewer [aria-label=Close]').click()")
        self.js(press % (".wall-bar", "Choose"))
        self.js("document.querySelectorAll('.wall .bare')[0].click(); document.querySelectorAll('.wall .bare')[2].click()")
        self.tab.pump(0.3)
        self.assertIn("2 chosen", self.js("document.querySelector('.wall-bar').innerText"))
        self.js(press % (".wall-bar", "Delete"))
        self.tab.pump(1.2)
        self.assertEqual(json.loads(self.js(there)), [names[1], names[3]])
        self.js(press % (".toast", "Undo"))
        self.tab.pump(1.2)
        self.assertEqual(json.loads(self.js(there)), names)
        self.assertEqual(self.centre.easel.pictures()[0]["prompt"], "Picture 04")

    def test_what_is_new_is_told_once(self):
        toast = "[...document.querySelectorAll('.toast')].map((t) => t.innerText).join()"
        self.assertIn(f"Curlicue is now version {config.VERSION}", self.js(toast))
        self.js("[...document.querySelectorAll('.toast button')].at(-1).click()")
        self.tab.pump(0.8)
        sheet = self.js("document.querySelector('.sheet').innerText")
        self.assertIn(f"Version {news.read()[0]['version']}", sheet)
        self.assertIn((news.read()[0]["new"] + news.read()[0]["fixed"])[0].split(": ")[-1][:30], sheet)
        self.assertEqual(self.centre.store.settings()["news"], config.VERSION)
        self.again(1)
        self.assertEqual(self.js(toast), "")

    def test_the_other_agent_pages_scroll(self):
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
        for name in ("Tasks",):
            with self.subTest(name):
                self.js(f"[...document.querySelectorAll('.sides button')].find((b) => b.textContent === '{name}').click()")
                self.tab.pump(0.6)
                self.assertGreater(self.js("(() => { const page = document.querySelector('.claw'), more = document.createElement('div'); more.style.height = '3000px'; page.append(more); page.scrollTop = 9999; return page.scrollTop; })()"), 1500)

    def test_a_job_on_the_computer_asks_and_can_be_taken_back(self):
        from harness import hands
        from tests.test_tasks import Model, say
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        docs = Path(box.name) / "Documents"
        docs.mkdir()
        (docs / "list.txt").write_text("milk\nbread\n")
        models = {"m": config.Model("m", "Model", Path(__file__), 32768, chat_about="x")}
        room = self.centre.computer
        for name, new in (("files", Path(box.name) / "own"), ("folder", Path(box.name) / "chats"), ("models", Model(models, say("I look first.", ("read_file", {"path": "Documents/list.txt"})), say("", ("change_file", {"path": "Documents/list.txt", "old": "bread", "new": "bread\neggs"})), say("Added **eggs**.")))):
            self.addCleanup(setattr, room, name, getattr(room, name))
            setattr(room, name, new)
        press = "[...document.querySelectorAll('.computer button')].find((b) => b.innerText.trim() === '%s').click()"
        with mock.patch.object(config, "MODELS", models), mock.patch.object(computer_module, "_uses_tools", lambda *_: True), mock.patch.object(hands, "folders", lambda: {"Documents": docs}), mock.patch.object(hands, "closed", lambda *_: ""):
            self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
            self.js("[...document.querySelectorAll('.sides button')].find((b) => b.textContent === 'Computer').click()")
            self.tab.pump(0.6)
            self.js("(() => { const i = document.querySelector('.computer textarea'); i.value = 'Add eggs'; i.dispatchEvent(new Event('input')); document.querySelector('.computer [aria-label=Send]').click(); })()")
            self.tab.pump(1.5)
            self.assertIn("+eggs", self.js("document.querySelector('.computer-ask').innerText"))
            self.assertEqual((docs / "list.txt").read_text(), "milk\nbread\n")      # nothing happens before the answer
            self.assertIn("Waits for your answer", self.js("document.querySelector('.running').innerText"))
            self.js(press % "Allow")
            end = time.monotonic() + 8
            while time.monotonic() < end and not self.js("Boolean(document.querySelector('.computer .answer > .prose strong'))"):
                self.tab.pump(0.1)
            self.assertEqual((docs / "list.txt").read_text().split(), ["milk", "bread", "eggs"])
            self.assertEqual(self.js("document.querySelector('.computer .answer > .prose strong').textContent"), "eggs")
            self.js(press % "Undo")
            self.tab.pump(1)
            self.assertEqual((docs / "list.txt").read_text().split(), ["milk", "bread"])
            self.assertIn("taken back", self.js("document.querySelector('.computer .did-list').innerText"))
            delete = "document.querySelector('.slot-list [aria-label^=Delete]').click()"
            self.js(delete)
            self.assertEqual(len(room.chats()), 1)               # one press is not enough
            self.js(delete)
            self.tab.pump(0.8)
            self.assertEqual((room.chats(), self.js("document.querySelectorAll('.slot-list .talk').length")), ([], 0))

    # ------------------------------------------------------------ the toys that need more than a picture
    def test_one_restart_brings_the_newest_version(self):
        c, order = self.centre, []
        c.updater.check, c.open_again = lambda: order.append("look"), lambda: order.append("again")
        c.updater.state = {**c.updater.state, "state": "ready", "news": ["Better toys"]}
        c.store.broadcast({"type": "update", **c.updater.state})
        self.tab.pump(0.6)
        self.js("[...document.querySelectorAll('button.update')][0].click()")
        self.tab.pump(0.8)
        self.assertEqual(order, ["look", "again"])
        c.updater.state = {**c.updater.state, "state": "current"}
        found = news.read()
        self.js("import('/js/news.js').then((m) => m.newsSheet(%s))" % json.dumps(found[2]["version"]))
        self.tab.pump(0.8)
        self.assertEqual(self.js("""(() => { const all = [...document.querySelectorAll('.sheet .news, .sheet .news-before')]; return [all.findIndex((n) => n.className === 'news-before'), all.filter((n) => n.open).length, all.at(-1).querySelector('h3').textContent,
            document.querySelector('.sheet').scrollWidth <= document.querySelector('.sheet').clientWidth]; })()"""), [2, len(found), "Version 1.0.0", True])

    def test_a_video_model_that_came_alone_can_be_finished(self):
        from harness.shop import Shop
        rows, asked = [{"name": "film-Q8.gguf", "mb": 1600, "id": "film||some/film-Q8.gguf", "video": True, "more": 3_900_000_000}, {"name": "strange.gguf", "mb": 900, "id": "", "video": False, "more": 0}], []
        with mock.patch.object(Shop, "halves", lambda _: rows), mock.patch.object(Shop, "_painters", staticmethod(lambda: [])), mock.patch.object(Shop, "download_picture", lambda _, which: asked.append(which)):
            self.js("import('/js/state.js').then((m) => m.tell('go', { to: 'models' }))")
            self.tab.pump(2)
            self.assertEqual(self.js("[...document.querySelectorAll('.half')].map((n) => n.querySelectorAll('button').length)"), [1, 0])
            self.assertIn("cannot make videos yet: 3.", self.js("document.querySelector('.half').textContent"))
            if os.environ.get("SHOT"):
                self.js("document.querySelector('.half').scrollIntoView({ block: 'center' })")
                self.tab.pump(0.4)
                self.tab.screenshot(Path(os.environ["SHOT"]) / "half.png")
            self.js("document.querySelector('.half button').click()")
            self.tab.pump(0.5)
            self.assertEqual(asked, [rows[0]["id"]])

    def test_the_microphone_offers_what_it_needs_and_search_says_that_it_is_not_private(self):
        ears, asked = self.centre.ears, []
        with mock.patch("harness.voice.ready", lambda: bool(asked) and asked[-1] == "here"), mock.patch.object(ears, "install", lambda: asked.append("get")):
            self.js("import('/js/state.js').then((m) => m.tell('go', { to: 'image' }))")      # a page that was open while it came knows it too
            self.tab.pump(1.5)
            self.assertTrue(self.js("document.querySelector('.wish-box .mic') && document.querySelector('.mic').getBoundingClientRect().bottom <= document.querySelector('.make-row').getBoundingClientRect().top"))
            offered = "Boolean(document.querySelector('.sheet .ears'))"
            self.js("document.querySelector('.mic').click()")
            self.tab.pump(0.5)
            self.assertTrue(self.js(offered))
            if os.environ.get("SHOT"):
                self.tab.screenshot(Path(os.environ["SHOT"]) / "ears.png")
            ears.tell({"type": "ears", "doing": {"kind": "ears", "doing": "Downloading", "part": 0.4, "left": 9}, "problem": ""})
            asked.append("here")
            ears.tell({"type": "ears", "doing": None, "problem": ""})
            self.tab.pump(0.6)
            self.assertTrue(self.js("fetch('/api/easel').then((r) => r.json()).then((v) => v.hears)"))
            self.js("navigator.mediaDevices.getUserMedia = async () => { window.listened = (window.listened || 0) + 1; throw new Error('no microphone in the test'); }; document.querySelector('.mic').click()")
            self.tab.pump(0.5)
            self.assertEqual((self.js(offered), self.js("window.listened")), (False, 1))      # it listens, and offers nothing
            self.js("navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('in use', 'NotReadableError'); }; document.querySelector('.mic').click()")
            self.until("document.getElementById('toasts').textContent.includes('Another program is using the microphone')")
            asked.clear()
            self.js("location.hash = '#chat'; 1")
            self.again()
            self.until("document.querySelector('.mic')")
            self.js("document.querySelector('.mic').click()")
            self.until("document.querySelector('.sheet .ears')")
            self.assertIn("200 MB", self.js("document.querySelector('.sheet .ears').textContent"))
            self.js("document.querySelector('.ears .main').click()")
            self.tab.pump(0.5)
            self.assertEqual(asked, ["get"])
            ears.tell({"type": "ears", "doing": {"kind": "ears", "doing": "Downloading", "part": 0.4, "left": 9}, "problem": ""})
            self.tab.pump(0.4)
            self.assertEqual(self.js("document.querySelector('.ears .bar').getAttribute('aria-valuenow')"), "40")
            asked.append("here")
            ears.tell({"type": "ears", "doing": None, "problem": ""})
            self.tab.pump(0.6)
            self.assertIsNone(self.js("document.querySelector('.ears')"))
            self.assertIn("The microphone is ready", self.js("document.getElementById('toasts').textContent"))
        press = "document.querySelector('.think[aria-label=Search]').click()"
        self.js(press)
        self.tab.pump(0.3)
        self.assertIn("may keep them", self.js("document.querySelector('.sheet').textContent"))
        self.js("document.querySelector('.sheet .main').click()")
        self.assertEqual(self.js("document.querySelector('.think[aria-label=Search]').getAttribute('aria-pressed')"), "true")
        self.js(press)
        self.js(press)
        self.tab.pump(0.3)
        self.assertIsNone(self.js("document.querySelector('.sheet')"), "once is enough")

    def test_a_call_gets_what_it_needs_and_then_begins(self):
        """FOUND by the first real talk: it said "Press the microphone", and there was none in that section."""
        ears, mouth, here = self.centre.ears, self.centre.mouth, set()
        voices = lambda: [["light_m1", "Man 1"], ["light_f2", "Woman 1"]] if "mouth" in here else []
        models = [{"key": "m", "name": "M", "no": "", "sees": False, "context": 32768, "test": None}]
        real = self.centre.computer.view
        with mock.patch("harness.voice.ready", lambda: "ears" in here), mock.patch("harness.speech.voices", voices), mock.patch.object(ears, "install", lambda: None), mock.patch.object(mouth, "install", lambda: None), \
                mock.patch.object(self.centre.computer, "view", lambda key="": {**real(key), "models": models}):
            self.js("localStorage.setItem('computer-live-known', '1'); localStorage.setItem('computer-model', 'm'); navigator.mediaDevices.getUserMedia = async () => { throw Object.assign(new Error('x'), { name: 'NotFoundError' }); }; 1")
            self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
            self.js("[...document.querySelectorAll('.sides button')].find((b) => b.textContent === 'Computer').click()")
            self.tab.pump(1)
            call = "[...document.querySelectorAll('.computer button')].find((b) => b.textContent === 'Call it')"
            self.assertTrue(self.js(f"Boolean({call}) && Boolean(document.querySelector('.computer .mic'))"), self.js("location.hash + document.body.innerText.slice(0, 600)"))
            self.js(f"{call}.click()")
            self.tab.pump(0.5)
            self.assertIn("It asks for that next", self.js("document.querySelector('.sheet .ears').textContent"))
            for part, one in (("ears", ears), ("mouth", mouth)):
                one.tell({"type": part, "doing": {"kind": part, "doing": "Downloading", "part": 0.4, "left": 9}, "problem": ""})
                self.tab.pump(0.3)
                here.add(part)
                one.tell({"type": part, "doing": None, "problem": ""})
                self.tab.pump(0.8)
                if part == "ears":
                    self.assertIn("Then the call begins", self.js("document.querySelector('.sheet .mouth').textContent"))
            self.assertIn("No microphone was found", self.js("document.getElementById('toasts').textContent"))      # so it went on to the call by itself
            self.js("document.querySelector('.computer [aria-label=Voice]').click()")
            self.tab.pump(0.3)
            self.assertEqual(self.js("[...document.querySelectorAll('.voices button')].map((b) => b.textContent + b.getAttribute('aria-pressed')).join()"), "Man 1true,Woman 1false")
            if folder := os.environ.get("VOICE_SHOT"):
                self.tab.screenshot(Path(folder) / "voices.png")
            self.js("[...document.querySelectorAll('.sheet button')].at(-1).click()")

    def test_the_speaker_offers_a_voice(self):
        mouth, asked = self.centre.mouth, []
        with mock.patch("harness.speech.voices", lambda: [["light_m1", "A voice"]] if "here" in asked else []), mock.patch.object(mouth, "install", lambda: asked.append("get")):
            self.js("location.hash = '#chat'; 1")
            self.again()
            for what, then in (("document.querySelector('.talk-box [aria-label=Voice]')", ".click()"), ("document.querySelector('.sheet .mouth .main')", " && 1")):
                until = time.monotonic() + 15                    # a busy computer opens the page a little later
                while time.monotonic() < until and not self.js(f"!!{what}"):
                    self.tab.pump(0.1)
                self.js(what + then)
            self.assertIn("150 MB", self.js("document.querySelector('.sheet .mouth').textContent"))
            self.js("document.querySelector('.mouth .main').click()")
            self.tab.pump(0.5)
            self.assertEqual(asked, ["get"])
            mouth.tell({"type": "mouth", "doing": {"kind": "mouth", "doing": "Downloading", "part": 0.4, "left": 9}, "problem": ""})
            self.tab.pump(0.4)
            asked.append("here")
            mouth.tell({"type": "mouth", "doing": None, "problem": ""})
            self.tab.pump(0.6)
            self.assertIsNone(self.js("document.querySelector('.mouth')"))
            self.js("document.querySelector('.talk-box [aria-label=Voice]').click()")
            self.tab.pump(0.3)
            self.assertIn("Read answers aloud", self.js("document.querySelector('.sheet').textContent"))
            self.js("[...document.querySelectorAll('.sheet button')].at(-1).click()")


    def test_new_toys_wear_a_tag_until_the_next_series(self):
        said = self.toy("""const { state } = await import('/js/state.js'), { isNew, groups, inGroup } = await import('/js/toy_shelf.js'), real = state.version, look = (v) => { state.version = v; const had = [Object.keys(TOYS).filter(isNew).sort(), groups().includes('New'), inGroup('New').length]; state.version = real; return had; };
            return { real, first: look('1.16.0'), later: look('1.16.7'), next: look('99.0.0'), ten: look('1.1.0'), since: Object.values(TOYS).map((t) => t.since).filter(Boolean), without: Object.keys(TOYS).filter((n) => !TOYS[n].since).length };""")
        self.assertEqual(said["real"], config.VERSION)
        self.assertEqual(said["first"], [["fractal", "hands", "match"], True, 3])
        self.assertEqual(said["later"], said["first"])
        self.assertEqual((said["next"][0], said["ten"]), ([], [[], False, 0]))
        self.assertTrue(all(re.fullmatch(r"\d+\.\d+", s) for s in said["since"]))
        self.assertEqual(said["without"], OLD_TOYS, "a new toy needs since: the series that it came with")

    def test_the_right_button_speeds_up(self):
        """Ten toys run faster while the right button is held, or a finger. The left button only clicks."""
        said = self.js("""(async () => { const { rushing } = await import('/js/toybox.js'), { TOYS } = await import('/js/toys.js');
            return [rushing(null), rushing({ down: true }), rushing({ right: true }), rushing({ down: true, touch: true }),
                ['pipes', 'flap', 'cars', 'guess', 'corner', 'spiro', 'opening', 'airport', 'pendulums', 'train'].filter((n) => !/hold the right button/i.test(TOYS[n].hint))]; })()""")
        self.assertEqual(said, [False, False, True, True, []])

    def test_the_buttons_of_the_mouse(self):
        said = self.js("""(async () => { const { listen } = await import('/js/toybox.js'), c = document.createElement('canvas'), log = []; document.body.append(c); c.setPointerCapture = () => {}; let mouse = null;
            listen(c, () => ({ x: 1, y: 2 }), (m) => { mouse = m; }, () => ({ poke: () => log.push('poke'), second: () => log.push('second') })); const say = (kind, button, buttons) => { const e = kind.startsWith('pointer') ? new PointerEvent(kind, { button, buttons, pointerId: 1, pointerType: 'mouse' }) : new MouseEvent(kind, { button, buttons }); c.dispatchEvent(e); log.push(mouse && `${mouse.down ? 'L' : '-'}${mouse.right ? 'R' : '-'}`); };
            say('pointerdown', 0, 1); say('mousedown', 0, 1); say('mousedown', 2, 3); say('mouseup', 2, 1); say('mouseup', 0, 0); say('mousedown', 2, 2); c.remove(); return log; })()""")
        self.assertEqual(said, [None, "poke", "L-", "second", "LR", "L-", "--", "second", "-R"])

    def test_performance_mode(self):
        self.js("[...document.querySelectorAll('.link')].find((l) => l.textContent === 'Toys').click()")
        self.tab.pump(1.5)
        button = "[...document.querySelectorAll('.toy-bar button')].find((b) => b.textContent.startsWith('Performance'))"
        on = self.js(f"{button}.getAttribute('aria-pressed')")
        self.assertRegex(self.js(f"{button}.textContent"), r"\d+ fps")
        self.js(f"{button}.click()")
        self.assertNotEqual(self.js(f"{button}.getAttribute('aria-pressed')"), on)
        waits = self.toy("const { power } = await import('/js/toybox.js'), all = () => [power.wait({ slow: true }, false), power.wait({}, false), power.wait({}, true)]; power.free = false; localStorage.setItem('toys-power', '1'); const fast = all(); localStorage.setItem('toys-power', '0'); const saving = all(); localStorage.removeItem('toys-power'); return [fast, saving];")
        self.assertEqual(waits, [[3, 3, 14], [30, 14, 30]])
        self.tab.pump(0.6)
        self.assertTrue(self.toy("const { power } = await import('/js/toybox.js'); return power.free && power.best;"))      # nothing else runs: full quality, also with the button off

    def test_a_game_goes_on_when_the_window_changes_its_size(self):
        """A toy that nobody touched fills the new size. One that somebody plays with is only drawn bigger or smaller, and the mouse still hits."""
        self.js("""import('/js/toys.js').then(({ TOYS }) => { const real = TOYS.dice.make; window.made = []; TOYS.dice.make = (w, tall) => { made.push([w, tall]); const t = real(w, tall), poke = t.poke; t.poke = (x, y) => { window.hit = [x, y]; poke.call(t, x, y); }; return t; }; })""")
        self.js("[...document.querySelectorAll('.link')].find((l) => l.textContent === 'Toys').click()")
        self.tab.pump(0.5)
        self.js("(() => { const s = document.querySelector('.toy-search'); s.value = 'dice'; s.dispatchEvent(new Event('input')); document.querySelector('.slot-row').click(); })()")
        size = lambda w, tall: (self.js(f"(() => {{ const c = document.querySelector('.toy-canvas'); c.style.flex = 'none'; c.style.border = '0'; c.style.width = '{w}px'; c.style.height = '{tall}px'; }})()"), self.tab.pump(0.4))
        press = lambda x, y: self.js(f"(() => {{ const c = document.querySelector('.toy-canvas'), b = c.getBoundingClientRect(); c.dispatchEvent(new MouseEvent('mousedown', {{ button: 0, buttons: 1, clientX: b.left + b.width * {x}, clientY: b.top + b.height * {y} }})); c.dispatchEvent(new MouseEvent('mouseup', {{ button: 0, clientX: 0, clientY: 0 }})); }})()")
        self.tab.pump(0.4)
        size(800, 400)
        size(600, 300)
        self.assertEqual(self.js("made.slice(-2)"), [[800, 400], [600, 300]])
        many = self.js("made.length")
        press(0.75, 0.5)
        self.assertEqual([round(v) for v in self.js("window.hit")], [150, 0])
        size(900, 450)
        press(0.75, 0.5)
        self.assertEqual((self.js("made.length"), [round(v) for v in self.js("window.hit")]), (many, [150, 0]))
        if os.environ.get("SHOT"):
            self.tab.screenshot(Path(os.environ["SHOT"]))
        size(900, 300)                                           # another shape: all of it stays in sight, in the middle
        press(0.5, 1)
        self.assertEqual((self.js("made.length"), [round(v) for v in self.js("window.hit")]), (many, [0, 150]))
        self.js("[...document.querySelectorAll('.toy-bar button')].find((b) => b.getAttribute('aria-label') === 'Start this toy again').click()")
        self.tab.pump(0.4)
        self.assertEqual(self.js("made.at(-1)"), [900, 300])

    # ------------------------------------------------------------ what runs, in every section
    def test_running_work_is_shown_beside_the_toys_and_told_when_ready(self):
        c = self.centre
        rows = "JSON.stringify([...document.querySelectorAll('.running-row')].map((r) => [r.querySelector('.clip').textContent, r.querySelector('.live-dot').classList.contains('live')]))"
        self.assertTrue(self.js("document.querySelector('.running').hidden"))
        self.js("[...document.querySelectorAll('.link')].find((l) => l.textContent === 'Toys').click()")
        c.easel.working, c.easel.status, c.easel.how = True, "Drawing, step 4 of 8", "stopped"
        c.easel.now, c.easel.meter = {"prompt": "A lighthouse in a storm", "count": 4, "number": 2}, {"phase": "drawing", "step": 4, "steps": 8}
        c.talk.queue = [{"key": "k1", "id": "a", "text": "What is the tallest tree?", "images": [], "files": []}]
        c.talk._show(changed=True)
        self.tab.pump(1.6)
        self.assertEqual(json.loads(self.js(rows)), [["A lighthouse in a storm", True], ["What is the tallest tree?", False]])
        self.assertEqual(self.js("document.querySelector('.running .slot-title').textContent"), "Running · 1 waiting")
        self.assertFalse(self.toy("const { power } = await import('/js/toybox.js'); return power.free;"))
        self.assertGreater(self.js("[...document.querySelectorAll('.toy-row > *')].filter((b) => b.getBoundingClientRect().bottom <= document.querySelector('.toy-row').getBoundingClientRect().bottom + 1).length"), 2, "there is room for the toys beside it")
        self.assertEqual(self.js("document.querySelector('.running-row .bar').style.getPropertyValue('--part')"), "0.375")      # one and a half of four
        if os.environ.get("SHOT"):
            self.tab.screenshot(Path(os.environ["SHOT"]))
        c.easel.working, c.easel.how, c.talk.queue = False, "ready", []
        c.easel._show(changed=True)
        self.tab.pump(1.6)
        self.assertIn("A lighthouse in a storm: ready", self.js("document.querySelector('#toasts').textContent"))
        self.js("[...document.querySelectorAll('#toasts button')].at(-1).click()")
        self.tab.pump(0.6)
        self.assertEqual(self.js("document.querySelector('.link[aria-current=page]').textContent"), "Image")
        self.assertTrue(self.js("document.querySelector('.running').hidden"))

    def test_the_note_goes_when_its_section_is_opened_by_hand(self):
        """FOUND: "needs you" lay over the buttons of the very job that was open by then."""
        c, go = self.centre, "[...document.querySelectorAll('.link')].find((l) => l.textContent === '%s').click()"
        self.js(go % "Toys")
        c.easel.working, c.easel.status, c.easel.how, c.easel.now = True, "Drawing", "stopped", {"prompt": "A lighthouse", "count": 1, "number": 1}
        c.easel._show(changed=True)
        self.tab.pump(1.6)
        c.easel.working, c.easel.how = False, "ready"
        c.easel._show(changed=True)
        self.tab.pump(1.6)
        self.js(go % "Chat")
        self.tab.pump(0.8)
        self.assertEqual(self.js("[...document.querySelectorAll('#toasts .toast')].filter((t) => t.textContent.includes('A lighthouse: ready')).length"), 1)   # another section: it stays
        self.js(go % "Image")
        self.tab.pump(1.2)
        self.assertEqual(self.js("[...document.querySelectorAll('#toasts .toast')].filter((t) => t.textContent.includes('A lighthouse: ready')).length"), 0)

    def test_only_work_that_came_to_an_end_is_told(self):
        c, look = self.centre, self.centre.running.view
        for how, told in (("stopped", []), ("failed", ["failed"]), ("ready", ["failed", "ready"])):
            c.workshop.working, c.workshop.now = True, {"name": "Some model"}
            self.assertEqual([r["title"] for r in look()["rows"]], ["Testing Some model"])
            c.workshop.working, c.workshop.how = False, how
            self.assertEqual([o["how"] for o in look()["over"]], told)
        c.private.working, c.private.entries = True, [{"who": "you", "text": "a secret"}]
        self.assertNotIn("secret", json.dumps(look()))
        c.private.working = False

    # ------------------------------------------------------------ a picture to change
    def test_another_picture_of_the_same_shape_takes_its_place(self):
        found = json.loads(self.js(STARTER + """(async () => { const one = plate('#c00'), two = plate('#00c'), look = () => [...node.querySelector('canvas').getContext('2d').getImageData(20, 20, 1, 1).data];
            await s.use(one); const first = look(); await s.use(two); return JSON.stringify([first, look()]); })(); })()"""))
        self.assertEqual(found, [[204, 0, 0, 255], [0, 0, 204, 255]])

    def test_what_the_model_sees_of_it(self):
        found = json.loads(self.js(STARTER + """(async () => { await s.use(plate('#0a0')); const board = node.querySelector('.mask'), r = board.getBoundingClientRect(), at = (kind, x, y) => board.dispatchEvent(new PointerEvent(kind, { clientX: r.x + r.width * x, clientY: r.y + r.height * y, pointerId: 1, bubbles: true }));
            board.setPointerCapture = () => {}; const nothing = Object.keys(s.seen([512, 512])); at('pointerdown', .5, .5); at('pointermove', .55, .5); at('pointerup', .55, .5);
            const seen = s.seen([512, 512]), image = new Image(); image.src = seen.marked; await image.decode(); const c = document.createElement('canvas'); c.width = c.height = 512; const pen = c.getContext('2d'); pen.drawImage(image, 0, 0);
            const row = [...Array(512).keys()].map((x) => [...pen.getImageData(x, 256, 1, 1).data].slice(0, 3)); return JSON.stringify([nothing, row[256], row[10], row.some(([r, g]) => r > 200 && g < 60)]); })(); })()"""))
        self.assertEqual(found[:2], [["photo"], [0, 170, 0]])    # what may change keeps its colour
        self.assertTrue(80 < found[2][0] < 160 and found[2][1] > found[2][0] + 50, found[2])      # the rest is paler, and still green
        self.assertTrue(found[3])                                # with a red line between


class Toys(Pen, unittest.TestCase):
    """The rules of the toys. MEASURED: each of these tests opened the whole app and painted thousands of pictures that nobody looked at, and that was a quarter of the work of all tests."""
    @classmethod
    def setUpClass(cls):
        cls.home = Waiting("js")
        cls.home.setUp()
        cls.addClassCleanup(cls.home.doCleanups)

    def setUp(self):
        try:
            self.home.js("localStorage.clear(); 1")
        except Froze:                                            # the test before this one hangs. FOUND: six others failed with it
            self.home.doCleanups()
            self.home.setUp()
        self.js = self.home.js
        self.home.tab.open(self.home.launched + "/js/toys.js")   # a page with nothing on it, and every file is read anew

    def test_the_number_of_toys_is_told_roughly(self):
        """It changes all the time, so the texts say "over 100", and that has to be true."""
        many = self.toy("return Object.keys(TOYS).length;")
        self.assertGreater(many, 100)
        home = Path(__file__).parents[1]
        for file in (home / "README.md", *(home / "cloud" / "www").glob("*.html"), home / "cloud" / "www" / "llms.txt"):
            self.assertEqual(re.findall(r"(?<!over )\b\d+ (?:toys|little things)", file.read_text("utf-8").lower()), [], file.name)

    def test_the_rules_of_chess(self):
        known = [("", 3, 8902), ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862), ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4, 43238), ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3, 62379)]
        found = self.toy("const c = await import('/js/chess.js'); return %s.map(([fen, deep]) => c.count(c.setUp(fen || undefined), deep));" % json.dumps(known))
        self.assertEqual(found, [n for *_, n in known])          # these numbers are known: en passant, castling and promotion are in them

    def test_chess_answers_a_move(self):
        said = self.toy("""const t = TOYS.chess.make(600, 600), S = 600 * 0.94 / 8, at = (c, r) => [(c - 3.5) * S, (r - 3.5) * S]; localStorage.setItem('toy-chess-level', '0'); frame(t);
            t.poke(...at(4, 6)); t.poke(...at(4, 4)); const first = t.now();
            for (let k = 0; k < 300 && t.now().moves.length < 2; k++) { frame(t); await rest(15); } const then = t.now(); t.poke(...at(4, 4)); t.poke(...at(4, 1)); return [first, then, t.now().moves.length];""")
        self.assertEqual((said[0]["moves"], said[0]["side"], said[0]["mine"]), (["e4"], -1, True))
        self.assertEqual((len(said[1]["moves"]), said[1]["side"], said[2]), (2, 1, 2))      # it answered, and a pawn does not jump over the board

    def test_pinball_and_the_run_need_only_the_mouse(self):
        said = self.toy("""const p = TOYS.pinball.make(900, 600), r = TOYS.run.make(900, 600), go = (t, n, mouse) => { let high = 0; for (let k = 0; k < n; k++) { t.frame(document.createElement('canvas').getContext('2d'), 1 / 60, { time: k * 16, shape: 0, mouse }); high = Math.max(high, t.now().y || 0); } return high; };
            p.poke(0, 0); go(p, 70, { x: 0, y: 0, down: true }); go(p, 400, null); const score = p.now().score;
            r.poke(0, 0); go(r, 40, { x: -200, y: 0, down: true }); const ran = r.now().x; const flat = go(r, 5, null); r.second(0, 0); const high = go(r, 14, { x: 0, y: 0, down: false, right: true });
            return [score, ran, high - flat, 'key' in p];""")
        self.assertGreater(said[0], 0)
        self.assertGreater(said[1], 5)
        self.assertGreater(said[2], 2)
        self.assertFalse(said[3])

    def test_the_red_car_drives_out_and_never_jumps(self):
        said = self.toy("""const t = TOYS.parking.make(900, 600); let far = 0, before = t.peek().cars[0].x, level = t.peek().level, was = null, out = 0;
            for (let k = 0; k < 60 * 120 && t.peek().level === level; k++) { frame(t); const now = t.peek(); if (now.level !== level) break; far = Math.max(far, Math.abs(now.cars[0].x - before)); before = now.cars[0].x; if (now.out) out++; }
            return [far, out, t.peek().level - level, before];""")
        self.assertLess(said[0], 0.4)               # parts of a field in one picture
        self.assertGreater(said[1], 40)
        self.assertEqual((said[2], said[3]), (1, 6))

    def test_only_games_played_by_hand_give_a_best_score(self):
        tools = """for (const k of Object.keys(localStorage)) if (k.startsWith('toy-')) localStorage.removeItem(k);
            const quick = new Proxy({}, { get: (o, n) => n in o ? o[n] : n === 'getTransform' ? () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }) : n === 'measureText' ? () => ({ width: 9 }) : /^create/.test(String(n)) ? () => ({ addColorStop() {} }) : () => {}, set: (o, n, v) => { o[n] = v; return true; } });
            const go = (t, n, mouse = null) => { for (let k = 0; k < n; k++) t.frame(quick, 1 / 60, { time: k * 16, shape: 0, mouse }); }, kept = () => Object.keys(localStorage).filter((k) => k.startsWith('toy-') && !k.includes('level')).sort();
            """
        alone = {}
        for name in ("pinball", "pegshooter", "run", "stack", "tetris", "sandtetris", "chain", "merge", "hole", "bricks", "swing", "space", "slice"):
            alone[name] = self.toy(tools + "go(TOYS.%s.make(500, 500), %d); return kept();" % (name, 600 if name == "hole" else 6000))
        self.assertEqual({name: kept for name, kept in alone.items() if kept}, {})      # nothing that plays by itself is ever kept
        said = self.toy(tools + """
            const s = TOYS.stack.make(500, 500); s.poke(0, 0); let before = 9; for (let k = 0; k < 900 && s.now().floors < 4; k++) { go(s, 1); const off = s.now().off; if (off !== null && before < 0 && off >= 0) s.poke(0, 0); before = off === null ? 9 : off; }
            const m = TOYS.merge.make(500, 500); m.poke(0, 0); for (let k = 0; k < 40; k++) { go(m, 25, { x: 0, y: 0 }); m.poke(0, 0); }
            const c = TOYS.chain.make(500, 500); for (let k = 0; k < 20 && !localStorage.getItem('toy-chain'); k++) { c.poke(0, 0); go(c, 200); }      // now and then nothing is there to be hit
            const v = TOYS.space.make(500, 500); v.poke(0, 0); go(v, 400, { x: 0, y: 200, down: true }); const own = v.now();
            const h = TOYS.hole.make(500, 500); h.poke(); for (let k = 0; k < 90 && (k < 8 || !localStorage.getItem('toy-hole')); k++) go(h, 60, { x: k % 2 ? 200 : -200, y: k % 3 ? 100 : -100 });      // the city is another one each time: until it swallowed something
            const mine = kept(), floors = [s.now().floors, Number(localStorage.getItem('toy-stack'))]; go(s, 60 * 20); const later = Number(localStorage.getItem('toy-stack'));
            const { scores, bestOf } = await import('/js/toybox.js'), { state } = await import('/js/state.js'); state.private = true; scores('stack').offer(999); state.private = false; const hidden = Number(localStorage.getItem('toy-stack')), text = bestOf('stack');
            const g = TOYS.tetris.make(300, 600); go(g, 60, { x: 0, y: 0 }); g.poke(0, 0); const begun = g.now()[0].y; go(g, 5, { x: 0, y: 0 });
            for (const k of Object.keys(localStorage)) if (k.startsWith('toy-')) localStorage.removeItem(k);
            return { mine, floors, later, hidden, text, own, begun };""")
        self.assertEqual(said["mine"], ["toy-chain", "toy-hole", "toy-merge", "toy-space", "toy-stack"])
        self.assertEqual(said["floors"], [4, 4])
        self.assertEqual((said["later"], said["hidden"]), (4, 4))                    # not when it goes on by itself, and not in private mode
        self.assertEqual(said["text"], "Your best: 4 floors")
        self.assertTrue(said["own"]["mine"])
        self.assertGreater(said["own"]["score"], 0)
        self.assertEqual(said["begun"], -2.2)                    # the first click begins a new game

    def test_a_game_stays_yours_until_you_lose(self):
        """The mouse may go away for a while: the computer takes over only after the game is lost."""
        said = self.toy(self.QUICK + """const out = {};
            for (const name of ["tetris", "sandtetris"]) {
              const t = TOYS[name].make(1400, 600), here = { x: 0, y: 0, down: false }; go(t, 30, here); t.poke(0, 0); go(t, 30, here); const before = t.mine(); go(t, 60 * 6); const later = t.mine();
              go(t, 40, { x: 9999, y: 0, down: false }); const far = t.now()[1]?.x, neighbours = t.mine(); const lost = 6 + until(t, () => { if (!t.mine().some(Boolean)) return true; t.second(0, 0); return false; }, 60 * 900); go(t, 60 * 3); out[name] = [before, later, neighbours, lost < 900, far > 4 || far === undefined, t.mine()];
            }
            const s = TOYS.stack.make(500, 500); s.poke(0, 0); go(s, 60 * 40); const waits = [s.now().mine, s.now().floors]; while (s.now().off !== null && Math.abs(s.now().off) < 2) go(s, 1); s.poke(0, 0); go(s, 60 * 4); out.stack = [...waits, s.now().mine];
            const m = TOYS.merge.make(500, 500); m.poke(0, 0); go(m, 60 * 40); out.merge = [m.now().mine]; for (let k = 0; k < 900 && m.now().mine; k++) { go(m, 22, { x: 0, y: 0, down: false }); if (m.now().mine) m.poke(0, 0); if (m.now().balls < 3 && k > 60) go(m, 5); } go(m, 60); out.merge.push(m.now().mine);
            const v = TOYS.space.make(500, 500); v.poke(0, 0); go(v, 60 * 10); out.space = [v.now().mine || v.now().over > 0, (until(v, () => !v.now().mine) < 239), v.now().mine];
            const h = TOYS.hole.make(500, 500); h.poke(); go(h, 60 * 12); out.hole = [h.now().mine, until(h, () => !h.now().mine) < 239];
            const b = TOYS.bricks.make(500, 500); go(b, 5); b.poke(); const at = b.now().bat; go(b, 60); out.bricks = [b.now().mine, b.now().bat === at, until(b, () => !b.now().mine) < 239];
            const c = TOYS.chain.make(500, 500); go(c, 60 * 2); c.poke(0, 0); for (let k = 0; k < 900 && c.now().hits; k++) go(c, 1); out.chain = [c.now().mine];
            const p = TOYS.parking.make(900, 600), q = p.peek(), car = q.cars[1], x = q.left + (car.wide ? car.x + car.long / 2 : car.line + 0.5) * q.U, y = q.top + (car.wide ? car.line + 0.5 : car.x + car.long / 2) * q.U; p.poke(x, y); go(p, 60 * 70); out.parking = [p.peek().moves, p.peek().out];
            return out;""")
        for name in ("tetris", "sandtetris"):
            self.assertEqual(said[name][:2], [[False, True, False]] * 2, name)
            self.assertEqual(said[name][2:5], [[False, True, False], True, True], name)
            self.assertEqual(said[name][5], [False] * 3, name)
        self.assertEqual(said["stack"], [True, 0, False])
        self.assertEqual(said["merge"], [True, False])
        self.assertEqual(said["space"], [True, True, False])
        self.assertEqual(said["hole"], [True, True])
        self.assertEqual(said["bricks"], [True, True, True])
        self.assertEqual(said["parking"], [0, 0])

    def test_the_pinball_table_is_fair(self):
        """A robot plays it: no ball gets stuck or leaves the table, and it can be lost, but not at once."""
        said = self.toy(self.QUICK + """let ends = 0, stuck = 0, out = 0, points = 0; for (let g = 0; g < 5; g++) { const t = TOYS.pinball.make(1200, 620); let still = 0, last = null, k = 0; for (; k < 60 * 240 && !t.now().over; k++) { go(t, 1); for (const [x, y] of t.now().at) if (!(x > 0 && x < 120 && y > 0)) out++; const b = t.now().at[0]; still = b && b[2] && last && Math.hypot(b[0] - last[0], b[1] - last[1]) < 0.1 ? still + 1 : 0; if (still > 600) stuck++; last = b; } if (t.now().over) ends++; if (k > 60 * 15) points += t.now().score; }
            return [ends, stuck, out, points > 5000];""")
        self.assertGreater(said[0], 1)
        self.assertEqual(said[1:], [0, 0, True])

    def test_the_rules_of_pool(self):
        said = self.toy("""const { judge } = await import('/js/pool_toy.js'), at = (more) => { const s = judge({ who: 0, kinds: ['full', 'half'], rest: 3, first: 1, potted: [], ...more }); return [s.foul ? 1 : 0, s.again, s.won, s.kinds[0], Boolean(s.rack)]; }, open = { kinds: [null, null], rest: 0 };
            return [at({}), at({ potted: [2] }), at({ potted: [9] }), at({ first: 9 }), at({ potted: [2], white: true }), at({ first: 0 }), at({ potted: [8] }), at({ rest: 0, first: 8, potted: [8] }), at({ rest: 0, first: 8, potted: [8], white: true }), at({ rest: 0, first: 9, potted: [8] }),
                at({ ...open, first: 9, potted: [9] }), at({ ...open, first: 8 }), at({ ...open, opening: true, first: 8, potted: [3] }), at({ ...open, opening: true, potted: [8] }), at({ ...open, who: 1, first: 9, potted: [9] })];""")
        self.assertEqual(said, [[0, False, -1, "full", False], [0, True, -1, "full", False], [0, False, -1, "full", False], [1, False, -1, "full", False], [1, False, -1, "full", False], [1, False, -1, "full", False], [0, False, 1, "full", False], [0, False, 0, "full", False], [1, False, 1, "full", False], [1, False, 1, "full", False],
                                [0, True, -1, "half", False], [1, False, -1, None, False], [0, True, -1, None, False], [0, True, -1, None, True], [0, True, -1, "full", False]])

    def test_pool_against_somebody(self):
        """Alone it clears the table. By hand it is played with aiming, pulling back and letting go, until somebody wins, and only that counts."""
        said = self.toy(self.QUICK + """localStorage.removeItem('toy-pool'); let t = TOYS.pool.make(900, 560); let few = 15; for (let k = 0; k < 60 * 240; k++) { go(t, 1); few = Math.min(few, t.now().balls.length); } const alone = [few, localStorage.getItem('toy-pool')];
            t.poke(0, 0); go(t, 5); const asked = [t.now().choosing, t.now().mine], sit = (k) => t.poke(t.now().seats[k], 0); sit(2); const owl = t.now().foe; go(t, 2);
            const [L, H, r] = t.now().size; t.poke(L / 2 - r * 4, -H / 2 - r * 1.6); const again = t.now().choosing; sit(0); const easy = t.now().foe; go(t, 5); let games = 0, won = 0, hands = 0, stuck = 0, fox = 0, taken = true, kept = 0;
            for (let k = 0; k < 400000 && games < 6; k++) { go(t, 1); const n = t.now(); if (n.over) { games++; if (n.won === 0) won++; else fox++; kept = Math.max(kept, n.wins); go(t, 60); sit(0); continue; } if (n.choosing) { t.poke(0, 9999); continue; } if (!n.yours) { if (++stuck > 60 * 60) break; continue; } stuck = 0;
                if (n.hand) { hands++; t.poke(-L * 0.2, 0); go(t, 2); continue; } const target = n.balls.find((b) => b[0] === n.good[0]), a = n.best ? n.best.a : Math.atan2(target[2] - n.at[1], target[1] - n.at[0]), c = Math.cos(a), s = Math.sin(a), p = [n.at[0] + c * 90, n.at[1] + s * 90], f = n.opening ? 1 : 0.42, end = [p[0] - c * L * 0.26 * f, p[1] - s * L * 0.26 * f];
                if (taken === true) { t.poke(...p); go(t, 3, { x: end[0], y: end[1], down: true }); t.second(0, 0); go(t, 30, { x: end[0], y: end[1], down: false }); taken = t.now().shots === n.shots ? 'back' : 'shot'; }
                t.poke(...p); go(t, 4, { x: end[0], y: end[1], down: true }); go(t, 2, { x: end[0], y: end[1], down: false }); go(t, 20); }
            return { asked, owl, again, easy, tally: t.now().tally[1], alone, games, won, fox, hands, stuck, taken, kept, best: Number(localStorage.getItem('toy-pool')) || 0 };""")
        self.assertEqual([said["alone"], said["games"], said["taken"]], [[0, None], 6, "back"], said)
        self.assertEqual([said["asked"], said["owl"], said["again"], said["easy"]], [[True, False], "Owl", True, "Hedgehog"], said)
        shots, falls, fouls = said["tally"]           # MEASURED: the easy one pots four of ten, and one in twenty is a foul
        self.assertTrue(falls > shots * 0.15 and fouls < shots * 0.25, said)
        self.assertGreater(said["won"], 0, said)      # a person who always aims well wins now and then
        self.assertEqual(said["best"], said["kept"], said)

    def test_a_right_click_shakes_the_water(self):
        said = self.toy(self.QUICK + """const t = TOYS.water.make(900, 600); go(t, 240); const calm = t.now(); t.second(0, 0); go(t, 30); const wild = t.now(); go(t, 60 * 5); return [calm, wild, t.now()];""")
        calm, wild, after = said
        self.assertGreater(wild["wild"], calm["wild"] * 1.8)
        self.assertGreater(wild["high"], calm["high"] * 1.15)
        self.assertEqual(after["shake"], 0)
        self.assertLess(after["wild"], wild["wild"] * 0.7)

    def test_slice_is_a_game_from_the_first_cut(self):
        said = self.toy(self.QUICK + """const out = {}, far = { x: -440, y: -290, down: false };
            /** Goes through a shape, or everything that it can reach in one picture. */
            const through = (t, s) => { go(t, 1, null); go(t, 1, { x: s.x - s.r * 2, y: s.y, down: false }); go(t, 1, { x: s.x + s.r * 2, y: s.y, down: false }); };
            const start = () => { const t = TOYS.slice.make(900, 600); for (let k = 0; k < 900 && !t.now().mine; k++) { go(t, 1, far); const s = t.now().shapes.find((q) => q.y < 200); if (s) through(t, s); } return t; };
            const idle = TOYS.slice.make(900, 600); go(idle, 60 * 60); out.alone = [idle.now().mine, idle.now().score, idle.now().shapes.some((s) => s.bomb), localStorage.getItem("toy-slice")];
            const a = start(); out.start = [a.now().mine, a.now().score > 0, a.now().lives];
            go(a, 60 * 3); out.gone = [a.now().mine, a.now().lives];                       // the mouse is away for three seconds
            const took = until(a, () => !a.now().mine); out.lost = [took < 60, a.now().lives, a.now().over > 0]; go(a, 60 * 5); out.after = [a.now().mine, a.now().over];
            // a careful player: every shape, no bomb
            let bombs = 0, bunch = 0, most = 0; for (let round = 0; round < 20 && !(bombs && bunch >= 4 && most > 12); round++) { const t = start(); for (let k = 0; k < 60 * 45 && t.now().mine; k++) { const all = t.now().shapes, bad = all.filter((s) => s.bomb), good = all.filter((s) => !s.bomb); bombs += bad.length ? 1 : 0; bunch = Math.max(bunch, good.length); const s = good.find((q) => q.y < 230 && !bad.some((b) => Math.abs(b.y - q.y) < b.r + 30 && Math.abs(b.x - q.x) < q.r * 2 + b.r + 60)); if (s) through(t, s); else go(t, 1, null); } most = Math.max(most, t.now().score); }
            out.play = [bombs > 0, bunch >= 4, most > 12, Number(localStorage.getItem("toy-slice")) >= most];
            // a bomb ends it
            let hit = null; for (let round = 0; round < 8 && !hit; round++) { const t = start(); for (let k = 0; k < 60 * 60 && t.now().mine; k++) { const all = t.now().shapes, bad = all.find((s) => s.bomb && s.y < 200); if (bad) { const before = t.now().lives; through(t, bad); hit = [t.now().lives - before, t.now().mine === before > 1, t.now().shapes.some((s) => s.bomb && s.x === bad.x)]; break; } const s = all.find((q) => !q.bomb && q.y < 230); if (s) through(t, s); else go(t, 1, null); } } out.bomb = hit;
            // a finger that is up between two swipes is no pause
            const f = start(); go(f, 2, { ...far, touch: true }); out.finger = [until(f, () => !f.now().mine) < 60]; localStorage.removeItem("toy-slice"); return out;""")
        self.assertEqual(said["alone"], [False, 0, False, None])
        self.assertEqual(said["start"], [True, True, 3])
        self.assertEqual(said["gone"], [True, 3])
        self.assertEqual(said["lost"], [True, 0, True])
        self.assertEqual(said["after"], [False, 0])
        self.assertEqual(said["play"], [True] * 4)
        self.assertEqual(said["bomb"], [-1, True, False])
        self.assertEqual(said["finger"], [True])

    def test_tetris_turns_with_a_click_and_drops_with_the_right_button(self):
        for name in ("tetris", "sandtetris"):
            said = self.toy("""const t = TOYS['%s'].make(300, 600), at = (x) => ({ x, y: 0, down: false }); const wait = () => { let k = 0; while ((!t.now()[0] || t.now()[0].fast || t.now()[0].y < 0) && k++ < 900) frame(t, at(0)); };
                t.poke(0, 0); let turned = 0; for (let n = 0; n < 6 && !turned; n++) { wait(); const a = t.now()[0].at; t.poke(0, 0); turned = t.now()[0].at - a; if (!turned) { t.second(0, 0); frame(t, at(0)); } }
                wait(); frame(t, at(-130)); const left = t.now()[0].x; frame(t, at(130)); const right = t.now()[0].x, before = t.now()[0].fast; t.second(0, 0); const drops = t.now()[0].fast; frame(t, at(0)); wait(); frame(t, at(0)); const x = t.now()[0].x; t.key('a', true); t.key('a', false); frame(t, at(0)); return [turned, left, right, before, drops, x - t.now()[0].x, t.key('ArrowLeft', true)];""" % name)
            self.assertNotEqual(said[0], 0, name)
            self.assertLess(said[1], 2, name)
            self.assertGreater(said[2], 5, name)
            self.assertEqual(said[3:], [False, True, 1, False], name)

    def test_the_rules_of_the_card_games(self):
        """Every hand of five cards there is gives the numbers that everybody knows, and no chip and no card gets lost in thousands of games."""
        said = self.toy("""const R = await import('/js/card_rules.js'), all = Array.from({ length: 52 }, (_, i) => ({ suit: i % 4, rank: 1 + Math.floor(i / 4) })), kinds = Array(9).fill(0);
            for (let a = 0; a < 48; a++) for (let b = a + 1; b < 49; b++) for (let c = b + 1; c < 50; c++) for (let d = c + 1; d < 51; d++) for (let e = d + 1; e < 52; e++) kinds[Math.floor(R.worth([all[a], all[b], all[c], all[d], all[e]]) / 759375)]++;
            return kinds;""")
        self.assertEqual(said, [1302540, 1098240, 123552, 54912, 10200, 5108, 3744, 624, 40])
        said = self.toy("""const R = await import('/js/card_rules.js'), C = (text) => text.split(' ').map((t) => ({ suit: 'shcd'.indexOf(t.at(-1)), rank: { A: 1, J: 11, Q: 12, K: 13 }[t.slice(0, -1)] || Number(t.slice(0, -1)) })), more = (a, b) => R.worth(C(a)) > R.worth(C(b));
            const seven = [more('As Ah 2c 3d 9s Jh Kd', 'Ks Kh 2c 3d 9s Jh Ad'), more('As 2h 3c 4d 5s Jh Kd', 'As Ah Ac 4d 9s Jh Kd'), more('2s 2h 2c 3d 3s Kh Kd', '2s 2h 2c 3d 3s Qh Qd'), R.worth(C('As Kh Qc Jd 10s 2h 3d')) === R.worth(C('Ah Kc Qd Js 10h 2h 3d')), more('2s 4s 6s 8s 10s Ah Ad', 'As Kh Qc Jd 10s Ah Ad')];
            const sums = ['As Kh', 'As As 9h', 'As 6h Kd', 'Ks Qs 2h', 'As As As As'].map((t) => { const v = R.total(C(t)); return [v.n, v.soft]; }), back = [['As Kh', '10s 9h'], ['As Kh', 'Ah Qd'], ['10s 9h 2d', 'Ah Qd'], ['Ks Qs 2h', '10s 6h 8d'], ['Ks 9s', '10s 9h'], ['Ks 8s', '10s 6h 8d']].map(([a, b]) => R.paid(C(a), C(b)));
            // three with different chips: the one with few chips can only win that much from each
            const side = new R.Poker([100, 300, 500]); side.start(); Object.assign(side.players[0], { cards: C('As Ah'), chips: 0, put: 100, bet: 0, out: false }); Object.assign(side.players[1], { cards: C('Ks Kh'), chips: 0, put: 300, bet: 0, out: false }); Object.assign(side.players[2], { cards: C('2s 7h'), chips: 0, put: 500, bet: 0, out: false }); side.board = C('3c 4d 9s Jh Qd'); side.end();
            let bad = 0, longest = 0, showdowns = 0; for (let g = 0; g < 1500; g++) { const n = 2 + g % 4, t = new R.Poker(Array.from({ length: n }, () => 20 + Math.floor(Math.random() * 60) * 10)), sum = () => t.players.reduce((s, p) => s + p.chips + p.put, 0), was = sum();
                for (let h = 0; h < 6 && t.players.filter((p) => p.chips > 0).length > 1; h++) { t.start(); let k = 0; while (!t.over && k++ < 400) { const p = t.players[t.turn], m = t.may(), r = Math.random(); if (p.out || p.chips <= 0) bad++; t.act(r < 0.15 ? 'fold' : r < 0.45 && m.to ? 'raise' : 'call', m.from + Math.random() * (m.to - m.from)); if (sum() !== was || t.players.some((q) => q.chips < 0)) bad++; } longest = Math.max(longest, k); if (t.shown) { showdowns++; if (t.board.length !== 5) bad++; } } }
            const wins = [0, 0, 0, 0]; let lost = 0, stuck = 0; for (let g = 0; g < 400; g++) { const t = new R.LastLeaf(4), start = t.turn; t.turn = g % 4; let k = 0; while (t.winner < 0 && k++ < 3000) { const p = t.choose(); if (p) { if (!t.lay(...p)) stuck++; } else if (t.drawn) t.pass(); else t.draw(); if (new Set([...t.stock, ...t.pile, ...t.hands.flat()]).size !== 108 || t.stock.length + t.pile.length + t.hands.flat().length !== 108) lost++; } if (t.winner < 0) stuck++; else wins[(t.winner - g % 4 + 4) % 4]++; }
            return { seven, sums, back, side: side.won, bad, longest, showdowns, lost, stuck, wins, aces: R.chance(C('As Ah'), [], 1, 4000), poor: R.chance(C('2s 7h'), [], 1, 4000) };""")
        self.assertEqual(said["seven"], [True] * 5)
        self.assertEqual(said["sums"], [[21, True], [21, True], [17, False], [22, False], [14, True]])
        self.assertEqual(said["back"], [2.5, 1, 0, 0, 1, 2])
        self.assertEqual(said["side"], [300, 400, 200])
        self.assertEqual([said["bad"], said["lost"], said["stuck"]], [0, 0, 0])
        self.assertTrue(said["showdowns"] > 300 and said["longest"] < 100, said)
        self.assertTrue(min(said["wins"]) > 50, said["wins"])
        self.assertTrue(0.82 < said["aces"] < 0.88 and 0.31 < said["poor"] < 0.39, said)             # known: 0.85 and 0.35

    def test_plus_cards_pile_up_in_last_leaf(self):
        said = self.toy("""const R = await import('/js/card_rules.js'), two = (leaf) => ({ leaf, n: R.TWO }), four = () => ({ leaf: -1, n: R.FOUR }), plain = (leaf, n = 5) => ({ leaf, n });
            const at = (hands) => { const t = new R.LastLeaf(4); t.hands = hands; t.pile = [plain(0)]; t.leaf = 0; t.turn = 0; return t; }, sizes = (t) => [t.turn, t.owed, ...t.hands.map((h) => h.length)], out = [];
            let a = two(0), b = two(1), c = four(), t = at([[a, plain(1)], [b, plain(0)], [c, plain(2)], [plain(3), plain(0)]]);
            t.lay(a); out.push(sizes(t)); out.push(t.fits(plain(0))); t.lay(b); out.push(sizes(t)); t.lay(c, 2); out.push(sizes(t));      // 2, then 4, then 8 for the last one, who cannot answer
            a = four(); t = at([[a, plain(1)], [two(0), plain(0)], [plain(1)], [plain(1)]]); t.lay(a, 0); out.push(sizes(t));                    // a +2 does not answer a +4
            a = two(0); t = at([[a, plain(1)], [two(1), plain(0)], [plain(1)], [plain(1)]]); t.lay(a); t.draw(); out.push(sizes(t)); return out;""")      # or simply take them
        self.assertEqual(said, [[1, 2, 1, 2, 2, 2], False, [2, 4, 1, 1, 2, 2], [0, 0, 1, 1, 1, 10], [2, 0, 1, 6, 1, 1], [2, 0, 1, 4, 1, 1]])

    def test_the_card_tables_with_the_mouse(self):
        said = self.toy("""for (const n of ['blackjack', 'poker', 'lastleaf']) localStorage.removeItem('toy-' + n); const out = {}, go = (t, n, mouse = null) => { for (let k = 0; k < n; k++) frame(t, mouse); }, key = (t, id) => { const b = t.now().buttons.find((x) => x[0] === id && x[3]); if (b) t.poke(b[1], b[2]); return Boolean(b); };
            let t = TOYS.blackjack.make(900, 560); go(t, 4000); out.alone = localStorage.getItem('toy-blackjack'); t.poke(0, 0); frame(t); out.sat = [t.now().chips, t.now().state]; let rounds = 0, wrong = 0, most = 500;
            for (let k = 0; k < 9000 && rounds < 40; k++) { frame(t); const n = t.now(); if (n.state === 'bet') { if (n.chips + n.on !== n.chips) wrong++; most = Math.max(most, n.chips); if (n.chips < 10) break; if (key(t, 'deal')) rounds++; } else if (n.state === 'play' && n.still) key(t, n.mine_n < 16 ? 'hit' : 'stand'); }
            out.jack = [rounds > 9, wrong]; frame(t); out.kept = [Number(localStorage.getItem('toy-blackjack')), most];
            let low = 0, proud = 0; for (let g = 0; g < 60 && low < 3; g++) { localStorage.removeItem('toy-blackjack'); t = TOYS.blackjack.make(900, 560); t.poke(0, 0); let dealt = 0, top = 500; for (let k = 0; k < 1500 && dealt < 4; k++) { frame(t); const n = t.now(); top = Math.max(top, n.chips + n.on); if (n.state === 'bet') { if (top > 500) break; if (/for you|You win/.test(n.words)) { low++; if (localStorage.getItem('toy-blackjack') !== null) proud++; break; } if (key(t, 'deal')) dealt++; } else if (n.state === 'play' && n.still) key(t, n.mine_n < 16 ? 'hit' : 'stand'); } }
            out.low = [low, proud];
            t = TOYS.poker.make(900, 560); go(t, 5000); out.alone2 = localStorage.getItem('toy-poker'); t.poke(0, 0); let mine = 0, peeked = 0, sums = new Set(); for (let k = 0; k < 30000 && mine < 30; k++) { frame(t); const n = t.now(); if (!n.words && !n.over && n.up.some(([who, up]) => who && up)) peeked++; if (n.over && n.words) sums.add(n.chips.reduce((a, b) => a + b, 0) % 1000); if (n.yours) { frame(t); if (key(t, 'call')) mine++; } else if (n.words) key(t, n.lost ? 'fresh' : 'next'); }
            out.poker = [mine, peeked, [...sums]];
            t = TOYS.lastleaf.make(900, 560); go(t, 3000); t.poke(0, 0); let laid = 0, games = 0, refused = 0; for (let k = 0; k < 60000 && games < 3; k++) { frame(t); const n = t.now(); if (n.ended) { games++; go(t, 60); t.poke(0, 0); continue; } if (!n.yours) continue; if (n.asks) { t.poke(...n.petals[2]); frame(t); if (t.now().leaf !== 2) refused++; continue; } const c = n.hand.find((x) => x.fits), no = n.hand.find((x) => !x.fits); if (no) { t.poke(no.x - 20, no.y); if (t.now().counts[0] !== n.counts[0]) refused += 10; } if (c) { t.poke(c.x - 24, c.y); laid++; } else t.poke(...n.stock); }
            out.leaf = [games, laid > 5, refused]; return out;""")
        self.assertEqual([said["alone"], said["alone2"]], [None, None])
        self.assertEqual(said["sat"], [500, "bet"])
        self.assertEqual(said["jack"], [True, 0])
        self.assertEqual(said["kept"][0], said["kept"][1] if said["kept"][1] > 500 else 0)
        self.assertEqual(said["low"], [3, 0], "a win that only makes good what was lost is no record")
        self.assertEqual(said["poker"], [30, 0, [0]])
        self.assertEqual(said["leaf"], [3, True, 0])

    def test_no_mahjong_board_ends_in_a_dead_end(self):
        """Whoever always takes the first pair gets stuck now and then. Mixing the rest must help every time, also when the last tiles lie on each other."""
        lost = self.toy("""let lost = 0; for (let g = 0; g < 100; g++) { const t = TOYS.mahjong.make(1000, 620); t.poke(0, 0); frame(t);
            const key = (id) => { const b = t.now().buttons.find((x) => x[0] === id && x[3]); if (b) t.poke(b[1], b[2]); return Boolean(b); }; if (t.now().left !== 144) { key('new'); frame(t); }
            for (let turns = 0; !t.now().done && turns < 400; turns++) { frame(t); const p = t.now().pairs[0]; if (p) { t.poke(...p[0]); t.poke(...p[1]); } else if (!key('mix')) break; } if (!t.now().done) lost++; } return lost;""")
        self.assertEqual(lost, 0)

    def test_curldle_takes_letters_only_after_a_click_on_the_word_field(self):
        said = self.toy("""const { marks } = await import('/js/puzzle_toys.js'), { FIVE } = await import('/js/five_words.js'), judged = [['aabbb', 'ccaad'], ['apple', 'apple'], ['speed', 'erase'], ['geese', 'eagle'], ['zzzzz', 'crane']].map((p) => marks(...p).join(''));
            const { toyRoom } = await import('/js/playground.js'), room = toyRoom(), main = document.querySelector('main') || document.body; localStorage.removeItem('toy-curldle'); room.style.cssText = 'position:fixed;inset:0;display:flex;flex-direction:column;z-index:99'; main.append(room);
            const search = room.side.querySelector('input'); search.value = 'curldle'; search.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); await rest(400);
            const press = (key) => room.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true })), title = () => room.querySelector('h1').textContent; const t = TOYS.curldle.make(800, 560); let out = { judged, words: [FIVE.length, FIVE.every((f) => /^[a-z]{5}$/.test(f)), new Set(FIVE).size], title: title() };
            // the toy on its own: letters count only when it asks for them, and the keys on the screen always work
            t.poke(0, 0); frame(t); out.asks = t.typing; t.poke(...t.now().field); out.after = t.typing; const word = t.now().word, tap = (key) => { const k = t.now().keys.find((n) => n[0] === key); t.poke(k[1], k[2]); }; tap('a'); out.off = t.typing; tap('backspace'); for (const l of word) t.type(l); t.type('enter'); for (let k = 0; k < 90; k++) frame(t); out.won = [t.now().state, t.now().streak, localStorage.getItem('toy-curldle')];
            for (let k = 0; k < 120; k++) frame(t); t.type('enter'); for (let n = 0; n < 7; n++) { let g; do g = FIVE[Math.floor(Math.random() * FIVE.length)]; while (g === t.now().word || t.now().rows.some((r) => r.text === g)); for (const l of g) t.type(l); t.type('enter'); for (let k = 0; k < 90; k++) frame(t); } out.lost = [t.now().state, t.now().streak];
            // in the real page: before the click F is fast forward, and afterwards it is a letter
            const quick = () => room.textContent.match(/(\\d)× speed/)?.[1] || '1', canvas = room.querySelector('canvas'), box = canvas.getBoundingClientRect(), click = (x, y) => { const at = { clientX: box.left + box.width / 2 + x, clientY: box.top + box.height / 2 + y, button: 0, buttons: 1, bubbles: true }; canvas.dispatchEvent(new MouseEvent('mousedown', at)); canvas.dispatchEvent(new MouseEvent('mouseup', { ...at, buttons: 0 })); };
            press('f'); out.before = quick(); for (let k = 0; k < 3; k++) press('f'); const same = TOYS.curldle.make(box.width, box.height); same.poke(0, 0); click(0, 0); await rest(60); click(...same.now().field); await rest(60); press('f'); out.typed = quick(); press('r'); await rest(60); out.still = title(); room.remove(); return out;""")
        self.assertEqual(said["judged"], ["11000", "22222", "10110", "11002", "00000"])
        self.assertEqual(said["words"][1:], [True, said["words"][0]])
        self.assertEqual([said["asks"], said["after"], said["off"]], [False, True, True])
        self.assertEqual([said["won"], said["lost"]], [["won", 1, "1"], ["lost", 0]])
        self.assertEqual([said["title"], said["before"], said["typed"], said["still"]], ["Curldle", "2", "1", "Curldle"])

    def test_every_mahjong_board_can_be_solved(self):
        said = self.toy("""const { faces, loose, LAYOUTS } = await import('/js/puzzle_toys.js'); let bad = 0, none = 0; const sizes = LAYOUTS.map((l) => l.spots.length);
            for (const l of LAYOUTS) for (let g = 0; g < 60; g++) { let tiles, order, tries = 0; do { tiles = l.spots.map((t) => ({ ...t })); order = faces(tiles, Array.from({ length: tiles.length / 2 }, (_, i) => i % 36)); } while (!order && ++tries < 50); if (!order) { none++; continue; } const count = {}; for (const t of tiles) count[t.kind] = (count[t.kind] || 0) + 1; if (Object.values(count).some((n) => n % 2)) bad++; for (const [a, b] of order) { if (a.kind !== b.kind || !loose(a, tiles) || !loose(b, tiles)) bad++; tiles = tiles.filter((t) => t !== a && t !== b); } if (tiles.length) bad++; }
            localStorage.removeItem('toy-mahjong'); const t = TOYS.mahjong.make(1000, 620); for (let k = 0; k < 6000; k++) frame(t); const alone = localStorage.getItem('toy-mahjong'); t.poke(0, 0); frame(t); const all = t.now().left; let mixes = 0, turns = 0;
            const key = (id) => { const b = t.now().buttons.find((x) => x[0] === id && x[3]); if (b) t.poke(b[1], b[2]); return Boolean(b); };
            { const [a, b] = t.now().pairs[0]; t.poke(...a); t.poke(...b); frame(t); } const less = t.now().left; key('back'); frame(t); const undone = t.now().left;
            while (!t.now().done && turns++ < 400) { for (let k = 0; k < 3; k++) frame(t); const p = t.now().pairs[0]; if (p) { t.poke(...p[0]); t.poke(...p[1]); } else { mixes++; if (!key('mix')) break; } }
            return { bad, none, sizes, alone, steps: [all - less, undone - all], done: t.now().done, kept: localStorage.getItem('toy-mahjong') };""")
        self.assertEqual([said["bad"], said["none"], said["sizes"]], [0, 0, [72, 144]])
        self.assertEqual([said["alone"], said["steps"], said["done"], said["kept"]], [None, [2, 0], True, "1"])

    def test_the_cupboard_with_the_mouse(self):
        said = self.toy("""localStorage.removeItem('toy-cupboard'); const t = TOYS.cupboard.make(900, 600); for (let k = 0; k < 6000; k++) frame(t); const alone = localStorage.getItem('toy-cupboard'); t.poke(0, 0); const out = [];
            for (let level = 1; level < 6; level++) { const n = t.now(); let wrong = 0; { const a = n.things.at(-1); t.poke(a.x, a.y); for (let k = 0; k < 30; k++) frame(t, { x: 0, y: a.y - 20, down: true }); frame(t, { x: 0, y: a.y - 20, down: false }); for (let k = 0; k < 60; k++) frame(t); wrong = t.now().things.filter((x) => x.home).length; }
              for (let tries = 0; tries < 80 && !t.now().done; tries++) { const open = t.now().things.filter((x) => !x.home), a = open.at(-1); t.poke(a.x, a.y); const h = t.now().things.at(-1), to = { x: h.tx + (a.x - h.x), y: h.ty + (a.y - h.base), down: true }; for (let k = 0; k < 40; k++) frame(t, to); frame(t, { ...to, down: false }); for (let k = 0; k < 6; k++) frame(t); }
              out.push([n.level, wrong, t.now().done, n.things.length]); for (let k = 0; k < 50; k++) frame(t); t.poke(0, 0); }
            const twins = [0, 0]; for (let k = 0; k < 40; k++) { const c = TOYS.cupboard.make(900, 600); c.poke(0, 0); const seen = new Set(); for (const x of c.now().things) { const key = x.name + x.scale; twins[seen.has(key) ? 1 : 0]++; seen.add(key); } }
            return { alone, out, twins: twins[1], kept: localStorage.getItem('toy-cupboard') };""")
        self.assertEqual(said["twins"], 0)
        self.assertEqual([o[:3] for o in said["out"]], [[n, 0, True] for n in range(1, 6)], said)
        self.assertEqual([said["alone"], said["kept"]], [None, "5"])

    def test_forest_match(self):
        """Every swap that counts makes a row of three, what falls down fills the board, and only a round played by hand counts."""
        said = self.toy("""localStorage.removeItem('toy-match'); const t = TOYS.match.make(700, 600), settle = () => { let k = 0; do frame(t); while (t.now().state !== 'idle' && k++ < 4000); return k; }; settle();
            for (let k = 0; k < 3000 && t.now().left > 0; k++) frame(t); const alone = [t.now().points, localStorage.getItem('toy-match')];
            t.poke(0, 0); settle(); const begun = [t.now().points, t.now().left], full = [], rows = (g) => { let n = 0; for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) { if (c < 6 && g[r][c] === g[r][c + 1] && g[r][c] === g[r][c + 2]) n++; if (r < 6 && g[r][c] === g[r + 1][c] && g[r][c] === g[r + 2][c]) n++; } return n; };
            let bad = null; for (let r = 0; r < 8 && !bad; r++) for (let c = 0; c < 7 && !bad; c++) { const g = t.now().kinds.map((x) => [...x]); if (g[r][c] === g[r][c + 1]) continue; [g[r][c], g[r][c + 1]] = [g[r][c + 1], g[r][c]]; if (!rows(g)) bad = [c, r]; }
            const before = JSON.stringify(t.now().kinds); t.poke(...t.now().spot(...bad)); t.poke(...t.now().spot(bad[0] + 1, bad[1])); settle(); const same = [JSON.stringify(t.now().kinds) === before, t.now().left];
            const [from, to] = t.now().next, a = t.now().spot(...from), b = t.now().spot(...to); t.poke(...a); frame(t, { x: a[0], y: a[1], down: true }); frame(t, { x: b[0], y: b[1], down: true }); settle(); const dragged = t.now().left;
            for (let k = 0; k < 40 && !t.now().over; k++) { const n = t.now(), was = n.points; t.poke(...n.spot(...n.next[0])); t.poke(...n.spot(...n.next[1])); settle(); const m = t.now(); full.push([m.points > was, m.kinds.flat().length, rows(m.kinds), m.over || m.chances > 0]); }
            const end = t.now(); return { alone, begun, same, dragged, full, over: end.over, points: end.points, kept: Number(localStorage.getItem('toy-match')) };""")
        self.assertGreater(said["alone"][0], 0)
        self.assertIsNone(said["alone"][1])
        self.assertEqual((said["begun"], said["same"], said["dragged"]), ([0, 30], [True, 30], 29))
        self.assertEqual({tuple(one) for one in said["full"]}, {(True, 64, 0, True)})
        self.assertEqual((said["over"], said["kept"]), (True, said["points"]))

    def test_scissors_paper_rock(self):
        said = self.toy("""localStorage.removeItem('toy-hands'); const t = TOYS.hands.make(900, 600), out = []; const settle = () => { let k = 0; do frame(t); while (t.now().state === 'count' && k++ < 500); return t.now(); };
            for (let k = 0; k < 600; k++) frame(t); const alone = localStorage.getItem('toy-hands');
            settle(); for (let k = 0; k < 150; k++) { t.poke(...t.now().button(k % 3)); const n = settle(); out.push([n.yours, n.theirs, n.won, n.row]); } return { alone, out, kept: Number(localStorage.getItem('toy-hands')) };""")
        beats, row, best = {(0, 1), (1, 2), (2, 0)}, 0, 0       # scissors cut paper, paper wraps rock, rock blunts scissors
        for yours, theirs, won, shown in said["out"]:
            self.assertEqual(won, 0 if yours == theirs else 1 if (yours, theirs) in beats else -1)
            row = row + 1 if won > 0 else 0 if won < 0 else row
            best = max(best, row)
            self.assertEqual(shown, row)
        self.assertEqual({one[1] for one in said["out"]}, {0, 1, 2})
        self.assertEqual((said["alone"], said["kept"]), (None, best))

    def test_the_fractal_never_ends(self):
        """The strip that it shows has no seam: below its last row comes the first one again. So the dive goes on for ever."""
        seams = self.toy("""const { SPOTS, strip } = await import('/js/fractal.js'), cols = 128, rows = 32; return SPOTS.map((_, place) => { const a = strip({ place, cols, rows, from: 0, to: 1, fine: 3 }), b = strip({ place, cols, rows, from: rows, to: rows + 1, fine: 3 }), others = [5, 8, 13, 19].map((r) => strip({ place, cols, rows, from: r, to: r + 1, fine: 3 })), off = (x, y) => x.reduce((s, v, k) => s + Math.abs(v - y[k]), 0) / x.length; return [off(a, b), Math.max(...others.map((c) => off(a, c)))]; });""")
        for same, other in seams:
            self.assertLess(same, 6, seams)
            self.assertLess(same, other / 3, seams)              # two other rows are not alike
        said = self.toy("""const c = document.createElement('canvas'), p = c.getContext('2d'), t = window.fractal = TOYS.fractal.make(500, 300); c.width = 500; c.height = 300; let hold = null;
            const go = async (n, mouse = null) => { for (let k = 0; k < n; k++) { p.setTransform(1, 0, 0, 1, 250, 150); t.frame(p, 1 / 60, { mouse, time: 0 }); if (k % 5 === 0) await rest(1); } return t.now(); };
            const begun = await go(5), ink = new Set(); const dots = p.getImageData(0, 0, 500, 300).data; for (let k = 0; k < dots.length; k += 404) ink.add(dots[k] >> 3 << 10 | dots[k + 1] >> 3 << 5 | dots[k + 2] >> 3);
            const alone = await go(120); t.poke(0, 0); const held = await go(120, { x: 100, y: 0, down: true }), back = await go(150, { x: 0, y: 0, down: false, right: true }); t.poke(0, 0); const other = await go(3); return { ink: ink.size, begun, alone, held, back, other };""")
        self.assertGreater(said["ink"], 100)
        alone, held = said["alone"]["deep"] - said["begun"]["deep"], said["held"]["deep"] - said["alone"]["deep"]
        self.assertGreater(alone, 0.3)
        self.assertGreater(held, alone * 2)                      # holding dives faster
        self.assertLess(said["back"]["deep"], said["held"]["deep"])
        self.assertEqual((said["held"]["place"] == said["begun"]["place"], said["other"]["place"] == said["begun"]["place"]), (True, False))      # a short click goes to another one

    def test_every_room_with_portals_can_be_solved(self):
        """By the way that it shows itself, whenever one clicks. And never by only waiting."""
        said = self.toy("""const { ROOMS, Room } = await import('/js/portal_rooms.js'), out = []; for (let n = 0; n < ROOMS.length; n++) { const lazy = new Room(n); lazy.run(25); let won = 0; const way = ROOMS[n].way;
            for (const late of [0, 0.4, 1.1, 1.9, 2.7]) { const t = new Room(n); t.run(late); for (let k = 0; k < way.length; k++) { if (k === 2) for (let f = 0; f < 600 && !(t.open && Math.hypot(t.cube.vx, t.cube.vy) < 0.3); f++) t.run(1 / 60); t.place(k % 2, t.spot(...way[k])); t.run(0.7); } for (let f = 0; f < 900 && !t.won; f++) t.run(1 / 60); if (t.won) won++; } out.push([ROOMS[n].name, lazy.won, won]); }
            const a = { x: 3, y: 8, nx: 0, ny: -1 }, b = { x: 15, y: 4, nx: -1, ny: 0 }, o = Room.through(a, b, 3.3, 8, 0, 10), home = Room.through(b, a, o.x, o.y, -o.vx, -o.vy); return { out, o, home };""")
        for name, lazy, won in said["out"]:
            self.assertEqual((lazy, won), (False, 5), name)
        self.assertEqual([round(said["o"][k], 6) for k in ("x", "y", "vx", "vy")], [15, 4.3, -10, 0])      # falls in, flies out, just as fast
        self.assertEqual([round(said["home"][k], 6) for k in ("x", "y", "vx", "vy")], [3.3, 8, 0, -10])

    def test_portals_with_the_mouse(self):
        said = self.toy(self.QUICK + """localStorage.removeItem('toy-portal'); const t = TOYS.portal.make(960, 560); go(t, 60 * 40); const alone = [t.now().number > 0, t.now().mine, localStorage.getItem('toy-portal')];
            t.poke(0, 0); go(t, 30); const begun = t.now(); t.poke(0, 0); const nothing = t.now().portals; const [a, b] = t.now().spots; t.poke(...a); const blue = t.now(); go(t, 20); t.poke(...b); const two = t.now().portals.filter(Boolean).length; let k = 0; for (; k < 2000 && !t.now().done; k++) go(t, 1); const won = t.now(); go(t, 150); const second = t.now();
            t.second(...second.spots[1]); const orange = t.now().portals.map(Boolean); t.poke(...second.spots[0]); t.poke(...second.spots[0]); return { alone, begun, nothing, blue, two, won, second, orange, last: t.now().portals.map(Boolean), kept: localStorage.getItem('toy-portal') };""")
        self.assertEqual(said["alone"], [True, False, None])     # it solves rooms by itself, and keeps nothing
        self.assertEqual((said["begun"]["mine"], said["begun"]["number"], said["nothing"]), (True, 0, [None, None]))
        self.assertEqual((said["blue"]["next"], said["two"], said["won"]["solved"], said["second"]["number"]), (1, 2, 1, 1))
        self.assertEqual((said["orange"], said["last"], said["kept"]), ([False, True], [True, True], "1"))

    def test_the_hedgehogs_sleep_on(self):
        """Every garden can be cleared without a guess, by hand too. A flag keeps a square shut, and a hedgehog that wakes up ends it."""
        said = self.toy("""const make = (w = 700, h = 480) => TOYS.hedgehogs.make(w, h), look = (t, s = 0.1) => { for (let k = 0; k < s * 60; k++) t.frame(pen, 1 / 60, { mouse: null }); };
            const t = make(); look(t); t.poke(0, 0); const a = t.now(), tap = (i, how = 'poke') => t[how](...t.now().middle(i)); look(t); tap(40); look(t);
            const sleeper = t.now().hogs[0]; tap(sleeper, 'second'); tap(sleeper); const kept = [t.now().woke, t.now().marks]; tap(sleeper, 'second'); let n = 0;
            while (!t.now().done && n++ < 400) { const next = t.now().sure(); if (!next) break; tap(next[0], next[1] ? 'second' : 'poke'); }
            const won = t.now(); look(t, 1); const best = localStorage.getItem('toy-hedgehogs'); t.poke(0, 0); look(t); tap(40); const u = t.now(); tap(u.hogs[0]); look(t, 1); const lost = t.now(); localStorage.removeItem('toy-hedgehogs');
            const alone = make(); look(alone, 40); const phone = make(360, 560); look(phone, 3); const tiny = make(200, 150); look(tiny, 3);
            return { mine: a.mine, kept, won: [won.done, won.woke, won.fair, won.open === won.cols * won.rows - won.count], best, lost: [lost.woke === u.hogs[0], lost.done], alone: [alone.now().mine, alone.now().open > 5], phone: [phone.now().cols < phone.now().rows, phone.now().open > 1], tiny: tiny.now().open > 0 };""")
        self.assertEqual(said, {"mine": True, "kept": [-1, 1], "won": [True, -1, True, True], "best": "1", "lost": [True, False], "alone": [False, True], "phone": [True, True], "tiny": True})

    def test_kept_dice_stand_on_the_shelf_from_low_to_high(self):
        said = self.toy("""const t = TOYS.dice.make(900, 600), settle = () => { for (let k = 0; k < 1500 && (t.now().state === 'roll' || !k); k++) frame(t); }, run = (n) => { for (let k = 0; k < n; k++) frame(t); };
            t.poke(0, 0); for (let n = 0; n < 3; n++) t.poke(-900 / 2 + 42 + 600 * 0.13 * 0.3 * 5, 300 - 39); settle(); const many = t.now().dice.length, seen = [];
            for (let k = 0; k < many - 1; k++) { t.poke(...t.now().dice[k].at); run(90); const s = t.now(); seen.push([s.shelf, s.dice.filter((d) => d.kept).sort((a, b) => a.at[0] - b.at[0]).map((d) => d.value), Math.min(...s.dice.filter((d) => d.kept).map((d) => d.at[1])), Math.max(...s.dice.filter((d) => !d.kept).map((d) => d.at[1]))]); }
            const before = t.now().shelf; t.poke(0, 290); settle(); const after = t.now(), one = after.dice.findIndex((d) => d.kept); t.poke(...after.dice[one].at); run(90); const back = t.now();
            const gaps = back.dice.filter((d) => !d.kept).map((d) => d.at); return { seen, before, after: after.shelf, back: [back.shelf.length, back.dice[one].kept, Math.hypot(gaps[0][0] - gaps[1][0], gaps[0][1] - gaps[1][1])] };""")
        for number, (shelf, shown, highest, lowest) in enumerate(said["seen"]):
            self.assertEqual((len(shelf), shelf, shown), (number + 1, sorted(shelf), shelf))
            self.assertGreater(highest, lowest + 10)             # below all that lie in the tray
        self.assertGreater(len(said["seen"]), 3)
        self.assertEqual(said["after"], said["before"])          # another throw leaves them alone
        self.assertEqual(said["back"][:2], [len(said["before"]) - 1, False])
        self.assertGreater(said["back"][2], 20)                  # not on top of another one

    def test_dice_lie_flat_and_a_kept_one_stays(self):
        said = self.toy("""const t = TOYS.dice.make(900, 600), all = []; const settle = () => { for (let k = 0; k < 1500 && (t.now().state === 'roll' || !k); k++) frame(t); return t.now(); }; t.poke(0, 0);
            for (let n = 0; n < 12; n++) { all.push(settle()); t.poke(0, 280); } const a = settle(), d = a.dice[0]; t.poke(...d.at); t.poke(0, 280); const b = settle(); return [all, d, b.dice[0]];""")
        values = set()
        for one in said[0]:
            self.assertEqual((one["state"], len(one["dice"])), ("rest", 5))
            self.assertEqual(one["total"], sum(d["value"] for d in one["dice"]))
            for d in one["dice"]:
                values.add(d["value"])
                self.assertGreater(d["flat"], 0.99)
                self.assertLess(abs(d["p"][2] - 1), 0.1)          # on the cloth, not on another die
        self.assertEqual(values, {1, 2, 3, 4, 5, 6})
        self.assertEqual((said[1]["value"], said[1]["p"]), (said[2]["value"], said[2]["p"]))

    def test_solitaire_wins_and_the_cards_fly(self):
        said = self.toy("""const t = TOYS.patience.make(900, 600), seen = []; let up = 0; for (let k = 0; k < 60 * 400; k++) { frame(t); const n = t.now(); if (seen[seen.length - 1] !== n.state) seen.push(n.state); up = Math.max(up, n.up); if (seen.length > 3) break; } return [seen, up];""")
        self.assertEqual(said, [["deal", "play", "fly", "deal"], 52])

    def test_solitaire_by_hand(self):
        """A robot clicks what the hint says until the game is won; then cards are pulled, a wrong place refuses them, and undo brings all back."""
        said = self.toy("""const same = (a, b) => JSON.stringify(a) === JSON.stringify(b), out = { won: 0, stuck: 0, moves: 0 }; localStorage.removeItem('toy-patience');
            const calm = (t) => { for (let k = 0; k < 400 && t.now().state === 'deal'; k++) frame(t); for (let k = 0; k < 30; k++) frame(t); };
            const count = (t) => t.now().cards.map((c) => c.slice(0, 3).join()).sort().join(' ');
            for (let n = 0; n < 6; n++) { const t = TOYS.patience.make(900, 600); frame(t); t.poke(0, 0); calm(t); let tries = 0;
                while (tries++ < 700) { const s = t.now(); if (s.state === 'fly' || s.ending) break; const m = s.help; if (!m) { out.stuck++; break; } const before = s.past; if (m.from === 'stock') t.poke(s.cards.length && t.now().spots[0][0], s.top); else t.move(m); for (let k = 0; k < 14; k++) frame(t); if (t.now().past !== before + 1 && !t.now().ending && t.now().state === 'play') { out.refused = [m, before, t.now().past]; break; } out.moves++; }
                for (let k = 0; k < 9000 && t.now().ending && t.now().state !== 'fly'; k++) frame(t); if (t.now().state === 'fly') { out.won++; out.up = t.now().up; out.row = t.now().row; } }
            out.best = localStorage.getItem('toy-patience'); return out;""")
        self.assertNotIn("refused", said, said)
        self.assertGreaterEqual(said["won"], 1, said)
        self.assertEqual((said["won"] + said["stuck"], said["up"], said["row"], said["best"]), (6, 52, 1, "1"), said)

    def test_solitaire_pulls_and_undoes(self):
        said = self.toy("""const t = TOYS.patience.make(900, 600), out = {}; t.poke(0, 0); for (let k = 0; k < 400 && t.now().state === 'deal'; k++) frame(t); for (let k = 0; k < 60; k++) frame(t);
            const all = () => t.now().cards.map((c) => c.map((v) => (typeof v === 'number' ? Math.round(v) : v)).join()).join(' '), first = all(), at = (c) => [c[3], c[4]], open = () => t.now().cards.filter((c) => c[2]);
            const pull = (a, b) => { const m = { x: a[0], y: a[1], down: true }; frame(t, m); t.poke(...a); for (let k = 1; k <= 8; k++) frame(t, { x: a[0] + (b[0] - a[0]) * k / 8, y: a[1] + (b[1] - a[1]) * k / 8, down: true }); frame(t, { x: b[0], y: b[1], down: false }); for (let k = 0; k < 60; k++) frame(t); };
            const press = (id) => { const b = t.now().buttons.find((k) => k[0] === id); t.poke(b[1], b[2]); for (let k = 0; k < 60; k++) frame(t); };
            pull(at(open()[0]), [at(open()[0])[0], 260]); out.nowhere = all() === first && t.now().past === 0;
            for (let n = 0; n < 40 && !out.pulled; n++) { const cards = open(), piles = cards.filter((c) => c[4] > t.now().top + 60); for (const c of cards) for (const d of piles) if (!out.pulled && c !== d && d[1] === c[1] + 1 && d[0] % 2 !== c[0] % 2 && Math.abs(c[3] - d[3]) > 20 && (c[4] > t.now().top + 60 || n && !cards.some((o) => o[4] < t.now().top + 60 && o[3] > c[3] && o[3] < c[3] + 45))) { const before = all(), past = t.now().past; pull(at(c), [d[3], d[4] + 30]); if (t.now().past === past + 1) { const now = t.now().cards.find((k) => k[0] === c[0] && k[1] === c[1]); out.pulled = Math.round(Math.abs(now[3] - d[3])); press('undo'); out.undone = all() === before; } } if (!out.pulled) t.poke(t.now().spots[0][0], t.now().top); for (let k = 0; k < 60; k++) frame(t); }
            while (t.now().past) press('undo'); out.start = all() === first; press('hint'); out.hint = Boolean(t.now().hint) || t.now().note.startsWith('No easy'); return out;""")
        self.assertEqual(said, {"nowhere": True, "pulled": 0, "undone": True, "start": True, "hint": True})

    def test_the_clicker(self):
        said = self.toy("""const C = await import('/js/clicker_toy.js'), { state } = await import('/js/state.js'), real = Date.now, out = {}; let now = real(); Date.now = () => now; localStorage.removeItem('toy-clicker-save'); localStorage.removeItem('toy-clicker');
            const live = (t, s) => { for (let k = 0; k < s * 60; k++) { now += 16.7; frame(t); } }, at = (t, id) => t.now().rows.find((r) => r[0] === id).slice(1, 3);
            try { let t = TOYS.clicker.make(900, 570); live(t, 20); out.alone = [t.now().mine, t.now().game.total > 400, localStorage.getItem('toy-clicker-save')];
                t.poke(...t.now().acorn); out.first = [t.now().mine, t.now().game.acorns]; for (let k = 0; k < 14; k++) t.poke(...t.now().acorn); t.poke(...at(t, 'squirrel')); out.bought = [t.now().game.own.squirrel, t.now().game.acorns, t.now().rate]; t.poke(...at(t, 'squirrel')); out.poor = t.now().game.own.squirrel;
                live(t, 10); out.earned = Math.round(t.now().game.acorns * 10) / 10; live(t, 9); t = TOYS.clicker.make(900, 570); out.kept = t.now().game.own.squirrel; const before = t.now().game.acorns; now += 3600e3; t = TOYS.clicker.make(900, 570); out.hour = Math.round(t.now().game.acorns - before); now += 90 * 3600e3; const b2 = t.now().game.acorns; t = TOYS.clicker.make(900, 570); out.cap = Math.round(t.now().game.acorns - b2); now -= 5000e3; frame(t); out.back = t.now().game.acorns >= b2;
                const rich = { ...C.fresh(), acorns: 3e7, total: 2.8e7, ever: 2.8e7, at: now }; rich.own.squirrel = 9; localStorage.setItem('toy-clicker-save', JSON.stringify(rich)); t = TOYS.clicker.make(900, 570); const r9 = t.now().rate; t.poke(...at(t, 'squirrel')); out.double = Math.round(t.now().rate / r9 * 100) / 100; frame(t); const plant = t.now().buttons[0]; t.poke(plant[1], plant[2]); out.asked = t.now().game.seeds; frame(t); t.poke(...t.now().buttons[0].slice(1)); out.forest = [t.now().game.seeds, t.now().game.acorns, t.now().game.ever > 2.7e7]; t.poke(...t.now().acorn); out.better = Math.round(t.now().game.acorns * 10) / 10;
                state.private = true; const kept = localStorage.getItem('toy-clicker-save'); live(t, 10); out.private = localStorage.getItem('toy-clicker-save') === kept; state.private = false;
                localStorage.setItem('toy-clicker-save', '{"acorns":"x"}'); out.broken = TOYS.clicker.make(900, 570).now().mine; out.words = [999, 1234.5, 1.5e6, 2e9].map((n) => C.many(n));
                let g = C.fresh(), s = 0; const when = {}; while (s < 6 * 3600 && !when.moon) { s++; const add = C.rate(g) + C.click(g) * 3; g.acorns += add; g.total += add; const ids = ['paw', ...Object.keys(C.HELPERS)], can = ids.filter((id) => C.cost(g, id) <= g.acorns).pop(); if (can) { g.acorns -= C.cost(g, can); if (can === 'paw') g.paw++; else { g.own[can]++; when[can] ||= Math.round(s / 60); } } } out.when = when;
            } finally { Date.now = real; state.private = false; localStorage.removeItem('toy-clicker-save'); localStorage.removeItem('toy-clicker'); } return out;""")
        when = said.pop("when")
        self.assertEqual(said, {"alone": [False, True, None], "first": [True, 1], "bought": [1, 0, 0.2], "poor": 1, "earned": 2, "kept": 1, "hour": 720, "cap": 5760, "back": True, "double": 2.22, "asked": 0, "forest": [3, 0, True], "better": 1.3, "private": True, "broken": False, "words": ["999", "1,234", "1.50 million", "2.00 billion"]})
        self.assertTrue(list(when) == sorted(when, key=when.get) and when["oak"] <= 12 and 20 <= when["moon"] <= 240, when)

    def test_golf_can_be_played_with_the_mouse_in_par(self):
        said = self.toy("""const F = await import("/js/field_toys.js"); const out = { fair: [], lowest: [] };
            for (const h of F.HOLES) { const map = F.ways(h); let best = 9; for (let round = 0; round < 20 && best > h.par; round++) { const b = new F.Ball(h); let n = 0; while (!b.home && n < 7) { let top = [99]; for (let k = 0; k < 130; k++) { const a = Math.random() * 6.283, v = 3 + Math.random() * 11, s = F.think(b, map, a, v); if (s < top[0]) top = [s, a, v]; } b.hit(Math.cos(top[1]) * top[2], Math.sin(top[1]) * top[2]); n++; for (let k = 0; k < 900 && !b.home; k++) { b.step(1 / 90); if (b.still) break; } } best = Math.min(best, b.home ? n : 9); } out.fair.push(best <= h.par); }
            const t = TOYS.golf.make(900, 560); let time = 0; const go = (n, mouse = null) => { for (let k = 0; k < n; k++) t.frame(pen, 1 / 60, { mouse, time: time += 16 }); };
            t.poke(0, 0); go(3); const [x, y] = t.now().ball, u = t.now().unit; t.poke(x, y); go(2, { x: x - u * 2, y, down: true }); go(1, { x: x - u * 2, y, down: false }); out.strokes = t.now().strokes; out.rolling = !t.now().still; go(400); out.moved = t.now().ball[0] > x + u * 4 || t.now().at > 0; return out;""")
        self.assertEqual([True] * 9, said["fair"]); self.assertEqual((1, True, True), (said["strokes"], said["rolling"], said["moved"]))

    def test_fewer_strokes_are_the_better_score_in_golf(self):
        self.assertEqual([True, 30, False, 30, True, 25], self.toy("""localStorage.removeItem("toy-golf"); const { scores } = await import("/js/toybox.js"), s = scores("golf"), out = []; for (const n of [30, 33, 25]) out.push(s.offer(n), s.best); localStorage.removeItem("toy-golf"); return out;"""))

    def test_the_guarded_nuts(self):
        said = self.toy("""const F = await import("/js/field_toys.js"), out = {}; const p = new F.Path(0); out.start = [p.coins, p.nuts]; out.onPath = p.build("nut", 1, 1); const g = p.build("nut", 5, 3); out.paid = p.coins; out.twice = p.build("nut", 5, 3); p.sell(g); out.sold = p.coins;
            const play = (many) => { const q = new F.Path(0); while (!q.over && q.wave < 60) { if (q.quiet) { let k = 0; while (q.guards.length < many && q.clever() && k++ < 40); q.call(); } q.step(1 / 30); } return q.held; }; out.lazy = play(2); out.keen = play(12);
            const t = TOYS.guard.make(900, 560); let time = 0; const go = (n, mouse = null) => { for (let k = 0; k < n; k++) t.frame(pen, 1 / 60, { mouse, time: time += 16 }); };
            t.poke(0, 0); go(2); let at; for (let x = 4; x < 12 && !at; x++) for (let y = 2; y < 7 && !at; y++) if (t.now().free(x, y)) at = [x, y]; t.poke(...t.now().spot(...at)); go(2); out.built = t.now().guards; const wave = t.now().buttons.find((b) => b[0] === "wave"); t.poke(wave[1], wave[2]); go(60); out.wave = t.now().wave; return out;""")
        self.assertEqual([150, 10], said["start"]); self.assertIsNone(said["onPath"]); self.assertIsNone(said["twice"]); self.assertEqual((100, 135), (said["paid"], said["sold"]))
        self.assertLess(said["lazy"], said["keen"]); self.assertGreater(said["lazy"], 0); self.assertEqual((1, 1), (said["built"], said["wave"]))

    def test_towers_of_the_slingshot_stand_and_every_level_can_be_won(self):
        said = self.toy("""const F = await import("/js/forest_toys.js"), out = { moved: 0, won: [] };
            for (const l of F.LEVELS) { const w = F.build(l), was = w.list.map((b) => [b.x, b.y]); for (let k = 0; k < 240; k++) F.fly(w); out.moved = w.list.length === was.length ? Math.max(out.moved, ...w.list.map((b, i) => Math.hypot(b.x - was[i][0], b.y - was[i][1]))) : 99;
                let won = false; for (let round = 0; round < 45 && !won; round++) { let q = F.build(l); for (let shot = 0; shot < l.many && !won; shot++) { let top = null, few = 99; for (let k = 0; k < 16; k++) { const a = 0.02 + Math.random() * 1.1, v = 12 + Math.random() * 3.5, twin = F.test(q, Math.cos(a) * v, Math.sin(a) * v, 4), n = twin.list.filter((b) => b.crow).length; if (n < few) { few = n; top = twin; } if (!n) break; } q = top; won = !few; } } out.won.push(won); } return out;""")
        self.assertLess(said["moved"], 0.2); self.assertEqual([True] * 8, said["won"])

    def test_the_slingshot_with_the_mouse(self):
        said = self.toy("""const t = TOYS.slingshot.make(1000, 560), out = {}; let time = 0; const go = (n, mouse = null) => { for (let k = 0; k < n; k++) t.frame(pen, 1 / 60, { mouse, time: time += 16 }); };
            t.poke(0, 0); go(3); const [x, y] = t.now().sling, u = t.now().unit; out.before = t.now().left; t.poke(x, y); go(2, { x: x - 1, y, down: true }); go(1, { x: x - 1, y, down: false }); out.tiny = t.now().left; t.poke(x, y); go(3, { x: x - u * 1.9, y, down: true }); go(1, { x: x - u * 1.9, y, down: false }); out.after = t.now().left; out.state = t.now().state; go(500); out.end = t.now().state; return out;""")
        self.assertEqual((3, 3, 2, "fly"), (said["before"], said["tiny"], said["after"], said["state"])); self.assertIn(said["end"], ("aim", "won"))

    def test_the_very_first_pull_counts(self):
        """Until somebody touches it, a game shows itself. The first press ends that, and is a pull already."""
        said = self.toy("""const t = TOYS.slingshot.make(1000, 560); let time = 0; const go = (n, mouse = null) => { for (let k = 0; k < n; k++) t.frame(pen, 1 / 60, { mouse, time: time += 16 }); };
            go(3); const [x, y] = t.now().sling, u = t.now().unit; t.poke(x, y); go(3, { x: x - u * 1.9, y, down: true }); go(1, { x: x - u * 1.9, y, down: false }); return [t.now().left, t.now().state];""")
        self.assertEqual([2, "fly"], said)

    def test_the_pins_have_an_answer_and_a_wrong_way(self):
        said = self.toy("""const F = await import("/js/forest_toys.js"), out = { right: F.PINS.map((l) => F.tryPins(l, l.answer)) }; out.wrong = F.PINS.slice(1).map((l) => l.pins.some((_, i) => F.tryPins(l, [i]) === "lost"));
            const t = TOYS.pins.make(900, 600); let time = 0; const go = (n) => { for (let k = 0; k < n; k++) t.frame(pen, 1 / 60, { mouse: null, time: time += 16 }); };
            t.poke(0, 0); go(5); for (const i of F.PINS[0].answer) { const [x, y] = t.now().pins[i]; t.poke(x, y); go(150); } out.state = t.now().state; out.streak = t.now().streak; localStorage.removeItem("toy-pins"); return out;""")
        self.assertEqual(["won"] * 7, said["right"]); self.assertEqual([True] * 6, said["wrong"]); self.assertEqual(("won", 1), (said["state"], said["streak"]))

    def test_curllion_judges_what_is_typed(self):
        said = self.toy("""const { QUESTIONS, judge, POINTS } = await import('/js/rare_answers.js'), q = (ask) => QUESTIONS.find((x) => x.ask === ask), say = (ask, text) => { const g = judge(q(ask), text); return g ? [g.name, POINTS[g.band]] : null; }, out = {};
            out.many = QUESTIONS.length; out.own = QUESTIONS.every((x) => x.all.every((band) => band.every((name) => judge(x, name)?.name === name)));
            out.judged = [say('A country in Europe', 'The Netherlands'), say('A country in Europe', 'holland'), say('A country in Europe', 'Lichtenstein'), say('A country in Europe', 'Japan'), say('A country in Africa', "Côte d'Ivoire".normalize('NFD').replace(/[\u0300-\u036f]/g, '')), say('A fruit', 'strawberries'), say('A fruit', 'aple'), say('A programming language', 'C'), say('A programming language', 'C++')];
            localStorage.removeItem('toy-curllion'); const t = TOYS.curllion.make(900, 600); for (let k = 0; k < 9000; k++) frame(t); out.alone = localStorage.getItem('toy-curllion'); t.poke(0, 0); frame(t); out.asks = t.typing; t.poke(...t.now().field); out.after = t.typing;
            const type = (text) => { for (const c of text) t.type(c); t.type('enter'); }; for (let i = 0; i < 7; i++) { if (i === 3) { for (let k = 0; k < 1600; k++) frame(t); } else type(t.now().list[i].all[3][0].replace(/[^a-z ]/g, '')); for (let k = 0; k < 70; k++) frame(t); out.last = t.now().sum; t.poke(0, 0); } frame(t); out.end = [t.now().state, t.now().points[3], localStorage.getItem('toy-curllion')]; localStorage.removeItem('toy-curllion'); return out;""")
        self.assertGreaterEqual(said["many"], 25); self.assertTrue(said["own"])
        self.assertEqual([["netherlands", 35], ["netherlands", 35], ["liechtenstein", 100], None, ["ivory coast", 70], ["strawberry", 10], None, ["c", 10], ["c++", 10]], said["judged"])
        self.assertEqual([None, False, True], [said["alone"], said["asks"], said["after"]]); self.assertEqual(["end", 0, "600"], said["end"])

    def test_shapes_fit_without_a_gap_however_they_are_pulled(self):
        said = self.toy("""const { KINDS, outline } = await import('/js/quiet_toys.js'), area = (r) => Math.abs(r.reduce((s, [x, y], i) => { const [a, b] = r[(i + 1) % r.length]; return s + x * b - a * y; }, 0) / 2), out = [];
            for (const kind of Object.keys(KINDS)) { const { corners, steps: [[ax, ay], [bx, by]] } = KINDS[kind], half = corners.length / 2; for (let g = 0; g < 20; g++) { const ring = outline(kind, Array.from({ length: half }, () => Array.from({ length: 4 }, () => [Math.random() * 0.2 - 0.1, Math.random() * 0.2 - 0.1]))); out.push(Math.abs(area(ring) - Math.abs(ax * by - ay * bx))); } }
            const t = TOYS.tiles.make(1000, 600); t.poke(0, 0); for (let k = 0; k < 5; k++) frame(t); const [x, y] = t.now().knob(0, 1), was = t.now().pulls[0][1][1]; t.poke(x, y); frame(t, { x, y, down: true }); frame(t, { x, y: y + 20, down: true }); const now = t.now().pulls[0][1][1]; frame(t, { x, y: y + 20, down: false }); return { worst: Math.max(...out), pulled: now - was > 0.05, free: !t.now().holding };""")
        self.assertLess(said["worst"], 0.004); self.assertEqual([True, True], [said["pulled"], said["free"]])

    def test_the_garden_grows_while_nobody_looks(self):
        said = self.toy("""const real = Date.now, out = {}; let now = real(); Date.now = () => now; try { localStorage.removeItem('toy-garden'); let t = TOYS.garden.make(1000, 620); for (let k = 0; k < 3000; k++) frame(t); out.alone = localStorage.getItem('toy-garden'); t.poke(0, 0); frame(t);
            t.poke(...t.now().pots[2]); frame(t); out.planted = t.now().garden.pots[2].kind; now += 3600e3; t = TOYS.garden.make(1000, 620); frame(t); out.dry = [Math.round(t.now().garden.pots[2].grown), t.now().garden.pots[2].wet]; t.poke(...t.now().pots[2]); frame(t); now += 3600e3; frame(t); out.ripe = Math.round(t.now().garden.pots[2].grown); t.poke(...t.now().pots[2]); frame(t); out.picked = [t.now().total, t.now().garden.pots[2], JSON.parse(localStorage.getItem('toy-garden')).picked.cress];
            out.seeds = t.now().buttons.length; for (let n = 0; n < 2; n++) { t.poke(...t.now().pots[0]); for (let q = 0; q < 2; q++) { now += 3600e3; frame(t); t.poke(...t.now().pots[0]); } } frame(t); out.more = [t.now().total, t.now().buttons.length]; } finally { Date.now = real; localStorage.removeItem('toy-garden'); } return out;""")
        self.assertEqual([None, "cress", [120, 0], 180], [said["alone"], said["planted"], said["dry"], said["ripe"]]); self.assertEqual([1, None, 1], said["picked"]); self.assertEqual([3, [3, 4]], [said["seeds"], said["more"]])

    def test_the_little_acorn_lives_on_and_never_dies(self):
        said = self.toy("""const { lives, stage } = await import('/js/home_toys.js'), real = Date.now, out = {}; let now = real(); Date.now = () => now; const go = (t, n) => { for (let k = 0; k < n; k++) frame(t); }, key = (t, id) => { const b = t.now().buttons.find((x) => x[0] === id && x[3]); if (b) t.poke(b[1], b[2]); return Boolean(b); };
            try { localStorage.removeItem('toy-pet'); let t = TOYS.pet.make(1000, 620); go(t, 2000); out.alone = localStorage.getItem('toy-pet'); t.poke(0, 0); go(t, 200); out.young = [t.now().stage, t.now().hatch]; const food = t.now().pet.food; out.fed = key(t, 'feed'); go(t, 500); out.more = t.now().pet.food > food + 15; const clean = t.now().pet.clean; key(t, 'wash'); go(t, 220); out.washed = t.now().pet.clean > clean;
            now += 4 * 3600e3; t = TOYS.pet.make(1000, 620); go(t, 3); out.later = t.now().stage; now += 400 * 86400e3; go(t, 3); const p = t.now().pet; out.long = [p.food, p.fun, p.clean].map(Math.round); if (!p.asleep) { go(t, 3); key(t, 'sleep'); } out.asleep = t.now().pet.asleep; now += 9 * 3600e3; go(t, 3); out.rested = t.now().pet.rest > 60 || !t.now().pet.asleep; } finally { Date.now = real; localStorage.removeItem('toy-pet'); } return out;""")
        self.assertEqual([None, [0, 1], True, True, True, 1], [said["alone"], said["young"], said["fed"], said["more"], said["washed"], said["later"]]); self.assertEqual([4, 4, 4], said["long"]); self.assertEqual([True, True], [said["asleep"], said["rested"]])


if __name__ == "__main__":
    unittest.main()
