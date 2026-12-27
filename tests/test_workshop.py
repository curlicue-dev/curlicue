"""Testing and tuning models, with a model whose speed depends on its flags as we say."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import workshop
from harness.files import CommandError
from harness.models import LowMemory, Reply
from harness.workshop import Workshop, value, with_flags

ANSWERS = {"17 + 26": "43", "Australia": "Canberra", "largest in our": "Jupiter", "backwards": "enots", "Tom": "Black", "Eiffel": '{"city": "Paris"}', "print(len": "4", "German": "Guten Morgen"}


class Flags(unittest.TestCase):
    def test_other_values_take_the_place_of_the_old_ones(self):
        flags = ("-ngl", "all", "-md", "x.gguf", "--ubatch-size", "128", "--spec-type", "draft-mtp")
        self.assertEqual((value(flags, "--spec-draft-model"), value(flags, "-ub"), value(flags, "-fa")), ("x.gguf", "128", None))
        self.assertEqual(with_flags(flags, ub=256, spec_draft_model=None, spec_type="ngram-mod"), ("-ngl", "all", "-ub", "256", "--spec-type", "ngram-mod"))


class Tuning(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        file = Path(holder.name) / "m.gguf"
        file.write_bytes(b"x")
        self.key = config.CODER
        model = workshop.replace(config.MODELS[self.key], path=file, mmproj=None, flags=("-ngl", "all"), context=8192)
        for target, name, new in ((config, "MODELS", {**config.MODELS, self.key: model}), (config, "LLAMA_SERVER", file), (config, "DATA_DIR", Path(holder.name)), (workshop, "RESULTS", Path(holder.name) / "r.json"),
                                  (workshop, "helpers", lambda m: [("its own built-in helper", "draft-mtp", None)]), (workshop, "guessers", lambda p: ("draft-mtp", "ngram-mod") if p != holder.name + "/old" else ()), (workshop, "builds", lambda: self.builds),
                                  (workshop.gguf, "facts", lambda p: {"context": 16384})):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.builds, self.here = [], holder.name
        self.room = Workshop()
        self.room.models.count_tokens = lambda messages: 4000
        self.speed = lambda flags, context: 20
        self.asked, self.trouble = [], ""
        self.loads, self.broken = [], lambda flags: False
        self.room.models.load = self.load
        self.room.models.unload = lambda: None
        self.room.models.chat = self.chat

    def load(self, key, stop=None):
        self.model = self.room.models.catalogue[key]
        self.loads.append(self.model)
        if self.model.context > 16384:
            raise LowMemory("full")

    def chat(self, messages, **options):
        text, speed = messages[0]["content"], self.speed(self.model.flags, self.model.context)
        self.asked.append(text)
        if "LONG" in self.trouble and "secret numbers" in text and self.model.context > 8192:
            raise LowMemory("full")
        right = next((a for q, a in ANSWERS.items() if q in text), None)
        body = right or ("31" if "shelf is item" in text else "class Rack:\n    def x" if "Rename" in text and not self.broken(self.model.flags) else "def get(): pass")
        return Reply(body, finish="stop", prompt_tokens=900, tokens=50, speed=speed)

    def run_it(self, mode, length="medium"):
        self.room.start(self.key, mode, length)
        self.room.thread.join(20)
        return self.room.now

    def test_quick(self):
        now = self.run_it("quick")
        self.assertEqual((now["quick"]["right"], now["quick"]["of"], now["quick"]["good"], now["problem"]), (8, 8, True, ""))
        self.assertEqual(Workshop().results[self.key]["quick"]["right"], 8)

    def test_the_fastest_settings_are_found(self):
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1) * (1.5 if value(flags, "--spec-draft-n-max") == "5" else 1)
        now = self.run_it("tune")
        better = now["better"]
        self.assertEqual((value(better["flags"], "--spec-type"), value(better["flags"], "--spec-draft-n-max"), better["context"]), ("draft-mtp", "5", 16384))
        self.assertGreater(now["gain"], 2)
        self.assertEqual([t["name"] for t in now["trials"][-3:-1]], ["The best of these once more", "The old settings once more"])
        self.assertIn("Held", now["trials"][-1]["note"])
        self.assertEqual(config.MODELS[self.key].flags, ("-ngl", "all"))           # nothing is changed until the user says so

    def test_fast_but_wrong_does_not_win(self):
        self.speed = lambda flags, context: 90 if "draft-mtp" in " ".join(flags) else 20
        self.broken = lambda flags: "draft-mtp" in " ".join(flags)
        now = self.run_it("tune")
        self.assertNotIn("draft-mtp", " ".join((now["better"] or {"flags": []})["flags"]))
        self.assertIn("wrong", next(t for t in now["trials"] if "helper" in t["name"])["note"])

    def test_another_build_that_is_faster_is_found_and_kept(self):
        fast = Path(self.here) / "fast.exe"
        self.builds = [("Intel SYCL", "Intel SYCL", 9, fast), ("Vulkan", "Vulkan", 5, Path(self.here) / "slow.exe")]
        self.speed = lambda flags, context: 40 if self.model.program == fast else 20 if not self.model.program else 3
        now = self.run_it("tune", "short")
        self.assertEqual(now["better"]["program"], str(fast))
        self.assertIn("stopped early", next(t for t in now["trials"] if t["name"] == "Vulkan")["note"])

    def test_a_longer_test_tries_more(self):
        count = lambda length: len(self.run_it("tune", length)["trials"])
        self.assertLess(count("short"), count("medium"))
        self.assertLess(count("medium"), count("long"))
        self.assertTrue(any("C++" in t for t in self.asked))

    def test_a_memory_that_does_not_hold_is_not_offered(self):
        self.trouble = "LONG"
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1)
        self.assertEqual(self.run_it("tune")["better"]["context"], 8192)

    def test_flags_that_another_build_does_not_know(self):
        flags = ("-ngl", "all", "--spec-type", "draft-mtp,ngram-mod", "--spec-draft-n-max", "3")
        with mock.patch.object(workshop, "guessers", lambda p: ("ngram-mod",)):
            self.assertEqual(workshop.fitting(flags, "x"), ("-ngl", "all", "--spec-type", "ngram-mod"))
        with mock.patch.object(workshop, "guessers", lambda p: ()):
            self.assertEqual(workshop.fitting(flags, "x"), ("-ngl", "all"))

    def test_programming_tasks(self):
        right = "```python\nimport sys\nprint(' '.join(sorted(sys.argv[1].split(), key=lambda v: [int(p) for p in v.split('.')])))\n```"
        self.room.models.chat = lambda messages, **options: Reply(right if len(messages) > 2 else "```python\nprint(1)\n```", finish="stop", speed=20)
        with mock.patch.dict(workshop.MIX, {"short": (("python", ("versions", "brackets")),)}):
            rows = self.run_it("code", "short")["rows"]
        self.assertEqual([r["passed_on"] for r in rows], [2, 0], rows)
        self.assertFalse((config.PROJECTS_DIR / "_model-test").exists())

    def test_no_better_settings(self):
        with mock.patch.object(workshop.gguf, "facts", lambda p: {"context": 8192}):
            self.speed = lambda flags, context: 20 if flags == ("-ngl", "all") else 10
            self.assertIsNone(self.run_it("tune")["better"])

    def test_a_computer_that_gets_slower_is_judged_fairly(self):
        self.speed = lambda flags, context: 30 * 0.93 ** len(self.loads) * (1.3 if value(flags, "-ub") == "1024" else 1) * (0.8 if "ngram-mod" in " ".join(flags) else 1) * (0.7 if context > 8192 else 1)
        now = self.run_it("tune")
        self.assertEqual(value(now["better"]["flags"], "-ub"), "1024")
        self.assertNotIn("--spec-type", now["better"]["flags"])
        self.assertAlmostEqual(now["gain"], 1.3, delta=0.2)

    def test_a_slow_start_is_no_win(self):
        self.speed = lambda flags, context: 14 if len(self.loads) < 3 else 20      # another program was busy at first
        with mock.patch.object(workshop.gguf, "facts", lambda p: {"context": 8192}):
            now = self.run_it("tune")
        self.assertIsNone(now["better"], now["trials"])

    def test_one_at_a_time_and_only_files_that_exist(self):
        self.room.working = True
        with self.assertRaisesRegex(CommandError, "busy"):
            self.room.start(self.key)
        self.room.working = False
        with self.assertRaisesRegex(CommandError, "not on this computer"):
            self.room.start(config.HELPER)


if __name__ == "__main__":
    unittest.main()
