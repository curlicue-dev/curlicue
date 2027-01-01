"""Builds what a model sees at the start of each fresh context, and keeps long conversations within limits."""
import re

import config
from harness.commands import cut_middle, help_text
from harness import library, survey
from harness.files import CommandError, Refused



def prompt(name, existing=False, **values):
    """A role's instructions, with {{placeholders}} filled in. A change to an existing project adds its own rules at the end."""
    file = config.PROMPTS_DIR / f"{name}.txt"
    if not file.exists():                                        # a role that only exists for existing projects
        return (config.PROMPTS_DIR / "existing" / f"{name}.txt").read_text("utf-8").strip()
    text = file.read_text("utf-8")
    if "{{fields}}" in text and "fields" not in values:
        values["fields"] = (config.PROMPTS_DIR / "step_fields.txt").read_text("utf-8")
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: str(values.get(m[1], "")), text).strip()
    extra = config.PROMPTS_DIR / "existing" / f"{name}.txt"
    return f"{text}\n\n{extra.read_text('utf-8').strip()}" if existing and extra.exists() else text


def step_text(step, number=None):
    lines = [f"Step{f' {number}' if number else ''}: {step['title']}", f"Goal: {step['goal']}"]
    if step["files"]:
        lines.append(f"Files: {', '.join(step['files'])}")
    if step.get("interface"):
        lines.append(f"Interface: {step['interface']}")
    if step.get("must"):
        lines.append("Must be true:\n" + "\n".join(f"- {m}" for m in step["must"]))
    if step.get("rulings"):
        lines.append("DECIDED LATER (wins over the statements above):\n" + "\n".join(f"- {r}" for r in step["rulings"]))
    return "\n".join(lines)


def plan_text(steps):
    """The whole plan, numbered, for reviewers."""
    numbers = {s["id"]: i for i, s in enumerate(steps, 1)}
    rows = []
    for step in steps:
        depends = ", ".join(str(numbers[d]) for d in step["depends"] if d in numbers) or "nothing"
        parent = f", part of step {numbers[step['parent']]}" if step["parent"] in numbers else ""
        rows.append(f"{numbers[step['id']]}. {step['title']} (needs {depends}{parent}; files {', '.join(step['files']) or 'none'})\n"
                    f"   {step['goal']}")
    return "\n".join(rows)


def step_context(job, step, steps, space, keeper=None, show_files=True, show_tests=False, budget_chars=36_000):
    """Everything a fresh context starts with: brief, step, finished steps, files."""
    parts = [f"PROJECT\n{job.get('brief') or job['request']}"]
    notes = [a["text"] for a in job.get("assumptions", [])]
    if notes:
        parts.append("Decided:\n" + "\n".join(f"- {n}" for n in notes[:12]))
    if job.get("instructions"):
        parts.append("The user also said:\n" + "\n".join(f"- {n}" for n in job["instructions"][-8:]))
    by_id = {s["id"]: s for s in steps}
    needed, queue = [], list(step["depends"])
    while queue:                                                 # including what the earlier steps relied on
        current = by_id.get(queue.pop(0))
        if current and current["id"] not in [n["id"] for n in needed]:
            needed.append(current)
            queue += current["depends"]
    if needed:
        rows = [f"- {s['title']}: {s.get('summary') or 'finished'}" + (f"\n  Interface: {s['interface']}" if s.get("interface") else "")
                for s in reversed(needed)]
        parts.append("FINISHED STEPS IT NEEDS\n" + "\n".join(rows))
    parts.append("YOUR STEP\n" + step_text(step))
    if step.get("notes"):
        parts.append("ALREADY TRIED (do not repeat what failed)\n" + "\n".join(f"- {n}" for n in step["notes"][-5:]))
    found = survey.survey(space) if job.get("existing") else None
    if found:
        wanted = f"{step['title']} {step['goal']} {step['interface']} {' '.join(step['must'])}"
        near = [p for path in step["files"] for p in survey.users_of(space, found, path, wanted) if p not in step["files"]]
        first = [*step["files"], *dict.fromkeys(near)][:12]
        parts.append("THE PROJECT (line numbers and names come from the real files)\n" + survey.map_text(found, 3800, first))
    else:
        parts.append("FILES IN THE PROJECT\n" + space.listing(limit=80))
    guide = library.guide(step_text(step) + ("" if job.get("existing") else library.look(step["files"], step_text(step))))                       # everybody who judges the code needs it. MEASURED: a checker made up what a call does, and the coder took the call out
    if guide:
        parts.append(guide)
    left = budget_chars - sum(map(len, parts))
    if show_tests and keeper:
        from harness.testing import test_file_name
        code = keeper.read(test_file_name(step))
        if code and len(code) < left:
            parts.append(f"THE TESTS FOR THIS STEP (tests/{test_file_name(step)}, locked)\n{code}")
            left -= len(code)
    if show_files:
        shown = list(step["files"]) + [f for s in needed for f in s["files"]]
        if found:
            shown = [*dict.fromkeys(shown)]
            view = survey.code_view(space, shown, min(left, 22_000), wanted, whole=18_000)
            near = [p for p in first if p not in shown][:2]      # to see how it is used: only the parts that matter
            more = survey.code_view(space, near, min(left - len(view), 22_000 - len(view), 6000), wanted, whole=3000)
            return "\n\n".join(parts + [view] * bool(view) + [more] * bool(more))
        for path in dict.fromkeys(shown):
            try:
                text = space.read_text(path)
            except (CommandError, Refused, OSError):
                continue
            if len(text) < min(left, 24_000):
                parts.append(f"CONTENT OF {path}\n{text}")
                left -= len(text)
    return "\n\n".join(parts)


def shorten(messages, keep_last=4, result=500, reply=900):
    """Drops the bulk of old command results, keeping the conversation in order."""
    changed = False
    for message in messages[2:-keep_last]:
        limit = result if message["role"] == "user" else reply
        if isinstance(message["content"], str) and len(message["content"]) > limit * 1.4 + 100:
            message["content"] = cut_middle(message["content"], limit)
            changed = True
    return changed


def commands_help(names, seconds):
    return help_text(names, seconds)
