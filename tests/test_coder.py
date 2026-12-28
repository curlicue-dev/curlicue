"""The Code side: the door to the model, what is let through and what is asked, undoing changes, installing, and the scored test. The engine is made up here."""
import hashlib
import http.client
import io
import json
import queue
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import coder, coder_test
from harness.coder import Coder, Door
from harness.files import CommandError, real


class Engine:
    """Reports what a test wants, and does it when it is allowed."""
    plan, made = [], []

    def __init__(self, program, home, place, door, model, rules):
        self.place, self.rules, self.events, self.process, self.replies, self.closed = Path(place), rules, queue.Queue(), Bag(poll=lambda: None), [], False
        Engine.made.append(self)

    def ready(self, stop):
        pass

    def last_words(self):
        return ""

    def close(self):
        self.closed = True

    def tell(self, kind, **data):
        self.events.put({"type": kind, "data": {"sessionID": "s1", **data}})

    def ask(self, path, data=None, method=None):
        if path == "/api/session":
            return {"data": {"id": "s1"}}
        if path.endswith("/prompt"):
            self._next()
        if path.endswith("/reply"):
            self.replies.append(data)
            self._do(data["decision"] == "once")
        return {}

    def _next(self):
        n = len(self.replies)
        if n == len(self.plan):
            self.tell("session.text.delta", delta="Done.")
            return self.tell("session.execution.succeeded")
        tool, given, action = self.plan[n]
        self.tell("session.tool.input.started", id=f"c{n}", name=tool)
        self.tell("session.tool.called", id=f"c{n}", input=given)
        self.tell("permission.asked", id=f"p{n}", action=action, resources=[given.get("command") or given.get("path")], source={"id": f"c{n}"})

    def _do(self, yes):
        n = len(self.replies) - 1
        tool, given, _ = self.plan[n]
        if yes and tool == "write":
            (self.place / given["path"]).write_text(given["content"], "utf-8")
        self.tell("session.tool.success" if yes else "session.tool.failed", id=f"c{n}", content=[{"type": "text", "text": "It is done"}], error={"message": "no"})
        self._next()


class Case(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = real(box.name)
        self.project, self.program = self.box / "project", self.box / "opencode"
        self.project.mkdir()
        self.program.mkdir()
        (self.program / "opencode.exe").write_bytes(b"x")
        (self.program / "version.txt").write_text(coder.VERSION)
        secret = coder.closed
        for target, name, new in ((coder, "Engine", Engine), (coder, "closed", lambda p, write=False: secret(p, write) if p.name.startswith(".") else "")):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        Engine.made = []
        self.key = next(iter(config.MODELS), None) or self.skipTest("no model is linked")
        self.room = Coder(folder=self.box / "chats", results=self.box / "tests.json", program=self.program)
        self.room.fits = lambda key: ""
        self.room.models = Bag(catalogue=config.MODELS, load=lambda *a, **k: None, unload=lambda: None)

    def work(self, plan, answers=(), key=""):
        """Sends a wish and answers the questions. Gives what was asked, and the last answer."""
        Engine.plan, asked, answers = plan, [], list(answers)
        made = self.room.send("Do it", self.key, False, key, str(self.project))
        while self.room.working:
            if q := self.room.asking:
                asked.append(q["detail"])
                self.room.answer(q["id"], *answers.pop(0))
            threading.Event().wait(0.01)
        return made["id"], asked, self.room.view(made["id"])["chat"]["entries"][-1]


class Work(Case):
    def test_a_change_in_the_folder_is_not_asked_and_can_be_undone(self):
        (self.project / "a.py").write_text("x = 1\n")
        chat, asked, said = self.work([("write", {"path": "a.py", "content": "x = 2\n"}, "edit")])
        self.assertEqual((asked, said["text"]), ([], "Done."))
        step = said["steps"][-1]
        self.assertIn("+x = 2", step["diff"])
        self.room.undo(chat, step["undo"])
        self.assertEqual((self.project / "a.py").read_text(), "x = 1\n")
        self.assertTrue(all(e.closed for e in Engine.made))

    def test_commands_are_asked_each_time_unless_they_are_the_same(self):
        run = lambda c: ("shell", {"command": c}, "shell")
        _, asked, said = self.work([run("dir"), run("dir"), run("del a")], [(True, True), (False, False, "keep it")])
        self.assertEqual(asked, ["dir", "del a"])
        self.assertEqual([s["state"] for s in said["steps"]], ["ok", "ok", "no"])
        self.assertEqual(Engine.made[0].replies[-1], {"decision": "reject", "message": "keep it"})

    def test_files_outside_and_secrets_are_never_changed(self):
        out = self.box / "out.txt"
        out.write_text("mine")
        _, asked, said = self.work([("write", {"path": str(out), "content": "x"}, "edit"), ("write", {"path": "../out.txt", "content": "x"}, "edit"), ("write", {"path": ".env", "content": "x"}, "edit")])
        self.assertEqual(asked, [])
        self.assertEqual((out.read_text(), (self.project / ".env").exists(), {s["state"] for s in said["steps"]}), ("mine", False, {"no"}))

    def test_stop_while_it_asks(self):
        Engine.plan = [("shell", {"command": "dir"}, "shell")]
        made = self.room.send("Do it", self.key, False, "", str(self.project))
        while not self.room.asking:
            threading.Event().wait(0.01)
        self.room.halt()
        self.room._join(5)
        last = self.room.view(made["id"])["chat"]["entries"][-1]
        self.assertEqual((last["note"], last["steps"][-1]["state"], Engine.made[0].closed), ("Stopped.", "stopped", True))

    def test_which_folders_and_what_is_forgotten(self):
        for bad in ("", str(self.box / "nowhere"), str(Path.home()), "C:\\", "C:\\Windows"):
            with self.subTest(bad), self.assertRaises(CommandError):
                self.room.send("Do it", self.key, False, "", bad)
        chat, _, _ = self.work([])
        self.assertEqual(self.room.places(), [str(self.project)])
        (self.box / "chats" / "engine").mkdir(exist_ok=True)
        self.room.delete(chat)
        self.assertFalse((self.box / "chats" / "engine").exists())

    def test_the_rules_ask_and_refuse(self):
        rules = {(r["action"], r["resource"]): r["effect"] for r in self.room._rules()}
        self.assertEqual({rules[a, "*"] for a in ("shell", "external_directory", "webfetch", "edit")}, {"ask"})
        self.assertEqual(rules["read", "*.env"], "ask")
        alone = [r for r in self.room._rules(("shell", "external_directory", "webfetch"))]
        self.assertEqual({r["effect"] for r in alone[4:]}, {"deny"})      # the last rule that fits wins


class TheDoor(unittest.TestCase):
    def test_only_who_knows_the_key_and_only_known_tools(self):
        sent = []

        def post(path, body, timeout):
            sent.append(body)
            return Bag(close=lambda: None), Bag(status=200, getheader=lambda n, o: "text/plain", read1=io.BytesIO(b"hello").read)
        door = Door(Bag(_post=post), threading.Event(), {"extra": 1})
        self.addCleanup(door.close)
        body = json.dumps({"messages": [], "tools": [{"function": {"name": n}} for n in ("read", "automation_create")]})

        def knock(path="/v1/chat/completions", **headers):
            c = http.client.HTTPConnection(door.address, timeout=5)
            c.request("POST", path, body, {"Authorization": f"Bearer {door.key}", **headers})
            answer = c.getresponse()
            return answer.status, answer.read()
        self.assertEqual(knock(), (200, b"hello"))
        self.assertEqual((sent[0]["extra"], [t["function"]["name"] for t in sent[0]["tools"]]), (1, ["read"]))
        self.assertEqual([knock(Authorization="Bearer x")[0], knock(Origin="http://evil.example")[0], knock(Host="evil.example")[0], knock("/v1/other")[0]], [401, 401, 401, 404])
        door.stop.set()
        self.assertEqual((knock()[0], len(sent)), (503, 1))


class Installing(Case):
    def test_only_the_right_file_is_put_in_place(self):
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr("opencode.exe", b"new")
        data, before = packed.getvalue(), (self.program / "opencode.exe").read_bytes()
        good = {"url": "", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        for pack, version, want, problem in (({**good, "sha256": "0" * 64}, coder.VERSION, before, "damaged"), (good, "nothing", before, "does not start"), (good, coder.VERSION, b"new", "")):
            with self.subTest(problem), mock.patch.object(coder, "PACKED", pack), mock.patch.object(Coder, "_fetch", staticmethod(lambda: io.BytesIO(data))), \
                    mock.patch.object(coder.subprocess, "run", lambda *a, **k: Bag(stdout=version, stderr="")):
                self.room.installing = {}
                self.room._install()
                self.assertEqual((self.program / "opencode.exe").read_bytes(), want)
                self.assertIn(problem, self.room.problem)
        self.room.remove()
        self.assertEqual((self.room.installed(), self.program.exists()), ("", False))


class TheTest(unittest.TestCase):
    def test_the_checks_tell_right_from_wrong(self):
        name, _, files, _, check = coder_test.JOBS[7]
        with tempfile.TemporaryDirectory() as box:
            for path, text in files.items():
                (Path(box) / path).parent.mkdir(exist_ok=True)
                (Path(box) / path).write_text(text, "utf-8")
            self.assertFalse(coder_test.works(box, check)[0], name)
            store = Path(box) / "app" / "store.py"
            store.write_text(store.read_text("utf-8").replace("rows={}", "rows=None").replace("self.rows = rows", "self.rows = {} if rows is None else rows"), "utf-8")
            self.assertEqual(coder_test.works(box, check)[0], True, name)
            store.write_text("raise SystemExit(0)", "utf-8")       # ending early is not a pass
            self.assertFalse(coder_test.works(box, check)[0])

    def test_the_score_counts_hard_jobs_more(self):
        with mock.patch.object(coder_test, "works", lambda folder, check: ("texts" not in check, "")):
            result = coder_test.test(lambda folder, text: (1, ""), threading.Event())
        self.assertEqual((result["right"], result["of"], result["score"]), (11, 12, round(100 * (sum(coder_test.POINTS[j[1]] for j in coder_test.JOBS) - 1) / sum(coder_test.POINTS[j[1]] for j in coder_test.JOBS))))


if __name__ == "__main__":
    unittest.main()
