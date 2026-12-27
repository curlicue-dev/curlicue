"""The model manager without a model: which conversation is kept, restored and forgotten."""
import http.server
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from harness.models import ModelError, ModelManager, circling


class Kept(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        patch = mock.patch.object(config, "CHATS_DIR", self.folder)
        patch.start()
        self.addCleanup(patch.stop)
        self.models, self.did = ModelManager(), []
        self.models.key, self.models.process = "big", mock.Mock(poll=lambda: None)

        def slot(action, chat):
            self.did.append(f"{action} {chat}")
            if action == "save":
                (self.folder / f"{chat}.bin").write_bytes(b"x")
            return (self.folder / f"{chat}.bin").exists()
        self.models._slot = slot

    def talk(self, chat, tokens=7000):
        """What chat() does around a request."""
        self.models._return_to(chat)
        self.models.open_chat, self.models.open_tokens = chat, tokens

    def test_a_judge_interrupts_the_coder(self):
        for chat in ("coder", "coder", None, None, "coder", "coder"):
            self.talk(chat)
        self.assertEqual(self.did, ["save coder", "restore coder"])
        self.models.forget("coder")
        self.assertEqual((list(self.folder.iterdir()), self.models.kept, self.models.open_chat), ([], {}, None))
        self.talk(None)
        self.assertEqual(len(self.did), 2)

    def test_short_or_finished_conversations_are_not_kept(self):
        self.talk("short", 900)
        self.talk(None)
        self.talk("short", 900)
        self.assertEqual(self.did, [])

    def test_two_conversations_and_another_model(self):
        """Tests are written while the coder waits, and then the second coder takes over."""
        for chat in ("coder", "tests", "coder"):
            self.talk(chat)
        self.assertEqual(self.did, ["save coder", "save tests", "restore coder"])
        self.models._keep_open_chat()                            # load() does this before it changes the model
        self.models.key = "second"
        self.talk("coder")
        self.assertEqual(self.did[-1], "save coder")             # what the first one read is of no use to the other model

    def test_a_failed_save_is_harmless(self):
        self.models._slot = lambda action, chat: self.did.append(action) or False
        self.talk("coder")
        self.talk(None)
        self.talk("coder")
        self.assertEqual((self.did, self.models.kept), (["save"], {}))

    def test_nothing_is_saved_when_the_model_is_gone_or_the_disk_is_full(self):
        self.talk("coder")
        self.models.process = mock.Mock(poll=lambda: 1)
        self.talk(None)
        self.models.process = mock.Mock(poll=lambda: None)
        self.talk("coder")
        with mock.patch("harness.models.shutil.disk_usage", return_value=mock.Mock(free=2**30)):
            self.talk(None)
        self.assertEqual(self.did, [])


class Circles(unittest.TestCase):
    def test_what_goes_round(self):
        code = Path("harness/models.py").read_text("utf-8")
        for text in ("x" + "That is enough thinking. My answer:\n" * 60, "a" + "\n" * 1300, code + "</write>\n" * 200):
            self.assertTrue(circling(text), text[-60:])
        zeros = "[" + "0, " * 19 + "0],\n"
        for text in ("", "short short short", code, zeros * 15, "\n".join(f"row {n} is fine" for n in range(300)), "=" * 200):
            self.assertFalse(circling(text), text[-60:])


class LongCircles(unittest.TestCase):
    def test_a_long_piece_five_times_is_a_circle(self):
        piece = "".join(f"{n}: every line of this piece is a different one;" for n in range(8))
        self.assertGreater(len(piece), 300)
        self.assertTrue(circling("start " + piece * 6))
        self.assertFalse(circling("start " + piece * 4))


class Frozen(unittest.TestCase):
    """A real little server that begins an answer and then says nothing more."""
    def serve(self, pieces, silence):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.end_headers()
                for n, piece in enumerate(pieces, 1):
                    self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": {"content": piece}}], "timings": {"predicted_n": n, "prompt_n": 5}}).encode() + b"\n\n")
                    self.wfile.flush()
                time.sleep(silence)
                self.wfile.write(b"data: [DONE]\n\n")

            def log_message(self, *_):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for patch in (mock.patch.object(config, "MODEL_PORT", server.server_port), mock.patch("harness.models.STALL_SECONDS", 0.6), mock.patch("harness.monitor.free_mb", return_value=5000)):
            patch.start()
            self.addCleanup(patch.stop)
        models = ModelManager()
        models.key, models.api_key = "big", "x"
        return models

    def test_a_reply_that_stands_still_is_given_up(self):
        models, began = self.serve(["Hello", " there"], 5), time.monotonic()
        with self.assertRaises(ModelError):
            models.chat([{"role": "user", "content": "Hi"}])
        self.assertLess(time.monotonic() - began, 3)

    def test_a_short_pause_is_fine(self):
        reply = self.serve(["Hello", " there"], 0.2).chat([{"role": "user", "content": "Hi"}])
        self.assertEqual(reply.text, "Hello there")


if __name__ == "__main__":
    unittest.main()
