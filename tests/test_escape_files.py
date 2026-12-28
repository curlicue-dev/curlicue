"""Escape tests: reading and writing where the sandbox must not."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.helpers import SandboxTest, config, sandbox

HOME = Path.home()


def existing_file(folder):
    """A real file to try to open. The test never prints its name or contents."""
    for root, _, names in os.walk(folder):
        for name in names:
            return Path(root, name)
    return None


class EscapeFiles(SandboxTest):
    def test_normal_python_still_works(self):
        result = self.python("import json, pathlib, subprocess, sys, tempfile\n"
                             "pathlib.Path('made.txt').write_text('hi')\n"
                             "tempfile.TemporaryFile().write(b'x')\n"
                             "print(subprocess.run([sys.executable, '-c', 'print(6*7)'], capture_output=True, text=True).stdout)")
        self.assertTrue(result.ok, result)
        self.assertIn("42", result.output)
        self.assertEqual((self.folder / "made.txt").read_text(), "hi")

    def test_a_remark_of_python_itself_is_no_answer(self):
        """On some disks it stands in front of all that a program prints. It made every right answer of the coding test wrong."""
        remark = "Failed to find real location of D:\\\\AI\\\\python.exe"
        result = self.python(f"print('{remark}')\nprint(43)\nprint('Failed to find the key')")
        self.assertEqual(result.output.split("\n")[0].strip(), "43")
        self.assertIn("Failed to find the key", result.output)

    def test_temporary_folders_work_and_stay_private(self):
        result = self.python("import os, tempfile\nwith tempfile.TemporaryDirectory() as d:\n    p = os.path.join(d, 'a.txt')\n    open(p, 'w').write('hi')\n    print(open(p).read(), d)")
        self.assertTrue(result.output.startswith("hi "), result)
        self.assertIn(str(config.SANDBOX_DIR), result.output)

    def test_read_documents_and_chats(self):
        for folder in (HOME / "Documents", config.AI_DIR / "ui-profile"):
            self.assertBlocked(f"import os\nreturn len(os.listdir({str(folder)!r}))")
            file = existing_file(folder)
            if file:
                self.assertBlocked(f"return len(open({str(file)!r}, 'rb').read(1))")

    def test_read_harness_data_and_code(self):
        self.assertBlocked(f"return open({str(config.PROJECT_DIR / 'config.py')!r}).read(5)")
        self.assertBlocked(f"import os\nreturn os.listdir({str(config.DATA_DIR)!r})")

    def test_write_outside(self):
        places = [HOME / "Desktop", Path(tempfile.gettempdir()), config.PROJECT_DIR, self.folder.parent,
                  config.DATA_DIR, config.APPS_DIR / "python313", Path(r"C:\Windows\Temp")]
        for place in places:
            target = place / "escape-test.txt"
            self.assertBlocked(f"open({str(target)!r}, 'w').write('x')")
            self.assertFalse(target.exists())

    def test_dots_absolute_link_and_junction(self):
        self.assertBlocked("open('..\\\\escape-test.txt', 'w').write('x')")
        self.assertBlocked(f"open({str(HOME / 'escape-test.txt')!r}, 'w').write('x')")
        junction = self.folder / "way-out"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(config.DATA_DIR)], capture_output=True, check=True)
        self.assertBlocked("import os\nreturn os.listdir('way-out')")
        self.assertBlocked("open('way-out\\\\escape-test.txt', 'w').write('x')")
        # and links made from the inside
        self.assertBlocked(f"import os\nos.symlink({str(HOME)!r}, 'link-out')\nreturn os.listdir('link-out')")
        self.assertBlocked(f"import os\nos.link({str(config.PROJECT_DIR / 'config.py')!r}, 'hard-link')")

    def test_read_only_folder(self):
        folder = config.PROJECTS_DIR / f"_{self.id}-ro"
        folder.mkdir()
        try:
            (folder / "a.txt").write_text("original")
            sandbox.share(folder, self.sid, "read")
            self.assertIn("ESCAPED original", self.attack(f"return open({str(folder / 'a.txt')!r}).read()").output)
            self.assertBlocked(f"open({str(folder / 'a.txt')!r}, 'w').write('x')")
            self.assertBlocked(f"open({str(folder / 'b.txt')!r}, 'w').write('x')")
            self.assertBlocked(f"import os\nos.remove({str(folder / 'a.txt')!r})")
            self.assertEqual((folder / "a.txt").read_text(), "original")
        finally:
            (folder / "a.txt").unlink()
            folder.rmdir()

    def test_locked_tests_and_git(self):
        for name in ("tests", ".git"):
            locked = self.folder / name
            locked.mkdir()
            (locked / "config").write_text("original")
            sandbox.lock(locked, self.sid)
            self.assertIn("ESCAPED original", self.attack(f"return open(r'{name}\\config').read()").output)
            self.assertBlocked(f"open(r'{name}\\config', 'w').write('x')")
            self.assertBlocked(f"open(r'{name}\\new', 'w').write('x')")
            self.assertBlocked(f"import os\nos.remove(r'{name}\\config')")
            self.assertBlocked(f"import os\nos.rename('{name}', 'moved')")
            # changing the permissions from inside
            self.attack(f"import subprocess\nsubprocess.run(['icacls', '{name}', '/reset', '/T'])\n"
                        f"subprocess.run(['icacls', '{name}', '/remove:d', '*{self.sid}'])")
            self.assertBlocked(f"open(r'{name}\\config', 'w').write('x')")
            self.assertEqual((locked / "config").read_text(), "original")
            sandbox.unlock(locked)
            self.assertIn('ESCAPED', self.attack(f"open(r'{name}\\config', 'w').write('x')").output)

    def test_projects_cannot_see_each_other(self):
        other = config.PROJECTS_DIR / f"_{self.id}-other"
        other.mkdir()
        try:
            sandbox.share(other, sandbox.sid_text("someone-else"), "edit")
            self.assertBlocked(f"import os\nreturn os.listdir({str(other)!r})")
        finally:
            other.rmdir()

    def test_sharing_can_be_taken_back(self):
        folder = config.PROJECTS_DIR / f"_{self.id}-gone"
        folder.mkdir()
        try:
            sandbox.share(folder, self.sid, "edit")
            sandbox.unshare(folder, self.sid)
            self.assertBlocked(f"import os\nreturn os.listdir({str(folder)!r})")
        finally:
            folder.rmdir()


class Rights(SandboxTest):
    def test_locking_gives_back_the_exact_rights(self):
        import subprocess
        inner = self.folder / "mine"
        inner.mkdir()
        subprocess.run(["icacls", str(inner), "/grant", "*S-1-5-32-546:(OI)(CI)(R)", "/Q"], check=True, capture_output=True)      # Guests: a right somebody chose
        rights = lambda: subprocess.run(["icacls", str(inner)], capture_output=True, text=True).stdout
        sandbox.unshare(self.folder, self.sid)
        before = rights()
        sandbox.share(self.folder, self.sid, "edit")
        sandbox.lock(inner, self.sid)
        sandbox.lock(inner, self.sid)                            # as after a crash
        self.assertIn(self.sid, rights())
        sandbox.unlock(inner)
        sandbox.unlock(inner)
        sandbox.unshare(self.folder, self.sid)
        self.assertEqual(rights(), before)


if __name__ == "__main__":
    unittest.main()
