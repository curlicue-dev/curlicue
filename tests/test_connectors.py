"""Connectors, against small services and a small program of our own. Nothing goes online."""
import http.server
import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import connectors, extras
from harness.connectors import Connectors
from harness.files import CommandError

ADD = {"name": "add", "description": "Adds two numbers", "inputSchema": {"$schema": "x", "type": "object", "properties": {"a": {"type": "number"}, "b": {"type": "number"}}, "required": ["a", "b"]}}


def answer(message):
    method = message["method"]
    if method == "initialize":
        return {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "t", "version": "1"}}
    if method == "tools/list":
        return {"tools": [{"name": "fail", "description": "Fails"}]} if message.get("params", {}).get("cursor") else {"tools": [ADD], "nextCursor": "2"}
    if message["params"]["name"] == "fail":
        return {"isError": True, "content": [{"type": "text", "text": "broken"}]}
    values = message["params"]["arguments"]
    return {"content": [{"type": "text", "text": str(values["a"] + values["b"])}, {"type": "image", "data": "x"}]}


class Service(http.server.BaseHTTPRequestHandler):
    """An MCP service, and the place where one signs in to it."""
    def log_message(self, *_):
        pass

    def give(self, status, body=b"", kind="application/json", **headers):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), **{k.replace("_", "-"): v for k, v in headers.items()}}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s, home = self.server, f"http://127.0.0.1:{self.server.server_address[1]}"
        path = urlsplit(self.path)
        if path.path == "/about":
            return self.give(200, {"resource": home + "/mcp", "authorization_servers": [home + "/login"], "scopes_supported": ["read"]})
        if path.path == "/.well-known/oauth-authorization-server/login":
            return self.give(200, {"authorization_endpoint": home + "/authorize", "token_endpoint": home + "/token", "registration_endpoint": home + "/register"})
        if path.path == "/authorize":
            s.query = {k: v[0] for k, v in parse_qs(path.query).items()}
            return self.give(302, Location=f"{s.query['redirect_uri']}?code=c1&state={s.query['state']}")
        self.give(404)

    def do_POST(self):
        s, body = self.server, self.rfile.read(int(self.headers["Content-Length"]))
        s.seen.append((self.path, dict(self.headers), body))
        if self.path == "/register":
            return self.give(201, {"client_id": "app1"})
        if self.path == "/token":
            form = {k: v[0] for k, v in parse_qs(body.decode()).items()}
            s.forms.append(form)
            s.key = f"key{len(s.forms)}"
            return self.give(200, {"access_token": s.key, "refresh_token": "r1", "expires_in": s.lasts})
        if self.path == "/moved":
            return self.give(307, Location="https://evil.example/")
        if s.key and self.headers.get("Authorization") != f"Bearer {s.key}" and self.headers.get("X-Key") != s.key:
            return self.give(401, WWW_Authenticate=f'Bearer resource_metadata="http://127.0.0.1:{s.server_address[1]}/about"')
        message = json.loads(body)
        if "id" not in message:
            return self.give(202)
        if message["method"] != "initialize" and self.headers.get("Mcp-Session-Id") != s.visit:
            return self.give(404)
        reply = {"jsonrpc": "2.0", "id": message["id"], "result": answer(message)}
        if s.events:
            told = 'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/progress","params":{}}\n\n' + "".join(f"data: {line}\n" for line in json.dumps(reply, indent=1).split("\n")) + "\n"
            return self.give(200, told.encode(), "text/event-stream", Mcp_Session_Id=s.visit)
        self.give(200, reply, Mcp_Session_Id=s.visit)


PROGRAM = '''import json, sys, os
sys.path.insert(0, os.environ["HERE"])
from tests.test_connectors import answer
print("hello there", flush=True)
for line in sys.stdin:
    m = json.loads(line)
    if "id" in m and "method" in m:
        if m["method"] == "tools/list":
            print(json.dumps({"jsonrpc": "2.0", "id": 99, "method": "roots/list"}), flush=True)
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": answer(m)}), flush=True)
        if m["method"] == "tools/call" and m["params"]["arguments"].get("a") == 13:
            sys.exit("I give up")
'''


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.home = Path(box.name)
        self.all = Connectors(folder=self.home)
        self.addCleanup(self.all.hang_up)
        self.service = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        self.service.seen, self.service.forms, self.service.key, self.service.visit, self.service.events, self.service.lasts = [], [], "", "v1", False, 3600
        threading.Thread(target=self.service.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(self.service.server_close)
        self.addCleanup(self.service.shutdown)
        self.address = f"http://127.0.0.1:{self.service.server_address[1]}/mcp"

    def one(self, **more):
        key = self.all.add("My Tools", self.address, **more)["key"]
        return self.all.row(key)

    def use(self, row, tool, values):
        return self.all.call(row, next(t for t in row["tools"] if t["name"] == tool), values)

    def test_from_adding_to_using(self):
        for self.service.events in (False, True):
            row = self.one()
            self.assertEqual((row["state"], [t["name"] for t in row["tools"]]), ("ready", ["add", "fail"]))
            text, good = self.use(row, "add", {"a": 2, "b": 3})
            self.assertEqual((text.split("\n")[0], good), ("5", True))
            self.assertEqual(self.use(row, "fail", {}), ("broken", False))
        self.assertEqual(len(Connectors(folder=self.home).rows), 2)

    def test_a_visit_that_ended_begins_again(self):
        row = self.one()
        self.service.visit = "v2"
        self.assertTrue(self.use(row, "add", {"a": 1, "b": 1})[1])

    def test_keys_are_locked_and_never_shown(self):
        self.service.key = "s3cret"
        for more in ({"token": "s3cret"}, {"token": "s3cret", "header": "X-Key"}):
            self.assertEqual(self.one(**more)["state"], "ready")
        self.assertNotIn("s3cret", (self.home / "connectors.json").read_text("utf-8"))
        self.assertNotIn("s3cret", json.dumps(self.all.view()))
        self.assertEqual(self.one(token="wrong")["state"], "sign-in")

    def test_signing_in_with_the_browser(self):
        self.service.key = "nobody has it"
        row = self.one()
        self.assertEqual(row["state"], "sign-in")
        browser = lambda page: threading.Thread(target=lambda: urllib.request.urlopen(page).read()).start()
        with mock.patch.object(connectors.sign_in, "__defaults__", (browser,)):
            self.all.sign_in(row["key"])
            for _ in range(100):
                if row["state"] == "ready":
                    break
                time.sleep(0.05)
        self.assertEqual((row["state"], self.service.query["code_challenge_method"], self.service.query["scope"]), ("ready", "S256", "read"))
        form = self.service.forms[0]
        self.assertEqual((form["code"], form["client_id"], form["resource"]), ("c1", "app1", self.address))
        import base64
        import hashlib
        self.assertEqual(base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"].encode()).digest()).rstrip(b"=").decode(), self.service.query["code_challenge"])
        with mock.patch.object(connectors.time, "time", return_value=time.time() + 4000):       # an hour later it gets a new key by itself
            self.assertTrue(self.use(row, "add", {"a": 1, "b": 1})[1])
        self.assertEqual(self.service.forms[-1]["grant_type"], "refresh_token")

    def test_a_key_is_never_handed_on(self):
        self.address = self.address.replace("/mcp", "/moved")
        row = self.one(token="s3cret")
        self.assertEqual((row["state"], "moved to https://evil.example/" in row["problem"]), ("problem", True))

    def test_addresses(self):
        for bad in ("http://example.com/mcp", "ftp://x/", "", "https://u:p@example.com/", "file:///c:/x"):
            with self.subTest(bad=bad), mock.patch.object(connectors, "_at_home", return_value=False), self.assertRaises(CommandError):
                self.all.add("x", bad)
        for bad in ({}, {"address": self.address, "command": "x"}, {"address": self.address, "token": "a\r\nB: c"}, {"address": self.address, "token": "a", "header": "A B"}, {"command": "no-such-program-here"}):
            with self.subTest(bad=bad):
                try:
                    self.assertEqual(self.all.row(self.all.add("x", **bad)["key"])["state"], "problem")
                except CommandError:
                    pass
        self.assertFalse([r for r in self.all.rows if r["state"] == "ready"])

    def test_an_address_as_people_write_it(self):
        for home, wanted in ((False, "https://example.com/api/mcp"), (True, "http://example.com/api/mcp")):
            with mock.patch.object(connectors, "_at_home", return_value=home):
                self.assertEqual(connectors.check_address(" example.com/api/mcp "), wanted)

    def test_a_program(self):
        file = self.home / "my server.py"
        file.write_text(PROGRAM, "utf-8")
        row = self.all.row(self.all.add("Mine", command=f'"{sys.executable}" "{file}"', env={"HERE": str(Path(__file__).parents[1])})["key"])
        self.assertEqual((row["state"], row["problem"]), ("ready", ""))
        self.assertEqual(self.use(row, "add", {"a": 13, "b": 1})[0].split("\n")[0], "14")      # and then it ends
        time.sleep(0.5)
        self.assertEqual(self.use(row, "add", {"a": 1, "b": 1})[0].split("\n")[0], "2")
        process = self.all.lines[row["key"]].process
        self.all.remove(row["key"])
        process.wait(5)
        self.assertEqual(self.all.rows, [])

    def test_what_the_model_is_told(self):
        row = self.one()
        self.all.set_tool(row["key"], "fail", on=False)
        listed, known = self.all.functions([row["key"]])
        self.assertEqual([f["function"]["description"] for f in listed], ["Adds two numbers"])
        self.assertRegex(listed[0]["function"]["name"], r"^my_tools_[0-9a-f]{3}__add$")
        self.assertNotIn("$schema", listed[0]["function"]["parameters"])
        self.assertEqual(self.all.functions(["mcp-00000000"]), ([], {}))
        self.assertEqual(extras.valid(["maps", row["key"], "mcp-../x", "zz"]), ("maps", row["key"]))
        self.assertEqual(extras.teach([row["key"]]), "")
        self.assertIn("not functions", extras.teach(["maps", row["key"]]))
        self.assertNotIn("not functions", extras.teach(["maps"]))

    def test_the_suggested_ones(self):
        for s in self.all.view()["suggested"]:
            self.assertTrue(s["address"].startswith("https://") and set(s) == {"name", "address", "about", "sign_in"})


if __name__ == "__main__":
    unittest.main()
