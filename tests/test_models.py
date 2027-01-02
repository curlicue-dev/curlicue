"""The model manager without a model: which conversation is kept, restored and forgotten."""
import dataclasses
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
from harness.models import ModelError, ModelManager, circling, counting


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


    def test_rows_that_stand_in_the_users_file_may_be_copied(self):
        row = "| Monday | open | 9 to 5 |\n"
        file = "Shop hours\n" + row * 60 + "The end."
        self.assertTrue(circling("Shop hours\n" + row * 60))
        for done in (46, 55, 60):
            self.assertFalse(circling("Shop hours\n" + row * done, file), done)
        self.assertTrue(circling("Shop hours\n" + row * 62, file))      # it went on after the file had ended
        self.assertTrue(circling("Shop hours\n" + row * 400, file))
        long = "Shop hours\n" + row * 2000
        self.assertFalse(circling(long, long))
        self.assertTrue(circling(long + row * 3, long))


    def test_thoughts_that_only_count(self):
        step = lambda n: f"Step {n}: check the file again and then go on with the next step.\n"
        self.assertTrue(counting("".join(map(step, range(80)))))
        self.assertFalse(counting("".join(map(step, range(30)))))
        words = "river stone lamp quiet garden window seven paper".split()
        for line in (lambda n: f"n = {n}: {n * n} divided by 7 leaves {n * n % 7}, so go on.\n", lambda n: f"{n}\n", lambda n: f"Line {n} is about the {words[n % 8]} and the {words[n * 3 % 7]}.\n"):
            self.assertFalse(counting("".join(map(line, range(400)))), line(5))
        self.assertFalse(counting(Path("harness/models.py").read_text("utf-8")))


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


class LeftOut(unittest.TestCase):
    """A server that drops what has no mark for its kind, word for word as it was measured."""
    MARKS = {"<|message_model|>": 1, "<|content_thinking|>": 2, "<|content_text|>": 3, "<|end_message|>": 4}
    FILE = ["write", ' path="calc', '.js">', "\nfunction add(a, b) {", "\n  return a + b;\n}\n", "</write>"]

    def serve(self, said, knows=True):
        """said: what the model writes, marks and words. The chat shows the thoughts and the texts only."""
        asked, marks = [], self.MARKS

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                asked.append((self.path, body))
                self.send_response(200)
                self.end_headers()
                if self.path == "/tokenize":
                    return self.wfile.write(json.dumps({"tokens": [marks[body["content"]]] if knows and body["content"] in marks else [7, 8, 9]}).encode())
                if self.path == "/apply-template":
                    return self.wfile.write(json.dumps({"prompt": "PROMPT"}).encode())
                kind, n = None, 0
                for n, piece in enumerate(said, 1):
                    times = {"timings": {"predicted_n": n, "prompt_n": 5}}
                    if self.path == "/completion":
                        self.send({"content": "" if piece in marks else piece, "tokens": [marks.get(piece, 50 + n)], "stop": False, **times})
                    else:
                        kind = {"<|content_thinking|>": "reasoning_content", "<|content_text|>": "content"}.get(piece, None if piece in marks else kind)
                        self.send({"choices": [{"delta": {kind: piece} if kind and piece not in marks else {}}], **times})
                if self.path == "/completion":
                    return self.send({"content": "", "tokens": [], "stop": True, "stop_type": "eos"})
                self.send({"choices": [{"delta": {}, "finish_reason": "stop"}], "timings": {"predicted_n": n, "prompt_n": 5}})
                self.wfile.write(b"data: [DONE]\n\n")

            def send(self, chunk):
                try:
                    self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
                except OSError:
                    pass                                         # whoever asked has heard enough

            def log_message(self, *_):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for patch in (mock.patch.object(config, "MODEL_PORT", server.server_port), mock.patch("harness.monitor.free_mb", return_value=64_000)):
            patch.start()
            self.addCleanup(patch.stop)
        models = ModelManager()
        models.key, models.api_key = "big", "x"
        return models, asked

    def test_a_command_that_the_server_drops_arrives(self):
        begin, think, text, end = self.MARKS
        models, asked = self.serve([begin, think, "Let me", " look.", end, begin, *self.FILE, end, begin, "list", ' path=""/>', end])
        reply = models.chat([{"role": "user", "content": "Write it"}], max_tokens=900)
        self.assertEqual(reply.text, '<write path="calc.js">\nfunction add(a, b) {\n  return a + b;\n}\n</write>', "one command, and not the second")
        self.assertEqual((reply.thinking, reply.finish), ("Let me look.", "stop"))
        raw = [body for path, body in asked if path == "/completion"]
        self.assertEqual((raw[0]["prompt"], raw[0]["n_predict"], raw[0]["return_tokens"]), ("PROMPT", 900, True))
        models.chat([{"role": "user", "content": "And now?"}])
        self.assertEqual([path for path, _ in asked].count("/v1/chat/completions"), 1, "it is known now, and not tried in vain again")

    def test_an_endless_thought_is_closed(self):
        """MEASURED: thoughts of 5000 tokens, and then nothing."""
        begin, think, text, end = self.MARKS
        models, asked = self.serve([begin, think, *["Hm. "] * 40])
        models.dropped.add("big")
        models._marks()
        with mock.patch.object(models, "catalogue", {"big": dataclasses.replace(models.catalogue["big"], thinks=20)}):
            reply = models.chat([{"role": "user", "content": "x"}], max_tokens=900)
        sent = [body for path, body in asked if path == "/completion"]
        self.assertEqual(len(sent), 2, "closed once, and not again and again")
        self.assertEqual(sent[1]["prompt"][-3:], [models.marks["big"][k] for k in ("end", "begin", "text")])
        self.assertEqual(sent[1]["n_predict"] + len(sent[1]["prompt"]) - 3, 900 + 3, "the thought counts, and the made-up prompt has three numbers")
        self.assertTrue(reply.thinking.startswith("Hm. Hm."))

    def test_words_and_then_a_command(self):
        begin, think, text, end = self.MARKS
        models, _ = self.serve([begin, think, "Hm.", end, begin, *self.FILE, end])
        models.dropped.add("big")
        self.assertTrue(models._marks())
        for said, heard in (([begin, text, "I'll write", " the file.", end, begin, "<list", ' path=""/>', end], 'I\'ll write the file.\n<list path=""/>'),
                            ([begin, text, "write a test", " and run it, as the list says.", end], "write a test and run it, as the list says."),
                            ([begin, text, "Done", ".", end], "Done."),
                            ([begin, text, "read", ' path="a.js"/>', end], '<read path="a.js"/>')):
            again, _ = self.serve(said)
            again.dropped.add("big")
            again._marks()
            self.assertEqual(again.chat([{"role": "user", "content": "x"}]).text, heard)

    def test_sentences_stay_sentences(self):
        from harness import raw
        for words in ("List of files: none.", "write a test and run it", "Reading it now"):
            reader = raw.Reader({"begin": 1, "thought": 2, "text": 3, "end": 4})
            out = reader.read({"content": words, "tokens": [9]})[0] + reader.read({"content": "", "tokens": [], "stop": True})[0]
            self.assertEqual("".join(w for _, w in out), words)

    def test_other_models_are_left_alone(self):
        models, asked = self.serve(["<|message_model|>"], knows=False)
        self.assertEqual(models.chat([{"role": "user", "content": "Hi"}]).text, "")
        self.assertEqual([path for path, _ in asked], ["/v1/chat/completions", "/tokenize"])


if __name__ == "__main__":
    unittest.main()
