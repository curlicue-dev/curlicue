"""Official tests: only the published questions count, and a program must really pass."""
import gzip
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import exams, sandbox
from harness.files import CommandError

TASK = {"id": "H/1", "ask": 'import math\n\n\ndef half(x):\n    """The half of x."""\n    return x / 2\n\n\ndef both(a):\n    """Half of every one, with half()."""\n', "entry": "both",
        "tests": ("def check(candidate):\n    assert candidate([2, 4]) == [1, 2]\n", "import numpy as np\n\ndef check(candidate):\n    assert np.allclose(candidate([2, 4]), [1.00000000001, 2], rtol=1e-07, atol=0)\n    assert candidate([]) == []\n")}


class Judging(unittest.TestCase):
    def test_the_number_of_an_answer(self):
        for text, number in (("3 * 4 = 12\n#### 1,234", 1234), ("#### $18.50", 18.5), ("#### -7", -7), ("It is 5, no, 6.", 6), ("#### 12 apples and 3", 12), ("None", None)):
            with self.subTest(text):
                self.assertEqual(exams.number_in(text), number)
        self.assertEqual(exams.judge(exams.MATHS, {"answer": "18"}, "#### 18.0", None, "")[0], [True])
        self.assertEqual(exams.judge(exams.MATHS, {"answer": "18"}, "no idea", None, "")[0], [False])

    def test_how_sure_an_estimate_is(self):
        half, low, high = exams.between(25, 50, 1319)
        self.assertEqual((half, 35 < low < 38, 62 < high < 65), (50, True, True))
        self.assertEqual((exams.between(150, 164, 164)[1:], exams.between(0, 0, 164)), ((150 / 1.64, 150 / 1.64), (0, 0, 100)))
        _, low, high = exams.between(50, 50, 164)                # all right so far does not mean all right
        self.assertTrue(low < 97 and high > 99.9, (low, high))

    @unittest.skipUnless(config.SANDBOX_PYTHON.exists(), "needs the Python of the sandbox")
    def test_programs_are_run(self):
        place = config.PROJECTS_DIR / "_exam-test"
        place.mkdir(parents=True, exist_ok=True)
        self.addCleanup(shutil.rmtree, place, ignore_errors=True)
        sandbox.share(place, sandbox.sid_text("exam-test"), "edit")
        for code, marks in (("def both(a):\n    return [half(x) for x in a]", [True, True]), ("def both(a):\n    return [1, 2]", [True, False]), ("def both(a):\n    return a", [False, False]), ("import sys\nsys.exit(0)", [False, False]), ("def both(a:", [False, False])):
            with self.subTest(code):
                self.assertEqual(exams.judge(exams.CODE, TASK, f"Here:\n```python\n{code}\n```", place, "exam-test")[0], marks)


class Fetching(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        patch = mock.patch.object(config, "DATA_DIR", Path(holder.name))
        patch.start()
        self.addCleanup(patch.stop)
        self.data = "\n".join(json.dumps({"question": f"Q{i}", "answer": f"So.\n#### 1,00{i}"}) for i in range(9)).encode()

    def ask(self, sent, seal):
        with mock.patch.dict(exams.EXAMS[exams.MATHS], {"files": {"q.jsonl": ("https://x.org/q", seal)}}), mock.patch.object(exams.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(sent)) as net:
            return exams.questions(exams.MATHS), exams.questions(exams.MATHS), net.call_count

    def test_they_are_fetched_once_and_always_in_the_same_order(self):
        first, again, times = self.ask(self.data, hashlib.sha256(self.data).hexdigest())
        self.assertEqual((first == again, times, len(first), {q["answer"] for q in first} == {f"100{i}" for i in range(9)}), (True, 1, 9, True))
        self.assertNotEqual([q["ask"] for q in first], [f"Q{i}" for i in range(9)])

    def test_others_than_the_published_ones_are_refused(self):
        with self.assertRaisesRegex(CommandError, "not the published ones"):
            self.ask(gzip.compress(self.data), hashlib.sha256(self.data).hexdigest())
        self.assertFalse((config.DATA_DIR / "exams" / "q.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
