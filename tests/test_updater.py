"""The updater, with a server and two computers that are only folders."""
import hashlib
import io
import json
import os
import stat
import subprocess
import tempfile
import time
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

import config
from harness import updater
from harness import updater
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

    def test_it_keeps_looking_by_itself(self):
        clock, looks, answers = [1e6], [], ["failed", ValueError("odd"), "current", "current", "current"]

        def check():
            looks.append(clock[0])
            answer = answers.pop(0) if answers else "current"
            if isinstance(answer, Exception):
                raise answer
            self.updater.state = {**self.updater.state, "state": answer, "checked": clock[0]}

        def after(seconds, count):
            clock[0] += seconds
            time.sleep(0.15)
            self.assertEqual(len(looks), count, f"{seconds} seconds later")
        self.updater.check = check
        with mock.patch.object(updater.time, "time", lambda: clock[0]):
            self.updater.watch(lambda: len(looks) < 5, pause=0.01)
            after(0, 1)                                          # at the start, which did not work
            after(60, 1)
            after(70, 2)                                         # so again after two minutes. A strange answer does not end it
            after(130, 3)
            after(1000, 3)
            after(900, 4)                                        # then every half hour
            self.updater.state["checked"] = clock[0]
            self.updater.soon()
            after(0, 4)                                          # it was just done
            after(300, 4)
            self.updater.soon()
            after(0, 5)                                          # the window was opened again

    def test_a_ready_version_stays_on_show_while_it_looks(self):
        self.publish("Better toys", GOOD, note="hello")
        self.updater.check()
        self.said.clear()
        self.updater.check()
        self.assertEqual({m["state"] for m in self.said}, {"ready"})

    def test_several_versions_come_at_once(self):
        first = self.publish("One", GOOD, one="1")
        self.updater.check()
        self.publish("Two", GOOD, two="2")
        last = self.publish("Three", GOOD, three="3")
        self.assertEqual((self.updater.check(), self.updater.state["news"]), ("ready", ["Three", "Two", "One"]))
        self.assertTrue(self.updater.install())
        self.assertEqual(self.here(), last)
        self.assertNotEqual(first, last)

    def test_a_ready_version_stays_good_when_a_newer_one_is_broken_or_not_tried_yet(self):
        good = self.publish("One", GOOD, one="1")
        self.updater.check()
        self.publish("Two", "this is not python\n")
        git(self.two, "fetch", "-q", "origin", "+refs/heads/stable:refs/remotes/origin/stable")
        self.assertTrue(self.updater._waiting())                                 # only heard of
        self.assertEqual((self.updater.check(), self.updater.check()), ("ready", "ready"))      # tried, and skipped
        self.assertEqual((self.updater.install(), self.here()), (True, good))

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


class ZipUpdates(unittest.TestCase):
    """A copy that came as a zip. GitHub is only a table here."""
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name)
        (self.home / "app").mkdir()
        (self.home / "data").mkdir()
        (self.home / "python").mkdir()
        (self.home / "python" / "python.exe").write_text("")
        for name, text in (("main.py", GOOD), ("old.js", "x"), ("machine.toml", "mine"), ("linked.json", "mine")):
            (self.home / "app" / name).write_text(text)
        (self.home / "files.json").write_text('["main.py", "old.js"]')
        self.answers, self.asked = {}, []
        patch = mock.patch.object(Updater, "_open", side_effect=self.answer)
        patch.start()
        self.addCleanup(patch.stop)
        self.updater = Updater(self.home / "app", self.home / "data", machine=self.home / "app" / "machine.toml")

    def answer(self, address):
        self.asked.append(address)
        if address not in self.answers:
            raise urllib.error.HTTPError(address, 404, "Not Found", {}, None)
        return io.BytesIO(self.answers[address])

    def publish(self, version, main=GOOD, digest=None, name=None):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr("app/main.py", main)
            z.writestr("app/new.js", version)
        data = packed.getvalue()
        self.answers = {"https://x/file": data, updater.RELEASE: json.dumps({"tag_name": f"v{version}", "body": "Hello\n- **Better** toys\n", "assets": [
            {"name": name or f"Curlicue-{version}-update.zip", "browser_download_url": "https://x/file", "digest": digest or "sha256:" + hashlib.sha256(data).hexdigest()}]}).encode()}

    def app(self):
        return sorted(p.name for p in (self.home / "app").iterdir())

    def test_a_new_version_arrives_and_what_is_yours_stays(self):
        self.publish("99.0.0")
        self.assertEqual((self.updater.check(), self.updater.state["news"]), ("ready", ["Better toys"]))
        self.assertIn("old.js", self.app())                      # only tried out so far
        self.assertEqual(self.updater.check(), "ready")
        self.assertEqual(self.asked.count("https://x/file"), 1)  # not fetched again
        self.assertTrue(Updater(self.home / "app", self.home / "data").install())
        self.assertEqual(self.app(), ["linked.json", "machine.toml", "main.py", "new.js"])
        self.assertEqual((self.home / "app" / "machine.toml").read_text(), "mine")
        self.assertFalse(self.updater.install())                 # once is enough
        self.assertFalse((self.home / "next").exists())

    def test_the_newest_takes_the_place_of_one_that_was_ready(self):
        self.publish("98.0.0")
        self.updater.check()
        self.publish("99.0.0")
        self.assertEqual(self.updater.check(), "ready")
        self.publish("99.0.1", main="this is not python\n")
        self.assertEqual((self.updater.check(), self.updater.check()), ("ready", "ready"))      # a broken one does not spoil it
        self.publish("99.0.2", digest="sha256:0")
        self.assertEqual(self.updater.check(), "failed")                         # nor a damaged download
        self.assertTrue(self.updater.install())
        self.assertEqual((self.home / "app" / "new.js").read_text(), "99.0.0")
        self.assertFalse((self.home / "newer").exists() and (self.home / "newer" / "app").exists())

    def test_an_interrupted_one_is_done_again(self):
        self.publish("99.0.0")
        self.updater.check()
        with mock.patch("install.settle", side_effect=PermissionError):
            self.assertFalse(self.updater.install())
        self.assertTrue(self.updater.install())
        self.assertIn("new.js", self.app())

    def test_what_is_not_installed(self):
        self.assertEqual(self.updater.check(), "none")           # nothing published
        self.publish(config.VERSION)
        self.assertEqual(self.updater.check(), "current")
        self.publish("0.0.1")
        self.assertEqual(self.updater.check(), "current")
        self.publish("99.0.0", name="something-else.zip")
        self.assertEqual(self.updater.check(), "current")
        self.publish("99.0.0", digest="sha256:0")
        self.assertEqual(self.updater.check(), "failed")
        self.assertIn("damaged", self.updater.state["problem"])
        self.publish("99.0.0", main="this is not python\n")
        self.assertEqual((self.updater.check(), self.updater.check()), ("broken", "broken"))
        self.assertFalse(self.updater.install())
        self.assertIn("old.js", self.app())

    def test_it_can_be_updated_and_offline_is_told(self):
        self.assertTrue(self.updater.view()["possible"])
        with mock.patch.object(Updater, "_open", side_effect=urllib.error.URLError("no route")):
            self.assertEqual(self.updater.check(), "failed")
        self.assertEqual(self.updater.state["problem"], "No connection to the server.")

    def test_version_numbers(self):
        self.assertTrue(updater.number("v1.10.0") > updater.number("1.9.3") > updater.number("latest") == ())
        self.assertTrue(updater.number(config.VERSION))


if __name__ == "__main__":
    unittest.main()
