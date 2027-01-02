"""Taking Curlicue off a computer: only an installed copy, only the program, and nothing else beside it."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
import winreg
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import uninstall
from harness import leaving


class Removing(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = Path(box.name).resolve()
        self.key = rf"Software\Curlicue-test-{secrets.token_hex(4)}"
        self.addCleanup(self.forget)

    def forget(self):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, self.key)
        except FileNotFoundError:
            pass

    def copy(self, name="My %TEMP% & apps"):                      # a name that a careless command would trip over
        top = self.box / name / "Curlicue"
        for file in ("files.json", "app/main.py", "app/uninstall.py", "app/ui/a.js", "app/.venv/Scripts/pythonw.exe", "python/python.exe", "python/Lib/x.py"):
            (top / file).parent.mkdir(parents=True, exist_ok=True)
            (top / file).write_text("x")
        return top

    def remove(self, top):
        done = uninstall.remove(top, self.key, self.box / "Curlicue.lnk", self.box / "place.txt")
        if done:
            done.wait(60)
        return done

    def test_only_the_program_goes(self):
        top, beside, link, note = self.copy(), self.box / "models", self.box / "Curlicue.lnk", self.box / "place.txt"
        beside.mkdir()
        (beside / "big.gguf").write_text("mine")
        link.write_bytes(b"..." + f"{top}\\app".encode("utf-16-le"))
        note.write_text(str(top), "utf-8")
        self.assertTrue(uninstall.enter("9.9.9", top, self.key))
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key) as entry:
            self.assertEqual([winreg.QueryValueEx(entry, n)[0] for n in ("DisplayVersion", "UninstallString")], ["9.9.9", f'"{top}\\python\\pythonw.exe" "{top}\\app\\uninstall.py"'])
        self.remove(top)
        self.assertEqual((top.exists(), top.parent.exists(), (beside / "big.gguf").exists(), link.exists(), note.exists()), (False, True, True, False, False))
        with self.assertRaises(FileNotFoundError):
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.key)

    def test_its_shortcut_is_known_whatever_the_user_is_called(self):
        link = self.box / "x.lnk"
        for name in ("Anna", "Jörg", "Иван", "李"):
            top = Path("C:/Users") / name / "Curlicue"
            for written in (f"{top}\\app", f"c:\\users\\{name}\\curlicue\\app"):
                link.write_bytes(b"..." + written.encode("utf-16-le"))
                self.assertTrue(uninstall.points_to(link, top), written)
            self.assertFalse(uninstall.points_to(link, top.with_name("Curlicue 2")))

    def test_what_somebody_put_beside_it_stays(self):
        top, link = self.copy("a"), self.box / "Curlicue.lnk"
        (top / "my notes.txt").write_text("mine")
        link.write_bytes("C:\\Other\\Curlicue\\app".encode("utf-16-le"))
        self.remove(top)
        self.assertEqual(([p.name for p in top.iterdir()], link.exists()), (["my notes.txt"], True))

    def test_other_folders_are_left_alone(self):
        top = self.copy("b")
        (top / "app" / ".git").mkdir()
        for wrong in (top, self.box, Path("C:\\"), uninstall.HOME.parent):
            self.assertEqual((uninstall.enter("1", wrong, self.key), self.remove(wrong)), (False, None), wrong)
        self.assertTrue((top / "python" / "python.exe").exists())

    def test_it_waits_until_the_program_is_closed(self):
        top = self.copy("c")
        self.assertFalse(uninstall.in_use(top))
        file = top / "app" / ".venv" / "Scripts" / "pythonw.exe"
        file.write_bytes((Path(subprocess.os.environ["SystemRoot"]) / "System32" / "ping.exe").read_bytes())
        running = subprocess.Popen([str(file), "-n", "30", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        self.addCleanup(running.wait)
        self.addCleanup(running.kill)
        time.sleep(0.3)
        self.assertTrue(uninstall.in_use(top))


class WithYourThings(unittest.TestCase):
    """What is ticked goes, and nothing else. All in a folder of its own: each place in config is moved there first."""
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.home = Path(box.name).resolve() / "home"
        places = {"AI_DIR": "", "MODELS_DIR": "models", "PROJECTS_DIR": "projects", "PICTURES_DIR": "pictures", "DATA_DIR": "data", "APPS_DIR": "apps"}
        for name, place in places.items():
            patch = mock.patch.object(config, name, self.home / place)
            patch.start()
            self.addCleanup(patch.stop)
        self.other = self.home.parent / "other models"
        patch = mock.patch.object(config, "model_folders", lambda: [self.other, self.home / "models"])
        patch.start()
        self.addCleanup(patch.stop)
        for file in ("models/a/big.gguf", "models/a/notes.docx", "projects/game/index.html", "projects/game/.git/objects/x", "pictures/1.png", "data/talks/1.json", "data/harness.db", "data/snapshots/s/x",
                     "apps/llama.cpp/server.exe", "apps/llama.cpp-rocm/server.exe", "apps/my own/tool.exe", "letter.txt"):
            (self.home / file).parent.mkdir(parents=True, exist_ok=True)
            (self.home / file).write_text("x" * 10)
        self.other.mkdir()
        (self.other / "theirs.gguf").write_text("x" * 10)
        (self.home / "projects/game/.git/objects/x").chmod(0o444)      # as git does it

    def there(self):
        return {p.relative_to(self.home.parent).as_posix() for p in self.home.parent.rglob("*") if p.is_file()}

    def test_each_tick_takes_its_own(self):
        before = self.there()
        self.assertEqual({t["id"]: t["many"] for t in leaving.offer()}, {"models": 1, "projects": 2, "pictures": 1, "chats": 2, "engines": 2, f"folder:{self.other}": 1})
        self.assertEqual(self.there(), before)                # asking changes nothing
        gone = {"models": ["home/models/a/big.gguf"], "projects": ["home/projects/game/index.html", "home/projects/game/.git/objects/x", "home/data/snapshots/s/x"], "pictures": ["home/pictures/1.png"],
                "chats": ["home/data/talks/1.json", "home/data/harness.db"], "engines": ["home/apps/llama.cpp/server.exe", "home/apps/llama.cpp-rocm/server.exe"], f"folder:{self.other}": ["other models/theirs.gguf"]}
        for kind, files in gone.items():
            self.assertEqual(leaving.wipe([kind], 0), [])
            before -= set(files)
            self.assertEqual(self.there(), before, kind)
        self.assertEqual(before, {"home/models/a/notes.docx", "home/apps/my own/tool.exe", "home/letter.txt"})

    def test_nothing_ticked_deletes_nothing(self):
        before = self.there()
        self.assertEqual((leaving.wipe([], 0), self.there()), ([], before))
        with self.assertRaises(ValueError):
            leaving.wipe(["everything"], 0)
        self.assertEqual(leaving.things("folder:C:\\"), [])

    def test_a_link_goes_and_what_it_leads_to_stays(self):
        mine = self.home.parent / "my work"
        mine.mkdir()
        (mine / "book.txt").write_text("x")
        for link in (self.home / "projects" / "link", self.home / "projects" / "game" / "deep", self.home / "models" / "link"):
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(mine)], check=True, capture_output=True)
        (mine / "mine.gguf").write_text("x")
        self.assertNotIn(mine, {f for t in ("models", "projects") for p in leaving.things(t) for f in p.parents})
        self.assertEqual(leaving.wipe(["models", "projects"], 0), [])
        self.assertEqual(sorted(p.name for p in mine.iterdir()), ["book.txt", "mine.gguf"])
        self.assertFalse((self.home / "projects").exists())

    def test_a_folder_that_holds_more_than_curlicue_is_never_taken(self):
        for wrong in (Path("C:\\"), Path.home(), Path.home().parent, config.PROJECT_DIR, config.PROJECT_DIR.parent):
            with mock.patch.object(config, "PICTURES_DIR", wrong), mock.patch.object(config, "MODELS_DIR", wrong):
                self.assertEqual((leaving.things("pictures"), leaving.things("models")), ([], []), wrong)

    def test_what_is_in_use_is_named(self):
        with open(self.home / "pictures" / "1.png", "rb"):
            self.assertEqual(leaving.wipe(["pictures"], 0), [str(self.home / "pictures" / "1.png")])

    def test_it_only_begins_when_curlicue_is_closed(self):
        said, before = [], self.there()
        with mock.patch.object(uninstall, "ours", lambda top: True), mock.patch.object(uninstall, "in_use", lambda top: True), mock.patch.object(uninstall, "remove", lambda top: self.fail("removed")):
            self.assertIsNone(uninstall.asked(["chats"], self.home, lambda text, buttons=0: said.append(text) or 2, 0))
        self.assertIn("still open", said[0])
        self.assertEqual(self.there(), before)
        with mock.patch.object(uninstall, "remove", lambda top: self.fail("removed")):
            self.assertIsNone(uninstall.asked(["chats"], self.home))      # not an installed copy
        self.assertEqual(self.there(), before)
        with mock.patch.object(uninstall, "ours", lambda top: True), mock.patch.object(uninstall, "in_use", lambda top: False), mock.patch.object(uninstall, "remove", lambda top: "gone"):
            self.assertEqual(uninstall.asked(["pictures"], self.home, lambda text, buttons=0: said.append(text)), "gone")
        self.assertEqual((said[-1], before - self.there()), ("Curlicue is removed.", {"home/pictures/1.png"}))


PAGE = r"""
import json, sys
from pathlib import Path
import config
from harness import leaving
box = Path(sys.argv[1]).resolve()
for name in ("MODELS_DIR", "PROJECTS_DIR", "PICTURES_DIR", "APPS_DIR"): setattr(config, name, box / "home" / name[:-4].lower())
config.AI_DIR = box / "home"; config.DATA_DIR = box / "home" / "data"; config.model_folders = lambda: [config.MODELS_DIR, box / "shared"]
for file, many in (("models/a.gguf", 3000000), ("pictures/1.png", 90000), ("projects/game/index.html", 4000), ("data/talks/1.json", 2000), ("apps/llama.cpp/a.exe", 700000), ("../shared/b.gguf", 1500000)):
    (box / "home" / file).parent.mkdir(parents=True, exist_ok=True); (box / "home" / file).write_bytes(b"x" * many)
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
import uninstall
begun = []
uninstall.begin = lambda kinds: begun.append(list(kinds))
harness = Harness(box / "h.db", port=0)
harness.store.set_settings({"toured": True, "simple": True, "picked": True})
harness.centre.copilot.on = lambda: False
harness.start()
class Site: origin = f"http://{harness.centre.address}"
browser = _Browser(Site.origin, (1100, 860)); tab = _Tab(browser, PageResult(), Site)
js = lambda code: tab.evaluate(code, 30)
def until(code):
    for _ in range(200):
        if js(code): return True
        tab.pump(0.1)
    raise AssertionError(code + js("document.querySelector('#sheet').innerText"))
press = lambda word: until("(() => { const b = [...document.querySelectorAll('#sheet button')].find((b) => b.textContent.startsWith(%s)); if (b) b.click(); return Boolean(b); })()" % json.dumps(word))
text = lambda: js("document.querySelector('#sheet').innerText")
look = lambda n: len(sys.argv) > 2 and tab.screenshot(Path(sys.argv[2] + n + ".png"))
said = {}
try:
    tab.open(harness.centre.launch_address())
    until("Boolean(document.querySelector('.talk-main'))")
    js("import('/js/sheets.js').then((m) => m.settingsSheet())")
    until("Boolean(document.querySelector('.more-settings summary'))"); js("document.querySelector('.more-settings').open = true"); press("Uninstall")
    until("document.querySelector('#sheet').innerText.includes('leaves it alone')")      # this copy is none of the installer's
    uninstall.ours = lambda top: True
    js("import('/js/sheets.js').then((m) => m.settingsSheet())"); press("Uninstall")
    until("document.querySelectorAll('[data-thing]').length === 6")
    said["ticked"] = js("[...document.querySelectorAll('[data-thing]')].filter((b) => b.checked).map((b) => b.dataset.thing)"); said["first"] = text(); look("1")
    js("['models', 'chats'].forEach((n) => document.querySelector(`[data-thing=${n}]`).click())"); press("Go on"); tab.pump(0.3)
    said["sure"] = text(); look("2")
    press("Back"); js("document.querySelector('[data-thing=models]').click()"); press("Go on"); said["before"] = list(begun)
    press("Remove Curlicue"); until("document.querySelector('#sheet').innerText.includes('closes now')"); tab.pump(0.3)
    said["begun"], said["leaving"], said["there"] = begun, [harness.leaving, harness.again.is_set()], sorted(p.name for p in box.rglob("*") if p.suffix in (".gguf", ".png", ".exe"))
finally:
    browser.close(); harness.stop()
print("SAID" + json.dumps(said))
"""


class InTheWindow(unittest.TestCase):
    def test_it_asks_twice_and_says_what_goes(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box:
            shot = [os.environ["SHOT"] + "/uninstall"] if os.environ.get("SHOT") else []
            done = subprocess.run([sys.executable, "-c", PAGE, box, *shot], cwd=config.PROJECT_DIR, capture_output=True, text=True, encoding="utf-8", timeout=110, env={**os.environ, "CURLICUE_DATA": box + "\\first", "PYTHONIOENCODING": "utf-8"}, creationflags=subprocess.CREATE_NO_WINDOW)
        self.assertIn("SAID", done.stdout, done.stderr[-1500:])
        said = json.loads(done.stdout.split("SAID")[1])
        self.assertEqual(said["ticked"], ["engines"])         # nothing of the user's is ticked beforehand
        self.assertNotIn("false", said["sure"] + said["first"])
        goes, stays = said["sure"].split("This stays on your computer")
        for word in ("Are you sure", "for good", "All models", "All chats", "The engines"):
            self.assertIn(word, goes)
        for word in ("All projects", "All images", "Models in another folder"):
            self.assertIn(word, stays)
        self.assertEqual((said["before"], [sorted(b) for b in said["begun"]], said["leaving"]), ([], [["chats", "engines"]], [True, True]))
        self.assertEqual(said["there"], ["1.png", "a.exe", "a.gguf", "b.gguf"])      # the app deletes nothing itself


if __name__ == "__main__":
    unittest.main()
