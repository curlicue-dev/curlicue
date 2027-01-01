"""A pretend model that replays scripted replies, for tests and for the Demo button.

Everything else is real: the engine, the sandbox, the tests and the browser all do their normal work.
"""
import json
import struct
import time
import zlib
from pathlib import Path

import config
from harness.commands import finished
from harness.models import Reply, Stopped

LOGIC = '''// The rules of Snake. No drawing here.
class Game {
  constructor(width, height, random = Math.random) {
    this.width = width;
    this.height = height;
    this.random = random;
    this.reset();
  }

  reset() {
    const x = Math.floor(this.width / 2), y = Math.floor(this.height / 2);
    this.snake = [{ x, y }, { x: x - 1, y }, { x: x - 2, y }];
    this.direction = { x: 1, y: 0 };
    this.score = 0;
    this.over = false;
    this.placeFood();
  }

  placeFood() {
    const free = [];
    for (let y = 0; y < this.height; y++)
      for (let x = 0; x < this.width; x++)
        if (!this.snake.some((part) => part.x === x && part.y === y)) free.push({ x, y });
    this.food = free[Math.floor(this.random() * free.length)];
  }

  turn(x, y) {
    if (x === -this.direction.x && y === -this.direction.y) return;
    this.direction = { x, y };
  }

  step() {
    if (this.over) return;
    const head = { x: this.snake[0].x + this.direction.x, y: this.snake[0].y + this.direction.y };
    const hitWall = head.x < 0 || head.y < 0 || head.x >= this.width || head.y >= this.height;
    if (hitWall || this.snake.some((part) => part.x === head.x && part.y === head.y)) {
      this.over = true;
      return;
    }
    this.snake.unshift(head);
    if (head.x === this.food.x && head.y === this.food.y) {
      this.score += 1;
      this.placeFood();
    } else {
      this.snake.pop();
    }
  }
}'''
BUGGY = LOGIC.replace("      this.score += 1;\n", "      this.score += 1;\n      this.snake.pop();\n")
LOGIC_TESTS = '''// load: game.js
const make = () => new Game(10, 8, () => 0);

test("starts in the middle with three parts", () => {
  const game = make();
  assertEqual(game.snake, [{ x: 5, y: 4 }, { x: 4, y: 4 }, { x: 3, y: 4 }]);
  assertEqual(game.score, 0);
});

test("moves one square", () => {
  const game = make();
  game.step();
  assertEqual(game.snake, [{ x: 6, y: 4 }, { x: 5, y: 4 }, { x: 4, y: 4 }]);
});

test("eating grows the snake and adds a point", () => {
  const game = make();
  game.food = { x: 6, y: 4 };
  game.step();
  assertEqual(game.snake.length, 4);
  assertEqual(game.score, 1);
});

test("food never lands on the snake", () => {
  const game = make();
  assert(!game.snake.some((part) => part.x === game.food.x && part.y === game.food.y));
});

test("cannot turn straight back", () => {
  const game = make();
  game.turn(-1, 0);
  game.step();
  assertEqual(game.snake[0], { x: 6, y: 4 });
});

test("hitting a wall ends the game", () => {
  const game = make();
  for (let i = 0; i < 4; i++) game.step();
  assertEqual(game.over, false);
  game.step();
  assertEqual(game.over, true);
});'''
PAGE = '''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Snake</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main>
    <h1>Snake</h1>
    <p>Score <b id="score">0</b></p>
    <canvas id="board" width="480" height="384"></canvas>
    <p id="message">Press Start, then steer with the arrow keys.</p>
    <button id="start">Start</button>
  </main>
  <script src="game.js"></script>
  <script src="main.js"></script>
</body>
</html>'''
STYLE = '''body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #1f1e1b; color: #f4efe6; font: 17px system-ui; }
main { text-align: center; }
h1 { margin: 0; letter-spacing: 1px; }
p { margin: 8px; }
canvas { border-radius: 14px; background: #2b2a26; box-shadow: 0 12px 40px #0008; }
button { border: 0; border-radius: 10px; padding: 10px 26px; font: inherit; background: #d97757; color: #fff; cursor: pointer; }'''
MAIN = '''// Draws the game and listens to the keyboard.
const SIZE = 24;
const board = document.getElementById("board");
const pen = board.getContext("2d");
const game = new Game(board.width / SIZE, board.height / SIZE);
let timer = null;

function square(spot, colour) {
  pen.fillStyle = colour;
  pen.beginPath();
  pen.roundRect(spot.x * SIZE + 2, spot.y * SIZE + 2, SIZE - 4, SIZE - 4, 6);
  pen.fill();
}

function draw() {
  pen.clearRect(0, 0, board.width, board.height);
  square(game.food, "#e5645a");
  game.snake.forEach((part, index) => square(part, index ? "#7fb069" : "#a7d08c"));
  document.getElementById("score").textContent = game.score;
}

function tick() {
  game.step();
  draw();
  if (game.over) {
    clearInterval(timer);
    timer = null;
    document.getElementById("message").textContent = "Game over. Press Start to play again.";
  }
}

function start() {
  clearInterval(timer);
  game.reset();
  document.getElementById("message").textContent = "Eat the red squares.";
  timer = setInterval(tick, 120);
  draw();
}

const TURNS = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] };
document.addEventListener("keydown", (event) => {
  if (!TURNS[event.key]) return;
  event.preventDefault();
  game.turn(...TURNS[event.key]);
});
document.getElementById("start").addEventListener("click", start);
draw();'''
PAGE_TESTS = '''// page: index.html
test("shows a score of zero", () => assertEqual(document.querySelector("#score").textContent, "0"));

test("the start button starts the game", async () => {
  click("#start");
  const before = game.snake[0].x;
  await wait(400);
  assert(game.snake[0].x > before, "the snake should be moving right");
});

test("arrow keys steer", () => {
  click("#start");
  pressKey("ArrowUp");
  assertEqual(game.direction, { x: 0, y: -1 });
});'''


def write(path, body):
    return f'<write path="{path}">\n{body}\n</write>'


STEPS = [
    {"title": "Game rules", "goal": "Make game.js with a Game class that holds the rules of Snake: moving, eating, growing and crashing. No drawing.",
     "files": ["game.js"], "depends": [], "role": "code", "test": "page",
     "interface": "game.js defines class Game(width, height, random) with step(), turn(x, y), reset(), snake (array of {x, y}, head first), food {x, y}, direction, score, over.",
     "must": ["The snake starts in the middle with three parts", "Eating food makes it one longer and adds a point",
              "Hitting a wall ends the game", "It cannot turn straight back"], "big": False},
    {"title": "Page and controls", "goal": "Make the page that draws the game on a canvas, with a score, a Start button and arrow key controls.",
     "files": ["index.html", "style.css", "main.js"], "depends": [1], "role": "code", "test": "page",
     "interface": "index.html has #board, #score, #message and #start. main.js makes a global game from the Game class.",
     "must": ["The score starts at 0", "Start makes the snake move", "Arrow keys steer the snake"], "big": False},
]
NOTHING = {"steps": [], "fixes": []}


class FakeModels:
    """Same methods as ModelManager. `delay` is seconds per word, 0 for tests."""

    def __init__(self, on_event=lambda kind, data: None, delay=0.0, scripts=None):
        self.on_event, self.delay = on_event, delay
        self.key, self.swaps, self.calls = None, 0, []
        self.scripts = scripts or {}                             # {role: reply, list of replies or function}

    def load(self, key, stop=None):
        if self.key == key:
            return
        for progress in (0.2, 0.5, 0.8) if self.delay else ():
            self.on_event("model", {"state": "loading", "model": key, "progress": progress})
            time.sleep(0.35)
        self.key, self.swaps = key, self.swaps + 1
        self.on_event("model", {"state": "ready", "model": key, "seconds": 1, "swaps": self.swaps, "context": config.MODELS[key].context})

    def unload(self):
        if self.key:
            self.key = None
            self.on_event("model", {"state": "empty", "model": None})

    def forget(self, chat):
        pass

    def count_tokens(self, messages, thinking=False):
        return sum(len(str(m["content"])) for m in messages) // 4

    @staticmethod
    def images_ready():
        return True

    def make_image(self, prompt, output, width=512, height=512, seed=-1, stop=None, extra=(), **_):
        self.unload()
        for step in range(1, 9) if self.delay else ():
            self.on_event("model", {"state": "drawing", "model": config.PICTURES, "step": step, "steps": 8, "seconds": step})
            time.sleep(0.3)
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        rows = b"".join(b"\0" + bytes(v for x in range(128) for v in (217 - y // 2, 90 + x // 2, 87 + y)) for y in range(128))
        chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        Path(output).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 128, 128, 8, 2, 0, 0, 0)) +
                                 chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
        return {"path": str(output), "width": 128, "height": 128, "seconds": 2.4}

    # ------------------------------------------------------------ replies
    def chat(self, messages, thinking=False, stop=None, on_text=None, role=None, title=None, **_):
        self.calls.append((role, self.key))
        text = self._reply(role, messages, title)
        if not isinstance(text, str):
            text = json.dumps(text)
        thoughts = "Let me think about what this step needs. The interface names are fixed, so I will follow them exactly." if thinking else ""
        started, words = time.monotonic(), 0
        for part, full in (("thinking", thoughts), ("reply", text)):
            position = 0
            while position < len(full):
                if stop is not None and stop.is_set():
                    raise Stopped()
                piece = full[position:position + 14]
                position += 14
                words += 4
                self.on_event("stream", {"part": part, "text": piece})
                if self.delay:
                    time.sleep(self.delay)
                    self.on_event("speed", {"tokens": words, "speed": round(words / (time.monotonic() - started), 1),
                                            "context_used": self.count_tokens(messages) + words, "context": config.MODELS[self.key].context})
                if part == "reply" and on_text and on_text(full[:position]):
                    full = full[:position]
                    text = full
        seconds = time.monotonic() - started
        return Reply(text, thoughts, "stop", self.count_tokens(messages), words, round(seconds, 1), round(words / max(seconds, 0.01), 1))

    def _reply(self, role, messages, title):
        script = self.scripts.get(role)
        if callable(script):
            return script(messages, title)
        if isinstance(script, list) and script:
            return script.pop(0)
        if script and not isinstance(script, list):
            return script
        return getattr(self, "_" + role)(messages, title)

    def _understand(self, *_):
        return {"title": "Snake", "brief": "A Snake game that runs in a web page. The player steers with the arrow keys, eats food to grow and score, "
                "and loses by hitting a wall or the snake itself. A Start button begins and restarts the game.",
                "assumptions": ["It runs in a web page, so it needs nothing installed", "The board is 20 by 16 squares"],
                "questions": [{"question": "Should the snake pass through walls?", "default": "Hitting a wall ends the game", "why": "It changes the difficulty"}]}

    def _assumptions(self, *_):
        return {"against": []}

    def _filter_question(self, *_):
        return {"ask": False, "reason": "There is a normal default", "default": "Hitting a wall ends the game"}

    def _plan(self, *_):
        return {"steps": STEPS}

    def _split(self, *_):
        return NOTHING

    def _refine(self, *_):
        return NOTHING

    def _check_plan(self, *_):
        return {"problems": [], "steps": []}

    def _review_plan(self, *_):
        return {"verdict": "approve", "reasons": ["Small and clear"], "remove": []}

    def _write_tests(self, messages, title):
        name = messages[0]["content"].rpartition('<write path="')[2].split('"')[0]
        return write(name, LOGIC_TESTS if title == STEPS[0]["title"] else PAGE_TESTS)

    def _audit_tests(self, *_):
        return {"verdict": "ok", "problems": []}

    def _code(self, messages, title):
        turn = sum(m["role"] == "assistant" for m in messages)
        first = [write("game.js", BUGGY), "<test/>", '<edit path="game.js">\n<find>\n      this.score += 1;\n      this.snake.pop();\n</find>\n<replace>\n      this.score += 1;\n</replace>\n</edit>',
                 "<test/>", "<done>\nMade the Game class with moving, eating, growing and crashing.\n</done>"]
        second = [write("index.html", PAGE), write("style.css", STYLE), write("main.js", MAIN), "<test/>",
                  '<open_page path="index.html" keys="Up,Right"/>', "<done>\nMade the page, the drawing and the controls.\n</done>"]
        script = first if title == STEPS[0]["title"] else second
        return script[min(turn, len(script) - 1)]

    def _review_code(self, *_):
        return {"traced": ["Food at 3,7 is drawn at 3,7."], "events": [], "problems": []}

    def _look(self, *_):
        return {"seen": "A dark page with the title Snake, a score, a board with a green snake and red food, and an orange Start button.",
                "verdict": "ok", "problems": []}

    def _message(self, *_):
        return {"reply": "Thanks, I will keep that in mind for the steps that are left.", "note": "", "steps": []}

    def _replan(self, *_):
        return {"cause": "The approach was too complicated.", "action": "new_approach", "approach": "Do it in a simpler way.", "interface": "", "must": [], "steps": []}

    def _judge(self, *_):
        return {"right": "test", "reason": "The test follows the step.", "instructions": "Check the order of the moves."}

    def _judge_test(self, *_):
        one = {"expected": "The code should do what the step says.", "wrong": "code", "reason": "The test follows the step.", "corrected_test": "", "hint": "Check the order of the moves."}
        return {**one, "tests": [{"name": "", **one}] * 3}       # it may be asked about several tests at once

    def _answer(self, *_):
        return {"can_decide": True, "answer": "Use the simplest option."}

    def _image_prompt(self, *_):
        return {"prompt": "A friendly green snake curled around a red apple, flat illustration, warm evening light", "width": 512, "height": 512}

    def _image_check(self, *_):
        return {"seen": "A warm gradient.", "score": 8, "problems": [], "better_prompt": ""}

    def _progress(self, *_):
        return "Some files are written. The tests still need to pass."

    def _choose_files(self, *_):
        return {"files": [], "search": []}

    def _describe_files(self, *_):
        return {"files": []}

    def _judge_own_test(self, *_):
        return {"expected": "The old result.", "asked": "nothing", "verdict": "broken", "reason": "Nobody asked for this to change.", "corrected_test": ""}

    def _judge_old_test(self, *_):
        return {"expected": "The old result.", "asked": "nothing", "verdict": "broken", "reason": "Nobody asked for this to change.", "corrected_test": ""}

    def _final_check(self, *_):
        return {"summary": "A Snake game that runs in your browser. Open index.html, press Start and steer with the arrow keys.",
                "works": ["Steering with the arrow keys", "Eating, growing and scoring", "Game over and restart"], "missing": [], "run": "index.html", "fixes": []}
