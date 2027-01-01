"""Run and Stop in the corner of the Agent: which file it is, a page that works but reaches nothing of ours, and a program that asks and is stopped."""
import http.client
import json
import os
import shutil
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import main
from harness import scheduler, tryout
from harness.pages import PageResult, _Browser, _Tab

PAGE = """<!doctype html><html><head><title>Mine</title><link rel="stylesheet" href="/style.css"></head><body><a href="second.html">more</a><script type="module">
import { two } from "./part.js";
const out = { two, colour: getComputedStyle(document.body).color, data: (await (await fetch("data.json")).json()).n };
localStorage.setItem("best", 7); out.kept = localStorage.getItem("best");
const closed = async (work) => { try { await work(); return false; } catch { return true; } };
out.api = await closed(() => fetch("/api/everything").then((r) => { if (!r.ok) throw 1; }));
out.web = await closed(() => fetch("https://example.com/"));
out.parent = await closed(async () => parent.document.title);
alert(JSON.stringify(out));
</script></body></html>"""


class Which(unittest.TestCase):
    def test_the_file_to_run(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            put = lambda name, text="": ((root / name).parent.mkdir(parents=True, exist_ok=True), (root / name).write_text(text, "utf-8"))
            job = {"folder": str(root)}
            self.assertEqual(tryout.chosen(job), ("", []))
            put("tests/test_a.py", "if __name__ == '__main__': pass")
            put("helper.py", "x = 1")
            self.assertEqual(tryout.chosen(job)[0], "helper.py")         # the only one
            put("make.py", "if __name__ == '__main__':\n    print(1)")
            self.assertEqual(tryout.chosen(job), ("make.py", ["make.py"]))
            put("about.html")
            put("pages/index.html")
            put("index.html")
            self.assertEqual(tryout.chosen(job), ("index.html", ["index.html", "about.html", "make.py", "pages/index.html"]))
            self.assertEqual(tryout.chosen({**job, "run_file": "`.\\make.py`"})[0], "make.py")      # as a model may write it
            self.assertEqual(tryout.chosen({**job, "run_file": "gone.py"})[0], "index.html")
            self.assertEqual(tryout.chosen({**job, "run_file": "make.py"}, "about.html")[0], "about.html")
            self.assertEqual(tryout.chosen({**job, "run_file": "../secret.py"})[0], "index.html")


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class InTheCorner(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.root = config.PROJECTS_DIR / f"_test-{uuid.uuid4().hex[:8]}"
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root, True)
        for name, text in (("index.html", PAGE), ("style.css", "body { color: rgb(1, 2, 3) }"), ("part.js", "export const two = 2;"), ("data.json", '{"n": 5}'), ("second.html", "<script>alert('second page')</script>"),
                           ("ask.py", "name = input('Name? ')\nprint('Hello ' + name)\nif __name__ == '__main__':\n    import time\n    while name == 'stay': time.sleep(0.1)\n")):
            (self.root / name).write_text(text, "utf-8")
        for change in (mock.patch.object(config, "TALKS_DIR", Path(box.name) / "talks"), mock.patch.object(config, "PICTURES_DIR", Path(box.name) / "pictures"), mock.patch.object(tryout.Tryout, "visible", False), mock.patch.object(config.PictureModel, "ready", lambda _: True)):
            change.start()
            self.addCleanup(change.stop)
        harness = main.Harness(Path(box.name) / "w.db", port=0)
        self.addCleanup(harness.stop)
        self.centre = harness.centre
        harness.start()
        harness.store.set_settings({"toured": True, "simple": False})
        self.job = harness.store.add_job("A page", self.root, persistence="normal", environment="")
        harness.store.update_job(self.job, state="finished", title="A page")
        harness.engine.job_id = self.job
        site = type("Site", (), {"origin": f"http://{self.centre.address}"})
        browser = _Browser(site.origin, (1300, 900))
        self.addCleanup(browser.close)
        self.tab = _Tab(browser, PageResult(), site)
        self.tab.open(self.centre.launch_address())
        self.tab.pump(1)
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
        self.tab.pump(1)

    def js(self, code):
        return self.tab.evaluate(code, 20)

    def until(self, code, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not self.js(code):
            self.tab.pump(0.1)
        self.assertTrue(self.js(code), f"{code}\n{self.js('document.querySelector(`.try-room`)?.innerText')}\n{self.tab.result.errors}")

    def shot(self, name):
        if os.environ.get("SHOT"):
            self.tab.screenshot(Path(os.environ["SHOT"]) / name)

    def test_enter_queues_and_the_left_side_takes_out(self):
        """In Image and in Agent: Stop stays where it is, and what waits can be taken out and put back."""
        press = lambda text, room: self.js(f"(() => {{ const b = [...document.querySelectorAll('{room} button')].find((x) => x.textContent.trim() === {text!r}); b?.click(); return Boolean(b); }})()")
        write = lambda box, text: self.js(f"(() => {{ const t = document.querySelector({box!r}); t.value = {text!r}; t.dispatchEvent(new Event('input')); t.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', bubbles: true, cancelable: true }})); }})()")
        easel, engine, left = self.centre.easel, self.centre.engine, "[...document.querySelectorAll('.running-one')].map((r) => r.querySelector('.clip').textContent).join('|')"
        easel.working, easel.now, easel.meter = True, {"prompt": "A lighthouse", "count": 1, "number": 1, "begun": time.time(), "started": time.time()}, {"phase": "drawing", "step": 2, "steps": 8}
        # the image page
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Image').click()")
        self.until("[...document.querySelectorAll('.easel-room .composer button')].some((b) => b.textContent === 'Queue it')")
        self.assertTrue(self.js("[...document.querySelectorAll('.easel-room .composer button')].some((b) => b.textContent === 'Stop') && Boolean(document.querySelector('.easel-room .mic'))"))
        write(".easel-room .wish-box > textarea", "A red door")
        self.until(f"{left} === 'A lighthouse|A red door'")
        self.assertEqual([q["prompt"] for q in easel.queue], ["A red door"])
        self.assertEqual(self.js("document.querySelectorAll('.running-one .unqueue').length + document.querySelectorAll('.easel-room .in-line .unqueue').length"), 2)
        self.shot("queue-image.png")
        self.js("document.querySelector('.running-one .unqueue').click()")
        self.until(f"{left} === 'A lighthouse'")
        self.assertEqual(easel.queue, [])
        self.assertTrue(press("Undo", "#toasts"))
        self.until(f"{left} === 'A lighthouse|A red door'")
        # the agent, with a job that is open
        self.centre.store.update_job(self.job, state="paused")
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
        self.tab.pump(0.6)
        self.js("window.old = true; location.reload()")
        self.until("!window.old && Boolean([...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent'))")
        self.js("[...document.querySelectorAll('#nav .link')].find((b) => b.getAttribute('aria-label') === 'Agent').click()")
        self.until("Boolean(document.querySelector('.studio')) && Boolean(document.querySelector('.slot .new, #nav .new'))")      # the open job is there, so nothing comes in late
        self.js("document.querySelector('.slot .new, #nav .new').click()")
        self.until("[...document.querySelectorAll('.home button')].some((b) => b.textContent === 'Queue it')")
        self.js("document.querySelector('.home .line .small').click()")
        self.until("!document.querySelector('.home') && Boolean(document.querySelector('.studio'))")
        self.js("document.querySelector('.slot .new, #nav .new').click()")
        with mock.patch.object(config, "NO_MODELS", False):
            write(".home textarea", "Make a clock")
            self.until("!document.querySelector('.home') && Boolean(document.querySelector('.studio'))")
        self.assertEqual([q["request"] for q in engine.waiting], ["Make a clock"])
        self.js("document.querySelector('.slot .new, #nav .new').click()")
        self.until("document.querySelector('.home .in-line')?.textContent.includes('Make a clock')")
        self.shot("queue-agent.png")
        self.js("document.querySelector('.home .in-line .unqueue').click()")
        self.until("document.querySelector('.home .in-line').hidden")
        self.assertEqual(engine.waiting, [])
        easel.queue, easel.working = [], False

    def get(self, path, host=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.centre.server_address[1], timeout=5)
        connection.request("GET", path, headers={"Host": host or self.centre.address})
        answer = connection.getresponse()
        answer.read()
        connection.close()
        return answer.status

    def test_a_page_runs_and_reaches_only_its_own_files(self):
        self.until("document.querySelector('.try-go')?.textContent === 'Run'")
        self.shot("corner.png")
        self.js("window.told = []; addEventListener('message', (e) => e.data?.curlicue?.alert && told.push(e.data.curlicue.alert)); document.querySelector('.try-go').click()")
        self.until("told.length === 1")
        self.assertEqual(json.loads(self.js("told[0]")), {"two": 2, "colour": "rgb(1, 2, 3)", "data": 5, "kept": "7", "api": True, "web": True, "parent": True})
        self.assertEqual(self.js("document.querySelector('.try-go').textContent"), "Stop")
        self.shot("corner-page.png")
        address = self.centre.tryout.now["address"]
        secret = address.rpartition("/")[0]
        self.assertEqual([self.get(p) for p in (address, f"{secret}/second.html", f"{secret}/../../main.py", f"{secret}/%2e%2e/x", f"{secret}/C:/Windows/win.ini", "/run/wrong/index.html", "/api/everything")], [200, 200, 404, 404, 404, 404, 403])
        self.assertEqual(self.get(address, host="example.com"), 403)
        self.js("document.querySelector('.try-go').click()")
        self.until("document.querySelector('.try-go').textContent === 'Run' && document.querySelector('.try-room').hidden")
        self.assertEqual(self.get(address), 404)                 # the secret is worth nothing any more

    def test_a_program_asks_and_is_stopped(self):
        run = lambda: self.js("(() => { document.querySelector('.try-corner .pick').click(); [...document.querySelectorAll('.try-corner [role=option]')].find((o) => o.textContent.includes('ask.py')).click(); })()")
        answer = lambda text: self.js(f"(() => {{ const line = document.querySelector('.try-place input'); line.value = '{text}'; line.form.requestSubmit(); }})()")
        self.until("!!document.querySelector('.try-corner .pick')")
        run()
        self.until("document.querySelector('.try-output')?.textContent.includes('Name?')", 20)
        answer("Ada")
        self.until("document.querySelector('.try-output').textContent.includes('Hello Ada') && document.querySelector('.try-go').textContent === 'Run'", 20)
        self.shot("corner-program.png")
        self.assertEqual(self.centre.store.job(self.job)["run_file"], "ask.py")
        self.js("document.querySelector('.try-room [aria-label=\"Stop and close\"]').click()")
        self.until("document.querySelector('.try-room').hidden && document.querySelector('.try-go').title === 'Run ask.py'")
        self.js("document.querySelector('.try-go').click()")
        self.until("document.querySelector('.try-output')?.textContent.includes('Name?')", 20)
        answer("stay")
        self.until("document.querySelector('.try-output').textContent.includes('Hello stay')", 20)
        thread = self.centre.tryout.program.thread
        self.js("document.querySelector('.try-go').click()")
        self.until("document.querySelector('.try-room').hidden", 15)
        self.assertFalse(thread.is_alive())

    def test_the_models_of_a_job_can_be_changed_beside_it(self):
        """In the column on the right, also while the job runs. Only this job has them."""
        self.centre.store.update_job(self.job, state="paused")
        usual, other = scheduler.cast(), "small"
        self.until("document.querySelectorAll('.cast-side .cast-one').length === 3")
        self.shot("cast.png")
        self.assertEqual(self.js("[...document.querySelectorAll('.cast-side .pick')].map((b) => b.textContent.trim())"), [config.MODELS[k].name for k in (usual.planner, usual.coder, usual.second_coder)])
        self.js(f"import('/js/state.js').then((s) => s.post('job-models', {{ coder: '{other}' }}))")
        self.until(f"document.querySelectorAll('.cast-side .pick')[1].textContent.trim() === {json.dumps(config.MODELS[other].name)}")
        self.assertEqual((scheduler.cast(self.centre.engine.current()).coder, scheduler.cast().coder), (other, usual.coder))
        self.js("document.querySelectorAll('.cast-side .pick')[1].click()")
        self.assertEqual(self.js("document.querySelectorAll('.cast-side [role=listbox]')[1].querySelectorAll('[role=option]').length"), self.js("import('/js/state.js').then((s) => Object.values(s.state.models).filter((m) => m.chat).length)"))
        self.assertTrue(self.js("(() => { const r = document.querySelectorAll('.cast-side [role=listbox]')[1].getBoundingClientRect(); return r.width > 100 && r.left >= 0 && r.right <= innerWidth; })()"), "the list is cut off")
        self.shot("cast-open.png")

    def test_the_agent_gets_its_folder_back(self):
        self.centre.store.update_job(self.job, state="paused")
        job = self.centre.store.job(self.job)
        with self.assertRaisesRegex(Exception, "Pause it first"):
            self.centre.tryout.start(job, "ask.py", busy=True)
        self.centre.tryout.start(job, "index.html", busy=True)   # looking at a page disturbs nobody
        self.assertEqual(self.centre.tryout.now["state"], "on")


if __name__ == "__main__":
    unittest.main()
