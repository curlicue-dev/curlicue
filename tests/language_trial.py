"""Gives a model the same 10 small tasks in five languages, inside the sandbox (PLAN.md section 11).

Each task gets one try and, if that fails, one repair with the error message. Results are saved after every task,
so it can be stopped and started again. Usage: python tests/language_trial.py [language ...] [--model <key>] | --check
Add --hard for 8 harder tasks, --think to think before the first try too, --budget 6000 for more thinking, --minutes 8 to begin no new task after 8 minutes (run it again to go on),
and --tag word to keep an earlier result and start a new one. --cache q4_0 tries another size for what the model remembers of the text. Every solution is saved in the results.
"""
import json
from dataclasses import replace
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config                                               # noqa: E402
from harness import monitor, sandbox                         # noqa: E402
from harness.exercises import HARD, NAMES, TASKS, code_in, instructions, try_out      # noqa: E402

MODEL = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else config.CODER
HARDER = "--hard" in sys.argv
THINK = "--think" in sys.argv                               # as in a real job: whoever takes over a failing step thinks first
BUDGET = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else None      # thinking tokens
MINUTES = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 1e9
AGAIN = "-" + sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else ""
RESULTS = config.AI_DIR / "benchmarks" / (f"language-trial-{MODEL}{'-hard' if HARDER else ''}{'-think' if THINK else ''}{AGAIN}.json")
FOLDER = config.PROJECTS_DIR / "_language-trial"


if HARDER:
    TASKS = HARD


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
                    passed, problem = try_out(language, code_in(reply.text), cases, answers, FOLDER, "language-trial")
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
            print(language, "right:", try_out(language, code, tricky, tricky, FOLDER, "language-trial"), "wrong:", try_out(language, code, tricky[:1], ["no"], FOLDER, "language-trial"), "broken:", try_out(language, "%%%", tricky[:1], ["x"], FOLDER, "language-trial")[0])
    else:
        main()
