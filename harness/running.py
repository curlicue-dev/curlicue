"""What runs now and what waits for its turn, in all sections together. The sidebar shows it everywhere, and says when something is ready."""
import re
import threading

from harness.room import AGENT_BUSY

SHOWN = 12                                                       # more would push everything else out of the sidebar


def _short(text, else_=""):
    return " ".join(str(text or else_).split())[:80]


def _called(repo):
    """What a download is called until it is here: the last part of its address, in words."""
    return re.sub(r"(?i)[-_.]gguf$", "", str(repo or "").rsplit("/", 1)[-1]).replace("-", " ").replace("_", " ")


def _part(meter):
    """How far it is, from 0 to 1. None: nobody knows."""
    if meter.get("phase") in ("drawing", "finishing") and meter.get("steps"):
        return round(meter["step"] / meter["steps"], 3)
    return round(meter["part"], 3) if meter.get("part") else None


class Running:
    def __init__(self, centre):
        self.centre, self.lock = centre, threading.Lock()
        self.before, self.count, self.over, self.asked = {}, 0, [], ""           # over: what ended lately, with a number that goes up

    def _rows(self):
        c, rows = self.centre, []

        def add(key, to, title, status="", part=None, state="running", **more):
            rows.append({"key": key, "to": to, "title": title, "status": status, "part": part, "state": state, **more})
        talk = c.talk
        with talk.lock:
            if talk.working and talk.open:
                add(f"talk {talk.open['id']}", "chat", _short(talk.open["title"], "Chat"), talk.status, chat=talk.open["id"])
            waiting = [("chat", q["key"], q["text"] or "A picture", {"chat": q["id"]}) for q in talk.queue]
        waiting += [("image", q["key"], q["prompt"], {}) for q in list(c.easel.queue)] + [("other", q["key"], q["prompt"] or "A 3D model", {}) for q in list(c.other.queue)] + [("models", q["key"], q["prompt"], {}) for q in list(c.lend.queue)] + [("agent", q["key"], q["request"], {}) for q in list(c.engine.waiting)]
        if c.easel.working:
            now, many = c.easel.now, c.easel.now.get("count", 1)
            step = _part(c.easel.meter) if c.easel.meter.get("phase") in ("drawing", "finishing") else 0
            add("easel", "image", "Better words for a picture" if now.get("improving") else _short(now.get("prompt"), "A picture"), f"{c.easel.status} ({now.get('number', 1)} of {many})" if many > 1 else c.easel.status,
                None if now.get("improving") else round((now.get("number", 1) - 1 + (step or 0)) / many, 3))
        if c.other.working:
            add("other", "other", _short(c.other.now.get("prompt"), "A 3D model"), c.other.status, c.other.meter.get("part"))
        if c.lend.working:
            add("lend", "models", "For another program", c.lend.status)
        if c.private.working:                                    # its words are nobody's business here
            add("private", "image" if c.private.drawing else "chat", "Private picture" if c.private.drawing else "Private chat", c.private.status, private=True)
        if c.workshop.working:
            add("shop", "models", f"Testing {c.workshop.now.get('name', 'a model')}", c.workshop.status, _part(c.workshop.meter))
        for kind, room in (("computer", c.computer), ("coder", c.coder)):
            if test := room.testing:
                add(kind, kind, f"Testing {test['name']}", test["doing"], test["part"])
            elif room.working:
                add(kind, kind, _short(room.chat["title"], kind.capitalize()), room.status, chat=room.now)
        if loads := c.coder.installing:
            add("engine", "coder", "The coding engine", loads["doing"], loads["part"])
        if c.tasks.working:
            add("tasks", "tasks", _short(next((t["name"] for t in c.tasks.tasks if t["id"] == c.tasks.now), ""), "A task"), c.tasks.status)
        load = c.shop.load
        if load["state"] in ("running", "checking"):
            add(f"download {load.get('id')}", "models", _short(load.get("title") or _called(load.get("repo")), "A model"), "Checking the file" if load["state"] == "checking" else "Downloading", round(load["done"] / load["total"], 3) if load.get("total") else None)
        job = c.engine.current()
        if job and job["state"] in AGENT_BUSY:
            steps = [s for s in c.store.steps(job["id"]) if s.get("state") != "draft"]
            add(f"job {job['id']}", "agent", _short(job["title"], "A project"), "Working", round(sum(s["state"] in ("passed", "failed", "skipped") for s in steps) / len(steps), 3) if steps else None)
        for key, to, text, more in ((key, to, text, more) for to, key, text, more in waiting):
            add(f"wait {key}", to, _short(text), "Waits for its turn", state="queued", **more)
        for item in list(c.shop.waiting):
            add(f"wait {c.shop._id(item)}", "models", _short(item.get("title") or _called(item["repo"])), "Waits for its turn", state="queued")
        return rows

    def _ended(self, row):
        """How something ended that ran a moment ago: ready, failed or stopped. None: nothing to tell."""
        c, kind = self.centre, row["key"].split()[0]
        if kind == "download":
            state = c.shop.load["state"]
            if state in ("running", "checking"):                 # the next one began at once
                return "failed" if row["key"].partition(" ")[2] in [c.shop._id(i) for i in c.shop.unfinished] else "ready"
            return {"done": "ready", "failed": "failed"}.get(state)
        if kind == "engine":
            return "failed" if c.coder.problem else "ready"
        if kind == "job":
            state = (c.store.job(row["key"].split()[1]) or {}).get("state", "finished")      # by its name: the next one may have begun already
            return {"finished": "ready", "failed": "failed", "waiting": "asks", "asking": "asks", "approval": "asks"}.get(state)
        if kind == "shop" and c.workshop.gives_way:
            return None                                          # only one step of the finder, which tells the end itself
        room = {"talk": c.talk, "easel": c.easel, "other": c.other, "private": c.private, "shop": c.workshop, "computer": c.computer, "coder": c.coder}.get(kind)
        return room.how if room else None                        # planned tasks tell it themselves, in a message of Windows

    def view(self):
        with self.lock:
            rows = self._rows()
            now = {r["key"]: r for r in rows if r["state"] == "running"}
            for key, row in self.before.items():
                how = None if key in now else self._ended(row)
                if how in ("ready", "failed", "asks"):
                    self.count += 1
                    self.over = [*self.over[-9:], {**{k: v for k, v in row.items() if k in ("to", "title", "chat", "private")}, "n": self.count, "how": how}]
            for c in (self.centre.computer, self.centre.coder):
                asks = c.asking
                if not asks or asks["id"] == self.asked:
                    continue
                self.count, self.asked = self.count + 1, asks["id"]      # it cannot go on without the user
                self.over = [*self.over[-9:], {"to": c.kind, "title": _short(c.chat["title"]), "chat": c.now, "n": self.count, "how": "asks"}]
            self.before = now
            return {"rows": rows[:SHOWN], "more": max(0, len(rows) - SHOWN), "over": self.over, "count": self.count}
