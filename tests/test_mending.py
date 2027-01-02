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


PARCELS = """function solve(text) {
  const prices = text.split(";").map((line) => {
    const [kind, weight, zone, day, ...marks] = line.split(" "), grams = Number(weight), has = (mark) => marks.includes(mark), letter = kind === "letter";
    if (grams > 20000 || (letter && grams > 500) || (has("frozen") && zone === "3")) return "refused";
    let price = letter ? (grams > 50 ? 210 : 120) : { 1: 500, 2: 800, 3: 1500 }[zone];
    if (!letter) for (let over = grams - 1000; over > 0; over -= 500) price += zone === "1" ? 50 : 90;
    if (has("frozen")) price += 700;
    if (!letter && (day === "sat" || day === "sun")) price = Math.floor(price * 11 / 10);
    if (has("member") && !has("frozen")) price -= Math.min(200, Math.floor(price / 5));
    if (has("insured")) price += letter ? 100 : 250;
    return price;
  });
  const real = prices.filter((p) => p !== "refused"); let total = real.reduce((a, b) => a + b, 0);
  if (real.length > 2) total -= Math.floor(total / 20);
  return prices.join(" ") + " total=" + total;
}"""
SLIPS = (("(has(\"frozen\") && zone === \"3\")", "false"), ("&& !has(\"frozen\")", ""), ("Math.min(200, Math.floor(price / 5))", "Math.floor(price / 5)"), ("if (!letter && (day", "if ((day"), ("grams > 50 ", "grams >= 50 "),
         ("over > 0", "over >= 0"), ("real.length > 2", "real.length > 3"), ("real.length > 2", "prices.length > 2 && real.length"), ("letter ? 100 : 250", "250"))


class Mending(SandboxTest):
    def test_broken_fails_and_mended_passes(self):
        self.assertEqual({*MENDED, "parcels"}, set(mending.TASKS))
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

    def test_the_long_list_of_rules(self):
        """Another solution gives the same answers."""
        self.assertEqual(self.parcels(PARCELS), (self.many, None))

    def parcels(self, code):
        if "page" not in languages.available():
            self.skipTest("needs Edge")
        solve, _, cases = mending.TASKS["parcels"]
        self.many = len(cases)
        return exercises.try_out("js", code, cases, [solve(c) for c in cases], self.folder, self.id)

    def slip(self, old, new):
        """Every slip that is easily made is noticed. Each is a test of its own, so that they can run side by side."""
        self.assertEqual(PARCELS.count(old), 1, old)
        self.assertLess(self.parcels(PARCELS.replace(old, new))[0], self.many, new or old)


for _number, (_old, _new) in enumerate(SLIPS, 1):
    setattr(Mending, f"test_the_slip_{_number:02}_is_noticed", lambda self, old=_old, new=_new: self.slip(old, new))


if __name__ == "__main__":
    unittest.main()
