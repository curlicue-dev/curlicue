"""The website (cloud/www): it opens without a mistake, fits every window, says what is true, and loads nothing from others."""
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
    @classmethod
    def setUpClass(cls):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(box.cleanup)
        cls.site = cloud.build_site(Path(box.name) / "www")

    def test_every_address_leads_somewhere(self):
        for name in ("index.html", "privacy.html", "404.html"):
            page = (self.site / name).read_text("utf-8")
            ids = set(re.findall(r'\bid="([^"]+)"', page))
            for link in re.findall(r'(?:href|src)="([^"]+)"', page):
                if link.startswith("#"):
                    self.assertIn(link[1:], ids, name)
                elif link.startswith("/"):
                    self.assertTrue(link in ("/", "/download") or (self.site / link[1:]).is_file() or (self.site / f"{link[1:]}.html").is_file(), f"{name}: {link}")
                else:
                    self.assertTrue(link.startswith("https://github.com/curlicue-dev/"), f"{name}: {link}")
            for tag in re.findall(r"<(?:script|link|img)[^>]*>", page):
                self.assertNotIn("https://", tag, "nothing is loaded from somebody else")

    def test_the_numbers_are_those_of_the_readme(self):
        toys = re.search(r"(\d+) little things to play with", (config.PROJECT_DIR / "README.md").read_text("utf-8"))[1]
        page = (self.site / "index.html").read_text("utf-8")
        self.assertEqual(set(re.findall(r"(\d+) toys", page)), {toys})

    def test_the_site_is_closed_until_it_is_opened(self):
        """The word is nowhere in the code, and without one nobody gets in."""
        worker, settings = ((config.PROJECT_DIR / "cloud" / name).read_text("utf-8") for name in ("site-worker.js", "site.wrangler.jsonc"))
        self.assertNotRegex(worker + settings, r'PASSWORD"?\s*[:=]\s*["\']')
        self.assertIn('"run_worker_first": true', settings)


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class OnAScreen(unittest.TestCase):
    def walk(self, size):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        house = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Files, directory=cloud.build_site(Path(box.name) / "www")))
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
        tab.open(Site.origin + "/index.html")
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

    def test_on_a_pc(self):
        js, wait = self.walk((1366, 768))
        # the words nobody wants to learn fall away, and come back
        js("document.querySelector('#find').click()")
        self.assertEqual(json.loads(js("JSON.stringify([document.querySelector('#storm').classList.contains('gone'), document.querySelector('#find').textContent])")), [True, "Bring the words back"])
        # the race: the tuned one is ahead, at the speeds that were measured
        js("document.querySelector('.race').scrollIntoView()")
        js("document.querySelector('[data-race=hard]').click()")
        wait("+document.querySelector('.after [data-now]').textContent > 40 && +document.querySelector('[data-now]').textContent > 9", 25)
        before, after = js("[...document.querySelectorAll('[data-now]')].map((n) => +n.textContent)")
        self.assertTrue(2 < after / before < 3.6, (before, after))
        self.assertEqual(js("[...document.querySelectorAll('[data-speed]')].map((n) => n.textContent)"), ["8.3", "22.5"])
        # the cable
        js("document.querySelector('#pull').scrollIntoView()")
        js("document.querySelector('#pull').click()")
        self.assertEqual(js("[document.querySelector('#net').textContent, document.querySelector('#q').textContent]"), ["Internet: off. It keeps answering.", "Will you still answer without the internet?"])
        wait("document.querySelector('#a').textContent.length > 30")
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
        # a word in light: typed fast, it is drawn here and sent nowhere
        js("document.querySelector('#write').scrollIntoView()")
        self.tab.pump(1)
        asked = len(self.house.asked)
        for word in ("A", "Al", "", "An acorn", "\U0001f43f", "W" * 24):
            js(f"(() => {{ const w = document.querySelector('#word'); w.value = {json.dumps(word)}; w.dispatchEvent(new Event('input')); }})()")
            self.tab.pump(0.25)
        self.tab.pump(1.2)
        js("document.querySelector('#write form').requestSubmit()")
        self.assertEqual((len(self.house.asked), js("location.search"), [str(e) for e in self.result.errors]), (asked, "", []))
        # what the server sees: locked for real, and one changed letter is noticed
        js("document.querySelector('#sealed').scrollIntoView()")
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
        js("document.querySelectorAll('#sealedtext button')[40].click()")
        wait("document.querySelector('#opened').classList.contains('bad')")
        say("Again")
        wait("document.querySelector('#opened').textContent === 'Again' && !document.querySelector('.hit')")
        self.assertEqual((len(self.house.asked), [str(e) for e in self.result.errors]), (asked, []))
        # the slider
        js("(() => { const g = document.querySelector('#gb'); g.value = 3; g.dispatchEvent(new Event('input')); })()")
        self.assertEqual(js("[document.querySelector('#gbout').textContent, document.querySelector('#fits').textContent]"), ["16 GB", "A bigger one that is still quick, or a strong one for code."])

    def test_on_a_phone(self):
        js, wait = self.walk((390, 780))
        self.assertEqual(js("[innerWidth, document.documentElement.scrollWidth]"), [390, 390])
        self.assertEqual(js("[...document.querySelectorAll('a.button')].map((a) => a.textContent)"), ["Send to my PC", "Send the link to my PC", "Send the link to my PC"])
        self.assertTrue(js("[...document.querySelectorAll('.steps img')].every((i) => i.getBoundingClientRect().width > 200)"))


if __name__ == "__main__":
    unittest.main()
