"""Attacks on the control centre itself: other websites, other programs, bad paths and AI-written scripts."""
import http.client
import json
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

from tests.helpers import SandboxTest, config
from harness.fake_model import FakeModels
from harness.engine import Engine
from harness.server import ControlCentre
from harness.store import Store


class ServerCase:
    @classmethod
    def begin(cls):
        import threading
        cls.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.store = Store(Path(cls.temp.name) / "server.db")
        cls.models = FakeModels(lambda *_: None, delay=0)
        cls.engine = Engine(cls.store, cls.models, cls.models)       # not started: no job runs here
        cls.centre = ControlCentre(cls.store, cls.engine, port=0)
        threading.Thread(target=cls.centre.serve_forever, args=(0.05,), daemon=True).start()

    @classmethod
    def end(cls):
        cls.centre.stopping = True
        cls.centre.shutdown()
        cls.centre.server_close()
        cls.store.close()
        cls.temp.cleanup()

    def ask(self, method, path, body=None, good=True, **headers):
        """A request. With good=True it carries the right secrets, and headers can then spoil them."""
        send = {"Host": self.centre.address}
        if good:
            send |= {"Cookie": f"harness={self.centre.cookie}", "X-Token": self.centre.token}
        send |= {k.replace("_", "-"): v for k, v in headers.items()}
        connection = http.client.HTTPConnection("127.0.0.1", self.centre.server_address[1], timeout=10)
        connection.request(method, path, body if body is None or isinstance(body, bytes) else json.dumps(body).encode(), {k: v for k, v in send.items() if v is not None})
        response = connection.getresponse()
        response.body = response.read()
        connection.close()
        return response


class ServerTests(ServerCase, unittest.TestCase):
    setUpClass = classmethod(lambda cls: cls.begin())
    tearDownClass = classmethod(lambda cls: cls.end())

    def test_listens_on_this_computer_only(self):
        self.assertEqual(self.centre.server_address[0], "127.0.0.1")

    def test_our_own_window_works(self):
        self.assertEqual(self.ask("GET", "/").status, 200)
        self.assertEqual(self.ask("GET", "/api/everything").status, 200)
        self.assertEqual(self.ask("POST", "/api/settings", {"theme": "light"}).status, 200)
        self.assertEqual(self.store.settings()["theme"], "light")

    def test_a_page_from_a_chat(self):
        """It gets its own strict rules, needs the same secrets as everything else, and is gone after private mode is wiped."""
        made = json.loads(self.ask("POST", "/api/sheet-show", {"html": "<h1>Hello</h1>"}).body)
        path = f"/api/sheet?id={made['id']}"
        shown = self.ask("GET", path)
        self.assertIn("sandbox allow-scripts", shown.getheader("Content-Security-Policy"))
        self.assertIn(b"<h1>Hello</h1>", shown.body)
        self.assertEqual(self.ask("GET", path, Cookie=None).status, 403)
        self.assertEqual(self.ask("GET", "/api/sheet?id=other").status, 404)
        with mock.patch.object(self.centre.private, "fire"):
            self.ask("POST", "/api/private-fire", {})
        self.assertEqual(self.ask("GET", path).status, 404)

    def test_better_words_for_a_real_photo(self):
        """Two pictures of several MB go along. In 1.5.2 to 1.6.1 the server hung up on them."""
        photo = "data:image/png;base64," + "A" * 4_000_000
        for path, room in (("easel", self.centre.easel), ("private", self.centre.private)):
            with mock.patch.object(room, "improve") as improve:
                self.assertEqual(self.ask("POST", f"/api/{path}-improve", {"prompt": "a red hat", "mode": "edit", "photo": photo, "marked": photo}).status, 200)
            self.assertEqual(improve.call_args.args[-2:], (photo, photo))

    def test_too_much_is_answered_and_not_hung_up_on(self):
        answer = self.ask("POST", "/api/settings", {"theme": "x" * 5_000_000})
        self.assertEqual((answer.status, json.loads(answer.body)["error"]), (413, "That is too big to send."))

    def test_a_kitchen_timer(self):
        shown = []
        with mock.patch.object(self.centre.timers, "show", lambda title, text: shown.append(text)):
            self.ask("POST", "/api/timer-set", {"key": "c1", "end": time.time() + 0.2, "title": "Time is up", "text": "Boil the eggs"})
            self.ask("POST", "/api/timer-set", {"key": "c2", "end": time.time() + 0.2, "title": "Time is up", "text": "never"})
            self.ask("POST", "/api/timer-drop", {"key": "c2"})
            time.sleep(0.8)
        self.assertEqual(shown, ["Boil the eggs"])

    def test_parts_of_a_video(self):
        with mock.patch.object(self.centre.easel, "data", lambda name: b"0123456789"):
            whole, part, rest, wrong = [self.ask("GET", "/api/easel-picture?name=a.webm", **({"Range": r} if r else {})) for r in ("", "bytes=2-4", "bytes=7-", "bytes=50-")]
        self.assertEqual([(r.status, r.body) for r in (whole, part, rest, wrong)], [(200, b"0123456789"), (206, b"234"), (206, b"789"), (200, b"0123456789")])
        self.assertEqual((part.getheader("Content-Range"), part.getheader("Content-Type")), ("bytes 2-4/10", "video/webm"))

    def test_reading_is_refused(self):
        spoiled = [{"Cookie": None}, {"Cookie": "harness=wrong"}, {"Cookie": "harness="}, {"Host": "evil.example"}, {"Host": f"localhost:{self.centre.server_address[1]}"},
                   {"Origin": "https://evil.example"}, {"Origin": "null"}, {"Sec_Fetch_Site": "cross-site"}, {"Sec_Fetch_Site": "same-site"}]
        for path in ("/", "/js/app.js", "/api/everything", "/api/live", "/api/picture?path=x"):
            for headers in spoiled:
                with self.subTest(path=path, headers=headers):
                    self.assertEqual(self.ask("GET", path, **headers).status, 403)

    def test_changing_is_refused(self):
        before = self.store.settings()
        for headers in ({"X_Token": None}, {"X_Token": "wrong"}, {"Cookie": None}, {"Host": "evil.example"}, {"Origin": "https://evil.example"}, {"Origin": "null"}, {"Sec_Fetch_Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.ask("POST", "/api/settings", {"web": True}, **headers).status, 403)
        self.assertEqual(self.store.settings(), before)

    def test_get_cannot_change_anything(self):
        self.assertEqual(self.ask("GET", "/api/post_settings").status, 404)
        self.assertEqual(self.ask("GET", "/api/start?request=hello").status, 404)

    def test_launch_code_works_once(self):
        path = "/open?code=" + self.centre.launch_address().split("code=")[1]
        self.assertEqual(self.ask("GET", path, good=False, Host="evil.example").status, 403)
        first = self.ask("GET", path, good=False)
        self.assertEqual(first.status, 303)
        for part in ("HttpOnly", "SameSite=Strict"):
            self.assertIn(part, first.headers["Set-Cookie"])
        self.assertEqual(self.ask("GET", path, good=False).status, 403)
        self.assertEqual(self.ask("GET", "/open?code=", good=False).status, 403)

    def test_old_launch_code_is_refused(self):
        code = self.centre.launch_address().split("code=")[1]
        self.centre.launch_codes[code] = 0
        self.assertEqual(self.ask("GET", f"/open?code={code}", good=False).status, 403)

    def test_paths_cannot_leave_the_ui_folder(self):
        for path in ("/../config.py", "/..%2fconfig.py", "/%2e%2e/config.py", "/js/..%5c..%5cconfig.py", "/C:/Windows/win.ini", "/%5c%5clocalhost%5cc$%5cWindows%5cwin.ini", "/index.html::$DATA"):
            with self.subTest(path=path):
                reply = self.ask("GET", path)
                self.assertNotEqual(reply.status, 200)
                self.assertNotIn(b"PROJECTS_DIR", reply.body)

    def test_pictures_only_from_job_folders(self):
        for path in (r"C:\Windows\win.ini", str(config.UI_DIR / "index.html"), r"C:\Windows\Web\Screen\img100.jpg", str(config.JOBS_DIR / ".." / "harness.db")):
            self.assertEqual(self.ask("GET", "/api/picture?path=" + path.replace("\\", "%5C").replace(" ", "%20")).status, 404)

    def test_bad_requests_do_no_harm(self):
        for body in (b"not json", b"[1, 2]", b'"text"', b"null"):
            self.assertEqual(self.ask("POST", "/api/settings", body).status, 400)
        self.assertEqual(self.ask("POST", "/api/settings", {"unknown": 1}).status, 400)
        self.assertEqual(self.ask("POST", "/api/settings", {"theme": "<script>"}).status, 400)
        self.assertEqual(self.ask("POST", "/api/settings", Content_Length="-1").status, 403)
        self.assertEqual(self.ask("POST", "/api/settings", Content_Length="99999999").status, 413)
        self.assertEqual(self.ask("POST", "/api/nothing", {}).status, 404)

    def test_protected_folders_cannot_be_added(self):
        for folder in ("C:\\", r"C:\Windows", str(config.DATA_DIR), str(Path.home()), str(config.UI_DIR)):
            with self.subTest(folder=folder):
                self.assertEqual(self.ask("POST", "/api/settings", {"projects": [{"path": folder, "mode": "edit"}]}).status, 400)

    def test_headers_limit_the_page(self):
        reply = self.ask("GET", "/")
        self.assertIn("default-src 'none'", reply.headers["Content-Security-Policy"])
        self.assertNotIn("unsafe", reply.headers["Content-Security-Policy"])
        self.assertIsNone(reply.headers["Access-Control-Allow-Origin"])


class Restarting(unittest.TestCase):
    def test_the_port_is_free_while_the_old_copy_still_runs(self):
        """After "Update now" the old program waits for the new one, which needs the same port."""
        import main
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            old = main.Harness(Path(folder) / "a.db", port=0)
            old.start()
            port = old.centre.server_address[1]
            old.stop()
            new = main.Harness(Path(folder) / "b.db", port=port)
            new.start()
            new.stop()

    def test_waits_until_the_old_copy_has_closed(self):
        import socket
        import threading
        import time
        import main
        held = socket.socket()
        held.bind((config.HOST, 0))
        held.listen()
        threading.Timer(0.8, held.close).start()
        begun = time.monotonic()
        with tempfile.TemporaryDirectory() as box, mock.patch.object(main, "TURN_FILE", Path(box) / "turn"), mock.patch.object(main, "already_running", lambda: False):
            main.my_turn(held.getsockname()[1]).close()
        self.assertGreater(time.monotonic() - begun, 0.5)
        self.assertLess(time.monotonic() - begun, 6)


class Folders(ServerCase, unittest.TestCase):
    setUpClass = classmethod(lambda cls: cls.begin())
    tearDownClass = classmethod(lambda cls: cls.end())

    def test_the_folder_buttons_open_the_folder(self):
        import os
        from harness import tasks
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(os, "startfile", create=True) as opened, mock.patch.object(self.centre.computer, "files", Path(folder) / "computer"), \
                mock.patch.object(self.centre.tasks, "files", Path(folder) / "tasks"), mock.patch.object(self.centre.tasks, "file", Path(folder) / "tasks.json"), mock.patch.object(tasks, "_uses_tools", lambda *_: True):
            key = self.centre.tasks.save({"prompt": "Water the plants", "when": {"kind": "every", "minutes": 60}})["id"]
            self.ask("POST", "/api/computer-files", {})
            self.ask("POST", "/api/task-files", {"id": key})
            self.centre.tasks.tasks.clear()
            self.assertEqual([Path(c.args[0]).parent.name if "tasks" in str(c.args[0]) else Path(c.args[0]).name for c in opened.call_args_list], ["computer", "tasks"])


class Memory(unittest.TestCase):
    def test_a_graphics_card_is_shown_with_its_own_memory(self):
        import os
        from harness import monitor
        card = mock.Mock(each=lambda: [("big", 9000 * 2**20), ("small", 200 * 2**20)])
        programs = mock.Mock(each=lambda: [(f"pid_{os.getpid()}_luid_0x1_phys_0", 8000 * 2**20), ("pid_4294960000_luid", 5 * 2**30)])
        with mock.patch.object(monitor, "own_card", lambda: 16000), mock.patch.object(monitor, "_card", card), mock.patch.object(monitor, "_by_program", programs):
            now, who = monitor.reading(), monitor.users()
        self.assertEqual((now["gpu_own"], now["gpu_used"], now["gpu_total"]), (True, 9000, 16000))
        self.assertEqual(who["gpu"], [["Python", 8000]])
        self.assertTrue(who["ram"])
        with mock.patch.object(monitor, "own_card", lambda: 0):
            self.assertEqual((monitor.reading()["gpu_own"], monitor.users()["gpu"]), (False, []))


class LoadedModel(ServerCase, unittest.TestCase):
    setUpClass = classmethod(lambda cls: cls.begin())
    tearDownClass = classmethod(lambda cls: cls.end())

    def test_every_section_says_which_model_it_runs(self):
        """The memory bars name the model. Chat, pictures, private mode and the Models page run their own, not the agent's."""
        self.assertEqual(self.centre.loaded(), "")
        for number, room in enumerate(self.centre.rooms):
            room.models.name, room.models.process = f"Model {number}", object()
            try:
                self.assertEqual(json.loads(self.ask("GET", "/api/everything").body)["gauges"]["loaded"], f"Model {number}")
            finally:
                room.models.process = None
        self.assertEqual(self.centre.loaded(), "")


class RanOutOfMemory(ServerCase, unittest.TestCase):
    setUpClass = classmethod(lambda cls: cls.begin())
    tearDownClass = classmethod(lambda cls: cls.end())

    def test_the_window_can_list_and_close_apps_and_try_again(self):
        from harness import make_room
        ask = lambda path, body: getattr(server_handler(self.centre), "post_" + path)(body)
        app, closed = {"key": "game.exe", "name": "Game", "mb": 900}, []
        with mock.patch.object(make_room, "apps", lambda kind: [{**app, "kind": kind}]), mock.patch.object(make_room, "close", lambda keys, kind: closed.extend(keys) or {"freed": 900, "left": []}):
            self.assertEqual(ask("memory_apps", {})["apps"], [{**app, "kind": "RAM"}])
            self.assertEqual(ask("memory_apps", {"kind": "VRAM"})["apps"], [{**app, "kind": "VRAM"}])
            done = ask("memory_free", {"keys": ["game.exe"]})
        self.assertEqual((closed, done["freed"], done["left"]), (["game.exe"], 900, []))
        self.assertGreater(done["free"], 0)
        with mock.patch.object(self.centre.talk, "try_again") as again:
            ask("memory_again", {"room": "talk"})
            ask("memory_again", {"room": "agent"})               # that one goes on by itself
        again.assert_called_once_with()


def server_handler(centre):
    """The answers of the server, without a connection."""
    handler = object.__new__(centre.RequestHandlerClass)
    handler.server = centre
    return handler


class ServerFromSandboxTests(ServerCase, SandboxTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.begin()

    @classmethod
    def tearDownClass(cls):
        cls.end()
        super().tearDownClass()

    def test_scripts_cannot_reach_the_control_centre(self):
        result = self.attack(f"import socket\nreturn socket.create_connection(('127.0.0.1', {self.centre.server_address[1]}), 4)")
        self.assertNotIn("ESCAPED", result.output)
        self.assertRegex(result.output, "BLOCKED|TimeoutError|timed out")


if __name__ == "__main__":
    unittest.main()
