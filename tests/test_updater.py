"""The updater, with a server and two computers that are only folders."""
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import config
from harness.updater import Updater

GOOD = 'print("This version starts.")\n'


def git(folder, *words):
    return subprocess.run([str(config.GIT), "-c", "user.name=T", "-c", "user.email=t@example.com", *words], cwd=folder, capture_output=True, text=True, check=True).stdout.strip()


@unittest.skipUnless(config.GIT.exists(), "needs git")
class Updates(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.addCleanup(lambda: [os.chmod(p, stat.S_IWRITE) for p in Path(holder.name).rglob("*") if p.is_file()])
        self.home = Path(holder.name)
        git(self.home, "init", "-q", "--bare", "server")
        git(self.home, "init", "-q", "-b", "main", "one")
        self.one, self.two = self.home / "one", self.home / "two"
        git(self.one, "remote", "add", "origin", str(self.home / "server"))
        self.publish("first", GOOD)
        git(self.home, "clone", "-q", "-b", "stable", str(self.home / "server"), "two")
        (self.home / "data").mkdir()
        self.said = []
        self.updater = Updater(self.two, self.home / "data", self.said.append, self.home / "machine.toml")

    def publish(self, words, text, **more):
        (self.one / "main.py").write_text(text, "utf-8")
        for name, content in more.items():
            (self.one / f"{name}.txt").write_text(content, "utf-8")
        git(self.one, "add", "-A")
        git(self.one, "commit", "-q", "-m", words)
        git(self.one, "push", "-q", "origin", "HEAD:main", "HEAD:stable")
        return git(self.one, "rev-parse", "HEAD")

    def here(self):
        return git(self.two, "rev-parse", "HEAD")

    def test_a_new_version_arrives(self):
        self.assertEqual(self.updater.check(), "current")
        self.assertFalse(self.updater.install())
        new = self.publish("Better toys", GOOD, note="hello")
        self.assertEqual((self.updater.check(), self.updater.state["news"]), ("ready", ["Better toys"]))
        self.assertNotEqual(self.here(), new)                                    # only tried out so far
        self.assertIn("trying", [m["state"] for m in self.said])
        self.assertTrue(Updater(self.two, self.home / "data").install())         # the next start
        self.assertEqual((self.here(), (self.two / "note.txt").read_text()), (new, "hello"))
        self.assertFalse(self.updater.install())
        self.assertFalse(self.updater.trial.exists())
        self.assertEqual(git(self.two, "worktree", "list").count("\n"), 0)

    def test_a_version_that_does_not_start_is_skipped(self):
        old = self.here()
        self.publish("Oops", "this is not python\n")
        self.assertEqual((self.updater.check(), self.updater.check()), ("broken", "broken"))
        self.assertEqual((self.updater.install(), self.here()), (False, old))
        self.assertIn("Error", self.updater._saved()["why"])
        fixed = self.publish("Fixed", GOOD)
        self.assertEqual((self.updater.check(), self.updater.install(), self.here()), ("ready", True, fixed))

    def test_own_work_is_never_touched(self):
        self.publish("New", GOOD, note="theirs")
        (self.two / "main.py").write_text("mine\n", "utf-8")
        self.assertEqual((self.updater.check(), self.updater.install()), ("changed", False))
        self.assertEqual((self.two / "main.py").read_text(), "mine\n")
        git(self.two, "commit", "-qam", "Mine")                                  # two ways that went apart
        self.assertEqual((self.updater.check(), self.updater.install()), ("current", False))

    def test_changes_after_the_trial_stop_the_installing(self):
        self.publish("New", GOOD, note="theirs")
        self.assertEqual(self.updater.check(), "ready")
        (self.two / "main.py").write_text("mine\n", "utf-8")
        self.assertFalse(self.updater.install())

    def test_the_trial_gets_its_own_data_folder(self):
        self.publish("Look", 'import os\nfrom pathlib import Path\nassert Path(os.environ["CURLICUE_DATA"]).is_dir() and "harness-data" not in os.environ["CURLICUE_DATA"]\n' + GOOD)
        self.assertEqual(self.updater.check(), "ready")

    def test_without_a_connection_or_git(self):
        git(self.two, "remote", "set-url", "origin", str(self.home / "nowhere"))
        self.assertEqual(self.updater.check(), "failed")
        self.assertTrue(self.updater.state["problem"])
        self.assertEqual(Updater(self.home, self.home / "data").check(), "off")


if __name__ == "__main__":
    unittest.main()
