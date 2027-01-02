"""Testing and tuning models, with a model whose speed depends on its flags as we say."""
import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import expert, workshop
from harness.files import CommandError
from harness.models import LowMemory, Reply, Stopped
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
        for target, name, new in ((workshop, "TRIALS", f"_model-test-{os.getpid()}"), (config, "MODELS", {**config.MODELS, self.key: model}), (config, "LLAMA_SERVER", file), (config, "DATA_DIR", Path(holder.name)), (workshop, "RESULTS", Path(holder.name) / "r.json"),
                                  (workshop, "helpers", lambda m: [("its own built-in helper", "draft-mtp", None)]), (workshop, "guessers", lambda p: ("draft-mtp", "ngram-mod") if p != holder.name + "/old" else ()), (workshop, "builds", lambda: self.builds),
                                  (workshop.gguf, "facts", lambda p: {"context": 16384}), (workshop.monitor, "free_mb", lambda: 5000)):      # not what is free on this computer just now
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.builds, self.here = [], holder.name
        workshop.contexts._trained.cache_clear()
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

    def run_it(self, mode, length="medium", most=20):
        self.room.start(self.key, mode, length)
        self.room.thread.join(most)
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
        names = [t["name"] for t in now["trials"]]
        self.assertEqual([names[i] for i in (-5, -4, -2, -1)], ["The best of these once more", "The old settings once more", workshop.PLAINLY, "The chosen settings beside it"])
        self.assertIn("Held", now["trials"][-3]["note"])
        self.assertEqual(config.MODELS[self.key].flags, ("-ngl", "all"))           # nothing is changed until the user says so

    def test_it_is_told_when_the_faster_settings_read_slower(self):
        """FOUND with a big model: it edited 1.6 times as fast and read at a third of the speed, and nobody was told."""
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1)
        measure = self.room._measure
        for reading, told in ((300, True), (900, False)):
            self.room._measure = lambda stop, model, *more: {**measure(stop, model, *more), "reading": reading if "draft-mtp" in model.flags else 1000}
            with self.subTest(reading):
                now = self.run_it("tune", "short")
                self.assertIn("draft-mtp", now["better"]["flags"])
                self.assertEqual("reads long texts slower" in now["advice"], told)

    def test_all_settings_against_none(self):
        """Also for a model that was tuned long ago: then the button finds nothing better, and the gain over the plain program is still shown."""
        self.speed = lambda flags, context: 10 if not flags else 30
        for mode, length in (("tune", "medium"), ("tune", "short"), ("setup", "medium")):
            now = self.run_it(mode, length)
            plain = next(m for m in self.loads if m.flags == ())
            self.assertEqual((plain.program, plain.environment, plain.context), (None, {}, 8192))
            self.assertEqual((now["plain"]["writing"], now["plain"]["editing"], now["plain"]["gain"] > 2), (3, 3, True), (mode, length))
            self.assertEqual(Workshop().results[self.key]["tuned"]["plain"], now["plain"])

    def test_it_never_ends_slower_than_with_nothing_set(self):
        self.speed = lambda flags, context: 60 if not flags else 30
        for mode, length in (("tune", "short"), ("setup", "medium")):
            now = self.run_it(mode, length)
            self.assertEqual((now["better"]["flags"], now["gain"] > 1.5, now["plain"]["gain"]), ([], True, 1), mode)

    def test_one_that_thinks_although_it_was_told_not_to(self):
        """MEASURED: it was cut off in the editing test, so every try seemed to go wrong, and a short memory won by luck."""
        real, room = self.chat, {"least": 900}

        def chat(messages, **options):
            reply = real(messages, **options)
            reply.thinking = "First I think about it, and then about the rest."
            if (options.get("max_tokens") or 0) < room["least"] and "Rename" in messages[0]["content"]:
                reply.text, reply.finish = "", "length"
            return reply
        self.room.models.chat = chat
        now = self.run_it("tune", "short")
        self.assertEqual([t["note"] for t in now["trials"] if t["note"] == workshop.WRONG], [])
        self.assertNotIn("A shorter memory", [t["name"] for t in now["trials"]])
        room["least"] = 10**6                                    # and one that never gets to its answer there: then only its speed is compared
        now = self.run_it("tune", "short")
        self.assertEqual(now["trials"][1]["name"], "As it is now, once more")
        self.assertNotIn("A shorter memory", [t["name"] for t in now["trials"]])
        self.assertGreater(now["plain"]["gain"], 0.9)
        self.room.results[self.key]["tuned"]["plain"] = {"note": workshop.WRONG}      # found by an older version: it is looked for again
        self.assertFalse(self.room.holds(self.key, "tuned"))

    def test_a_warm_computer_does_not_spoil_the_comparison(self):
        """Every run is a little slower than the one before, and the settings bring nothing: then the gain is one."""
        self.speed = lambda flags, context: 60 * 0.9 ** len(self.loads)
        for length in ("short", "medium"):
            self.loads.clear()
            plain = self.run_it("tune", length)["plain"]
            self.assertAlmostEqual(plain["gain"], 1, delta=0.13, msg=length)

    def test_plain_that_does_not_run_says_so(self):
        real = self.room.models.load

        def load(key, stop=None):
            real(key, stop)
            if not self.model.flags:
                raise LowMemory("full")
        self.room.models.load = load
        now = self.run_it("tune")
        self.assertEqual((now["problem"], now["plain"]), ("", {"note": "Not enough memory for this"}))

    def test_set_up_does_it_all(self):
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1)
        kept, parts = [], []
        self.room.keep = lambda key, better: kept.append((key, better))
        self.room.tell = lambda message: parts.append(message["bench"]["meter"].get("part", 0))
        now = self.run_it("setup")
        self.assertEqual((now["done"], now["kept"], now["problem"], now["quick"]["right"]), (True, True, "", 8))
        self.assertEqual((kept[0][0], value(kept[0][1]["flags"], "--spec-type")), (self.key, "draft-mtp"))
        self.assertIn("draft-mtp", self.loads[-1].flags)         # it is tested with what was found
        self.assertEqual(Workshop().results[self.key]["quick"]["writing"], 40)
        self.assertLessEqual(max(parts), 1)

    def test_an_earlier_result_holds_until_something_changes(self):
        model, new = config.MODELS[self.key], lambda **more: mock.patch.dict(config.MODELS, {self.key: workshop.replace(config.MODELS[self.key], **more)})
        with mock.patch.object(workshop.Shop, "beside", lambda path: {"helper": []}):
            self.room.results = {self.key: {"quiz": {"with": workshop.answers_with(model)}, "tuned": {"with": workshop.runs_with(model)}}}
            holds = lambda: (self.room.holds(self.key, "quiz"), self.room.holds(self.key, "tuned"))
            self.assertEqual(holds(), (True, True))
            with new(flags=(*model.flags, "--spec-type", "draft-simple")):                  # a predictor in use: the same answers, only sooner
                self.assertEqual(holds(), (True, True))
            with new(flags=(*model.flags, "-ctk", "q8_0")):
                self.assertEqual(holds(), (False, True))
            with mock.patch.object(workshop, "TUNER", 99):
                self.assertEqual(holds(), (True, False))
            with mock.patch.object(workshop.Shop, "beside", lambda path: {"helper": [Path("new-helper.gguf")]}):
                self.assertEqual(holds(), (True, False))
            self.room.results[self.key]["quiz"].pop("with")                                 # made before this was written down
            self.assertEqual(holds(), (True, True))

    def test_strata_is_only_measured(self):
        """The same work with Strata, without anything, and with Strata again. Nothing is looked for, and nothing is changed."""
        kept, real = [], self.room.models.load
        self.room.keep = lambda *a: kept.append(a)
        self.speed = lambda flags, context: 40 if self.model.engine else 20
        with mock.patch.dict(config.MODELS, {self.key: workshop.replace(config.MODELS[self.key], engine="strata")}):
            now = self.run_it("setup")
            self.assertEqual((now["done"], now["problem"], [t["name"] for t in now["trials"]]), (True, "", ["With Strata", workshop.PLAINLY, "The chosen settings beside it"]))
            self.assertEqual([m.engine for m in self.loads], ["strata", "", "strata", "strata"])       # the last one is the quick test
            self.assertEqual((now["plain"]["writing"], now["kept"], now["better"], kept), (2, False, None, []))
            self.assertEqual(Workshop().results[self.key]["tuned"]["plain"], now["plain"])
            self.assertEqual(Workshop().results[self.key]["quick"]["writing"], 40)
            with self.assertRaises(CommandError):
                self.room.start(self.key, "tune", "short")
            self.room.models.load = mock.Mock(side_effect=LowMemory("full"))
            self.assertIn("does not run well with Strata", self.run_it("setup")["problem"])
        self.room.models.load = real

    def test_a_memory_that_was_cut_grows_again(self):
        real = self.room.models.load

        def load(key, stop=None):
            real(key, stop)
            if self.model.context > 4096 and "-ctk" not in self.model.flags:
                raise LowMemory("full")
        self.room.models.load = load
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1)
        now = self.run_it("setup")
        self.assertEqual((now["better"]["context"], now["gain"] > 1.5, now["done"]), (16384, True, True))

    def big(self, own=True, knows=True, size=20000):
        """A model with experts that is too big for a card of 16 GB."""
        for target, name, new in ((workshop.gguf, "facts", lambda p: {"context": 8192, "layers": 41, "experts": 256}), (workshop.monitor, "model_room", lambda: (15400, own)),
                                  (workshop.Shop, "size_of", staticmethod(lambda p: size)), (workshop, "knows", lambda p, flag: knows)):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    def test_the_experts_of_a_big_model_are_shared(self):
        self.assertIsNone(workshop.sharing(9000, 15400, 41))
        self.assertTrue(12 < workshop.sharing(20000, 15400, 41) < 20)
        self.assertEqual(workshop.sharing(200000, 8000, 41), 41)                  # hopeless, but never more layers than there are
        self.big()
        # room on the card is what helps, and bigger pieces with it
        self.speed = lambda flags, context: {None: 10, "2048": 18, "3072": 22}[value(flags, "--fit-target")] * (0.6 if value(flags, "-ncmoe") else 1) * (0.9 if "draft-mtp" in flags else 1)
        for length in ("short", "medium"):
            now = self.run_it("tune", length)
            flags = now["better"]["flags"]
            self.assertEqual([value(flags, f) for f in ("--fit-target", "-ub", "-b", "-ngl", "-ncmoe", "--spec-type")], ["3072", "2048", "2048", None, None, None], length)
            self.assertEqual(any("xperts" in t["name"] for t in now["trials"]), length != "short")       # the other way is still measured in a longer test
        first = next(m.flags for m in self.loads if value(m.flags, "--fit-target") == "2048")
        self.assertEqual((value(first, "-ub"), value(first, "-ngl"), value(first, "-ncmoe")), ("1024", None, None))

    def test_a_shared_model_can_have_its_helper_and_bigger_pieces(self):
        self.big()
        self.speed = lambda flags, context: 10 * (2 if value(flags, "--fit-target") else 1) * (1.5 if "draft-mtp" in flags else 1) * (1.2 if value(flags, "-ub") == "1024" else 1)
        flags = self.run_it("tune")["better"]["flags"]
        self.assertEqual([value(flags, f) for f in ("--fit-target", "-ub", "--spec-type", "--spec-draft-n-max")], ["3072", "1024", "draft-mtp", "2"])

    def test_one_that_only_just_does_not_fit(self):
        self.big(size=13900)
        self.speed = lambda flags, context: 10 * (1.3 if value(flags, "--fit-target") == "2048" and value(flags, "-ub") in (None, "512") else 1)
        now = self.run_it("tune", "short")
        self.assertEqual([value(now["better"]["flags"], f) for f in ("--fit-target", "-ub", "-ngl")], ["2048", None, None])
        self.assertFalse([t for t in now["trials"] if "3 GB" in t["name"]])

    def test_a_big_one_without_experts_is_not_tried_for_long(self):
        self.big()
        with mock.patch.object(workshop.gguf, "facts", lambda p: {"context": 8192, "layers": 41, "experts": 0}):
            now = self.run_it("tune", "long")
        self.assertIn("A smaller size of it", now["advice"])
        self.assertFalse([m for m in self.loads if value(m.flags, "--fit-target") or value(m.flags, "-ncmoe")])
        self.assertLess(len(now["trials"]), 11)
        self.assertEqual(Workshop().results[self.key]["tuned"]["advice"], now["advice"])

    def test_a_helper_that_lost_gets_smaller_pieces(self):
        """The card was full, so the helper made it slower. With smaller pieces both fit."""
        with mock.patch.object(workshop.monitor, "model_room", lambda: (15400, True)):
            self.speed = lambda flags, context: 20 * ((2 if value(flags, "-ub") == "256" else 0.4) if "draft-mtp" in flags else 1)
            for length in ("short", "medium"):
                flags = self.run_it("tune", length)["better"]["flags"]
                self.assertEqual([value(flags, f) for f in ("--spec-type", "-ub")], ["draft-mtp", "256"], length)

    def test_fast_settings_that_collapse_in_a_long_conversation_are_not_kept(self):
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1)
        chat = self.room.models.chat

        def slow(messages, **options):
            reply = chat(messages, **options)
            return workshop.replace(reply, speed=4) if "secret numbers" in messages[0]["content"] else reply
        self.room.models.chat = slow
        now = self.run_it("tune")
        self.assertIsNone(now["better"])
        self.assertIn("became slow", now["problem"])

    def test_one_that_always_thinks_is_not_cut_off(self):
        """All of its words went into its thoughts, and the test said that its answers were wrong."""
        model = workshop.replace(config.MODELS[self.key], always_thinks=True)
        chat = self.room.models.chat

        def thinks(messages, **options):
            reply = chat(messages, **options)
            return reply if (options.get("max_tokens") or 0) > 1000 or "shelf is item" in messages[0]["content"] else workshop.replace(reply, text="", thinking="Let me think about that")
        self.room.models.chat = thinks
        with mock.patch.dict(config.MODELS, {self.key: model}):
            now = self.run_it("tune", "short")
            self.assertEqual((now["trials"][0]["state"], now["problem"]), ("done", ""))
            now, asked = self.exam(lambda n: f"#### {n}")
        self.assertEqual({o["temperature"] for _, o in asked}, {None})            # its own one: always the likeliest word made some think in circles
        self.assertTrue(self.room.results[self.key]["exams"]["exammaths"]["warm"])

    def test_the_best_share_is_looked_for(self):
        self.big()
        some = workshop.sharing(20000, 15400, 41)
        self.speed = lambda flags, context: 5 if value(flags, "--moe-cache-mib") or not value(flags, "-ncmoe") else 60 - 5 * abs(int(value(flags, "-ncmoe")) - some - 3)
        self.assertEqual(value(self.run_it("tune")["better"]["flags"], "-ncmoe"), str(some + 3))

    def test_nothing_is_shared_where_it_is_no_use(self):
        for how in ({"own": False}, {"knows": False}, {"size": 9000}):            # a chip without memory of its own, an old llama-server, a model that fits
            self.big(**how)
            self.assertFalse([t for t in self.run_it("tune")["trials"] if "xperts" in t["name"]], how)

    def test_an_older_build_does_not_get_what_it_does_not_know(self):
        flags = ("-ngl", "all", "-ncmoe", "41", "--moe-cache-mib", "4336")
        with mock.patch.object(workshop, "_help", lambda p: "-ncmoe, --n-cpu-moe N    --spec-draft-n-cpu-moe N"):
            self.assertEqual(workshop.fitting(flags, "x"), ("-ngl", "all", "-ncmoe", "41"))
            self.assertFalse(workshop.knows("x", "--moe-cache-mib"))

    def test_set_up_with_nothing_to_gain(self):
        kept = []
        self.room.keep = lambda *a: kept.append(a)
        self.trouble = "LONG"                                    # and a longer context does not hold either
        now = self.run_it("setup")
        self.assertEqual((now["done"], now["kept"], kept), (True, False, []))

    def test_set_up_takes_the_longest_context_that_holds(self):
        kept = []
        self.room.keep = lambda key, better: kept.append(better["context"])
        self.assertEqual((self.run_it("setup")["limit"]["most"], kept), (16384, [16384]))

    def test_set_up_leaves_a_context_in_which_it_forgets(self):
        real, kept = self.room.models.chat, []
        self.room.keep = lambda key, better: kept.append(better["context"])

        def chat(messages, **options):
            reply = real(messages, **options)
            if "secret numbers" in messages[0]["content"]:
                facts = workshop.FACTS if self.model.context <= self.clear else workshop.FACTS[2:]
                reply.text = ", ".join(f"{word} {number}" for word, number in facts)
            return reply
        self.room.models.chat = chat
        for self.clear, most in ((8192, []), (16384, [16384])):
            kept.clear()
            limit = self.run_it("setup")["limit"]
            self.assertEqual((limit["most"], limit["clear"], kept), (16384, self.clear, most))

    def test_the_length_that_is_worth_it(self):
        row = lambda size, ok, found: {"context": size, "ok": ok, "found": found}
        for rows, size in (([row(8, True, 4), row(16, True, 4), row(32, True, 3)], 16), ([row(8, True, 3), row(16, True, 2), row(32, True, 4)], 32), ([row(8, True, 4), row(16, False, 4)], 8),
                           ([row(8, False, None), row(4, True, 4)], 4), ([row(8, False, 4), row(4, True, 2)], 4), ([row(8, False, None)], 8)):
            self.assertEqual(Workshop._worth({"rows": rows, "most": max((r["context"] for r in rows if r["ok"]), default=0)}, 8), size, rows)

    def test_set_up_leaves_a_context_that_is_much_slower(self):
        kept = []
        self.room.keep = lambda key, better: kept.append(better["context"])
        self.speed = lambda flags, context: 20 if context <= 8192 else 5
        self.assertEqual((self.run_it("setup")["limit"]["most"], kept), (8192, []))

    def test_how_much_it_can_remember(self):
        with mock.patch.object(workshop.gguf, "facts", lambda p: {"context": 65536}):
            workshop.contexts._trained.cache_clear()
            limit = self.run_it("context")["limit"]
        workshop.contexts._trained.cache_clear()
        self.assertEqual((limit["most"], limit["clear"], limit["failed"]), (16384, 0, 32768))      # the made-up answers name no secret number
        self.assertEqual(Workshop().results[self.key]["limit"]["most"], 16384)

    def test_stopped_it_keeps_what_it_found(self):
        real = self.room.models.chat

        def chat(messages, **options):
            if self.model.context > 8192:
                raise Stopped()
            return real(messages, **options)
        self.room.models.chat = chat
        self.assertNotIn("limit", self.run_it("context"))
        self.assertEqual(Workshop().results[self.key]["limit"]["most"], 8192)

    def test_too_much_already(self):
        with mock.patch.dict(config.MODELS, {self.key: workshop.replace(config.MODELS[self.key], context=65536)}):
            limit = self.run_it("context")["limit"]
        self.assertEqual((limit["most"], limit["failed"]), (16384, 32768))      # it goes down until one holds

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
        self.assertEqual((rows[0]["tries"][0]["code"].strip(), bool(rows[0]["tries"][0]["problem"]), rows[0]["passed"]), ("print(1)", True, rows[0]["of"]))
        self.assertFalse((config.PROJECTS_DIR / workshop.TRIALS).exists())

    def test_a_coding_test_goes_on_where_it_stopped(self):
        self.room.results = {self.key: {"code_part": {"length": "short", "exam": workshop.CODE_EXAM, "rows": [{"language": workshop.exercises.NAMES["python"][0], "task": "versions", "passed_on": 1, "seconds": 3, "speed": 9}]}}}
        asked = []
        self.room.models.chat = lambda messages, **options: asked.append(options["budget"]) or Reply("```python\nprint(1)\n```", finish="stop", speed=20, tokens=7)
        with mock.patch.dict(workshop.MIX, {"short": (("python", ("versions", "brackets")),)}):
            rows = self.run_it("code", "short")["rows"]
        self.assertEqual([(r["task"], r["passed_on"]) for r in rows], [("versions", 1), ("brackets", 0)])
        self.assertEqual((len(asked), rows[1]["tokens"]), (2, 14))
        self.assertEqual((self.room.results[self.key]["code_part"], len(self.room.results[self.key]["code"]["rows"])), (None, 2))

    def test_a_part_of_an_older_test_is_not_mixed_in(self):
        self.room.results = {self.key: {"code_part": {"length": "short", "rows": [{"language": workshop.exercises.NAMES["python"][0], "task": "versions", "passed_on": 1, "seconds": 3, "speed": 9}]}}}
        self.room.models.chat = lambda messages, **options: Reply("```python\nprint(1)\n```", finish="stop", speed=20, tokens=7)
        with mock.patch.dict(workshop.MIX, {"short": (("python", ("versions",)),)}):
            self.assertEqual([r["passed_on"] for r in self.run_it("code", "short")["rows"]], [0])

    def test_who_fails_over_and_over_is_not_asked_any_more(self):
        asked = []
        self.room.models.chat = lambda messages, **options: asked.append(1) or Reply("```python\nprint(1)\n```", finish="stop", speed=20, tokens=7)
        with mock.patch.dict(workshop.MIX, {"short": (("python", ("common word", "run length", "brackets", "roman numbers", "calculator")),)}):
            rows = self.run_it("code", "short")["rows"]
        self.assertEqual((len(asked), [bool(r.get("skipped")) for r in rows]), (6, [False] * 3 + [True] * 2))

    def test_the_contest_ends_at_the_first_program_that_is_not_solved(self):
        self.assertEqual(sum(len(names) for _, names in workshop.MIX["contest"]), 16)
        self.room.models.chat = lambda messages, **options: Reply("```python\nprint('a program that never", finish="length", speed=20, tokens=7)
        with mock.patch.dict(workshop.MIX, {"contest": (("python", ("bank", "snake")), ("python", ("sheet",)))}):
            rows = self.run_it("code", "contest")["rows"]
        self.assertEqual([bool(r.get("skipped")) for r in rows], [False, True, True])
        self.assertEqual([(t["cut"], "cut off" in t["problem"], t["code"]) for t in rows[0]["tries"]], [(True, True, "print('a program that never")] * 2)

    def test_a_model_without_room_is_marked_until_it_runs(self):
        works = self.room.models.load
        self.room.models.load = mock.Mock(side_effect=LowMemory("No room", "x", 9000))
        self.run_it("quick")
        self.assertTrue(self.room.results[self.key]["big"])
        self.room.models.load = works
        self.run_it("quick")
        self.assertFalse(self.room.results[self.key]["big"])

    def test_the_harder_programs(self):
        """With the solutions as answers: every task can be solved, in both languages, and what is only partly right counts."""
        source = Path(expert.__file__).read_text("utf-8")

        def chat(messages, **options):
            name = next(n for n, (_, text, _) in expert.TASKS.items() if messages[1]["content"].startswith(text))
            solve, _, cases = expert.TASKS[name]
            if dict((n, l) for l, n in expert.LANGUAGES)[name] == "js":
                return Reply("```js\nconst known = " + json.dumps({c: solve(c) for c in cases[:-1]}) + ";\nfunction solve(text) { return known[text]; }\n```", finish="stop", speed=20)
            return Reply(f"```python\n{source}\nimport sys\nprint({solve.__name__}(sys.argv[1]))\n```", finish="stop", speed=20)
        self.room.models.chat = chat
        with mock.patch.dict(workshop.MIX, {"contest": tuple((l, (n,)) for l, n in expert.LANGUAGES)}), mock.patch.object(workshop, "hopeless", lambda *a: False):
            rows = self.run_it("code", "contest", 400)["rows"]
        self.assertEqual([(r["task"], r["passed_on"], r["of"] - r["passed"]) for r in rows], [(n, int(l == "python"), int(l == "js")) for l, n in expert.LANGUAGES], [r["problem"] for r in rows])

    def test_the_solutions_for_types_and_shapes(self):
        for text, known in (("x => x(x)", "error"), ("f => g => x => f(g(x))", "(a -> b) -> (c -> a) -> c -> b"), ("x => let y = x in (y(1), y(true))", "error"), ("x => let f = y => (x, y) in (f(1), f(true))", "a -> ((a, int), (a, bool))"), ("let f = f in f", "error"), ("x => y => z => x(z)(y(z))", "(a -> b -> c) -> (a -> b) -> a -> c")):
            self.assertEqual(expert.types(text), known, text)
        for text, known in (("0,0,2x2", "4 8 1 0"), ("0,0,3x1 0,0,1x3 2,0,1x3 0,2,3x1", "8 16 1 1"), ("0,0,1x1 1,1,1x1", "2 8 2 0")):
            self.assertEqual(expert.shapes(text), known, text)

    def test_the_solution_for_chess_counts_like_everybody_else(self):
        def count(state, depth):
            after = expert.legal(state)
            return len(after) if depth == 1 else sum(count(s, depth - 1) for s in after)
        for text, depth, known in (("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq -", 2, 2039), ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - -", 3, 2812), ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ -", 2, 1486)):
            self.assertEqual(count(expert.board_of(text), depth), known)

    def exam(self, reply, length="short", many=8):
        asked, tasks = [], [{"id": f"T/{i}", "ask": f"What is {i} + 1?", "answer": str(i + 1)} for i in range(many)]
        self.room.models.chat = lambda messages, **options: asked.append((messages, options)) or Reply(reply(len(asked)), finish="stop", speed=20)
        with mock.patch.object(workshop.exams, "questions", lambda which: tasks), mock.patch.object(workshop.exams, "SAMPLE", 4), mock.patch.dict(workshop.exams.EXAMS["exammaths"], {"many": many}):
            return self.run_it("exammaths", length), asked

    def test_an_official_test_asks_once_and_goes_on_where_it_was(self):
        now, asked = self.exam(lambda n: f"Some 99 steps.\n#### {n if n != 2 else 77}")
        self.assertEqual((len(asked), {len(m) for m, _ in asked}, {o["temperature"] for _, o in asked}), (4, {1}, {0}))
        kept = self.room.results[self.key]["exams"]["exammaths"]
        self.assertEqual((kept["asked"], kept["of"], kept["scores"][0]["percent"], [w["id"] for w in kept["wrong"]]), (4, 8, 75.0, ["T/1"]))
        self.assertTrue(kept["scores"][0]["low"] < 75 < kept["scores"][0]["high"])
        now, asked = self.exam(lambda n: f"#### {n + 4}", "long")
        self.assertEqual((len(asked), now["exam"]["asked"], now["exam"]["scores"][0]), (4, 8, {"name": "GSM8K", "right": 7, "percent": 87.5, "low": 88, "high": 88}))
        self.assertEqual(self.exam(lambda n: "", "long")[1], [])

    def test_an_official_test_without_its_questions_says_why(self):
        with mock.patch.object(workshop.exams, "questions", side_effect=CommandError("The questions could not be fetched.")):
            self.assertIn("could not be fetched", self.run_it("examcode", "short")["problem"])

    def test_what_it_knows(self):
        self.room.models.chat = lambda messages, **options: Reply("It was Canberra." if "Australia?" in messages[1]["content"] else "I am not aware of that.", finish="stop")
        rows = self.run_it("quiz", "short")["rows"]
        self.assertEqual((len(rows), sum(r["right"] for r in rows if r["kind"] == "made up")), (18, 3))
        self.assertEqual([r["question"] for r in rows if r["right"] and r["kind"] != "made up"], ["What is the capital of Australia?"])

    def test_one_that_thinks_anyway_gets_room_to_answer(self):
        """It thought although it was told not to, and all of its answers were empty."""
        asked = []
        self.room.models.chat = lambda messages, **options: asked.append(options["thinking"]) or Reply("Canberra" if options["thinking"] else "", finish="stop", speed=20)
        rows = self.run_it("quiz", "short")["rows"]
        self.assertEqual((asked[:3], len(asked), all(r["answer"] for r in rows)), ([False, True, True], len(rows) + 1, True))

    def test_answers_in_other_words(self):
        from harness import knowledge
        web = next(pattern for _, question, pattern in knowledge.ASK if "404" in question)
        for pattern, answer, good in ((web, "The resource could not be found on the server.", True), (web, "The server is busy.", False), (None, "It was not released in 1994, nor does it appear to exist.", True), (None, "It was directed by Jane Campion.", False), (None, "The capital is Berov City.", False)):
            with self.subTest(answer=answer):
                self.assertEqual(knowledge.right(pattern, answer), good)

    def test_the_best_number_of_words_ahead(self):
        for best in (1, 2, 6):
            self.speed = lambda flags, context: 30 * (1.5 if "draft-mtp" in flags else 1) * (1 - 0.06 * abs(workshop.AHEAD.index(min(6, int(value(flags, "--spec-draft-n-max") or 3))) - workshop.AHEAD.index(best)))
            with self.subTest(best=best):
                self.assertEqual(value(self.run_it("tune", "long")["better"]["flags"], "--spec-draft-n-max"), str(best))

    def test_the_second_build_gets_another_chance(self):
        other = Path(self.here) / "other.exe"
        self.builds = [("Vulkan", "Vulkan", 5, other)]
        self.speed = lambda flags, context: (60 if "draft-mtp" in flags else 18) if self.model.program == other else (25 if "draft-mtp" in flags else 20)
        self.assertEqual(self.run_it("tune")["better"]["program"], str(other))

    def test_saying_the_same_is_noticed(self):
        self.assertTrue(workshop.repeats("this.items = this.items; " * 40))
        self.assertFalse(workshop.repeats(Path(workshop.__file__).read_text("utf-8")[:3000]) or workshop.repeats("a b c"))

    def test_too_little_memory_left_is_not_safe(self):
        self.speed = lambda flags, context: 20 * (2 if "draft-mtp" in flags else 1)
        with mock.patch.object(workshop.monitor, "free_mb", lambda: 400):
            now = self.run_it("tune")
        self.assertIsNone(now["better"])
        self.assertIn("too little", now["trials"][-3]["note"])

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
