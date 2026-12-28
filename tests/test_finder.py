"""Finding the best model for this computer: the order of the steps, giving way, going on after a restart, and the choice."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import monitor
from harness.files import CommandError
from harness.finder import Finder, choose

PICK = {"name": "Big One", "kind": "all", "repo": "maker/big-one", "files": ["big.gguf"], "bytes": 5 * 2**30, "about": "Good", "have": False, "fits_here": "good"}


class Shop:
    def __init__(self):
        self.load, self.unfinished, self.waiting, self.asked = {"state": "idle"}, [], [], []
        self.pick = dict(PICK)

    def starters(self):
        return {"picks": [self.pick], "chip": "Chip", "free": 10**12, "program": True}

    def download(self, repo, files):
        self.asked.append((repo, files))
        self.load = {"state": "running", "repo": repo}

    def carry_on(self, which):
        self.unfinished = []
        self.load = {"state": "running", "repo": which}

    def cancel(self):
        self.load = {"state": "stopped"}
        self.unfinished = [{"repo": PICK["repo"], "files": PICK["files"], "halted": True}]

    _id = staticmethod(lambda item: item["repo"])
    size_of = staticmethod(lambda path: 3000)


class Bench:
    """Every test takes until we say so. The answers are written down as the real one does."""
    def __init__(self):
        self.results, self.now, self.ran = {}, {}, []
        self.working = self.pushed = self.gives_way = False
        self.how, self.bad, self.hold = "", set(), None

    def start(self, key, mode, length):
        self.ran.append((key, mode))
        self.working, self.pushed, self.how = True, False, ""
        if self.hold is None:
            self.finish(key, mode)

    def finish(self, key, mode):
        if (key, mode) in self.bad:
            self.how, self.now = "failed", {"problem": "It broke"}
        else:
            self.how = "ready"
            self.results.setdefault(key, {}).update({"quick": {"quick": {"right": 8, "of": 8, "writing": 20}}, "setup": {"tuned": {"better": {"x": 1}, "gain": 2.5}}, "quiz": {"quiz": {"rows": [{"right": True}]}},
                                                     "code": {"code": {"rows": [{"passed_on": 1, "seconds": 9}]}}}[mode])
        self.working = False

    def step_aside(self):
        self.pushed, self.how, self.working = True, "stopped", False


class FinderTests(unittest.TestCase):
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
        self.bench.results["a"] = {"quick": {"right": 8, "of": 8, "writing": 30}, "tuned": {"better": None}}
        self.finder.start("all", get=False)
        self.run_all()
        self.assertEqual(self.shop.asked, [])
        self.assertEqual(self.bench.ran, [("b", "quick"), ("b", "setup"), ("a", "quiz"), ("b", "quiz"), ("a", "code"), ("b", "code")])
        self.assertEqual(self.finder.view()["state"], "done")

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
        self.assertEqual(self.finder.view(), {"state": "off"})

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

    def test_nothing_to_look_at(self):
        with self.assertRaises(CommandError):
            self.finder.start("all", get=False)
        with self.assertRaises(CommandError):
            self.finder.offer("everything")


class Choice(unittest.TestCase):
    def row(self, key, speed, knows=0.9, solved=0.5, right=8, tries=6, seconds=100):
        return {"key": key, "speed": speed, "knows": knows, "solved": solved, "right": right, "tries": tries, "seconds": seconds}

    def test_a_small_lead_is_chance_and_a_big_one_is_not(self):
        fast, wise = self.row("fast", 40, 0.88), self.row("wise", 15, 0.92, solved=0.75)
        self.assertEqual(choose([fast, wise]), {"chat": "fast", "code": "wise", "quick": "fast"})
        self.assertEqual(choose([{**fast, "knows": 0.5}, wise])["chat"], "wise")

    def test_no_fun_and_no_sense(self):
        self.assertEqual(choose([self.row("slow", 3, 1.0), self.row("fine", 12, 0.7)])["chat"], "fine")
        self.assertEqual(choose([self.row("silly", 90, right=1), self.row("fine", 12)])["quick"], "fine")
        self.assertEqual(choose([self.row("only", 2, None, None)]), {"chat": "only", "code": "only", "quick": "only"})


if __name__ == "__main__":
    unittest.main()
