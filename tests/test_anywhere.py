"""Ask from any program: only two quick presses count, the text can be fetched once, and it lies ready in a new chat.
No test touches the real clipboard or the real keys: other programs are using them."""
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from ctypes import wintypes
from pathlib import Path

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness.talk import TalkRoom
from harness import anywhere

PAGE = r'''
import json, sys
from pathlib import Path
from main import Harness
from harness import server, taskbar
from harness.anywhere import Anywhere
from harness.pages import PageResult, _Browser, _Tab
box = Path(sys.argv[1])
harness = Harness(box / "h.db", port=0)
harness.store.set_settings({"toured": True, "picked": True, "simple": True})
centre = harness.centre
centre.anywhere = Anywhere(lambda: centre.live("anywhere", {}), again=lambda: True, read=lambda: "Dear all,\r\nthe meating is on Friday.", where=lambda: 77)
asked, front = [], []
def answer(self, d):                                             # there is no model here
    asked.append(d)
    centre.talk._save({"id": "ab" * 8, "title": "T", "created": 1, "updated": 1, "entries": [{"who": "you", "text": d["text"], "files": d["files"]}, {"who": "model", "model": "M", "text": "Dear all,\nthe meeting is on Friday."}]})
    return {"id": "ab" * 8}
server.Handler.post_talk_send = answer
taskbar.to_front = lambda window: front.append(window) or window == 77
harness.start()
class Site:
    origin = f"http://{centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 850))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
def until(code):
    for _ in range(300):
        if js(code): return True
        tab.pump(0.1)
    raise AssertionError(code)
said = {}
try:
    tab.open(centre.launch_address())
    until("Boolean(document.querySelector('.talk-main'))")
    js("[...document.querySelectorAll('nav button')].find((b) => b.textContent.trim() === 'Toys').click()")
    until("!document.querySelector('.talk-main')")
    centre.anywhere.changed()
    until("Boolean(document.querySelector('.composer .pill'))")
    said["pill"] = js("document.querySelector('.composer .pill').textContent")
    said["chips"] = js("[...document.querySelectorAll('.starters .chip')].map((c) => c.textContent)")
    said["left"] = centre.anywhere.text
    tab.pump(0.5)
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2]))
    js("document.querySelector('.composer .pill button[aria-label^=Remove]').click()")
    tab.pump(1)
    chip = "[...document.querySelectorAll('.starters .chip')].find((c) => c.textContent === 'Fix the writing' && !c.parentNode.hidden)"
    said["after"] = js(f"Boolean({chip})")
    centre.anywhere.last = -9
    centre.anywhere.changed()
    until(f"Boolean({chip})")
    js("navigator.clipboard.writeText = async (text) => { window.copied = text; }")      # never the real one
    js(f"{chip}.click()")
    back = "[...document.querySelectorAll('.answer .main')].find((b) => b.textContent === 'Copy and go back')"
    until(f"Boolean({back})")
    said["sent"] = [asked[0]["text"][:19], asked[0]["files"], asked[0]["id"], len(asked)]
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2]))
    js(f"{back}.click()")
    until("Boolean(window.copied)"); tab.pump(0.4)
    said["back"] = [js("window.copied"), front]
    switched = []
    centre.anywhere.switch = switched.append                     # the real one would listen to this computer
    js("import('/js/welcome.js').then((m) => m.welcome(false))")
    until("Boolean(document.querySelector('.tour'))")
    for _ in range(6):
        if js("Boolean(document.querySelector('.tour-switch'))"): break
        js("document.querySelector('.tour-foot .main').click()"); tab.pump(0.2)
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2]))
    js("document.querySelector('.tour-switch input').click()"); tab.pump(0.5)
    said["tour"] = [switched, harness.store.settings()["anywhere"]]
    said["errors"] = [str(e) for e in result.errors if "400" not in str(e)]
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps(said))
'''


class TwoPresses(unittest.TestCase):
    def pressed(self, *moments):
        """moments: (seconds, Ctrl, C) from then on."""
        now = [0.0]

        def down(key):
            state = [m for m in moments if m[0] <= now[0]][-1]
            return bool(state[1] if key == anywhere.CTRL else state[2])
        return anywhere.pressed_again(down, lambda: now[0], lambda s: now.__setitem__(0, now[0] + s))

    def test_what_counts(self):
        self.assertTrue(self.pressed((0, 1, 1), (0.08, 1, 0), (0.2, 1, 1)), "twice, quickly")
        self.assertTrue(self.pressed((0, 1, 0), (0.2, 1, 1)), "a slow program tells it after C is up again")
        self.assertFalse(self.pressed((0, 1, 1)), "C is held down")
        self.assertFalse(self.pressed((0, 1, 1), (0.08, 1, 0)), "once")
        self.assertFalse(self.pressed((0, 1, 1), (0.08, 0, 0), (0.2, 0, 1)), "a c is typed after copying")
        self.assertFalse(self.pressed((0, 1, 1), (0.08, 1, 0), (0.9, 1, 1)), "too late")
        self.assertFalse(self.pressed((0, 0, 0)), "copied with the mouse")


class TheText(unittest.TestCase):
    def test_it_is_read_only_after_the_second_press_and_fetched_once(self):
        shown, read, twice = [], [], [False]
        thing = anywhere.Anywhere(lambda: shown.append(1), again=lambda: twice[0], read=lambda: read.append(1) or "  a\r\nb ")
        self.assertFalse(thing.changed())
        self.assertEqual((shown, read, thing.take()), ([], [], ""))
        twice[0] = True
        self.assertTrue(thing.changed())
        self.assertFalse(thing.changed(), "a third press is no new question")
        self.assertEqual((shown, thing.take(), thing.take()), ([1], "a\nb", ""))

    def test_nothing_happens_for_a_picture_or_in_our_own_window(self):
        shown = []
        self.assertFalse(anywhere.Anywhere(lambda: shown.append(1), again=lambda: True, read=lambda: "").changed())
        self.assertFalse(anywhere.Anywhere(lambda: shown.append(1), ours=lambda: True, again=lambda: True, read=lambda: "x").changed())
        self.assertEqual(shown, [])

    def test_the_listener_starts_hears_and_ends(self):
        heard = []
        thing = anywhere.Anywhere(lambda: heard.append(1), again=lambda: True, read=lambda: "x")
        user = ctypes.WinDLL("user32")
        user.FindWindowExW.restype = wintypes.HWND
        find = lambda number: user.FindWindowExW(wintypes.HWND(-3), None, f"CurlicueCopies{number}", None)
        for _ in range(2):                                       # it can be switched on again
            thing.last = -9.0
            thing.switch(True)
            thing.switch(True)
            number, window = thing.number, find(thing.number)
            self.assertTrue(window)
            user.PostMessageW(wintypes.HWND(window), 0x031D, wintypes.WPARAM(0), wintypes.LPARAM(0))
            end = time.monotonic() + 5
            while not heard and time.monotonic() < end:
                time.sleep(0.02)
            self.assertEqual(heard, [1])
            heard.clear()
            thing.switch(False)
            self.assertEqual((find(number), thing.thread, thing.take()), (None, None, ""))

    def test_it_is_off_until_somebody_wants_it(self):
        self.assertIs(config.DEFAULT_SETTINGS["anywhere"], False)


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class InTheWindow(unittest.TestCase):
    def test_it_lies_ready_in_a_new_chat(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box:
            (Path(box) / "machine.toml").write_text(f"[folders]\nhome = '{box}'\n", "utf-8")
            (Path(box) / "data").mkdir()
            run = subprocess.run([sys.executable, "-c", PAGE, box, *filter(None, [os.environ.get("SHOT")])], cwd=config.PROJECT_DIR, capture_output=True, text=True, encoding="utf-8", timeout=90,
                                 env={**os.environ, "PYTHONPATH": str(config.PROJECT_DIR), "CURLICUE_DATA": str(Path(box) / "data"), "CURLICUE_MACHINE": str(Path(box) / "machine.toml"), "CURLICUE_NO_WINDOW": "1", "PYTHONIOENCODING": "utf-8"})
        line = next((row for row in run.stdout.splitlines() if row.startswith("SAID")), None)
        self.assertIsNotNone(line, run.stderr[-1500:])
        said = json.loads(line[4:])
        self.assertIn("Copied text", said["pill"])
        self.assertEqual(said["chips"][:3], ["Explain it", "Fix the writing", "Make it shorter"])
        self.assertFalse([c for c in said["chips"] if c == "Into English"], "it is English already")
        self.assertEqual(said["left"], "", "it is not kept once the window has it")
        self.assertEqual(said["sent"], ["Correct the spellin", [{"name": "Copied text", "text": "Dear all,\nthe meating is on Friday."}], "", 1])
        self.assertEqual(said["back"], ["Dear all,\nthe meeting is on Friday.", [77]])
        self.assertEqual(said["tour"], [[True], True])
        self.assertEqual((said["after"], said["errors"]), (False, []))


class Names(unittest.TestCase):
    def test_a_chat_is_called_after_the_text_that_was_brought(self):
        name = lambda text, *files: TalkRoom._title(text, [{"name": n, "text": t} for n, t in files])
        self.assertEqual(name("Make this shorter.", ("Copied text", "Dear all,\nthe meeting is on Friday.")), "Dear all, the meeting is on Friday.")
        self.assertEqual(name("What is in it?", ("plan.pdf", "Much text")), "What is in it?")
        self.assertEqual((name("", ("plan.pdf", "Much text")), name(""), name("Explain", ("Copied text", "  "))), ("plan.pdf", "A picture", "Explain"))
        self.assertEqual(len(name("x", ("Copied text", "word " * 9000))), 60)


if __name__ == "__main__":
    unittest.main()
