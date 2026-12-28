"""Taking Curlicue off a computer: only an installed copy, only the program, and nothing else beside it."""
import secrets
import subprocess
import tempfile
import time
import unittest
import winreg
from pathlib import Path

import tests.helpers                                        # noqa: F401  (sets the import path)
import uninstall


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


if __name__ == "__main__":
    unittest.main()
