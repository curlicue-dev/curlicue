"""Kitchen timers, and the notification of Windows when one is done."""
import subprocess
import threading
import time
import unittest
from unittest import mock

from harness import taskbar
from harness.files import CommandError
from harness.timers import MOST, Timers


class TimerTests(unittest.TestCase):
    def setUp(self):
        self.told, self.shown, self.rang = [], [], threading.Event()
        self.timers = Timers(lambda kind, data: self.told.append((kind, data["key"])), self.show)

    def show(self, title, text):
        self.shown.append((title, text))
        self.rang.set()

    def test_they_go_off_in_order_and_only_once(self):
        now = time.time()
        self.timers.set("late", now + 0.5, "Time is up", "rice")
        self.timers.set("early", now + 0.15, "Time is up", "eggs")
        self.timers.set("dropped", now + 0.3, "Time is up", "never")
        self.timers.drop("dropped")
        time.sleep(1)
        self.assertEqual(self.told, [("timer", "early"), ("timer", "late")])
        self.assertEqual([text for _, text in self.shown], ["eggs", "rice"])
        self.assertIsNone(self.timers.thread)                    # nothing keeps running when there is no timer
        self.rang.clear()
        self.timers.set("again", time.time(), "Time is up", "tea")
        self.assertTrue(self.rang.wait(3))

    def test_the_same_key_moves_it(self):
        self.timers.set("a", time.time() + 0.2, "", "first")
        self.timers.set("a", time.time() + 0.6, "", "second")
        time.sleep(0.4)
        self.assertEqual(self.shown, [])
        self.assertTrue(self.rang.wait(3))
        self.assertEqual(self.shown, [("", "second")])

    def test_what_cannot_be(self):
        for end in (time.time() + 49 * 3600, float("nan"), float("inf")):
            with self.assertRaises(CommandError):
                self.timers.set("a", end, "", "")
        for n in range(MOST):
            self.timers.set(str(n), time.time() + 60, "", "")
        with self.assertRaises(CommandError):
            self.timers.set("one more", time.time() + 60, "", "")
        for n in range(MOST):
            self.timers.drop(str(n))

    def test_a_notification_that_fails_does_not_stop_the_next(self):
        self.timers.show = mock.Mock(side_effect=[OSError("off"), None])
        self.timers.set("a", time.time(), "", "")
        self.timers.set("b", time.time() + 0.2, "", "")
        time.sleep(0.6)
        self.assertEqual(self.timers.show.call_count, 2)

    def test_the_words_are_never_part_of_the_command(self):
        nasty = "'; Remove-Item x; $(calc) <text>"
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(returncode=0, stderr=b"")) as run:
            self.assertTrue(taskbar.notify("Time is up", nasty))
        self.assertNotIn(nasty, " ".join(run.call_args.args[0]))
        self.assertEqual(run.call_args.kwargs["env"]["CURLICUE_TEXT"], nasty)


if __name__ == "__main__":
    unittest.main()
