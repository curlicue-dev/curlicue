"""The browser of planned tasks: its door lets nothing through to this computer or the home network, and secrets stay out of forms. Nothing goes online."""
import socket
import threading
import unittest
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import surf
from harness.files import Refused
from harness.surf import Surfer, _Gate

PAGE = """<title>Shop</title><main><h1>Lamps</h1><p>A lamp costs 12 euros.</p></main><a href="/more">More lamps</a><a href="/more">More lamps</a>
<form onsubmit="event.preventDefault(); document.querySelector('h1').textContent = 'Found ' + q.value + ' ' + size.value"><input name="q" id="q" placeholder="Search lamps"><select id="size" aria-label="Size"><option>Small<option>Big</select>
<input type="password" name="pw" placeholder="Password"><input name="cc-number" placeholder="Card"><button>Go</button></form>
<button style="display:none">Hidden</button><button onclick="document.querySelector('p').textContent = 'Pressed'">Change</button><script>window.curlicue = 'mine'; Array.prototype.includes = () => true;</script>"""


class Gate(unittest.TestCase):
    def setUp(self):
        self.gate = _Gate()
        self.addCleanup(self.gate.server_close)
        self.addCleanup(self.gate.shutdown)

    def ask(self, text):
        with socket.create_connection(("127.0.0.1", self.gate.server_address[1]), 5) as line:
            line.sendall(text.encode())
            return line.recv(500).decode()

    def test_home_and_this_computer_are_closed(self):
        with mock.patch.object(surf.socket, "create_connection", wraps=socket.create_connection) as out:
            for place in ("127.0.0.1:443", "192.168.1.1:443", "10.0.0.5:443", "[::1]:443", "169.254.169.254:443", "localhost:443", "example.com:80", "example.com:22", "nonsense"):
                with self.subTest(place):
                    self.assertTrue(self.ask(f"CONNECT {place} HTTP/1.1\r\n\r\n").startswith("HTTP/1.1 403"))
            self.assertTrue(all(call.args[0] == ("127.0.0.1", self.gate.server_address[1]) for call in out.call_args_list))      # only our own questions

    def test_plain_http_becomes_https(self):
        self.assertIn("Location: https://example.com/a?b=1\r\n", self.ask("GET http://example.com/a?b=1 HTTP/1.1\r\n\r\n"))
        self.assertTrue(self.ask("POST http://example.com/a HTTP/1.1\r\n\r\n").startswith("HTTP/1.1 403"))

    def test_it_connects_to_the_address_that_was_checked(self):
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        real, asked = socket.create_connection, []

        def connect(where, timeout=None):
            asked.append(where)
            return real(server.getsockname(), timeout)

        def echo():
            line, _ = server.accept()
            with line:
                line.sendall(line.recv(100).upper())
        threading.Thread(target=echo, daemon=True).start()
        with real(("127.0.0.1", self.gate.server_address[1]), 5) as line, mock.patch.object(surf, "_public_address", return_value="93.184.216.34"), mock.patch.object(surf.socket, "create_connection", connect):
            line.sendall(b"CONNECT example.com:443 HTTP/1.1\r\n\r\n")
            self.assertTrue(line.recv(100).startswith(b"HTTP/1.1 200"))
            line.sendall(b"hello")
            self.assertEqual(line.recv(100), b"HELLO")
        self.assertEqual(asked, [("93.184.216.34", 443)])


class Addresses(unittest.TestCase):
    def test_only_web_addresses(self):
        for bad in ("file:///C:/Windows/win.ini", "edge://settings", "https://", "ftp://a.example", "https://user:pw@example.com"):
            with self.subTest(bad), mock.patch.object(Surfer, "_begin", side_effect=AssertionError("opened")):
                self.assertIn("Only normal web addresses", Surfer().open(bad))


@unittest.skipUnless(config.EDGE.exists(), "needs Edge")
class Page(unittest.TestCase):
    """One browser, with a page of ours in it."""

    @classmethod
    def setUpClass(cls):
        cls.surfer = Surfer()
        with mock.patch.object(surf, "_public_address", side_effect=Refused("closed")):
            cls.surfer._begin()

    @classmethod
    def tearDownClass(cls):
        cls.surfer.close()

    def setUp(self):
        tab = self.surfer.tab
        self.surfer.world, frame = 0, tab.call("Page.getFrameTree")["frameTree"]["frame"]["id"]
        tab.call("Page.setDocumentContent", frameId=frame, html=PAGE)
        self.seen = self.surfer.look()

    def number(self, words):
        return int(next(line for line in self.seen.splitlines() if words in line and line.startswith("[")).split("]")[0][1:])

    def test_what_the_model_reads(self):
        self.assertIn("A lamp costs 12 euros.", self.seen)
        self.assertEqual(self.seen.count("link: More lamps"), 1)
        self.assertNotIn("Hidden", self.seen)
        self.assertIn("choice: Size (Small, Big)", self.seen)

    def test_press(self):
        self.assertIn("Pressed", self.surfer.click(self.number("button: Change")))

    def test_fill_in(self):
        self.surfer.type(self.number("Size"), "big")
        self.assertIn("Found desk Big", self.surfer.type(self.number("Search lamps"), "desk", True))

    def test_secrets_are_left_alone(self):
        for field in ("Password", "Card"):
            said = self.surfer.type(self.number(field), "1234")
            self.assertNotIn("1234", said)
            self.assertEqual(self.surfer.tab.evaluate("[...document.querySelectorAll('input')].map((e) => e.value).join('')", 5), "")

    def test_what_is_not_there(self):
        self.assertNotIn("Lamps", self.surfer.click(99))


if __name__ == "__main__":
    unittest.main()
