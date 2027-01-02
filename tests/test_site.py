"""The website (cloud/www): it opens without a mistake, fits every window, says what is true, and loads nothing from others."""
import sys
import subprocess
import functools
import http.server
import json
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness.pages import PageResult, _Browser, _Tab
from tools import cloud


class Files(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def do_GET(self):
        self.server.asked.append(self.path)
        super().do_GET()

    def log_message(self, *a):
        pass


class Website(unittest.TestCase):
    def test_the_file_in_the_race_is_a_program_that_runs(self):
        text = (config.PROJECT_DIR / "cloud" / "www" / "js" / "sample.js").read_text("utf-8").split("String.raw`")[1].rsplit("`;", 1)[0]
        with tempfile.TemporaryDirectory() as box:
            for _ in range(2):                                   # the second time it finds its own file
                done = subprocess.run([sys.executable, "-I", "-c", text], cwd=box, capture_output=True, text=True, timeout=30)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertIn("4 days in a row", done.stdout)

    @classmethod
    def setUpClass(cls):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(box.cleanup)
        cls.site = cloud.build_site(Path(box.name) / "www")

    def test_every_address_leads_somewhere(self):
        for name in ("index.html", "ai.html", "privacy.html", "404.html"):
            page = (self.site / name).read_text("utf-8")
            ids = set(re.findall(r'\bid="([^"]+)"', page))
            for link in re.findall(r'(?:href|src)="([^"]+)"', page):
                if link.startswith("#"):
                    self.assertIn(link[1:], ids, name)
                elif link.startswith("/"):
                    self.assertTrue(link in ("/", "/download") or (self.site / link[1:]).is_file() or (self.site / f"{link[1:]}.html").is_file(), f"{name}: {link}")
                else:
                    self.assertTrue(link.startswith(("https://github.com/curlicue-dev/", "https://curlicue.dev/")) or link in ("https://buymeacoffee.com/curlicue", "https://escholarship.org/uc/item/32d6m0d1", "https://www.rystadenergy.com/news/data-center-water-consumption-could-triple-by-2030", "https://sphereprototype.conted.ox.ac.uk/standards/watersupply/accessAndWaterQuantity.html"), f"{name}: {link}")
            for tag in re.findall(r"<(?:script|link|img)[^>]*>", page):
                self.assertTrue("https://" not in tag or 'rel="canonical"' in tag, "nothing is loaded from somebody else")

    def test_the_numbers_are_those_of_the_readme(self):
        toys = re.search(r"(\d+) little things to play with", (config.PROJECT_DIR / "README.md").read_text("utf-8"))[1]
        page = (self.site / "index.html").read_text("utf-8")
        self.assertEqual(set(re.findall(r"(\d+) toys", page)), {toys})
        for name in ("ai.html", "llms.txt"):
            self.assertEqual(set(re.findall(r"(\d+) toys", (self.site / name).read_text("utf-8"))), {toys}, name)

    def test_what_machines_read(self):
        """The overview for AI assistants, the data in the page and the list of pages: every address leads somewhere, and the facts are those of the README."""
        readme, facts, plain, page = ((cloud.HOME / f).read_text("utf-8") for f in ("README.md", "cloud/www/ai.html", "cloud/www/llms.txt", "cloud/www/index.html"))
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[1])
        self.assertEqual((data["name"], data["offers"]["price"]), ("Curlicue", "0"))
        for link in re.findall(r"\]\((\S+?)\)", plain) + re.findall(r"<loc>(.*?)</loc>", (self.site / "sitemap.xml").read_text("utf-8")) + [v for v in data.values() if isinstance(v, str) and v.startswith("https://curlicue.dev")]:
            if link.startswith("https://curlicue.dev/"):
                at = link.removeprefix("https://curlicue.dev/").partition("#")[0]
                self.assertTrue(at in ("", "download") or (self.site / at).is_file() or (self.site / f"{at}.html").is_file(), link)
            elif link.startswith("https://raw."):
                self.assertTrue((cloud.HOME / link.partition("/stable/")[2]).is_file(), link)
            else:
                self.assertTrue(link.startswith("https://github.com/curlicue-dev/curlicue"), link)
        self.assertTrue(plain.startswith("# Curlicue\n\n> "))
        self.assertRegex(readme, r"8\.3 \| 22\.5 \| \*\*2\.7 times")
        self.assertIn("8.3 to 22.5 tokens a second", facts)

    def test_the_water_is_the_same_everywhere(self):
        """The figures of Rystad Energy stand in the graph, in its description and in the README."""
        graph, page, readme = ((cloud.HOME / f).read_text("utf-8") for f in ("cloud/www/js/thirst.js", "cloud/www/index.html", "README.md"))
        self.assertIn("LOW = 222, NEXT = 2030, HIGH = 644", graph)
        self.assertIn("222 in 2025, and up to 644 in 2030", page)
        for text in (page, readme):                          # the world in 2025, as Rystad Energy estimates it
            self.assertIn("222 billion litres", text)
            self.assertIn("rystadenergy.com", text)
            self.assertIn(f"{222e9 // (3 * 365) // 1e7 * 10:.0f} million people", text)
        self.assertIn("PEOPLE = 200,", (cloud.HOME / "cloud/www/js/site.js").read_text("utf-8"))
        self.assertRegex(readme, r"222 billion litres of water in 2025, .* 644 billion in 2030")

    def test_the_totals_as_a_table(self):
        rows = [{"day": "2027-01-02", "what": "page home", "n": 12}, {"day": "2027-01-01", "what": "page home", "n": 5}, {"day": "2027-01-02", "what": "phone used", "n": 2}]
        lines = cloud.table(rows, [("v1.33.0", 7, 3)]).splitlines()
        self.assertEqual([line.split() for line in lines[1:4]], [["2027-01-02", "12", "2"], ["2027-01-01", "5", "0"], ["Together", "17", "2"]])
        self.assertEqual((lines[-1].split(), cloud.table([])), (["v1.33.0", "7", "3"], "Nothing is counted yet."))

    def test_counting_says_what_it_does(self):
        """A counter that the privacy page does not mention would be a lie."""
        page = (config.PROJECT_DIR / "cloud" / "www" / "privacy.html").read_text("utf-8")
        self.assertIn("We count how often each page is opened", page)
        self.assertIn("how many phones are linked and used each day", page)
        self.assertIn("press Send", page)
        self.assertIn("We keep it for 90 days", page)
        self.assertIn("KEPT = 90", (config.PROJECT_DIR / "cloud" / "reports.js").read_text("utf-8"))
        code = (config.PROJECT_DIR / "cloud" / "count.js").read_text("utf-8")
        self.assertNotRegex(code, r"(?i)cf-connecting-ip|cookie\b|request\.cf|referer")

    def test_the_site_is_closed_until_it_is_opened(self):
        """The word is nowhere in the code, and without one nobody gets in."""
        worker, settings = ((config.PROJECT_DIR / "cloud" / name).read_text("utf-8") for name in ("site-worker.js", "site.wrangler.jsonc"))
        self.assertNotRegex(worker + settings, r'PASSWORD"?\s*[:=]\s*["\']')
        self.assertIn('"run_worker_first": true', settings)
        self.assertEqual("noindex" in (self.site / "_headers").read_text("utf-8"), '"DOOR": "open"' not in settings, "search engines may come in when everybody may")


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class OnAScreen(unittest.TestCase):
    def grows(self, js, wait):
        """The people and the water grow by themselves, and nothing holds the page."""
        self.tab.open(js("location.origin") + "/index.html?detail=techy")
        wait("document.querySelector('#crowd')?.children.length === 200")
        js("document.documentElement.style.scrollBehavior = 'auto'")
        up = "document.querySelectorAll('#crowd .up').length"
        self.assertEqual(js(up), 0, "nobody is there to see it yet")
        # FOUND: a look every 0.1 s missed all of it on a busy computer, so the page writes down what it shows in every frame
        js(f"window.counts = []; (function note() {{ const n = {up}; if (counts.at(-1) !== n) counts.push(n); if (n < 200) requestAnimationFrame(note); }})()")
        js("document.querySelector('#drink').scrollIntoView({ block: 'center' })")
        where = js("scrollY")
        wait(f"{up} === 200 && document.querySelector('#many').textContent === '200 million people'", 20)
        counts = js("window.counts")
        self.assertEqual(sorted(counts), counts)
        self.assertTrue([n for n in counts if 5 < n < 190], f"they come one after the other: {counts}")
        self.assertEqual(js("scrollY"), where)
        for name in ("#drink", "#rise"):
            self.assertLess(js(f"document.querySelector('{name}').parentElement.offsetHeight - document.querySelector('{name}').offsetHeight"), 2, name)
        js("document.querySelector('#toys').scrollIntoView()")      # the page was opened anew, and the toys come only now
        wait("document.querySelectorAll('#toytabs button').length === 6")

    def walk(self, size, detail="techy"):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        site = cloud.build_site(Path(box.name) / "www")
        for name, file in (("worker.js", "site-worker.js"), ("count.js", "count.js"), ("reports.js", "reports.js")):
            (site / name).write_text((config.PROJECT_DIR / "cloud" / file).read_text("utf-8"), "utf-8")
        house = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Files, directory=site))
        house.asked, house.handle_error = [], lambda *a: None
        threading.Thread(target=house.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(house.server_close)
        self.addCleanup(house.shutdown)

        class Site:
            origin = f"http://127.0.0.1:{house.server_port}"
        result = PageResult()
        browser = _Browser(Site.origin, size)
        self.addCleanup(browser.close)
        tab = _Tab(browser, result, Site)
        self.house, self.result = house, result
        self.tab, js = tab, lambda code: tab.evaluate(code, 20)

        def wait(code, seconds=10):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not js(code):
                tab.pump(0.1)
            if not js(code):                                     # say whether the browser was drawing at all
                frames = js("new Promise((ok) => { let n = 0; const count = () => { n++; requestAnimationFrame(count); }; requestAnimationFrame(count); setTimeout(() => ok([n, document.visibilityState, scrollY]), 1000); })")
                self.fail(f"{code}: not so after {seconds} s; frames in a second, visible, scrolled: {frames}; the race: {js('[...document.querySelectorAll(".lane header p")].map((n) => n.textContent)')}; {[str(e) for e in result.errors]}")
        if size[0] < 500:                                        # a window cannot be so narrow, so the browser plays a phone
            tab.call("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=1, mobile=True)
            tab.call("Emulation.setTouchEmulationEnabled", enabled=True)
            tab.call("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 (iPhone; CPU iPhone OS 19_0 like Mac OS X)")
        # what the squirrel's throw is told, picture by picture
        tab.call("Page.addScriptToEvaluateOnNewDocument", source="""window.speakers = []; window.AudioContext = class extends AudioContext { constructor(...a) { super(...a); window.speakers.push(this); } }; { const P = WebGL2RenderingContext.prototype, find = P.getUniformLocation, tell = P.uniform1f; let toss; window.tosses = [];
            P.getUniformLocation = function (p, name) { const at = find.call(this, p, name); if (name === "uToss") toss = at; return at; }; P.uniform1f = function (at, v) { if (at && at === toss) window.tosses.push(v); return tell.call(this, at, v); }; }""")
        tab.open(f"{Site.origin}/index.html" + (f"?detail={detail}" if detail else ""))
        wait("document.querySelector('#storm')?.children.length > 20")
        js("document.documentElement.style.scrollBehavior = 'auto'")
        self.assertNotIn("/js/toys.js", house.asked, "the toys come only when somebody comes near them")
        for part in range(js("document.querySelectorAll('main > section').length")):
            js(f"document.querySelectorAll('main > section')[{part}].scrollIntoView()")
            tab.pump(0.35)
            self.assertEqual(js("[document.documentElement.scrollWidth, document.scrollingElement.scrollLeft]"), [js("document.documentElement.clientWidth"), 0], part)
        wait("document.querySelectorAll('#toytabs button').length === 6")
        self.assertEqual([str(e) for e in result.errors], [])
        return js, wait

    def choose(self, js, wait, level):
        """Moves the slider at the bottom, as the arrow keys do."""
        js(f"(() => {{ const s = document.querySelector('#level'); s.value = {level}; s.dispatchEvent(new Event('input')); }})()")
        wait(f"document.documentElement.dataset.level === '{level}'")
        self.tab.pump(0.6)

    def levels(self, size):
        js, wait = self.walk(size, "")
        shown = lambda: js("[...document.querySelectorAll('main > section')].filter((s) => s.getClientRects().length).map((s) => s.id || s.className)")
        read = lambda: js("document.querySelector('main').innerText.replace(/\\s+/g, ' ')")
        self.assertEqual(js("document.documentElement.dataset.level"), "1", "nobody is met with technical words")
        self.assertTrue(js("document.querySelector('#levels').classList.contains('choose')"), "it asks for a choice")
        texts, parts = {}, {}
        for level in (1, 2, 3):
            self.choose(js, wait, level)
            texts[level], parts[level] = read(), shown()
            self.assertEqual(js("document.querySelector('#level').getAttribute('aria-valuetext')"), ["Keep it simple", "I'm a bit techy", "All the detail"][level - 1])
            self.assertEqual(js("[...document.querySelectorAll('main > section')].filter((s) => s.getClientRects().length && !s.querySelector('h1, h2')?.closest('body')).length"), 0)
            self.assertEqual(js("[...document.querySelectorAll('main h1, main h2')].filter((n) => n.getClientRects().length).length"), len(parts[level]), "each part has one title")
            for number in range(js("document.querySelectorAll('main > section').length")):
                js(f"document.querySelectorAll('main > section')[{number}].scrollIntoView()")
                self.tab.pump(0.15)
                self.assertEqual(js("document.documentElement.scrollWidth"), js("document.documentElement.clientWidth"), (level, number))
        # the simple one has no word that somebody would have to look up
        hard = r"\b(tokens?|GPU|VRAM|llama|GGUF|quant\w*|context|model|models|benchmark\w*|AES|server|MCP|backend\w*|settings?|graphics card|data centre'?s? on|\d+B|PDFs?|agent|sandbox|flags?|open source|repository|sync)\b"
        self.assertEqual(re.findall(hard, texts[1], re.I), [])
        self.assertTrue(all(word in texts[3] for word in ("llama.cpp", "AppContainer", "AES-256-GCM", "GGUF", "NOTICE")))
        self.assertNotIn("AppContainer", texts[2])
        self.assertEqual(("ask" in parts[1], "easy" in parts[1], "hood" in parts[2], "hood" in parts[3]), (True, False, False, True))
        # whoever changes it in the middle of the page goes on reading the same part
        for before, after in ((3, 1), (1, 2), (2, 3), (3, 2)):
            self.choose(js, wait, before)
            js("document.querySelector('#toys').scrollIntoView({ block: 'center' })")
            self.tab.pump(0.3)
            self.choose(js, wait, after)
            self.assertTrue(js("(() => { const b = document.querySelector('#toys').getBoundingClientRect(); return b.top < innerHeight / 2 && b.bottom > innerHeight / 2; })()"), (before, after))
        # it falls to dust and forms again, and nothing of that stays behind
        js("document.querySelector('#private').scrollIntoView()")
        self.tab.pump(0.3)
        js("(() => { const s = document.querySelector('#level'); s.value = 3; s.dispatchEvent(new Event('input')); })()")
        wait("document.querySelector('#private').style.maskImage && document.documentElement.dataset.to === '3'")
        wait("document.documentElement.dataset.level === '3' && !document.querySelector('main [style*=mask]')", 5)
        self.assertEqual(js("[...document.querySelectorAll('#main > section')].filter((s) => s.style.opacity).length"), 0)
        # turned round before it is done: the last choice counts, and only that page is put in place
        js("""(async () => { window.seen = []; new MutationObserver(() => seen.push(document.documentElement.dataset.level)).observe(document.documentElement, { attributeFilter: ["data-level"] });
          const s = document.querySelector('#level'); for (const v of [1, 2, 1]) { s.value = v; s.dispatchEvent(new Event('input')); await new Promise((r) => setTimeout(r, 60)); } })()""")
        wait("document.documentElement.dataset.level === '1' && !document.querySelector('main [style*=mask]')", 5)
        self.assertEqual(js("seen"), ["1"])
        # one that is not there at the other level: the next one, and not the end of the page
        self.choose(js, wait, 3)
        js("document.querySelector('#hood').scrollIntoView()")
        self.tab.pump(0.3)
        self.choose(js, wait, 1)
        self.assertLess(abs(js("document.querySelector('#water').getBoundingClientRect().top - 84")), 40)
        # it is remembered, and a link can ask for another one
        self.choose(js, wait, 2)
        self.tab.open(js("location.origin") + "/index.html")
        wait("document.querySelector('#level')?.value === '2'")
        self.assertFalse(js("document.querySelector('#levels').classList.contains('choose')"), "and not again")
        self.tab.open(js("location.origin") + "/index.html?detail=full")
        wait("document.querySelector('#level')?.value === '3'")
        self.tab.open(js("location.origin") + "/privacy.html")
        self.assertEqual([str(e) for e in self.result.errors], [])
        return js, wait

    def test_the_slider_on_a_pc(self):
        js, wait = self.levels((1366, 768))
        # with a real mouse: a press on the right end, and pulled back to the left one
        self.tab.open(js("location.origin") + "/index.html?detail=simple")
        wait("document.querySelector('#asks')?.children.length === 5")
        left, top, width, high = js("(() => { const b = document.querySelector('.levelbar').getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; })()")
        mouse = lambda kind, part, held: self.tab.call("Input.dispatchMouseEvent", type=kind, x=left + width * part, y=top + high / 2, button="left", buttons=held, clickCount=1)
        for part, level in ((0.86, "3"), (0.5, "2"), (0.14, "1")):
            mouse("mousePressed", part, 1)
            mouse("mouseReleased", part, 0)
            wait(f"document.documentElement.dataset.level === '{level}'")
            self.tab.pump(0.6)
        for part, level in ((0.86, "3"), (0.14, "1"), (0.5, "2"), (0.14, "1")):      # quickly, while the page still changes
            mouse("mousePressed", part, 1)
            mouse("mouseReleased", part, 0)
            wait(f"document.documentElement.dataset.level === '{level}'")
        mouse("mousePressed", 0.15, 1)
        for n in range(1, 9):
            mouse("mouseMoved", 0.15 + n * 0.09, 1)
        mouse("mouseReleased", 0.87, 0)
        wait("document.documentElement.dataset.level === '3'")
        # the questions of the simple page answer
        self.choose(js, wait, 1)
        js("document.querySelectorAll('#asks button')[2].click()")
        wait("document.querySelector('#aska').textContent.endsWith('the cleverer the AI that fits.')", 15)
        self.assertEqual(js("document.querySelector('#askq').textContent"), "Is it as clever as the ones online?")
        self.assertEqual([str(e) for e in self.result.errors], [])

    def test_the_slider_on_a_phone(self):
        js, wait = self.levels((390, 780))

    def test_on_a_pc(self):
        js, wait = self.walk((1366, 768))
        self.assertEqual(js("window.speakers.length"), 0, "nothing sounds before a click")
        wait("window.tosses.some((v) => v >= 1)", 20)
        thrown = js("window.tosses.slice(0, window.tosses.findIndex((v) => v >= 1) + 1)")
        first = next(v for v in thrown if v)
        self.assertLess(first, 0.12, "the first throw starts at its beginning")
        self.assertEqual(sorted(thrown), thrown)
        self.grows(js, wait)
        # the words nobody wants to learn fall away, and come back
        js("document.querySelector('#find').click()")
        self.assertEqual(json.loads(js("JSON.stringify([document.querySelector('#storm').classList.contains('gone'), document.querySelector('#find').textContent])")), [True, "Bring the words back"])
        # the race waits for the reader: it starts in the middle of the window, and stands still while it is out of sight
        now = "+document.querySelector('.after [data-now]').textContent"
        js("(() => { const b = document.querySelector('.race').getBoundingClientRect(); scrollTo(0, scrollY + b.top - innerHeight * 0.6); })()")
        self.tab.pump(1)
        self.assertEqual(js(now), 0, "its heading is being read")
        js("(() => { const b = document.querySelector('.race').getBoundingClientRect(); scrollTo(0, scrollY + b.top - innerHeight * 0.3); })()")
        wait(f"{now} > 3")
        js("scrollTo(0, 0)")
        self.tab.pump(0.3)
        held = js(now)
        self.tab.pump(1)
        self.assertEqual(js(now), held)
        # the race: the tuned one is ahead, at the speeds that were measured
        js("document.querySelector('.race').scrollIntoView()")
        js("document.querySelector('[data-race=hard]').click()")
        wait("+document.querySelector('.after [data-now]').textContent > 40 && +document.querySelector('[data-now]').textContent > 9", 25)
        before, after = js("[...document.querySelectorAll('[data-now]')].map((n) => +n.textContent)")
        self.assertTrue(2 < after / before < 3.6, (before, after))
        self.assertEqual(js("[...document.querySelectorAll('[data-speed]')].map((n) => n.textContent)"), ["8.3", "22.5"])
        # the record: always with the kind of work and the computer beside it
        self.assertIn("8.2 times as fast at editing files", js("document.querySelector('#record').innerText"))
        js("document.querySelector('[data-race=edit]').click()")
        self.assertEqual(js("[document.querySelector('#times').textContent, ...[...document.querySelectorAll('[data-speed]')].map((n) => n.textContent)]"), ["8.2 times", "74", "603"])
        wait("document.querySelector('.after').classList.contains('done')", 15)
        self.assertLess(js("+document.querySelector('.before [data-now]').textContent * 3"), js("+document.querySelector('.after [data-now]').textContent"), "the quick one is done while the other has hardly begun")
        self.assertIn("on a PC with a graphics card", js("document.querySelector('#method').textContent"))
        self.assertNotIn("laptop", js("document.querySelector('#method').textContent"))
        self.assertEqual(js("document.querySelector('#record').offsetHeight"), 0, "it stands there already")
        # the cable
        js("document.querySelector('#pull').scrollIntoView()")
        js("document.querySelector('#pull').click()")
        self.assertEqual(js("[document.querySelector('#net').textContent, document.querySelector('#q').textContent]"), ["Internet: off. It keeps answering.", "Will you still answer without the internet?"])
        wait("document.querySelector('#a').textContent.length > 30")
        self.tab.pump(2)
        # the plug lies on the floor: nothing bright touches the lower edge, and its pins are the part that is farthest from the cable
        low, pins = js("(() => { const c = document.querySelector('#plug'), k = c.width / c.clientWidth, d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let low = 0, right = 0, tone = 0; for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width * 0.68; x++) { const i = (y * c.width + x) * 4; if (d[i + 3] > 200 && d[i] > 150) { low = Math.max(low, y / k); if (x >= right) { right = x; tone = d[i] - d[i + 2]; } } } return [c.clientHeight - low, tone]; })()")
        self.assertGreater(low, 3)
        self.assertLess(pins, 25, "grey metal, and not the cream of the plug")
        js("document.querySelector('#pull').click()")
        self.assertEqual(js("document.querySelector('#net').textContent"), "Internet: on")
        # and with the mouse: take hold of the plug, and pull it away
        js("document.querySelector('#plug').scrollIntoView({ block: 'center' })")
        self.tab.pump(0.6)
        x, y, high = js("(() => { const b = document.querySelector('#plug').getBoundingClientRect(); return [b.left + b.width * 0.72 + 20, b.top + b.height * 0.4, b.top]; })()")
        mouse = lambda kind, px, py, held: self.tab.call("Input.dispatchMouseEvent", type=kind, x=px, y=py, button="left", buttons=held, clickCount=1)
        mouse("mouseMoved", x, y, 0)
        mouse("mousePressed", x, y, 1)
        for n in range(8):
            mouse("mouseMoved", x - 30 * n, y + 8 * n, 1)
        mouse("mouseReleased", x - 210, y + 56, 0)
        self.assertEqual(js("document.querySelector('#net').textContent"), "Internet: off. It keeps answering.")
        # the toys: the right button belongs to them, and each of them runs
        js("document.querySelector('#toy').scrollIntoView({ block: 'center' })")
        self.assertTrue(js("!document.querySelector('#toy').dispatchEvent(new MouseEvent('contextmenu', { cancelable: true }))"))
        for number in range(6):
            js(f"document.querySelectorAll('#toytabs button')[{number}].click()")
            self.tab.pump(0.4)
            painted, dots, end = "(() => { const c = document.querySelector('#toy'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 400) n += d[i] > 0; return n; })()", 0, time.monotonic() + 8      # between two throws of Slice the picture is empty for a moment
            while (dots := js(painted)) <= 5 and time.monotonic() < end:
                self.tab.pump(0.2)
            self.assertGreater(dots, 5, number)
        self.assertEqual(js("[...document.querySelectorAll('#toytabs button')].map((b) => b.textContent)"), ["Ring escape", "Water", "Slice", "Sorting race", "Swirl", "Sand Tetris"])
        # sound: on after the first click, off with the switch, and quiet out of sight
        sounds = "window.speakers.map((c) => c.state).join()"
        x, y = js("(() => { const b = document.querySelector('#toy').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()")
        mouse("mousePressed", x, y, 1)
        mouse("mouseReleased", x, y, 0)
        wait(f"{sounds} === 'running'")
        js("document.querySelector('#loud').click()")
        wait(f"{sounds} === 'suspended'")
        js("document.querySelector('#loud').click()")
        wait(f"{sounds} === 'running'")
        js("document.querySelector('#mypc').scrollIntoView()")
        wait(f"{sounds} === 'suspended'")
        # nothing of it can be marked
        js("(() => { const s = getSelection(); s.selectAllChildren(document.querySelector('.toybox')); })()")
        self.assertEqual(js("[getSelection().toString().trim(), getComputedStyle(document.querySelector('#toy')).userSelect]"), ["", "none"])
        # a click beside the words marks nothing, on a word it still can
        js("document.querySelector('#phone').scrollIntoView()")
        press = "document.querySelector('%s').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, clientX: %s, clientY: %s }))"
        self.assertFalse(js(press % ("#phone", 2, 2)))
        spot = js("(() => { const r = document.createRange(); r.selectNodeContents(document.querySelector('#phone h2')); const b = r.getClientRects()[0]; return [b.left + 20, b.top + b.height / 2]; })()")
        self.assertTrue(js(press % ("#phone h2", *spot)))
        # what the server sees: locked for real, and one changed letter is noticed
        js("document.querySelector('#sealed').scrollIntoView()")
        asked = len(self.house.asked)
        say = lambda words: js(f"(() => {{ const w = document.querySelector('#secret'); w.value = {json.dumps(words)}; w.dispatchEvent(new Event('input')); }})()")
        sees = lambda: js("document.querySelector('#sealedtext').textContent")
        wait("document.querySelector('#sealedtext').children.length > 100")
        seen = set()
        for words in ("Where is the acorn?", "Where is the acorn?", ""):
            say(words)
            wait(f"document.querySelector('#opened').textContent === {json.dumps(words or chr(0x2026))}")
            self.tab.pump(1.2)
            seen.add(sees())
        self.assertEqual((len(seen), {len(s) for s in seen}), (3, {120}))
        say("Under the third oak tree\nbehind the old mill by the river, as ever")      # a long one wraps, and nothing of it is hidden
        self.assertEqual(js("(() => { const w = document.querySelector('#secret'); return [w.scrollHeight - w.clientHeight, w.scrollWidth - w.clientWidth, w.clientHeight > 60, w.value.includes('\\n')]; })()"), [0, 0, True, False])
        say("")
        wait("document.querySelector('#opened').textContent === '\u2026'")
        js("document.querySelectorAll('#sealedtext button')[40].click()")
        wait("document.querySelector('#opened').classList.contains('bad')")
        say("Again")
        wait("document.querySelector('#opened').textContent === 'Again' && !document.querySelector('.hit')")
        self.assertEqual((len(self.house.asked), [str(e) for e in self.result.errors]), (asked, []))
        # text from any program, with real keys: one copy is nothing, two bring it
        js("document.querySelector('.desk').scrollIntoView({ block: 'center' })")
        self.tab.pump(0.8)
        key = lambda kind, name, code, held: self.tab.call("Input.dispatchKeyEvent", type=kind, key=name, windowsVirtualKeyCode=code, modifiers=held)
        there = lambda: js("[...document.querySelectorAll('#answer .word')].map((w) => w.textContent).join('')")
        key("rawKeyDown", "Control", 17, 2)
        key("rawKeyDown", "c", 67, 2)
        key("keyUp", "c", 67, 2)
        self.tab.pump(0.9)
        self.assertEqual(there(), "")
        for _ in range(2):
            key("rawKeyDown", "c", 67, 2)
            key("keyUp", "c", 67, 2)
        key("keyUp", "Control", 17, 0)
        self.assertEqual(there(), js("document.querySelector('#letter').textContent"))
        shipped = (config.PROJECT_DIR / "ui/js/talk.js").read_text("utf-8")
        for number, name in enumerate(js("[...document.querySelectorAll('#wishes button')].map((b) => b.textContent)")):
            self.assertIn(f'["{name}", "', shipped, "the app has it as well")
            js(f"document.querySelectorAll('#wishes button')[{number}].click()")
            self.tab.pump(0.3)                                   # the next one is pressed while the letters still fly
            self.assertTrue(there().startswith("Hi Sarah,"), name)
        for _ in range(40):                                      # a busy computer once needed longer than 1.2 seconds
            self.tab.pump(0.3)
            if not js("document.querySelectorAll('.letter .ghost, .keys .down').length"):
                break
        self.assertEqual((number, js("[...document.querySelectorAll('.letter .ghost, .keys .down')].map((n) => n.className + n.textContent)"), [str(e) for e in self.result.errors]), (2, [], []))
        # the film: nothing of it is loaded before somebody wants it, then it plays, and it stops with its window
        self.assertFalse([path for path in self.house.asked if "film.mp4" in path])
        js("document.querySelector('#watch').click()")
        wait("document.querySelector('#film').open && document.querySelector('#film video').currentTime > 0.3", 20)
        self.assertEqual(js("(() => { const v = document.querySelector('#film video'); return [v.videoWidth, v.videoHeight, v.duration > 25 && v.duration < 35, v.error]; })()"), [1600, 1000, True, None])
        js("document.querySelector('#film button').click()")
        wait("!document.querySelector('#film').open && document.querySelector('#film video').paused", 10)
        # a problem report: taken from the app only, kept first, and not lost when the mail fails
        self.assertEqual([], js("""(async () => { const { takeReport } = await import("/reports.js"), wrong = [], asked = [], mails = [], rows = []; let today = 0, free = true, broken = false;
          const same = (name, a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) wrong.push([name, a]); };
          const env = { REPORTS_TO: "us@example.org", REPORTS: { limit: async () => ({ success: free }) }, MAIL: { send: async (m) => { if (broken) throw new Error("no"); mails.push(m); } },
            TOTALS: { prepare: (sql) => ({ all: async () => ({ results: rows.filter((r) => !r.mailed) }), bind: (...a) => ({
              first: async () => { asked.push([sql.split(" ")[0], ...a]); if (/COUNT/.test(sql)) return { n: today }; rows.push({ id: rows.length + 7, version: a[1], text: a[2], mailed: 0 }); return { id: rows.at(-1).id }; },
              run: async () => { asked.push([sql.split(" ")[0], ...a]); if (/UPDATE/.test(sql)) rows.find((r) => r.id === a[0]).mailed = 1; } }) }) } };
          const send = async (body, more = {}) => { const r = await takeReport({ method: "POST", headers: new Headers({ "Content-Type": "application/json" }), json: async () => JSON.parse(body), ...more }, env, 1e12); return [r.status, (await r.json()).number]; }, good = JSON.stringify({ text: "It broke when I pressed Draw.", version: "1.37.0" });
          same("good", await send(good), [200, 7]); same("mail", [mails.length, mails[0].to, mails[0].subject, mails[0].text], [1, "us@example.org", "Report 7, version 1.37.0", "It broke when I pressed Draw."]);
          same("kept", asked.map((a) => a[0]), ["SELECT", "DELETE", "INSERT", "UPDATE"]); same("old ones go", asked[1][1], 1e12 - 90 * 86400000);
          broken = true; same("no mail", await send(good), [200, 8]); broken = false; mails.length = 0;
          same("odd version, and the one that was missed goes first", (await send(JSON.stringify({ text: "x".repeat(30), version: "1\\nBcc: a" })), mails.map((m) => m.subject)), ["Report 8, version 1.37.0", "Report 9, version ?"]);
          today = 50; mails.length = 0; same("many", [await send(good), mails.length], [[200, 10], 0]); today = 300; same("flood", await send(good), [503, null].slice(0, 1).concat(undefined)); today = 0;
          free = false; same("too fast", (await send(good))[0], 429); free = true;
          same("empty", (await send("{}"))[0], 400); same("no json", (await send("{"))[0], 400); same("long", (await send(JSON.stringify({ text: "x".repeat(20001) })))[0], 413);
          same("get", (await send(good, { method: "GET" }))[0], 405); same("form", (await send(good, { headers: new Headers({ "Content-Type": "text/plain" }) }))[0], 415);
          env.TOTALS = { prepare() { throw new Error("gone"); } }; same("no room", (await send(good))[0], 503); return wrong; })()"""))
        # what the server counts: visits of people to pages that are there, and a phone once a day
        self.assertEqual([], js("""(async () => { const { visit, phoneCame } = await import("/count.js"), wrong = [], browser = "Mozilla/5.0 (Windows NT 10.0) Chrome/140 Edg/140", day = 86400000, now = Date.UTC(2027, 0, 2, 12);
          const same = (name, a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) wrong.push([name, a]); }, ask = (ua, more = {}, method = "GET") => ({ method, headers: new Headers({ "User-Agent": ua, ...more }) });
          same("home", visit(ask(browser), "/", 200, "text/html; charset=utf-8"), "page home"); same("again", visit(ask(browser), "/ai", 304, null), "page ai"); same("download", visit(ask(browser), "/download", 302, null), "download button");
          for (const [name, ...a] of [["picture", ask(browser), "/icon.svg", 200, "image/svg+xml"], ["lost", ask(browser), "/nothing", 404, "text/html"], ["ahead", ask(browser, { "Sec-Purpose": "prefetch" }), "/", 200, "text/html"], ["head", ask(browser, {}, "HEAD"), "/", 200, "text/html"], ["robot", ask("GPTBot/1.2"), "/", 200, "text/html"], ["nobody", ask(""), "/", 200, "text/html"]]) same(name, visit(...a), "");
          same("the code on the screen", phoneCame({ born: now - 60000 }, now).counts, []); same("first", phoneCame({ born: now - day / 2 }, now), { counts: ["phone linked", "phone used"], keep: "2027-01-02" });
          same("same day", phoneCame({ born: now - 9 * day, used: "2027-01-02" }, now).counts, []); same("next day", phoneCame({ born: now - 9 * day, used: "2027-01-01" }, now).counts, ["phone used"]);
          return wrong; })()"""))
        # an iPhone asks for it in pieces
        js("""(async () => { const { part } = await import("/worker.js"), file = () => new Response(new Uint8Array(100).map((_, i) => i), { headers: { "Content-Type": "video/mp4" } }), out = [];
            for (const range of ["bytes=0-1", "bytes=90-", "bytes=-5", "bytes=50-900", "bytes=100-", null]) { const r = await part(new Request("/film.mp4", range ? { headers: { Range: range } } : {}), file()), d = new Uint8Array(await r.arrayBuffer()); out.push([r.status, r.headers.get("Content-Range"), d.length, d[0] ?? -1]); } window.pieces = out; })()""")
        wait("window.pieces")
        self.assertEqual(js("window.pieces"), [[206, "bytes 0-1/100", 2, 0], [206, "bytes 90-99/100", 10, 90], [206, "bytes 95-99/100", 5, 95], [206, "bytes 50-99/100", 50, 50], [416, "bytes */100", 0, -1], [200, None, 100, 0]])
        # the slider
        js("(() => { const g = document.querySelector('#gb'); g.value = 3; g.dispatchEvent(new Event('input')); })()")
        self.assertEqual(js("[document.querySelector('#gbout').textContent, document.querySelector('#fits').textContent]"), ["16 GB", "A bigger one that is still quick, or a strong one for code."])

    def test_on_a_phone(self):
        js, wait = self.walk((390, 780))
        self.grows(js, wait)
        self.assertEqual(js("[innerWidth, document.documentElement.scrollWidth]"), [390, 390])
        # no right button on a phone: Water has a button to shake it and Sand Tetris one to drop the piece, and only those
        shown = []
        for number in range(6):
            js(f"document.querySelectorAll('#toytabs button')[{number}].click()")
            shown.append(js("!document.querySelector('#drop').hidden"))
        self.assertEqual(shown, [False, True, False, False, False, True])
        js("document.querySelector('#toy').scrollIntoView({ block: 'center' })")
        self.tab.pump(0.5)
        js("document.querySelector('#drop').click()")
        self.tab.pump(0.5)
        self.assertEqual([str(e) for e in self.result.errors], [])
        self.assertEqual(js("[...document.querySelectorAll('a.button')].map((a) => a.textContent)"), ["Send to my PC", "Send the link to my PC", "Send the link to my PC", "Buy me a coffee"])
        self.assertTrue(js("[...document.querySelectorAll('.steps img')].every((i) => i.getBoundingClientRect().width > 200)"))


if __name__ == "__main__":
    unittest.main()
