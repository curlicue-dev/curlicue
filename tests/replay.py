"""Asks the planner questions from earlier real jobs again, to see whether a faster way gives the same answers.

Usage: python tests/replay.py judge_test 1000 773 822      these stored calls again, with a thinking budget of 1,000
       python tests/replay.py pair 3000 3394+3397          two judgements of one step in one call
       python tests/replay.py code 2500 3365 4272 --model <key>      a coding request: can the agent read the command in the reply?
The numbers are ids in the events table of real-job-tests.db. Nothing is changed there.
"""
import json, re, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import config
from harness.commands import CommandError, finished, parse
from harness.context import prompt
from harness.engine import CODE_REVIEW, JUDGED, JUDGED_MANY, TEST_PROBLEMS
from harness.models import ModelManager
from harness.planner import TEXT, TEXTS, obj

SHAPES = {"judge_test": JUDGED, "audit_tests": TEST_PROBLEMS,
          "review_code": CODE_REVIEW}


def stored(number):
    db = sqlite3.connect(f"file:{(config.DATA_DIR / 'real-job-tests.db').as_posix()}?mode=ro", uri=True)
    return json.loads(db.execute("select data from events where id=?", (number,)).fetchone()[0])


def short(role, answer):
    if role == "judge_test":
        return f"{answer['wrong'].upper()}: {answer['reason'][:420]}" + (f"\n        NEW TEST {answer['corrected_test'][:700]!r}" if answer["wrong"] == "test" else f"\n        HINT {answer['hint'][:250]}")
    if role == "audit_tests":
        return answer["verdict"] + "".join(f"\n        - {p['test']}: {p['wrong'][:260]}" for p in answer["problems"])
    return f"{len(answer['problems'])} problems" + "".join(f"\n        - {p['file']}: {p['wrong'][:260]} FIX {p['fix'][:160]}" for p in answer["problems"])


def code(models, budget, picks):
    for pick in picks:
        call = stored(int(pick))
        reply = models.chat([{"role": "system", "content": call["system"]}, {"role": "user", "content": call["asked"]}], thinking=True, budget=budget, on_text=finished)
        try:
            command = parse(reply.text, complete=reply.finish == "stop")
            said = command.short() if command else "NO COMMAND"
        except CommandError as error:
            command, said = None, f"BROKEN {str(error)[:150]}"
        print(f"{pick}  {reply.seconds:4.0f} s, {reply.tokens} tokens, {reply.speed}/s, {reply.finish}  {said}")
        if command and command.name == "edit":
            there = command.values["find"].strip() in call["asked"]
            print(f"      its <find> is {'' if there else 'NOT '}in the request, new text {len(command.values['replace'])} letters")
        elif not command:
            print("      " + repr(reply.text[:300]))


def main():
    words = sys.argv[1:]
    key = words.pop(words.index("--model") + 1) if "--model" in words else config.PLANNER
    role, budget, picks = words[0], int(words[1]), [w for w in words[2:] if w != "--model"]
    models = ModelManager()
    models.load(key)
    if role == "code":
        try:
            return code(models, budget, picks)
        finally:
            models.unload()
    seconds = {"before": 0, "now": 0}
    try:
        for pick in picks:
            calls = [stored(int(n)) for n in pick.split("+")]
            kind = "judge_test" if role == "pair" else role
            print(f"\n=== {pick}")
            for call in calls:
                seconds["before"] += call["seconds"]
                print(f"  BEFORE {call['seconds']:4.0f} s, {call['tokens']} tokens  {short(kind, json.loads(call['reply']))}")
            text, shape = calls[0]["asked"], SHAPES[kind]
            system = calls[0]["system"]
            if role == "pair":
                parts = [re.search(r"\n\nTHE TEST\n(.*)", c["asked"], re.S)[1] for c in calls]
                about = calls[-1]["asked"].split("\n\nTHE TEST\n")[0]
                text = about + "".join(f"\n\nTEST {n}\n{p}" for n, p in enumerate(parts, 1)) + "\n\n" + prompt("judge_many")
                shape = JUDGED_MANY
            reply = models.chat([{"role": "system", "content": system}, {"role": "user", "content": text}], thinking=True, budget=budget, schema=shape, max_tokens=3500)
            seconds["now"] += reply.seconds
            try:
                answer = json.loads(reply.text)
            except ValueError:
                print(f"  NOW BROKEN {reply.finish} {reply.seconds} s {reply.text[-200:]!r}")
                continue
            for one in answer["tests"] if role == "pair" else [answer]:
                print(f"  NOW    {reply.seconds:4.0f} s, {reply.tokens} tokens  {short(kind, one)}")
        print(f"\nTOTAL before {seconds['before']:.0f} s, now {seconds['now']:.0f} s")
    finally:
        models.unload()


main()
