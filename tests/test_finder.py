"""Finding the best model for this computer: the order of the steps, giving way, going on after a restart, and the choice."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import monitor
from harness.files import CommandError
from harness import finder as finder_module
from harness.finder import MOST, Finder, choose, graded, family, sense, silent
from harness.workshop import CODE_EXAM, EXAM

PICK = {"name": "Big One", "kind": "all", "repo": "maker/big-one", "files": ["big.gguf"], "bytes": 5 * 2**30, "about": "Good", "have": False, "fits_here": "good"}


class Shop:
    def __init__(self):
        self.load, self.unfinished, self.waiting, self.asked = {"state": "idle"}, [], [], []
        self.pick = dict(PICK)

    def starters(self, roomy=False):
        return {"picks": [self.pick], "chip": "Chip", "free": 10**12, "program": True}

    def download(self, repo, files, setup="", beside=""):
        self.asked.append((repo, files, beside) if beside else (repo, files))
        self.load = {"state": "running", "repo": repo}

    def carry_on(self, which):
        self.unfinished = []
        self.load = {"state": "running", "repo": which}

    def cancel(self):
        self.load = {"state": "stopped"}
        self.unfinished = [{"repo": PICK["repo"], "files": PICK["files"], "halted": True}]

    _id = staticmethod(lambda item: item["repo"])
    size_of = card_size = staticmethod(lambda path: 3000)
    lying, helped, offers = (), {"a", "b"}, {}

    def predictor(self, path):
        return "beside" if path.stem in self.helped else ""

    def find_predictor(self, key):
        if self.offers.get(key) == "lost":
            raise CommandError("No connection")
        return {"repo": "maker/" + key, "files": ["mtp-" + key]} if key in self.offers else {"why": "None"}

    others = ()

    def loose(self, rows):
        return [{"path": n, "name": n} for n in self.lying]

    def elsewhere(self, rows):
        return self.others


class Bench:
    """Every test takes until we say so. The answers are written down as the real one does."""
    def __init__(self):
        self.results, self.now, self.ran = {}, {}, []
        self.working = self.pushed = self.gives_way = False
        self.how, self.bad, self.hold = "", set(), None
        self.stays, self.stale, self.stayed, self.freed = False, set(), [], 0

    def holds(self, key, what):
        return (key, what) not in self.stale

    def let_go(self):
        self.freed += 1

    def start(self, key, mode, length):
        self.ran.append((key, mode))
        self.stayed.append(self.stays)
        self.working, self.pushed, self.how = True, False, ""
        if self.hold is None:
            self.finish(key, mode)

    def finish(self, key, mode):
        if (key, mode) in self.bad:
            self.how, self.now = "failed", {"problem": "It broke"}
        else:
            self.how = "ready"
            self.results.setdefault(key, {}).update({"quick": {"quick": {"right": 8, "of": 8, "writing": 20}}, "setup": {"tuned": {"better": {"x": 1}, "gain": 2.5, "plain": {"gain": 3.1}}}, "quiz": {"quiz": {"exam": EXAM, "length": "medium", "rows": [{"right": True}]}},
                                                     "code": {"code": {"exam": CODE_EXAM, "length": "contest", "rows": [{"passed_on": 1, "seconds": 9}] * 8}}}[mode])
        self.working = False

    def step_aside(self):
        self.pushed, self.how, self.working = True, "stopped", False


class Engines:
    def __init__(self, gone=False):
        self.gone, self.has, self.asked, self.tidied = gone, False, [], 0
        self.doing, self.problem, self.lost = None, "", False

    def missing(self):
        return self.gone

    def offer(self):
        return {"kind": "sycl", "name": "SYCL", "megabytes": 200, "here": self.has}

    def install(self, kind):
        self.asked.append(kind)
        self.doing, self.problem, self.lost = {"kind": kind, "doing": "Downloading", "part": 0, "left": 9}, "", False

    def arrive(self):
        self.doing, self.gone, self.has = None, False, True

    def stop(self):
        self.doing = None

    def tidy(self):
        self.tidied += 1
        return ["sycl"]


class Ready(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.file, self.shop, self.bench, self.occupied, self.said = Path(holder.name) / "f.json", Shop(), Bench(), False, []
        self.models, self.idle, self.power = {}, 10**6, True
        for patch in (mock.patch.object(Finder, "_models", lambda _: self.models), mock.patch.object(monitor, "away", lambda s: self.idle >= s), mock.patch.object(monitor, "reading", lambda: {"plugged_in": self.power}),
                      mock.patch.object(monitor, "model_room", lambda: (12000, True))):
            patch.start()
            self.addCleanup(patch.stop)
        self.finder = self.fresh()

    def fresh(self):
        return Finder(self.shop, self.bench, self.said.append, lambda: self.occupied, self.file)

    def run_all(self, most=40):
        while self.finder.turn() and most:
            most -= 1

    def arrive(self):
        self.models["big-one"] = ("Big One", Path("big-one/big.gguf"))
        self.shop.load = {"state": "done", "repo": PICK["repo"]}


class FinderTests(Ready):
    def test_from_nothing_to_the_best(self):
        self.finder.start("all")
        self.assertEqual(self.shop.asked, [("maker/big-one", ["big.gguf"])])
        self.run_all()
        self.assertEqual((self.bench.ran, self.finder.view()["step"]), ([], "get"))
        self.arrive()
        self.idle = 0                                            # somebody sits there and waits
        self.run_all()
        view = self.finder.view()
        self.assertEqual((self.bench.ran, view["ready"], view["waits"]), ([("big-one", "quick")], True, "away"))
        self.idle, self.power = 500, False
        self.run_all()
        self.assertEqual(self.finder.view()["waits"], "power")
        self.power = True
        self.run_all()
        view = self.finder.view()
        self.assertEqual((self.bench.ran[1:], view["state"], view["part"]), ([("big-one", "setup")], "done", 1))      # nothing to compare with
        self.assertEqual((view["chosen"], view["found"]["big-one"]["gain"]), ({"chat": "big-one", "code": "big-one", "quick": "big-one"}, 2.5))

    def test_several_are_compared_and_nothing_is_measured_twice(self):
        self.models.update(a=("A", Path("a/a.gguf")), b=("B", Path("b/b.gguf")))
        self.bench.results["a"] = {"quick": {"right": 8, "of": 8, "writing": 30}, "tuned": {"better": None, "plain": {"gain": 1.5}}}
        self.finder.start("all", get=False)
        self.run_all()
        self.assertEqual(self.shop.asked, [])
        self.assertEqual(self.bench.ran, [("b", "quick"), ("a", "quiz"), ("a", "code"), ("b", "setup"), ("b", "quiz"), ("b", "code")])
        self.assertEqual(self.bench.stayed, [False, True, False, True, True, False])      # it stays open from one test to the next, and not after the last
        self.assertTrue(self.bench.freed)
        self.assertEqual((self.finder.view()["state"], self.finder.view()["found"]["a"]["programs"]), ("done", 8))

    def test_only_what_changed_is_tested_again(self):
        self.models.update({k: (k.upper(), Path(f"{k}/{k}.gguf")) for k in "ab"})
        for key in "ab":
            for mode in ("quick", "setup", "quiz", "code"):
                self.bench.finish(key, mode)
        self.bench.stale = {("a", "tuned"), ("b", "quiz")}                                  # a has a new helper, b other settings that change its answers
        self.finder.start("all", get=False, keys=["a", "b"])
        for _ in range(20):
            self.bench.stale -= {(k, {"setup": "tuned"}.get(m, m)) for k, m in self.bench.ran}
            self.finder.turn()
        self.assertEqual(self.bench.ran, [("a", "setup"), ("b", "quiz")])
        self.assertEqual([m["before"] for m in self.finder.view()["models"]], [["check", "know", "code"], ["check", "tune", "code"]])

    def test_the_time_that_is_left(self):
        self.models.update({k: (k.upper(), Path(f"{k}/{k}.gguf")) for k in "abc"})
        self.finder.start("all", get=False, keys=list("abc"))
        self.assertEqual((self.finder.left(), self.finder.view()["sure"]), (3 * 19 * 60, False))      # nothing is known yet
        for item in self.finder.saved["models"]:
            item["done"].append("check")
        self.finder.saved["models"][0]["done"] += ["tune"]
        self.finder.saved["took"] = {"check": [60, 60, 60], "tune": [1200]}
        pace = 1380 / (3 * 60 + 8 * 60)
        self.assertAlmostEqual(self.finder.left(), 2 * 1200 + 3 * (2 + 8) * 60 * pace, delta=2)
        before = self.finder.left()
        self.finder.doing, self.finder.since, self.bench.meter = (self.finder.saved["models"][1]["key"], "tune"), time.monotonic() - 600, {"part": 0.5}
        self.assertAlmostEqual(self.finder.left(), before - 600, delta=2)
        self.finder.saved["models"][2]["failed"] = "no"
        self.assertLess(self.finder.left(), before - 600 - 1200)
        self.bench.results = {k: {"tuned": {"plain": {}}} for k in "abc"}                  # known from before: that takes no time
        self.finder.doing = None
        self.assertLess(self.finder.left(), 2 * 10 * 60 * pace + 5)

    def test_the_computer_stays_awake_as_long_as_it_works(self):
        """And not one rest longer. Not on its battery, and not while it waits for a connection."""
        self.models.update(a=("A", Path("a/a.gguf")))
        said, seen = [], []
        self.bench.start = lambda *a, real=self.bench.start: (seen.append(list(said)), real(*a))
        self.finder.start("all", get=False)
        with mock.patch.object(monitor, "stay_awake", said.append):
            self.finder.watch()
            self.addCleanup(self.finder.close)
            end = time.monotonic() + 10
            while (self.finder.saved["state"] != "done" or said != [True, False]) and time.monotonic() < end:
                time.sleep(0.02)
        self.assertEqual((self.finder.saved["state"], said, seen[0]), ("done", [True, False], [True]))
        self.finder.saved["state"] = "on"
        self.assertTrue(self.finder._wants_awake())
        self.finder.waits = "online"
        self.assertFalse(self.finder._wants_awake())
        self.finder.waits, self.power = "", False
        self.assertFalse(self.finder._wants_awake())

    def test_the_answers_go_along_when_the_user_wants_it(self):
        self.models.update(a=("A", Path("a/a.gguf")), b=("B", Path("b/b.gguf")))
        for wanted in (False, True):
            sent, self.bench.results = [], {}
            self.finder = self.fresh()
            self.finder.saved, self.finder.send = {"state": "off"}, lambda: sent.append(1)
            self.finder.start("all", get=False, send=wanted)
            self.run_all()
            self.assertEqual(bool(sent), wanted)

    def test_a_helper_is_fetched_for_those_that_have_none(self):
        for key in "abcd":
            self.models[key] = (key.upper(), Path(f"{key}/{key}.gguf"))
            self.bench.results[key] = {"quick": {"right": 8, "of": 8, "writing": 30}, "tuned": {"better": None, "plain": {"gain": 1.5}}}
        self.shop.helped, self.shop.offers = {"a"}, {"b": "yes", "c": "lost"}
        self.finder.start("all", get=False, keys=list("abcd"), helpers=True)
        self.assertEqual([["guess" in [s["id"] for s in m["steps"]]] for m in self.finder.view()["models"]], [[True]] * 4)      # also the one that has a helper: then it is ticked off at once
        self.run_all()
        self.assertEqual((self.shop.asked, self.bench.ran), ([("maker/b", ["mtp-b"], "b")], []))
        self.assertEqual(self.finder.saved["state"], "on")
        self.finder = self.fresh()                               # closed and opened again meanwhile
        self.shop.helped, self.shop.load = {"a", "b"}, {"state": "done", "repo": "maker/b"}
        self.run_all()
        self.assertEqual([m for m in self.bench.ran if m[1] == "setup"], [("b", "setup")], "only what has a new helper is tuned again")
        self.assertEqual(self.finder.view()["state"], "done")

    def test_a_full_disk_does_not_quietly_mean_a_weaker_model(self):
        good = {**PICK, "name": "The better one", "files": ["better.gguf"], "bytes": PICK["bytes"] * 3}
        self.shop.starters = lambda roomy=False: {"picks": [good if roomy else PICK], "chip": "", "free": 10**9, "program": True}
        better = self.finder.offer()["better"]
        self.assertEqual((better["name"], better["bytes"]), ("The better one", good["bytes"]))
        self.assertGreater(better["wants"], good["bytes"] - 10**9)
        self.shop.starters = lambda roomy=False: {"picks": [PICK], "chip": "", "free": 10**12, "program": True}
        self.assertIsNone(self.finder.offer()["better"])

    def test_the_build_for_the_card_comes_before_the_tuning(self):
        self.finder.engines = store = Engines()
        self.models.update(a=("A", Path("a/a.gguf")))
        self.bench.results["a"] = {"quick": {"right": 8}, "tuned": {"better": None, "plain": {"gain": 1.5}}}
        self.assertEqual(self.finder.offer()["engine"]["kind"], "sycl")
        self.finder.start("all", get=False, build=True)
        self.run_all()
        self.assertEqual((store.asked, self.bench.ran, self.finder.view()["engine"]["kind"]), (["sycl"], [], "sycl"))
        store.doing, store.problem, store.lost = None, "The connection broke off.", True
        self.run_all()
        self.assertEqual((store.asked, self.finder.view()["waits"]), (["sycl"], "online"))      # not again at once
        self.finder.asked -= 60
        self.run_all()
        self.assertEqual(store.asked, ["sycl"] * 2)
        store.arrive()
        self.run_all()
        self.assertEqual(self.bench.ran, [("a", "setup")])       # tuned before, but without this build
        self.assertEqual((self.finder.view()["state"], self.finder.view()["build"], store.tidied), ("done", "slower", 1))

    def test_without_the_build_the_rest_goes_on(self):
        self.finder.engines = store = Engines()
        self.models.update(a=("A", Path("a/a.gguf")))
        self.finder.start("all", get=False, build=True)
        self.run_all()
        store.doing, store.problem = None, "It does not work with this graphics card."
        self.run_all()
        view = self.finder.view()
        self.assertEqual((view["state"], view["build"], view["build_problem"], store.tidied), ("done", "no", store.problem, 0))
        self.finder.forget()
        self.finder.start("all", get=False)                      # not ticked: not fetched
        self.run_all()
        self.assertEqual(store.asked, ["sycl"])

    def test_a_missing_program_comes_along(self):
        self.finder.engines = store = Engines(gone=True)
        self.shop.starters = lambda roomy=False: {"picks": [PICK], "chip": "", "free": 10**12, "program": False}
        self.assertTrue(self.finder.offer()["program"] and self.finder.offer()["fetch_program"])
        self.finder.start("all")
        self.assertEqual((store.asked, len(self.shop.asked)), (["vulkan"], 1))      # both at once
        self.arrive()
        self.run_all()
        self.assertEqual(self.bench.ran, [])
        store.doing, store.problem = None, "There is too little room on the drive."
        self.run_all()
        self.assertEqual((self.finder.view()["state"], self.finder.view()["problem"]), ("stopped", store.problem))
        self.finder.go_on()
        self.run_all()
        self.assertEqual(store.asked, ["vulkan"] * 2)
        store.arrive()
        self.run_all()
        self.assertEqual((self.bench.ran, self.finder.view()["state"]), ([("big-one", "quick"), ("big-one", "setup")], "done"))

    def test_go_on_works_after_everything_that_can_happen(self):
        self.finder.start("all")
        self.shop.load = {"state": "stopped"}                    # the download is gone without a trace
        self.run_all()
        self.assertEqual(self.finder.view()["state"], "stopped")
        self.finder.go_on()
        self.assertEqual(len(self.shop.asked), 2)                # so it is fetched again
        self.finder = self.fresh()                               # the app was closed
        self.assertEqual(self.finder.view()["state"], "on")
        self.arrive()
        self.run_all()
        self.assertEqual(self.finder.view()["state"], "done")

    def test_a_new_version_in_the_middle_loses_nothing(self):
        self.models.update(a=("A", Path("a/a.gguf")), b=("B", Path("b/b.gguf")))
        self.finder.start("all", get=False)
        self.run_all()
        self.finder.saved.update(state="on", exam=[0, 0])
        self.finder._changed()
        again = self.fresh().saved
        self.assertEqual((again["state"], [i["done"] for i in again["models"]]), ("on", [["check", "tune"]] * 2))

    def test_what_was_tuned_before_gets_its_plain_run(self):
        """An older version did not run a model without any settings, so nobody knows what they are worth."""
        self.bench.results["a"] = {"quick": {"right": 8, "of": 8, "writing": 30}, "tuned": {"better": None, "gain": 1.4}}
        known = self.finder._known
        self.assertEqual((known("a", "check"), known("a", "tune")), (True, False))
        self.bench.results["a"]["tuned"]["plain"] = {"note": "It does not fit"}      # tried, and that is an answer too
        self.assertTrue(known("a", "tune"))

    def test_answers_to_older_questions_do_not_count(self):
        self.models.update(a=("A", Path("a/a.gguf")), b=("B", Path("b/b.gguf")))
        old = {"quick": {"right": 8, "of": 8, "writing": 30}, "tuned": {"better": None, "plain": {"gain": 1.5}}, "quiz": {"length": "short", "rows": [{"right": True}]}, "code": {"length": "short", "rows": [{"passed_on": 0}]}}
        self.bench.results.update(a=dict(old), b=dict(old))
        self.finder.start("all", get=False)
        self.run_all()
        self.assertEqual(self.bench.ran, [("a", "quiz"), ("a", "code"), ("b", "quiz"), ("b", "code")])      # speed and settings are still true
        self.assertEqual(self.fresh().saved["state"], "done")
        del self.finder.saved["exam"]                            # a choice that an older version made
        self.finder._changed()
        self.assertEqual(self.fresh().saved["state"], "off")

    def test_it_stops_when_somebody_is_back_and_goes_on_later(self):
        self.models["a"] = ("A", Path("a/a.gguf"))
        self.finder.start("all", get=False)
        self.finder.turn()
        self.bench.hold = True
        work = threading.Thread(target=self.finder.turn)
        work.start()
        self.idle = 0
        work.join(5)
        self.assertFalse(work.is_alive() or self.bench.working)
        self.assertEqual((self.finder.saved["state"], self.finder.saved["models"][0]["done"]), ("on", ["check"]))
        self.bench.hold, self.finder = None, self.fresh()        # Curlicue was closed and opened
        self.run_all()
        self.assertEqual(self.finder.view()["waits"], "away")
        self.finder.hurry()                                      # "Do it now"
        self.run_all()
        self.assertEqual(self.finder.view()["state"], "done")

    def test_a_result_can_be_had_back(self):
        """Look for another puts it aside. It is still there while the next search stands, and the choices of the user stay through all of it."""
        self.finder.saved = {"state": "done", "goal": "code", "models": [{"key": "a", "name": "A", "done": [], "failed": "no"}], "exam": [EXAM, CODE_EXAM], "now": False, "chosen": {"chat": "a"}, "picks": []}
        with mock.patch.dict(config.MODELS, {k: mock.Mock() for k in ("a", "b")}, clear=True):
            self.assertEqual(self.finder.give_job("code", "b"), "")
            self.finder.forget()
            self.assertEqual((self.finder.view()["last"], self.fresh().view()["last"]), (True, True), "also after a start of the app")
            self.finder.saved = {"state": "stopped", "goal": "all", "now": False, "models": [{"key": "b", "name": "B", "done": []}], **self.finder._kept()}
            self.finder.forget()
            self.finder.back()
            self.assertEqual((self.finder.saved["state"], self.finder.saved["chosen"], self.finder.saved["mine"]), ("done", {"chat": "a"}, {"code": "b"}))
            with self.assertRaises(CommandError):
                self.finder.back()

    def test_the_user_chooses_who_does_what(self):
        self.finder.saved = {"state": "off", "picks": [{"jobs": ["Chat", "Speed"], "key": "a"}]}
        with mock.patch.dict(config.MODELS, {k: mock.Mock() for k in ("a", "b")}, clear=True):
            self.assertEqual(self.finder.picks(), [{"jobs": ["Chat", "Speed"], "key": "a", "mine": []}])
            self.finder.give_job("quick", "b")
            self.assertEqual(self.finder.give_job("code", "b"), "")
            self.assertEqual(self.finder.picks(), [{"jobs": ["Chat"], "key": "a", "mine": []}, {"jobs": ["Code", "Speed"], "key": "b", "mine": ["Code", "Speed"]}])
            self.assertEqual(self.finder.give_job("quick", ""), "b", "so that it can be undone")
            self.assertEqual(self.finder.picks()[0]["jobs"], ["Chat", "Speed"], "the test decides again")
            for job, key in (("paint", "a"), ("chat", "nobody")):
                with self.assertRaises(CommandError):
                    self.finder.give_job(job, key)

    def test_the_stop_buttons(self):
        self.models["a"] = ("A", Path("a/a.gguf"))
        self.finder.start("all", get=False)
        self.finder.turn()
        self.bench.hold = True
        for press in (lambda: self.finder.stop(), lambda: setattr(self.bench, "how", "stopped") or setattr(self.bench, "working", False)):      # its own, and the one of the tests
            work = threading.Thread(target=self.finder.turn)
            work.start()
            while not self.bench.working:
                pass
            press()
            work.join(5)
            self.assertEqual((self.finder.saved["state"], self.finder.turn()), ("stopped", False))
            self.finder.go_on()
        with self.assertRaises(CommandError):
            self.finder.go_on()
        self.finder.forget()
        self.assertEqual(self.finder.view(), {"state": "off", "last": False})

    def test_a_download_that_stops(self):
        self.finder.start("all")
        self.shop.load, self.shop.unfinished = {"state": "failed"}, [{"repo": PICK["repo"], "files": PICK["files"], "lost": True, "problem": "No connection"}]
        self.run_all()
        self.assertEqual((self.finder.saved["state"], self.finder.view()["waits"]), ("on", "online"))
        self.shop.unfinished = [{"repo": PICK["repo"], "files": PICK["files"]}]       # just after a start, before it goes on
        self.run_all()
        self.assertEqual(self.finder.saved["state"], "on")
        self.shop.unfinished[0]["problem"] = "The disk is full"
        self.run_all()
        self.assertEqual((self.finder.saved["state"], self.finder.view()["problem"]), ("stopped", "The disk is full"))
        self.finder.go_on()
        self.arrive()
        self.run_all()
        self.assertEqual(self.finder.saved["state"], "done")

    def test_stopping_stops_its_download(self):
        self.finder.start("all")
        self.finder.stop()
        self.assertEqual(self.shop.load["state"], "stopped")

    def test_one_that_does_not_run_is_left_out(self):
        self.models.update(a=("A", Path("a/a.gguf")), b=("B", Path("b/b.gguf")))
        self.bench.bad = {("a", "quick"), ("b", "setup")}
        self.finder.start("all", get=False)
        self.run_all()
        view = self.finder.view()
        self.assertEqual((view["state"], view["chosen"]["chat"], view["models"][0]["failed"]), ("done", "b", "It broke"))
        self.assertNotIn(("a", "setup"), self.bench.ran)

    def test_other_work_goes_first(self):
        self.models["a"] = ("A", Path("a/a.gguf"))
        self.finder.start("all", get=False)
        self.occupied = True
        self.run_all()
        self.assertEqual((self.bench.ran, self.finder.view()["waits"]), ([], "busy"))

    def test_a_model_that_came_another_way_is_not_offered_again(self):
        self.shop.pick["files"] = ["alpha-4-26B-A4B-it-UD-IQ3_XXS.gguf"]
        with mock.patch.object(self.finder, "_models", lambda: {"mine": ("My Alpha", Path("elsewhere/alpha-4-26b-a4b-it-Q4_K_M.gguf"))}):
            offer = self.finder.offer()
            self.assertEqual((offer["pick"], offer["twin"], [m["name"] for m in offer["here"]]), (None, None, ["My Alpha"]))
            with mock.patch.object(monitor, "model_room", return_value=(2000, True)):      # it is here, but far too big
                offer = self.finder.offer()
                self.assertEqual((offer["pick"]["name"], offer["twin"], [(m["over"], m["chosen"]) for m in offer["here"]]), ("Big One", {"how": "big", "name": "My Alpha", "path": ""}, [(True, False)]))
                self.bench.results["mine"] = {"quick": {"right": 8, "of": 8, "writing": 80}}      # bigger than the card, and quick all the same
                self.assertEqual([(m["over"], m["chosen"]) for m in self.finder.offer()["here"]], [(False, True)])
                self.bench.results.clear()
                self.finder.start("all", get=False, keys=["mine"])                         # and nobody is kept from trying it
                self.assertEqual([m["key"] for m in self.finder.saved["models"]], ["mine"])
                self.finder.saved = {"state": "off"}
                with mock.patch.object(self.finder, "_shared", return_value=True):         # but it was set up to share the memory
                    self.assertEqual((self.finder.offer()["pick"], len(self.finder.offer()["here"])), (None, 1))
        self.shop.lying = ["alpha-4-26b-a4b-it-Q4_K_M.gguf"]
        with mock.patch.object(self.finder, "_models", dict):
            self.assertEqual(self.finder.offer()["twin"]["how"], "loose")
            self.shop.lying, self.shop.others = [], [{"path": "x/alpha.gguf", "name": "alpha-4-26b-a4b-it-Q4_K_M.gguf", "fits": "good"}, {"path": "x/b.gguf", "name": "b", "fits": "good"}, {"path": "x/c.gguf", "name": "c", "fits": "big"}]
            offer = self.finder.offer()                          # another program has it: it is named once, and what is too big is not suggested
            self.assertEqual((offer["twin"]["path"], [f["name"] for f in offer["elsewhere"]]), ("x/alpha.gguf", ["b"]))

    def test_ten_models_and_which_take_part(self):
        sizes = {f"m{n}": 1000 + 400 * n for n in range(10)}
        with mock.patch.object(self.finder, "_models", lambda: {k: (k, Path(k)) for k in sizes}), mock.patch.object(self.shop, "card_size", lambda path: sizes[path.name], create=True), mock.patch.object(monitor, "model_room", return_value=(15000, True)):
            offer = self.finder.offer()
            self.assertEqual((len(offer["here"]), [m["key"] for m in offer["here"] if m["chosen"]]), (10, ["m9", "m8", "m7", "m0"]))
            self.assertEqual(MOST, 4)
            self.finder.start("all", get=False, keys=["m2", "m5", "gone"])
        self.assertEqual([m["key"] for m in self.finder.saved["models"]], ["m5", "m2"])

    def test_nothing_to_look_at(self):
        with self.assertRaises(CommandError):
            self.finder.start("all", get=False)
        with self.assertRaises(CommandError):
            self.finder.offer("everything")


class WithStrata(Ready):
    """The second engine, when the user wants it compared. Nothing is fetched here."""
    def setUp(self):
        super().setUp()
        case = self

        class Store:
            doing, problem, asked = None, "", 0
            view = staticmethod(lambda card="": {"here": case.here, "megabytes": 64, "engine": "about 0.9 GB"})

            def install(self):
                self.asked, self.doing = self.asked + 1, {"doing": "Downloading", "part": 0}
        self.here, self.store, self.linked = False, Store(), {}

        def with_strata(key):
            new = key + "-strata"
            self.linked[new] = SimpleNamespace(name=key + " (Strata)", engine="strata", path=self.linked[key].path)
            self.models[new] = (key + " (Strata)", self.linked[new].path)
            return new
        self.shop.with_strata = with_strata
        for patch in (mock.patch.object(finder_module.config, "MODELS", self.linked), mock.patch.object(finder_module.strata, "program", lambda: Path("strata.cmd") if self.here else None),
                      mock.patch.object(monitor, "own_card", lambda: 2000), mock.patch.object(Finder, "_experts", lambda _, key: key != "b"), mock.patch.object(finder_module.strata, "runs", lambda path: path.name != "c.gguf")):
            patch.start()
            self.addCleanup(patch.stop)
        self.finder = Finder(self.shop, self.bench, self.said.append, lambda: self.occupied, self.file, self.store)
        for key in "ab":
            self.models[key], self.linked[key] = (key.upper(), Path(key + ".gguf")), SimpleNamespace(name=key.upper(), engine="", path=Path(key + ".gguf"))

    def test_it_is_offered_only_where_it_can_help(self):
        self.assertEqual(self.finder.offer()["strata"]["for"], ["a"])
        self.models["c"], self.linked["c"] = ("C", Path("c.gguf")), SimpleNamespace(name="C", engine="", path=Path("c.gguf"))
        self.assertEqual(self.finder.offer()["strata"]["for"], ["a"], "not a kind that it has an engine for")
        with mock.patch.object(monitor, "own_card", lambda: 24000):
            self.assertEqual(self.finder.offer()["strata"]["for"], [])

    def test_not_chosen_means_not_fetched(self):
        self.finder.start(get=False, keys=["a"])
        self.run_all()
        self.assertEqual((self.store.asked, self.finder.view()["state"], [m["key"] for m in self.finder.view()["models"]]), (0, "done", ["a"]))

    def test_it_is_fetched_once_linked_and_compared(self):
        self.finder.start(get=False, keys=["a"], strata=True)
        self.run_all()
        self.assertEqual((self.store.asked, self.finder.view()["step"]), (1, "strata"))
        self.assertFalse(self.finder.turn())                     # it waits for the download
        self.store.doing, self.here = None, True
        self.run_all()
        view = self.finder.view()
        self.assertEqual((view["state"], [m["key"] for m in view["models"]], self.store.asked), ("done", ["a", "a-strata"], 1))
        self.assertEqual([m for k, m in self.bench.ran if k == "a-strata"], ["quick", "setup", "quiz", "code"])      # setup only measures it: Strata tunes itself
        self.assertIn(("a", "code"), self.bench.ran)             # with two there is something to compare

    def test_its_long_first_start_waits_until_nobody_is_there(self):
        self.here = True
        self.finder.start(get=False, keys=["a"], strata=True)
        while ("a", "setup") not in self.bench.ran:
            self.finder.turn()
        self.idle = 0
        self.run_all()
        self.assertEqual(self.finder.waits, "away")
        self.assertNotIn("a-strata", [k for k, _ in self.bench.ran])

    def test_without_it_the_rest_goes_on(self):
        self.finder.start(get=False, keys=["a", "b"], strata=True)
        self.run_all()
        self.store.doing, self.store.problem = None, "No connection"
        self.run_all()
        view = self.finder.view()
        self.assertEqual((view["state"], [m["missed"] for m in view["models"]], self.store.asked), ("done", ["No connection", ""], 1))


class SameModel(unittest.TestCase):
    def test_names(self):
        one = family("alpha-4-26B-A4B-it-UD-IQ3_XXS.gguf")
        for name in ("alpha-4-26b-a4b-it-Q4_K_M.gguf", "Alpha_4_26B_A4B_it.Q5_K_S.gguf", "alpha-4-26B-it-A4B-qat-q4_0.gguf", "alpha-4-26B-A4B-it-UD-Q4_K_XL-00001-of-00002.gguf", "alpha 4 26b a4b.gguf", "alpha-4-26B-A4B-it-BF16.gguf"):
            self.assertEqual(family(name), one, name)
        for name in ("alpha-4-12b-it-Q4_K_M.gguf", "alpha-3-26B-A4B-it-Q4_K_M.gguf", "alpha-4-26B-A4B-coder-Q4_K_M.gguf", "beta-4-26B-A4B-it-Q4_K_M.gguf"):
            self.assertNotEqual(family(name), one, name)


class Choice(unittest.TestCase):
    def row(self, key, speed, knows=0.9, solved=0.5, right=8, tries=6, seconds=100):
        return {"key": key, "speed": speed, "knows": knows, "solved": solved, "right": right, "graded": solved, "tries": tries, "seconds": seconds}

    def test_a_small_lead_is_chance_and_a_big_one_is_not(self):
        fast, wise = self.row("fast", 40, 0.88), self.row("wise", 15, 0.92, solved=0.75)
        self.assertEqual(choose([fast, wise]), {"chat": "wise", "code": "wise", "quick": "fast"})
        self.assertEqual(choose([fast, {**wise, "solved": 0.55}])["chat"], "fast")
        self.assertEqual(choose([{**fast, "knows": 0.5}, wise])["chat"], "wise")

    def test_who_only_knows_things_is_not_the_best(self):
        self.assertEqual(choose([self.row("quiz champion", 190, 1.0, solved=0.4), self.row("careful", 45, 0.9, solved=0.9)]), {"chat": "careful", "code": "careful", "quick": "quiz champion"})

    def test_speed_without_sense_is_worth_nothing(self):
        tiny, good, wise = self.row("tiny", 600, 0.6, solved=0.1), self.row("good", 190, 0.9, solved=0.6), self.row("wise", 40, 0.95, solved=0.9)
        self.assertEqual(choose([tiny, good, wise]), {"chat": "wise", "code": "wise", "quick": "good"})
        self.assertEqual(choose([tiny, {**good, "speed": 45}, wise])["quick"], "wise")      # hardly faster, and worse

    def test_fast_and_good_enough_wins_the_speed(self):
        rows = [self.row("tiny", 410, 0.56, solved=0), self.row("swift", 190, 0.87, solved=0.5), self.row("wise", 43, 0.94, solved=0.88), self.row("middle", 140, 0.89, solved=0.63)]
        self.assertEqual(choose(rows)["quick"], "swift")

    def test_the_harder_programs_decide_and_a_level_goes_to_the_faster_one(self):
        small, big = self.row("small", 77, solved=1.0, tries=11), self.row("big", 142, solved=1.0, tries=12)
        self.assertEqual(choose([small, big])["code"], "big")
        self.assertEqual(choose([{**small, "graded": 0.8}, {**big, "graded": 0.4}])["code"], "small")

    def test_right_at_once_counts_twice(self):
        whole = lambda first, at_last: {"passed_on": 0, "of": 10, "passed": at_last, "tries": [{"passed": first}]}
        self.assertEqual([graded([r]) for r in (whole(10, 10), whole(0, 10), whole(4, 8), {"passed_on": 1}, {"passed_on": 2}, {"passed_on": 0, "skipped": True})], [1, 0.5, 0.6, 1, 0.5, 0])

    def test_one_slip_early_in_the_contest_does_not_make_a_chat_model_silly(self):
        self.assertAlmostEqual(sense({"knows": 1, "solved": 0.75}), 0.875)

    def test_no_answers_at_all_are_no_result(self):
        self.assertTrue(silent([{"right": False, "answer": ""}] * 3))
        self.assertFalse(silent([{"right": False, "answer": "Lead"}] * 3) or silent([{"right": True}]) or silent(None))

    def test_no_fun_and_no_sense(self):
        self.assertEqual(choose([self.row("slow", 3, 1.0), self.row("fine", 12, 0.7)])["chat"], "fine")
        self.assertEqual(choose([self.row("silly", 90, right=1), self.row("fine", 12)])["quick"], "fine")
        self.assertEqual(choose([self.row("only", 2, None, None)]), {"chat": "only", "code": "only", "quick": "only"})


if __name__ == "__main__":
    unittest.main()
