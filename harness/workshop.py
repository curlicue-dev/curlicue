"""Tests a model, and looks for its fastest settings: tries one change at a time and keeps what is really faster.

A speed only counts when the answers are still right: a model that repeats itself is very fast. Nothing is changed for good
until the user keeps it (Shop.keep).
"""
import functools
import json
import re
import subprocess
import time
from dataclasses import replace

import config
from harness import gguf, monitor
from harness.files import CommandError
from harness.models import LowMemory, ModelError
from harness.room import Room
from harness.sandbox import NO_WINDOW
from harness.shop import HELPER, Shop

RESULTS = config.DATA_DIR / "model-tests.json"
BETTER = 0.97                        # a change must save at least 3% of the time, or it is only chance
QUESTIONS = [("What is 17 + 26? Only the number.", r"\b43\b"), ("What is the capital of Australia? Only the name.", r"canberra"), ("Which planet is the largest in our solar system? Only the name.", r"jupiter"),
             ("Spell the word 'stone' backwards. Only the result.", r"\benots\b"), ("All cats in a house are black. Tom is a cat in that house. What colour is Tom? One word.", r"\bblack\b"),
             ('Answer only with JSON: {"city": ..., "country": ...} for the Eiffel Tower.', r'"city"\s*:\s*"paris"'), ("What does this Python print? print(len([x for x in range(10) if x % 3 == 0])). Only the number.", r"\b4\b"),
             ("Translate 'good morning' into German. Only the translation.", r"guten morgen")]
SHELVES = "\n".join(f"Item {i}: shelf {i * 7 % 50}, weight {i * 13 % 90} kg." for i in range(60)) + "\n\nOn which shelf is item 33? Only the number."
PUZZLE = ("A snake game: the board is 6 by 4, the snake is at 4,0 3,0 2,0 with its head first and moves right. There is food at 5,0 and 5,2. The keys are down, down, left. "
          "The tail moves away before the head arrives. Where is the snake after each move, and what is the score?")
CODE = "import json\n\n\nclass Shelf:\n    def __init__(self, name, size):\n        self.name, self.size, self.items = name, size, {}\n" + "".join(
    f"\n    def {verb}_{thing}(self, {thing}, amount=1):\n        \"\"\"{verb.title()} some {thing} on this Shelf.\"\"\"\n        now = self.items.get({thing!r}, 0)\n        self.items[{thing!r}] = {how}\n        return self\n"
    for verb, thing, how in (("add", "books", "min(self.size, now + amount)"), ("take", "boxes", "max(0, now - amount)"), ("count", "jars", "now + len(str(amount))"))) + "\n\ndef load(path):\n    return [Shelf(**row) for row in json.load(open(path))]\n"
SAME = {"-fa": ("--flash-attn",), "-ctk": ("--cache-type-k",), "-ctv": ("--cache-type-v",), "-ub": ("--ubatch-size",), "--spec-draft-model": ("-md", "--model-draft"), "--spec-draft-ngl": ("-ngld", "--gpu-layers-draft"),
        "--spec-type": (), "--spec-draft-n-max": (), "--spec-draft-p-min": ()}
GUESSING = ("--spec-type", "--spec-draft-model", "--spec-draft-ngl", "--spec-draft-n-max", "--spec-draft-p-min")


def value(flags, name):
    flags = list(flags)
    return next((flags[flags.index(n) + 1] for n in (name, *SAME[name]) if n in flags and flags.index(n) + 1 < len(flags)), None)


def with_flags(flags, **changes):
    """Other values for some flags, None takes one out. The keys are written without dashes: spec_type for --spec-type, ub for -ub."""
    flags = list(flags)
    for key, new in changes.items():
        name = "-" + key if "-" + key in SAME else "--" + key.replace("_", "-")
        for n in (name, *SAME[name]):
            while n in flags:
                del flags[flags.index(n):flags.index(n) + 2]
        if new is not None:
            flags += [name, str(new)]
    return tuple(flags)


@functools.cache
def guessers(program):
    """The ways of guessing ahead that this llama-server knows. Older ones know fewer."""
    try:
        text = subprocess.run([str(program), "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return ()
    found = re.search(r"--spec-type\s+(\S+)", text)
    return tuple(found[1].strip("[]").replace("|", ",").split(",")) if found else ()


def helpers(model):
    """[(name for the user, way of guessing, its file or None)] that fit this model."""
    known, found = guessers(model.program or config.LLAMA_SERVER), []
    try:
        about = gguf.facts(model.path)
    except (OSError, ValueError):
        return found
    if about["predicts"] and "draft-mtp" in known:
        found.append(("its own built-in helper", "draft-mtp", None))
    for file in Shop.beside(model.path)["helper"][:4]:
        kind, word = gguf.facts(file)["kind"], (HELPER.search(file.stem) or [""])[0].lower()
        way = ("draft-mtp" if kind.endswith("assistant") or "mtp" in word else "draft-eagle3" if kind.startswith("eagle") else "draft-dspark" if kind.startswith("dspark")
               else "draft-dflash2" if "dflash2" in word and "draft-dflash2" in known else "draft-dflash" if kind.startswith("dflash") else "draft-simple")
        if way in known:
            found.append((f"the helper {file.stem[:40]}", way, str(file)))
    return found


class Workshop(Room):
    kind = "shop"

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, {})
        self.now = {}                                            # {key, name, mode, plan, trials: [...]}
        try:
            self.results = json.loads(RESULTS.read_text("utf-8"))
        except (OSError, ValueError):
            self.results = {}

    def _show(self, **data):
        self.tell({"type": self.kind, "bench": self.view()})

    def view(self):
        return {"working": self.working, "status": self.status, "meter": self.meter, **self.now}

    def start(self, key, mode="quick"):
        model = config.MODELS.get(key) if not config.NO_MODELS else None
        model = model or config.PRIVATE_MODELS.get(key)
        if config.NO_MODELS and key in config.linked().get("models", {}):
            model = config._build(config.Model, key, config.linked()["models"][key])
        if not model or not model.path.exists():
            raise CommandError("That model is not on this computer.")
        if not (model.program or config.LLAMA_SERVER).exists():
            raise CommandError("llama-server is missing. docs/SETUP.md says where it goes.")
        with self.lock:
            self.check_free()
            self.models.quiet = key in config.PRIVATE_MODELS     # otherwise the log says why a setting did not work
            self.now = {"key": key, "name": model.name, "mode": mode, "trials": [], "problem": "", "better": None}
            self._begin(self._quick if mode == "quick" else self._tune, model)

    def _note(self, text):
        self.now["problem"] = text

    def _finished(self):
        try:
            self.models.unload()
        except ModelError as error:
            self.now["problem"] = str(error)

    def _from_model(self, kind, data):
        if kind == "model" and data["state"] == "loading":
            self._say(self.now.get("doing", "Loading"), phase="loading")

    def _say(self, text, **meter):
        self.status = text
        self.meter = {**self.meter, **meter}
        self._show()

    def _keep(self, key, **data):
        self.results[key] = {**self.results.get(key, {}), **data, "time": time.time()}
        RESULTS.write_text(json.dumps({k: r for k, r in self.results.items() if k not in config.PRIVATE_MODELS}, indent=1), "utf-8")

    # ------------------------------------------------------------ a quick test
    def _ask(self, stop, text, tokens, **options):
        return self.models.chat([{"role": "user", "content": text}], max_tokens=tokens, stop=stop, **options)

    def _quick(self, visit, stop, model):
        self.now["doing"] = "Loading the model"
        self.models.catalogue = {model.key: model}
        begun, before = time.time(), monitor.free_mb()
        self.models.load(model.key, stop)
        loaded, rows = time.time() - begun, []
        room = 400 if model.can_think or model.always_thinks else 80
        for number, (text, right) in enumerate(QUESTIONS):
            self._say(f"Question {number + 1} of {len(QUESTIONS)}", phase="writing", part=number / (len(QUESTIONS) + 3))
            reply = self._ask(stop, text, room, temperature=0.1)
            rows.append({"question": text, "answer": reply.text.strip()[:200], "right": bool(re.search(right, reply.text, re.I))})
        self._say("Measuring the speed", part=len(QUESTIONS) / (len(QUESTIONS) + 3))
        self.now["quick"] = {**self._measure(stop, model), "right": sum(r["right"] for r in rows), "of": len(rows), "answers": rows, "loading": round(loaded, 1), "before": before}
        self._keep(model.key, quick=self.now["quick"])

    # ------------------------------------------------------------ the speed of one set of settings
    def _measure(self, stop, model, short=False):
        """Reads, writes, thinks and edits a little. seconds is what a usual piece of work would take: 2,000 tokens read and 400 written of each kind."""
        self._ask(stop, "Say hi.", 8)                            # the first one builds the programs of the graphics chip
        begun = time.monotonic()
        found = self._ask(stop, SHELVES, 6, temperature=0)
        reading = found.prompt_tokens / max(0.1, time.monotonic() - begun)
        write = self._ask(stop, "Write a Python class LRUCache with get and put, without imports. Only code.", 150, temperature=0.2)
        slow = write.speed < 6                                   # then shorter pieces, or one try takes ten minutes
        think = self._ask(stop, PUZZLE, 30, thinking=True, budget=150 if slow else 400) if model.can_think or model.always_thinks else None
        edit = self._ask(stop, f"Here is a file:\n```python\n{CODE}\n```\nRename the class Shelf to Rack everywhere and send the whole file back. Only code.", 160 if slow else 420, temperature=0.2)
        speeds = [s for s in (write.speed, edit.speed, think and think.speed) if s is not None]
        good = "loop" not in (write.finish, edit.finish, think and think.finish) and bool(re.search(r"class\s+Rack", edit.text)) and "def " in write.text
        seconds = 2000 / max(1, reading) + sum(400 / max(0.1, s) for s in speeds) * 3 / len(speeds)
        return {"reading": round(reading), "writing": write.speed, "thinking": think.speed if think else None, "editing": edit.speed, "free": monitor.free_mb(), "seconds": round(seconds, 1), "good": good, "shelf": "31" in found.text}

    def _try(self, stop, model, name):
        """One set of settings. Answers its row; seconds is None if it did not work."""
        self.now["doing"] = f"Trying: {name}"
        self._say(self.now["doing"], phase="loading", part=min(0.97, len(self.now["trials"]) / self.now["plan"]))
        row = {"name": name, "context": model.context, "seconds": None, "note": "", "state": "running"}
        self.now["trials"].append(row)
        self.models.unload()
        self.models.catalogue = {model.key: model}
        try:
            self.models.load(model.key, stop)
            self._say(self.now["doing"], phase="writing")
            row.update(self._measure(stop, model))
            row["state"] = "done"
            if not row["good"]:
                row.update(note="The answers went wrong with this", seconds=None, state="failed")
        except LowMemory:
            row.update(note="Not enough memory for this", state="failed")
        except ModelError as error:
            row.update(note="It does not work with this model" if "stopped while loading" in str(error) else str(error)[:160], state="failed")
        self._show()
        return row

    # ------------------------------------------------------------ looking for the fastest settings
    def _tune(self, visit, stop, model):
        ways, known = helpers(model), guessers(model.program or config.LLAMA_SERVER)
        self.now["plan"] = 10 + len(ways) * 3
        first = start = self._try(stop, model, "As it is now")
        if start["seconds"] is None:                             # it does not even run: ask less of the computer
            for name, other in (("A shorter memory", replace(model, context=4096)), ("Part of it on the processor", replace(model, context=4096, flags=("-np", "1", "--cache-ram", "0")))):
                start = self._try(stop, other, name)
                if start["seconds"] is not None:
                    model = other
                    break
            else:
                raise ModelError("It does not run here with any settings that were tried. " + first["note"])
        best, pace = {"model": model, "row": start}, {"since": 0}

        def attempt(name, needed=BETTER, **changes):
            other = replace(best["model"], context=changes.pop("context", best["model"].context), flags=with_flags(best["model"].flags, **changes))
            row = self._try(stop, other, name)
            pace["since"] += 1
            rival = best["row"]["seconds"]
            # A computer gets slower as it warms up, or when other programs work. MEASURED: 40% in three minutes. So the best is measured again now and then, for a fair race
            if row["seconds"] is not None and rival * needed < row["seconds"] < rival * 1.5 and pace["since"] >= 2:
                again = self._try(stop, best["model"], "The best so far, once more")
                pace["since"] = 0
                if again["seconds"] is not None:
                    rival, best["row"] = (rival + again["seconds"]) / 2, again      # measured before and after the other one
            if row["seconds"] is not None and row["seconds"] <= rival * needed:
                best.update(model=other, row=row)
                pace["since"] = 0
                row["won"] = True
                return True
            return False

        flags = model.flags
        if value(flags, "-ctk") is None:                         # half the memory for the same conversation. As fast is good enough
            attempt("Conversation in half the memory", 1.02, fa="on", ctk="q8_0", ctv="q8_0")
        now = value(flags, "--spec-type")
        for name, way, file in ways:
            if now and way in now.split(",") and (not file or file == value(flags, "--spec-draft-model")):
                continue
            attempt(f"Guessing ahead with {name}", spec_type=way, spec_draft_model=file, spec_draft_ngl="all" if file else None, spec_draft_n_max=3, spec_draft_p_min=None)
        chosen = value(best["model"].flags, "--spec-type") or ""
        if "ngram-mod" in known and "ngram-mod" not in chosen:
            attempt("Also guessing from words it saw before" if chosen else "Guessing from words it saw before", spec_type=f"{chosen},ngram-mod" if chosen else "ngram-mod")
        if "draft-" in (value(best["model"].flags, "--spec-type") or ""):
            have = int(value(best["model"].flags, "--spec-draft-n-max") or 3)
            for ahead in sorted({2, 5, 8} - {have}, key=lambda n: abs(n - have)):
                attempt(f"Guessing {ahead} words ahead", spec_draft_n_max=ahead)
        have = int(value(best["model"].flags, "-ub") or 512)
        for batch in (n for n in (256, 1024) if n != have):
            attempt(f"Reading in pieces of {batch}", ub=batch)
        try:
            most = min(65536, gguf.facts(model.path)["context"] or 0)
        except (OSError, ValueError):
            most = 0
        while best["model"].context * 2 <= most and attempt(f"Remembering {best['model'].context * 2 // 1024}k tokens", 1.04, context=best["model"].context * 2):
            pass                                                 # a longer memory for nearly the same speed is a win too
        row = best["row"]
        changed = best["model"].flags != flags or best["model"].context != first["context"] or first["seconds"] is None
        if changed and first["seconds"] is not None:             # once more, so that a lucky try does not win
            row = self._try(stop, best["model"], "The best of these once more")
            old = self._try(stop, model, "The old settings once more")      # right after each other: this pair decides
            usual = old["seconds"] or first["seconds"]
            changed = row["seconds"] is not None and (row["seconds"] <= usual * BETTER or best["model"].context > first["context"] and row["seconds"] <= usual * 1.04)
        if changed:
            self.now["better"] = {"flags": list(best["model"].flags), "context": best["model"].context}
            self.now["gain"] = round(usual / row["seconds"], 2) if first["seconds"] else None
        self._keep(model.key, tuned={"trials": self.now["trials"], "better": self.now["better"], "gain": self.now.get("gain")})
