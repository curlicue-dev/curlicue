"""Other programs use the models through an address. Who has the key gets an answer, a web page never does, and everybody waits for their turn."""
import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import lend
from harness.lend import Lend, checked

HELLO = {"model": "small", "messages": [{"role": "user", "content": "Hello"}]}


class Answer:
    status = 200

    def __init__(self, pieces):
        self.pieces = list(pieces)

    def getheader(self, name, other=None):
        return "text/event-stream"

    def read1(self, size):
        time.sleep(0.02)
        return self.pieces.pop(0) if self.pieces else b""


class Lending(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        file = Path(box.name) / "m.gguf"
        file.write_bytes(b"x")
        models = {k: config.Model(k, n, file, 8192, chat_about="Good", sampling={"top_k": 20}) for k, n in (("big", "Big One"), ("small", "Small One"))}
        models["second"] = config.Model("second", "Second", file, 8192, chat_about="Good", engine="strata")
        p = mock.patch.object(config, "MODELS", models)
        p.start()
        self.addCleanup(p.stop)
        self.file, self.sent, self.loaded, self.hold = Path(box.name) / "lend.json", [], [], threading.Event()
        self.hold.set()
        self.room = Lend(file=self.file, port=0)
        self.room.models.load = lambda key, stop=None: (self.loaded.append(key), self.hold.wait(10))
        self.room.models._post = lambda path, body, timeout=0: (self.sent.append(body), (mock.Mock(), Answer([b"data: one\n\n", b"data: two\n\n"])))[1]
        self.room.models.unload = lambda: None
        self.addCleanup(self.room.close)
        self.room.switch(True)
        self.port = self.room.door.server_address[1]

    def ask(self, method="POST", path="/v1/chat/completions", body=HELLO, **headers):
        line = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        line.request(method, path, None if method == "GET" else body if isinstance(body, bytes) else json.dumps(body), {"Authorization": f"Bearer {self.room.key}", **headers})
        answer = line.getresponse()
        said = answer.status, answer.read().decode()
        line.close()
        return said

    def test_who_has_the_key_gets_an_answer(self):
        self.assertEqual(self.ask(), (200, "data: one\n\ndata: two\n\n"))
        self.assertEqual((self.loaded, self.sent), (["small"], [{"top_k": 20, "messages": HELLO["messages"], "chat_template_kwargs": {"enable_thinking": False}}]))
        self.assertEqual([lend.checked({**HELLO, **more})["chat_template_kwargs"] for more in ({"reasoning_effort": "high"}, {"reasoning_effort": "none"}, {"chat_template_kwargs": {"enable_thinking": True}}, {"chat_template_kwargs": 3})],
                         [{"enable_thinking": True, "reasoning_effort": "high"}, {"enable_thinking": False}, {"enable_thinking": True}, {"enable_thinking": False}])
        self.assertEqual([m["id"] for m in json.loads(self.ask("GET", "/v1/models")[1])["data"]], ["big", "small"])
        self.ask(body={**HELLO, "model": "gpt-something"})
        self.assertEqual(self.loaded[-1], "big")
        self.ask(body={**HELLO, "model": "Small One"})
        self.assertEqual((self.loaded[-1], self.room.view()["served"]), ("small", 3))

    def test_who_is_turned_away(self):
        for more in ({"Authorization": "Bearer wrong"}, {"Authorization": ""}, {"Origin": "https://example.org"}, {"Origin": "null"}, {"Host": "evil.example"}):
            for method, path in (("POST", "/v1/chat/completions"), ("GET", "/v1/models")):
                self.assertEqual(self.ask(method, path, **more)[0], 401, more)
        self.assertEqual(self.ask(path="/slots")[0], 404)
        self.assertEqual(self.ask(body=b"{")[0], 400)
        self.assertEqual((self.sent, self.loaded), ([], []))
        old = self.room.key
        self.room.new_key()
        self.assertEqual(self.ask(Authorization=f"Bearer {old}")[0], 401)

    def test_no_wish_reaches_further_than_it_may(self):
        picture = lambda url: {"messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": url}}]}]}
        for address in ("file:///C:/Users/me/secret.png", "http://192.168.1.1/x.png", "C:/x.png"):
            with self.assertRaises(ValueError):
                checked(picture(address))
        self.assertTrue(checked(picture("data:image/png;base64,AAAA")))
        for wrong in ([], {}, {"messages": []}, {"messages": ["x"]}, {"messages": [{"content": [{"type": "file"}]}]}):
            with self.assertRaises(ValueError):
                checked(wrong)
        self.assertEqual(checked({**HELLO, "id_slot": 1, "lora": [], "api_key": "x"}), {"messages": HELLO["messages"], "chat_template_kwargs": {"enable_thinking": False}})

    def test_everybody_waits_for_their_turn(self):
        self.hold.clear()
        said = []
        guests = [threading.Thread(target=lambda: said.append(self.ask()[0])) for _ in range(2)]
        for g in guests:
            g.start()
        end = time.monotonic() + 8
        while (not self.loaded or len(self.room.queue) != 1) and time.monotonic() < end:
            time.sleep(0.05)
        self.assertEqual((len(self.loaded), len(self.room.queue), self.room.working), (1, 1, True))
        self.room.unqueue(self.room.queue[0]["key"])             # taken out in the window
        self.hold.set()
        for g in guests:
            g.join(10)
        self.assertEqual(sorted(said), [200, 503])

    def test_it_stays_as_it_was_left(self):
        key = self.room.key
        self.room.switch(False)
        self.assertFalse(self.room.view()["on"])
        again = Lend(file=self.file, port=0)
        again.wake()
        self.assertFalse(again.view()["on"])
        again.switch(True)
        self.assertEqual(again.key, key)
        again.close()
        third = Lend(file=self.file, port=0)
        third.wake()
        self.assertTrue(third.view()["on"])
        third.close()

    def test_a_taken_address_is_said(self):
        other = Lend(file=self.file.with_name("b.json"), port=self.port)
        with self.assertRaises(lend.CommandError):
            other.switch(True)
        self.assertIn("Another program", other.view()["problem"])


if __name__ == "__main__":
    unittest.main()
