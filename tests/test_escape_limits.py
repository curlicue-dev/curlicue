"""Escape tests: memory, processes, time, disk and leftovers."""
import time
import unittest

from tests.helpers import SandboxTest


class Limits(SandboxTest):
    def test_too_much_memory(self):
        result = self.python("x = []\nwhile True: x.append(bytearray(2_000_000))", memory_mb=300)
        self.assertFalse(result.ok)
        self.assertLessEqual(result.peak_mb, 310)

    def test_endless_processes(self):
        result = self.python("import subprocess, sys, time\nn = 0\ntry:\n    while n < 60:\n"
                             "        subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); n += 1\n"
                             "except OSError: pass\nprint('started', n)", processes=8)
        self.assertIn("started 7", result.output)

    def test_runs_forever(self):
        started = time.monotonic()
        result = self.python("while True: pass", seconds=2)
        self.assertIn("longer than", result.stopped)
        self.assertLess(time.monotonic() - started, 5)

    def test_endless_output(self):
        result = self.python("while True: print('x' * 1000)", seconds=2)
        self.assertLess(len(result.output), 450_000)

    def test_fills_the_disk(self):
        result = self.python("f = open('big', 'wb')\nwhile True: f.write(bytes(5_000_000))", written_mb=60)
        self.assertIn("wrote more than", result.stopped)
        (self.folder / "big").unlink()

    def test_nothing_is_left_running(self):
        result = self.python("import subprocess, sys\n"
                             "p = subprocess.Popen([sys.executable, '-c', \"import time; time.sleep(3); open('late.txt','w')\"],"
                             " creationflags=0x8 | 0x200 | 0x01000000)\nprint(p.pid)")
        if result.exit_code:                                 # breaking away was refused outright: also fine
            result = self.python("import subprocess, sys\n"
                                 "p = subprocess.Popen([sys.executable, '-c', \"import time; time.sleep(3); open('late.txt','w')\"],"
                                 " creationflags=0x8 | 0x200)\nprint(p.pid)")
        self.assertTrue(result.output.strip().isdigit(), result)
        time.sleep(3.5)
        self.assertFalse((self.folder / "late.txt").exists())


if __name__ == "__main__":
    unittest.main()
