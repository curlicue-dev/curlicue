"""Does a model still find exact details in a long text? python tests/detail_trial.py <model> q8_0 q4_0 [--lines 700]
Makes one long text of settings, code and events with a fixed seed, asks for 24 exact details, temperature 0, and prints every wrong answer. Similar names are there on purpose."""
import json
import random
import re
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness.models import ModelManager                     # noqa: E402

KEY, KINDS = sys.argv[1], [a for a in sys.argv[2:] if re.match(r"(q\d|f16|bf16)", a)]
LINES = int(sys.argv[sys.argv.index("--lines") + 1]) if "--lines" in sys.argv else 700
dice = random.Random(41)
AREAS, THINGS = ["cache", "login", "export", "mirror", "queue", "report", "backup", "search"], ["limit", "delay", "size", "port", "count", "depth", "retry", "width"]
WHO = ["Mara", "Marla", "Jonas", "Jona", "Petra", "Peter", "Elin", "Elina"]


def build():
    """The text, and the questions with their answers."""
    lines, asked, used = [], [], set()
    while len(lines) < LINES:
        kind = dice.randrange(3)
        if kind == 0:
            name = f"{dice.choice(AREAS)}_{dice.choice(THINGS)}_{dice.randrange(10, 99)}"
            value, question = str(dice.randrange(1000, 99999)), f"What is the value of {name}?"
            line = f"{name} = {value}"
        elif kind == 1:
            name, value = f"{dice.choice(AREAS)}{dice.choice(THINGS).title()}{dice.randrange(10, 99)}", f"{dice.choice(AREAS)}_{dice.choice(THINGS)}_{dice.randrange(100, 999)}"
            line, question = f"def {name}(x): return {value}(x, {dice.randrange(2, 90)})", f"Which function does {name} call?"
        else:
            name, value = f"T{dice.randrange(1000, 9999)}", dice.choice(WHO)
            line, question = f"Ticket {name}: closed by {value} after {dice.randrange(2, 90)} days", f"Who closed ticket {name}?"
        if name in used:
            continue
        used.add(name)
        lines.append(line)
        asked.append((question, value, len(lines)))
    step = LINES // 24
    return "\n".join(lines), [asked[i * step + dice.randrange(step)] for i in range(24)]


text, questions = build()
dice.shuffle(questions)
order = "\n".join(f"{i + 1}. {q}" for i, (q, _, _) in enumerate(questions))
for kind in KINDS:
    models = ModelManager(lambda *_: None)
    model = models.catalogue[KEY]
    models.catalogue = {KEY: replace(model, flags=tuple(kind if i and model.flags[i - 1] in ("-ctk", "-ctv") else f for i, f in enumerate(model.flags)))}
    try:
        models.load(KEY)
        begun = time.time()
        reply = models.chat([{"role": "user", "content": f"{text}\n\nAnswer from the text above. One line for each: the number, a colon, and only the exact value or name.\n{order}"}], temperature=0, max_tokens=900)
        said = dict(re.findall(r"^\s*(\d+)\s*[:.)]\s*(.+?)\s*$", reply.text, re.M))
        wrong = [(q, want, said.get(str(i + 1), "nothing"), line) for i, (q, want, line) in enumerate(questions) if said.get(str(i + 1), "").strip("` .") != want]
        print(f"{KEY} {kind}: {24 - len(wrong)} of 24 right, {reply.prompt_tokens} tokens read, {time.time() - begun:.0f} s, {reply.speed} tokens/s")
        for q, want, got, line in wrong:
            print(f"    line {line}: {q} {want}, it said {got[:60]}")
    finally:
        models.unload()
