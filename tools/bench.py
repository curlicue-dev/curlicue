"""Tests linked models from a terminal, with the same tests as Models > Tests. Close Curlicue first: only one of them can use the graphics card.
    py -3.13 tools/bench.py                                     the linked models, and what is known about them
    py -3.13 tools/bench.py KEY [KEY ...] [--test quick|code|quiz|context|tune|examcode|exammaths] [--length short|medium|long] [--times 3]
    py -3.13 tools/bench.py --strata KEY                        links that model a second time, run by Strata
    py -3.13 tools/bench.py --link FILE.gguf                    links a model file
Results are kept where the app finds them, and --times shows every run."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402
from harness import contexts                                # noqa: E402
from harness.files import CommandError                      # noqa: E402
from harness.shop import Shop                               # noqa: E402
from harness.workshop import Workshop                       # noqa: E402


def line(found):
    """What is worth knowing of one result, in one line."""
    said = []
    if q := found.get("quick"):
        said.append(f"reads {q['reading']}, writes {q['writing']}, thinks {q['thinking'] or '-'}, edits {q['editing']} tokens/s; {q['right']} of {q['of']} right; loaded in {q['loading']} s; {q['free']} MB free")
    for name in ("code", "quiz"):
        if rows := (found.get(name) or {}).get("rows"):
            said.append(f"{name} {sum(bool(r.get('passed_on') or r.get('right')) for r in rows)} of {len(rows)}")
    if limit := found.get("limit"):
        said.append(f"holds {limit['most']} tokens, finds everything up to {limit['clear']}")
    for name, exam in (found.get("exams") or {}).items():
        said.append(f"{name} {exam['scores'][0]['percent']}% of {exam['asked']}")
    return "; ".join(said) or "not tested yet"


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("keys", nargs="*")
    ask.add_argument("--test", default="quick", choices=("quick", "code", "quiz", "context", "tune", "examcode", "exammaths"))
    ask.add_argument("--length", default="medium", choices=("short", "medium", "long"))
    ask.add_argument("--times", type=int, default=1)
    ask.add_argument("--strata")
    ask.add_argument("--link")
    want, shop = ask.parse_args(), Shop()
    try:
        if want.strata or want.link:
            print("linked as", shop.with_strata(want.strata) if want.strata else shop.link(want.link))
            return 0
        room, bad = Workshop(), 0
        contexts.tested = lambda key: room.results.get(key, {}).get("limit")
        if not want.keys:
            for key, m in ({} if config.NO_MODELS else config.MODELS).items():
                print(f"{key}\n    {m.name}, {m.engine or 'llama.cpp'}, {m.context} tokens, {m.path}\n    {line(room.results.get(key, {}))}")
            return 0
        for turn in range(want.times):                           # A B A B, so that a warm computer is unfair to nobody
            for key in want.keys:
                print(f"{key}, {want.test}, run {turn + 1} of {want.times} ...", flush=True)
                room.start(key, want.test, want.length)
                before = ""
                while room.working:
                    if room.status and room.status != before:
                        before = room.status
                        print("   ", before, flush=True)
                    time.sleep(0.3)
                room.models.unload()
                problem = room.now.get("problem")
                bad += bool(problem)
                print("  ", f"PROBLEM: {problem}" if problem else line(room.now if want.test == "quick" else room.results.get(key, {})))
                if better := room.now.get("better"):
                    print("   better settings:", json.dumps(better, ensure_ascii=False))
        return 1 if bad else 0
    except CommandError as error:
        print(error)
        return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
