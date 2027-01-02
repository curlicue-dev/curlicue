"""Finds the best model for this computer: fetches one that fits, checks it, makes it faster, and with several of them finds out which is good for what.

After the check the model can be used. The slow part waits until nobody uses the computer and it is plugged in, and stops when
somebody comes back. Every step is written down, so it goes on after Curlicue was closed.
"""
import json
import re
import threading
import time
from pathlib import Path

import config
from harness import gguf, monitor, speeds, strata
from harness import files
from harness.files import CommandError
from harness.shop import SPARE, shares_well, verdict
from harness.workshop import CODE_EXAM, EXAM

FILE = config.DATA_DIR / "finder.json"
JOBS = (("chat", "Chat"), ("code", "Code"), ("quick", "Speed"))
GOALS = ("all", "code", "small")
AWAY, BACK = 120, 5                  # seconds without mouse and keys: then nobody is there, and then somebody is back
USUAL_SPEED = 6 * 10**6              # bytes a second, until a download shows its own
MOST = 4                             # so many models are compared at most. Each takes 10 to 30 minutes
STEPS = {"get": ("Getting it", 8), "check": ("Trying it out", 1), "guess": ("Looking for a helper", 1), "tune": ("Making it faster", 8), "strata": ("Getting Strata", 2), "know": ("Asking what it knows", 2), "code": ("Letting it write code", 8)}      # words, and its share of the bar
MODES = {"check": ("quick", "short"), "tune": ("setup", "short"), "know": ("quiz", "medium"), "code": ("code", "contest")}
SLOW = 6                             # tokens a second: below this, waiting for an answer is no fun


QUANT = re.compile(r"-(ud|i1|iq\d|q\d|tq\d|bf16|f16|f32|fp\d+|mxfp\d+|apex|qat|gguf)(-|$)")
PIECES = re.compile(r"-\d{5}-of-\d{5}$")


def family(name):
    """Which model a file is, whatever its size and whoever packed it: "name-4-26B-A4B-it-UD-Q4_K_XL.gguf" and "Name_4_26b_it_a4b.Q5.gguf" are the same one."""
    text = PIECES.sub("", re.sub(r"[_. ]+", "-", re.sub(r"\.gguf$", "", name.lower())))
    if cut := QUANT.search(text):
        text = text[:cut.start()]
    return frozenset(w for w in text.split("-") if w and w not in ("it", "instruct", "chat"))


class Finder:
    def __init__(self, shop, workshop, tell=lambda message: None, busy=lambda: False, file=None, strata=None, engines=None):
        self.shop, self.workshop, self.tell, self.busy, self.file, self.strata, self.engines = shop, workshop, tell, busy, file or FILE, strata, engines
        self.lock, self.wake, self.closing = threading.RLock(), threading.Event(), False
        self.waits = ""                                          # what it waits for: busy, away, power or online
        self.asked = 0                                           # when an engine was asked for last
        self.doing, self.since = None, 0                         # (key, step) that runs now, and since when
        self.send = None                                         # sends the answers of the tests to the user's own repository
        self.saved = files.kept(self.file, {"state": "off"}, lambda s: isinstance(s["state"], str) and all(isinstance(m, dict) and (s["state"] == "done" or "key" in m and isinstance(m["done"], list)) for m in s.get("models", [])) and (s["state"] in ("off", "done") or "models" in s))
        if len(self.saved.get("models", ())) > 1 and self.saved.get("exam") != [EXAM, CODE_EXAM]:      # compared with other questions: that choice is not worth much
            if self.saved["state"] == "done":
                self.saved = {"state": "off", "picks": self.saved.get("picks", []), "mine": self.saved.get("mine", {})}
            else:                                                # a newer version came in the middle: only those questions are asked again
                self.saved["exam"] = [EXAM, CODE_EXAM]
                for item in self.saved["models"]:
                    item["done"] = [s for s in item["done"] if s not in ("know", "code")]
        if self.saved.get("last", {}).get("exam", [EXAM, CODE_EXAM]) != [EXAM, CODE_EXAM]:
            del self.saved["last"]

    # ------------------------------------------------------------ what is there, and what would be good
    @staticmethod
    def _models():
        """All models to talk to that are here, by their keys: {key: (name, path)}. Private ones are left alone."""
        found = {k: (t["name"], Path(t["path"])) for k, t in config.linked().get("models", {}).items()}
        if not config.NO_MODELS:
            found.update({k: (m.name, m.path) for k, m in config.MODELS.items() if m.chat_about})
        return {k: v for k, v in found.items() if v[1].exists() and k not in config.PRIVATE_MODELS}

    @staticmethod
    def _shared(key):
        """Is it set up to keep a part in the computer's memory? Then it may be bigger than the graphics card."""
        return key in config.MODELS and any("cpu-moe" in str(f) or str(f) in ("-ncmoe", "-ot", "--override-tensor", "--fit-target", "-fitt") for f in config.MODELS[key].flags)

    def here(self):
        """All that are here, the biggest first. over: bigger than the graphics memory, and not known to run well all the same. Some do, because
        they use only a small part of themselves for each word, so the user may compare those too."""
        room, own = monitor.model_room()
        rows = [{"key": k, "name": name, "mb": round(self.shop.card_size(path))} for k, (name, path) in self._models().items()]
        quick = lambda key: ((self.workshop.results.get(key) or {}).get("quick") or {}).get("writing") or 0
        return sorted(({**r, "over": verdict(r["mb"], room) == "big" and not self._shared(r["key"]) and quick(r["key"]) < SLOW and not shares_well(r["mb"], self._experts(r["key"]), own)} for r in rows), key=lambda r: -r["mb"])

    def _big(self, mb):
        """Is a file of this size too big for the graphics card alone? Only then can Strata win anything, and only with a card."""
        return bool(self.strata and monitor.own_card() and mb > monitor.own_card() * 0.9)

    def _experts(self, key):
        """Is it made of many parts, of which only a few work on each word? Only those can be shared out between the card and the memory."""
        try:
            return bool(gguf.facts(self._models()[key][1]).get("experts"))
        except (KeyError, OSError, ValueError):
            return False

    def _runs(self, key):
        """Can Strata run it, and win anything?"""
        return self._experts(key) and strata.runs(self._models()[key][1])

    def _twin(self, pick, here):
        """The suggested model may be here in another size, or under another name: (is it in use, its name), or None."""
        wanted, linked = family(pick["files"][0]), self._models()
        same = [k for k, (_, path) in linked.items() if family(path.name) == wanted]
        if same:
            usable = next((r["name"] for r in here if r["key"] in same and not r["over"]), None)
            return (True, usable) if usable else ("big", linked[same[0]][0])
        rows = [{"file": path} for _, path in linked.values()]
        loose = next((f for f in [*self.shop.loose(rows), *self.shop.elsewhere(rows)] if family(f["name"]) == wanted), None)
        return ("loose", loose["name"], loose["path"]) if loose else None

    def offer(self, goal="all"):
        """The model that suits, with everything the window says about it, and the ones that are here already."""
        if goal not in GOALS:
            raise CommandError("Choose what it is for.")
        seen = self.shop.starters()
        pick = next((p for p in seen["picks"] if p["kind"] == goal), None) or seen["picks"][0]
        better = next((p for p in self.shop.starters(roomy=True)["picks"] if p["kind"] == pick["kind"]), None)      # a full disk must not quietly mean a weaker model
        better = better if better and better["files"][0] != pick["files"][0] and better["bytes"] > pick["bytes"] else None
        here = self.here()
        twin = None if pick["have"] else self._twin(pick, here)
        others = [f for f in self.shop.elsewhere([{"file": path} for _, path in self._models().values()]) if f["fits"] != "big" and (not twin or f["path"] not in twin)][:4]
        well = [r for r in here if not r["over"]]
        few = {r["key"] for r in (well if len(well) <= MOST else [*well[:MOST - 1], well[-1]])}      # with many: the biggest, and the smallest for quick answers
        big = [r["key"] for r in here if self._big(r["mb"]) and self._runs(r["key"])]
        missing = bool(self.engines and self.engines.missing())
        return {"engine": self.engines.offer() if self.engines else None, "fetch_program": missing, "strata": {**self.strata.view(seen["chip"]), "for": big, "pick": strata.may_run(pick["files"][0]) and self._big(pick.get("mb") or pick["bytes"] / 2**20)} if self.strata else None,
                "better": {"name": better["name"], "bytes": better["bytes"], "wants": better["bytes"] + SPARE - seen["free"]} if better else None,
                "elsewhere": others, "goal": goal, "pick": None if pick["have"] or twin and twin[0] is True else pick, "twin": {"how": twin[0], "name": twin[1], "path": twin[2] if len(twin) > 2 else ""} if twin and twin[0] is not True else None,
                "here": [{**r, "chosen": r["key"] in few} for r in here], "chip": seen["chip"], "free": seen["free"], "program": seen["program"] or missing, "minutes": round(self._guess(pick["bytes"] if pick and not (twin and twin[0] is True) else 0, missing) / 60)}

    # ------------------------------------------------------------ the user's buttons
    def start(self, goal="all", get=True, keys=None, helpers=False, send=False, strata=False, build=False):
        """keys: which of the models here are compared, or None for the usual ones. helpers: fetch a predictor for those that have none, if their makers offer one.
        send: put the answers of the tests into the user's own private repository after each step.
        strata: try the models that are too big for the graphics card with a second engine as well, and fetch that engine first if it is not here.
        build: fetch the version of the program that was made for this graphics card, and see whether it is faster. If not, it goes again."""
        with self.lock:
            if self.saved["state"] == "on":
                raise CommandError("It is looking already.")
            offer = self.offer(goal)
            if not offer["program"]:
                raise CommandError("The program that runs models is missing. Run the installer again while you are online.")
            if offer["fetch_program"]:                           # beside the download of the model
                self._fetch_engine("vulkan")
            models = [{"key": m["key"], "name": m["name"], "done": []} for m in offer["here"] if (m["chosen"] if keys is None else m["key"] in keys)]
            for item in models if helpers else ():
                item["guess"] = True                             # one that has its helper is ticked off at once, and the steps of all stand in line
            for item in models if strata else ():
                item["second"] = item["key"] in offer["strata"]["for"]
            pick = offer["pick"] if get else None
            if pick:
                try:
                    self.shop.download(pick["repo"], pick["files"])
                except CommandError as error:
                    if "on its way" not in str(error):
                        raise
                models.insert(0, {"key": "", "name": pick["name"], "repo": pick["repo"], "files": pick["files"], "bytes": pick["bytes"], "done": [], "second": bool(strata and offer["strata"]["pick"])})
            if not models:
                raise CommandError("There is no model here yet.")
            self.saved = {"state": "on", **self._kept(), "goal": goal, "models": models, "exam": [EXAM, CODE_EXAM], "now": False, "send": bool(send), "begun": time.time(), "build": "wanted" if build and offer["engine"] else ""}
            self._changed()
        self.wake.set()

    def hurry(self):
        """Somebody wants it now, and does not mind that the computer is busy."""
        self.saved["now"] = True
        self._changed()
        self.wake.set()

    def stop(self):
        with self.lock:
            if self.saved["state"] == "on":
                self.saved.update(state="stopped", problem="")
                if (item := self._next()[0]) and not item["key"] and self.shop.load["state"] == "running" and self.shop.load.get("repo") == item["repo"]:
                    self.shop.cancel()
                if self.engines and self.engines.doing:
                    self.engines.stop()                          # what is here already is kept
            self._changed()
        self.give_way()

    def go_on(self):
        with self.lock:
            if self.saved["state"] != "stopped":
                raise CommandError("There is nothing to go on with.")
            item, step = self._next()
            if step == "get":
                for left in [i for i in self.shop.unfinished if i["repo"] == item["repo"] and i["files"] == item["files"]]:
                    self.shop.carry_on(self.shop._id(left))
                if self.shop.load.get("repo") != item["repo"] or self.shop.load["state"] not in ("running", "checking"):
                    if not self._key_of(item) and not any(i["repo"] == item["repo"] for i in self.shop.waiting):
                        self.shop.download(item["repo"], item["files"])      # it is not in the list any more, so it is fetched again
            if self.engines:
                self.engines.problem = ""
            self.saved.update(state="on", problem="")
            self._changed()
        self.wake.set()

    def forget(self):
        """Back to the question. What was measured stays with the models, and the result can be had back."""
        self.stop()
        if self.saved.get("build"):
            self.engines.tidy()
        self.saved = {"state": "off", **self._kept()}
        self._changed()

    def back(self):
        """The result from before "Look for another", if the user thinks better of it."""
        with self.lock:
            if self.saved["state"] == "on" or "last" not in self.saved:
                raise CommandError("There is no earlier result to go back to.")
            self.saved = {**self.saved["last"], "mine": self.saved.get("mine", {})}
            self._changed()

    def _kept(self):
        """What outlives a comparison."""
        last = {k: v for k, v in self.saved.items() if k not in ("last", "mine")} if self.saved["state"] == "done" else self.saved.get("last")
        return {"picks": self._found(), "mine": self.saved.get("mine", {}), **({"last": last} if last else {})}

    def give_job(self, job, key):
        """The user's own choice for a job, before anything that was measured. "": the measured one again. Answers the choice before this one."""
        if job not in dict(JOBS) or key and key not in config.MODELS:
            raise CommandError("There is no such model.")
        with self.lock:
            mine = dict(self.saved.get("mine", {}))
            before = mine.pop(job, "")
            if key:
                mine[job] = key
            self.saved["mine"] = mine
            self._changed()
        return before

    def picks(self):
        """Which model is for what, for the top of the model menus: [{"jobs": ["Chat"], "key", "mine": ["Chat"]}]. What the user chose goes before what was measured."""
        mine = {job: key for job, key in self.saved.get("mine", {}).items() if key in config.MODELS}
        found, rows = {name: p["key"] for p in self._found() for name in p["jobs"]}, {}
        for job, name in JOBS:
            if key := mine.get(job) or found.get(name):
                row = rows.setdefault(key, {"jobs": [], "key": key, "mine": []})
                row["jobs"].append(name)
                row["mine"] += [name] if job in mine else []
        return list(rows.values())

    def _found(self):
        """What the last comparison chose. Code only for somebody who asked for that. It outlives the comparison itself."""
        saved = self.saved
        if saved["state"] != "done" or len(saved["models"]) < 2:
            return [p for p in saved.get("picks", []) if p["key"] in config.MODELS]
        best, rows = self.view()["chosen"], {}
        for job, name in JOBS:
            if best.get(job) in config.MODELS and (job != "code" or saved.get("goal") == "code"):
                rows.setdefault(best[job], []).append(name)
        return [{"jobs": jobs, "key": key} for key, jobs in rows.items()]

    def give_way(self):
        """Something else wants the model now."""
        if self.doing:
            self.workshop.step_aside()

    def close(self):
        self.closing = True
        self.wake.set()
        self.give_way()

    # ------------------------------------------------------------ the work
    def watch(self):
        """Called once, when the app starts."""
        def run():
            awake = False

            def rouse():
                nonlocal awake
                if (want := self._wants_awake()) != awake:
                    awake = want
                    monitor.stay_awake(want)                     # it holds for this thread, and ends with it
            while not self.closing:
                try:
                    rouse()
                    again = self.turn()
                except Exception as error:                       # noqa: BLE001  (whatever it is: the window says it, and the button tries again)
                    self.saved.update(state="stopped", problem=str(error)[:300])
                    self._changed()
                    again = False
                if not again:
                    rouse()                                      # before a long rest
                    self.wake.wait(5 if self.saved["state"] == "on" else 3600)
                    self.wake.clear()
        threading.Thread(target=run, daemon=True).start()

    def _wants_awake(self):
        """A computer that falls asleep in the middle finds out nothing. Not on its battery, and not for a connection that may never come back."""
        return self.saved["state"] == "on" and self.waits != "online" and bool(monitor.reading()["plugged_in"])

    def _steps(self, item):
        if item.get("engine"):                                   # Strata tunes itself, so that step only measures it against the plain program. It is asked the same questions, because fast and wrong is worth nothing
            return ["check", "tune", "know", "code"]
        steps = (["get"] if "repo" in item else []) + ["check"] + (["guess"] if item.get("guess") else []) + ["tune"] + (["strata"] if item.get("second") else [])
        if len(self.saved["models"]) > 1:                        # with only one there is nothing to compare
            steps += ["know", "code"]
        return steps

    def left(self):
        """About how many seconds of work are left, without the download. Each kind of step takes as long as it took the other models here; before the first one, its share of the bar in minutes."""
        took, rest = self.saved.get("took", {}), 0
        timed = sum(map(sum, took.values()))
        pace = timed / sum(STEPS[s][1] * 60 * len(t) for s, t in took.items()) if timed else 1
        usual = lambda step: sum(took[step]) / len(took[step]) if took.get(step) else STEPS[step][1] * 60 * pace
        for item in self.saved["models"]:
            if item.get("failed"):
                continue
            if "repo" in item and "get" not in item["done"]:
                load = self.shop.load
                mine = load.get("repo") == item["repo"] and load["state"] == "running" and load.get("speed")
                rest += (load["total"] - load["done"]) / load["speed"] if mine else item.get("bytes", 0) / USUAL_SPEED
            for step in self._steps(item):
                if step in item["done"] or step == "get" or item["key"] and step in MODES and self._known(item["key"], step) and not (step == "tune" and item.get("anew")):
                    continue
                whole = usual(step)
                if self.doing == (item["key"], step):
                    gone, part = time.monotonic() - self.since, (getattr(self.workshop, "meter", None) or {}).get("part") or 0
                    if part > 0.25:                              # early on, the meter says little
                        whole = (whole + gone / part) / 2
                    whole = max(whole - gone, whole * 0.05)
                rest += whole
                if step == "strata":                             # the same model once more, with all its tests
                    rest += sum(usual(s) for s in self._steps({"engine": True}))
        if self.engines and (self.saved.get("build") == "wanted" or self.engines.doing):
            doing = self.engines.doing or {}
            rest += doing.get("left") or (self.engines.offer() or {}).get("megabytes", 0) * 10**6 / USUAL_SPEED
        return round(rest)

    @staticmethod
    def _guess(size, missing):
        """Seconds from nothing to one model that is ready and fast, before anything has been measured."""
        return (size + missing * 30 * 10**6) / USUAL_SPEED + (STEPS["check"][1] + STEPS["tune"][1]) * 60

    def _next(self):
        """The first steps of all models come before the slow ones. Then one model after the other, so that it can stay open from one test to the next."""
        items = [i for i in self.saved.get("models", []) if not i.get("failed")]
        open_steps = lambda item: [s for s in self._steps(item) if s not in item["done"]]
        for wanted in ("get", "check", "guess"):
            for item in items:
                if wanted in open_steps(item):
                    return item, wanted
        return next(((i, open_steps(i)[0]) for i in items if open_steps(i)), (None, ""))

    def turn(self):
        """Does the next step, if it is time for it. True: another one may follow at once."""
        if self.saved["state"] != "on":
            self.workshop.let_go()
            return False
        item, step = self._next()
        if not item:
            self.workshop.let_go()
            self._choose()
            return False
        if step == "get":
            return self._arrived(item)
        if self.engines and self.engines.missing():
            return self._engine("vulkan")
        if step == "guess":
            return self._helper(item)
        if step == "strata":
            return self._second(item)
        if step == "tune" and self.saved.get("build") == "wanted":
            return self._engine((self.engines.offer() or {}).get("kind")) if self.engines else self._built("no")
        if self._known(item["key"], step) and not (step == "tune" and item.get("anew")):
            item.setdefault("before", []).append(step)           # an earlier test still holds
            return self._tick_off(item, step)
        waits = self._waits_for("first" if item.get("engine") and step == "check" else step)      # its first start takes long, so nobody should be at the computer
        if waits != self.waits:
            self.waits = waits
            self._changed()
        if waits:
            self.workshop.let_go()
            return False
        return self._run(item, step)

    def _waits_for(self, step):
        if self.busy() or self.shop.load["state"] in ("running", "checking") and step != "check":
            return "busy"
        if step == "check" or self.saved["now"]:                 # it takes a minute, and somebody waits for it
            return ""
        return "away" if not monitor.away(AWAY) else "" if monitor.reading()["plugged_in"] else "power"

    def _known(self, key, step):
        """It was measured before, here or with the buttons under Models."""
        had = self.workshop.results.get(key, {})
        if step in ("know", "code"):                             # only the same questions say who is better
            last = had.get(MODES[step][0]) or {}
            return last.get("exam") == (EXAM if step == "know" else CODE_EXAM) and last.get("length") == MODES[step][1] and not (step == "know" and silent(last.get("rows"))) and self.workshop.holds(key, MODES[step][0])
        if step == "tune":                                       # tuned by an older version: then nobody knows yet how it runs without any settings
            return "plain" in (had.get("tuned") or {}) and self.workshop.holds(key, "tuned")
        return bool(had.get("quick"))

    def _tick_off(self, item, step):
        with self.lock:
            item["done"].append(step)
            self._changed()
        return True

    def _fetch_engine(self, kind):
        try:
            self.engines.install(kind)
        except CommandError:                                     # it is on its way already
            pass

    def _engine(self, kind):
        """The program itself, when it is missing, or the version of it for this graphics card. Without the first nothing goes on, and without the second all the rest does."""
        store = self.engines
        if store.doing:
            if self.waits:
                self.waits = ""
                self._changed()
            return False
        if not kind or kind != "vulkan" and store.offer()["here"]:
            return self._built("here" if kind else "no")
        if store.problem and not store.lost:
            if kind != "vulkan":
                self.saved["build_problem"] = store.problem
                return self._built("no")
            self.saved.update(state="stopped", problem=store.problem)
            self._changed()
            return False
        self.waits = "online" if store.lost else ""
        self._changed()
        if not store.lost or time.monotonic() - self.asked > 30:  # without a connection it is tried now and then
            self.asked = time.monotonic()
            self._fetch_engine(kind)
        return False

    def _built(self, how):
        self.saved["build"] = how
        if how == "here":                                        # what was the fastest without it may not be so any more
            for item in self.saved["models"]:
                item["anew"] = item.get("anew") or not item.get("engine")
        self.waits = ""
        self._changed()
        return True

    def _key_of(self, item):
        return next((k for k, (_, path) in self._models().items() if path.name == Path(item["files"][0]).name and path.parent.name == item["repo"].split("/")[1].lower()), "")

    def _arrived(self, item):
        """Is the download here?"""
        key = self._key_of(item)
        load, mine = self.shop.load, [i for i in (*self.shop.unfinished, *self.shop.waiting) if i["repo"] == item["repo"]]
        running = load["state"] in ("running", "checking") and load.get("repo") == item["repo"]
        if key and not running and not mine:
            item["key"], self.waits = key, ""
            return self._tick_off(item, "get")
        if self.closing:
            return False                                         # it was only broken off for the end
        if not running and mine and mine[0] in self.shop.unfinished and not mine[0].get("lost") and (mine[0].get("halted") or mine[0].get("problem")):
            self.saved.update(state="stopped", problem=mine[0].get("problem") or "The download was stopped.")
        elif not running and not mine and not key:
            self.saved.update(state="stopped", problem=load.get("problem") or "The download is not there any more. Start again to fetch it.")
        self.waits = "online" if not running and mine and mine[0].get("lost") else ""
        self._changed()
        return False

    def _helper(self, item):
        """A predictor for a model that has none. If there is none, or it cannot be fetched now, the model is tuned without it."""
        path = self._models().get(item["key"], ("", Path()))[1]
        if "fetching" not in item:
            try:
                found = self.shop.find_predictor(item["key"])
                if found.get("repo"):
                    self.shop.download(found["repo"], found["files"], beside=item["key"])
                    item["fetching"] = found["repo"]
                    self._changed()
                    return False
            except CommandError as error:
                item.setdefault("missed", {})["guess"] = str(error)
        elif self.shop.load["state"] in ("running", "checking") or any(i["repo"] == item["fetching"] for i in self.shop.waiting):
            return False
        item["anew"] = "fetching" in item and bool(self.shop.predictor(path))      # what was fastest before may not be so any more
        return self._tick_off(item, "guess")

    def _second(self, item):
        """The same model once more, run by Strata. If that cannot be had, the model stays as it is."""
        store = self.strata
        if store.doing:
            return False
        try:
            if not self._runs(item["key"]):
                raise CommandError("Strata cannot help with this kind of model.")
            if not strata.program():
                if "asked" in item:
                    raise CommandError(store.problem or "Strata was not installed.")
                item["asked"] = True
                store.install()
                self._changed()
                return False
            key = next((k for k, m in config.MODELS.items() if m.engine == "strata" and m.path == config.MODELS[item["key"]].path), "") or self.shop.with_strata(item["key"])
            with self.lock:
                if not any(i["key"] == key for i in self.saved["models"]):
                    self.saved["models"].append({"key": key, "name": config.MODELS[key].name, "done": [], "engine": True})
        except CommandError as error:
            item.setdefault("missed", {})["strata"] = str(error)
        return self._tick_off(item, "strata")

    def _run(self, item, step):
        mode, length = MODES[step]
        shop, self.doing = self.workshop, (item["key"], step)
        shop.gives_way, rest = True, self._steps(item)
        shop.stays = any(s not in item["done"] and s in ("know", "code") and not self._known(item["key"], s) for s in rest[rest.index(step) + 1:]) and step != "check"
        try:
            try:
                shop.start(item["key"], mode, length)
            except CommandError as error:
                if self.busy():                                  # somebody was quicker
                    return False
                item["failed"] = str(error)
                self._changed()
                return True
            self._changed()
            self.since = told = time.monotonic()
            while shop.working:
                time.sleep(0.2)
                if time.monotonic() - told > 30:                 # so that the time left goes on
                    told = time.monotonic()
                    self._changed()
                if step != "check" and not self.saved["now"] and not monitor.away(BACK):
                    shop.step_aside()                            # somebody is back
            if self.closing or self.saved["state"] != "on":
                return False
            if self.saved.get("send") and self.send:
                self.send()
            if shop.how == "ready":
                self.saved.setdefault("took", {}).setdefault(step, []).append(round(time.monotonic() - self.since))
                return self._tick_off(item, step)
            if shop.how == "stopped":
                if not shop.pushed:                              # the Stop button under Models
                    self.saved.update(state="stopped", problem="")
                return False
            if step == "check":                                  # it does not run at all
                item["failed"] = shop.now.get("problem") or "It does not run here."
            else:                                                # then it is used as it is
                item.setdefault("missed", {})[step] = shop.now.get("problem", "")
                item["done"].append(step)
            return True
        finally:
            self.doing = None
            self._changed()

    # ------------------------------------------------------------ the choice
    def _choose(self):
        with self.lock:
            rows = [self._row(i) for i in self.saved["models"] if not i.get("failed")]
            if not rows:
                self.saved.update(state="stopped", problem=self.saved["models"][0].get("failed", ""))
            else:
                self.saved.update(state="done", ended=time.time(), chosen=choose(rows))
            if self.saved.get("build") == "here" and self.saved["state"] == "done" and self.engines.tidy():
                self.saved["build"] = "slower"
            self.waits = ""
            self._changed()

    def _row(self, item):
        had = self.workshop.results.get(item["key"], {})
        quick, tuned, quiz, code = had.get("quick") or {}, had.get("tuned") or {}, (had.get("quiz") or {}).get("rows"), (had.get("code") or {}).get("rows")
        return {"key": item["key"], "name": item["name"], "speed": quick.get("writing") or 0, "rates": speeds.writing(item["key"]), "reads": quick.get("reading") or 0, "right": quick.get("right", 0), "of": quick.get("of", 0),
                "gain": tuned.get("gain") if tuned.get("better") else None, "plain": (tuned.get("plain") or {}).get("gain"), "tuned": bool(tuned),
                "knows": sum(r["right"] for r in quiz) / len(quiz) if quiz and not silent(quiz) else None,
                "solved": min(1, sum(bool(r["passed_on"]) for r in code) / min(8, len(code))) if code else None, "graded": graded(code), "programs": sum(bool(r["passed_on"]) for r in code or ()), "asked": len(code or ()), "big": bool(had.get("big")), "tries": sum(r["passed_on"] or 3 for r in code or ()), "seconds": sum(r.get("seconds", 0) for r in code or ())}

    # ------------------------------------------------------------ what the window shows
    def _changed(self):
        try:
            files.keep(self.file, json.dumps(self.saved, indent=1))
        except OSError:                                          # then it is only not remembered
            pass
        self.tell({"type": "finder", **self.view()})

    def _chosen(self, rows):
        saved = self.saved.get("chosen", {})
        return choose(rows) if len(rows) > 1 and saved and all(r["knows"] is not None for r in rows) else saved

    def view(self):
        saved = self.saved
        if saved["state"] == "off":
            return {"state": "off", "last": "last" in saved}
        rows, whole, over = [], 0, 0
        for item in saved["models"]:
            steps = self._steps(item)
            whole += sum(STEPS[s][1] for s in steps)
            over += sum(STEPS[s][1] for s in steps if s in item["done"] or item.get("failed"))
            rows.append({"key": item["key"], "name": item["name"], "failed": item.get("failed", ""), "big": bool(self.workshop.results.get(item["key"], {}).get("big")), "usable": "check" in item["done"],
                         "missed": item.get("missed", {}).get("strata", ""), "before": item.get("before", []), "steps": [{"id": s, "name": STEPS[s][0], "state": "done" if s in item["done"] else "now" if self.doing == (item["key"], s) or s == "get" and saved["state"] == "on" else "later"} for s in steps]})
        _, step = self._next()
        rated = [self._row(i) for i in saved["models"] if not i.get("failed")] if saved["state"] == "done" else []      # chosen anew each time: a newer version may weigh them better
        found = {r["key"]: r for r in (self._row(i) for i in saved["models"] if i["key"] and "check" in i["done"])}
        return {"state": saved["state"], "last": "last" in saved, "goal": saved["goal"], "engine": self.engines.doing if self.engines else None, "build": saved.get("build", ""), "build_problem": saved.get("build_problem", ""), "problem": saved.get("problem", ""), "waits": self.waits if saved["state"] == "on" else "", "now": saved["now"], "models": rows, "step": step,
                "weight": STEPS[step][1] / whole if step else 0, "part": over / whole, "left": self.left() if saved["state"] == "on" else 0, "sure": bool(saved.get("took", {}).get("tune")), "chosen": self._chosen(rated), "found": found, "ready": any(r["usable"] for r in rows)}


def silent(rows):
    """It gave hardly any answer at all: then the test went wrong, and says nothing about the model."""
    return bool(rows) and sum("answer" in r and not r["answer"] for r in rows) > len(rows) / 2


def graded(rows):
    """From 0 to 1. Right at once is worth twice as much as right after a hint, and a program that gets most texts right more than one that gets none."""
    def one(r):
        whole = r.get("of")
        if not whole:                                            # an older result, which kept only whether it was solved
            return {1: 1, 2: 0.5}.get(r["passed_on"], 0)
        return ((r.get("tries") or [{"passed": 0}])[0]["passed"] + r.get("passed", 0)) / whole / 2
    return sum(map(one, rows)) / len(rows) if rows else None


def skill(row):
    """How well it writes programs, from 0 to 1."""
    return row.get("graded") or 0


def sense(row):
    """How good its answers are, from 0 to 1: what it knows, and how well it follows rules that work on each other. Knowing alone says little: small models know the usual things too."""
    known = [row[k] for k in ("knows", "solved") if row[k] is not None]
    return sum(known) / len(known) if known else 0


def choose(rows):
    """The best key for each job: {chat, code, quick}. A small lead in a short test is chance, so then the quicker one wins.
    quick is not simply the fastest: a tiny model that answers nonsense at once helps nobody. Only those near the best answers take part, and good answers count twice as much as speed."""
    timed = all(r.get("reads") for r in rows)
    # MEASURED: a model shared between card and memory can write fast and still be slow, because it reads slowly. So what counts is a usual turn: 4,000 tokens read, 600 written
    rows = [{**r, "pace": 600 / (4000 / r["reads"] + 600 / max(0.1, r["speed"])) if timed else r["speed"]} for r in rows]
    able = [r for r in rows if r["right"] >= 5] or rows
    pleasant = [r for r in able if r["speed"] >= SLOW] or able
    top = max(map(sense, pleasant))
    chat = max((r for r in pleasant if sense(r) >= top - 0.07), key=lambda r: r["pace"])
    lead = max(map(skill, pleasant))
    code = max((r for r in pleasant if skill(r) >= lead - 0.05), key=lambda r: (r["pace"], skill(r)))
    best = max(map(sense, able))
    quick = max((r for r in able if sense(r) >= best - 0.3), key=lambda r: (sense(r) ** 2 * r["pace"], r["pace"]))
    return {"chat": chat["key"], "code": code["key"], "quick": quick["key"]}
