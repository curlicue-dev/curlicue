"""The notes the agent leaves in a project, and reads back the next time (README.md, "Notes in your project").

* In a script:            a line with @about at the top, a one-line comment above each part, and @note where something is easy to break
* agent-notes/MAP.md      what every file and part is for, made again after each job from the files themselves
* agent-notes/LOG.md      what was asked, what changed, what was decided and what was checked, newest first
"""
import hashlib
import re
import time
from pathlib import Path

from harness import survey
from harness.commands import syntax_problem
from harness.files import CommandError, Refused

MAP, LOG = f"{survey.NOTES_DIR}/MAP.md", f"{survey.NOTES_DIR}/LOG.md"
LOG_TITLE = "# Change log"
LOG_ABOUT = "Kept by Curlicue, newest first. It reads this before it changes the project, so lines you add are read too."
MARKS = {".py": ("# ", ""), ".pyw": ("# ", ""), ".js": ("// ", ""), ".mjs": ("// ", ""), ".css": ("/* ", " */"), ".html": ("<!-- ", " -->"), ".htm": ("<!-- ", " -->")}


def one_line(text, limit=180):
    """Safe to put in a comment of any kind."""
    text = " ".join(str(text).split()).replace("*/", "").replace("-->", "").replace("<!--", "").strip()
    text = re.sub(r"^(@about:?|about:)\s+", "", text, flags=re.I)
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def with_about(path, text, about):
    """The file with its @about line added or renewed. Everything else stays as it is."""
    before, after = MARKS.get(Path(path).suffix.lower(), (None, None))
    about = one_line(about)
    if before is None or not about:
        return text
    lines = text.split("\n")
    row = f"{before}@about {about}{after}"
    for index, line in enumerate(lines[:15]):
        if survey.ABOUT.match(line):
            if not re.match(r"^\s*(#|//|/\*.*\*/|<!--.*-->)", line):      # inside a longer comment: leave its shape alone
                return text
            return "\n".join([*lines[:index], row, *lines[index + 1:]])
    if survey.about_of(path, text)[1] == "docstring":            # that already says it
        return text
    at = 0
    while at < len(lines) and re.match(r"^(#!|#.*coding[:=]|\s*<!doctype|@charset)", lines[at], re.I):
        at += 1
    return "\n".join([*lines[:at], row, *lines[at:]])


def with_part_notes(path, text, notes):
    """Puts a one-line comment above parts that have none. notes: {name or Class.name: what it does}."""
    before, after = MARKS.get(Path(path).suffix.lower(), (None, None))
    if before is None or path.endswith((".html", ".htm", ".css")):
        return text
    lines = text.split("\n")
    for part in sorted(survey.parts_of(path, text), key=lambda p: -p["line"]):
        about = notes.get(f"{part['parent']}.{part['name']}" if part["parent"] else part["name"])
        if about and not part["about"] and part["kind"] in ("function", "method", "class"):
            space = re.match(r"\s*", lines[part["line"] - 1])[0]
            lines.insert(part["line"] - 1, f"{space}{before}{one_line(about, 120)}{after}")
    return "\n".join(lines)


def same_code(path, old, new):
    """True if only comments were added. The last check before a file is saved."""
    if path.endswith((".py", ".pyw")):
        import ast
        try:
            return ast.dump(ast.parse(old)) == ast.dump(ast.parse(new))
        except (SyntaxError, ValueError):
            return False
    if syntax_problem(path, new):
        return False
    comment = re.compile(r"^\s*(//.*|/\*.*\*/|<!--.*-->)\s*$")
    strip = lambda text: [line for line in text.split("\n") if not comment.match(line)]
    return strip(old) == strip(new)


# ================================================================ the map
def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]


def map_page(found, abouts, why, start=""):
    """agent-notes/MAP.md. `abouts` fills in files that say nothing about themselves."""
    lines = ["# Project map", "", f"Made by Curlicue on {time.strftime('%Y-%m-%d %H:%M')}, after: {one_line(why)}", "",
             "It is made again after every job, so changes you make here are lost. To describe a file, change its `@about` line.", ""]
    if start:
        lines += [f"**Start here:** `{start}`", ""]
    lines += ["## Files", ""]
    for file in sorted(found["files"], key=lambda f: (survey.is_test(f["path"]), f["path"])):
        if survey.is_test(file["path"]):
            continue
        about = file["about"] or abouts.get(file["path"], "") or "(not described yet)"
        lines += [f"### {file['path']}", "", about, ""]
        if file["uses"]:
            lines.append(f"- Uses: {', '.join(file['uses'][:12])}")
        users = [u for u in file["used_by"] if not survey.is_test(u)]
        if users:
            lines.append(f"- Used by: {', '.join(users[:12])}")
        lines += [f"- Take care: {n}" for n in file["notes"]]
        rows = [p for p in file["parts"] if p["kind"] != "style" and not (p["kind"] == "value" and len(file["parts"]) > 25)]
        plain = [p for p in rows if p["kind"] == "value" and not p["about"]]      # a row each for "canvas = ..." hides the parts that matter
        rows = [p for p in rows if p not in plain]
        if plain:
            lines.append("- Values: " + ", ".join(f"`{p['name']}` ({p['line']})" for p in plain[:30]))
        if rows:
            lines += ["", "| Line | Part | What it does |", "|---|---|---|"]
            lines += [f"| {p['line']} | {'&nbsp;&nbsp;' if p['parent'] else ''}`{p['sig'].replace('|', '/')}` | {p['about'].replace('|', '/')} |" for p in rows[:80]]
        lines.append("")
    if found["tests"]:
        lines += ["## Tests", "", *[f"- {t}" for t in found["tests"]], ""]
    if found["left_out"]:
        lines += [f"{found['left_out']} files were left out because they are very big or squeezed.", ""]
    return "\n".join(lines)


# ================================================================ the log
def log_entry(title, asked, result, changed, decided=(), checked="", not_done=(), care=()):
    """One entry. Always the same headings in the same order, so both people and models can find things."""
    lines = [f"## {time.strftime('%Y-%m-%d %H:%M')}  {one_line(title, 80)}", "", f"- **Asked:** {one_line(asked, 600)}", f"- **Result:** {one_line(result, 500)}"]
    if changed:
        lines.append("- **Changed:**")
        lines += [f"  - `{c['path']}` {c['action']}" + (f" (+{c['added']} -{c['removed']} lines)" if c["action"] == "changed" else "") + (f": {one_line(c['why'], 240)}" if c.get("why") else "") for c in changed[:30]]
    for name, items in (("Decided", decided), ("Not done", not_done), ("Take care", care)):
        if items:
            lines.append(f"- **{name}:**")
            lines += [f"  - {one_line(i, 240)}" for i in items[:10]]
    lines.append(f"- **Checked:** {one_line(checked) or 'No automatic tests.'}")
    return "\n".join(lines) + "\n"


def add_to_log(old, entry):
    """The log with a new entry on top. Whatever people wrote in it stays."""
    if not old.strip():
        return f"{LOG_TITLE}\n\n{LOG_ABOUT}\n\n{entry}"
    first = re.search(r"^## ", old, re.M)
    if not first:
        return f"{old.rstrip()}\n\n{entry}"
    return f"{old[:first.start()]}{entry}\n{old[first.start():]}"


def recent(space, entries=3, limit=2200):
    """The newest entries of the log, for the planner."""
    try:
        text = space.read_text(LOG)
    except (CommandError, Refused, OSError):
        return ""
    found = re.split(r"^(?=## )", text, flags=re.M)[1:]
    kept = ""
    for entry in found[:entries]:
        if len(kept) + len(entry) > limit:
            break
        kept += entry
    return (kept or "".join(found[:1])[:limit]).strip()
