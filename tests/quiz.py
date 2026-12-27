"""How much does a model know by itself? 48 short questions with one right answer, and 6 about things that do not exist (it should say so).
python tests/quiz.py --model <key> [--tag x]     Results: benchmarks\\quiz-<model>.json in the AI folder, saved after every question; run again to go on."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402
from harness import monitor                                 # noqa: E402
from harness.models import ModelManager                     # noqa: E402
MODEL = sys.argv[sys.argv.index("--model") + 1]
TAG = "-" + sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else ""
FILE = config.AI_DIR / "benchmarks" / f"quiz-{MODEL}{TAG}.json"
from harness.knowledge import ASK, HOW, UNSURE             # noqa: E402
def main():
    rows = json.loads(FILE.read_text("utf-8")) if FILE.exists() else {}
    least, models = [monitor.free_mb()], ModelManager(lambda *_: least.append(min(least.pop(), monitor.free_mb())))
    try:
        for kind, question, right in ASK:
            if question in rows: continue
            models.load(MODEL); began = time.monotonic()
            reply = models.chat([{"role": "system", "content": HOW}, {"role": "user", "content": question}], thinking=False, max_tokens=120)
            text = reply.text.strip(); good = bool(re.search(right or UNSURE, text, re.I))
            rows[question] = {"kind": kind, "good": good, "answer": text[:300], "seconds": round(time.monotonic() - began, 1)}; FILE.write_text(json.dumps(rows, indent=1, ensure_ascii=False), "utf-8")
            if not good: print(f"WRONG  {question}  ->  {text[:150]!r}")
    finally:
        models.unload(); print(f"Lowest free memory: {least[0]} MB")
    kinds = {}
    for r in rows.values(): kinds.setdefault(r["kind"], []).append(r["good"])
    print(f"{MODEL}: " + ", ".join(f"{k} {sum(v)} of {len(v)}" for k, v in kinds.items()) + f"; {sum(r['seconds'] for r in rows.values()):.0f} s")
main()
