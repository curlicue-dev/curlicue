"""Finding, downloading and linking models, with a made-up Hugging Face and tiny made-up model files."""
import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import gguf, shop
from harness.files import CommandError
from harness.shop import Shop


def model_file(kind="tiny", talks=True, **more):
    """The first part of a GGUF file."""
    text = lambda t: struct.pack("<Q", len(t.encode())) + t.encode()
    rows = {"general.architecture": kind, "general.name": "Tiny Model", f"{kind}.context_length": 40960, f"{kind}.block_count": 12, "tokenizer.ggml.tokens": ["a", "bb", "ccc"], "tokenizer.ggml.scores": [0.5] * 100, **more}
    if talks:
        rows["tokenizer.chat_template"] = "{% if enable_thinking %}<think>{% endif %}"
    out = b"GGUF" + struct.pack("<IQQ", 3, 0, len(rows))
    for key, v in rows.items():
        out += text(key)
        if isinstance(v, str):
            out += struct.pack("<I", 8) + text(v)
        elif isinstance(v, list):
            letters = isinstance(v[0], str)
            out += struct.pack("<IIQ", 9, 8 if letters else 6, len(v)) + b"".join(text(x) if letters else struct.pack("<f", x) for x in v)
        else:
            out += struct.pack("<I", 6 if isinstance(v, float) else 4) + struct.pack("<f" if isinstance(v, float) else "<I", v)
    return out


class Answer(io.BytesIO):
    status = 200


class Base(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home, self.said = Path(holder.name), []
        for name, value in (("MODELS_DIR", self.home / "models"), ("LINKED_FILE", self.home / "linked.json"), ("MODELS", dict(config.MODELS)), ("REPLY_ROOM", dict(config.REPLY_ROOM))):
            patch = mock.patch.object(config, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        config.MODELS_DIR.mkdir()
        self.shop = Shop(self.said.append)

    def put(self, name, data=None):
        file = config.MODELS_DIR / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data or model_file())
        return file


class ReadingFiles(Base):
    def test_facts(self):
        about = gguf.facts(self.put("a/a.gguf", model_file(**{"tiny.nextn_predict_layers": 1, "general.sampling.top_k": 20})))
        self.assertEqual((about["name"], about["context"], about["layers"], about["predicts"], about["top_k"], about["thinks"], about["talks"]), ("Tiny Model", 40960, 12, 1, 20, True, True))

    def test_broken_files_are_refused_politely(self):
        for data in (b"", b"hello there", model_file()[:90], b"GGUF" + struct.pack("<IQQ", 3, 0, 9) + b"\xff" * 60):
            with self.subTest(data=data[:12]), self.assertRaises(gguf.NotAModel):
                gguf.facts(self.put("a/b.gguf", data or b"x"))

    def test_roles_of_files(self):
        for kind, talks, right in (("tiny", True, "model"), ("clip", False, "eyes"), ("dflash", True, "helper"), ("tiny-assistant", True, "helper"), ("flux", False, "other")):
            self.assertEqual(Shop.role_of(self.put(f"r/{kind}.gguf", model_file(kind, talks))), right)
        self.assertEqual(Shop.role_of(self.put("r/x-00002-of-00002.gguf")), "other")


class Linking(Base):
    def test_link_role_and_unlink(self):
        file, eyes = self.put("tiny/Tiny-Q4_K_M.gguf"), self.put("tiny/mmproj-F16.gguf", model_file("clip", False))
        key = self.shop.link(file)
        model = config.MODELS[key]
        self.assertEqual((key, model.name, model.path, model.mmproj, model.context, model.can_think), ("tiny-model", "Tiny Model", file, eyes, 16384, True))
        self.assertIn("Q4_K_M", model.chat_about)                                # so Chat offers it
        with self.assertRaisesRegex(CommandError, "already"):
            self.shop.link(file)
        self.shop.give_role("coder", key)
        view = self.shop.view({})
        self.assertTrue(view["restart"])                                         # roles count from the next start
        self.assertEqual(next(m for m in view["models"] if m["key"] == key)["roles"], ["coder"])
        self.shop.unlink(key)
        self.assertEqual((config.linked()["models"], config.linked()["roles"], key in config.MODELS), ({}, {}, False))
        self.assertTrue(file.exists())
        with self.assertRaisesRegex(CommandError, "machine.toml"):
            self.shop.unlink(config.PLANNER)

    def test_only_models_can_be_linked(self):
        for kind, words in (("clip", "eyes"), ("dflash", "helper"), ("flux", "not a model to chat")):
            with self.assertRaisesRegex(CommandError, words):
                self.shop.link(self.put(f"x/{kind}.gguf", model_file(kind, kind == "dflash")))
        with self.assertRaisesRegex(CommandError, "no such file"):
            self.shop.link(self.home / "no.gguf")

    def test_loose_files_are_offered(self):
        self.put("one/one.gguf")
        self.put("one/mmproj.gguf", model_file("clip", False))
        self.assertEqual([f["name"] for f in self.shop.view({})["loose"]], ["one.gguf"])

    def test_tuned_settings_and_back(self):
        key, before = config.CODER, config.MODELS[config.CODER]
        self.shop.keep(key, {"flags": ["-np", "1", "-ub", "256"], "context": 9999})
        self.assertEqual((config.MODELS[key].flags, config.MODELS[key].context), (("-np", "1", "-ub", "256"), 9999))
        self.shop.keep(key, {"flags": ["-np", "1"], "context": 5000})             # tuned twice: back still means the first
        self.shop.keep(key, None)
        self.assertEqual((config.MODELS[key].flags, config.MODELS[key].context), (before.flags, before.context))
        self.assertEqual(config.linked()["tuned"], {})

    def test_the_next_start_reads_them(self):
        (self.home / "machine.toml").write_text(f"[folders]\nhome = '{self.home}'\n[models.a]\nname = 'A'\npath = 'a.gguf'\ncontext = 1000\n", "utf-8")
        config.LINKED_FILE.write_text(json.dumps({"models": {"b": {"name": "B", "path": "b.gguf", "context": 2000}}, "roles": {"coder": "b"}, "tuned": {"a": {"context": 3000, "flags": ["-x"], "before": {"flags": [], "context": 1000}}}}), "utf-8")
        environment = {k: v for k, v in os.environ.items() if k != "CURLICUE_MODELS"} | {"CURLICUE_MACHINE": str(self.home / "machine.toml")}
        done = subprocess.run([sys.executable, "-c", "import config as c; print(c.PROBLEM, list(c.MODELS), c.PLANNER, c.CODER, c.MODELS['a'].context, c.MODELS['a'].flags, c.NO_MODELS)"], cwd=config.PROJECT_DIR, env=environment, capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), "['a', 'b'] a b 3000 ('-x',) False", done.stderr)


class Hub(Base):
    """A made-up Hugging Face."""
    def setUp(self):
        super().setUp()
        self.data = {"Big-Q4_K_M.gguf": model_file() + b"m" * 3_000_000, "mmproj-F16.gguf": model_file("clip", False), "README.md": b"hi"}
        self.asked, self.breaks = [], 0
        patch = mock.patch.object(shop.Shop, "_open", side_effect=self.open)
        patch.start()
        self.addCleanup(patch.stop)

    def open(self, address, headers=None, timeout=0):
        self.asked.append((address, headers))
        if "/tree/main" in address:
            return Answer(json.dumps([{"type": "file", "path": n, "size": len(d), "lfs": {"oid": hashlib.sha256(d).hexdigest()}} for n, d in self.data.items()] + [{"type": "file", "path": "../../evil.gguf", "size": 5}]).encode())
        data, start = self.data[address.rsplit("/", 1)[1]], int((headers or {}).get("Range", "bytes=0-")[6:-1])
        answer = Answer(data[start:])
        answer.status = 206 if start else 200
        if self.breaks:
            self.breaks -= 1
            answer, read = Answer(data[start:start + 1_200_000]), None
            real = answer.read
            answer.read = lambda n: real(n) or (_ for _ in ()).throw(ConnectionResetError("gone"))
        return answer

    def fetch(self, *files):
        self.shop.download("maker/Big-GGUF", list(files))
        for thread in threading.enumerate():
            if thread is not threading.main_thread() and "_download" in thread.name:
                thread.join(30)
        return self.shop.load

    def test_a_repository(self):
        found = self.shop.files("maker/Big-GGUF")
        self.assertEqual(([m["quant"] for m in found["models"]], found["models"][0]["best"], len(found["eyes"]), found["helpers"]), (["Q4_K_M"], True, 1, []))
        for text, right in (("https://huggingface.co/a/b-GGUF/tree/main?x=1", "a/b-GGUF"), ("hf.co/a/b", "a/b"), ("a/b", "a/b"), ("small coder", ""), ("a/../b", "")):
            self.assertEqual(Shop.repo_in(text), right, text)

    def test_download_and_link(self):
        load = self.fetch("Big-Q4_K_M.gguf", "mmproj-F16.gguf")
        self.assertEqual((load["state"], load.get("problem")), ("done", None))
        self.assertEqual((config.MODELS_DIR / "big-gguf" / "Big-Q4_K_M.gguf").read_bytes(), self.data["Big-Q4_K_M.gguf"])
        self.assertIsNotNone(config.MODELS[load["key"]].mmproj)
        self.assertEqual(list(config.MODELS_DIR.rglob("*.part")), [])

    def test_a_dropped_connection_goes_on(self):
        self.breaks = 1
        load = self.fetch("Big-Q4_K_M.gguf")
        self.assertEqual(load["state"], "done", load)
        self.assertTrue(any((h or {}).get("Range") for _, h in self.asked))

    def test_a_damaged_file_is_thrown_away(self):
        real = self.open
        with mock.patch.object(shop.Shop, "_open", side_effect=lambda a, h=None, timeout=0: Answer(b"z" * len(self.data["Big-Q4_K_M.gguf"])) if "/resolve/" in a else real(a, h)):
            load = self.fetch("Big-Q4_K_M.gguf")
        self.assertEqual((load["state"], "damaged" in load["problem"]), ("failed", True))
        self.assertEqual([p.name for p in config.MODELS_DIR.rglob("*") if p.is_file()], [])

    def test_strange_names_are_refused(self):
        for bad in ("../x.gguf", "a/../../x.gguf", "C:/x.gguf", "x.exe", "/x.gguf", "a\\b.gguf", ".. /x.gguf"):
            with self.subTest(bad), self.assertRaises(CommandError):
                self.shop.download("maker/Big-GGUF", [bad])
        with self.assertRaises(CommandError):
            self.shop.download("../..", ["x.gguf"])


class Redirects(unittest.TestCase):
    def test_a_download_stays_with_hugging_face(self):
        answer = mock.Mock(url="https://evil.example/x")
        with mock.patch("urllib.request.urlopen", return_value=answer), self.assertRaisesRegex(CommandError, "unknown place"):
            Shop._open("https://huggingface.co/a/b/resolve/main/x.gguf")
        for url in ("https://cdn-lfs.huggingface.co/x", "https://cas-bridge.xethub.hf.co/x", "https://huggingface.co/x"):
            with mock.patch("urllib.request.urlopen", return_value=mock.Mock(url=url)):
                Shop._open("https://huggingface.co/x")
        with mock.patch("urllib.request.urlopen", return_value=mock.Mock(url="https://evilhuggingface.co/x")), self.assertRaises(CommandError):
            Shop._open("https://huggingface.co/x")


if __name__ == "__main__":
    unittest.main()
