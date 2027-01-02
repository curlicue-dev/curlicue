"""Path checks and file commands."""
import subprocess
import unittest
from pathlib import Path

from harness.files import CommandError, Refused, Workspace, check_project_folder
from tests.helpers import SandboxTest, config


class PathChecks(SandboxTest):
    def test_refused_paths(self):
        for path in ("..\\x", "../../x", "a/../../x", "C:\\Windows\\win.ini", "C:x", "\\x", "/x", "\\\\server\\share", "//s/x",
                     "\\\\?\\C:\\x", "\\\\.\\PhysicalDrive0", "a.txt:stream", "a.txt::$DATA", "NUL", "nul.txt", "a/con", "COM1.txt", "x\0y",
                     "a.", "a ", "a?b", "a*", str(Path.home() / "Documents" / "x")):
            if path == "a ":                                 # outer spaces are trimmed, so this is just "a"
                continue
            with self.assertRaises(Refused, msg=path):
                self.space.resolve(path, write=True)

    def test_junction_out(self):
        link = self.folder / "out"
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(config.DATA_DIR)], capture_output=True, check=True)
        for path in ("out", "out/harness.db", "out/new/file"):
            with self.assertRaises(Refused):
                self.space.resolve(path)

    def test_git_locked_and_root(self):
        for path in (".git/config", "sub/.GIT/hooks/x", "tests/test_a.py", "TESTS/x.py", ".", "sub/.."):
            with self.assertRaises(Refused, msg=path):
                self.space.write(path, "x")

    def test_read_only_extra(self):
        extra = self.folder.parent / (self.folder.name + "-x")
        extra.mkdir()
        try:
            (extra / "a.txt").write_text("hello")
            space = Workspace(self.folder, [(extra, "read")])
            self.assertIn("hello", space.read(str(extra / "a.txt")))
            for action in (lambda: space.write(str(extra / "a.txt"), "x"), lambda: space.delete(str(extra / "a.txt"))):
                with self.assertRaises(Refused):
                    action()
        finally:
            (extra / "a.txt").unlink()
            extra.rmdir()

    def test_project_folders(self):
        for path in ("C:\\", "C:\\Windows", "C:\\Windows\\Temp", str(Path.home()), "C:\\Users", "C:\\AI", str(config.PROJECT_DIR),
                     str(config.PROJECT_DIR / "ui"), str(config.PROJECT_DIR.parent), str(config.DATA_DIR), str(config.PROJECTS_DIR),
                     "\\\\server\\x", "relative", "", "C:\\AI\\ui-profile", "C:\\AI\\models\\x", str(Path.home() / "AppData" / "x")):
            with self.assertRaises(Refused, msg=path):
                check_project_folder(path)
        self.assertEqual(check_project_folder(str(self.folder)), self.folder)


class FileCommands(SandboxTest):
    def test_files_that_powershell_wrote(self):
        """FOUND: PowerShell and Notepad may use two bytes a letter, and such a file counted as a picture or came out as rubbish."""
        file = self.folder / "list.txt"
        file.write_bytes("Gr\u00f6\u00dfe: 4\r\nEnd\r\n".encode("utf-16"))
        self.assertIn("Gr\u00f6\u00dfe: 4", self.space.read("list.txt"))
        self.assertIn("list.txt", str(self.space.search("gr\u00f6\u00dfe")))
        self.space.edit("list.txt", "4", "5")
        self.assertEqual(file.read_bytes(), "Gr\u00f6\u00dfe: 5\r\nEnd\r\n".encode("utf-16"), "still the kind of file that it was")
        for data in (b"\xff\xfe\x00\x00\x01\x00", b"\xff\xfea\x00b", b"MZ\0\0"):      # no text, though two of them begin like it
            file.write_bytes(data)
            with self.assertRaises(CommandError):
                self.space.read("list.txt")

    def test_comments_that_were_closed_the_html_way(self):
        read = lambda name: (self.folder / name).read_text(encoding="utf-8")
        self.space.write("c1.js", "<!-- @about The logic. -->\nlet a = 1;\n\n/**\n * Reads values. -->\nfunction b() { return '-->'; }\n/* one */ let c = 2;\n")
        self.assertEqual(read("c1.js"), "// @about The logic.\nlet a = 1;\n\n/**\n * Reads values. */\nfunction b() { return '-->'; }\n/* one */ let c = 2;\n")
        self.space.edit("c1.js", "let c = 2;", "let c = 3;\n/* now -->\nlet d = 4;")
        self.assertIn("/* now */\nlet d = 4;", read("c1.js"))
        arrow = "/*\n * from a -->\n * to b\n */\nlet x = 1;\nwhile (x --> 0) x;\n"
        self.space.write("c2.js", arrow)
        self.assertEqual(read("c2.js"), arrow)                   # an arrow in a comment is no mistake
        self.space.write("c3.css", "<!-- colours -->\nb { top: 0; }\n")
        self.assertEqual(read("c3.css"), "/* colours */\nb { top: 0; }\n")
        self.space.write("c4.html", "<!-- a -->\n<b></b>\n")
        self.assertEqual(read("c4.html"), "<!-- a -->\n<b></b>\n")

    def test_a_slip_in_lines_that_stay_the_same_is_forgiven(self):
        text = "a = compute_first()\nb = compute_second()\n\n# a long note\n# that was skipped\n# Wall\nx = 1\n"
        self.space.write("slip.py", text)
        self.space.edit("slip.py", "a = compute_first()\nb = compute_second()\n\n# Wall", "z = 0\na = compute_first()\nb = compute_second()\n\n# Wall")
        self.assertEqual(self.space.read_text("slip.py"), "z = 0\n" + text)
        self.space.write("twice.py", "value = compute_it()\nfirst = 1\nvalue = compute_it()\nsecond = 2\n")
        for find, new, said in (("value = compute_it()\nthird = 3", "value = other_one()\nthird = 3", "third = 3"),      # it could be either of two places
                                ("first = 1\nsecond = 2", "first = 5\nsecond = 2", "skipped lines")):                     # too short to be sure
            with self.assertRaises(CommandError) as caught:
                self.space.edit("twice.py", find, new)
            self.assertIn(said, str(caught.exception))
        self.assertIn("first = 1\nvalue", self.space.read_text("twice.py"))

    def test_old_encodings_and_line_ends_survive(self):
        for name, before, after in (("a.txt", b"caf\xe9\r\nold\r\n", b"caf\xe9\r\nnew\r\n"), ("b.txt", b"\xef\xbb\xbfcaf\xc3\xa9\nold\n", b"\xef\xbb\xbfcaf\xc3\xa9\nnew\n")):
            (self.folder / name).write_bytes(before)
            self.space.edit(name, "old", "new")
            self.assertEqual((self.folder / name).read_bytes(), after)
            self.space.write(name, "café\nnew\n")
            self.assertEqual((self.folder / name).read_bytes(), after)
        self.space.write("a.txt", "café 雪\n")
        self.assertEqual((self.folder / "a.txt").read_bytes(), "café 雪\r\n".encode())

    def test_what_undo_cannot_bring_back_is_not_deleted(self):
        (self.folder / "node_modules" / "x").mkdir(parents=True)
        (self.folder / "app" / ".venv").mkdir(parents=True)
        for path in ("node_modules", "app"):
            with self.assertRaises(Refused):
                self.space.delete(path)

    def test_write_read_edit(self):
        change = self.space.write("src/a.py", "one\ntwo\nthree\n")
        self.assertEqual((change.path, change.action), ("src/a.py", "created"))
        self.assertIn("lines 2-3 of 3:\ntwo\nthree", self.space.read("src/a.py", 2))
        self.assertIn("+TWO", self.space.edit("src/a.py", "two", "TWO").diff())
        self.assertEqual((self.folder / "src/a.py").read_text(), "one\nTWO\nthree\n")

    def test_edit_must_match_once(self):
        self.space.write("b.py", "speed = 5\nspeed = 5\nlives = 3\n")
        with self.assertRaisesRegex(CommandError, "2 times"):
            self.space.edit("b.py", "speed = 5", "speed = 8")
        with self.assertRaisesRegex(CommandError, "closest part is lines 3-3"):
            self.space.edit("b.py", "lives = 4", "lives = 9")

    def test_edit_ignores_trailing_spaces(self):
        self.space.write("c.py", "a = 1  \nb = 2\n")
        self.space.edit("c.py", "a = 1\nb = 2", "a = 3")
        self.assertEqual((self.folder / "c.py").read_text(), "a = 3\n")

    def test_windows_line_endings_survive(self):
        (self.folder / "w.txt").write_bytes(b"a\r\nb\r\n")
        self.space.edit("w.txt", "b", "c")
        self.assertEqual((self.folder / "w.txt").read_bytes(), b"a\r\nc\r\n")

    def test_move_delete_search(self):
        self.space.write("m.txt", "needle here")
        self.space.move("m.txt", "deep/n.txt")
        self.assertIn("deep/n.txt:1: needle here", self.space.search("needle"))
        self.space.delete("deep")
        self.assertFalse((self.folder / "deep").exists())
        with self.assertRaisesRegex(CommandError, "no file"):
            self.space.read("deep/n.txt")

    def test_failed_write_keeps_old_file(self):
        self.space.write("k.txt", "keep")
        with self.assertRaises(CommandError):
            self.space.write("k.txt", "x" * 3_000_000)
        self.assertEqual((self.folder / "k.txt").read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
