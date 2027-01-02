"""Sync over the server of Curlicue: two computers, and a stand-in for cloud/vault.js that follows the same rules. With VAULT_SERVER in the
environment the same tests run against a real one (tools/cloud.py says how to start it here)."""
import base64
import http.server
import json
import os
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import vault
from harness.files import CommandError
from tests import test_sync

REAL = os.environ.get("VAULT_SERVER", "")


class House(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def answer(self, code, data=b""):
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        house, path, _, base = self.server, *self.path.partition("?base=")
        house.asked.append((self.command, path, body, dict(self.headers)))
        if house.down:
            return self.answer(503)
        _, kind, key, *what = path.split("/")
        if kind == "pair":
            if self.command == "POST":
                house.pairs[key] = body
                return self.answer(200, b"{}")
            return self.answer(200, house.pairs.pop(key)) if key in house.pairs else self.answer(404)
        known, word = house.vaults.get(key), self.headers["Authorization"]
        if known and known["pass"] != word:
            return self.answer(403)
        if known and known.get("closed"):
            return self.answer(410)
        if not known:
            if what != ["put"]:
                return self.answer(404)
            known = house.vaults[key] = {"pass": word, "rev": 0, "things": {}}
        if what == ["email"]:
            return self.mail(house, known, body)
        things, size = known["things"], lambda t: sum(len(d) for _, d in t.values())
        if self.command == "DELETE":
            known.update(closed=True, things={})
            return self.answer(200, b"{}")
        if self.command == "GET":
            return self.answer(200, json.dumps({"rev": known["rev"], "used": size(things), "full": house.full, **({"email": "email" in known} if house.codes else {}), "things": [[n, r, len(d)] for n, (r, d) in things.items()]}).encode())
        if what == ["get"]:
            out = b""
            for n in json.loads(body):
                if n in things and (not out or len(out) + len(things[n][1]) <= house.once):
                    out += n.encode() + struct.pack(">I", len(things[n][1])) + things[n][1]
            return self.answer(200, out)
        if house.race:                                           # somebody else is faster, once
            known["rev"], house.race = known["rev"] + 1, False
        if int(base) != known["rev"]:
            return self.answer(409)
        at = 4 + struct.unpack(">I", body[:4])[0]
        said, new, rev = json.loads(body[4:at]), dict(things), known["rev"] + 1
        for n in said["drop"]:
            new.pop(n, None)
        for n, long in said["put"]:
            new[n], at = (rev, body[at:at + long]), at + long
        if size(new) > max(house.full, size(things)):
            return self.answer(413)
        known.update(things=new, rev=rev)
        self.answer(200, json.dumps({"rev": rev, "used": size(new), "full": house.full}).encode())

    def mail(self, house, known, body):
        if not house.codes:
            return self.answer(404)
        if self.command == "DELETE":
            known.pop("email", None)
            return self.answer(200, b"{}")
        said = json.loads(body)
        if "email" in said:
            if "@" not in said["email"]:
                return self.answer(400)
            if house.trouble:
                return self.answer(house.trouble)
            known["code"], known["tries"] = ("123456", said["email"]), 0
            return self.answer(200, b"{}")
        if "code" not in known or known["tries"] >= 5:
            return self.answer(410)
        known["tries"] += 1
        if said["code"] != known["code"][0]:
            return self.answer(403)
        known["email"] = known.pop("code")[1]
        self.answer(200, b"{}")

    do_GET = do_DELETE = do_POST

    def log_message(self, *a):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        if REAL:
            self.server = REAL
        else:
            self.house = http.server.ThreadingHTTPServer(("127.0.0.1", 0), House)
            self.house.trouble, self.house.codes, self.house.asked, self.house.vaults, self.house.pairs, self.house.full, self.house.once, self.house.down, self.house.race = 0, False, [], {}, {}, 10 * 2**20, 8_000_000, False, False
            threading.Thread(target=self.house.serve_forever, args=(0.05,), daemon=True).start()
            self.addCleanup(self.house.server_close)
            self.addCleanup(self.house.shutdown)
            self.server = f"http://127.0.0.1:{self.house.server_port}"
        patch = mock.patch.object(config, "PHONE_SERVER", self.server)
        patch.start()
        self.addCleanup(patch.stop)
        self.cloud = vault.new_address()
        self.a, self.b = (test_sync.Computer(Path(holder.name), name, self.cloud) for name in ("Laptop", "Desktop"))


class TheSameRules(Base):
    """What holds for a repository holds here too: the same tests, over the other way."""


for _name in ("deleted_here_and_changed_there", "changed_on_both", "one_went_on_further", "memory_of_both_is_kept", "a_lost_folder_deletes_nothing", "many_deleted_on_purpose_stay_deleted",
              "many_kept_on_one_pc", "the_sign_beside_a_chat", "a_chat_that_cannot_be_read_is_not_a_deleted_one", "disconnect", "a_chat_that_is_being_answered_waits"):
    for _home in (test_sync.TwoComputers, test_sync.LostAndFound, test_sync.OddMoments):
        if f"test_{_name}" in vars(_home):
            setattr(TheSameRules, f"test_{_name}", vars(_home)[f"test_{_name}"])


class OnTheServer(Base):
    def test_pictures_stay_at_home_and_are_never_lost(self):
        image = lambda n: "data:image/png;base64," + base64.b64encode(test_sync.PNG + bytes([n])).decode()
        self.a.chat("a", "Compare", "Done", image=image(1))
        with self.a:
            talk = self.a.room._load("a" * 16)
            talk["entries"][0]["images"] = [image(2), image(3)]
            self.a.room._save(talk)
        self.a.draw("x.png")
        self.a.go(), self.b.go()
        there = self.b.chats()["a"]
        self.assertEqual((self.b.drawn(), there["entries"][0].get("image"), len(there["entries"][0]["away"])), ([], None, 3))
        self.b.go(), self.a.go()
        self.assertEqual(self.a.chats()["a"]["entries"][0]["images"], [image(2), image(3)], "nothing changed, so nothing changes")
        # it goes on over there, and comes back with its pictures
        there["entries"] += [{"who": "you", "text": "And now?"}, {"who": "model", "text": "Better"}]
        with self.b:
            self.b.room._save({**there, "updated": there["updated"] + 5})
        self.b.go(), self.a.go()
        entry = self.a.chats()["a"]["entries"]
        self.assertEqual((entry[0]["image"], entry[0]["images"], entry[-1]["text"], "away" in entry[0]), (image(1), [image(2), image(3)], "Better", False))
        self.assertEqual(self.a.drawn(), ["x.png"])

    def test_both_had_the_chat_already(self):
        """After a move from a repository, or after connecting anew: nothing is sent for this chat, so its pictures were never put aside."""
        image = "data:image/png;base64," + base64.b64encode(test_sync.PNG).decode()
        for pc in (self.a, self.b):
            pc.chat("a", "Look", "Nice", image=image, updated=1000)
        self.a.go(), self.b.go(), self.a.go()
        self.b.chat("a", "Look", "Nice", "And now?", image=image, updated=2000)
        self.b.go(), self.a.go()
        self.assertEqual(self.a.texts("a"), ["Look", "Nice", "And now?"])
        self.assertEqual(self.a.chats()["a"]["entries"][0].get("image"), image, "this PC had the picture, and still has it")

    def test_connected_anew(self):
        image = "data:image/png;base64," + base64.b64encode(test_sync.PNG).decode()
        self.a.chat("a", "Look", "Nice", image=image, updated=1000)
        self.a.go(), self.b.go()
        with self.a:
            self.a.sync.disconnect()
        self.a.go()
        with self.b:
            talk = self.b.room._load("a" * 16)
            talk["title"] = "Another name"
            self.b.room._save(talk)
        self.b.go(), self.a.go()
        there = self.a.chats()["a"]
        self.assertEqual((there["title"], there["entries"][0].get("image")), ("Another name", image))

    def test_a_second_computer_with_a_code(self):
        self.a.chat("a", "One")
        with self.a:
            self.a.sync.connect("new")
            code = self.a.sync.code()
        self.assertRegex(code, "^[2-9A-Z]{4}-[2-9A-Z]{4}-[2-9A-Z]{4}$")
        self.assertEqual((self.a.sync.view()["address"], self.a.sync.view()["locked"]), ("Curlicue", True))
        self.assertNotIn(self.a.sync.address().removeprefix(vault.MARK), json.dumps(self.a.sync.view()))
        with self.b:
            for wrong in ("K7QM-9XRT", "O0O0-IIII-1111", "2222-2222-2222"):
                self.assertRaises(CommandError, self.b.sync.connect, wrong)
            self.b.sync.connect(f" {code.lower()} ")
            self.assertEqual((set(self.b.chats()), self.b.sync.address()), ({"a"}, self.a.sync.address()))
            self.assertRaises(CommandError, self.b.sync.connect, code)      # good once
            self.assertEqual(self.b.sync.address(), self.a.sync.address())

    def test_delete_everything(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        with self.a:
            self.a.sync.delete_all()
        self.assertEqual((self.a.sync.view()["state"], set(self.a.chats())), ("off", {"a"}))
        with self.b:
            self.assertFalse(self.b.sync.run())                  # the other one stops, keeps its chats, and does not fill the server again
        self.assertEqual((self.b.sync.address(), set(self.b.chats())), ("", {"a"}))
        self.assertIn("deleted from the server", self.b.sync.state["problem"])
        with self.b:
            self.assertFalse(self.b.sync.run(self.cloud))

    def test_a_long_start_in_several_parts(self):
        """More than one message in both ways, and an address that knows the way but not the word."""
        with mock.patch.object(vault, "ONCE", 3000):
            for n in range(12):
                self.a.chat("0123456789ab"[n], base64.b64encode(os.urandom(900)).decode())
            self.a.go()
        self.b.go()
        self.assertEqual(self.a.chats(), self.b.chats())
        with self.b:
            way = vault.Vault(self.cloud, self.b.home / "other")
            way.word = "x" * 43
            self.assertRaises(CommandError, way.pull)

    def test_a_chat_that_is_too_long_does_not_stop_the_others(self):
        self.a.chat("a", "One"), self.a.chat("b", "Two", title="Long")
        self.a.go(), self.b.go()
        with mock.patch.object(vault, "ONE", 3000):
            self.a.chat("b", "Two", base64.b64encode(os.urandom(4000)).decode(), title="Long")
            self.a.chat("c", "Three")
            self.a.go(), self.b.go(), self.a.go()
        self.assertEqual((self.a.sync.state["long"], set(self.b.chats()), self.b.texts("b"), len(self.a.texts("b"))), (["Long"], {"a", "b", "c"}, ["Two"], 2))
        self.a.go(), self.b.go()                                 # and when it fits, it goes along
        self.assertEqual((self.a.sync.state["long"], len(self.b.texts("b"))), ([], 2))

    def test_two_that_send_at_once(self):
        one, two = (vault.Vault(self.cloud, c.home / "way") for c in (self.a, self.b))
        self.assertEqual((one.pull(), two.pull()), (False, False))
        for way, words in ((one, "from one"), (two, "from two")):
            (way.folder / "memory.txt").write_text(words, "utf-8")
        self.assertTrue(one.push())
        self.assertRaises(vault.Faster, two.push)
        self.assertTrue(two.pull())
        self.assertEqual((two.folder / "memory.txt").read_text("utf-8"), "from one")
        self.assertFalse(two.push())

    def test_too_much(self):
        for n in range(8):
            (self.a.home / "way" / "chats").mkdir(parents=True, exist_ok=True)
            (self.a.home / "way" / "chats" / (f"{n}" * 16 + ".json")).write_bytes(os.urandom(1_800_000))
        way = vault.Vault(self.cloud, self.a.home / "way")
        with self.assertRaisesRegex(CommandError, "is full"):
            way.push()
        again = vault.Vault(self.cloud, self.b.home / "way")
        self.assertTrue(again.pull())
        self.assertLessEqual(again.sizes["used"], again.sizes["full"])
        (way.folder / "chats" / ("0" * 16 + ".json")).write_bytes(os.urandom(2_000_000))
        with self.assertRaisesRegex(CommandError, "too long"):
            way.push()


@unittest.skipIf(REAL, "looks into the stand-in")
class LostAndLinked(Base):
    def test_the_recovery_code_brings_everything_back(self):
        code = vault.recovery(self.cloud)
        self.assertRegex(code, r"^([2-9A-HJKMNP-Z]{5}-){10}[2-9A-HJKMNP-Z]{5}$")
        with self.assertRaisesRegex(CommandError, "nothing under it"):          # before anything was sent
            vault.accept(code)
        self.a.chat("a", "Hello", "Hi")
        self.a.go()
        self.assertEqual(vault.accept(code.lower().replace("-", " ")), self.cloud)
        for at in (0, 7, len(code) - 1):                         # one letter wrong, anywhere
            wrong = code[:at] + ("3" if code[at] == "2" else "2") + code[at + 1:]
            with self.assertRaisesRegex(CommandError, "mistake"):
                vault.accept(wrong)

    def test_every_key_survives_the_paper(self):
        from harness import lock
        for key in (bytes(32), b"\xff" * 32, bytes(31) + b"\x01"):
            with mock.patch.object(vault, "_ask", lambda *a, **k: (200, b"")):
                self.assertEqual(vault.accept(vault.recovery(vault.MARK + lock.letters(key))), vault.MARK + lock.letters(key))

    @unittest.skipIf(REAL, "the real one sends real codes")
    def test_an_address_is_linked_with_a_code(self):
        self.a.chat("a", "Hello", "Hi")
        self.a.go()
        self.assertIsNone(self.a.sync.view().get("email"))       # the server offers it not yet
        with self.assertRaises(CommandError):
            self.a.sync.email({"email": "me@example.org"})
        self.house.codes = True
        self.a.go()
        self.assertIs(self.a.sync.view()["email"], False)
        with self.assertRaisesRegex(CommandError, "does not look like"):
            self.a.sync.email({"email": "me"})
        for self.house.trouble, words in ((423, "Too many codes"), (424, "could not be sent"), (503, "no connection")):
            with self.assertRaisesRegex(CommandError, words):
                self.a.sync.email({"email": "me@example.org"})
        self.house.trouble = 0
        self.a.sync.email({"email": "me@example.org"})
        self.assertIs(self.a.sync.view()["email"], False)        # a code on its way is no link
        with self.assertRaisesRegex(CommandError, "not the code"):
            self.a.sync.email({"code": "000000"})
        self.a.sync.email({"code": "123456"})
        self.assertIs(self.a.sync.view()["email"], True)
        self.b.go()
        self.assertIs(self.b.sync.view()["email"], True)         # the other PC of the same person knows it too
        self.a.sync.email()
        self.assertIs(self.a.sync.view()["email"], False)


class WhatTheServerSees(Base):
    def test_nothing_that_can_be_read(self):
        self.a.chat("a", "My secret plan", title="Secret title")
        self.a.go(), self.b.go()
        seen = b"".join(body + path.encode() + str(head).encode() for _, path, body, head in self.house.asked)
        for word in (b"secret", b"Secret", b"chats/", b"a" * 16, b"Laptop", self.cloud.removeprefix(vault.MARK).encode()):
            self.assertNotIn(word, seen)
        with self.a:
            code = self.a.sync.code()
        self.assertNotIn(code.replace("-", "").encode(), b"".join(body + path.encode() for _, path, body, _ in self.house.asked))

    def test_a_quiet_round_sends_nothing(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.house.asked.clear()
        self.a.go(), self.b.go()
        self.assertEqual([m for m, *_ in self.house.asked], ["GET", "GET"])

    def test_somebody_was_faster(self):
        self.a.chat("a", "One")
        self.a.go()
        self.a.chat("a", "One", "Two")
        self.house.race = True
        self.a.go(), self.b.go()
        self.assertEqual(self.b.texts("a"), ["One", "Two"])

    def test_no_connection(self):
        self.a.chat("a", "One")
        self.a.go()
        self.house.down = True
        self.a.chat("b", "Two")
        with self.a:
            self.assertFalse(self.a.sync.run())
            self.assertEqual(self.a.sync.state["state"], "waiting")
            self.assertRaises(CommandError, self.a.sync.code)
            self.assertRaises(CommandError, self.a.sync.delete_all)
        self.assertTrue(self.a.sync.address())
        self.house.down = False
        self.a.go(), self.b.go()
        self.assertEqual(set(self.b.chats()), {"a", "b"})

    def test_making_room(self):
        self.house.full = 17_000
        words = lambda: base64.b64encode(os.urandom(3000)).decode()
        for n in range(4):
            self.a.chat("abcd"[n], words(), updated=1000 + n, pinned=n == 0)
        self.a.go(), self.b.go()
        self.a.chat("e", words(), words(), updated=2000)
        with self.a:
            self.assertFalse(self.a.sync.run())
            self.assertTrue(self.a.sync.state["crowded"])
            asked = self.a.sync.make_room()
            self.assertEqual((asked["chats"], asked["until"], any(t.get("here_only") for t in self.a.chats().values())), (3, 1003, False))
            self.a.sync.make_room(True)
        self.assertEqual((self.a.sync.state["state"], self.a.sync.state["crowded"]), ("ok", False))
        self.b.go()
        self.assertEqual((set(self.a.chats()), set(self.b.chats())), (set("abcde"), {"a", "e"}))      # the pinned one, though it is the oldest, and the new one
        with self.b:
            self.assertEqual(len(self.b.room.deleted()), 3, "they can be brought back there")

    def test_a_server_that_forgot_is_filled_again(self):
        self.a.chat("a", "One")
        self.a.go(), self.b.go()
        self.house.vaults.clear()
        self.a.go(), self.b.go()
        self.assertEqual((set(self.a.chats()), set(self.b.chats())), ({"a"}, {"a"}))

    def test_strange_things_do_no_harm(self):
        """The server, or somebody who got in there, changes and swaps things."""
        self.a.chat("a", "One"), self.a.chat("b", "Two")
        self.a.go()
        things = next(iter(self.house.vaults.values()))["things"]
        way = vault.Vault(self.cloud, self.a.home / "x")
        one, two = way.sign("chats/" + "a" * 16 + ".json"), way.sign("chats/" + "b" * 16 + ".json")
        things[one], things[two] = things[two], things[one]
        things["f" * 32] = (1, b"rubbish" * 20)
        for bad in ("../evil.json", "chats/../../evil.json", "chats/x.exe", "seen.json", "C:/evil.json", "chats/sub/x.json"):
            things[way.sign(bad)] = (1, way.shut(bad, b"{}"))
        things[way.sign("chats/" + "c" * 16 + ".json")] = (1, way.shut("chats/" + "c" * 16 + ".json", b'{"id": "x"}'))
        self.b.chat("d", "Mine")
        self.b.go()
        self.assertEqual(set(self.b.chats()), {"d"})
        self.assertEqual([p.name for p in self.b.home.rglob("*evil*")] + [p.name for p in self.b.home.rglob("*.exe")], [])

    def test_a_bomb_is_not_opened(self):
        import zlib
        way = vault.Vault(self.cloud, self.a.home / "x")
        with mock.patch.object(vault, "LONGEST", 1000):
            self.assertIsNone(way.open(way.sign("memory.txt"), way.lock.close(zlib.compress(b"memory.txt\n" + bytes(5000)))))
            self.assertEqual(way.open(way.sign("memory.txt"), way.shut("memory.txt", b"tea")), ("memory.txt", b"tea"))


if __name__ == "__main__":
    unittest.main()
