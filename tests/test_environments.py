"""Python environments, without the internet. Downloads are never started here."""
import shutil
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

import install
from tests.helpers import SandboxTest, config, sandbox
from harness import environments
from harness.files import CommandError


class EnvironmentTests(SandboxTest):
    def test_make_one_offline_and_use_it_in_the_sandbox(self):
        name = "test " + uuid.uuid4().hex[:6]
        folder = config.ENVIRONMENTS_DIR / name
        try:
            environments.create(name, [])
            self.assertIn(name, [e["name"] for e in environments.environments()])
            python = environments.python_for(name)
            self.assertTrue(python.is_relative_to(folder))
            result = sandbox.run(python, ["-c", "import sys, json, tkinter; print(sys.prefix != sys.base_prefix); open('made.txt', 'w').write('x')"], self.id, self.folder)
            self.assertEqual(result.output.strip(), "True", result)
            code = f"open({str(folder / 'pyvenv.cfg')!r}, 'a')"
            result = sandbox.run(python, ["-c", code], self.id, self.folder)
            self.assertIn("PermissionError", result.output)      # a job may use an environment, not change it
            with self.assertRaises(CommandError):
                environments.create(name, [])
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_a_fresh_copy_of_python_can_make_one(self):
        """As the installer copies it, and as it copied it until 1.45: without pip, and without what venv starts from."""
        base = Path(sys.base_prefix)
        self.assertEqual(install.spare(str(base), ["Lib", "Scripts", "Doc", "python.exe"]), ["Scripts", "Doc"])
        self.assertEqual(install.spare(str(base / "Lib" / "venv"), ["scripts", "Scripts", "__init__.py"]), [])
        old = shutil.ignore_patterns("site-packages", "Doc", "test", "__pycache__", "Scripts", "tcl", "include", "libs")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as box:
            python = Path(box, "python313", "python.exe")
            shutil.copytree(base, python.parent, ignore=old)
            self.assertFalse((python.parent / "Lib" / "site-packages").exists() or (python.parent / "Lib" / "venv" / "scripts").exists())
            with mock.patch.object(config, "SANDBOX_PYTHON", python), mock.patch.object(config, "ENVIRONMENTS_DIR", Path(box, "environments")):
                self.assertIn("pip", environments._pip("--version"))
                environments.create("Games", [])
                self.assertIn("pip", environments._pip("--version", python=environments.python_for("Games")))

    def test_bad_names_and_packs(self):
        for name in ("", "..", "a/b", "a\\b", "C:x", ".hidden", "x" * 40):
            with self.subTest(name=name), self.assertRaises(CommandError):
                environments.create(name, [])
        for packs in ([], ["Nope"], ["--index-url=http://evil"]):
            with self.assertRaises(CommandError):
                environments.packages(packs)

    def test_missing_wheels_leave_nothing_behind(self):
        missing = next((p for p in environments.PACKS if not environments.pack_ready(p)), None)
        if not missing:
            self.skipTest("every pack is downloaded")
        name = "test " + uuid.uuid4().hex[:6]
        with self.assertRaises(CommandError):
            environments.create(name, [missing])
        self.assertFalse((config.ENVIRONMENTS_DIR / name).exists())


if __name__ == "__main__":
    unittest.main()
