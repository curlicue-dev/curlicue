"""Tests a model, and looks for its fastest settings: tries one change at a time and keeps what is really faster.

A speed only counts when the answers are still right: a model that repeats itself is very fast. Nothing is changed for good
until the user keeps it (Shop.keep).
"""
import functools
import contextlib
import json
import math
import re
import shutil
import subprocess
import threading
import time
from dataclasses import replace
from pathlib import Path

import config
from harness import contexts, exams, exercises, expert, gguf, knowledge, languages, mending, monitor, sandbox, speeds
from harness import files
from harness.files import CommandError
from harness.models import LowMemory, ModelError, Stopped
from harness.room import Room
from harness.sandbox import NO_WINDOW
from harness.shop import HELPER, Shop, verdict

TRIALS = "_model-test"                                      # the folder in which the code of a tested model is tried out
RESULTS = config.DATA_DIR / "model-tests.json"
BETTER = 0.97                        # a change must save at least 3% of the time, or it is only chance
PLAINLY = speeds.PLAINLY
SHARED_BETTER = 0.9                  # MEASURED: models that are shared between card and memory differ by up to 10% from one run to the next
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
SAME = {"-fa": ("--flash-attn",), "-ctk": ("--cache-type-k",), "-ctv": ("--cache-type-v",), "-ub": ("--ubatch-size",), "-b": ("--batch-size",), "--spec-draft-model": ("-md", "--model-draft"), "--spec-draft-ngl": ("-ngld", "--gpu-layers-draft"),
        "--spec-type": (), "--spec-draft-n-max": (), "--spec-draft-p-min": (), "-ngl": ("--gpu-layers", "--n-gpu-layers"), "-ncmoe": ("--n-cpu-moe",), "--moe-cache-mib": (), "--moe-cache-cpu-share": (),
        "--fit-target": ("-fitt",), "--load-mode": ("-lm",)}
SLOWER_READING = 0.6                                            # reading at less than this part of the old speed is told
EXPERTS = ("-ncmoe", "--moe-cache-mib", "--moe-cache-cpu-share", "--fit-target")      # sharing the experts of a big model between the graphics card and the processor
LENGTHS = ("short", "medium", "long")
WRITING = {"Python": "Write a Python class LRUCache with get and put, without imports. Only code.", "JavaScript": "Write a JavaScript class TodoList with add, remove, toggle, count and saving to localStorage. Only code.",
           "C++": "Write a C++ class Matrix with add, multiply, transpose and print. Only code."}       # how well words can be guessed ahead differs from language to language
CHIPS = (("cuda", "NVIDIA"), ("hip", "AMD ROCm"), ("sycl", "Intel SYCL"), ("vulkan", "Vulkan"))      # the part of llama.cpp that a build has for a graphics chip: ggml-<this>.dll
MIX = {"short": (("python", ("versions", "brackets")), ("js", ("run length", "editor"))),
       "medium": (("python", ("brackets", "calculator", "maze", "free time")), ("js", ("run length", "word wrap", "spiral", "editor")), ("cpp", ("versions",)), ("rust", ("versions",)), ("csharp", ("versions",))),
       "long": (*((name, ("versions", "brackets", "calculator", "maze", "word wrap", "spiral", "snake", "free time", "editor", "league")) for name in ("python", "js")), *((name, ("versions", "brackets")) for name in ("cpp", "rust", "csharp"))),
       # One after the other, from easy to very hard. MEASURED: the first eight in the order in which nine good and bad models solved them
       "contest": (*((l, (n,)) for l, n in (("js", "editor"), ("python", "sheet"), ("python", "bank"), ("js", "league"), ("js", "free time"), ("python", "snake"), ("python", "quoted fields"), ("python", "falling blocks"))),
                   *((l, (n,)) for l, n in expert.LANGUAGES))}
MINUTES = 10                         # so long one try at a program may take
GIVE_UP = 3                          # programming tasks in a row that were not solved: then the test ends
CODE_EXAM = 3                        # the same for the programming tasks. 3: the first try is made with thinking too, and kept
TUNER = 2                            # the same for the search for fast settings: a new number when it would find others
EXAM = 2                             # a new number when the questions or their checking change: older results cannot stand beside new ones
FACTS = (("harbour", "4817"), ("violin", "2093"), ("glacier", "7756"), ("lantern", "3368"))
AHEAD = (1, 2, 3, 4, 5, 6)                                     # how many words to guess. MEASURED: 3 was best, or within 7% of it, for nearly all that fit the card, and 2 for those with experts. 8 never won
ROOM_LEFT = 600                      # MB that must stay free in a long conversation, or a small thing next to it stops the model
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
def _help(program):
    try:
        return subprocess.run([str(program), "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def knows(program, flag):
    """Does this llama-server have such a setting? With one that it does not know it would not start."""
    return re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", _help(program)) is not None


def sharing(size, room, layers, talk=1000):
    """How many layers must leave their experts with the processor, or None when the model fits as it is.
    In a model with experts they are about nine tenths of the file, and only a few of them work on each word."""
    whole, most = size * 1.03, room * 0.95 - talk
    if whole <= most or not layers:
        return None
    return min(layers, math.ceil((whole - most) / (whole * 0.9 / layers)))


@functools.cache
def guessers(program):
    """The ways of guessing ahead that this llama-server knows. Older ones know fewer."""
    found = re.search(r"--spec-type\s+(\S+)", _help(program))
    return tuple(found[1].strip("[]").replace("|", ",").split(",")) if found else ()


@functools.cache
def _version(program):
    try:
        ran = subprocess.run([str(program), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return 0
    found = re.search(r"build:?\s+(\d+)", ran.stdout + ran.stderr) or re.search(r"version:\s+(\d+)", ran.stdout + ran.stderr)
    return int(found[1]) if found else 0


def builds():
    """[(name for the user, its chip, number, llama-server)] of every llama.cpp on this computer. The same model can be three times as fast with another one."""
    programs = {config.LLAMA_SERVER, *(m.program for m in (*config.MODELS.values(), *config.PRIVATE_MODELS.values()) if m.program and not m.engine), *config.APPS_DIR.glob("*/llama-server.exe")}
    found = []
    for program in sorted(p for p in programs if p.exists()):
        chip = next((name for word, name in CHIPS if (program.parent / f"ggml-{word}.dll").exists()), "processor")
        found.append((f"{chip} (build {_version(program)}, {program.parent.name})", chip, _version(program), program))
    return found


def fitting(flags, program):
    """The same flags without ways of guessing ahead or of sharing that this llama-server does not know, because then it would not start."""
    flags = with_flags(flags, **{f.strip("-").replace("-", "_"): None for f in EXPERTS if value(flags, f) is not None and not knows(program, f)})
    way = value(flags, "--spec-type")
    if not way:
        return tuple(flags)
    kept = [w for w in way.split(",") if w in guessers(program)]
    if any(w.startswith("draft-") for w in kept):
        return with_flags(flags, spec_type=",".join(kept))
    return with_flags(flags, spec_type=",".join(kept) or None, spec_draft_model=None, spec_draft_ngl=None, spec_draft_n_max=None, spec_draft_p_min=None)


def repeats(text):
    """Does it mostly say the same again? MEASURED: a model that repeats itself is guessed ahead perfectly, and looked twice as fast."""
    words = text.split()
    threes = [tuple(words[i:i + 3]) for i in range(len(words) - 2)]
    return len(threes) > 40 and len(set(threes)) < len(threes) * 0.35


def hopeless(rows, length):
    """Is it no use to go on? The contest gets harder with every program, so it ends with the first that is not solved in two tries."""
    last = rows[-(1 if length == "contest" else GIVE_UP):]
    return len(last) == (1 if length == "contest" else GIVE_UP) and not any(r["passed_on"] for r in last)


class MuchSlower(Exception):
    """This try can no longer win."""


def helpers(model):
    """[(name for the user, way of guessing, its file or None)] that fit this model."""
    known, found = guessers(model.program or config.LLAMA_SERVER), []
    try:
        about = gguf.facts(model.path)
    except (OSError, ValueError):
        return found
    if about["predicts"] and "draft-mtp" in known:
        found.append(("its built-in predictor", "draft-mtp", None))
    for file in Shop.beside(model.path)["helper"][:4]:
        kind, word = gguf.facts(file)["kind"], (HELPER.search(file.stem) or [""])[0].lower()
        way = ("draft-mtp" if kind.endswith("assistant") or "mtp" in word else "draft-eagle3" if kind.startswith("eagle") else "draft-dspark" if kind.startswith("dspark")
               else "draft-dflash2" if "dflash2" in word and "draft-dflash2" in known else "draft-dflash" if kind.startswith("dflash") else "draft-simple")
        if way in known:
            found.append((f"the predictor {file.stem[:40]}", way, str(file)))
    return found


def answers_with(model):
    """What can change the answers of a model: another file, a conversation kept in less memory, little room to think, and another engine. A predictor is not in it: it only makes the same answers come sooner."""
    return {"bytes": model.path.stat().st_size, "kept": [value(model.flags, "-ctk") or "", value(model.flags, "-ctv") or ""], "room": min(model.context, 6000), "engine": model.engine}


def runs_with(model):
    """What can change which settings are the fastest: the search itself, another file, other predictors, and another graphics card."""
    return {"tuner": TUNER, "bytes": model.path.stat().st_size, "helpers": sorted(f.name for f in Shop.beside(model.path)["helper"]), "card": monitor.own_card() or 0}


WRONG = "The answers went wrong with this"


def misjudged(tuned):
    """Every try of it failed for its answers, also the plain one. MEASURED: a model that thinks although it is told not to was cut off in the test. Then a lucky try won, and it was slower than before."""
    return ((tuned or {}).get("plain") or {}).get("note") == WRONG


def still(last, now):
    """Does an earlier result still hold? Older ones did not write down how they were made: they are believed."""
    return last.get("with") in (None, now)


class Workshop(Room):
    kind = "shop"

    def __init__(self, tell=lambda message: None, agent=None):
        super().__init__(tell, agent, {})
        self.now = {}                                            # {key, name, mode, plan, trials: [...]}
        self.span = (0, 1)                                       # the piece of the bar that the running part of the work fills
        self.stays, self.held = False, False                     # the next step needs the same model: it stays open. And: it is open now, between two steps
        self.lenient = False                                     # the answers of this model are odd with every setting, so that no setting is to blame
        self.gives_way, self.pushed = False, False               # the finder works with it: then everything else goes first
        self.keep = lambda key, better: None                     # Shop.keep, for the settings that "Set up" finds
        self.results = files.kept(RESULTS, {})
        self.results = {k: r for k, r in self.results.items() if isinstance(r, dict)}

    def _show(self, **data):
        self.tell({"type": self.kind, "bench": self.view()})

    def view(self):
        return {"working": self.working, "chain": self.gives_way, "status": self.status, "meter": self.meter, **self.now}

    @staticmethod
    def _model(key):
        model = config.MODELS.get(key) if not config.NO_MODELS else None
        model = model or config.PRIVATE_MODELS.get(key)
        if config.NO_MODELS and key in config.linked().get("models", {}):
            model = config._build(config.Model, key, config.linked()["models"][key])
        return model

    def holds(self, key, what):
        """Would the test "quiz", "code" or "tuned" find the same again? Then it need not be made once more."""
        model, last = self._model(key), self.results.get(key, {}).get(what) or {}
        try:
            return not model or not (what == "tuned" and misjudged(last)) and still(last, runs_with(model) if what == "tuned" else answers_with(model))
        except OSError:                                          # the file is away: starting the test says so
            return True

    def start(self, key, mode="quick", length="medium"):
        model = self._model(key)
        if not model or not model.path.exists():
            raise CommandError("That model is not on this computer.")
        if model.engine and mode == "tune":
            raise CommandError("Strata finds its own settings when it starts a model for the first time. Run the quick test to compare the two.")
        if not (model.program or config.LLAMA_SERVER).exists():
            raise CommandError("The program that runs models is missing. Get it under Models.")
        with self.lock:
            self.check_free()
            self.models.quiet = key in config.PRIVATE_MODELS     # otherwise the log says why a setting did not work
            self.now = {"key": key, "name": model.name, "mode": mode, "length": length if length in (*LENGTHS, "contest") else "medium", "begun": time.time(), "battery": not monitor.reading()["plugged_in"], "rows": [], "trials": [], "problem": "", "advice": "", "better": None}
            self.span = (0, 1)
            self.pushed = False
            self._begin(self._guarded, {"setup": self._time_it if model.engine else self._set_up, "tune": self._tune, "code": self._code, "quiz": self._quiz, "context": self._context, exams.CODE: self._exam, exams.MATHS: self._exam}.get(mode, self._quick), model)

    def _guarded(self, visit, stop, work, model):
        """Remembers when a model did not fit, so that the lists can say so instead of only leaving it out."""
        try:
            work(visit, stop, model)
        except ModelError as error:
            room, mb = monitor.model_room()[0], model.path.stat().st_size / 2 ** 20
            if isinstance(error, LowMemory) or "stopped while loading" in str(error) and mb > room * 0.9:
                self._keep(model.key, big=True)
            raise
        if self.results.get(model.key, {}).get("big"):
            self._keep(model.key, big=None)

    def step_aside(self):
        """The user starts something else. A test that they began themselves is not thrown away for it."""
        if self.gives_way and self.working and self.thread is not threading.current_thread():
            self.pushed = True
            self.stop.set()
            self._join(20)

    def _note(self, text):
        self.now["problem"] = text

    def _why(self, why):
        if why.get("detail"):
            self.now["detail"] = why["detail"]

    def _clear(self, work):
        self.now.update(problem="", begun=time.time())

    def _finished(self):
        try:
            self.held = self.stays and self.gives_way and not self.stop.is_set() and not self.now.get("problem")
            if not self.held:
                self.models.unload()
        except ModelError as error:
            self.now["problem"] = str(error)

    def let_go(self):
        """The search for the best model kept a model open for its next step, and that does not come now."""
        if self.held and not self.working:
            self.held = False
            self.models.unload()

    def _from_model(self, kind, data):
        if kind == "model" and data["state"] == "loading":
            self._say(self.now.get("doing", "Loading"), phase="loading")

    def _say(self, text, **meter):
        self.status = text
        if "part" in meter:
            meter["part"] = self.span[0] + (self.span[1] - self.span[0]) * meter["part"]
        self.meter = {**self.meter, **meter}
        self._show()

    def _keep(self, key, **data):
        self.results[key] = {**self.results.get(key, {}), **data, "time": time.time()}
        with contextlib.suppress(OSError, ValueError):           # those of the other models as they are now: another copy of the app may have tested since
            self.results = {**self.results, **{k: r for k, r in files.read(RESULTS).items() if k != key and r.get("time", 0) > self.results.get(k, {}).get("time", 0)}}
        files.keep(RESULTS, json.dumps({k: r for k, r in self.results.items() if k not in config.PRIVATE_MODELS}, indent=1))

    # ------------------------------------------------------------ all in one, for somebody who only wants a good model
    def _set_up(self, visit, stop, model):
        """Finds fast settings, uses them, and tests the model with them."""
        self.now["length"], self.span = "short", (0, 0.8)
        if misjudged(self.results.get(model.key, {}).get("tuned")):      # what was found then goes again first
            self.keep(model.key, None)
            model = self._model(model.key) or model
        self._tune(visit, stop, model)
        better = self.now["better"]
        if better:
            self.keep(model.key, better)
            model = replace(model, program=Path(better["program"]), flags=tuple(better["flags"]), context=better["context"])
        self.span = (0.8, 0.9)                                   # how much it can remember here. Up to 32k, which is plenty for a chat and does not take long to find out
        found = self._limit(stop, model, 32768, patience=60, slowest=0.6)
        size = self._worth(found, model.context)
        if size != model.context:                                # a longer one is only taken when it held with room to spare
            model = replace(model, context=size)
            better = self.now["better"] = {"program": str(model.program or config.LLAMA_SERVER), "flags": list(model.flags), "context": model.context}
            self.keep(model.key, better)
        self.now["kept"], self.span = bool(better), (0.9, 1)
        self.models.unload()
        self._quick(visit, stop, model)
        self.now["done"] = True

    @staticmethod
    def _worth(found, now):
        """The length to use after the test: the longest in which the model found as many of the hidden facts as in the one it has now, because a long chat that it forgets helps nobody.
        Shorter than now when that one did not fit."""
        rows = found["rows"]
        return max((r["context"] for r in rows if r["ok"] and r["context"] <= found["most"] and (r["found"] or 0) >= (rows[0]["found"] or 0)), default=found["most"] or now)

    def _time_it(self, visit, stop, model):
        """Strata looks for its own settings. So it only gets the same work as all the others, twice, and the plain program once in between: that says what it is worth here."""
        self.now.update(length="short", plan=4)
        self.span = (0, 0.85)
        first = self._try(stop, model, "With Strata")
        if first["seconds"] is None:
            raise ModelError("It does not run well with Strata here. " + first["note"])
        self.now["plain"] = self._plain(stop, model, model.context, first)
        self._keep(model.key, tuned={"trials": self.now["trials"], "advice": "", "better": None, "gain": None, "length": "short", "held": None, "plain": self.now["plain"], "with": runs_with(model)})
        self.now["kept"], self.span = False, (0.85, 1)
        self.models.unload()
        self._quick(visit, stop, model)
        self.now["done"] = True

    # ------------------------------------------------------------ how much it can remember on this computer
    def _context(self, visit, stop, model):
        self.now["plan"] = 6
        self._limit(stop, model, 262144, patience=400)
        self.now["done"] = True

    def _limit(self, stop, model, cap, patience, slowest=0):
        """Fills longer and longer contexts nearly full, until one does not fit, does not stay safe or takes longer than patience (seconds). When not even the usual one holds, it goes down."""
        most = min(cap, contexts.trained(model) or model.context)
        rows, found = [], {"most": 0, "clear": 0, "failed": 0}

        def holds(size):
            self.now["held"] = None
            good, held = self._fill(stop, replace(model, context=size)), self.now.get("held") or {}
            rows.append({"context": size, "ok": good, **{k: held.get(k) for k in ("seconds", "found", "speed", "free")}})
            if good and slowest and (held.get("speed") or 0) < (rows[0]["speed"] or 0) * slowest:
                return False                                     # it fits, but only because a part went to slower memory
            if good:
                found["most"] = max(found["most"], size)
                if held["found"] == len(FACTS):
                    found["clear"] = max(found["clear"], size)
            else:
                found["failed"] = min(found["failed"] or size, size)
            return good

        try:
            if holds(model.context):
                for size in (s for s in contexts.SIZES if model.context < s <= most):
                    if (rows[-1]["seconds"] or 0) > patience or not holds(size):
                        break
            else:
                for size in reversed([s for s in contexts.SIZES if s < model.context]):
                    if holds(size):
                        break
        except Stopped:                                          # what was found until then is true all the same
            if found["most"]:
                self._keep(model.key, limit={**found, "rows": rows})
            raise
        found["rows"] = rows
        self.now["limit"] = found
        self._keep(model.key, limit=found)
        return found

    # ------------------------------------------------------------ a quick test
    def _ask(self, stop, text, tokens, **options):
        return self.models.chat([{"role": "user", "content": text}], max_tokens=tokens, stop=stop, **options)

    def _quick(self, visit, stop, model):
        self.now["doing"] = "Loading the model"
        self.models.catalogue = {model.key: model}
        begun, before = time.time(), monitor.free_mb()
        self.models.load(model.key, stop)
        loaded, rows = time.time() - begun, []
        room = 1200 if model.always_thinks else 400 if model.can_think else 80
        for number, (text, right) in enumerate(QUESTIONS):
            self._say(f"Question {number + 1} of {len(QUESTIONS)}", phase="writing", part=number / (len(QUESTIONS) + 3))
            reply = self._ask(stop, text, room, temperature=0.1)
            rows.append({"question": text, "answer": reply.text.strip()[:200], "right": bool(re.search(right, reply.text, re.I))})
        self._say("Measuring the speed", part=len(QUESTIONS) / (len(QUESTIONS) + 3))
        self.now["quick"] = {**self._measure(stop, model), "right": sum(r["right"] for r in rows), "of": len(rows), "answers": rows, "loading": round(loaded, 1), "before": before}
        self._keep(model.key, quick=self.now["quick"])
        speeds.note(model.key, self.now["quick"].get("thinking"), measured=True)

    # ------------------------------------------------------------ the speed of one set of settings
    def _measure(self, stop, model, length="short", rival=None):
        """Reads, writes, thinks and edits a little, more of it in a longer test. seconds is what a usual piece of work would take: 2,000 tokens read and 400 written of each kind.
        Stops early when it is much slower than rival, the best time so far."""
        def write(text, tokens, **options):
            begun = time.monotonic()
            return self._ask(stop, text, tokens, temperature=0.2, on_text=lambda _: time.monotonic() - begun > 75, **options)

        self._ask(stop, "Say hi.", 8)                            # the first one builds the programs of the graphics chip
        begun = time.monotonic()
        found = self._ask(stop, SHELVES, 6, temperature=0)
        reading = found.prompt_tokens / max(0.1, time.monotonic() - begun)
        if length != "short" and model.context >= 8192:          # longer texts are read at another speed
            begun, many = time.monotonic(), 170 if length == "medium" or model.context < 16384 else 400
            long = self._ask(stop, "A list of parcels.\n" + "\n".join(f"Parcel {i}: street {i * 11 % 97}, weight {i * 17 % 60} kg." for i in range(many)) + "\n\nSay ok.", 4, temperature=0)
            reading = long.prompt_tokens / max(0.1, time.monotonic() - begun)
        pieces, spoiled, slow, thinks = {}, [], False, model.always_thinks
        for name in list(WRITING)[:LENGTHS.index(length) + 1]:
            reply = write(WRITING[name], 80 if slow else 150)
            slow = slow or reply.speed < 6                       # then shorter pieces, or one try takes ten minutes
            pieces[name] = reply.speed
            said = reply.text or reply.thinking
            thinks = thinks or bool(reply.thinking)              # it was told not to. Some do it anyway, and nobody wrote that down about them
            spoiled.append(reply.finish == "loop" or len(said) < 5 or repeats(said))
            if rival and 2000 / max(1, reading) + 400 / max(0.1, reply.speed) > rival * 1.3:
                raise MuchSlower
        writing = round(len(pieces) / sum(1 / max(0.1, s) for s in pieces.values()), 1)
        # One that always thinks does so here too. MEASURED: it was cut off in the middle of a thought, and looked as if its answers were wrong
        think = self._ask(stop, PUZZLE, 30, thinking=True, budget=150 if slow or length == "short" else 400) if model.can_think or thinks else None
        rename = f"Here is a file:\n```python\n{CODE}\n```\nRename the class Shelf to Rack everywhere and send the whole file back. Only code."
        size, calm = 160 if slow else 420, {"effort": "low"} if model.always_thinks else {}
        edit = write(rename, size + (800 if thinks else 0), **calm)
        if not thinks and edit.thinking and edit.finish == "length":
            edit = write(rename, size + 800)
        speeds = [s for s in (writing, edit.speed, think and think.speed) if s is not None]
        good = not any(spoiled) and "loop" not in (edit.finish, think and think.finish) and bool(re.search(r"class\s+Rack", edit.text))
        seconds = 2000 / max(1, reading) + sum(400 / max(0.1, s) for s in speeds) * 3 / len(speeds)
        return {"reading": round(reading), "writing": writing, "thinking": think.speed if think else None, "editing": edit.speed, "languages": pieces, "free": monitor.free_mb(), **self._on_card(), "seconds": round(seconds, 1), "good": good, "shelf": "31" in found.text}

    @staticmethod
    def _on_card():
        """What the card has left, and how much of the computer's memory the model borrows for it: a lot of that makes it slow."""
        used = monitor.model_use()
        return {"card": monitor.free_of("VRAM"), "borrowed": used[1]} if used else {}

    def _try(self, stop, model, name, rival=None):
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
            row.update(self._measure(stop, model, self.now["length"], rival))
            row["state"] = "done"
            if not row["good"] and not self.lenient:
                row.update(note=WRONG, seconds=None, state="failed")
        except MuchSlower:
            row.update(note="Much slower, so it was stopped early", state="failed")
        except LowMemory:
            row.update(note="Not enough memory for this", state="failed")
        except ModelError as error:
            row.update(note="It does not work with this model" if "stopped while loading" in str(error) else str(error)[:160], state="failed")
        self._show()
        return row

    # ------------------------------------------------------------ looking for the fastest settings
    def _tune(self, visit, stop, model):
        length, self.lenient = self.now["length"], False
        others = [b for b in builds() if b[3] != (model.program or config.LLAMA_SERVER)]
        if length == "short":                                    # the newest one for each kind of chip, and none that is only an older version of its own
            mine = next(((c, n) for _, c, n, p in builds() if p == (model.program or config.LLAMA_SERVER)), ("", 0))
            others = [b for b in others if b[2] == max(n for _, c, n, _ in others if c == b[1]) and (b[1] != mine[0] or b[2] > mine[1])]
        ways, own = helpers(model), monitor.model_room()[1]
        experts, self.fits = self._fit(model, own)
        big = self.fits == "big"                                 # bigger than the card, so a part of it stays with the processor
        self.now["plan"] = len(others) + 2 * len(ways) + {"short": 9, "medium": 17, "long": 22}[length] + (3 if experts and self.fits != "good" else 0)
        wanted = model.context
        first = start = self._try(stop, model, "As it is now")
        if start["seconds"] is None and start.get("reading"):    # it runs, and its answers went wrong once. Less memory would not help that
            self.lenient = True                                  # the same again: then that is how it answers, and only the speed can be compared
            first = start = self._try(stop, model, "As it is now, once more")
            self.lenient = start["seconds"] is not None and not start["good"]
        if start["seconds"] is None:                             # it does not even run: ask less of the computer
            for name, other in (("A shorter memory", replace(model, context=4096)), ("Part of it on the processor", replace(model, context=4096, flags=("-np", "1", "--cache-ram", "0")))):
                start = self._try(stop, other, name)
                if start["seconds"] is not None:
                    model = other
                    break
            else:
                raise ModelError("It does not run here with any settings that were tried. " + first["note"])
        best, pace = {"model": model, "row": start}, {"since": 0}
        margin = SHARED_BETTER if big else BETTER

        def attempt(name, needed=margin, **changes):
            program = changes.pop("program", best["model"].program)
            other = replace(best["model"], program=program, context=changes.pop("context", best["model"].context), flags=with_flags(best["model"].flags, **changes))
            if program != best["model"].program:
                other = replace(other, flags=fitting(other.flags, program or config.LLAMA_SERVER))
            row = self._try(stop, other, name, best["row"]["seconds"])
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
        tested = {}
        if big and own and not experts:                          # MEASURED: on a card that is too small such a model wrote 5 to 17 tokens a second, whatever the settings
            self.now["advice"] = "This model is bigger than your graphics card, and no setting changes much about that. A smaller size of it will be several times as fast."
            others, ways, length = [], ways[:1], "short"
        for name, _, _, program in others:                       # first, because the other settings depend on it
            attempt(name, program=program)
            tested[program] = (self.now["trials"][-1] if self.now["trials"][-1]["name"] == name else self.now["trials"][-2], name)
        if best["model"].program != model.program:
            ways = helpers(best["model"])
        known, ways = guessers(best["model"].program or config.LLAMA_SERVER), ways[:2] if length == "short" else ways
        if value(flags, "-ctk") is None:                         # half the memory for the same conversation. As fast is good enough
            attempt("Conversation in half the memory", 1.02, fa="on", ctk="q8_0", ctv="q8_0")
        now = value(flags, "--spec-type")
        ways = [w for w in ways if not (now and w[1] in now.split(",") and (not w[2] or w[2] == value(flags, "--spec-draft-model")))]
        if experts and own and self.fits != "good":
            self._share(best["model"], best, attempt, length, ways)
        for name, way, file in ways if not (big and experts and own) else ():
            helper = {"spec_type": way, "spec_draft_model": file, "spec_draft_ngl": "all" if file else None, "spec_draft_n_max": 2 if experts else 3, "spec_draft_p_min": None}
            if not attempt(f"Guessing ahead with {name}", **helper) and own and value(best["model"].flags, "-ub") != "256":
                # MEASURED: with the card nearly full a helper made a model 2 to 7 times slower, and with smaller pieces it was 1.5 times as fast as without one
                attempt(f"Guessing ahead with {name}, and smaller pieces", ub=256, **helper)
        chosen = value(best["model"].flags, "--spec-type") or ""
        if "ngram-mod" in known and "ngram-mod" not in chosen:
            attempt("Also guessing from words it saw before" if chosen else "Guessing from words it saw before", spec_type=f"{chosen},ngram-mod" if chosen else "ngram-mod")
        if "draft-" in (value(best["model"].flags, "--spec-type") or ""):
            have = int(value(best["model"].flags, "--spec-draft-n-max") or 3)
            tries = {"short": 2, "medium": 4, "long": 6}[length]
            higher, lower = [n for n in AHEAD if n > have], [n for n in reversed(AHEAD) if n < have]
            for side in (lower, higher) if have > 2 else (higher, lower):      # walks on until it is no better, and then looks at the other side
                won, missed = False, 0
                for ahead in side:
                    if not tries or missed == (1 if side is lower and length != "long" else 2):
                        break
                    tries -= 1
                    better = attempt(f"Guessing {ahead} word{'s' if ahead > 1 else ''} ahead", spec_draft_n_max=ahead)
                    won, missed = won or better, 0 if better else missed + 1
                if won:
                    break
            if length == "long":                                 # MEASURED: far ahead only pays when it stops at the first doubt, and then seldom
                have = int(value(best["model"].flags, "--spec-draft-n-max") or 3)
                attempt("Guessing further, but only when sure", spec_draft_n_max=max(8, have), spec_draft_p_min=0.8)
        have = int(value(best["model"].flags, "-ub") or 512)
        left = best["row"].get("card") if own else None          # MB of the card that are free with the best so far
        sizes = {"short": (1024,), "medium": (*((256,) if own else ()), 1024, 2048), "long": (256, 1024, 2048)}[length]
        for batch in (n for n in sizes if n != have and not (big and own)):
            if left is None or (left < 2000 if batch == 256 else batch < 2048 or left > 2000 + 900):      # small ones only help a card that is full, and big ones need room
                attempt(f"Reading in pieces of {batch}", ub=batch)
        second = sorted((row["seconds"], str(program), name) for program, (row, name) in tested.items() if row["seconds"] and program != best["model"].program)
        if best["model"].program != model.program and first["seconds"]:
            second = sorted([*second, (first["seconds"], str(model.program or config.LLAMA_SERVER), "The build of before")])
        if length != "short" and second and best["model"].flags != flags:      # MEASURED: what helps one build can help another one more
            attempt(f"{second[0][2]}, with these settings", program=Path(second[0][1]))
        try:
            most = min(65536, gguf.facts(model.path)["context"] or 0)
        except (OSError, ValueError):
            most = 0
        if length == "short":                                    # MEASURED: it was cut to 4k to run at all, and with a conversation in half the memory the old length fitted again
            most = min(most, wanted) if first["seconds"] is None else 0
        while best["model"].context * 2 <= most and attempt(f"Remembering {best['model'].context * 2 // 1024}k tokens", 1.04, context=best["model"].context * 2):
            pass                                                 # a longer memory for nearly the same speed is a win too
        row = best["row"]
        changed = best["model"].flags != flags or best["model"].program != model.program or best["model"].context != first["context"] or first["seconds"] is None
        last = None
        if changed and first["seconds"] is not None:             # once more, so that a lucky try does not win
            row = self._try(stop, best["model"], "The best of these once more")
            old = self._try(stop, model, "The old settings once more")      # right after each other: this pair decides
            usual = old["seconds"] or first["seconds"]
            changed = row["seconds"] is not None and (row["seconds"] <= usual * margin or best["model"].context > first["context"] and row["seconds"] <= usual * 1.04)
            last = row if changed else old if old["seconds"] else None
        if length == "long" or changed and length == "medium":
            final = best["model"] if changed else model
            # MEASURED: one was three times as fast as before with an empty memory, and slower than before with a full one
            quick = lambda: not changed or ((self.now.get("held") or {}).get("speed") or 0) >= (first.get("writing") or 0) * 0.5
            held = self._fill(stop, final)
            if not (held and quick()) and final.context > first["context"]:      # the longer memory is what does not fit
                final = best["model"] = replace(final, context=first["context"])
                held = self._fill(stop, final)
            if changed and not (held and quick()):
                changed = False
                self.now["problem"] = f"The faster settings {'became slow' if held else 'ran out of memory'} in a long conversation, so nothing is changed."
        if changed:
            self.now["better"] = {"program": str(best["model"].program or config.LLAMA_SERVER), "flags": list(best["model"].flags), "context": best["model"].context}
            self.now["gain"] = round((usual if first["seconds"] else start["seconds"]) / row["seconds"], 2)
        if experts and big and own and (row.get("free") or 1e6) < 1500:
            self.now["advice"] = "This model fills nearly all memory of this computer. Close other programs while you use it."
        if changed and last and old.get("reading") and last["reading"] < old["reading"] * SLOWER_READING:
            # MEASURED on a big model: 1.6 times as fast at editing, and a long text was read three times slower. All in all it won, but one should know
            self.now["advice"] = " ".join(filter(None, (self.now["advice"], "With the faster settings it answers faster, and reads long texts slower. If you mostly work with long files, the old settings may suit you better.")))
        found = {"trials": self.now["trials"], "advice": self.now["advice"], "better": self.now["better"], "gain": self.now.get("gain"), "length": length, "held": self.now.get("held")}
        self._keep(model.key, tuned=found)                       # before the last comparison, so that stopping it loses nothing
        final = best["model"] if changed else model
        plain = self.now["plain"] = self._plain(stop, final, wanted, last)
        if plain.get("gain", 1) < 0.97 and not (model.environment or model.engine):      # nothing set at all is the fastest: then that is what it gets
            bare = {"program": str(config.LLAMA_SERVER), "flags": [], "context": min(wanted, final.context)}
            gain = round((self.now.get("gain") or 1) / plain["gain"], 2)
            self.now.update(better=bare, gain=gain, plain={name: 1 for name in plain})
            found.update(better=bare, gain=gain)
        self._keep(model.key, tuned={**found, "trials": self.now["trials"], "plain": self.now["plain"], "with": runs_with(model)})

    def _plain(self, stop, model, context, beside=None):
        """How much all the settings together are worth: the same file in llama-server as it comes, with nothing set but the length of the conversation.
        context: the length of before. Never a longer one that was only found now, because that alone could slow the plain one down and make the gain look bigger.
        beside: the row of the chosen settings, if it was measured just now. They run again right after it too, and the middle of both counts: MEASURED: the same settings took 74 and then 86 seconds
        on a laptop that got warm, which is more than some settings bring."""
        was = self._try(stop, replace(model, program=None, flags=(), environment={}, engine="", context=min(context, model.context)), PLAINLY)
        if was["seconds"] is None:
            return {"note": was["note"]}
        after = self._try(stop, model, "The chosen settings beside it")
        rows = [row for row in (beside, after) if row and row["seconds"]]
        if not rows:
            return {"note": after["note"]}
        middle = lambda name: sum(row.get(name) or 0 for row in rows) / len(rows)
        times = {name: round(middle(name) / was[name], 2) for name in ("writing", "reading", "editing", "thinking") if middle(name) and was.get(name)}
        return {"gain": round(was["seconds"] / middle("seconds"), 2), **times}

    @staticmethod
    def _fit(model, own):
        """(is it made of experts, of which only a few work on each word?, how it fits the graphics card: good, tight or big)"""
        try:
            experts = bool(gguf.facts(model.path).get("experts"))
            return experts, verdict(Shop.card_size(model.path), monitor.model_room()[0]) if own else "good"      # a chip that shares the computer's memory has nothing to share out
        except (OSError, ValueError):
            return False, "good"

    def _share(self, model, best, attempt, length, ways):
        """A model with experts that is too big for the card: how much of the card stays free, in which pieces it reads, and does guessing ahead still pay?
        MEASURED on seven of them: llama-server fills the card too far by itself. With 2 or 3 GB left free they wrote 1.3 to 2.2 times as fast, and with bigger pieces read 2 to 4 times as fast."""
        program = model.program or config.LLAMA_SERVER
        alone = {"ngl": None, "ncmoe": None, "moe_cache_mib": None, "moe_cache_cpu_share": None, "load_mode": None}      # llama-server can only leave room when it may share out by itself
        if knows(program, "--fit-target"):
            if self.fits == "tight":
                attempt("2 GB of the card stay free", fit_target=2048, **alone)
                return
            attempt("2 GB of the card stay free, and it reads in bigger pieces", fit_target=2048, ub=1024, b=2048, **alone)
            attempt("3 GB of the card stay free, and it reads in even bigger pieces", fit_target=3072, ub=2048, b=2048, **alone)
            if length == "long" and value(best["model"].flags, "--fit-target"):
                attempt("The same, without the bigger pieces", ub=None, b=None)
        about = gguf.facts(model.path)
        layers, some = about["layers"], sharing(Shop.card_size(model.path), monitor.model_room()[0], about["layers"])
        if some and knows(program, "--n-cpu-moe") and (length != "short" or not knows(program, "--fit-target")):
            attempt(f"Experts of {some} of {layers} layers on the processor", ngl="all", ncmoe=some, fit_target=None, load_mode=None)
            if value(best["model"].flags, "-ncmoe") and length != "short":       # one step to each side of what was reckoned
                step, have = max(1, layers // 12), int(value(best["model"].flags, "-ncmoe"))
                if not (have > step and attempt(f"Experts of {have - step} of {layers} layers on the processor", ncmoe=have - step)) and have < layers:
                    attempt(f"Experts of {min(layers, have + step)} of {layers} layers on the processor", ncmoe=min(layers, have + step))
            if value(best["model"].flags, "-ncmoe") and value(best["model"].flags, "-ub") != "2048":
                attempt("Reading in pieces of 2048", ub=2048, b=2048)
        pieces = {"ub": value(best["model"].flags, "-ub"), "b": value(best["model"].flags, "-b")}
        room = {"fit_target": 3072} if value(best["model"].flags, "--fit-target") else {}      # MEASURED: the helper needs room of its own, so 3 GB were better than 2 with one
        for name, way, file in ways:
            helper = {**room, "spec_type": way, "spec_draft_model": file, "spec_draft_ngl": "all" if file else None, "spec_draft_n_max": 2, "spec_draft_p_min": None}
            won = attempt(f"Guessing ahead with {name}", ub=None, b=None, **helper)
            if length != "short" and pieces["ub"] and attempt(f"Guessing ahead with {name}, and bigger pieces", **pieces, **helper) or won:
                break

    def _fill(self, stop, model):
        """Does it still work when its memory is nearly full? Settings that are fast and then stop in the middle of a long job are useless."""
        self.now["doing"] = "Filling its memory with a long text"
        self._say(self.now["doing"], phase="loading", part=0.97)
        row = {"name": f"A long text, {model.context * 85 // 100 // 1024}k tokens", "context": model.context, "seconds": None, "note": "", "state": "running"}
        self.now["trials"].append(row)
        self.models.unload()
        self.models.catalogue = {model.key: model}
        lines = [f"Letter {i}: box {i * 31 % 997}, sent on day {i * 7 % 365}, {['paper', 'glass', 'wool', 'copper', 'salt'][i % 5]} for house {i * 53 % 811}." for i in range(model.context // 8)]
        try:
            self.models.load(model.key, stop)
            each = self.models.count_tokens([{"role": "user", "content": "\n".join(lines[:200])}]) / 200
            lines = lines[:max(20, int((model.context * 0.85 - 200) / each))]
            for n, (word, number) in enumerate(FACTS):           # at 5, 35, 65 and 95 percent
                lines.insert(int(len(lines) * (0.05 + 0.3 * n)), f"The secret number of the {word} is {number}.")
            self._say(self.now["doing"], phase="writing")
            begun = time.monotonic()
            reply = self._ask(stop, "\n".join(lines) + "\n\nHidden above are the secret numbers of four things. List each thing with its number.", 1200 if model.always_thinks else 120, temperature=0)      # one that always thinks was cut off before it answered, and looked forgetful
            held = {"tokens": reply.prompt_tokens, "seconds": round(time.monotonic() - begun), "found": sum(number in reply.text for _, number in FACTS), "speed": reply.speed, "free": monitor.free_mb()}
            row.update(state="done", won=False, note=f"Held: read in {held['seconds']} s, {held['found']} of 4 hidden facts found, {held['free'] / 1024:.1f} GB still free")
            self.now["held"] = held
        except (LowMemory, ModelError) as error:
            row.update(state="failed", note="It ran out of memory" if isinstance(error, LowMemory) else f"It stopped: {str(error)[:120]}")
        if row["state"] == "done" and held["free"] < ROOM_LEFT:
            row.update(state="failed", note=f"It ran, but only {held['free']} MB stayed free. That is too little to be safe")
        self._show()
        return row["state"] == "done"

    # ------------------------------------------------------------ what it knows
    def _quiz(self, visit, stop, model):
        self.now["doing"] = "Loading the model"
        self.models.catalogue = {model.key: model}
        self.models.load(model.key, stop)
        asked, thinks = knowledge.pick(self.now["length"]), model.always_thinks
        for number, (kind, question, pattern) in enumerate(asked):
            self._say(f"Question {number + 1} of {len(asked)}", phase="writing", part=number / len(asked))
            # one that always thinks needs room for that, or it is cut off before it has answered
            ask = lambda: self.models.chat([{"role": "system", "content": knowledge.HOW}, {"role": "user", "content": question}], thinking=thinks, budget=min(2000, model.context // 3), max_tokens=400 if thinks else 120, stop=stop, temperature=None if thinks else 0.1)
            reply = ask()
            if not reply.text.strip() and not thinks:            # MEASURED: one thought although it was told not to, never came to an answer, and got 0 of 54
                thinks = True
                reply = ask()
            self.now["rows"].append({"kind": kind, "question": question, "answer": reply.text.strip()[:300], "right": knowledge.right(pattern, reply.text)})
            self._show()
        self._keep(model.key, quiz={"length": self.now["length"], "exam": EXAM, "with": answers_with(model), "rows": self.now["rows"]})

    # ------------------------------------------------------------ official tests
    def _exam(self, visit, stop, model):
        """Every question once, without a second try and always the same way, so that the score can stand beside others. A test that was stopped goes on where it was."""
        which = self.now["mode"]
        if which == exams.CODE and not config.SANDBOX_PYTHON.exists():
            raise ModelError("The programs that run the code are not on this computer. docs/SETUP.md says where they go.")
        self.now["doing"] = "Fetching the questions"
        self._say(self.now["doing"], phase="loading", part=0)
        try:
            asked = exams.questions(which)
        except CommandError as error:
            raise ModelError(str(error)) from None
        kept = self.results.get(model.key, {}).get("exams", {}).get(which) or {}
        warm = bool(model.always_thinks)                         # MEASURED: always with the likeliest word, some think in circles until they are cut off. One lost a third of its score by it
        if warm and not kept.get("warm"):
            kept = {}
        rows, wrong = list(kept.get("rows", [])), list(kept.get("wrong", []))
        done = {r["id"] for r in rows}
        many = len(asked) if self.now["length"] == "long" else exams.SAMPLE
        todo = [t for t in asked[:many] if t["id"] not in done]
        self.now["doing"] = "Loading the model"
        self.models.catalogue = {model.key: model}
        place = Path(config.PROJECTS_DIR / TRIALS)
        place.mkdir(parents=True, exist_ok=True)

        def save():
            self.now["exam"] = exams.score(which, rows)
            told = {**self.results.get(model.key, {}).get("exams", {}), which: {**self.now["exam"], "rows": rows, "wrong": wrong, "thinking": model.always_thinks, "warm": warm, "file": model.path.name}}
            self._keep(model.key, exams=told)

        try:
            sandbox.share(place, sandbox.sid_text("model-test"), "edit")
            self.models.load(model.key, stop)
            room = min(4000 if which == exams.CODE else 2000, model.context // 3)
            for number, task in enumerate(todo):
                self._say(f"Question {len(rows) + 1} of {many}", phase="writing", part=number / len(todo))
                reply = self.models.chat([{"role": "user", "content": exams.ask(which, task)}], thinking=model.always_thinks, budget=max(1000, min(8000, model.context - 2 * room)), max_tokens=room, temperature=None if warm else 0, stop=stop)
                marks, problem = exams.judge(which, task, reply.text, place, "model-test", stop)
                if stop.is_set():                                # its program was stopped too, which is not its fault
                    raise Stopped
                rows.append({"id": task["id"], "marks": marks})
                if not all(marks) and len(wrong) < exams.KEPT:
                    wrong.append({"id": task["id"], "ask": task["ask"][:1500], "answer": reply.text.strip()[:3000], "problem": problem})
                self.now["exam"] = exams.score(which, rows)
                if len(rows) % 5 == 0:
                    save()
                self._show()
        finally:
            shutil.rmtree(place, ignore_errors=True)
            if rows:
                save()
        self.now["done"] = True

    # ------------------------------------------------------------ programming tasks with known answers
    def _code(self, visit, stop, model):
        """Every task gets one try, and one more with the error message, as in a real job. Both with thinking if the model can: without it the first try was a different test for each model. It is saved after every task, and a test that was stopped goes on where it was."""
        here = languages.available()
        tasks = [(language, name) for language, names in MIX[self.now["length"]] if ("page" if language == "js" else language) in here for name in names if language != "python" or config.SANDBOX_PYTHON.exists()]
        if not tasks:
            raise ModelError("The programs that run the code are not on this computer. docs/SETUP.md says where they go.")
        self.now["doing"] = "Loading the model"
        self.models.catalogue = {model.key: model}
        part = self.results.get(model.key, {}).get("code_part") or {}
        if part.get("length") == self.now["length"] and part.get("exam") == CODE_EXAM and still(part, answers_with(model)):
            self.now["rows"] = list(part["rows"])
        done = {(r["language"], r["task"]) for r in self.now["rows"]}
        project = "model-test"
        folder = Path(config.PROJECTS_DIR / TRIALS)
        folder.mkdir(parents=True, exist_ok=True)
        try:
            sandbox.share(folder, sandbox.sid_text(project), "edit")
            self.models.load(model.key, stop)
            for number, (language, name) in enumerate(tasks):
                if (exercises.NAMES[language][0], name) in done:
                    continue
                if hopeless(self.now["rows"], self.now["length"]):             # it fails over and over: the rest would only take time
                    self.now["rows"].append({"language": exercises.NAMES[language][0], "task": name, "passed_on": 0, "problem": "", "speed": 0, "code": "", "tokens": 0, "seconds": 0, "skipped": True})
                    continue
                self._say(f"{exercises.NAMES[language][0]}: {name}", phase="writing", part=number / len(tasks))
                self.now["rows"].append(self._solve(stop, model, language, name, folder, project))
                self._keep(model.key, code_part={"length": self.now["length"], "exam": CODE_EXAM, "with": answers_with(model), "rows": self.now["rows"]})
                self._show()
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        self._keep(model.key, code={"length": self.now["length"], "exam": CODE_EXAM, "with": answers_with(model), "rows": self.now["rows"]}, code_part=None)

    def _solve(self, stop, model, language, name, folder, project):
        solve, text, cases = {**exercises.TASKS, **exercises.HARD, **expert.TASKS, **mending.TASKS}[name]
        answers, begun = [solve(c) for c in cases], time.monotonic()
        messages = [{"role": "system", "content": exercises.instructions(language)}, {"role": "user", "content": text + "".join(f"\n\nExample: the text {c!r} gives {a!r}" for c, a in list(zip(cases, answers))[:2 if name in expert.TASKS else 1])}]
        row = {"language": exercises.NAMES[language][0], "task": name, "passed_on": 0, "problem": "", "speed": 0, "code": "", "tokens": 0}
        # MEASURED: with 2,000 tokens of thinking good models were stopped in the middle, and looked worse than they are
        contest, thinks = self.now["length"] == "contest", model.always_thinks or model.can_think
        most = min(7000 if contest else 3000, model.context // 3)
        budget = max(1000, min({"short": 2000, "medium": 4000, "contest": 8000, "long": 8000}[self.now["length"]], model.context - 2 * most - 2000))
        if speed := ((self.results.get(model.key, {}).get("quick") or {}).get("writing") or 0):      # a slow one is not waited for all night
            budget = max(1000, min(budget, int(speed * MINUTES * 60) - most))
        row["tries"] = []                                        # all of them are kept, to see later whose fault it was
        for number in (1, 2):
            ask = lambda: self.models.chat(messages, thinking=thinks, budget=budget, max_tokens=most, stop=stop)
            reply = ask()
            if not reply.text.strip() and not thinks:            # it thought although it was told not to
                thinks, reply = True, ask()
            code, cut = exercises.code_in(reply.text), reply.finish == "length"
            row.update(speed=reply.speed, code=code[:14000], tokens=row["tokens"] + reply.tokens)
            passed, problem = exercises.try_out(language, code, cases, answers, folder, project)
            if passed < len(cases) and (cut or not code.strip()):
                problem = "The reply was cut off before the program was finished. Write a shorter program." if cut else "There was no program in the reply."
            row["tries"].append({"passed": passed, "problem": str(problem or "")[:600], "code": code[:14000], "tokens": reply.tokens, "cut": cut, "thinking": thinks})
            row.update(passed=max(passed, row.get("passed", 0)), of=len(cases))
            if passed == len(cases):
                row.update(passed_on=number, problem="")
                break
            row["problem"] = str(problem)[:600]
            messages += [{"role": "assistant", "content": reply.text or "(nothing)"}, {"role": "user", "content": f"That is not right. {problem}\nSend the whole corrected file."}]
        row["seconds"] = round(time.monotonic() - begun)
        return row
