"""Picks the next step. Prefers steps that can use the model that is already loaded."""
from dataclasses import dataclass

import config

FINISHED = ("passed", "failed", "skipped")
WAITING = ("draft", "ready", "queued")
JOBS = ("planner", "coder", "second_coder")      # what the user chooses on the Agent page, for one job or as the usual


@dataclass(frozen=True)
class Cast:
    """Which model does what in one job."""
    planner: str
    coder: str
    second_coder: str
    helper: str

    def phases(self):
        return {"tests": self.coder, "audit": self.planner, "code": self.coder, "look": self.planner, "review": self.planner, "write": self.planner, "image": self.planner, "replan": self.planner}


def cast(job=None):
    """The models that were chosen for this job, and the usual ones for the rest. One that is gone meanwhile is replaced by the usual one."""
    usual = {"planner": config.PLANNER, "coder": config.CODER, "second_coder": config.SECOND_CODER}
    wanted = {k: v for k, v in ((job or {}).get("models") or {}).items() if k in usual and v in config.MODELS}
    now = {**usual, **wanted}
    # no third model when nobody asked for one, and none behind the back of somebody who chose other models for this job: the Agent page does not show the helper
    return Cast(**now, helper=now["planner"] if config.HELPER == config.PLANNER or now["planner"] != config.PLANNER else config.HELPER)


def children(steps, step_id):
    return [s for s in steps if s["parent"] == step_id]


def leaves(steps):
    parents = {s["parent"] for s in steps}
    return [s for s in steps if s["id"] not in parents]


def first_phase(step):
    if step["role"] in ("image", "write"):
        return step["role"]
    return "tests" if step["test"] in ("python", "page") else "code"


def needs(step, steps):
    """Everything this step waits for, including what its parents wait for."""
    by_id, found = {s["id"]: s for s in steps}, []
    while step:
        found += [d for d in step["depends"] if d in by_id and d not in found]
        step = by_id.get(step["parent"])
    return found


def blocked_by_failure(step, steps):
    by_id = {s["id"]: s for s in steps}
    return next((by_id[d] for d in needs(step, steps) if by_id[d]["state"] in ("failed", "skipped")), None)


def runnable(steps):
    by_id = {s["id"]: s for s in steps}
    return [s for s in leaves(steps) if s["state"] in WAITING and all(by_id[d]["state"] == "passed" for d in needs(s, steps))]


def model_for(step, who):
    return who.phases()[step.get("phase") or first_phase(step)]


def pick(steps, loaded, who=None):
    """Returns (step, why). `why` is shown in the queue."""
    ready, who = runnable(steps), who or cast()
    if not ready:
        return None, ""
    for step in ready:
        if step["skipped_over"] >= config.MAX_PASSED_OVER:
            return step, "it has waited long enough"
    name = config.MODELS[loaded].name if loaded in config.MODELS else None
    for step in ready:
        if name and model_for(step, who) == loaded:
            return step, f"{name} is already loaded" if step is not ready[0] else "it is next in the plan"
    return ready[0], "it is next in the plan"


def preview(steps, loaded, who=None, limit=12):
    """What will probably run next, and where the model changes."""
    steps, rows, who = [dict(s) for s in steps], [], who or cast()
    for step in leaves(steps):
        if step["state"] in ("running", "testing", "replanning"):
            step["state"] = "passed"                             # what comes after the step that is running now
    while len(rows) < limit:
        step, why = pick(steps, loaded, who)
        if step is None:
            break
        model = model_for(step, who)
        rows.append({"step": step["id"], "title": step["title"], "model": model, "why": why, "swap": model != loaded,
                     "phase": step.get("phase") or first_phase(step)})
        loaded = who.coder if step["role"] == "code" else model
        for other in steps:
            if other["id"] == step["id"]:
                other["state"] = "passed"
        for parent in reversed(steps):                           # a group is done when its parts are
            parts = children(steps, parent["id"])
            if parts and all(p["state"] == "passed" for p in parts):
                parent["state"] = "passed"
    return rows
