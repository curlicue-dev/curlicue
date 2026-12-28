"""OpenClaw's side of Curlicue: installing, its settings, taking turns, and who may use the door. No OpenClaw, no model, nothing online."""
import hashlib
import io
import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import claw
from harness.claw import Claw
from harness.files import CommandError
from harness.models import ModelError, Reply as ModelReply, Stopped
from tests.test_shop import model_file

# Plays npm, the gateway and the window's link, in one
PROGRAM = r'''
import http.server, json, os, sys, pathlib
words = sys.argv[1:]
if "install" in words:
    if os.environ.get("FAIL"): print("npm error no network"); sys.exit(1)
    p = pathlib.Path("node_modules/openclaw"); p.mkdir(parents=True); (p / "package.json").write_text(json.dumps({"version": "%s"})); (p / "openclaw.mjs").write_text("x")
elif "--version" in words: print("OpenClaw %s")
elif "gateway" in words:
    if os.environ.get("FAIL"): print("no luck today"); sys.exit(3)
    http.server.HTTPServer(("127.0.0.1", int(words[-1])), http.server.SimpleHTTPRequestHandler).serve_forever()
elif "dashboard" in words: print(json.dumps({"browserUrl": os.environ.get("LINK") or "http://127.0.0.1:%%d/#once" %% json.load(open(os.environ["OPENCLAW_CONFIG_PATH"]))["gateway"]["port"]}))
''' % (claw.VERSION, claw.VERSION)


class Reply:
    """What a model server sends."""
    status = 200

    def __init__(self, *pieces):
        self.pieces = list(pieces)

    def getheader(self, *_):
        return "text/event-stream"

    def read1(self, _):
        return self.pieces.pop(0) if self.pieces else b""


def Reply_(text):
    return ModelReply(text, finish="stop", speed=9)


class ClawTest(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        (self.box / "play.py").write_text(PROGRAM, "utf-8")
        good, small = self.box / "good.gguf", self.box / "plain.gguf"
        good.write_bytes(model_file())
        small.write_bytes(model_file() + b"1")
        make = lambda key, path, context: config.Model(key, key.title(), path, context, chat_about="x")
        models = {"good": make("good", good, 32768), "short": make("short", good, 8192), "gone": make("gone", self.box / "no.gguf", 32768), "plain": make("plain", small, 32768)}
        real = claw._uses_tools
        for change in (mock.patch.object(config, "MODELS", models), mock.patch.object(claw, "_uses_tools", lambda path, when: Path(path).name == "good.gguf")):
            change.start()
            self.addCleanup(change.stop)
        self.assertTrue(real)
        self.said = []
        self.claw = Claw(self.said.append, None, self.box / "program", self.box / "data", self.box / "files")
        self.claw._command = lambda *words: [sys.executable, "-I", str(self.box / "play.py"), *words]
        self.addCleanup(self.claw.shut)

    # ------------------------------------------------------------ testing the models
    def try_models(self, keys, chat):
        self.asked = []
        self.claw.models.load = lambda key, stop=None: (self.asked.append(key), setattr(self.claw.models, "key", key))
        self.claw.models.unload = lambda: self.asked.append(None)
        self.claw.models.chat = chat
        self.claw.test(keys)
        self.claw.busy.join(20)

    def test_models_are_tried_with_small_jobs(self):
        self.try_models(["good", "short", "nobody"], lambda messages, **_: Reply_("I will do it"))
        row = next(m for m in self.claw.view()["models"] if m["key"] == "good")
        self.assertEqual((self.asked, row["test"]["of"], row["test"]["speed"], self.claw.working), (["good", None], 16, 9, False))
        self.assertEqual(row["test"]["score"], 0)                 # only talking about it is not doing it
        self.assertIsNone(self.claw.view()["testing"])
        self.assertGreater(len({m["testing"]["doing"] for m in self.said if m.get("testing")}), 7)

    def test_one_that_fails_is_told_and_not_kept(self):
        def chat(*_, **__):
            raise ModelError("It stopped")
        self.try_models(["good"], chat)
        self.assertIn("It stopped", self.claw.view()["problem"])
        self.assertIsNone(next(m for m in self.claw.view()["models"] if m["key"] == "good")["test"])

    def test_the_test_can_be_stopped(self):
        def chat(*_, **__):
            threading.Thread(target=self.claw.shut).start()
            self.assertTrue(self.claw.stop.wait(5))
            raise Stopped()
        self.try_models(["good"], chat)
        self.assertEqual((self.claw.working, self.claw.view()["problem"], self.asked[-1]), (False, "", None))

    def test_nothing_to_test(self):
        for keys in ([], ["short"], ["gone"]):
            with self.assertRaises(CommandError):
                self.claw.test(keys)

    def pretend_installed(self):
        app = self.box / "program" / "app" / "node_modules" / "openclaw"
        app.mkdir(parents=True)
        (app / "package.json").write_text(json.dumps({"version": claw.VERSION}))
        (self.box / "program" / "node").mkdir()
        (self.box / "program" / "node" / "node.exe").write_bytes(b"x")

    def settle(self):
        self.claw.busy.join(30)
        return self.claw

    def start(self):
        self.pretend_installed()
        self.claw.start("good")
        self.assertEqual(self.settle().state, "running", self.claw.problem)
        return json.loads((self.box / "data" / "openclaw.json").read_text("utf-8"))

    # ------------------------------------------------------------ models
    def test_only_models_that_can_do_it(self):
        reasons = {m["key"]: m["no"] for m in self.claw.view()["models"]}
        self.assertEqual(reasons["good"], "")
        self.assertIn("16,384", reasons["short"])
        self.assertIn("Not on this computer", reasons["gone"])
        self.assertIn("tools", reasons["plain"])
        self.pretend_installed()
        for key in ("short", "gone", "plain", "unknown"):
            with self.assertRaises(CommandError):
                self.claw.start(key)

    # ------------------------------------------------------------ installing
    def install(self, damaged=False, **environment):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr(f"{claw.NODE['name']}/node.exe", "x")
        data = packed.getvalue()
        node = {**claw.NODE, "bytes": len(data), "sha256": hashlib.sha256(b"other" if damaged else data).hexdigest()}
        real_popen, real_run = claw.Job.popen, claw.subprocess.run
        play = [sys.executable, "-I", str(self.box / "play.py")]
        with mock.patch.object(claw, "NODE", node), mock.patch.object(Claw, "_open", staticmethod(lambda address: io.BytesIO(data))), \
                mock.patch.object(claw.Job, "popen", lambda job, command, **more: real_popen(job, play + command[2:], **{**more, "env": {**more["env"], **environment}})), \
                mock.patch.object(claw.subprocess, "run", lambda command, **more: real_run(play + command[2:], **more)):
            self.claw.install()
            return self.settle()

    def test_installs_in_its_own_folder(self):
        self.assertEqual(self.claw.view()["version"], "")
        self.assertEqual(self.install().problem, "")
        self.assertEqual(self.claw.view()["version"], claw.VERSION)
        self.assertEqual([p.name for p in self.box.glob("openclaw-new-*")], [])
        self.claw.files.mkdir()
        (self.claw.files / "mine.txt").write_text("x")
        self.claw.remove()
        self.assertEqual(self.claw.view()["version"], "")
        self.assertTrue((self.claw.files / "mine.txt").exists())

    def test_a_failed_install_leaves_the_old_one(self):
        self.pretend_installed()
        self.assertIn("damaged", self.install(damaged=True).problem)
        self.assertIn("no network", self.install(FAIL="1").problem)
        self.assertEqual((self.claw.state, self.claw.view()["version"]), ("off", claw.VERSION))

    def test_says_when_the_drive_is_full(self):
        with mock.patch.object(claw.shutil, "disk_usage", return_value=mock.Mock(free=10**9)), self.assertRaisesRegex(CommandError, "too little room"):
            self.claw.install()

    # ------------------------------------------------------------ settings
    def test_starts_with_careful_settings_and_keeps_yours(self):
        made = self.start()
        self.assertEqual((made["gateway"]["bind"], made["tools"]["exec"]["mode"], made["tools"]["fs"]["workspaceOnly"], made["tools"]["elevated"]["enabled"]), ("loopback", "ask", True, False))
        self.assertGreater(len(made["gateway"]["auth"]["token"]), 30)
        self.assertEqual(made["agents"]["defaults"]["model"]["primary"], "curlicue/good")
        self.claw.shut()
        made["tools"]["exec"]["mode"] = "deny"
        made["mine"] = 1
        made["gateway"]["bind"] = "lan"
        (self.box / "data" / "openclaw.json").write_text(json.dumps(made))
        self.claw.start("good")
        self.settle()
        now = json.loads((self.box / "data" / "openclaw.json").read_text("utf-8"))
        self.assertEqual((now["mine"], now["tools"]["exec"]["mode"], now["gateway"]["bind"]), (1, "deny", "loopback"))
        self.assertNotEqual(now["models"]["providers"]["curlicue"]["apiKey"], made["models"]["providers"]["curlicue"]["apiKey"])

    def test_nothing_is_reported_home(self):
        env = self.claw._env()
        self.assertEqual((env["DO_NOT_TRACK"], env["OPENCLAW_NO_AUTO_UPDATE"]), ("1", "1"))
        self.assertTrue(env["OPENCLAW_STATE_DIR"].startswith(str(self.box)))

    def test_broken_settings_are_not_overwritten(self):
        self.pretend_installed()
        (self.box / "data").mkdir()
        (self.box / "data" / "openclaw.json").write_text("{ broken")
        self.claw.start("good")
        self.assertIn("could not be read", self.settle().problem)
        self.assertEqual((self.box / "data" / "openclaw.json").read_text(), "{ broken")
        self.assertEqual(self.claw.state, "off")

    # ------------------------------------------------------------ running
    def test_a_start_that_fails_says_why(self):
        self.pretend_installed()
        with mock.patch.dict("os.environ", FAIL="1"):
            self.claw.start("good")
            self.assertIn("no luck today", self.settle().problem)
        self.assertEqual(self.claw.state, "off")

    def test_the_window_opens_only_this_computer(self):
        self.start()
        self.assertTrue(self.claw.page().startswith(f"http://127.0.0.1:{self.claw.port}/"))
        with mock.patch.dict("os.environ", LINK="http://example.com/"), self.assertRaisesRegex(CommandError, "not on this computer"):
            self.claw.page()

    def test_notices_that_it_ended(self):
        self.start()
        self.claw.process.kill()
        self.claw.process.wait(10)
        view = self.claw.view()
        self.assertEqual((view["state"], self.claw.job), ("off", None))
        self.assertIn("has ended", view["problem"])

    # ------------------------------------------------------------ the door
    def ask(self, path="/v1/chat/completions", key=None, body=b'{"messages": []}', **headers):
        door = self.claw.door
        request = urllib.request.Request(f"http://{door.address}{path}", body, {"Authorization": f"Bearer {door.key if key is None else key}", **headers})
        try:
            with urllib.request.urlopen(request, timeout=20) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def test_only_openclaw_may_use_the_door(self):
        self.start()
        self.claw.answer = lambda *_: self.fail("it got in")
        self.assertEqual(self.ask(key="")[0], 401)
        self.assertEqual(self.ask(key="guess")[0], 401)
        self.assertEqual(self.ask(Origin="http://evil.example")[0], 401)
        self.assertEqual(self.ask(Host="evil.example")[0], 401)
        self.assertEqual(self.ask("/props")[0], 404)
        self.assertEqual(self.ask(body=b"no")[0], 400)

    def test_answers_and_takes_turns(self):
        self.start()
        other = mock.Mock(working=False)
        self.claw.others = [other]
        asked = []
        with mock.patch.object(self.claw.models, "load") as load, mock.patch.object(self.claw.models, "_post", side_effect=lambda path, body, timeout: (asked.append(body), (mock.Mock(), Reply(b"data: a\n\n", b"data: b\n\n")))[1]):
            self.assertEqual(self.ask(), (200, b"data: a\n\ndata: b\n\n"))
            self.assertEqual(asked[0]["chat_template_kwargs"], {"enable_thinking": False})
            self.assertEqual(load.call_args.args[0], "good")
            other.models.unload.assert_called()
            self.assertFalse(self.claw.working)
            other.working = True                                 # Chat is answering: OpenClaw waits
            got = []
            thread = threading.Thread(target=lambda: got.append(self.ask()))
            thread.start()
            time.sleep(1)
            self.assertEqual((got, len(asked)), ([], 1))
            other.working = False
            thread.join(10)
            self.assertEqual(got[0][0], 200)

    def test_a_model_that_does_not_load_is_told(self):
        self.start()
        with mock.patch.object(self.claw.models, "load", side_effect=claw.ModelError("Too little memory")):
            status, body = self.ask()
        self.assertEqual(status, 503)
        self.assertIn(b"Too little memory", body)
        self.assertFalse(self.claw.working)


if __name__ == "__main__":
    unittest.main()
