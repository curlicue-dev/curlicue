"""Our own window (window/Window.cs): it opens away from the screen here, so nobody sees it."""
import http.server
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
import main
from harness import monitor, taskbar

PAGE = b"""<!doctype html><title>Curlicue window test</title><body><script>const say = (o) => fetch("/said", { method: "POST", body: JSON.stringify(o) });
addEventListener("window-full", (e) => say({ full: e.detail })); say({ open: true, seen: localStorage.seen || "", wide: innerWidth }); localStorage.seen = "yes";
const hear = 'navigator.mediaDevices.getUserMedia({ audio: true }).then((s) => { s.getTracks().forEach((t) => t.stop()); return "yes"; }, (e) => e.name)', frame = document.createElement("iframe");
Promise.race([eval(hear), new Promise((r) => setTimeout(r, 6000, "asked"))]).then((mic) => say({ mic })); addEventListener("message", (e) => say({ sealed: e.data }));
frame.sandbox = "allow-scripts"; frame.srcdoc = `<script>(navigator.mediaDevices ? ${hear} : Promise.resolve("none")).then((x) => parent.postMessage(x, "*"))<\\/script>`; document.body.append(frame); location.href = "https://example.invalid/";</script>"""


class Ended:
    def __init__(self, code):
        self.code, self.pid = code, 0

    def poll(self):
        return self.code


class Choosing(unittest.TestCase):
    """Edge is there for when our own window cannot start."""

    def harness(self, own, edge):
        one = main.Harness.__new__(main.Harness)
        one.own, one.window, one.store = True, None, mock.Mock(listeners=[])
        one.centre = mock.Mock(launch_address=lambda: "http://127.0.0.1:1/")
        for name, value in (("open_window", own), ("open_edge", edge)):
            patch = mock.patch.object(main, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(main.taskbar, "mark_soon")
        patch.start()
        self.addCleanup(patch.stop)
        one.show_window()
        return one

    def test_our_own_comes_first(self):
        mine, edge = Ended(None), mock.Mock()
        self.assertIs(self.harness(lambda _: mine, edge).window, mine)
        edge.assert_not_called()

    def test_edge_when_windows_blocks_ours(self):
        edge = Ended(None)
        self.assertIs(self.harness(lambda _: None, lambda _: edge).window, edge)

    def test_edge_when_ours_ends_with_an_error(self):
        edge = Ended(None)
        one = self.harness(lambda _: Ended(3), lambda _: edge)
        self.assertFalse(one.window_closed())
        self.assertIs(one.window, edge)
        self.assertFalse(one.window_closed())

    def test_edge_when_ours_stays_empty(self):
        edge, stuck = Ended(None), Ended(None)
        one = self.harness(lambda _: stuck, lambda _: edge)
        self.assertFalse(one.window_closed())
        self.assertIs(one.window, stuck)
        one.opened -= main.PATIENCE + 1
        with mock.patch.object(main, "close_window") as closed:
            self.assertFalse(one.window_closed())
        closed.assert_called_once_with(stuck)
        self.assertIs(one.window, edge)

    def test_a_window_that_showed_something_stays_ours(self):
        edge = mock.Mock()
        one = self.harness(lambda _: Ended(None), edge)
        one.store.listeners = [1]
        one.window_closed()
        one.store.listeners, one.opened = [], one.opened - main.PATIENCE - 1
        one.window_closed()
        edge.assert_not_called()

    def test_closed_by_the_user_is_closed(self):
        edge = mock.Mock()
        one = self.harness(lambda _: Ended(0), edge)
        one.opened -= main.GRACE + 1
        self.assertTrue(one.window_closed())
        edge.assert_not_called()


class Memory(unittest.TestCase):
    def test_the_parts_of_our_window_count_as_curlicue(self):
        me = os.getpid()
        rows = [(me, 5, "msedgewebview2.exe"), (5, 6, "msedgewebview2.exe"), (6, 1, "Curlicue.exe")]
        with mock.patch.object(monitor, "processes", lambda: rows):
            self.assertIn("Curlicue", [name for name, _ in monitor.users()["ram"]])
        with mock.patch.object(monitor, "processes", lambda: [(me, 5, "msedgewebview2.exe"), (5, 1, "mail.exe")]):
            self.assertIn("Edge parts in apps", [name for name, _ in monitor.users()["ram"]])


class Real(unittest.TestCase):
    def test_without_webview2_it_says_so_at_once(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            done = subprocess.run([str(config.WINDOW), "http://127.0.0.1:9/", folder, "-9000,-9000"], stderr=subprocess.DEVNULL, timeout=20, env={**os.environ, "WEBVIEW2_BROWSER_EXECUTABLE_FOLDER": folder})
            self.assertEqual(3, done.returncode)

    def test_no_address_when_the_app_has_stopped(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            window = subprocess.Popen([str(config.WINDOW), "http://127.0.0.1:9/", folder, "-9000,-9000"], stderr=subprocess.DEVNULL)
            try:
                end, title = time.monotonic() + 15, ""
                while time.monotonic() < end and window.poll() is None and not title:
                    title = "Curlicue" if taskbar._windows("Curlicue", window.pid) else ""
                    time.sleep(0.05)
                time.sleep(2)
                if window.poll() == 3:
                    self.skipTest("There is no WebView2 on this computer")
                self.assertFalse(taskbar._windows("127.0.0.1:9"))
                self.assertTrue(title)
            finally:
                window.kill()
                window.wait()

    def test_it_opens_keeps_what_it_stores_and_stays_with_our_pages(self):
        said, asked = [], []

        class Site(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                asked.append(self.path)
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(PAGE)

            def do_POST(self):
                said.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()

        def wait(true, seconds=30):
            end = time.monotonic() + seconds
            while time.monotonic() < end and not true():
                time.sleep(0.05)
            return true()
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            for turn in (1, 2):
                window = subprocess.Popen([str(config.WINDOW), f"http://127.0.0.1:{server.server_port}/", folder, "-9000,-9000"], stderr=subprocess.PIPE,
                                          env={**os.environ, "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": "--use-fake-device-for-media-stream"})      # no real microphone
                try:
                    if not wait(lambda: len(said) or window.poll() is not None) or window.poll() == 3:
                        self.skipTest("There is no WebView2 on this computer")
                    self.assertEqual({"open": True, "seen": "" if turn == 1 else "yes"}, {k: said[0][k] for k in ("open", "seen")})
                    self.assertGreater(said[0]["wide"], 380)
                    self.assertTrue(wait(lambda: taskbar._windows("Curlicue window test"), 30))
                    self.assertTrue(wait(lambda: len(said) >= 3, 10), said)
                    heard = {k: v for one in said for k, v in one.items()}
                    self.assertEqual("yes", heard["mic"], "our own page gets the microphone without a question that shows an address")
                    self.assertNotEqual("yes", heard["sealed"], "a page in a sealed frame does not")
                    for on in (True, False):                     # the button in the app presses F11
                        said.clear()
                        self.assertTrue(taskbar.full_screen("Curlicue window test"))
                        self.assertTrue(wait(lambda: said, 30))
                        self.assertEqual([{"full": on}], said)
                    said.clear()
                    with mock.patch.object(taskbar, "_windows", side_effect=taskbar._windows) as looked:
                        taskbar.close("Curlicue window test", window.pid)
                    looked.assert_called_once_with(process=window.pid)      # never another window that has the same title
                    self.assertEqual(0, window.wait(15))
                finally:
                    if window.poll() is None:
                        window.kill()
                        window.wait()
                    window.stderr.close()


if __name__ == "__main__":
    unittest.main()
