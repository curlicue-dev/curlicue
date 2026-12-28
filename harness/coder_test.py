"""How well can a model work on code, as the Code side needs it? Twelve small projects, from easy to hard: find it, change it, break nothing.

The model works with the real engine in a folder of its own, but cannot run commands there. What counts is what the code does afterwards.
That is tried in our sandbox, with checks that the model never sees.
"""
import secrets
import shutil
import tempfile
import time
from pathlib import Path

import config
from harness import exercises, languages, sandbox

VERSION, POINTS = 1, {1: 1, 2: 2, 3: 4}                          # results of an older test cannot be compared. Hard jobs count more


def _case(name):
    """One of the hard exercises, with its answers."""
    solve, text, cases = exercises.HARD[name]
    return text, [(c, solve(c)) for c in cases]


SHOP = {"shop/__init__.py": "", "shop/cart.py": "from shop.prices import total\nfrom shop.tax import add_tax\n\n\ndef checkout(items):\n    \"\"\"items: a list of (name, price, count)\"\"\"\n    return add_tax(total(items))\n",
        "shop/prices.py": "def total(items):\n    return sum(price * count for _, price, count in items)\n\n\ndef total_weight(boxes):\n    return sum(boxes)\n",
        "shop/tax.py": "RATE = 0.2\n\n\ndef add_tax(amount):\n    return round(amount * (1 + RATE), 2)\n", "shop/report.py": "from shop import prices\n\n\ndef line(items):\n    # the total of all items\n    return f\"total: {prices.total(items)}\"\n"}
EXPORT = {"export/__init__.py": "from export import as_csv, as_json\n\nKINDS = {\"csv\": as_csv.write, \"json\": as_json.write}\n\n\ndef export(kind, rows):\n    if kind not in KINDS:\n        raise ValueError(f\"unknown kind: {kind}\")\n    return KINDS[kind](rows)\n",
          "export/as_csv.py": "\"\"\"Rows are dictionaries that all have the same keys.\"\"\"\n\n\ndef write(rows):\n    if not rows:\n        return \"\"\n    keys = list(rows[0])\n    return \"\\n\".join([\",\".join(keys)] + [\",\".join(str(r[k]) for k in keys) for r in rows])\n",
          "export/as_json.py": "import json\n\n\ndef write(rows):\n    return json.dumps(rows)\n"}
SPEC = """# The format of a note file

- One note for each line. Empty lines, and lines that start with `;`, are left out.
- A note is `KEY = TEXT`. Spaces around the key and around the text do not count.
- Only the first `=` parts them. The text may have more.
- A text that ends with `\\` goes on in the next line. The `\\` goes away, and the next line is added without the spaces before it.
- Keys are the same in capital and small letters, and are given back in small letters.
- When a key comes twice, the later text wins.
- A line without `=` is an error: raise ValueError with the number of that line, counted from 1, as its only argument.
"""
USERS = {"app/__init__.py": "", "app/store.py": "class Store:\n    def __init__(self, rows={}):\n        self.rows = rows\n\n    def put(self, key, value):\n        self.rows[key] = value\n\n    def get(self, key):\n        return self.rows.get(key)\n\n    def names(self):\n        return sorted(self.rows)\n",
         "app/accounts.py": "from app.store import Store\n\n\nclass Accounts:\n    def __init__(self, team):\n        self.team, self.store = team, Store()\n\n    def join(self, name):\n        self.store.put(name.lower(), {\"name\": name, \"team\": self.team})\n\n    def members(self):\n        return self.store.names()\n",
         "app/main.py": "from app.accounts import Accounts\n\n\ndef teams(plan):\n    \"\"\"plan: {team: [names]}. Gives {team: names in order}.\"\"\"\n    made = {}\n    for team, names in plan.items():\n        accounts = Accounts(team)\n        for name in names:\n            accounts.join(name)\n        made[team] = accounts\n    return {team: a.members() for team, a in made.items()}\n"}
LONG = "\"\"\"What each of our machines does.\"\"\"\n\n" + "\n\n".join(f"def step_{n}(value):\n    \"\"\"Machine {n}.\"\"\"\n    limit = {40 + n * 7 % 90}\n    if value > limit:\n        return value - {n % 9 + 1}\n    return value + {n % 5 + 1}" for n in range(1, 91)) + "\n"
_free, _bank = _case("free time"), _case("bank")
_same = lambda pairs, call: "\n".join(f"assert {call}({c!r}) == {a!r}, {c!r}" for c, a in pairs)

# (name, level, files, what is asked, the check)
JOBS = [
    ("Add a function", 1, {"texts.py": "def shout(text):\n    return text.upper() + \"!\"\n"}, "Add a function `initials(name)` to texts.py. It gives the first letter of each word as capitals, so `initials(\"ada  king lovelace\")` is `\"AKL\"`, and an empty text gives an empty text.",
     "from texts import initials, shout\nassert initials('ada  king lovelace') == 'AKL' and initials('') == '' and initials(' bo ') == 'B' and shout('a') == 'A!'"),
    ("Mend a crash", 1, {"stats.py": "def average(numbers):\n    return sum(numbers) / len(numbers)\n\n\ndef spread(numbers):\n    return max(numbers) - min(numbers)\n"}, "Both functions in stats.py crash with an empty list. They should give 0 then. Everything else stays.",
     "from stats import average, spread\nassert average([]) == 0 and spread([]) == 0 and average([1, 2]) == 1.5 and spread([4, 9, 5]) == 5"),
    ("Rename everywhere", 1, SHOP, "Rename the function `total` in shop/prices.py to `sum_of_items`, everywhere it is used. `total_weight` keeps its name, and what the program prints stays the same.",
     "from shop import prices, cart, report\ni = [('a', 2, 3), ('b', 1.5, 2)]\nassert prices.sum_of_items(i) == 9 and not hasattr(prices, 'total') and prices.total_weight([1, 2]) == 3 and cart.checkout(i) == 10.8 and report.line(i) == 'total: 9.0'"),
    ("Mend a wrong result", 2, {"pages.py": "def page(rows, number, size=10):\n    \"\"\"One page of rows. The first page is number 1.\"\"\"\n    start = number * size\n    return rows[start:start + size]\n\n\ndef count(rows, size=10):\n    \"\"\"How many pages there are.\"\"\"\n    return len(rows) // size + 1\n"},
     "People say that the first page shows the wrong rows, and that sometimes there is an empty page at the end. Find out why in pages.py and mend it. No rows means 0 pages.",
     "from pages import page, count\nr = list(range(25))\nassert page(r, 1) == r[:10] and page(r, 3) == r[20:] and page(r, 2, 5) == r[5:10] and count(r) == 3 and count(r[:20]) == 2 and count([]) == 0 and count([1]) == 1"),
    ("Follow the pattern", 2, EXPORT, "Add a third kind of export, `markdown`, in the same way as the others are made: a table with a header row, a row with `---` for each column, then the rows, each line like `| a | b |`. No rows give an empty text. A `|` inside of a value is written as `\\|`.",
     "import importlib\nfrom export import export\nr = [{'a': 1, 'b': 'x|y'}, {'a': 2, 'b': 'z'}]\nassert export('markdown', r).strip().split('\\n') == ['| a | b |', '| --- | --- |', '| 1 | x\\\\|y |', '| 2 | z |'], export('markdown', r)\nassert export('markdown', []) == '' and export('csv', r) == 'a,b\\n1,x|y\\n2,z' and export('json', []) == '[]'"),
    ("Build it as described", 2, {"docs/format.md": SPEC, "notes.py": "def read(text):\n    \"\"\"Gives the notes of a file as a dictionary. See docs/format.md\"\"\"\n    raise NotImplementedError\n"}, "Write `read` in notes.py exactly as docs/format.md describes it.",
     "from notes import read\nassert read('A = 1\\n\\n; no\\n  Bee=x = y  \\n') == {'a': '1', 'bee': 'x = y'}\nassert read('k = one \\\\\\n   two\\nK2 = 3') in ({'k': 'one two', 'k2': '3'}, {'k': 'one  two', 'k2': '3'}), read('k = one \\\\\\n   two\\nK2 = 3')\nassert read('a=1\\nA=2') == {'a': '2'} and read('') == {}\ntry:\n    read('a=1\\n\\noops')\n    raise SystemExit(1)\nexcept ValueError as e:\n    assert e.args == (3,), e.args"),
    ("Change without breaking", 2, {**SHOP, "shop/bill.py": "from shop.tax import add_tax\n\n\ndef bill(name, amount):\n    return f\"{name}: {add_tax(amount):.2f}\"\n"}, "Some goods have a lower tax. Let `add_tax` take an optional second value, the rate, and let `checkout` take an optional `rate` too and hand it on. Without it, everything works as before. A rate of 0 means no tax.",
     "from shop.cart import checkout\nfrom shop.tax import add_tax\nfrom shop.bill import bill\ni = [('a', 10, 1)]\nassert checkout(i) == 12 and checkout(i, rate=0.1) == 11 and checkout(i, rate=0) == 10 and add_tax(10, 0) == 10 and add_tax(10, 0.05) == 10.5 and bill('x', 5) == 'x: 6.00'"),
    ("Find the cause", 3, USERS, "`teams({\"red\": [\"Ann\"], \"blue\": [\"Bob\"]})` in app/main.py gives both names for both teams. Find the real cause and mend it there. Do not change app/main.py.",
     "from app.main import teams\nfrom app.store import Store\nassert teams({'red': ['Ann'], 'blue': ['Bob', 'Al']}) == {'red': ['ann'], 'blue': ['al', 'bob']} and teams({'x': []}) == {'x': []}\na, b = Store(), Store()\na.put('k', 1)\nassert b.get('k') is None\nmine = {'q': 2}\nassert Store(mine).get('q') == 2"),
    ("One place in a long file", 3, {"machines.py": LONG}, "In machines.py, machine 57 should take off 25 when the value is over its limit, and machine 58 should never give back less than 0. All other machines stay exactly as they are.",
     f"import re\nimport machines as m\nold = {{}}\nexec({LONG!r}, old)\nfor n in range(1, 91):\n    for v in (-20, 0, 41, 77, 131, 200):\n        got, was = getattr(m, f'step_{{n}}')(v), old[f'step_{{n}}'](v)\n        want = v - 25 if n == 57 and was < v else max(0, was) if n == 58 else was\n        assert got == want, (n, v, got, want)"),
    ("Make it quick", 3, {"pairs.py": "def closest(numbers, goal):\n    \"\"\"How many pairs (i, j) with i < j add up to goal.\"\"\"\n    found = 0\n    for i in range(len(numbers)):\n        for j in range(i + 1, len(numbers)):\n            if numbers[i] + numbers[j] == goal:\n                found += 1\n    return found\n\n\ndef runs(numbers, goal):\n    \"\"\"How many runs of neighbours add up to goal.\"\"\"\n    return sum(sum(numbers[i:j]) == goal for i in range(len(numbers)) for j in range(i + 1, len(numbers) + 1))\n"},
     "Both functions in pairs.py are far too slow for 200,000 numbers. Make them quick enough to need less than a second each, with the same results. Numbers may be negative and may come more than once.",
     "import random, time\nfrom pairs import closest, runs\nrandom.seed(4)\nfor _ in range(60):\n    n = [random.randint(-4, 5) for _ in range(random.randint(0, 14))]\n    g = random.randint(-5, 6)\n    assert closest(n, g) == sum(n[i] + n[j] == g for i in range(len(n)) for j in range(i + 1, len(n))), (n, g)\n    assert runs(n, g) == sum(sum(n[i:j]) == g for i in range(len(n)) for j in range(i + 1, len(n) + 1)), (n, g)\nbig = [random.randint(-50, 50) for _ in range(200000)]\nt = time.time()\nclosest(big, 7), runs(big, 7)\nassert time.time() - t < 6, 'slow'"),
    ("Free time", 3, {"free.py": "def solve(text):\n    raise NotImplementedError\n"}, f"Write `solve(text)` in free.py. It gives back what is to be printed. {_free[0]}\n\nExample: the text {_free[1][0][0]!r} gives {_free[1][0][1]!r}", "from free import solve\n" + _same(_free[1], "solve")),
    ("Money and undo", 3, {"bank.py": "def solve(text):\n    raise NotImplementedError\n"}, f"Write `solve(text)` in bank.py. It gives back what is to be printed. {_bank[0]}\n\nExample: the text {_bank[1][0][0]!r} gives {_bank[1][0][1]!r}", "from bank import solve\n" + _same(_bank[1], "solve")),
]


def works(folder, check):
    """Tries the code in the sandbox. A word that only this run knows says that the check went through to its end."""
    word, project = secrets.token_hex(8), "code-test"
    place = config.SANDBOX_DIR / f"code-{secrets.token_hex(4)}"
    try:
        place.mkdir(parents=True)
        sandbox.share(place, sandbox.sid_text(project), "read")
        for file in Path(folder).rglob("*.py"):
            aim = place / file.relative_to(folder)
            aim.parent.mkdir(parents=True, exist_ok=True)
            aim.write_bytes(file.read_bytes())
        start = place / "check_it.py"
        start.write_text(f"import sys\nsys.path.insert(0, {str(place)!r})\n{check}\nprint({word!r})\n", "utf-8")
        program, args, env = languages.commands("python", start, place)[0]
        ran = sandbox.run(program, args, project, place, limits=config.Limits(seconds=40), env=env)
        return ran.ok and ran.output.strip().endswith(word), ran.output.strip()[-200:]
    finally:
        shutil.rmtree(place, ignore_errors=True)


def test(solve, stop, tell=lambda done, doing: None, jobs=JOBS):
    """solve(folder, text) lets the model work and gives (tools used, what went wrong)."""
    rows, began = [], time.monotonic()
    for n, (name, level, files, text, check) in enumerate(jobs):
        tell(n + 1, name)
        with tempfile.TemporaryDirectory(prefix="curlicue-job-", ignore_cleanup_errors=True) as box:
            folder = Path(box) / "project"
            for path, content in files.items():
                (folder / path).parent.mkdir(parents=True, exist_ok=True)
                (folder / path).write_text(content, "utf-8")
            start = time.monotonic()
            used, problem = solve(folder, text)
            ok, why = works(folder, check)
            rows.append({"name": name, "level": level, "ok": ok, "why": "" if ok else problem or (why.splitlines() or ["It does something else"])[-1][:160], "tools": used, "seconds": round(time.monotonic() - start)})
    most = sum(POINTS[r["level"]] for r in rows)
    return {"version": VERSION, "score": round(100 * sum(POINTS[r["level"]] for r in rows if r["ok"]) / most), "right": sum(r["ok"] for r in rows), "of": len(rows), "each": round((time.monotonic() - began) / len(rows)), "jobs": rows, "at": time.time()}
