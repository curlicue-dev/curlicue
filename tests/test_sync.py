"""Two computers that share their chats and pictures through a folder that plays the cloud."""
import base64
import json
import os
import stat
import subprocess
import tempfile
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import config
from harness.easel import ImageRoom
from harness import sync
from harness.files import CommandError
from harness.sync import Offline, Sync, tidy
from harness.talk import TalkRoom

PNG = b"\x89PNG\r\n\x1a\n" + b"dots" * 50


class Computer:
    """One computer: its folders take the place of the real ones while it is used."""
    def __init__(self, home, name, cloud):
        self.home, self.cloud = home / name, str(cloud)
        for folder in ("talks", "pictures", "private", "jobs", "logs"):
            (self.home / folder).mkdir(parents=True)
        with self:
            self.room = TalkRoom()
        self.sync = Sync(self.room, lambda message: None, folder=self.home / "sync", name=name)

    def __enter__(self):
        self.patches = [mock.patch.object(config, k, self.home / v) for k, v in (("TALKS_DIR", "talks"), ("PICTURES_DIR", "pictures"), ("PRIVATE_DIR", "private"), ("JOBS_DIR", "jobs"), ("LOGS_DIR", "logs"))]
        [p.start() for p in self.patches]
        return self

    def __exit__(self, *_):
        [p.stop() for p in self.patches]

    def go(self):
        with self:
            worked = self.sync.run(self.cloud)
        assert worked, self.sync.state
        return self

    def chat(self, key, *texts, title="Tides", updated=None, **more):
        entries = [{"who": "you" if n % 2 == 0 else "model", "text": t} for n, t in enumerate(texts)]
        if "image" in more:
            entries[0]["image"] = more.pop("image")
        with self:
            self.room._save({"id": key * 16, "title": title, "created": 1, "updated": updated or time.time(), "entries": entries, **more})

    def chats(self):
        return {f.stem[0] if len(set(f.stem)) == 1 else "copy": json.loads(f.read_text("utf-8")) for f in (self.home / "talks").glob("*.json")}

    def texts(self, key):
        return [e["text"] for e in self.chats()[key]["entries"]]

    def draw(self, name, data=PNG):
        file = self.home / "pictures" / name
        file.write_bytes(data)
        os.utime(file, (time.time() - 60,) * 2)
        file.with_suffix(".json").write_text(json.dumps({"prompt": "A fox"}), "utf-8")

    def drawn(self):
        return sorted(f.name for f in (self.home / "pictures").glob("*.png"))


class Pair(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.addCleanup(lambda: [os.chmod(p, stat.S_IWRITE) for p in Path(holder.name).rglob("*") if p.is_file()])
        home = Path(holder.name)
        self.cloud = home / "cloud"
        subprocess.run([str(config.GIT), "init", "-q", "--bare", "-b", "main", str(self.cloud)], check=True)
        self.a, self.b = Computer(home, "Laptop", self.cloud), Computer(home, "Desktop", self.cloud)

    def files(self):
        return subprocess.run([str(config.GIT), "ls-tree", "-r", "--name-only", "main"], cwd=self.cloud, capture_output=True, text=True, check=True).stdout.split("\n")[:-1]


@unittest.skipUnless(config.GIT.exists(), "needs git")
class TwoComputers(Pair):
    def test_every_picture_of_a_message_arrives(self):
        image = lambda n: "data:image/png;base64," + base64.b64encode(PNG + bytes([n])).decode()
        self.a.chat("a", "Compare", "Done", image=image(1))
        with self.a:
            talk = self.a.room._load("a" * 16)
            talk["entries"][0].update(images=[image(2), image(3)], seen={"by": "M", "told": ["x"]})
            self.a.room._save(talk)
        self.a.go(), self.b.go()
        entry = self.b.chats()["a"]["entries"][0]
        self.assertEqual((entry["image"], entry["images"], entry["seen"]["told"]), (image(1), [image(2), image(3)], ["x"]))

    def test_everything_arrives_and_goes_on(self):
        image = "data:image/png;base64," + base64.b64encode(PNG).decode()
        self.a.chat("a", "Why tides?", "The Moon.", image=image)
        self.a.draw("2026-12-28 10.00.00.png")
        with self.a:
            self.a.room.set_memory(["Has a cat"])
            self.a.room.set_instructions("Be short")
        self.a.go()
        self.b.go()
        self.assertEqual((self.b.chats(), self.b.drawn()), (self.a.chats(), self.a.drawn()))
        with self.b:
            self.assertEqual((self.b.room.memory(), self.b.room.instructions()), (["Has a cat"], "Be short"))
        self.assertEqual(json.loads((self.b.home / "pictures" / "2026-12-28 10.00.00.json").read_text())["prompt"], "A fox")
        self.b.chat("a", "Why tides?", "The Moon.", "And the Sun?", "Also.", image=image)
        self.b.go()
        self.a.go()
        self.assertEqual(self.a.texts("a")[-1], "Also.")
        self.assertEqual(sum(f.startswith("blobs/") for f in self.files()), 1)      # the picture was not sent twice
        head = subprocess.run([str(config.GIT), "rev-parse", "main"], cwd=self.cloud, capture_output=True, text=True).stdout
        self.a.go()
        self.b.go()
        self.assertEqual(subprocess.run([str(config.GIT), "rev-parse", "main"], cwd=self.cloud, capture_output=True, text=True).stdout, head)      # nothing new, nothing sent

    def test_deleting(self):
        self.a.chat("a", "One"), self.a.chat("b", "Two"), self.a.draw("x.png")
        self.a.go(), self.b.go()
        with self.b:
            self.b.room.delete("a" * 16)
        (self.b.home / "pictures" / "x.png").unlink()
        self.b.go(), self.a.go()
        self.assertEqual((set(self.a.chats()), self.a.drawn()), ({"b"}, []))
        self.assertTrue((self.a.home / "talks" / "deleted" / ("a" * 16 + ".json")).exists())      # for a mistake
        self.b.go()
        self.assertEqual(set(self.b.chats()), {"b"})

    def test_deleted_here_and_changed_there(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.a.chat("a", "One", "More")
        with self.b:
            self.b.room.delete("a" * 16)
        self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((self.a.texts("a"), self.b.texts("a")), (["One", "More"], ["One", "More"]))

    def test_changed_on_both(self):
        self.a.chat("a", "One", "Two", updated=1)
        self.a.go(), self.b.go()
        self.a.chat("a", "One", "Two", "From the laptop", updated=50)
        self.b.chat("a", "One", "Two", "From the desktop", updated=90)
        self.a.go(), self.b.go(), self.a.go(), self.b.go()
        for computer in (self.a, self.b):
            self.assertEqual((len(computer.chats()), computer.texts("a")[-1], computer.texts("copy")[-1], computer.chats()["copy"]["title"]), (2, "From the desktop", "From the laptop", "Tides (other version)"))

    def test_one_went_on_further(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.a.chat("a", "One", "Two")
        self.b.chat("a", "One", "Two", "Three")
        self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((len(self.a.chats()), self.a.texts("a")), (1, ["One", "Two", "Three"]))

    def test_memory_of_both_is_kept(self):
        for computer, line in ((self.a, "Has a cat"), (self.b, "Likes tea")):
            with computer:
                computer.room.set_memory([line])
        self.a.go(), self.b.go(), self.a.go()
        with self.a:
            self.assertEqual(set(self.a.room.memory()), {"Has a cat", "Likes tea"})


@unittest.skipUnless(config.GIT.exists(), "needs git")
class LostAndFound(Pair):
    def test_two_pictures_with_one_name(self):
        self.a.draw("x.png"), self.b.draw("x.png", PNG + b"other")
        self.a.go(), self.b.go(), self.b.go(), self.a.go()
        self.assertEqual((self.a.drawn(), self.b.drawn()), (["x Desktop.png", "x.png"],) * 2)

    def test_a_lost_folder_deletes_nothing(self):
        for n in range(12):
            self.a.chat("0123456789ab"[n], f"Chat {n}")
        self.a.go(), self.b.go()
        for file in (self.b.home / "talks").glob("*.json"):
            file.unlink()
        self.b.go(), self.a.go()
        self.assertEqual((len(self.a.chats()), len(self.b.chats())), (12, 12))

    def test_many_deleted_on_purpose_stay_deleted(self):
        for n in range(12):
            self.a.chat("0123456789ab"[n], f"Chat {n}")
        self.a.go(), self.b.go()
        with self.b:
            for n in range(11):
                self.b.room.delete("0123456789ab"[n] * 16)
        self.b.go(), self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((set(self.a.chats()), set(self.b.chats())), ({"b"}, {"b"}))
        with self.b:
            self.b.room.restore("3" * 16)
        self.b.go(), self.a.go(), self.b.go()
        self.assertEqual((set(self.a.chats()), set(self.b.chats())), ({"3", "b"}, {"3", "b"}))

    def test_many_pictures_deleted_on_purpose_stay_deleted(self):
        names = [f"p{n}.png" for n in range(12)]
        for name in names:
            self.a.draw(name)
        self.a.go(), self.b.go()
        self.assertEqual(len(self.b.drawn()), 12)
        room = object.__new__(ImageRoom)
        with self.b:
            room.delete(names[1:])
        self.b.go(), self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((self.a.drawn(), self.b.drawn()), (["p0.png"], ["p0.png"]))
        with self.b:
            room.restore(["p5.png"])
            for bad in ("p99.png", "../p0.png", "p5.json"):
                with self.assertRaises(CommandError):
                    room.restore([bad])
            old = config.PICTURES_DIR / "deleted" / "p7.png"
            os.utime(old, (1, 1))
            self.assertNotIn("p7.png", room.deleted())           # for good after 30 days
            self.assertFalse(old.exists())
        os.utime(self.b.home / "pictures" / "p5.png", (1, 1))
        self.b.go(), self.a.go(), self.b.go()
        self.assertEqual((self.a.drawn(), self.b.drawn()), (["p0.png", "p5.png"],) * 2)

    def test_many_kept_on_one_pc(self):
        for n in range(12):
            self.a.chat("0123456789ab"[n], f"Chat {n}")
        self.a.go(), self.b.go()
        with self.a:
            for n in range(11):
                self.a.room.keep_here("0123456789ab"[n] * 16, True)
        self.a.go(), self.b.go(), self.a.go(), self.b.go()
        self.assertEqual((len(self.a.chats()), set(self.b.chats())), (12, {"b"}))

    def test_the_sign_beside_a_chat(self):
        self.a.chat("a", "One"), self.a.chat("c", "Mine alone", here_only=True)
        with self.a:
            self.assertIsNone(self.a.sync.synced())
        self.a.go()
        with self.a:
            self.a.sync.collect()
            self.assertEqual(self.a.sync.synced(), ["a" * 16])
            self.a.room.rename("a" * 16, "Another name")
            self.assertEqual(self.a.sync.synced(), [])

    def test_only_what_is_allowed_is_sent(self):
        self.a.chat("a", "One"), self.a.chat("c", "Mine alone", here_only=True)
        for place in ("private/p.png", "jobs/j.json", "logs/l.log", "talks/other.json", "talks/notes.txt", "pictures/run.exe", "sync/x.json", "harness.db", "machine.toml"):
            (self.a.home / place).parent.mkdir(exist_ok=True)
            (self.a.home / place).write_text("secret", "utf-8")
        self.a.go()
        self.assertEqual(self.files(), ["README.md", "chats/" + "a" * 16 + ".json"])

    def test_keep_on_this_pc_only(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        with self.a:
            self.a.room.keep_here("a" * 16, True)
        self.b.chat("a", "One", "Changed there meanwhile")
        self.b.go(), self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((self.a.texts("a"), set(self.b.chats()), self.files()), (["One"], set(), ["README.md", "deleted.json"]))      # only its number is in there

    def test_a_chat_that_cannot_be_read_is_not_a_deleted_one(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        (self.a.home / "talks" / ("a" * 16 + ".json")).write_text("{ half", "utf-8")
        self.a.go(), self.b.go()
        self.assertEqual(set(self.b.chats()), {"a"})

    def test_disconnect(self):
        self.a.chat("a", "One")
        self.a.go()
        with self.a:
            self.a.sync.disconnect()
            self.assertEqual((self.a.sync.address(), self.a.sync.mirror.exists(), set(self.a.chats())), ("", False, {"a"}))
        self.a.go()

    def test_a_copy_that_was_closed_is_quiet(self):
        """After an update the old program waits for the new one to end. It once went on sending its old results over the new ones."""
        sync, ran = self.a.sync, []
        with mock.patch.object(type(sync), "run", lambda s: ran.append(1)), mock.patch("harness.sync.LOOK", 0.05), mock.patch("harness.sync.EVERY", 0), mock.patch.object(type(sync), "_signs", lambda s: len(ran)), mock.patch.object(type(sync), "address", lambda s: "x"):
            sync.watch()
            end = time.monotonic() + 5
            while not ran and time.monotonic() < end:
                time.sleep(0.02)
            self.assertTrue(ran)
            sync.last_call()
            time.sleep(0.3)
            many = len(ran)
            time.sleep(0.4)
            self.assertEqual(len(ran), many)

    def test_only_the_copy_that_started_last_sends(self):
        """Two copies on the same data, whatever the reason: the older one can never put its old results over the new ones."""
        from harness.sync import Sync
        self.a.sync.report = lambda: {"id": "a" * 16, "name": "Laptop", "models": ["old"]}
        with mock.patch("harness.sync.LOOK", 60), mock.patch.object(Sync, "_signs", lambda s: 1), mock.patch.object(Sync, "address", lambda s: ""):
            self.a.sync.watch()                                  # each only marks its start here
            self.assertFalse(self.a.sync.replaced())
            newer = Sync(self.a.room, lambda m: None, self.a.sync.folder, "Laptop")
            newer.report = lambda: {"id": "a" * 16, "name": "Laptop", "models": ["new"]}
            newer.watch()
        self.addCleanup(newer.closing.set)
        self.addCleanup(self.a.sync.closing.set)
        said = lambda: subprocess.run([str(config.GIT), "show", f"main:devices/{'a' * 16}.json"], cwd=self.cloud, capture_output=True, text=True).stdout
        with self.a:
            self.assertTrue(newer.run(str(self.cloud)), newer.state)
            self.assertFalse(self.a.sync.run(str(self.cloud)))
            self.assertIn("new", said())
            self.assertNotIn("old", said())

    def test_private_mode_leaves_nothing_to_send(self):
        from harness.private import PrivateRoom
        with self.a:
            room = PrivateRoom()
            room.entries = [{"who": "you", "text": "secret"}]
            self.assertEqual(self.a.sync.collect(), {})


@unittest.skipUnless(config.GIT.exists(), "needs git")
class OddMoments(Pair):
    def test_a_chat_that_is_being_answered_waits(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.b.chat("a", "One", "Two")
        self.b.go()
        self.a.room.open, self.a.room.working = {"id": "a" * 16}, True
        self.a.go()
        self.assertEqual(self.a.texts("a"), ["One"])
        self.a.room.open, self.a.room.working = None, False
        self.a.go()
        self.assertEqual(self.a.texts("a"), ["One", "Two"])

    def test_strange_things_in_the_cloud_do_no_harm(self):
        self.a.chat("a", "One")
        self.a.go()
        work = self.a.home.parent / "work"
        subprocess.run([str(config.GIT), "clone", "-q", str(self.cloud), str(work)], check=True)
        for name, text in (("chats/" + "d" * 16 + ".json", "[1, 2"), ("chats/" + "e" * 16 + ".json", '{"id": "x"}'), ("chats/evil.json", "{}"), ("pictures/y.png.json", '{"sha": "1"}'), ("pictures/y.png", "no"), ("run.bat", "calc")):
            (work / name).parent.mkdir(exist_ok=True)
            (work / name).write_text(text, "utf-8")
        for words in (["add", "-A"], ["-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-qm", "x"], ["push", "-q"]):
            subprocess.run([str(config.GIT), *words], cwd=work, check=True)
        self.b.go()
        self.assertEqual((set(self.b.chats()), self.b.drawn()), ({"a"}, []))
        self.b.chat("b", "Two")
        self.b.go(), self.a.go()
        self.assertEqual(set(self.a.chats()), {"a", "b"})

    def test_the_history_can_be_cleaned(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.a.chat("a", "One", "Two")
        self.a.go()
        with self.a:
            self.a.sync.forget_history()
        count = subprocess.run([str(config.GIT), "rev-list", "--count", "main"], cwd=self.cloud, capture_output=True, text=True).stdout.strip()
        self.b.chat("b", "New")
        self.b.go(), self.a.go()
        self.assertEqual((count, self.b.texts("a"), set(self.a.chats())), ("1", ["One", "Two"], {"a", "b"}))

    def test_nothing_goes_to_a_public_place(self):
        self.a.chat("a", "One")
        with self.a, mock.patch.object(Sync, "public", return_value=True):
            self.assertFalse(self.a.sync.run(self.a.cloud))
            with self.assertRaisesRegex(CommandError, "public"):
                self.a.sync.connect(str(self.cloud))
        self.assertEqual(subprocess.run([str(config.GIT), "branch"], cwd=self.cloud, capture_output=True, text=True).stdout, "")


class TestCopies(unittest.TestCase):
    def test_a_copy_with_its_own_data_never_uses_the_real_sync(self):
        from harness.store import Store
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            store = Store(Path(folder) / "test.db")
            try:
                self.assertEqual(store.folder / "sync", Path(folder) / "sync")
            finally:
                store.close()


class Addresses(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(tidy("https://github.com/me/data/"), "https://me@github.com/me/data")
        self.assertEqual(tidy("github.com/me/data.git"), "https://me@github.com/me/data.git")
        self.assertEqual(tidy("https://git.example.com/me/data"), "https://git.example.com/me/data")
        for bad in ("http://github.com/me/data", "https://me:word@github.com/me/data", "https://github.com/me", "ext::sh -c calc", "--upload-pack=calc", "file:///c/x", "hello", ""):
            with self.subTest(bad), self.assertRaises(CommandError):
                tidy(bad)

    def test_public_or_not(self):
        with mock.patch("urllib.request.urlopen") as asked:
            asked.return_value.__enter__.return_value.status = 200
            self.assertTrue(Sync.public("https://me@github.com/me/data"))
            self.assertEqual(asked.call_args[0][0], "https://github.com/me/data.git/info/refs?service=git-upload-pack")      # as a stranger
            asked.side_effect = urllib.error.HTTPError("", 401, "", {}, None)
            self.assertFalse(Sync.public("https://github.com/me/data"))
            for problem in (urllib.error.HTTPError("", 500, "", {}, None), OSError()):
                asked.side_effect = problem
                with self.assertRaises(Offline):
                    Sync.public("https://github.com/me/data")


if __name__ == "__main__":
    unittest.main()
