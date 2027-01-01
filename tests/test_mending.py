"""The programs with mistakes: as they stand they fail, and mended they pass, in the same sandbox as what a model writes."""
import unittest

from harness import exercises, languages, mending
from tests.helpers import SandboxTest

MENDED = {
    "mend the shelf": ("python", mending.SHELF, [
        ("    def put(self, name, value, lasts):\n        if len(self.items) >= self.size:\n            oldest = self.order.pop(0)\n            del self.items[oldest]\n        if name in self.order:\n            self.order.remove(name)\n",
         "    def put(self, name, value, lasts):\n        for old in [n for n in self.order if self.items[n][1] <= self.now or n == name]:\n            self.order.remove(old)\n            del self.items[old]\n        if len(self.items) >= self.size:\n            del self.items[self.order.pop(0)]\n"),
        ("if end < self.now", "if end <= self.now"), ("        return value\n", "        self.order.remove(name)\n        self.order.append(name)\n        return value\n")]),
    "mend the basket": ("js", mending.BASKET, [
        ("if (many >= 3) total -= price;", "total -= Math.floor(many / 3) * price;"), ("total -= Math.round(total * parseInt(code.slice(1)) / 100);", "total = Math.floor((total * (100 - parseInt(code.slice(1))) + 50) / 100);"),
        ("total -= Number(code.slice(1));", "total = Math.max(0, total - Number(code.slice(1)));"), ("total > 5000", "total >= 5000 || total === 0")]),
}


class Mending(SandboxTest):
    def test_broken_fails_and_mended_passes(self):
        self.assertEqual(set(MENDED), set(mending.TASKS))
        for name, (language, code, changes) in MENDED.items():
            if ("page" if language == "js" else language) not in languages.available():
                continue
            solve, text, cases = mending.TASKS[name]
            answers = [solve(c) for c in cases]
            self.assertIn(code, text)
            passed, problem = exercises.try_out(language, code, cases, answers, self.folder, self.id)
            with self.subTest(name):
                self.assertTrue(2 <= passed <= len(cases) // 2, (passed, problem))
                for old, new in changes:
                    self.assertEqual(code.count(old), 1, old)
                    code = code.replace(old, new)
                self.assertEqual(exercises.try_out(language, code, cases, answers, self.folder, self.id), (len(cases), None))


if __name__ == "__main__":
    unittest.main()
