"""The installer: which files it picks, and that it accepts only what GitHub's fingerprint says. No network."""
import contextlib
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import install
from setup_window import OPEN, STEPS, Story, rounded
from tools import same


def release(tag, *names):
    return {"tag_name": tag, "assets": [{"name": n} for n in names]}


class Installing(unittest.TestCase):
    def test_the_right_build_is_chosen(self):
        full = ["llama-b9-bin-win-cpu-x64.zip", "llama-b9-bin-win-vulkan-x64.zip", "llama-b9-bin-win-vulkan-arm64.zip", "llama-b9-bin-win-rocm-10.0-x64.zip",
                "llama-b9-bin-win-cuda-12.4-x64.zip", "llama-b9-bin-win-cuda-13.5-x64.zip", "cudart-llama-bin-win-cuda-12.4-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip"]
        releases = [release("b10", "llama-b10-bin-win-cpu-x64.zip"), release("b9", *full)]      # the newest is not finished yet
        for kind, wanted in (("", [full[1]]), ("--amd", [full[3]]), ("--nvidia", [full[5], full[7]])):
            tag, files = install.choose(releases, kind)
            self.assertEqual((tag, [f["name"] for f in files]), ("b9", wanted))
        with self.assertRaises(SystemExit):
            install.choose(releases[:1], "")

    def test_a_changed_download_is_refused(self):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr("build/llama-server.exe", "x")
        data = packed.getvalue()
        asset = {"name": "a.zip", "size": len(data), "browser_download_url": "https://example.com/a.zip", "digest": f"sha256:{hashlib.sha256(data).hexdigest()}"}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(install, "ask", side_effect=lambda _: io.BytesIO(data)):
            install.fetch(asset, Path(folder))
            self.assertTrue((Path(folder) / "unpacked" / "build" / "llama-server.exe").exists())
            for digest in ("sha256:0", None):
                with self.assertRaises(SystemExit):
                    install.fetch({**asset, "digest": digest}, Path(folder))

    def test_what_github_built_is_compared_file_by_file(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            def pack(place, level=9, **files):
                (Path(folder) / place).mkdir(exist_ok=True)
                with zipfile.ZipFile(Path(folder) / place / "app.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=level) as z:
                    for name, text in files.items():
                        z.writestr(name, text)
                return Path(folder) / place
            one = pack("one", a="1" * 500, b="2")
            self.assertEqual(same.compare(one, pack("two", 1, b="2", a="1" * 500)), [])       # packed at another time, and less tightly
            self.assertEqual(len(same.compare(one, pack("three", a="1", c="2"))), 3)            # another one, one too few, one too many
            (Path(folder) / "empty").mkdir()
            self.assertTrue(same.compare(one, Path(folder) / "empty"))
            self.assertTrue(same.compare(Path(folder) / "empty", Path(folder) / "empty"))

    def test_a_packed_copy_moves_in_and_a_newer_one_goes_over_it(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / "unpacked", Path(folder) / "place"
            for name in ("app/main.py", "app/ui/old.js", "python/python.exe"):
                (source / name).parent.mkdir(parents=True, exist_ok=True)
                (source / name).write_text("1")
            program, script = install.settle(source, target)
            self.assertEqual((program, script), (target / "python" / "python.exe", target / "app" / "install.py"))
            for name in ("machine.toml", "linked.json"):
                (target / "app" / name).write_text("mine")
            (source / "app" / "main.py").write_text("2")
            (source / "app" / "ui" / "old.js").unlink()
            install.settle(source, target)
            self.assertEqual((target / "app" / "main.py").read_text(), "2")
            self.assertFalse((target / "app" / "ui" / "old.js").exists())
            self.assertEqual([(target / "app" / n).read_text() for n in ("machine.toml", "linked.json")], ["mine", "mine"])
            (target / "outside.txt").write_text("x")
            (target / "files.json").write_text('["../outside.txt", "main.py"]')
            install.settle(source, target)
            self.assertTrue((target / "outside.txt").exists())

    def test_the_window_understands_the_installer(self):
        story, before = Story(), 0
        for line in ("Copying Curlicue to X", "Making the Python environment", "Downloading llama.cpp b9:", "@part 0.5", "@part 1.0", "Installing Git", "Trying out the app", "Ready. Open Curlicue from the Start menu."):
            story.hear(line + "\n")
            self.assertGreaterEqual(story.part, before, line)
            before = story.part
        self.assertEqual((story.part, story.ready), (1.0, False))
        story.hear(f"@ask {OPEN}\n")
        self.assertTrue(story.ready and OPEN in Path(install.__file__).read_text("utf-8"))
        for start, _, _ in STEPS:                                # what the window waits for is really said
            self.assertIn(start, Path(install.__file__).read_text("utf-8"))
        story.end(1)
        self.assertEqual((story.words, story.question, story.ready), ("That did not work", "", False))

    def test_round_corners(self):
        rows = rounded(60, 20, 8, "#d9c7a3", "#ffffff", "#000000")
        self.assertEqual((len(rows), {len(r) for r in rows}), (20, {60}))
        self.assertEqual((rows[0][0], rows[10][30], rows[0][30]), ("#000000", "#d9c7a3", "#ffffff"))
        self.assertEqual(rows[3], rows[3][::-1])

    def test_questions_for_the_window(self):
        with mock.patch.object(install, "WINDOW", True), mock.patch("builtins.print") as said, mock.patch("builtins.input", side_effect=["y", "n", EOFError]):
            self.assertEqual([install.agreed("Sure?") for _ in range(3)], [True, False, False])
        said.assert_called_with("@ask Sure?")

    def test_where_it_goes(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(install.os.environ, {"LOCALAPPDATA": folder}):
            folder = Path(folder).resolve()
            own = folder / "Elsewhere" / "Curlicue"
            self.assertEqual(install.place(), install.usual())
            install.remember(install.usual())
            self.assertFalse(install._note().exists())           # nothing to remember about the usual place
            install.remember(own)
            self.assertEqual(install.place(), install.usual())   # it was deleted, or never finished
            (own / "app").mkdir(parents=True)
            (own / "app" / "main.py").write_text("x")
            self.assertEqual(install.place(), own)               # the next version goes over it
            (folder / "full").mkdir()
            (folder / "full" / "holiday.jpg").write_text("x")
            self.assertEqual([install.inside(p) for p in (folder / "full", folder / "new", own)], [folder / "full" / "Curlicue", folder / "new", own])
            self.assertEqual(install.suits(own), "")
            for bad in ("some/folder", r"\\server\share\x", str(install.HOME.parent / "x")):
                self.assertTrue(install.suits(bad), bad)
            with mock.patch.object(install, "file_system", return_value="exFAT"):
                self.assertIn("NTFS", install.suits(own))
            with mock.patch.object(install.tempfile, "TemporaryFile", side_effect=PermissionError):
                self.assertIn("does not let", install.suits(own))

    def test_the_folders_reach_the_installer(self):
        with mock.patch.object(install.sys, "argv", ["install.py", "--packed", r"--place=D:\My = apps\Curlicue"]):
            self.assertEqual((install.option("place"), install.option("home")), (r"D:\My = apps\Curlicue", ""))

    def test_the_disk_with_room_is_chosen(self):
        gb = 2**30
        for disks, wanted in (({"C:\\": 200 * gb, "D:\\": 900 * gb}, "C:\\"), ({"C:\\": 30 * gb, "D:\\": 900 * gb}, "D:\\"), ({"C:\\": 30 * gb, "D:\\": 40 * gb}, "C:\\"), ({"C:\\": 5 * gb}, "C:\\")):
            self.assertEqual(install.choose_home(disks), Path(wanted) / "Curlicue")

    def test_the_file_to_send_holds_only_what_git_has(self):
        from tools import pack
        app, runtime = io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(app, "w") as z:
            z.writestr("install.py", "x")
        with zipfile.ZipFile(runtime, "w") as z:
            for name in ("python.exe", "Lib/os.py", "Doc/big.html", "libs/python.lib"):
                z.writestr(name, "x")
        said = lambda words, **_: mock.Mock(stdout=b"" if "status" in words else app.getvalue())
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(pack.subprocess, "run", side_effect=said):
            made = pack.build(folder, io.BytesIO(runtime.getvalue()))
            with zipfile.ZipFile(made.with_name(made.name.replace("-windows", "-update"))) as z:
                self.assertEqual(z.namelist(), ["app/install.py"])
            with zipfile.ZipFile(made) as z:
                names = {n.split("/", 1)[1] for n in z.namelist()}
                self.assertEqual(names, {"START HERE.txt", "Install Curlicue.cmd", "app/install.py", "python/python.exe", "python/Lib/os.py"})
                start = z.read(next(n for n in z.namelist() if n.endswith(".cmd")))
                self.assertIn(b"\r\n", start)
            with mock.patch.object(pack.subprocess, "run", return_value=mock.Mock(stdout=b" M main.py")), self.assertRaises(SystemExit):
                pack.build(folder, io.BytesIO())


if __name__ == "__main__":
    unittest.main()
