"""Official tests, which others use too: the questions come from their makers' own pages, unchanged, and are checked by their rules. Nothing of them is part of this app: they are fetched once, when somebody starts one.

The questions come in one shuffled order that is always the same. So wherever a test is stopped, what is done is a fair sample, and the whole can be estimated from it.
"""
import gzip
import hashlib
import json
import math
import random
import re
import secrets
import urllib.request

import config
from harness import sandbox, trust
from harness.exercises import code_in
from harness.files import CommandError

CODE, MATHS = "examcode", "exammaths"
EXAMS = {
    CODE: {"name": "HumanEval", "many": 164, "page": "https://github.com/openai/human-eval", "files": {
        "HumanEval.jsonl.gz": ("https://raw.githubusercontent.com/openai/human-eval/b9453e8f1865df0a0057a1383767caa400acfbcf/data/HumanEval.jsonl.gz", "b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef"),
        "HumanEvalPlus.jsonl.gz": ("https://github.com/evalplus/humanevalplus_release/releases/download/v0.1.10/HumanEvalPlus-OriginFmt.jsonl.gz", "daa7661c8189924068069b0872a440b491edb60f8bdf431d5957adc88d18bae5")}},
    MATHS: {"name": "GSM8K", "many": 1319, "page": "https://github.com/openai/grade-school-math", "files": {
        "gsm8k-test.jsonl": ("https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/test.jsonl", "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14")}},
}
SAMPLE = 50
KEPT = 30                            # wrong answers that are kept to read
# The words that EvalPlus uses for models that chat, and the way most people ask GSM8K without examples
ASK = {CODE: "Please provide a self-contained Python script that solves the following problem in a markdown code block:\n```python\n%s\n```\n",
       MATHS: "%s\n\nThink step by step, and end with a line that has only #### and the number."}
# The stricter tests use one thing of numpy, and the sandbox has none
CLOSE = """class np:
    ndarray, float64, float32 = (), float, float
    @staticmethod
    def allclose(a, b, rtol=1e-07, atol=0):
        if isinstance(b, (list, tuple)):
            return isinstance(a, (list, tuple)) and len(a) == len(b) and all(np.allclose(x, y, rtol, atol) for x, y in zip(a, b))
        return abs(a - b) <= atol + rtol * abs(b)
"""


def folder():
    return config.DATA_DIR / "exams"


def _file(name, address, seal, stop=None):
    """The file as its makers published it. One that is not exactly that is not used."""
    path = folder() / name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == seal:
        return path.read_bytes()
    try:
        with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "curlicue"}), timeout=40) as answer:
            data = answer.read(20_000_000)
    except OSError as error:
        raise CommandError(f"The questions could not be fetched. {trust.plain(error)}") from None
    if hashlib.sha256(data).hexdigest() != seal:
        raise CommandError("The questions that arrived are not the published ones, so they are not used.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


def questions(which):
    """[{id, ask, …}] in the order in which they are asked."""
    files = [_file(name, *where) for name, where in EXAMS[which]["files"].items()]
    lines = [[json.loads(line) for line in (gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data).decode("utf-8").splitlines() if line.strip()] for data in files]
    if which == CODE:
        strict = {task["task_id"]: task for task in lines[1]}
        rows = [{"id": t["task_id"], "ask": strict[t["task_id"]]["prompt"], "entry": t["entry_point"], "tests": (t["test"], strict[t["task_id"]]["test"]), "known": strict[t["task_id"]]["canonical_solution"]} for t in lines[0]]
    else:
        rows = [{"id": f"GSM8K/{i}", "ask": t["question"], "answer": t["answer"].split("####")[1].strip().replace(",", "")} for i, t in enumerate(lines[0])]
    random.Random(8).shuffle(rows)
    return rows


def ask(which, task):
    return ASK[which] % task["ask"].strip()


def number_in(reply):
    """The number after ####, or else the last one of the answer."""
    marked = re.findall(r"####\s*[^\d\n-]*(-?[\d,]*\.?\d+)", reply)
    found = marked or re.findall(r"-?\d[\d,]*(?:\.\d+)?", reply)
    try:
        return float(found[-1].replace(",", "")) if found else None
    except ValueError:
        return None


def program(task, code, strict):
    """The question itself comes first, because some of them bring functions to use."""
    word = secrets.token_hex(8)                                  # so that a program that ends itself early does not look right
    test = task["tests"][strict].replace("import numpy as np", CLOSE if strict else "")
    return f"{task['ask']}    pass\n\n\n{code}\n\n\n{test}\n\ncheck({task['entry']})\nprint({word!r})\n", word


def judge(which, task, reply, place, project, stop=None):
    """[right] for maths, [right, right in the stricter tests too] for code, and what went wrong."""
    if which == MATHS:
        said = number_in(reply)
        good = said is not None and abs(said - float(task["answer"])) < 1e-6
        return [good], "" if good else f"The answer is {task['answer']}."
    marks, problem, code = [], "", code_in(reply)
    for strict in (False, True):
        if marks and not marks[0]:
            marks.append(False)                                  # the stricter ones hold the first ones too
            break
        text, word = program(task, code, strict)
        file = place / "exam.py"
        file.write_text(text, "utf-8")
        ran = sandbox.run(config.SANDBOX_PYTHON, ["-X", "utf8", str(file)], project, place, limits=config.Limits(seconds=20 if strict else 10), stop=stop)
        marks.append(ran.ok and word in ran.output)
        if not marks[-1]:
            problem = f"Stopped: {ran.stopped}" if ran.stopped else (ran.output.strip().splitlines() or ["It ended without a result"])[-1][:300]
    return marks, problem


def between(right, asked, whole):
    """The score in percent, and between which two it is for all questions with 95% certainty (Wilson, and nothing is unsure once all are asked)."""
    if not asked:
        return 0, 0, 100
    p, z = right / asked, 1.96 * math.sqrt(max(0, (whole - asked) / max(1, whole - 1)))
    if not z:
        return p * 100, p * 100, p * 100
    middle, wide, under = p + z * z / (2 * asked), z * math.sqrt(p * (1 - p) / asked + z * z / (4 * asked * asked)), 1 + z * z / asked
    return p * 100, max(0, (middle - wide) / under * 100), min(100, (middle + wide) / under * 100)


def score(which, rows):
    """What the window shows of a test: [{name, percent, low, high}], and how many were asked."""
    exam = EXAMS[which]
    names = [exam["name"], "HumanEval+"] if which == CODE else [exam["name"]]
    out = []
    for i, name in enumerate(names):
        percent, low, high = between(sum(r["marks"][i] for r in rows), len(rows), exam["many"])
        out.append({"name": name, "right": sum(r["marks"][i] for r in rows), "percent": round(percent, 1), "low": round(low), "high": round(high)})
    return {"asked": len(rows), "of": exam["many"], "page": exam["page"], "scores": out}
