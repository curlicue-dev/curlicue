"""The report for whoever helps: it holds what is needed, nothing that says who somebody is, and nothing of private mode."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import report
from harness.files import CommandError
from harness.models import ModelError
from harness.private import PrivateRoom
from harness.room import Room

PAGE = r'''
import json, sys
from pathlib import Path
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
from harness import report
sent = []
report.send = lambda text: sent.append(text) or 12
box = Path(sys.argv[1])
harness = Harness(box / "h.db", port=0)
harness.store.set_settings({"toured": True, "simple": True})
harness.start()
class Site:
    origin = f"http://{harness.centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 850))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 30)
def until(code):
    for _ in range(200):
        if js(code): return True
        tab.pump(0.1)
    raise AssertionError(code)
said = {}
try:
    tab.open(harness.centre.launch_address())
    until("Boolean(document.querySelector('.talk-main'))")
    js("dispatchEvent(new ErrorEvent('error', { message: 'x is not a function', filename: 'http://a/js/talk.js', lineno: 7 }))"); tab.pump(0.3)
    said["offer"] = js("[...document.querySelectorAll('.toast')].map((t) => t.innerText).join(' ')")
    js("fetch('/api/talk-rename', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Token': %s }, body: '{}' })" % json.dumps(harness.centre.token)); tab.pump(0.4)
    js("import('/js/sheets.js').then((m) => m.settingsSheet())")
    until("[...document.querySelectorAll('#sheet button')].some((b) => b.textContent === 'Write one')")
    js("[...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Write one').click()")
    until("document.querySelector('.report')?.disabled === false")
    said["text"] = js("document.querySelector('.report').value")
    tab.pump(0.3)
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2]))
    js("navigator.clipboard.writeText = async (text) => { window.copied = text; }")
    js("(() => { const r = document.querySelector('.report'); r.value = 'Only this'; [...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Copy it').click(); })()"); tab.pump(0.3)
    said["copied"] = js("window.copied")
    said["before"] = len(sent)
    js("[...document.querySelectorAll('#sheet button')].find((b) => b.textContent === 'Send it').click()"); tab.pump(0.5)
    said["sent"], said["thanks"] = sent, js("document.querySelector('#sheet').innerText.includes('It arrived as report 12')")
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps(said))
'''


class Report(unittest.TestCase):
    def setUp(self):
        report.SAID.clear()
        self.addCleanup(report.SAID.clear)

    def test_nothing_says_who_it_is(self):
        text = report.clean(r"Cannot open C:\Users\Berta\My models\big one.gguf, or c:/users/berta/x/y.txt, of Berta (berta.k@mail.example) on BERTAS-PC, token ghp_abcdefghijklmnop, D:\Work\Client\plan.docx on E:\Client\b.txt",
                            home=r"C:\Users\Berta", user="Berta", machine="BERTAS-PC")
        for word in ("berta", "client", "my models", "ghp_", "mail.example"):
            self.assertNotIn(word, text.lower())
        self.assertTrue(all(name in text for name in ("big one.gguf", "y.txt", "plan.docx", "b.txt")), text)

    def test_private_models_have_no_name_in_it(self):
        model = mock.Mock(path=Path("C:/m/Secret-7B.gguf"))
        model.name = "Secret"
        with mock.patch.dict(config.PRIVATE_MODELS, {"secret": model}):
            self.assertNotIn("Secret", report.clean("Secret-7B.gguf did not start. Secret is broken."))

    def test_what_fails_is_remembered_but_not_from_private_mode(self):
        def fail(*_):
            raise ModelError("The picture program stopped.", detail="device lost")
        for kind, many in ((Room, 1), (PrivateRoom, 0)):
            report.SAID.clear()
            room = kind()
            room.stop, room.visit = mock.Mock(), 1
            room._run(1, room.stop, fail, ())
            self.assertEqual(len(report.SAID), many, kind)
        report.remember("Talk", "a")
        report.remember("Talk", "a")
        self.assertEqual(len(report.SAID), 1, "the same again is said once")

    def test_logs_give_errors_and_no_program_text(self):
        with tempfile.TemporaryDirectory() as box, mock.patch.object(config, "LOGS_DIR", Path(box)):
            (Path(box) / "a-server.log").write_text("loading\nerror: device lost\nall is well\nerror: device lost\n", "utf-8")
            (Path(box) / "errors.log").write_text('  File "x.py", line 3\n    raise ValueError("error in my diary")\nValueError: too long\n', "utf-8")
            self.assertEqual(report._logs(), ["error: device lost", "ValueError: too long"])

    def test_it_can_always_be_written(self):
        with mock.patch.object(config, "LLAMA_SERVER", Path("Z:/nowhere/llama-server.exe")):
            text = report.write()
        for word in (f"Curlicue {config.VERSION}", "Windows", "Memory:", "Graphics:", "llama.cpp is missing", "nothing that Curlicue noticed"):
            self.assertIn(word, text)

    def test_it_is_sent_as_it_stands(self):
        asked = []

        def answer(request, timeout):
            asked.append((request.full_url, request.get_method(), json.loads(request.data), dict(request.header_items())))
            return io.BytesIO(b'{"number": 12}')
        self.assertEqual(report.send("  What I did: pressed Draw  ", answer), 12)
        self.assertEqual(asked, [(config.REPORT_URL, "POST", {"text": "What I did: pressed Draw", "version": config.VERSION}, {"Content-type": "application/json", "User-agent": "curlicue"})])
        for bad in (None, 3, "", "short", "x" * 20_001):
            with self.assertRaises(CommandError):
                report.send(bad, answer)
        self.assertEqual(len(asked), 1)

        def refuses(*a, **k):
            raise urllib.error.HTTPError("x", 429, "", {}, io.BytesIO(b'{"error": "Wait a minute."}'))
        with self.assertRaisesRegex(CommandError, "Wait a minute"):
            report.send("x" * 30, refuses)
        for odd in (mock.Mock(side_effect=OSError), lambda *a, **k: io.BytesIO(b"<html>")):
            with self.assertRaisesRegex(CommandError, "Are you online"):
                report.send("x" * 30, odd)

    @unittest.skipUnless(config.EDGE.exists(), "needs Edge")
    def test_it_is_read_changed_and_copied(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box:
            (Path(box) / "machine.toml").write_text(f"[folders]\nhome = '{box}'\n", "utf-8")
            (Path(box) / "data").mkdir()
            run = subprocess.run([sys.executable, "-c", PAGE, box, *filter(None, [os.environ.get("SHOT")])], cwd=config.PROJECT_DIR, capture_output=True, text=True, encoding="utf-8", timeout=90,
                                 env={**os.environ, "PYTHONPATH": str(config.PROJECT_DIR), "CURLICUE_DATA": str(Path(box) / "data"), "CURLICUE_MACHINE": str(Path(box) / "machine.toml"), "CURLICUE_NO_WINDOW": "1", "PYTHONIOENCODING": "utf-8"})
        self.assertIn("SAID", run.stdout, run.stderr[-1500:])
        said = json.loads(run.stdout.split("SAID")[1])
        self.assertTrue(said["text"].startswith("What I did, and what happened: \n"))
        self.assertIn("x is not a function (talk.js:7)", said["text"])
        self.assertIn("talk-rename: KeyError", said["text"])
        self.assertEqual(said["copied"], "Only this")
        self.assertIn("Something in Curlicue broke", said["offer"])
        self.assertEqual((said["before"], said["sent"], said["thanks"]), (0, ["Only this"], True))      # nothing goes before Send is pressed


if __name__ == "__main__":
    unittest.main()
