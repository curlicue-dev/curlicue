"""A second engine. A made-up Strata stands in for it: a strata.cmd whose launcher leaves a server behind and ends, as the real one does."""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402
from harness import strata                                  # noqa: E402
from harness.files import CommandError                      # noqa: E402
from harness.models import ModelError, ModelManager, NeedsUser, Stopped      # noqa: E402

FAKE = r'''
import http.server, json, os, subprocess, sys, time, urllib.request
from pathlib import Path
home, args = Path(__file__).parent, sys.argv[1:]
with open(home / "calls.txt", "a", encoding="utf-8") as f:
    f.write(json.dumps({"args": args, "env": {k: v for k, v in os.environ.items() if k.startswith(("STRATA", "CURLICUE_STRATA"))}}) + "\n")
value = lambda name: args[args.index(name) + 1]
mode = (home / "mode.txt").read_text() if (home / "mode.txt").exists() else ""
if args[0] == "serve":
    key, port = os.environ[args[2]], int(args[1])
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def send(self, status, said):
            data = json.dumps(said).encode(); self.send_response(status); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        def do_GET(self): self.send(200, {"status": "ok", "loaded": not (home / "loading").exists()})
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.headers.get("Authorization") != f"Bearer {key}": return self.send(401, {"error": "no key"})
            (home / "asked.json").write_text(json.dumps({"path": self.path, "body": body}))
            self.send_response(200); self.end_headers()
            def say(d): self.wfile.write(b"data: " + json.dumps(d).encode() + b"\n\n"); self.wfile.flush(); time.sleep(0.01)
            if body.get("reasoning_effort") != "none":
                for w in ("Let me ", "see."): say({"choices": [{"delta": {"reasoning_content": w}}]})
            for w in ("Hello ", "from ", "the ", "other ", "one."): say({"choices": [{"delta": {"content": w}}]})
            say({"choices": [{"delta": {}, "finish_reason": "stop"}]})
            say({"choices": [], "usage": {"prompt_tokens": 1234, "completion_tokens": 7}})
            self.wfile.write(b"data: [DONE]\n\n")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
if "--stop" in args:
    sys.exit(0)
if mode == "broken":
    print("error: no engine for this model"); sys.exit(3)
if mode == "nothing":
    print("Strata couldn't find an engine for this computer"); sys.exit(0)
subprocess.Popen([sys.executable, __file__, "serve", value("--port"), value("--api-key-env")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x8000000)
time.sleep(0.3)
'''


class WithStrata(unittest.TestCase):
    def setUp(self):
        self.box = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.box, ignore_errors=True)
        (self.box / "fake.py").write_text(FAKE, "utf-8")
        (self.box / "strata.cmd").write_text(f'@"{sys.executable}" "{self.box / "fake.py"}" %*\r\n', "utf-8")
        (self.box / "a model.gguf").write_bytes(b"x" * 1000)
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        logs, chats = self.box / "logs", self.box / "chats"
        logs.mkdir(), chats.mkdir()
        for patch in (mock.patch.object(config, "DATA_DIR", self.box), mock.patch.object(config, "MODEL_PORT", self.port), mock.patch.object(config, "LOGS_DIR", logs), mock.patch.object(config, "CHATS_DIR", chats), mock.patch("harness.monitor.free_mb", return_value=9000),
                      mock.patch("harness.monitor.model_programs", return_value=[]), mock.patch("harness.monitor.gpu_mb", return_value=0), mock.patch.dict(os.environ, {"STRATA_ROUTE_PRIOR": "1.5", "STRATA_ROUTE_TAIL_SKIP": "7"})):
            patch.start()
            self.addCleanup(patch.stop)
        self.model = config.Model("m-strata", "Made up (Strata)", self.box / "a model.gguf", 8192, engine="strata", program=self.box / "strata.cmd", flags=("--vision", "off"), sampling={"top_k": 20})
        self.models = ModelManager()
        self.models.catalogue = {"m-strata": self.model}
        self.addCleanup(self.models.unload)

    def calls(self):
        return [json.loads(line) for line in (self.box / "calls.txt").read_text("utf-8").splitlines()]

    def gone(self):
        end = time.monotonic() + 5
        while strata.health() is not None and time.monotonic() < end:
            time.sleep(0.05)
        return strata.health() is None

    def test_from_the_start_to_the_end(self):
        self.models.load("m-strata")
        started, secret = self.calls()[0], self.models.api_key
        self.assertEqual(started["args"][:5], ["launch", "--model-path", str(self.model.path), "--context", "8192"])
        self.assertEqual(started["args"][-2:], ["--yes", "--no-tui"])
        self.assertIn("local", started["args"])
        self.assertNotIn(secret, " ".join(started["args"]), "others can read a command line")
        env = started["env"]
        self.assertEqual((env[strata.KEY], env["STRATA_NO_AUTO_UPDATE"], env["STRATA_UPDATE_CHECK"], env["STRATA_ROUTE_TAIL_SKIP"], "STRATA_ROUTE_PRIOR" in env), (secret, "1", "0", "0", False))
        self.assertIsNone(self.models.process.poll(), "the launcher has ended, its server has not")
        reply = self.models.chat([{"role": "user", "content": "Hi"}], thinking=True, budget=300, grammar="root ::= x")
        self.assertEqual((reply.text, reply.thinking, reply.tokens, reply.prompt_tokens, reply.finish), ("Hello from the other one.", "Let me see.", 7, 1234, "stop"))
        self.assertGreater(reply.speed, 0)
        asked = json.loads((self.box / "asked.json").read_text())
        self.assertEqual((asked["path"], asked["body"]["thinking_budget_tokens"], asked["body"]["top_k"], asked["body"]["model"]), ("/v1/chat/completions", 300, 20, "strata"))
        self.assertFalse({"grammar", "cache_prompt", "timings_per_token", "chat_template_kwargs"} & set(asked["body"]))
        self.assertEqual(self.models.chat([{"role": "user", "content": "Hi"}]).thinking, "")
        self.assertEqual(json.loads((self.box / "asked.json").read_text())["body"]["reasoning_effort"], "none")
        self.models.unload()
        self.assertTrue(self.gone(), "nothing is left behind")
        self.assertEqual(self.calls()[-1]["args"], ["launch", "--stop", "--preset", strata.name(self.model)], "only our own is asked to stop")

    def test_the_server_dies(self):
        self.models.load("m-strata")
        self.models.job.kill()
        self.assertTrue(self.gone())
        self.assertIsNotNone(self.models.process.poll())
        with self.assertRaises(ModelError):
            self.models.chat([{"role": "user", "content": "Hi"}])

    def test_it_does_not_start(self):
        for mode in ("broken", "nothing"):
            (self.box / "mode.txt").write_text(mode)
            with self.assertRaisesRegex(ModelError, "did not open"):
                self.models.load("m-strata")
            self.assertIsNone(self.models.process)

    def test_it_says_why_it_refuses(self):
        """FOUND on a real computer: Strata said that the saved launch belonged to another model, and the user read that Windows had too little memory."""
        (self.box / "mode.txt").write_text("broken")
        with mock.patch.object(self.models, "_said", lambda key: "The saved launch belongs to another model.\nRun again with --name."), mock.patch("harness.models.monitor.promise_mb", return_value=10), \
                self.assertRaisesRegex(ModelError, "Strata refused it") as said:
            self.models.load("m-strata")
        self.assertIn("belongs to another model", said.exception.detail)

    def test_each_file_has_a_launch_of_its_own(self):
        sizes = []
        for name in ("a.gguf", "b.gguf"):
            (self.box / name).write_bytes(b"GGUF")
            sizes.append(strata.name(mock.Mock(path=self.box / name)))
        self.assertNotEqual(*sizes)
        self.assertEqual(sizes[0], strata.name(mock.Mock(path=self.box / "a.gguf")))
        self.assertRegex(sizes[0], "^Curlicue-[0-9a-f]{10}$")

    def test_stopped_while_it_gets_ready(self):
        (self.box / "loading").write_text("")
        stop = threading.Event()
        threading.Timer(1.5, stop.set).start()
        with self.assertRaises(Stopped):
            self.models.load("m-strata", stop)
        self.assertTrue(self.gone())

    def test_what_it_is_not_given(self):
        odd = replace(self.model, path=self.box / "a & calc.gguf")
        odd.path.write_bytes(b"x")
        self.models.catalogue = {"m-strata": odd}
        with self.assertRaisesRegex(NeedsUser, "has a sign"):
            self.models.load("m-strata")
        self.models.catalogue = {"m-strata": self.model}
        self.models.private = True
        with self.assertRaisesRegex(NeedsUser, "private mode"):
            self.models.load("m-strata")
        self.models.private = False
        self.models.load("m-strata")
        other = ModelManager()                                   # somebody else's server at our address is neither used nor stopped
        other.catalogue = self.models.catalogue
        with self.assertRaisesRegex(NeedsUser, "Another program"):
            other.load("m-strata")
        self.assertIsNotNone(strata.health())

    def test_lengths_are_guessed_high(self):
        text = "The quick brown fox jumps over the lazy dog. " * 100      # about 1,000 tokens
        self.assertGreater(strata.about_tokens([{"role": "user", "content": text}]), 1000)
        self.assertGreater(strata.about_tokens([{"role": "user", "content": [{"type": "text", "text": "x"}, {"type": "image_url", "image_url": {}}]}]), 1000)

    def test_the_usual_tests_measure_it(self):
        from harness.workshop import Workshop
        with mock.patch.dict(config.MODELS, {"m-strata": self.model}, clear=True), mock.patch.object(config, "NO_MODELS", False), mock.patch("harness.workshop.RESULTS", self.box / "results.json"), mock.patch("harness.speeds.note"):
            room = Workshop()
            self.assertRaisesRegex(CommandError, "own settings", room.start, "m-strata", "tune")
            room.start("m-strata", "quick")
            room.thread.join(40)
            self.assertEqual((room.working, room.now["problem"]), (False, ""))
            self.assertGreater(room.now["quick"]["writing"], 0)
            self.assertEqual(json.loads((self.box / "results.json").read_text())["m-strata"]["quick"]["of"], room.now["quick"]["of"])
            room.models.unload()
        self.assertTrue(self.gone())

    def test_which_kinds_it_runs(self):
        from tests.test_shop import model_file
        known = json.loads((config.PROJECT_DIR / "profiles" / "starters.json").read_text("utf-8"))["strata"]["kinds"][0]
        for kind, right in ((known, True), ("somethingelse", False)):
            file = self.box / f"{kind}.gguf"
            file.write_bytes(model_file(kind))
            self.assertEqual(strata.runs(file), right)
        (self.box / "broken.gguf").write_bytes(b"no")
        self.assertEqual([strata.runs(self.box / n) for n in ("broken.gguf", "missing.gguf")], [False, False])

    def test_linking_and_private_mode(self):
        from harness.private import PrivateRoom
        from harness.shop import Shop
        shop, plain = Shop(), config.Model("plain", "Plain", self.model.path, 8192, chat_about="x")
        saved = {}
        with mock.patch.object(config, "NO_MODELS", False), mock.patch.dict(config.MODELS, {"plain": plain}, clear=True), mock.patch.object(strata, "program", return_value=self.model.program), \
                mock.patch.object(Shop, "_save", staticmethod(lambda change: change(saved))), mock.patch.object(config, "linked", lambda: saved):
            key = shop.with_strata("plain")
            self.assertEqual((key, config.MODELS[key].engine, config.MODELS[key].path, config.MODELS[key].program), ("plain-strata", "strata", plain.path, self.model.program))
            self.assertRaisesRegex(CommandError, "already", shop.with_strata, "plain")
            self.assertRaises(CommandError, shop.with_strata, key)
            self.assertNotIn(key, [c["key"] for c in PrivateRoom.choices()])
            with mock.patch.object(config, "model_folders", return_value=[self.box]):
                self.assertRaisesRegex(CommandError, "uses the same file", shop.delete, key, True)
            self.assertTrue(plain.path.exists())
            shop.unlink(key)
            self.assertEqual(list(config.MODELS), ["plain"])
        with mock.patch.object(strata, "program", return_value=None):
            self.assertRaisesRegex(CommandError, "not on this computer", shop.with_strata, "plain")


if __name__ == "__main__":
    unittest.main()
