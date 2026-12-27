"""Gives a model the same 10 small tasks in five languages, inside the sandbox (PLAN.md section 11).

Each task gets one try and, if that fails, one repair with the error message. Results are saved after every task,
so it can be stopped and started again. Usage: python tests/language_trial.py [language ...] [--model <key>] | --check
Add --hard for 8 harder tasks, --think to think before the first try too, --budget 6000 for more thinking, --minutes 8 to begin no new task after 8 minutes (run it again to go on),
and --tag word to keep an earlier result and start a new one. --cache q4_0 tries another size for what the model remembers of the text. Every solution is saved in the results.
"""
import json
from dataclasses import replace
import re
import sys
import time
from collections import Counter, deque
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness import languages, monitor, sandbox                      # noqa: E402
from harness.files import Workspace                         # noqa: E402
from harness.pages import run_page_tests                    # noqa: E402

MODEL = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else config.CODER
HARDER = "--hard" in sys.argv
THINK = "--think" in sys.argv                               # as in a real job: whoever takes over a failing step thinks first
BUDGET = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else None      # thinking tokens
MINUTES = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 1e9
AGAIN = "-" + sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else ""
RESULTS = config.AI_DIR / "benchmarks" / (f"language-trial-{MODEL}{'-hard' if HARDER else ''}{'-think' if THINK else ''}{AGAIN}.json")
FOLDER = config.PROJECTS_DIR / "_language-trial"


# ---------------------------------------------------------------- reference answers, written by hand
def common_word(t):
    words = Counter(re.findall(r"[a-z]+", t.lower()))
    return min(words, key=lambda w: (-words[w], w))


def run_length(t):
    return "".join(f"{len(m[0])}{m[1]}" for m in re.finditer(r"(.)\1*", t))


def brackets(t):
    stack = []
    for i, c in enumerate(t, 1):
        if c in "([{":
            stack.append(c)
        elif c in ")]}" and (not stack or stack.pop() + c not in ("()", "[]", "{}")):
            return str(i)
    return "ok" if not stack else "open"


def roman(t):
    out, n = "", int(t)
    for v, s in zip((1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1), "M CM D CD C XC L XL X IX V IV I".split()):
        out, n = out + s * (n // v), n % v
    return out


def calculate(t):
    return str(eval(t.replace("/", "//")))                  # only the fixed, positive cases below


def versions(t):
    return " ".join(sorted(t.split(), key=lambda v: [int(p) for p in v.split(".")]))


def days(t):
    a, b = (date.fromisoformat(p) for p in t.split())
    return str(abs((b - a).days))


def spiral(t):
    n, grid = int(t), {}
    x, y, dx, dy = 0, 0, 1, 0
    for k in range(1, n * n + 1):
        grid[x, y] = k
        if not (0 <= x + dx < n and 0 <= y + dy < n) or (x + dx, y + dy) in grid:
            dx, dy = -dy, dx
        x, y = x + dx, y + dy
    return "/".join(" ".join(str(grid[c, r]) for c in range(n)) for r in range(n))


def maze(t):
    rows = t.split("/")
    seen, queue = {(0, 0)}, deque([(0, 0, 0)])
    while queue:
        x, y, d = queue.popleft()
        if (x, y) == (len(rows[0]) - 1, len(rows) - 1):
            return str(d)
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= b < len(rows) and 0 <= a < len(rows[0]) and rows[b][a] == "." and (a, b) not in seen:
                seen.add((a, b))
                queue.append((a, b, d + 1))
    return "none"


def wrap(t):
    width, text = t.split("|")
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > int(width):
            lines.append(word)
        else:
            lines[-1] = f"{lines[-1]} {word}".strip()
    return "/".join(lines)


TASKS = {
    "common word": (common_word, "Print the most common word, in lower case. Words are made of the letters a to z; everything else separates words, and capital letters count as lower case. If words are equally common, print the one that comes first in the alphabet.",
                    ["The cat and the dog", "b a b a c", "One, two; TWO! three-two", "zoo"]),
    "run length": (run_length, "Print the text in run-length form: for each run of the same character, its length and then the character. Example: aaab gives 3a1b. Capital and small letters are different.",
                   ["aaab", "abc", "zzzzzzzzzzzzy", "aAAa"]),
    "brackets": (brackets, "The text contains the brackets ()[]{} and other characters, which you ignore. Print ok if every bracket is closed in the right order. If a closing bracket is wrong or has no partner, print its position in the text, counting from 1, and stop. If the text ends with brackets still open, print open.",
                 ["(a[b]{c})", "(a]", "((x)", "x)y(", "{[()]}[]"]),
    "roman numbers": (roman, "The text is a whole number from 1 to 3999. Print it as a Roman numeral.", ["1", "4", "1994", "3999", "48"]),
    "calculator": (calculate, "The text is a sum with whole numbers, + - * / and round brackets, possibly with spaces. Print the result. * and / go before + and -, and equal ones go from left to right. / rounds down. All inputs are valid and nothing becomes negative.",
                   ["2+3*4", "(2 + 3) * 4", "100/7/2", "2*(3+4)*5-6/2", "10-2-3"]),
    "versions": (versions, "The text is a list of version numbers separated by spaces, such as 1.10.2. Print them from lowest to highest, separated by single spaces. Compare the parts as numbers. If one version is the start of another, the shorter one goes first.",
                 ["1.10 1.9 1.2.3", "2.0 2 10.1 9.9.9", "0.0.1"]),
    "days between": (days, "The text is two dates separated by a space, such as 2024-02-28 2024-03-01. Print the number of days between them. It is never negative. Do not use the current date or time zone.",
                     ["2024-02-28 2024-03-01", "2023-02-28 2023-03-01", "2000-01-01 1999-12-31", "1999-01-01 2026-12-24"]),
    "spiral": (spiral, "The text is a whole number n. Fill an n by n grid with 1, 2, 3... in a clockwise spiral, starting in the top left corner and going right. Print the rows separated by /, with the numbers in a row separated by single spaces. Example: 2 gives 1 2/4 3",
               ["1", "2", "3", "5"]),
    "maze": (maze, "The text is a grid. Rows are separated by / and all have the same length. A . is free and a # is a wall. Print the number of moves in the shortest way from the top left corner to the bottom right corner, moving up, down, left or right through free cells. Print none if there is no way.",
             ["../..", ".#./.../#..", ".#/#.", "...../.###./...#./##.#./.....", "."]),
    "word wrap": (wrap, "The text is a width, a | and then some words. Put the words into lines that are as full as possible but never longer than the width; the words in a line are separated by one space. A single word that is longer than the width gets its own line. Print the lines separated by /.",
                  ["10|the quick brown fox jumps", "5|a bb ccc dddd eeeee ffffff g", "80|short line"]),
}


# ---------------------------------------------------------------- harder ones, closer to the steps where the first coder gets stuck: several rules that work on each other
def snake(t):
    size, food, moves = t.split("|")
    w, h = map(int, size.split("x"))
    foods = [tuple(map(int, f.split(","))) for f in food.split()]
    body, eaten = [(2, 0), (1, 0), (0, 0)], 0
    way, turns = (1, 0), {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}
    for n, m in enumerate(moves, 1):
        if m != "." and (turns[m][0] + way[0], turns[m][1] + way[1]) != (0, 0):
            way = turns[m]
        head = body[0][0] + way[0], body[0][1] + way[1]
        eats = eaten < len(foods) and head == foods[eaten]
        rest = body if eats else body[:-1]
        if not (0 <= head[0] < w and 0 <= head[1] < h) or head in rest:
            return f"dead {n} score {eaten}"
        body, eaten = [head] + rest, eaten + eats
    return f"alive {body[0][0]},{body[0][1]} score {eaten}"


def sheet(t):
    cells = dict(c.split("=", 1) for c in t.split(";"))

    def value(name, seen):
        if name in seen:
            raise RecursionError
        return sum(sign * (int(x) if x.isdigit() else value(x, seen | {name}) if x in cells else 0)
                   for sign, x in ((-1 if a == "-" else 1, b) for a, b in re.findall(r"([+-]?)(\w+)", cells[name])))
    out = []
    for name in sorted(cells):
        try:
            out.append(f"{name}={value(name, frozenset())}")
        except RecursionError:
            out.append(f"{name}=loop")
    return " ".join(out)


def csv_row(t):
    fields, field, quoted, i = [], "", False, 0
    while i < len(t):
        c = t[i]
        if quoted and t[i:i + 2] == "''":
            field, i = field + "'", i + 1
        elif c == "'" and (quoted or not field):
            quoted = not quoted
        elif c == "," and not quoted:
            fields, field = fields + [field], ""
        else:
            field += c
        i += 1
    return "|".join(fields + [field])


def free_time(t):
    minutes = lambda c: int(c[:2]) * 60 + int(c[3:])
    clock = lambda m: f"{m // 60:02}:{m % 60:02}"
    day, need, busy = t.split("|")
    start, end = map(minutes, day.split("-"))
    out = []
    for a, b in sorted(tuple(map(minutes, x.split("-"))) for x in busy.split()) + [(end, end)]:
        a = min(a, end)
        if a - start >= int(need):
            out.append(f"{clock(start)}-{clock(a)}")
        start = max(start, b)
    return " ".join(out) or "none"


def editor(t):
    text, undo, redo = "", [], []
    for c in t.split(" "):
        if c == "undo":
            if undo:
                redo.append(text)
                text = undo.pop()
        elif c == "redo":
            if redo:
                undo.append(text)
                text = redo.pop()
        else:
            new = text + c[1:] if c[0] == "+" else text[:max(0, len(text) - int(c[1:]))]
            if new != text:
                undo.append(text)
                text, redo = new, []
    return text or "empty"


def bank(t):
    levels = [{}]
    out = []
    for c in t.split(";"):
        word, *rest = c.split()
        now = levels[-1]
        if word == "begin":
            levels.append(dict(now))
        elif word in ("commit", "cancel"):
            if len(levels) == 1:
                out.append("error")
            else:
                top = levels.pop()
                if word == "commit":
                    levels[-1] = top
        elif word == "add":
            now[rest[0]] = now.get(rest[0], 0) + int(rest[1])
        elif word == "move":
            if now.get(rest[0], 0) < int(rest[2]):
                out.append("error")
            else:
                now[rest[0]] -= int(rest[2])
                now[rest[1]] = now.get(rest[1], 0) + int(rest[2])
        else:
            out.append(str(now.get(rest[0], 0)))
    return " ".join(out) or "nothing"


def blocks(t):
    size, pieces = t.split("|")
    w, h = map(int, size.split("x"))
    grid, cleared = [[False] * w for _ in range(h)], 0                  # row 0 is the top
    for piece in pieces.split():
        pw, ph, x = int(piece[0]), int(piece[2]), int(piece[4])
        fits = lambda y: y + ph <= h and not any(grid[r][c] for r in range(max(0, y), y + ph) for c in range(x, x + pw))
        y = -ph
        while fits(y + 1):
            y += 1
        if y < 0:
            return f"over {cleared}"
        for r in range(y, y + ph):
            for c in range(x, x + pw):
                grid[r][c] = True
        left = [row for row in grid if not all(row)]
        cleared += h - len(left)
        grid = [[False] * w for _ in range(h - len(left))] + left
    return f"{cleared} " + "/".join("".join("#" if c else "." for c in row) for row in grid)


def table_points(t):
    teams = {}
    for game in t.split(";"):
        a, x, y, b = re.fullmatch(r"(\w+) (\d+)-(\d+) (\w+)", game).groups()
        for name, mine, other in ((a, int(x), int(y)), (b, int(y), int(x))):
            row = teams.setdefault(name, [0, 0, 0])
            row[0] += 3 if mine > other else mine == other
            row[1] += mine - other
            row[2] += mine
    order = sorted(teams, key=lambda n: (-teams[n][0], -teams[n][1], -teams[n][2], n))
    place, out = 0, []
    for i, n in enumerate(order):
        if not i or teams[n] != teams[order[i - 1]]:
            place = i + 1
        out.append(f"{place}.{n} {teams[n][0]}")
    return ", ".join(out)


HARD = {
    "snake": (snake, "Play a game of Snake. The text is WIDTHxHEIGHT|FOOD|MOVES. The snake starts with its head at 2,0 and its body at 1,0 and 0,0, going right. x grows to the right and y grows down, both from 0. FOOD is a list of x,y places separated by spaces; only the first one that is not eaten yet is on the board. MOVES has one character per step: U, D, L or R turns the snake, a dot keeps its direction, and a turn to the exact opposite direction is ignored. Then the head moves one cell. If the head reaches the food, the score goes up by 1 and the snake grows: its tail stays where it is in this step. Otherwise the last tail cell moves away first, so the head may enter the cell that the tail leaves. The snake dies if the head leaves the board or enters its own body. Print dead N score S, where N is the number of the step, counting from 1, in which it died, or alive X,Y score S with the place of the head after all moves.",
              ["6x4|4,0 4,2|..DD", "5x5|3,0 3,1|.DLU", "4x4||LL", "6x6|3,0 4,0|..DLU.", "5x3||DLU"]),
    "sheet": (sheet, "The text is a small spreadsheet: cells separated by ; and each written as NAME=FORMULA. A formula is made of whole numbers and cell names with + and - between them, without spaces. A cell that is not in the list counts as 0. Print every cell with its value, sorted by name (plain text order), as NAME=VALUE separated by spaces. If the value of a cell depends on itself, directly or through other cells, or depends on such a cell, print loop as its value.",
              ["A1=5;B1=A1+3-1", "B2=A1-9;A1=4", "A=B+1;B=A;C=7;D=A+C", "X=Y-Z-2;Y=10;Z=Y+Q"]),
    "quoted fields": (csv_row, "The text is one row of fields separated by commas. A field that begins with a single quote ' is quoted: it goes on to the next single quote that is not doubled, and commas inside it belong to the field. Two single quotes in a row inside a quoted field mean one single quote. A quote in the middle of a field that is not quoted is an ordinary character. Print the fields, without the quotes around them, separated by |. Fields can be empty.",
                      ["a,'b,c',d", "'it''s',x,", "o'clock,2", "'','''q''',,z"]),
    "free time": (free_time, "The text is DAY|MINUTES|BUSY. DAY is the opening time, such as 09:00-17:00. BUSY is a list of appointments separated by spaces, such as 10:00-11:30; they are in any order, may overlap, may lie partly or wholly outside the day, and the list may be empty. Print every free period within the day that lasts at least MINUTES minutes, from early to late, in the same form, separated by single spaces. Print none if there are none.",
                  ["09:00-17:00|30|12:00-13:00 10:00-11:30", "09:00-12:00|60|09:30-10:00 09:15-11:30", "08:00-10:00|15|07:00-08:30 09:50-11:00 08:40-08:50", "09:00-10:00|10|", "09:00-12:00|30|13:00-14:00 11:00-11:45"]),
    "editor": (editor, "The text is a list of commands for a text editor, separated by single spaces. The editor starts empty. +abc adds abc at the end. -3 removes the last 3 characters, or everything if there are fewer. undo takes back the last change that is not taken back yet, and redo makes the last change that was taken back again. undo and redo do nothing if there is nothing to undo or redo. A new change throws away everything that could be redone. A command that does not change the text does not count as a change: it cannot be undone and does not touch what can be redone. Print the text at the end. If it is empty, print the word empty.",
               ["+ab +cd undo +x", "+abc -1 undo undo redo redo", "+hi -5 -2 undo", "+a +b undo -0 redo", "undo redo +q undo"]),
    "bank": (bank, "The text is a list of commands separated by ; for a bank. add NAME N puts N on an account; accounts start at 0. move A B N moves N from A to B, but if A has less than N nothing happens and error is printed. show NAME prints the amount. begin starts a transaction, and transactions can be inside each other. cancel undoes everything since the matching begin, also what was committed inside it. commit keeps the changes and ends the innermost transaction. cancel and commit outside a transaction print error. Print all outputs separated by single spaces. If there are no outputs at all, print the word nothing.",
             ["add a 5;move a b 2;show a;show b", "add a 5;begin;add a 5;begin;add a 1;commit;show a;cancel;show a;cancel", "begin;move x y 1;commit;show x", "begin;add q 3;begin;cancel;commit;show q", "add z 1"]),
    "falling blocks": (blocks, "Blocks fall into a field. The text is WIDTHxHEIGHT|BLOCKS. BLOCKS is a list separated by spaces, each written as WxH@X, such as 2x1@0: a rectangle of W columns and H rows whose left column is X, counting from 0. All these numbers have one digit. Each block falls straight down from above the field until it lies on the bottom or on another block. If part of a block is still above the field when it stops, the game is over: print over and the number of rows cleared so far. Otherwise every full row is removed at once, and the rows above it move down by the number of removed rows below them. At the end print the number of rows cleared, a space, and the field from top to bottom with # for filled and . for empty cells, rows separated by /.",
                       ["4x3|2x1@0 2x2@2", "3x3|1x2@0 1x2@1 1x1@2", "2x2|1x2@0 1x1@0", "3x3|3x1@0 1x3@0 2x1@1 2x2@1", "4x4|2x2@1 1x3@0 1x1@3 2x1@2"]),
    "league": (table_points, "The text is a list of football results separated by ; such as Reds 2-1 Blues. A win gives 3 points, a draw 1 each. Sort the teams by points, then goal difference, then goals scored, all from high to low, then by name in alphabetical order. Teams that are equal in points, goal difference and goals scored share the same place, and the place after them is skipped, as in 1, 2, 2, 4. Print each team as PLACE.NAME POINTS, separated by a comma and a space.",
               ["Reds 2-1 Blues", "A 1-1 B;C 0-0 D", "Ox 3-0 Elk;Elk 2-0 Yak;Yak 1-0 Ox", "D 1-0 C;B 1-0 A;D 0-2 B"]),
}
if HARDER:
    TASKS = HARD
NAMES = {"python": ("Python 3.13", "main.py"), "js": ("JavaScript", "main.js"), "cpp": ("C++20", "main.cpp"), "rust": ("Rust 2021", "main.rs"), "csharp": ("C#", "main.cs")}


def instructions(language):
    name, file = NAMES[language]
    if language == "js":
        how = "Write a function solve(text) that takes the text as a string and RETURNS the answer as a string, where the task says print. It runs in a browser, as a plain script: no modules, no console output, no page."
    else:
        how = "Write a complete program. The text is its first command-line argument. It prints only the answer and a line break. Use only the standard library."
    return f"You write {name}. {how}\nReply with the whole file in one code block and nothing else. Do not think aloud in comments."


def code_in(reply):
    found = re.findall(r"```[\w+#]*\n(.*?)```", reply, re.S)
    return max(found, key=len) if found else reply


def try_out(language, code, cases, answers):
    """Returns (cases passed, first problem)."""
    for old in FOLDER.iterdir():
        if old.is_file():
            old.unlink()
    file = FOLDER / NAMES[language][1]
    file.write_text(code, "utf-8")
    if language == "js":
        test = "// load: main.js\n" + "\n".join(f"test({json.dumps(c)}, () => assertEqual(String(solve({json.dumps(c)})), {json.dumps(a)}));" for c, a in zip(cases, answers))
        rows = run_page_tests(Workspace(FOLDER), {"test_t.js": test}, 30).tests
        bad = next((r for r in rows if not r["ok"]), None)
        return sum(r["ok"] for r in rows), bad and f"With the text {bad['name']!r}: {bad['error']}"
    steps, limits = languages.commands(language, file, FOLDER), config.Limits(seconds=60)
    for program, args, env in steps[:-1]:
        built = sandbox.run(program, args, "language-trial", FOLDER, limits=limits, env=env)
        if not built.ok:
            return 0, f"It does not compile (exit code {built.exit_code}):\n{built.output[:2500]}"
    program, args, env = steps[-1]
    passed, problem = 0, None
    for case, answer in zip(cases, answers):
        ran = sandbox.run(program, [*args, case], "language-trial", FOLDER, limits=config.Limits(seconds=10), env=env)
        if ran.output.strip() == answer and ran.ok:
            passed += 1
        elif not problem:
            problem = f"With the text {case!r} it printed {ran.output.strip()[:600]!r} (exit code {ran.exit_code}{", " + ran.stopped if ran.stopped else ""}), but the answer is {answer!r}."
    return passed, problem


def table(results):
    lines = ["| Task | " + " | ".join(NAMES[n][0] for n in results) + " |", "|---" * (len(results) + 1) + "|"]
    for task in TASKS:
        lines.append(f"| {task} | " + " | ".join({0: "failed", 1: "first try", 2: "after a repair", None: "-"}[results[n].get(task, {}).get("passed_on")] for n in results) + " |")
    lines.append("| **Total** | " + " | ".join(f"**{sum(bool(r['passed_on']) for r in rows.values())} of {len(rows)}**" for rows in results.values()) + " |")
    return "\n".join(lines)


def keep_text(task, number, reply):
    """Everything a model wrote, to read later why it failed."""
    with open(config.LOGS_DIR / f"replies-{MODEL}.txt", "a", encoding="utf-8") as f:
        f.write(f"\n\n######## {task}, try {number}: {reply.tokens} tokens, {reply.speed}/s, ended by {reply.finish}\n{reply.thinking}\n---- ANSWER\n{reply.text}\n")


def main():
    from harness.models import ModelManager
    results = json.loads(RESULTS.read_text("utf-8")) if RESULTS.exists() else {}
    least = [monitor.free_mb()]
    models, begun = ModelManager(lambda *_: least.append(min(least.pop(), monitor.free_mb()))), time.monotonic()
    if "--cache" in sys.argv:
        kind, model = sys.argv[sys.argv.index("--cache") + 1], models.catalogue[MODEL]
        models.catalogue = {**models.catalogue, MODEL: replace(model, flags=tuple(kind if i and model.flags[i - 1] in ("-ctk", "-ctv") else f for i, f in enumerate(model.flags)))}
    try:
        for language in [a for a in sys.argv[1:] if a in NAMES] or NAMES:
            rows = results.setdefault(language, {})
            for task, (solve, text, cases) in TASKS.items():
                if task in rows:
                    continue
                if time.monotonic() - begun > MINUTES * 60:
                    print("NOT FINISHED, run it again")
                    return
                answers, started = [solve(c) for c in cases], time.monotonic()
                messages = [{"role": "system", "content": instructions(language)}, {"role": "user", "content": f"{text}\n\nExample: the text {cases[0]!r} gives {answers[0]!r}"}]
                row = {"passed_on": 0, "problems": [], "tokens": 0, "speeds": []}
                models.load(MODEL)
                for number in (1, 2):
                    reply = models.chat(messages, thinking=THINK or number == 2, max_tokens=3000, budget=BUDGET)
                    row["tokens"] += reply.tokens
                    if "```" not in reply.text or reply.finish == "length":        # thinking that was cut off spills into the reply; the agent also asks again then
                        row["cut"] = row.get("cut", 0) + 1
                        keep_text(task, number, reply)
                        reply = models.chat(messages, max_tokens=3000, **({"thinking": True, "budget": 2000} if config.MODELS[MODEL].always_thinks else {}))
                        row["tokens"] += reply.tokens
                    keep_text(task, number, reply)
                    row["speeds"].append(reply.speed)
                    row.setdefault("code", []).append(code_in(reply.text))
                    passed, problem = try_out(language, code_in(reply.text), cases, answers)
                    if passed == len(cases):
                        row["passed_on"] = number
                        break
                    row["problems"].append(problem)
                    messages += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": f"That is not right. {problem}\nSend the whole corrected file."}]
                row["seconds"] = round(time.monotonic() - started)
                rows[task] = row
                RESULTS.parent.mkdir(exist_ok=True)
                RESULTS.write_text(json.dumps(results, indent=1), "utf-8")
                print(f"{language:7} {task:14} {['FAILED', 'first try', 'after a repair'][row['passed_on']]:15} {row['seconds']} s, {row['tokens']} tokens, {row['speeds']}/s  {(row['problems'] or [''])[-1][:160]!r}")
    finally:
        models.unload()
        print(f"Lowest free memory: {least[0]} MB")
    RESULTS.with_suffix(".md").write_text(f"# Language trial (MEASURED)\n\nModel: {MODEL}. {len(TASKS)} {'harder' if HARDER else 'small'} tasks, one try and one repair each, run in the sandbox.\n\n" + table(results) + "\n", "utf-8")
    print(table(results))


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    sandbox.share(FOLDER, sandbox.sid_text("language-trial"), "edit")
    if "--check" in sys.argv:                                # proves the checker works, with hand-written answers and no model
        for name, (solve, _, cases) in TASKS.items():
            print(name, [(c, solve(c)) for c in cases])
        samples = {"python": "import sys\nprint(sys.argv[1])", "js": "function solve(t) { return t; }", "cpp": "#include <iostream>\nint main(int c, char** v){ std::cout << v[1] << std::endl; }",
                   "rust": 'fn main(){ println!("{}", std::env::args().nth(1).unwrap()); }', "csharp": "Console.WriteLine(args[0]);"}
        tricky = ["a b", "(a[b]{c})", "10|the quick", "..#/.."]
        for language, code in samples.items():
            print(language, "right:", try_out(language, code, tricky, tricky), "wrong:", try_out(language, code, tricky[:1], ["no"]), "broken:", try_out(language, "%%%", tricky[:1], ["x"])[0])
    else:
        main()
