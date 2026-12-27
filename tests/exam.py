"""An exam with known right answers: does the planner still judge as well with less thinking, other flags or another prompt?

Usage: python tests/exam.py 2200            all questions with this thinking budget (about 25 minutes)
       python tests/exam.py 1200 judge      only the ones with this word in the name
       python tests/exam.py 0               no thinking: the reasoning is a field of the answer
       MESSAGE=" So, my answer:" python tests/exam.py 1500      a sentence that ends the thinking when the budget is used up
Every run adds its answers to harness-data/logs/exam.jsonl. One run says little: the answers differ from time to time (SEED=2 gives another try).
NEW=.new uses prompts/<role>.new.txt, to try another text. ENOUGH=1 ends the thinking when the answer is there.
"""
import json, os, re, shutil, sys, time, uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config
from harness.context import prompt
from harness.engine import CODE_REVIEW, JUDGED, PROOF_AGAIN
from harness.models import ModelManager
from harness.thinking import enough
from harness.planner import TEXT, TEXTS, obj

REVIEW = CODE_REVIEW
SNAKE = """class SnakeGame {
  constructor(width, height) {
    this.width = width; this.height = height;
    this.snake = [{x: 5, y: 5}, {x: 4, y: 5}, {x: 3, y: 5}];
    this.direction = 'right';
    this.food = {x: 8, y: 8};
    this.score = 0;
    this.gameOver = false;
  }
  move() {
    if (this.gameOver) return;
    const head = {...this.snake[0]};
    if (this.direction === 'right') head.x += 1;
    else if (this.direction === 'left') head.x -= 1;
    else if (this.direction === 'up') head.y -= 1;
    else head.y += 1;
    const body = this.snake.slice(0, -1);
    if (head.x < 0 || head.y < 0 || head.x >= this.width || head.y >= this.height || body.some(p => p.x === head.x && p.y === head.y)) {
      this.gameOver = true;
      return;
    }
    this.snake.unshift(head);
    if (head.x === this.food.x && head.y === this.food.y) { this.score += 1; this.placeFood(); }
    else this.snake.pop();
  }
  placeFood() {
    const free = [];
    for (let y = 0; y < this.height; y++) for (let x = 0; x < this.width; x++)
      if (!this.snake.some(p => p.x === x && p.y === y)) free.push({x, y});
    this.food = free[Math.floor(Math.random() * free.length)];
  }
}"""
SNAKE_STEP = """Step: Snake rules
Goal: Make rules.js with the rules of Snake. No drawing.
Files: rules.js
Interface: class SnakeGame(width, height) with move(), placeFood(), snake (array of {x, y}, head first), direction ('right', 'left', 'up', 'down'), food {x, y}, score, gameOver. A new game has a snake of 3 parts with its head at 5,5, going right. placeFood() puts the food on a random empty square.
Must be true:
- move() moves the head one square and the tail follows
- Eating food adds 1 to score, makes the snake one longer and places new food
- Hitting a wall or its own body sets gameOver. The square that the tail leaves in the same move is free"""


def judge(name, right, step, file, code, test, error, wants=""):
    """wants: what a corrected test or a hint has to contain, as a pattern."""
    return {"name": f"judge {name}", "role": "judge_test", "right": right, "wants": wants, "shape": JUDGED,
            "text": f"PROJECT\nA small project for one person.\n\nYOUR STEP\n{step}\n\nFILES IN THE PROJECT\n{file}  {len(code):,} bytes\n\nCONTENT OF {file}\n{code}\n\nTHE TEST\n{test}\n\nWHAT HAPPENED\n{error}"}


def review(name, bug, step, *files):
    """bug: a pattern that a right answer must match, or an empty string if the code is good."""
    return {"name": f"review {name}", "role": "review_code", "right": bug, "wants": "", "shape": REVIEW, "files": files,
            "text": f"PROJECT\nA small project for one person.\n\nYOUR STEP\n{step}\n\n" + "\n\n".join(f"CONTENT OF {n}\n{c}" for n, c in files)}


CLOCK_STEP = """Step: Time text
Goal: Make clock.js with a function that shows seconds as minutes and seconds.
Files: clock.js
Interface: formatTime(seconds) returns text such as '02:05', always two digits for minutes and for seconds
Must be true:
- formatTime(125) is '02:05'"""
PY_STEP = """Step: Money
Goal: Make money.py with functions for a shared dinner.
Files: money.py
Interface: money.py: split(total, people) returns a list of amounts with 2 decimals, one for each person. The amounts add up to total exactly, and the first people pay a cent more if it does not divide evenly. order_total(rows) returns the sum of price times quantity, rows are dicts with price and quantity.
Must be true:
- split(10, 3) is [3.34, 3.33, 3.33]"""
PAGE_STEP = """Step: Pages of a list
Goal: Make pages.js with a class that shows a long list in pages.
Files: pages.js
Interface: class Pager(items, size) with page (starts at 1), pages (how many there are, at least 1), next(), back() and visible() (the items of this page). next() on the last page and back() on the first one do nothing.
Must be true:
- 21 items with size 10 give 3 pages"""
DAYS_STEP = """Step: Days
Goal: Make days.py with date functions.
Files: days.py
Interface: days.py: days_between(a, b) returns how many days b is after a, both are text such as '2024-02-28'. next_birthday(born, today) returns the date text of the next birthday, today itself counts.
Must be true:
- days_between('2025-01-01', '2025-01-31') is 30"""
SCORE_STEP = """Step: Score page
Goal: Make game.js: a clicking game that lasts 20 seconds. The Start button starts a round, each click on the target adds a point. The best score is kept in localStorage and shown.
Files: game.js, index.html
Interface: start(), hit(), tick() runs each second, score, best, timeLeft. index.html has #start, #target, #score, #best, #time.
Must be true:
- A round starts with score 0 and 20 seconds
- best is only replaced by a higher score, also after the page is loaded again
- start can be pressed at any time and begins a fresh round"""
HTML = """<button id="start">Start</button><button id="target">Hit me</button><p>Score <span id="score">0</span> Best <span id="best">0</span> Time <span id="time">20</span></p><script src="game.js"></script>"""
GAME = """let score = 0, timeLeft = 0, timer = null;
let best = Number(localStorage.getItem('best')) || 0;
const show = (id, text) => { document.getElementById(id).textContent = text; };
function start() {
  clearInterval(timer);
  score = 0;
  timeLeft = 20;
  show('score', score);
  show('time', timeLeft);
  timer = setInterval(tick, 1000);
}
function hit() {
  if (timeLeft <= 0) return;
  score += 1;
  show('score', score);
}
function tick() {
  timeLeft -= 1;
  show('time', timeLeft);
  if (timeLeft > 0) return;
  clearInterval(timer);
  if (score > best) {
    best = score;
    localStorage.setItem('best', best);
    show('best', best);
  }
}
show('best', best);
document.getElementById('start').addEventListener('click', start);
document.getElementById('target').addEventListener('click', hit);"""
KEYS_STEP = SNAKE_STEP.replace("Step: Snake rules", "Step: Snake steering").replace("Make rules.js with the rules of Snake. No drawing.", "Let the arrow keys steer the snake in main.js. The snake can never turn back on itself.").replace("Files: rules.js", "Files: main.js")
KEYS = """const game = new SnakeGame(15, 15);
const opposite = {left: 'right', right: 'left', up: 'down', down: 'up'};
const names = {ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down'};
%s
document.addEventListener('keydown', (event) => {
  const wanted = names[event.key];
  if (!wanted) return;
  event.preventDefault();
  %s
});
setInterval(() => {
  %sgame.move();
  draw();
}, 150);
function draw() {
  const ctx = document.getElementById('board').getContext('2d');
  ctx.clearRect(0, 0, 300, 300);
  ctx.fillStyle = 'red';
  ctx.fillRect(game.food.x * 20, game.food.y * 20, 18, 18);
  ctx.fillStyle = 'green';
  for (const p of game.snake) ctx.fillRect(p.x * 20, p.y * 20, 18, 18);
}"""
SPEND_STEP = """Step: Totals
Goal: Make totals.py that adds up spending for each category from a CSV file.
Files: totals.py
Interface: totals.py: read(path) returns (totals, skipped). totals is a dict of category to sum with 2 decimals, skipped is how many rows were unusable (a missing column or an amount that is no number). The file starts with a header line date,shop,category,amount.
Must be true:
- Food 5.10 and Food 4.90 give {'Food': 10.0}"""
SPEND = """import csv

def read(path):
    totals, skipped = {}, 0
    with open(path, encoding='utf-8', newline='') as file:
        for row in csv.DictReader(file):
            try:
                amount = float(row['amount'])
                category = row['category'].strip()
            except (TypeError, ValueError, KeyError, AttributeError):
                skipped += 1
                continue
            totals[category] = %s
    return {name: round(total, 2) for name, total in totals.items()}, skipped
"""
CLOCK = "function formatTime(seconds) {\n  const m = Math.floor(seconds / 60), s = seconds %% 60;\n  return %s;\n}"
MONEY = """def split(total, people):
    cents = round(total * 100)
    each, rest = divmod(cents, people)
    return [%s for n in range(people)]

def order_total(rows):
    return round(sum(%s for row in rows), 2)
"""
PAGER = """class Pager {
  constructor(items, size) { this.items = items; this.size = size; this.page = 1; }
  get pages() { return Math.max(1, %s); }
  next() { if (this.page < this.pages) this.page += 1; }
  back() { if (this.page > 1) this.page -= 1; }
  visible() { return this.items.slice(%s, this.page * this.size); }
}"""
DAYS = """from datetime import date

def days_between(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days

def next_birthday(born, today):
    born, today = date.fromisoformat(born), date.fromisoformat(today)
    this_year = born.replace(year=today.year)
    return str(this_year if this_year %s today else born.replace(year=today.year + 1))
"""
GOOD_PAGES = ("Math.ceil(this.items.length / this.size)", "(this.page - 1) * this.size")
QUESTIONS = [
    judge("moves", "test", SNAKE_STEP, "rules.js", SNAKE, "test('three moves to the right', () => { const g = new SnakeGame(20, 20); g.move(); g.move(); g.move(); assertEqual(g.snake[0].x, 9); assertEqual(g.snake[2].x, 7); });", "expected 9 but got 8", r"\b8\b"),
    judge("tail", "test", SNAKE_STEP, "rules.js", SNAKE, "test('the snake bites its tail', () => { const g = new SnakeGame(20, 20); g.snake = [{x: 5, y: 5}, {x: 6, y: 5}, {x: 6, y: 6}, {x: 5, y: 6}]; g.direction = 'down'; g.move(); assertEqual(g.gameOver, true); });", "expected true but got false"),
    judge("own body", "code", SNAKE_STEP, "rules.js", SNAKE.replace("this.snake.slice(0, -1)", "this.snake"), "test('the square that the tail leaves is free', () => { const g = new SnakeGame(20, 20); g.snake = [{x: 5, y: 5}, {x: 6, y: 5}, {x: 6, y: 6}, {x: 5, y: 6}]; g.direction = 'down'; g.move(); assertEqual(g.gameOver, false); });", "expected false but got true", r"tail|last|slice"),
    judge("lucky food", "test", SNAKE_STEP, "rules.js", SNAKE, "test('eats twice', () => { const g = new SnakeGame(20, 20); g.food = {x: 6, y: 5}; g.move(); assertEqual(g.score, 1); g.move(); assertEqual(g.score, 2); });", "expected 2 but got 1"),
    judge("no growth", "code", SNAKE_STEP, "rules.js", SNAKE.replace("this.score += 1; this.placeFood(); }\n    else this.snake.pop();", "this.score += 1; this.placeFood(); }\n    this.snake.pop();"), "test('food makes it longer', () => { const g = new SnakeGame(20, 20); g.food = {x: 6, y: 5}; g.move(); assertEqual(g.score, 1); assertEqual(g.snake.length, 4); });", "expected 4 but got 3", r"pop"),
    judge("clock sum", "test", CLOCK_STEP, "clock.js", CLOCK % "String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0')", "test('longer times', () => { assertEqual(formatTime(200), '03:20'); assertEqual(formatTime(515), '08:45'); });", "expected 08:45 but got 08:35", r"08:35"),
    judge("clock digits", "code", CLOCK_STEP, "clock.js", CLOCK % "String(m).padStart(2, '0') + ':' + s", "test('small times', () => { assertEqual(formatTime(9), '00:09'); });", "expected 00:09 but got 00:9", r"pad|two digits|zero"),
    judge("split", "code", PY_STEP, "money.py", MONEY % ("round(total / people, 2)", "row['price'] * row['quantity']"), "def test_split(self):\n    self.assertEqual(split(20, 6), [3.34, 3.34, 3.33, 3.33, 3.33, 3.33])", "AssertionError: Lists differ: [3.33, 3.33, 3.33, 3.33, 3.33, 3.33] != [3.34, 3.34, 3.33, 3.33, 3.33, 3.33]", r"rest|remain|cent"),
    judge("order sum", "test", PY_STEP, "money.py", MONEY % ("(each + (n < rest)) / 100", "row['price'] * row['quantity']"), "def test_order(self):\n    rows = [{'price': 2.5, 'quantity': 3}, {'price': 4.0, 'quantity': 2}, {'price': 1.25, 'quantity': 4}]\n    self.assertEqual(order_total(rows), 21.5)", "AssertionError: 20.5 != 21.5", r"20\.5"),
    judge("last page", "code", PAGE_STEP, "pages.js", PAGER % ("Math.floor(this.items.length / this.size)", GOOD_PAGES[1]), "test('the rest gets its own page', () => { const p = new Pager(Array(25).fill(0), 10); p.next(); p.next(); assertEqual(p.page, 3); assertEqual(p.visible().length, 5); });", "expected 3 but got 2", r"ceil|round(ed|ing)? up"),
    judge("leap year", "test", DAYS_STEP, "days.py", DAYS % ">=", "def test_february(self):\n    self.assertEqual(days_between('2024-02-27', '2024-03-02'), 3)", "AssertionError: 4 != 3", r"\b4\b"),
    judge("birthday today", "code", DAYS_STEP, "days.py", DAYS % ">", "def test_today(self):\n    self.assertEqual(next_birthday('1990-06-15', '2025-06-15'), '2025-06-15')", "AssertionError: '2026-06-15' != '2025-06-15'", r">="),
    review("two timers", r"clearInterval|interval|timer", SCORE_STEP, ("game.js", GAME.replace("function start() {\n  clearInterval(timer);", "function start() {")), ("index.html", HTML)),
    review("text best", r"string|text|number|numeric|compar", SCORE_STEP, ("game.js", GAME.replace("let best = Number(localStorage.getItem('best')) || 0;", "let best = localStorage.getItem('best') || '0';").replace("score > best", "String(score) > best")), ("index.html", HTML)),
    review("hit after the end", r"hit|click|after|over|timeLeft", SCORE_STEP, ("game.js", GAME.replace("  if (timeLeft <= 0) return;\n  score += 1;", "  score += 1;")), ("index.html", HTML)),
    review("two quick keys", r"quick|two|fast|before the next|between|twice|rapid|same tick|same move", KEYS_STEP, ("main.js", KEYS % ("", "if (wanted !== opposite[game.direction]) game.direction = wanted;", "")), ("rules.js", SNAKE)),
    review("never the edge", r"last|edge|never|width|- ?1|column|row", SNAKE_STEP, ("rules.js", SNAKE.replace("y < this.height; y++) for (let x = 0; x < this.width; x++)", "y < this.height - 1; y++) for (let x = 0; x < this.width - 1; x++)"))),
    review("lost sum", r"overwrit|replac|add|sum|previous|only the last|accumul", SPEND_STEP, ("totals.py", SPEND % "totals.get(category, 0) and amount or amount")),
    review("good game", "", SCORE_STEP, ("game.js", GAME), ("index.html", HTML)),
    review("good keys", "", KEYS_STEP, ("main.js", KEYS % ("let next = 'right';", "if (wanted !== opposite[game.direction]) next = wanted;", "game.direction = next;\n  ")), ("rules.js", SNAKE)),
    review("good totals", "", SPEND_STEP, ("totals.py", SPEND % "totals.get(category, 0) + amount")),
    review("good pages", "", PAGE_STEP, ("pages.js", PAGER % GOOD_PAGES)),
]


WORK = {"judge_test": "work: first of all, your working out, as 4 to 12 short lines: what the interface says, then every line of the test with its real numbers, then what the code does. The other fields follow from it.",
        "review_code": "work: first of all, your working out: for each of the points 1 to 8 one or two short lines with real values, starting with the number of the point. For point 6 every event in every state. The other fields follow from it."}


def in_the_answer(question):
    """The same question with the reasoning as a field of the answer, for a model that does not think first. Returns (extra text for the prompt, shape)."""
    shape = {"judge_test": JUDGED, "review_code": REVIEW}[question["role"]]
    fields = {k: v for k, v in shape["properties"].items() if k != "traced"}
    lines = {"type": "array", "items": TEXT, "minItems": 4 if question["role"] == "judge_test" else 8, "maxItems": 16}
    return f"\n\nBefore the other fields:\n- {WORK[question['role']]}", obj(work=lines, **fields)


def run_proofs(question, answer, again):
    """As in a real job: every reported bug is tried out, and one that is not there is dropped. Returns what happened to each."""
    from harness import sandbox
    from harness.engine import TestKeeper, sort_out
    from harness.files import Workspace
    from harness.testing import try_proof
    name, told = "exam-" + uuid.uuid4().hex[:8], []
    folder = config.PROJECTS_DIR / f"_{name}"
    folder.mkdir()
    try:
        sandbox.share(folder, sandbox.sid_text(name), "edit")
        for file, code in question["files"]:
            (folder / file).write_text(code, "utf-8", newline="\n")
        keeper, names = TestKeeper(name, Workspace(folder), name), [f for f, _ in question["files"]]
        header = "" if names[0].endswith(".py") else "// page: index.html" if "index.html" in names else f"// load: {', '.join(names)}"

        def look(proof):
            result, why = try_proof(keeper, proof, header)
            told.append({"result": result, "why": why[:300], "proof": proof})
            return result, why

        def once_more(text):
            told.append({"result": "asked again", **again(text)})
            return told[-1]
        answer["problems"], answer["cleared"] = sort_out(answer["problems"], look, once_more)
    finally:
        shutil.rmtree(config.JOBS_DIR / name, ignore_errors=True)
        shutil.rmtree(folder, ignore_errors=True)
    return told


def mark(question, answer):
    """(right or not, why)."""
    if question["role"] == "judge_test":
        said = answer["corrected_test"] if answer["wrong"] == "test" else f"{answer['hint']} {answer['reason']}"
        if answer["wrong"] != question["right"]:
            return False, f"said {answer['wrong']}: {answer['reason'][:200]}"
        return bool(re.search(question["wants"], said, re.I)), f"right verdict, {said[:200]!r}"
    problems = " / ".join(f"{p['wrong']} FIX {p['fix']}" for p in answer["problems"])
    if question["right"]:
        return bool(problems and re.search(question["right"], problems, re.I)), f"{len(answer['problems'])} problems: {problems[:260]}"
    return not problems, problems[:260] or "nothing, as it should be"


def main():
    budget, word, message, seed = int(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "", os.environ.get("MESSAGE", ""), int(os.environ.get("SEED", 1))
    label = os.environ.get("LABEL", f"{budget}{' +message' if message else ''}")
    if message:
        config.WRAP_UP = message
    models, rows = ModelManager(), []
    models.load(config.PLANNER)
    try:
        for q in [q for q in QUESTIONS if word in q["name"]]:
            more, shape = ("", q["shape"]) if budget else in_the_answer(q)
            reply = models.chat([{"role": "system", "content": prompt(q["role"] + os.environ.get("NEW", "")) + more}, {"role": "user", "content": q["text"]}], thinking=budget > 0, steady=True, budget=budget, schema=shape, max_tokens=2500, extra={"seed": seed}, enough=enough(q["role"]) if os.environ.get("ENOUGH") else None)
            proofs = []
            try:
                answer, proofs = json.loads(reply.text), []
                before = mark(q, answer)[0]
                if q["role"] == "review_code":
                    again = lambda text: json.loads(models.chat([{"role": "system", "content": prompt("prove")}, {"role": "user", "content": f"{q['text']}\n\n{text}"}], thinking=True, budget=config.THINKING_BUDGETS["prove"], schema=PROOF_AGAIN, max_tokens=1500, extra={"seed": seed}).text)
                    proofs = run_proofs(q, answer, again)
                good, why = mark(q, answer)
                if proofs:
                    why = f"[{'right' if before else 'wrong'} before the proofs: {', '.join(p['result'] for p in proofs)}] {why}"
            except (ValueError, KeyError) as error:
                good, why = False, f"broken answer: {error}"
            rows.append((q["name"], good, reply.seconds, reply.tokens))
            print(f"{'ok   ' if good else 'WRONG'} {q['name']:26} {reply.seconds:4.0f} s {reply.tokens:5} tokens{f" (ended at {reply.settled})" if reply.settled else ""}  {why}")
            with (config.LOGS_DIR / "exam.jsonl").open("a", encoding="utf-8") as file:
                file.write(json.dumps({"label": label, "seed": seed, "budget": budget, "name": q["name"], "good": good, "seconds": reply.seconds, "tokens": reply.tokens, "why": why, "proofs": proofs, "reply": reply.text, "thinking": reply.thinking, "time": time.time()}) + "\n")
    finally:
        models.unload()
    print(f"{label}: {sum(r[1] for r in rows)} of {len(rows)} right, {sum(r[2] for r in rows) / max(1, len(rows)):.0f} s and {sum(r[3] for r in rows) // max(1, len(rows))} tokens each")


if __name__ == "__main__":
    main()
