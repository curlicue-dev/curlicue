"""What each computer of one person can do: its chip, its memory, and how its models did in the tests.

Every computer has a sign of its own, made up by chance once: nothing about its parts can be read from it. It writes one
file, devices/<sign>.json, into the user's private repository (see sync.py) and only reads those of the others. So no two
computers ever write the same file. Models of private mode are left out, and so are folders: only the name of a file goes.
"""
import functools
import json
import re
import uuid
from pathlib import Path

import config
from harness import monitor

FILE = config.DATA_DIR / "device.json"
SIGN = re.compile(r"[0-9a-f]{16}")
MOST = 200_000                       # bytes: more is no such file
NUMBERS = ("mb", "context", "reads", "writes", "edits", "right", "of", "gain", "knows", "solved", "holds", "big")
SCORES = ("right", "knows", "solved")      # here nothing at all is a result too


def sign(file=None):
    file = file or FILE
    try:
        found = json.loads(file.read_text("utf-8"))["id"]
        if SIGN.fullmatch(found):
            return found
    except (OSError, ValueError, KeyError, TypeError):
        pass
    fresh = uuid.uuid4().hex[:16]
    file.write_text(json.dumps({"id": fresh}), "utf-8")
    return fresh


@functools.lru_cache(1)
def hardware():
    room, own = monitor.model_room()
    chips = sorted(monitor.graphics(), key=lambda c: -c[1])
    return {"chip": str(chips[0][0]) if chips else "", "card": round(monitor.own_card() / 1024), "ram": round(monitor.reading()["ram_total"] / 1024), "room": round(room), "own": own}


def row(name, file, mb, context, had):
    """One model with what the tests found, as plain numbers."""
    quick, tuned, quiz, code = had.get("quick") or {}, had.get("tuned") or {}, (had.get("quiz") or {}).get("rows"), (had.get("code") or {}).get("rows")
    found = {"mb": round(mb), "context": context, "reads": quick.get("reading"), "writes": quick.get("writing"), "edits": quick.get("editing"), "right": quick.get("right"), "of": quick.get("of"),
             "gain": tuned.get("gain") if tuned.get("better") else None, "knows": sum(r["right"] for r in quiz) / len(quiz) if quiz and sum("answer" in r and not r["answer"] for r in quiz) <= len(quiz) / 2 else None,
             "solved": sum(bool(r["passed_on"]) for r in code) / len(code) if code else None, "holds": (had.get("limit") or {}).get("most"), "big": int(bool(had.get("big")))}
    return {"name": name, "file": file, **{k: round(v, 2) for k, v in found.items() if v is not None and (v or k in SCORES)}}


def report(name, results, size_of, file=None):
    """This computer, as the others will see it."""
    models = [] if config.NO_MODELS else [row(m.name, m.path.name, size_of(m.path), m.context, results.get(key, {})) for key, m in config.MODELS.items() if m.path.exists()]
    return {"id": sign(file), "name": name, "version": config.VERSION, **hardware(), "models": sorted(models, key=lambda m: m["file"])}


def answers(results, file=None):
    """What the models of this computer answered in the tests, word for word: (sign, contents). It goes along only when the user presses the button for it."""
    models = [{"name": m.name, "file": m.path.name, **{k: results[key][k] for k in ("quick", "tuned", "quiz", "code", "code_part", "big", "exams") if results[key].get(k)}} for key, m in config.MODELS.items() if results.get(key)]
    return sign(file), json.dumps({"version": config.VERSION, "models": models}, ensure_ascii=False, indent=1, default=str).encode()


def read(data):
    """A file from another computer, checked before the window shows it. None: it is no such file."""
    try:
        if len(data) > MOST:
            return None
        d = json.loads(data)
        text = lambda v, most=80: str(v if isinstance(v, str) else "")[:most]
        number = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e9 else 0
        if not SIGN.fullmatch(d["id"]):
            return None
        return {"id": d["id"], "name": text(d.get("name"), 30) or "PC", "chip": text(d.get("chip")), "card": number(d.get("card")), "ram": number(d.get("ram")), "room": number(d.get("room")), "own": d.get("own") is True,
                "models": [{"name": text(m.get("name")), "file": text(m.get("file"), 200), **{k: number(m[k]) for k in NUMBERS if number(m.get(k)) or k in SCORES and m.get(k) == 0}} for m in d["models"][:200] if isinstance(m, dict)]}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def compare(mine, others, verdict):
    """Every model of all computers, with how it does on each: measured there, or only whether it should fit."""
    computers = [mine, *sorted(others, key=lambda d: d["name"].lower())]
    models = {}
    for computer in computers:
        for m in computer["models"]:
            models.setdefault(m["file"].lower(), {"name": m["name"], "mb": m.get("mb", 0), "on": {}})["on"][computer["id"]] = m
    rows = []
    for m in models.values():
        cells = []
        for c in computers:
            had = m["on"].get(c["id"])
            cells.append({"has": bool(had), "writes": (had or {}).get("writes", 0), "edits": (had or {}).get("edits", 0), "right": (had or {}).get("right", 0), "of": (had or {}).get("of", 0), "big": bool((had or {}).get("big")),
                          "fits": verdict(m["mb"], c["room"]) if m["mb"] and c["room"] else ""})
        rows.append({"name": m["name"], "mb": m["mb"], "cells": cells})
    return {"computers": [{k: c[k] for k in ("id", "name", "chip", "card", "ram", "own")} for c in computers], "rows": sorted(rows, key=lambda r: -r["mb"])}
