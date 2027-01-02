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
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

import config
from harness import gguf, shop
from harness.files import CommandError
from harness.shop import Shop

REAL_OPEN = Shop.__dict__["_open_program"]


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


threading_wait = threading.Event.wait


class Answer(io.BytesIO):
    status = 200


class Base(unittest.TestCase):
    def test_parameters_are_counted(self):
        """Without the big tables, and over all pieces. What a file says about itself is not asked."""
        def file(tensors):
            head = bytearray(model_file(**{"general.size_label": "256x23B"}))
            head[8:16] = struct.pack("<Q", len(tensors))
            return bytes(head) + b"".join(struct.pack("<Q", len(n)) + n + struct.pack("<I", len(s)) + struct.pack(f"<{len(s)}Q", *s) + struct.pack("<IQ", 0, 0) for n, s in tensors)
        with tempfile.TemporaryDirectory() as folder:
            one, two = Path(folder) / "a-00001-of-00002.gguf", Path(folder) / "a-00002-of-00002.gguf"
            one.write_bytes(file([(b"blk.0.weight", (1000, 3000)), (b"norm", (50,))]))
            two.write_bytes(file([(b"per_layer_token_embd.weight", (100_000, 100_000)), (b"blk.1.weight", (7,))]))
            self.assertEqual(Shop.parameters(one), 3_000_057)
            one.write_bytes(b"GGUF")
            self.assertEqual(Shop.parameters(one), 0)

    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home, self.said = Path(holder.name), []
        for name, value in (("MODELS_DIR", self.home / "models"), ("LINKED_FILE", self.home / "linked.json"), ("MODELS", dict(config.MODELS)), ("REPLY_ROOM", dict(config.REPLY_ROOM)), *((n, getattr(config, n)) for n in shop.ROLES.values())):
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

    def test_long_lists_of_words_are_stepped_over(self):
        words = [b"a" * (n % 41) for n in range(300)] + [b"b" * 500, b""]
        data = b"".join(struct.pack("<Q", len(w)) + w for w in words)
        for part in (8, 9, 64, 300, 10**6):
            with self.subTest(part):
                file = io.BytesIO(data + b"after")
                gguf._Reader(file).skip_texts(len(words), part)
                self.assertEqual(file.read(), b"after")
        for bad in (data[:-300], data[:-4], struct.pack("<Q", 2**40)):
            with self.assertRaises(gguf.NotAModel):
                reader = gguf._Reader(io.BytesIO(bad))
                reader.skip_texts(len(words))
                reader.take(1)

    def test_broken_files_are_refused_politely(self):
        for data in (b"", b"hello there", model_file()[:90], b"GGUF" + struct.pack("<IQQ", 3, 0, 9) + b"\xff" * 60):
            with self.subTest(data=data[:12]), self.assertRaises(gguf.NotAModel):
                gguf.facts(self.put("a/b.gguf", data or b"x"))

    def test_roles_of_files(self):
        for kind, talks, right in (("tiny", True, "model"), ("clip", False, "eyes"), ("dflash", True, "helper"), ("tiny-assistant", True, "helper"), ("flux", False, "other")):
            self.assertEqual(Shop.role_of(self.put(f"r/{kind}.gguf", model_file(kind, talks))), right)
        self.assertEqual(Shop.role_of(self.put("r/x-00002-of-00002.gguf")), "other")


class Linking(Base):
    def test_who_was_never_chosen_follows_at_once(self):
        """Or an old model is opened in the middle of a job, until the app is started again."""
        with mock.patch.multiple(config, MODELS=dict.fromkeys("abc"), PLANNER="a", CODER="a", SECOND_CODER="a", HELPER="a", NO_MODELS=False), mock.patch.object(self.shop, "_save"):
            four = lambda: (config.PLANNER, config.CODER, config.SECOND_CODER, config.HELPER)
            with mock.patch.object(config, "chosen_roles", return_value=set()):
                self.shop.give_role("planner", "b")
                self.assertEqual(four(), ("b",) * 4)
            with mock.patch.object(config, "chosen_roles", return_value={"planner", "helper"}):
                self.shop.give_role("coder", "c")
                self.assertEqual(four(), ("b", "c", "c", "b"))
                self.shop.give_role("planner", "a")
                self.assertEqual(four(), ("a", "c", "c", "b"), "the helper was chosen")

    def test_a_model_for_code_writes_for_the_agent_too(self):
        from types import SimpleNamespace

        from harness.server import Handler
        gave, finder = [], SimpleNamespace(give_job=lambda job, key: "", picks=list)
        me = SimpleNamespace(server=SimpleNamespace(finder=finder, shop=SimpleNamespace(give_role=lambda role, key: gave.append((role, key)))))
        with mock.patch.multiple(config, MODELS=dict.fromkeys("ab"), PLANNER="a", CODER="a", SECOND_CODER="a", HELPER="a"):
            self.assertEqual(Handler.post_finder(me, {"do": "job", "job": "code", "key": "b"})["agent"], "a")
            Handler.post_finder(me, {"do": "job", "job": "quick", "key": "b"})
            Handler.post_finder(me, {"do": "job", "job": "code", "key": ""})
            self.assertEqual(gave, [("coder", "b")])
            config.CODER = "b"
            Handler.post_finder(me, {"do": "job", "job": "code", "key": "", "agent": "a"})
            self.assertEqual(gave[1:], [("coder", "a")], "undone")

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
        self.assertEqual((view["restart"], config.CODER), (False, key))         # roles count at once
        self.assertEqual(next(m for m in view["models"] if m["key"] == key)["roles"], ["coder"])
        self.shop.unlink(key)
        self.assertEqual((config.linked()["models"], config.linked()["roles"], key in config.MODELS), ({}, {}, False))
        self.assertEqual(config.CODER, config.PLANNER)                           # somebody else does its job
        self.assertTrue(file.exists())
        with self.assertRaisesRegex(CommandError, "machine.toml"):
            self.shop.unlink(config.PLANNER)

    def test_only_models_can_be_linked(self):
        for kind, words in (("clip", "eyes"), ("dflash", "predictor"), ("flux", "not a model to chat")):
            with self.assertRaisesRegex(CommandError, words):
                self.shop.link(self.put(f"x/{kind}.gguf", model_file(kind, kind == "dflash")))
        with self.assertRaisesRegex(CommandError, "no such file"):
            self.shop.link(self.home / "no.gguf")

    def test_new_models_go_to_the_chosen_folder_and_old_ones_are_still_found(self):
        old, new = self.put("one/one.gguf"), self.home / "other drive"
        key = self.shop.link(old)
        self.put("two/two.gguf")
        self.assertEqual(self.shop.use_folder(str(new)), 0)
        rows = self.shop.view({})["folders"]
        self.assertEqual([(Path(r["path"]).name, r["now"], r["usual"], r["count"]) for r in rows], [("other drive", True, False, 0), ("models", False, True, 2)])
        self.assertEqual([f["name"] for f in self.shop.view({})["loose"]], ["two.gguf"])
        self.assertEqual(self.shop._folder("maker/New-GGUF").parent, config.model_folders()[0])
        self.assertEqual(self.shop._folder("maker/Two"), config.MODELS_DIR / "two")          # what was begun there goes on there
        self.shop.delete(key, sure=True)
        self.assertFalse(old.exists())

    def test_a_model_that_was_moved_is_found_again(self):
        old, new = self.put("one/one.gguf"), self.home / "other drive"
        self.put("one/mmproj.gguf", model_file("clip", False))
        key = self.shop.link(old)
        (new / "one").mkdir(parents=True)
        for file in old.parent.iterdir():
            file.rename(new / "one" / file.name)
        self.assertEqual(self.shop.use_folder(str(new)), 1)
        self.assertEqual((config.MODELS[key].path, config.MODELS[key].mmproj), (config.model_folders()[0] / "one" / "one.gguf", config.model_folders()[0] / "one" / "mmproj.gguf"))
        self.assertEqual(self.shop.find_again(), 0)

    def test_folders_that_are_refused_or_forgotten(self):
        for bad in ("", "models", "C:\\", r"C:\Windows\models", str(config.PROJECT_DIR / "models"), str(Path.home())):
            with self.assertRaises(CommandError, msg=bad):
                self.shop.use_folder(bad)
        self.shop.use_folder(str(self.home / "a"))
        self.shop.use_folder(str(self.home / "b"))
        self.assertEqual([f.name for f in config.model_folders()], ["b", "models", "a"])
        for bad in config.model_folders()[:2]:
            with self.assertRaises(CommandError):
                self.shop.forget_folder(str(bad))
        self.shop.forget_folder(str(config.model_folders()[2]))
        self.assertEqual([f.name for f in config.model_folders()], ["b", "models"])
        self.assertTrue((self.home / "a").is_dir())           # only the list is changed

    def test_loose_files_are_offered(self):
        self.put("one/one.gguf")
        self.put("one/mmproj.gguf", model_file("clip", False))
        self.assertEqual([f["name"] for f in self.shop.view({})["loose"]], ["one.gguf"])

    def test_models_of_other_programs_are_used_where_they_are(self):
        """Somebody who comes from another program has gigabytes of models already."""
        theirs = self.home / "theirs"
        studio, blobs = theirs / ".lmstudio/models/maker/Tiny-GGUF", theirs / ".ollama/models/blobs"
        for folder in (studio, blobs, theirs / ".ollama/models/manifests/registry/library/tiny", theirs / "moved/maker/Small-GGUF"):
            folder.mkdir(parents=True)
        (studio / "tiny-Q4.gguf").write_bytes(model_file())
        (studio / "mmproj.gguf").write_bytes(model_file("clip", False))
        (theirs / "moved/maker/Small-GGUF/small-Q4.gguf").write_bytes(model_file(more=1))
        (theirs / ".lmstudio/settings.json").write_text(json.dumps({"downloadsFolder": str(theirs / "moved")}), "utf-8")
        eyes = model_file()                                      # one of Ollama's own kind: the eyes are in the same file
        at = struct.pack("<Q", 10) + b"v.patch_em" + struct.pack("<IQIQ", 1, 8, 0, 0)
        for letter, tag, data in (("a", "4b", model_file(extra=2)), ("b", "sees", eyes[:8] + struct.pack("<Q", 1) + eyes[16:] + at), ("c", "own", model_file("gptoss"))):
            (blobs / f"sha256-{letter * 64}").write_bytes(data)
            (theirs / ".ollama/models/manifests/registry/library/tiny" / tag).write_text(json.dumps({"layers": [{"mediaType": "application/vnd.ollama.image.model", "digest": f"sha256:{letter * 64}"}]}), "utf-8")
        (theirs / ".ollama/models/manifests/registry/library/tiny/bad").write_text('{"layers": [{"mediaType": "application/vnd.ollama.image.model", "digest": "sha256:../../secret"}]}', "utf-8")
        with mock.patch("harness.neighbours.HOME", theirs), mock.patch.dict("os.environ", {"OLLAMA_MODELS": ""}):
            found = {f["name"]: f for f in self.shop.view({})["elsewhere"]}
            self.assertEqual({n: f["from"] for n, f in found.items()}, {"tiny-Q4.gguf": "LM Studio", "small-Q4.gguf": "LM Studio", "tiny:4b": "Ollama"})
            key = self.shop.link(found["tiny:4b"]["path"])
            self.assertNotIn("tiny:4b", [f["name"] for f in self.shop.view({})["elsewhere"]])
            with self.assertRaisesRegex(CommandError, "not in one of your folders"):
                self.shop.delete(key)
        self.assertEqual(self.shop.view({})["elsewhere"], [], "a test never looks at the real folders")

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


class Hiccups(Base):
    def answers(self, *codes):
        left = list(codes)

        def urlopen(request, timeout=0):
            code = left.pop(0)
            if code != 200:
                raise urllib.error.HTTPError(request.full_url, code, "x", {}, None)
            answer = Answer(b"here")
            answer.url = "https://huggingface.co/x"
            return answer
        with mock.patch.object(shop.urllib.request, "urlopen", urlopen), mock.patch.object(shop.time, "sleep"):
            return self.shop._open("https://huggingface.co/x").read(), left

    def test_an_error_of_the_server_is_tried_again(self):
        self.assertEqual(self.answers(502, 503, 200), (b"here", []))
        for codes in ((502, 502, 502), (429,)):
            with self.assertRaises(shop.Lost):                   # so a download goes on by itself later
                self.answers(*codes)
        for code, words in ((404, "does not exist"), (403, "sign in"), (418, "418")):
            with self.assertRaisesRegex(CommandError, words) as caught:
                self.answers(code)
            self.assertNotIsInstance(caught.exception, shop.Lost)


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
        if "/resolve/main/" not in address:
            return Answer(b"{}")                                 # about the repository: nothing special
        data, start = self.data[address.split("/resolve/main/")[1]], int((headers or {}).get("Range", "bytes=0-")[6:-1])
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

    def test_a_search_finds_what_sees_pictures_too(self):
        """Most models to chat with do, and are filed under that. What draws or only listens is left out."""
        rows = [{"id": f"maker/{i}", "pipeline_tag": tag} for i, tag in enumerate(("text-generation", "image-text-to-text", None, "text-to-image", "feature-extraction"))]
        with mock.patch.object(self.shop, "_ask", return_value=rows) as asked:
            self.assertEqual([(r["repo"], r["sees"]) for r in self.shop.search("big 35b")["found"]], [("maker/0", False), ("maker/1", True), ("maker/2", False)])
            self.assertNotIn("pipeline_tag", asked.call_args.kwargs)
            self.shop.search("big 35b", "sees")
            self.assertEqual(asked.call_args.kwargs["pipeline_tag"], "image-text-to-text")

    def test_a_repository(self):
        found = self.shop.files("maker/Big-GGUF")
        self.assertEqual(([m["quant"] for m in found["models"]], found["models"][0]["best"], len(found["eyes"]), found["helpers"]), (["Q4_K_M"], True, 1, []))
        for text, right in (("https://huggingface.co/a/b-GGUF/tree/main?x=1", "a/b-GGUF"), ("hf.co/a/b", "a/b"), ("a/b", "a/b"), ("small coder", ""), ("a/../b", "")):
            self.assertEqual(Shop.repo_in(text), right, text)

    def test_a_table_in_its_own_folder_comes_along(self):
        """It becomes the piece that the model lacks, counts as no size on the card, and a second size of the model uses the same one."""
        model, table = model_file() + b"m" * 3_000_000, model_file() + b"t" * 2_000_000
        self.data = {"Big-IQ2-00001-of-00002.gguf": model, "Big-IQ3-00001-of-00002.gguf": model + b"m" * 9, "ngram/Big-ngram-BF16.gguf": table + b"t", "ngram/Big-ngram-Q8_0.gguf": table}
        rows = self.shop.files("maker/Big-GGUF")["models"]
        self.assertEqual([(r["files"], r["table"], r["bytes"]) for r in rows], [([n, "ngram/Big-ngram-Q8_0.gguf"], len(table), len(self.data[n]) + len(table)) for n in list(self.data)[:2]])
        folder = config.MODELS_DIR / "big-gguf"
        for r in rows:
            load = self.fetch(*r["files"])
            self.assertEqual((load["state"], load.get("problem")), ("done", None))
        self.assertEqual((folder / "Big-IQ2-00002-of-00002.gguf").read_bytes(), table)
        self.assertTrue((folder / "Big-IQ3-00002-of-00002.gguf").samefile(folder / "Big-IQ2-00002-of-00002.gguf"))
        self.assertEqual(sum("ngram-Q8_0" in a for a, _ in self.asked), 1)
        self.assertEqual(len(list(folder.iterdir())), 4)

    def test_a_table_as_the_last_piece_is_no_size_on_the_card(self):
        gb = 2**30
        tree = [{"type": "file", "path": f"{q}/Big-{q}-0000{n}-of-00002.gguf", "size": s} for q, big in (("IQ2_S", 8), ("IQ3_S", 10), ("Q8_0", 30)) for n, s in ((1, big * gb), (2, 11 * gb))]
        with mock.patch.object(self.shop, "_ask", lambda *a, **k: tree), mock.patch.object(shop.monitor, "model_room", lambda: (16000, True)):
            self.assertEqual([(m["fits"], m["table"], m["bytes"] // gb) for m in self.shop.files("a/b")["models"]], [("good", 11 * gb, 19), ("good", 11 * gb, 21), ("big", 11 * gb, 41)])
            tree[1]["size"] += 1                                 # the last pieces differ: then they are parts of the model like any other
            self.assertEqual([(m["fits"], m.get("table")) for m in self.shop.files("a/b")["models"]], [("big", None)] * 3)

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

    def broken_up(self, every, total=None):
        """A server that sends `every` bytes at a time, and then breaks off or answers nothing. total: so many bytes in all."""
        sent, usual = [0], self.open

        def open_(address, headers=None, timeout=0):
            answer = usual(address, headers, timeout)
            if "/tree/main" in address:
                return answer
            room = every if total is None else min(every, total - sent[0])
            if room <= 0:
                raise shop.Lost("error 502")
            data = answer.read(room)
            sent[0] += len(data)
            short = Answer(data)
            short.status = answer.status
            return short
        with mock.patch.object(shop.Shop, "_open", side_effect=open_), mock.patch.object(shop.threading.Event, "wait", lambda self, timeout=None: self.is_set() if timeout else threading_wait(self)):
            return self.fetch("Big-Q4_K_M.gguf")

    def test_many_breaks_do_not_matter_while_something_arrives(self):
        self.assertEqual(self.broken_up(200_000)["state"], "done")            # 16 pieces, and only six tries in vain are allowed
        self.assertEqual((config.MODELS_DIR / "big-gguf" / "Big-Q4_K_M.gguf").read_bytes(), self.data["Big-Q4_K_M.gguf"])

    def test_nothing_more_arrives(self):
        load = self.broken_up(200_000, 500_000)
        self.assertEqual((load["state"], load["lost"]), ("failed", True))     # it waits, and goes on by itself later
        self.assertEqual(self.shop.view({})["unfinished"][0]["have"], 500_000)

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


    # ------------------------------------------------------------ several at once, and broken off ones
    def settle(self):
        for _ in range(200):
            busy = [t for t in threading.enumerate() if "_download" in t.name]
            if not busy:
                return
            for t in busy:
                t.join(10)

    def test_the_next_one_waits_and_then_comes(self):
        self.data["Small-Q4_K_M.gguf"] = model_file() + b"s" * 1000
        gate, real = threading.Event(), self.open
        with mock.patch.object(shop.Shop, "_open", side_effect=lambda a, h=None, timeout=0: (gate.wait(10), real(a, h))[1]):
            self.shop.download("maker/Big-GGUF", ["Big-Q4_K_M.gguf"])
            self.shop.download("maker/Small-GGUF", ["Small-Q4_K_M.gguf"])
            self.assertEqual([w["repo"] for w in self.shop.view({})["waiting"]], ["maker/Small-GGUF"])
            self.assertEqual(len(json.loads((self.home / "downloads.json").read_text())), 2)
            for repo, file in (("maker/Big-GGUF", "Big-Q4_K_M.gguf"), ("maker/Small-GGUF", "Small-Q4_K_M.gguf")):
                with self.assertRaisesRegex(CommandError, "already"):
                    self.shop.download(repo, [file])
            gate.set()
            self.settle()
        self.assertEqual(len(config.linked()["models"]), 2)
        self.assertEqual(sorted(config.linked()["sources"].values()), ["maker/Big-GGUF", "maker/Small-GGUF"])
        self.assertEqual((json.loads((self.home / "downloads.json").read_text()), self.shop.view({})["unfinished"]), ([], []))

    def test_one_that_was_broken_off_is_remembered_and_goes_on(self):
        with mock.patch.object(shop.Shop, "_stream", side_effect=CommandError("The internet is gone.")):
            self.fetch("Big-Q4_K_M.gguf")
        half = config.MODELS_DIR / "big-gguf" / "Big-Q4_K_M.gguf.part"
        half.write_bytes(self.data["Big-Q4_K_M.gguf"][:1000])
        self.shop = Shop(self.said.append)                       # the app was closed and opened
        row, = self.shop.view({})["unfinished"]
        self.assertEqual((row["repo"], row["have"]), ("maker/Big-GGUF", 1000))
        self.assertEqual(self.shop.load["state"], "idle")        # nothing goes online by itself
        self.shop.carry_on(row["id"])
        self.settle()
        self.assertEqual((self.shop.load["state"], self.shop.view({})["unfinished"]), ("done", []))
        self.assertIn({"Range": "bytes=1000-"}, [h for _, h in self.asked])

    def broken_off(self, error):
        with mock.patch.object(shop.Shop, "_stream", side_effect=error):
            self.fetch("Big-Q4_K_M.gguf")

    def test_no_half_file_is_left_behind_and_none_is_taken_from_another(self):
        folder = config.MODELS_DIR / "big-gguf"
        folder.mkdir(parents=True, exist_ok=True)
        half = lambda name: folder / f"{name}.part"
        item = lambda *files: {"repo": "maker/Big-GGUF", "files": list(files), "setup": "", "beside": "", "problem": "x", "lost": True}
        for name in ("a.gguf", "eyes.gguf"):
            half(name).write_bytes(b"x")
        self.shop.unfinished = [item("a.gguf", "eyes.gguf")]
        with mock.patch.object(self.shop, "_begin"):             # the same again, but without its eyes
            self.shop.download("maker/Big-GGUF", ["a.gguf"])
        self.assertEqual((half("a.gguf").exists(), half("eyes.gguf").exists()), (True, False))
        half("eyes.gguf").write_bytes(b"x")
        self.shop.unfinished = [item("a.gguf", "eyes.gguf"), item("b.gguf", "eyes.gguf")]
        self.shop.drop("maker/Big-GGUF|a.gguf")
        self.assertEqual((half("a.gguf").exists(), half("eyes.gguf").exists()), (False, True))
        self.shop.drop("maker/Big-GGUF|b.gguf")
        self.assertFalse(half("eyes.gguf").exists())

    def test_a_fast_press_begins_no_second_one_beside_it(self):
        """FOUND by shaking it: a stopped download said so a moment before it was over."""
        beside = []

        def tell(message):
            if (message.get("load") or {}).get("state") == "failed" and not beside:
                beside.append(1)
                self.shop.download("maker/Big-GGUF", ["mmproj-F16.gguf"])
                beside.append([len(self.shop.waiting), self.shop.working])
        self.shop.tell = tell
        with mock.patch.object(shop.Shop, "_stream", side_effect=[CommandError("x"), CommandError("x")]):
            self.fetch("Big-Q4_K_M.gguf")
            self.settle()
        self.assertEqual(beside, [1, [1, True]])
        self.assertFalse(self.shop.working)

    def test_what_nobody_expected_does_not_block_the_next_one(self):
        with mock.patch.object(shop.Shop, "_stream", side_effect=ZeroDivisionError), mock.patch.object(shop.traceback, "print_exc"):
            self.assertIn("broke", self.fetch("Big-Q4_K_M.gguf")["problem"])
        self.assertEqual(self.fetch("Big-Q4_K_M.gguf")["state"], "done")

    def test_it_goes_on_by_itself_when_the_app_opens(self):
        self.broken_off(CommandError("The app was closed."))
        self.shop = Shop(self.said.append)
        self.shop.resume()
        self.settle()
        self.assertEqual((self.shop.load["state"], self.shop.unfinished), ("done", []))

    def test_what_the_user_stopped_stays_stopped(self):
        def stopped(*_, **__):
            self.shop.cancel()
            raise CommandError("Stopped.")
        with mock.patch.object(shop.Shop, "_stream", side_effect=stopped):
            self.fetch("Big-Q4_K_M.gguf")
        self.shop = Shop(self.said.append)                       # also after a restart
        self.shop.resume()
        self.shop.resume(lost=True)
        self.assertEqual((self.shop.load["state"], len(self.shop.unfinished)), ("idle", 1))
        self.shop.carry_on(self.shop.view({})["unfinished"][0]["id"])       # but its button works
        self.settle()
        self.assertEqual(self.shop.unfinished, [])

    def test_only_a_lost_connection_is_tried_again_later(self):
        self.broken_off(CommandError("There is not enough room on the drive."))
        self.shop.resume(lost=True)
        self.assertEqual(len(self.shop.unfinished), 1)
        self.shop.unfinished = []
        self.broken_off(shop.Lost("No connection."))
        self.shop.resume(lost=True)
        self.settle()
        self.assertEqual((self.shop.load["state"], self.shop.unfinished), ("done", []))

    def test_a_broken_off_one_can_be_dropped(self):
        with mock.patch.object(shop.Shop, "_stream", side_effect=CommandError("gone")):
            self.fetch("Big-Q4_K_M.gguf")
        half = config.MODELS_DIR / "big-gguf" / "Big-Q4_K_M.gguf.part"
        half.write_bytes(b"x")
        self.shop.drop(self.shop.view({})["unfinished"][0]["id"])
        self.assertEqual((half.exists(), self.shop.view({})["unfinished"], Shop().unfinished), (False, [], []))

    def test_a_list_that_somebody_changed_is_not_trusted(self):
        (self.home / "downloads.json").write_text(json.dumps([{"repo": "a/b", "files": ["../../x.gguf"]}]))
        self.assertEqual(Shop().unfinished, [])

    # ------------------------------------------------------------ what others measured
    def test_published_scores_come_with_their_source(self):
        key = self.fetch("Big-Q4_K_M.gguf")["key"]
        told = {"maker/Big-GGUF": {"evalResults": [], "baseModels": {"models": [{"id": "maker/Big"}]}},
                "maker/Big": {"evalResults": [{"verified": True, "data": {"dataset": {"id": "x/gpqa", "task_id": "diamond"}, "value": 61.234, "date": "2026-12-04T10:03:57.000Z", "source": {"url": "https://x.org/a", "name": "Model Card"}}},
                                              {"data": {"dataset": {"id": "x/y"}, "value": 5, "source": {"url": "javascript:alert(1)"}}}, {"data": {"dataset": {"id": "x/z"}, "value": "much"}}, {}]}}
        with mock.patch.object(shop.Shop, "_ask", lambda s, path, **query: told[path.removeprefix("models/")]):
            found = self.shop.published(key)
        self.assertEqual(found["asked"], ["maker/Big-GGUF", "maker/Big"])
        self.assertEqual([(r["test"], r["part"], r["value"], r["date"], r["source"], r["link"], r["checked"]) for r in found["rows"]], [("gpqa", "diamond", 61.23, "2026-12-04", "Model Card", "https://x.org/a", True), ("y", "", 5, "", "", "", False)])

    # ------------------------------------------------------------ predictors
    def test_a_predictor_is_found_fetched_and_used(self):
        key = self.fetch("Big-Q4_K_M.gguf")["key"]
        self.assertIn("no predictor", self.shop.find_predictor(key)["why"])
        self.data["mtp-Big.gguf"] = model_file() + b"p" * 500    # says that it is a whole model, as a real one does
        found = self.shop.find_predictor(key)
        self.assertEqual((found["repo"], found["files"]), ("maker/Big-GGUF", ["mtp-Big.gguf"]))
        ready = []
        self.shop.ready = ready.append
        self.shop.download(found["repo"], found["files"], key)
        self.settle()
        self.assertEqual((ready, self.shop.load["state"], len(config.linked()["models"])), ([key], "done", 1))
        self.assertEqual(self.shop.find_predictor(key), {"have": "beside"})
        self.assertEqual(self.shop.loose([]), [r for r in self.shop.loose([]) if "mtp" not in r["name"]])

    def test_a_model_from_before_is_found_again_by_its_names(self):
        key = self.fetch("Big-Q4_K_M.gguf")["key"]
        Shop._save(lambda saved: saved.pop("sources"))
        real = self.open
        with mock.patch.object(shop.Shop, "_open", side_effect=lambda a, h=None, timeout=0: Answer(b'[{"id":"x/Other"},{"id":"maker/Big-GGUF"}]') if "/models?" in a else real(a, h)):
            self.assertEqual(self.shop._source(key, config.MODELS[key].path), "maker/Big-GGUF")

    def test_a_model_that_came_some_other_way(self):
        """In a folder of the user's own, with any name: the same file name and the same size are enough, and the predictor goes beside it."""
        self.data["mtp-Big.gguf"] = model_file() + b"p" * 500
        mine = self.home / "my stuff" / "best one" / "Big-Q4_K_M.gguf"
        mine.parent.mkdir(parents=True)
        mine.write_bytes(self.data["Big-Q4_K_M.gguf"] + b"!")    # not the same file
        key, real, asked = self.shop.link(mine), self.open, []

        def open_(address, headers=None, timeout=0):
            if "/models?" in address:
                asked.append(address)
                return Answer(b'[{"id":"maker/Closed-GGUF"},{"id":"maker/Big-GGUF"}]')
            if "/Closed-GGUF/" in address:
                raise CommandError("needs an account")
            return real(address, headers)
        with mock.patch.object(shop.Shop, "_open", side_effect=open_):
            self.assertIn("does not know where", self.shop.find_predictor(key)["why"])
            mine.write_bytes(self.data["Big-Q4_K_M.gguf"])
            found = self.shop.find_predictor(key)
            self.assertEqual((found["repo"], found["files"], config.linked()["sources"][key]), ("maker/Big-GGUF", ["mtp-Big.gguf"], "maker/Big-GGUF"))
            self.assertIn("search=Big&", asked[-1].replace("search=best+one", ""))
            self.shop.download(found["repo"], found["files"], key)
            self.settle()
            self.assertEqual((sorted(f.name for f in mine.parent.iterdir()), self.shop.find_predictor(key), (config.MODELS_DIR / "big-gguf").exists()), (["Big-Q4_K_M.gguf", "mtp-Big.gguf"], {"have": "beside"}, False))
            (mine.parent / "mtp-Big.gguf").unlink()
            (mine.parent / "Other-Q4_K_M.gguf").write_bytes(model_file())
            self.assertIn("folder of its own", self.shop.find_predictor(key)["why"])

    def test_names_of_predictors(self):
        for name, role in (("mtp-Big-Q4_0.gguf", "helper"), ("dflash-Big.gguf", "helper"), ("Big-Q2_0-mtp.gguf", "model"), ("Big-draft-edition.gguf", "model")):
            self.assertEqual(Shop.role_of(self.put(f"r/{name}")), role, name)

    # ------------------------------------------------------------ deleting
    def test_delete_takes_what_belongs_to_it_and_nothing_else(self):
        key = self.fetch("Big-Q4_K_M.gguf", "mmproj-F16.gguf")["key"]
        folder = config.MODELS_DIR / "big-gguf"
        said = self.shop.delete(key)
        self.assertEqual((sorted(said["files"]), folder.exists()), (["Big-Q4_K_M.gguf", "mmproj-F16.gguf"], True))      # only asked
        other = self.put("big-gguf/Second-Q8_0.gguf")
        self.assertEqual(self.shop.delete(key)["files"], ["Big-Q4_K_M.gguf"])
        self.shop.delete(key, True)
        self.assertEqual((other.exists(), (folder / "mmproj-F16.gguf").exists(), key in config.linked()["models"]), (True, True, False))
        outside = self.home / "mine.gguf"
        outside.write_bytes(model_file())
        with self.assertRaisesRegex(CommandError, "leaves it alone"):
            self.shop.delete(self.shop.link(outside), True)
        self.assertTrue(outside.exists())



class PictureModels(Base):
    """From one press to a linked picture model: parts from several repositories, and the program that draws."""
    def setUp(self):
        super().setUp()
        packed = io.BytesIO()
        with zipfile.ZipFile(packed, "w") as z:
            z.writestr("sd-cli.exe", "program")
            z.writestr("ggml.dll", "part")
        self.program = packed.getvalue()
        part = lambda flag, repo, file, n: {"flag": flag, "repo": repo, "file": file, "bytes": n}
        model = lambda size, n: {"id": f"tiny-{size}", "name": "Tiny Painter", "kind": "draw", "maker": "M", "about": "Draws", "steps": 8, "flags": ["--cfg-scale", "1.0"], "edit": "start",
                                 "parts": [part("--diffusion-model", "a/Paint-GGUF", f"paint-{size}.gguf", n), part("--vae", "b/parts", "split/vae/ae.safetensors", 300), part("--llm", "c/Words-GGUF", "words.gguf", 500)]}
        self.list = {"checked": "x", "models": [], "pictures": [model("small", 1000), model("large", 2 * 10**9), model("huge", 90 * 10**9)],
                     "painter": {"name": "painter", "address": "https://github.com/x/y.zip", "bytes": len(self.program), "sha256": hashlib.sha256(self.program).hexdigest()}}
        (self.home / "starters.json").write_text(json.dumps(self.list))
        self.sizes = {"paint-small.gguf": 1000, "paint-large.gguf": 2000, "ae.safetensors": 300, "words.gguf": 500}
        for target, name, new in ((shop, "STARTERS", self.home / "starters.json"), (config, "SD_CLI", self.home / "apps" / "sd" / "sd-cli.exe"), (config, "PICTURE_MODELS", {}), (config, "PICTURES", ""),
                                  (shop.monitor, "model_room", lambda: (8000, False))):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        for name, does in (("_open", self.open), ("_open_program", lambda a: Answer(self.program))):
            patch = mock.patch.object(Shop, name, side_effect=does)
            patch.start()
            self.addCleanup(patch.stop)
        self.asked = []

    def open(self, address, headers=None, timeout=0):
        name = address.split("?")[0].rsplit("/", 1)[1]
        self.asked.append(name)
        if "/tree/main" in address:
            return Answer(json.dumps([{"type": "file", "path": p["file"], "size": self.sizes.get(p["file"].split("/")[-1], 1), "lfs": {"oid": hashlib.sha256(b"d" * self.sizes.get(p["file"].split("/")[-1], 1)).hexdigest()}}
                                      for m in self.list["pictures"] for p in m["parts"] if f"/{p['repo']}/" in address]).encode())
        return Answer(b"d" * self.sizes[name])

    def fetch(self, which):
        self.shop.download_picture(which)
        for thread in threading.enumerate():
            if "_download" in thread.name:
                thread.join(20)
        return self.shop.load

    def test_the_best_size_is_offered(self):
        pick, = self.shop.pictures()["picks"]
        self.assertEqual((pick["id"], pick["fits"], pick["have"], pick["bytes"]), ("tiny-large", "good", False, 2 * 10**9 + 800 + len(self.program)))

    def test_one_press_does_everything(self):
        load = self.fetch("tiny-small")
        self.assertEqual((load["state"], load.get("problem"), load["picture"]), ("done", None, "tiny-small"))
        self.assertEqual((config.SD_CLI.read_text(), (config.SD_CLI.parent / "ggml.dll").exists()), ("program", True))
        painter = config.PICTURE_MODELS["tiny-small"]
        self.assertTrue(painter.ready() and config.PICTURES == "tiny-small")
        self.assertEqual([flag for flag, _ in painter.files], ["--diffusion-model", "--vae", "--llm"])
        self.assertEqual(self.shop.view({})["pictures"][0]["mine"], True)
        self.assertTrue(self.shop.pictures()["picks"][0]["have"])
        self.assertEqual(config._with_linked({}, config.linked())["pictures"]["tiny-small"]["steps"], 8)      # and at the next start

    def test_a_shared_part_is_fetched_once_and_stays(self):
        self.fetch("tiny-small")
        self.fetch("tiny-large")
        self.assertEqual((self.asked.count("words.gguf"), self.asked.count("ae.safetensors")), (1, 1))
        self.assertEqual(self.shop.delete_picture("tiny-small")["files"], ["paint-small.gguf"])
        self.shop.delete_picture("tiny-small", True)
        self.assertEqual((list(config.PICTURE_MODELS), config.PICTURES, config.PICTURE_MODELS["tiny-large"].ready()), (["tiny-large"], "tiny-large", True))
        self.shop.delete_picture("tiny-large", True)
        self.assertEqual((list(config.MODELS_DIR.rglob("*.*")), config.PICTURES), ([], ""))

    def test_a_changed_program_is_not_used(self):
        self.program += b"!"
        load = self.fetch("tiny-small")
        self.assertEqual((load["state"], "damaged" in load["problem"], config.SD_CLI.exists(), config.PICTURE_MODELS), ("failed", True, False, {}))

    def test_a_broken_off_one_goes_on(self):
        with mock.patch.object(Shop, "_stream", side_effect=CommandError("gone")):
            self.fetch("tiny-small")
        row, = Shop().view({})["unfinished"]
        self.assertEqual(row["title"], "Tiny Painter")
        self.shop.carry_on(row["id"])
        for thread in threading.enumerate():
            if "_download" in thread.name:
                thread.join(20)
        self.assertEqual((self.shop.load["state"], self.shop.unfinished), ("done", []))

    def test_the_real_list(self):
        for m in json.loads((config.PROJECT_DIR / "profiles" / "starters.json").read_text("utf-8"))["pictures"]:
            self.assertTrue(all(shop.REPO.fullmatch(p["repo"]) and Shop._safe(p["file"]) and p["bytes"] > 0 and p["licence"] in ("apache-2.0", "mit") for p in m["parts"]), m["id"])
            config._build(config.PictureModel, m["id"], {"name": m["name"], "steps": m["steps"], "flags": m["flags"], "edit": m["edit"], "files": [[p["flag"], p["file"]] for p in m["parts"]]})

    def test_the_program_comes_only_from_github(self):
        with mock.patch.object(Shop, "_open_program", REAL_OPEN), mock.patch("urllib.request.urlopen", return_value=mock.Mock(url="https://evil.example/x")), self.assertRaisesRegex(CommandError, "unknown place"):
            Shop._open_program("https://github.com/x")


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
