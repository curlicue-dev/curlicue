"""How much memory a graphics chip without its own may use, who can raise that, and what the finder puts on top of the model menus."""
import unittest
from unittest import mock

import config
from harness import monitor, share

INTEL, AMD = "Intel(R) Core(TM) Ultra 7 processor 268V", "AMD Ryzen AI 9 HX 370 w/ Radeon 890M"


class Share(unittest.TestCase):
    def ask(self, processor, ram, percent, maker=share.INTEL, own=128, card=0, driver=(32, 0, 101, 8860), name="Chip"):
        with mock.patch.object(share, "chips", lambda: ((name, maker, own, round(ram * percent / 100) - own),)), mock.patch.object(share, "_processor", lambda: processor), mock.patch.object(share, "_driver", lambda n: driver), \
                mock.patch.object(monitor, "reading", lambda: {"ram_total": ram}), mock.patch.object(monitor, "own_card", lambda: card):
            return share.advice()

    def test_who_hears_about_it(self):
        self.assertEqual({k: v for k, v in self.ask(INTEL, 32200, 57).items() if k in ("maker", "now", "to", "old")}, {"maker": "intel", "now": 57, "to": 80, "old": False})
        self.assertEqual(self.ask(INTEL, 15920, 57)["to"], 74)   # Windows keeps 4 GB
        self.assertIsNone(self.ask(INTEL, 15920, 74))            # raised already
        self.assertIsNone(self.ask(INTEL, 8000, 57))             # its maker does not offer it with so little
        self.assertIsNone(self.ask("Intel(R) Core(TM) Ultra 7 155H", 32200, 57))
        self.assertIsNone(self.ask("Intel(R) Core(TM) i7-1165G7", 32200, 50))
        self.assertIsNone(self.ask(INTEL, 32200, 57, card=8000))      # a graphics card of its own
        self.assertTrue(self.ask(INTEL, 32200, 57, driver=(32, 0, 101, 6042))["old"])
        found = self.ask(AMD, 32200, 50, share.AMD)
        self.assertEqual((found["maker"], found["aside"], found["to"]), ("amd", 16, 75))

    def test_what_is_set_aside_still_counts_as_shared(self):
        """Windows then shows it as memory of a card, and takes it away from the computer's own."""
        for name, built in (("AMD Radeon(TM) 890M Graphics", True), ("AMD Radeon(TM) Graphics", True), ("AMD Radeon(TM) 8060S Graphics", True), ("AMD Radeon RX 9070 XT", False), ("AMD Radeon RX 7600M XT", False)):
            with mock.patch.object(monitor, "graphics", lambda: [(name, 16384)]):
                self.assertEqual(monitor.own_card.__wrapped__(), 0 if built else 16384, name)

    def test_this_computer_can_be_asked(self):
        """Nothing is made up here: whatever Windows says, it is a sensible number."""
        self.assertTrue(all(len(c) == 4 and c[2] >= 0 and c[3] >= 0 for c in share.chips()))
        room, _ = monitor.model_room()
        self.assertGreater(room, 500)
        share.advice()


class Picks(unittest.TestCase):
    def test_what_stands_on_top(self):
        from tests.test_finder import Ready
        case = Ready()
        case.setUp()
        try:
            a, b = list(config.MODELS)[:2]
            best = {"chat": a, "code": b, "quick": b}
            case.finder.saved = {"state": "done", "goal": "code", "models": [{}, {}]}
            with mock.patch.object(case.finder, "view", lambda: {"chosen": best}):
                self.assertEqual(case.finder.picks(), [{"jobs": ["Chat"], "key": a, "mine": []}, {"jobs": ["Code", "Speed"], "key": b, "mine": []}])
                case.finder.saved["goal"] = "all"                # nobody asked for code
                self.assertEqual(case.finder.picks(), [{"jobs": ["Chat"], "key": a, "mine": []}, {"jobs": ["Speed"], "key": b, "mine": []}])
                case.finder.forget()
            self.assertEqual([p["key"] for p in case.finder.picks()], [a, b])      # the choice outlives the comparison
        finally:
            case.doCleanups()


if __name__ == "__main__":
    unittest.main()
