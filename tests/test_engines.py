"""Fetching builds of llama.cpp, against a made-up GitHub. Nothing goes online."""
import hashlib
import io
import json
import shutil
import tempfile
import time
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import engines, monitor
from harness.engines import MARK, EngineStore, made_for, pick
from harness.files import CommandError


def release(tag, *names):
    return {"tag_name": tag, "assets": [{"name": n, "size": 1, "digest": "sha256:0", "browser_download_url": "https://github.com/x/" + n} for n in names]}


class Choosing(unittest.TestCase):
    def test_every_card_gets_its_own(self):
        for cards, kind in (([("NVIDIA GeForce RTX 4070", 12000), ("AMD Radeon(TM) Graphics", 500)], "cuda"), ([("Tesla P40", 24576), ("Intel(R) UHD Graphics 770", 128)], "cuda"), ([("AMD Radeon RX 9070 XT", 16000)], "hip"), ([("AMD Radeon(TM) Graphics", 500)], ""),
                            ([("Intel(R) Arc(TM) 130V GPU", 100)], "sycl"), ([("Something else", 9000)], ""), ([], "")):
            self.assertEqual(made_for(cards), kind, cards)
            self.assertIn(kind or "vulkan", engines.KINDS)

    def test_the_newest_that_has_it(self):
        found = [release("b3", "llama-b3-bin-win-vulkan-x64.zip"),
                 release("b2", "llama-b2-bin-win-cuda-9.1-x64.zip", "llama-b2-bin-win-cuda-13.5-x64.zip", "llama-b2-bin-win-cuda-12.4-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip", "cudart-llama-bin-win-cuda-9.1-x64.zip",
                         "llama-b2-bin-win-rocm-10.0-x64.zip", "llama-b2-bin-win-sycl-x64.zip")]
        names = lambda kind, **more: [f["name"] for f in pick(found, kind, **more)[1]]
        self.assertEqual(names("cuda"), ["llama-b2-bin-win-cuda-13.5-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip"])
        self.assertEqual(names("cuda", old=True), ["llama-b2-bin-win-cuda-9.1-x64.zip", "cudart-llama-bin-win-cuda-9.1-x64.zip"])
        self.assertEqual((names("hip"), names("sycl"), pick(found, "vulkan")[0]), (["llama-b2-bin-win-rocm-10.0-x64.zip"], ["llama-b2-bin-win-sycl-x64.zip"], "b3"))
        with self.assertRaises(CommandError):
            pick(found[:1], "cuda")
        for name, old in (("NVIDIA GeForce GTX 1060 6GB", True), ("NVIDIA GeForce RTX 4070", False), ("NVIDIA GeForce GTX 1660", False), ("NVIDIA GeForce GTX 970", True), ("NVIDIA GeForce GTX 750 Ti", True), ("NVIDIA GeForce 940MX", True), ("NVIDIA GeForce GTX 960M", True), ("Tesla P40", True),
                          ("Tesla T4", False), ("NVIDIA TITAN RTX", False), ("NVIDIA TITAN Xp", True), ("NVIDIA Quadro RTX 4000", False), ("Quadro P2000", True), ("NVIDIA RTX A2000 12GB", False),
                          ("NVIDIA GeForce MX450", False), ("NVIDIA GeForce GTX 1650 SUPER", False), ("NVIDIA GeForce RTX 5060 Ti", False), ("NVIDIA GeForce RTX 3080 Laptop GPU", False)):
            self.assertEqual(bool(engines.OLD_NVIDIA.search(name)), old, name)


class Answer(io.BytesIO):
    status = 200


class Fetching(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.apps, self.said, self.asked, self.broken, self.ran = Path(holder.name) / "apps", [], [], 0, []
        box = io.BytesIO()
        with zipfile.ZipFile(box, "w") as z:
            z.writestr("inner/llama-server.exe", b"program" * 90_000)
            z.writestr("inner/ggml-sycl.dll", b"x")
        self.data, self.sum = box.getvalue(), None
        self.devices = "Available devices:\n  SYCL0: A card (8000 MiB)\n"
        self.store = self.fresh()

        def run(words, **_):
            self.ran.append(Path(words[0]).exists())
            return mock.Mock(stdout=self.devices, stderr="", returncode=0)
        for patch in (mock.patch.object(config, "APPS_DIR", self.apps), mock.patch.object(config, "LLAMA_SERVER", self.apps / "llama.cpp" / "llama-server.exe"), mock.patch.object(engines, "ROOM_GB", 0.01),
                      mock.patch.object(config, "MODELS", {}), mock.patch.object(config, "PRIVATE_MODELS", {}), mock.patch.object(config, "linked", lambda: {}), mock.patch.object(monitor, "graphics", lambda: [("Intel Arc", 100)]),
                      mock.patch.object(EngineStore, "_open", lambda _, *words: self.answer(*words)), mock.patch.object(engines.subprocess, "run", run)):
            patch.start()
            self.addCleanup(patch.stop)

    def fresh(self):
        return EngineStore(self.said.append)

    def answer(self, address, start=0):
        self.asked.append((address == engines.RELEASES, start))
        if address == engines.RELEASES:
            rows = [release("b9", f"llama-b9-bin-win-{kind}-x64.zip") for kind in ("sycl", "vulkan")]
            for r in rows:
                r["assets"][0].update(size=len(self.data), digest="sha256:" + (self.sum or hashlib.sha256(self.data).hexdigest()))
            return io.BytesIO(json.dumps(rows).encode())
        found = Answer(self.data[start:] if not self.broken else self.data[start:self.broken])
        found.status = 206 if start else 200
        return found

    def install(self, kind="sycl", store=None):
        store = store or self.store
        store.install(kind)
        end = time.monotonic() + 20
        while store.doing and time.monotonic() < end:
            time.sleep(0.01)
        self.assertIsNone(store.doing)
        return store.problem

    def test_an_old_chip_is_not_offered_a_build_that_leaves_it_out(self):
        for name, kind in (("AMD Radeon RX 9070 XT", "hip"), ("AMD Radeon RX 6600", "hip"), ("AMD Radeon RX 5700 XT", "hip"), ("AMD Radeon Pro W7800", "hip"), ("AMD Radeon RX 7700S", "hip"),
                           ("AMD Radeon RX 580 2048SP", ""), ("Radeon RX 570 Series", ""), ("Radeon RX Vega", ""), ("AMD Radeon VII", ""), ("AMD Radeon R9 390", ""), ("AMD Radeon Pro WX 7100", ""),
                           ("Intel(R) Arc(TM) B580 Graphics", "sycl"), ("Intel(R) Arc(TM) 140V GPU (16GB)", "sycl"), ("Intel(R) Iris(R) Xe Graphics", "sycl"), ("Intel(R) UHD Graphics 770", "sycl"),
                           ("Intel(R) UHD Graphics", "sycl"), ("Intel(R) Graphics", "sycl"), ("Intel(R) UHD Graphics 620", ""), ("Intel(R) HD Graphics 530", ""), ("Intel(R) Iris(R) Plus Graphics 655", ""),
                           ("Intel(R) Iris(R) Plus Graphics", ""), ("Intel(R) Iris(R) Pro Graphics 580", "")):
            self.assertEqual(engines.made_for([(name, 8000)]), kind, name)

    def test_a_full_card_is_recognised_in_the_words_of_each_maker(self):
        from harness.models import NO_ROOM
        for words in ("CUDA error: out of memory", "cudaMalloc failed: out of memory", "failed to allocate CUDA0 buffer of size 9437184000", "CUBLAS_STATUS_ALLOC_FAILED", "cublasCreate: cuBLAS status 2",
                      "hipMalloc failed: out of memory", "vk::Device::allocateMemory: ErrorOutOfDeviceMemory", "UR_RESULT_ERROR_OUT_OF_DEVICE_MEMORY"):
            self.assertRegex(words, NO_ROOM)
        for words in ("CUDA error: invalid device ordinal", "cublasCreate: cuBLAS status 1", "offloaded 33/33 layers to GPU"):
            self.assertNotRegex(words, NO_ROOM)

    def test_it_comes_is_tried_and_lies_in_its_place(self):
        self.assertEqual(self.install(), "")
        home = self.apps / "llama.cpp-sycl"
        self.assertTrue((home / "llama-server.exe").exists() and (home / MARK).exists())
        self.assertEqual(([p.name for p in self.apps.iterdir()], self.ran), (["llama.cpp-sycl"], [True]))      # nothing is left over
        self.assertEqual((self.said[-1]["doing"], self.said[0]["doing"]["part"]), (None, 0))
        self.assertEqual((self.install(), len(self.asked)), ("", 2))      # it is here: nothing is fetched twice

    def test_the_usual_one_comes_by_itself_when_the_connection_is_back(self):
        """FOUND: a model goes on by itself after a break. The program that runs it did not, so the model lay there and nothing could open it."""
        ended = lambda store: [time.sleep(0.01) for _ in range(2000) if store.doing]
        self.broken = len(self.data) // 2
        self.assertIn("connection", self.install("vulkan"))
        self.store.again()                                       # still offline
        ended(self.store)
        self.assertTrue(self.store.lost)
        self.broken = 0
        self.store.again()
        ended(self.store)
        self.assertEqual((self.store.problem, self.store.missing()), ("", False))
        many = len(self.asked)
        self.store.again()                                       # it is here: nothing more is asked for
        self.assertEqual(len(self.asked), many)

    def test_a_damaged_one_is_not_tried_for_ever(self):
        self.sum = "0" * 64
        self.assertIn("damaged", self.install("vulkan"))
        many = len(self.asked)
        self.store.again()
        self.assertEqual((len(self.asked), self.store.doing), (many, None))

    def test_it_goes_on_where_it_broke_off_also_after_a_restart(self):
        self.broken = len(self.data) // 2
        self.assertIn("connection", self.install())
        self.assertTrue(self.store.lost)
        self.broken, self.asked, again = 0, [], self.fresh()
        self.assertEqual(self.install(store=again), "")
        self.assertEqual(self.asked, [(False, len(self.data) // 2)])      # the same file, and only the rest of it
        self.assertTrue((self.apps / "llama.cpp-sycl" / "llama-server.exe").exists())

    def test_without_a_connection_it_is_only_lost(self):
        with mock.patch.object(EngineStore, "_open", mock.Mock(side_effect=urllib.error.URLError("no"))):
            self.assertTrue(self.install())
        self.assertTrue(self.store.lost)

    def test_a_changed_file_is_thrown_away(self):
        self.sum = "0" * 64
        self.assertIn("damaged", self.install())
        self.assertEqual((self.store.lost, self.ran, (self.apps / "llama.cpp-sycl").exists()), (False, [], False))
        self.assertEqual(list(self.apps.rglob("*.part")), [])

    def test_one_that_does_not_see_the_card_is_thrown_away(self):
        self.devices = "Available devices:\n"
        self.assertIn("does not work with this graphics card", self.install())
        self.assertEqual(list(self.apps.iterdir()), [])

    def test_the_missing_program_is_put_back(self):
        self.devices = ""                                        # it also works without a graphics chip
        self.assertTrue(self.store.missing())
        self.assertEqual(self.install("vulkan"), "")
        self.assertFalse(self.store.missing())
        with mock.patch.object(config, "LLAMA_SERVER", self.apps / "my own" / "llama-server.exe"):      # somebody chose the place, and looks after it
            self.assertFalse(self.store.missing())

    def test_a_folder_of_the_user_is_left_alone(self):
        (self.apps / "llama.cpp-sycl").mkdir(parents=True)
        (self.apps / "llama.cpp-sycl" / "mine.txt").write_text("x")
        self.assertIn("Move it away", self.install())
        self.assertEqual(self.asked, [])

    def test_only_what_nobody_uses_goes(self):
        home = self.apps / "llama.cpp-sycl"
        self.install()
        with mock.patch.object(config, "linked", lambda: {"tuned": {"a": {"program": str(home / "llama-server.exe")}}}):
            self.assertEqual(self.store.tidy(), [])
        with mock.patch.object(config, "MODELS", {"a": mock.Mock(program=home / "llama-server.exe")}):
            self.assertEqual(self.store.tidy(), [])
        self.assertEqual((self.store.tidy(), home.exists()), (["sycl"], False))
        shutil.copytree(self.apps, home)                         # one without our mark is somebody's own
        self.assertEqual((self.store.tidy(), home.exists()), ([], True))


if __name__ == "__main__":
    unittest.main()
