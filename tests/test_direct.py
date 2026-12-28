"""Pictures from one computer straight to another. The two share a wire here; with VAULT_SERVER in the environment they use the real server."""
import base64
import json
import os
import time
import unittest
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import direct, lock, vault
from harness.direct import Direct
from harness.sync import digest
from tests import test_sync, test_vault

PNG = test_sync.PNG
image = lambda data: "data:image/png;base64," + base64.b64encode(data).decode()


class Bus:
    """What one computer sends, the other ones get. seen: all that went over it."""
    def __init__(self, *computers):
        self.line, self.seen, self.computers = [], [], computers
        for c in computers:
            c.direct = Direct(c.sync, lambda: True)
            c.direct.key, c.direct.others = lock.Lock(c.sync.way.direct), len(computers) - 1
            c.direct.wire = mock.Mock(send=lambda data, c=c: (self.line.append((c, data)), self.seen.append(data)))

    def run(self, most=500):
        for c in self.computers:
            with c:
                c.direct.greet(True)
        while self.line and most:
            most -= 1
            sender, data = self.line.pop(0)
            for c in self.computers:
                if c is not sender:
                    with c:
                        c.direct.heard(data)
        assert most, "they never stop talking"
        return self


class Straight(test_vault.Base):
    def both(self):
        self.a.go(), self.b.go()
        return Bus(self.a, self.b).run()

    def test_pictures_in_chats(self):
        big = PNG + os.urandom(1_600_000)                        # three pieces
        self.a.chat("a", "Look", "Nice", image=image(big), updated=1000)
        self.a.chat("c", "The same one", "Yes", image=image(big), updated=1000)
        self.a.go(), self.b.go()
        self.assertIn("away", self.b.chats()["a"]["entries"][0])
        with self.b:
            before = {n: digest(d[0]) for n, d in self.b.sync.collect().items()}
        bus = Bus(self.a, self.b).run()
        for key in "ac":
            entry = self.b.chats()[key]["entries"][0]
            self.assertEqual((entry["image"], "away" in entry), (image(big), False))
        self.assertEqual(sum(len(d) > 100_000 for d in bus.seen), 3, "one picture travels once")
        with self.b:
            self.assertEqual({n: digest(d[0]) for n, d in self.b.sync.collect().items()}, before, "for sync nothing changed")
        self.a.go(), self.b.go(), self.a.go()
        self.assertEqual(self.a.chats()["a"]["entries"][0]["image"], image(big))

    def test_pictures_of_the_image_section(self):
        self.a.draw("fox.png", PNG + b"1"), self.b.draw("owl.png", PNG + b"2")
        self.a.draw("same.png", PNG + b"3"), self.b.draw("same.png", PNG + b"4")
        self.both()
        for c in (self.a, self.b):
            self.assertEqual(len(c.drawn()), 4, c.drawn())
            self.assertEqual({(c.home / "pictures" / n).read_bytes()[-1:] for n in c.drawn()}, {b"1", b"2", b"3", b"4"})
            self.assertEqual(json.loads((c.home / "pictures" / "fox.json").read_text("utf-8")), {"prompt": "A fox"})
        self.assertEqual(self.a.drawn(), Bus(self.a, self.b).run() and self.a.drawn(), "and that is the end of it")

    def test_a_deleted_picture_does_not_come_back(self):
        self.a.draw("fox.png")
        self.both()
        (self.b.home / "pictures" / "fox.png").unlink()
        Bus(self.a, self.b).run()                                # also after the app was started again
        self.assertEqual((self.b.drawn(), self.a.drawn()), ([], ["fox.png"]))

    def test_only_what_may_be_sent(self):
        self.a.chat("a", "Secret", "Yes", image=image(PNG + b"s"), here_only=True)
        self.a.chat("b", "Fine", "Yes", image=image(PNG + b"f"))
        self.a.go(), self.b.go()
        name = f"{digest(PNG + b's')}.png"
        bus = Bus(self.a, self.b)
        with self.a:
            for asked in (f"blob:{name}", "picture:../talks/x.png", "picture:nothing.png", "blob:../../x.png", "", None, 5):
                self.assertIsNone(self.a.direct._find(asked) if isinstance(asked, str) else None, asked)
                self.a.direct._give("x", asked, 0, False)
        self.assertEqual(bus.seen, [])

    def test_the_server_sees_nothing_it_can_read(self):
        self.a.draw("a red fox.png", PNG + b"readable words")
        seen = b"".join(self.both().seen)
        for word in (b"fox", b"readable", b"PNG", b"picture"):
            self.assertNotIn(word, seen)

    def test_what_is_damaged_or_foreign_is_not_kept(self):
        self.a.draw("fox.png", PNG + os.urandom(900_000))
        self.a.go(), self.b.go()
        bus, give = Bus(self.a, self.b), Direct._give
        with mock.patch.object(Direct, "_find", lambda d, name: (PNG + b"something else" * 60_000, {})):
            bus.run()
        self.assertEqual(self.b.drawn(), [])
        with self.b:
            self.assertEqual(self.b.direct.lacks(), [], "it waits a while before it asks again")
            other = lock.Lock(os.urandom(32))
            for bad in (b"", b"x" * 50, other.close(b'{"t":"here","from":"z","pictures":[]}\n'), self.b.direct.key.close(b"no json"), self.b.direct.key.close(b'{"t":"part","from":"z"}\n'),
                        self.b.direct.key.close(json.dumps({"t": "here", "from": "z", "pictures": [["../x.png", "0" * 64, 5], ["y.png", "0" * 64, 10**12], ["z.png", "0", 5]]}).encode() + b"\n")):
                self.b.direct.heard(bad)
            self.assertEqual(self.b.direct.theirs.get("z"), {})

    def test_a_picture_that_is_no_picture(self):
        self.a.draw("fox.png", b"MZ this is a program")
        self.both()
        self.assertEqual(self.b.drawn(), [])

    def test_who_goes_away_in_the_middle(self):
        self.a.draw("fox.png", PNG + os.urandom(1_500_000))
        self.a.go(), self.b.go()
        bus = Bus(self.a, self.b)
        self.assertRaises(AssertionError, bus.run, 4)
        self.assertEqual(self.b.drawn(), [])
        with self.b:
            self.b.direct.now["asked"] -= direct.PATIENCE + 1
            self.b.direct.step()
            self.assertIsNone(self.b.direct.now)
            self.b.direct.tired.clear()
        bus.line.clear()
        bus.run()
        self.assertEqual(self.b.drawn(), ["fox.png"])

    def test_news_make_the_others_look(self):
        self.a.go(), self.b.go()
        bus = Bus(self.a, self.b).run()
        bus.seen.clear()
        self.a.chat("a", "One")
        self.a.go(), self.a.go()
        self.assertEqual(len(bus.seen), 1, "a round that sends nothing is no news")
        with self.b:
            self.b.direct.heard(bus.seen[0])
        self.assertTrue(self.b.sync.hurry.is_set())
        self.b.go()
        self.assertEqual(len(bus.seen), 1, "to fetch something is no news either, or they would never stop")

    def test_only_one_has_the_switch_on(self):
        self.a.draw("fox.png"), self.b.draw("owl.png")
        self.a.chat("a", "Look", "Nice", image=image(PNG + b"1"))
        self.a.go(), self.b.go()
        bus = Bus(self.a, self.b)
        self.b.direct.wanted = lambda: False
        bus.run()
        with self.b:
            self.b.direct._give("x", "picture:owl.png", 0, True)
            said = json.loads(self.b.direct.key.open(bus.seen[-1]).split(b"\n")[0])
        self.assertEqual(said["t"], "none")
        self.assertEqual((self.a.drawn(), self.b.drawn(), self.a.direct.theirs, "away" in self.b.chats()["a"]["entries"][0]), (["fox.png"], ["owl.png"], {}, True))

    def test_off_means_off(self):
        self.a.go()
        with self.a:
            self.assertIsNotNone(Direct(self.a.sync).ready())
            self.a.sync.disconnect()
            self.assertIsNone(Direct(self.a.sync, lambda: True).ready())
        self.assertIs(config.DEFAULT_SETTINGS["sync_pictures"], False)


@unittest.skipUnless(test_vault.REAL, "needs the real server: VAULT_SERVER")
class OverTheRealServer(test_vault.Base):
    def test_there_and_away(self):
        """Folders are swapped for the whole process, so one side is only an ear and a mouth here."""
        self.a.draw("fox.png", PNG + os.urandom(1_600_000))
        self.a.chat("a", "One")
        self.a.go()
        with self.a:
            self.a.sync.way = vault.Vault(self.cloud, self.a.home / "sync" / "vault")
            mine = Direct(self.a.sync, lambda: True)
            mine.watch()
            way, key = self.a.sync.way, lock.Lock(self.a.sync.way.direct)
            wire = direct.Wire(f"{config.PHONE_SERVER}{way.path}/live", ("curlicue.v1", way.word))
            got, size, until = b"", 1, time.time() + 30
            try:
                while len(got) < size and time.time() < until:
                    said = wire.read(20)
                    if isinstance(said, str):
                        continue
                    head, rest = key.open(said).split(b"\n", 1)
                    head = json.loads(head)
                    if head["t"] == "here" and head["pictures"]:
                        wire.send(key.close(json.dumps({"t": "want", "from": "ear", "to": head["from"], "name": "picture:fox.png", "at": 0}).encode() + b"\n"))
                    if head["t"] == "part":
                        got, size = got + rest, head["size"]
                        if len(got) < size:
                            wire.send(key.close(json.dumps({"t": "want", "from": "ear", "to": head["from"], "name": "picture:fox.png", "at": len(got)}).encode() + b"\n"))
                self.assertEqual(got, (self.a.home / "pictures" / "fox.png").read_bytes())
                self.assertRaises(OSError, direct.Wire, f"{config.PHONE_SERVER}{way.path}/live", ("curlicue.v1", "A" * 43))
            finally:
                wire.close()
                self.a.sync.closing.set()
                way.delete()


if __name__ == "__main__":
    unittest.main()
