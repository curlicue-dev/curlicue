"""The Copilot key: our one entry in the table of keys, and nothing else in it is touched. The real table is never written here."""
import ctypes
import time
import unittest
from ctypes import wintypes

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import copilot
from harness.files import CommandError

OURS, CAPS = (copilot.F23, copilot.F24), (0x3A, 0x1D)         # Caps Lock as Ctrl: what somebody else may have set
KNOWN = bytes.fromhex("0000000000000000020000001d003a0000000000")      # as Windows describes it, for Caps Lock as Ctrl


class Table(unittest.TestCase):
    def test_it_is_written_as_windows_reads_it(self):
        self.assertEqual((copilot.table([CAPS]), copilot.entries(KNOWN)), (KNOWN, [CAPS]))
        self.assertEqual((copilot.entries(b""), copilot.table([])), ([], b""))

    def test_other_entries_stay(self):
        both = copilot.changed(KNOWN, True)
        self.assertEqual(copilot.entries(both), [CAPS, OURS])
        self.assertEqual((copilot.changed(both, True), copilot.changed(both, False), copilot.changed(copilot.table([OURS]), False)), (both, KNOWN, b""))

    def test_a_key_that_is_taken_is_left_alone(self):
        with self.assertRaisesRegex(CommandError, "Another program"):
            copilot.changed(copilot.table([(copilot.F23, 0x1D)]), True)

    def test_damaged_tables(self):
        for bad in (b"abc", KNOWN[:-4][:13], bytes(8) + b"\xff\xff\0\0" + bytes(8), bytes(20)):
            with self.assertRaises(ValueError):
                copilot.entries(bad)


class Key(unittest.TestCase):
    def setUp(self):
        self.now, self.wrote, self.yes, self.shown = KNOWN, [], True, []
        self.key = copilot.CopilotKey(lambda: self.shown.append(1), lambda: (self.now, 500), self.write, lambda: True, lambda: 400)
        self.addCleanup(self.key.listen, False)

    def write(self, new):
        self.wrote.append(new)
        if self.yes:
            self.now = new
        return self.yes

    def test_on_and_off_again(self):
        self.assertEqual(self.key.view(), {"there": True, "on": False, "restart": False, "taken": False})
        said = self.key.switch(True)
        self.assertEqual((said["on"], said["restart"]), (True, True))
        self.key.switch(True)
        self.assertEqual(len(self.wrote), 1)                 # Windows is not asked twice
        self.key.started = lambda: 600                       # after the restart
        self.assertFalse(self.key.view()["restart"])
        self.assertFalse(self.key.switch(False)["on"])
        self.assertEqual((self.now, self.key.thread), (KNOWN, None))

    def test_a_no_changes_nothing(self):
        self.yes = False
        with self.assertRaisesRegex(CommandError, "everything is as it was"):
            self.key.switch(True)
        self.assertIsNone(self.key.thread)

    def test_a_damaged_table_is_not_overwritten(self):
        self.now = b"abc"
        with self.assertRaisesRegex(CommandError, "damaged"):
            self.key.switch(True)
        self.assertEqual((self.wrote, self.key.on()), ([], False))

    def test_the_listener_hears_the_key_and_ends(self):
        for _ in range(2):
            self.key.listen(True)
            ctypes.WinDLL("user32").PostThreadMessageW(wintypes.DWORD(self.key.number), 0x0312, wintypes.WPARAM(1), wintypes.LPARAM(0))
            end = time.monotonic() + 5
            while not self.shown and time.monotonic() < end:
                time.sleep(0.02)
            self.assertEqual(self.shown, [1])
            self.shown.clear()
            self.key.listen(False)
            self.assertIsNone(self.key.thread)


if __name__ == "__main__":
    unittest.main()
