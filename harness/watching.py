"""Runs one failing test again and writes down the real values after every line of it. Small models are bad at playing code through in their head, and this saves them that."""
import json
import re
import secrets
import textwrap

from harness import pages
from harness.commands import CommandError, cut_middle, syntax_problem

KNOWN = {"document", "Math", "JSON", "localStorage", "console", "window", "Object", "Array", "Number", "String", "Date", "Promise", "performance", "location", "this", "e", "event"}
HARMLESS = {"parseInt", "parseFloat", "Number", "String", "Boolean", "getElementById", "querySelector", "querySelectorAll", "getItem", "includes", "getAttribute", "contains", "trim", "join", "slice", "toString", "toFixed", "round", "abs"}
JS = """%s
const __rows = [], __last = {};
const __show = (v) => { let t; try { t = typeof v === "function" ? undefined : v instanceof Element ? undefined : JSON.stringify(v); } catch { t = undefined; } return t === undefined ? undefined : t.length > 220 ? t.slice(0, 220) + "..." : t; };
const __note = (line, single, whole) => {
  const now = {}, changed = [];
  for (const [name, get] of single) { try { const t = __show(get()); if (t !== undefined) now[name] = t; } catch { /* it does not exist yet */ } }
  for (const [name, get] of whole) { try { const o = get(); if (o && typeof o === "object" && !(o instanceof Node)) for (const key of Object.keys(o).slice(0, 25)) { const t = __show(o[key]); if (t !== undefined) now[name + "." + key] = t; } } catch { /* as above */ } }
  for (const name of Object.keys(now)) if (__last[name] !== now[name]) { changed.push(name + " = " + now[name]); __last[name] = now[name]; }
  __rows.push([line, changed]);
};
test("watched", async () => {
  try {
%s
  } catch (error) { __rows.push(["then it stops", [String(error && error.message || error)]]); }
  throw new Error("@@" + JSON.stringify(__rows) + "@@");
});
"""
PY = '''

def __watched(real, wanted):
    import json, sys
    lines, rows, last = open(__file__, encoding="utf-8").read().split("\\n"), [], {}

    def show(value):
        try:
            text = repr(value)
        except Exception:
            return None
        if hasattr(value, "__dict__") and not callable(value) and text.startswith("<"):
            text = f"{type(value).__name__}({', '.join(f'{k}={v!r}' for k, v in vars(value).items())})"
        return None if text.startswith("<") or "Mock" in text else text[:220]

    def note(number, names):
        changed = []
        for name, value in names.items():
            if name == "self":
                continue
            text = show(value)
            if text is not None and last.get(name) != text:
                last[name] = text
                changed.append(f"{name} = {text}")
        rows.append([lines[number - 1].strip(), changed])

    def run(*given, **named):
        at = [0]

        def follow(frame, event, value):
            if frame.f_code is not wanted:
                return None
            if event in ("line", "return"):
                if at[0]:
                    note(at[0], frame.f_locals)
                at[0] = frame.f_lineno
            return follow
        sys.settrace(follow)
        try:
            real(*given, **named)
        except BaseException as error:
            sys.settrace(None)
            rows.append(["then it stops", [f"{type(error).__name__}: {error}"[:400]]])
        finally:
            sys.settrace(None)
        raise AssertionError("@@" + json.dumps(rows[:60]) + "@@")
    return run


for __thing in [v for v in list(globals().values()) if isinstance(v, type) and v.__module__ == __name__]:
    for __name in [n for n in vars(__thing) if n.startswith("test")]:
        if __name == %r:
            __code = vars(__thing)[__name]
            while hasattr(__code, "__wrapped__"):
                __code = __code.__wrapped__
            setattr(__thing, __name, __watched(vars(__thing)[__name], __code.__code__))
        else:
            delattr(__thing, __name)
'''


def statements(code):
    """Cuts the inside of a JavaScript function into its outer statements, or returns None if it is not sure how."""
    found, start, depth, at, size = [], 0, 0, 0, len(code)
    while at < size:
        here = code[at]
        if code.startswith("//", at):
            at = code.find("\n", at) if "\n" in code[at:] else size
            continue
        if code.startswith("/*", at):
            at = code.find("*/", at) + 2
            if at < 2:
                return None
            continue
        if here in "\"'`":
            end = at + 1
            while end < size and code[end] != here:
                end += 2 if code[end] == "\\" else 1
            at = end + 1
            continue
        if here in "([{":
            depth += 1
        elif here in ")]}":
            depth -= 1
            if depth < 0:
                return None
        ends = here == ";" or (here == "}" and re.match(r"\s*\n\s*(?!else\b|catch\b|finally\b|while\b|[.,)\]?:&|+*/=-])", code[at + 1:] + "\n;"))
        if depth == 0 and ends:
            found.append(code[start:at + 1])
            start = at + 1
        at += 1
    if depth:
        return None
    return found + ([code[start:]] if code[start:].strip() else [])


def _first_argument(text):
    depth = 0
    for at, here in enumerate(text):
        if here in "([{":
            depth += 1
        elif here in ")]}":
            depth -= 1
            if depth < 0:
                return text[:at]
        elif here == "," and depth == 0:
            return text[:at]
    return ""


def watched_page_test(block, header):
    """The test file that writes down the values, or an empty string if this test cannot be taken apart."""
    body = re.match(r"""test\(\s*(["'`]).+?\1\s*,\s*(?:async\s*)?(?:\(\s*\)\s*=>|function\s*\w*\(\s*\))\s*\{(.*)\}\s*\)\s*;?\s*$""", block.strip(), re.S)
    parts = statements(body[2]) if body else None
    if not parts:
        return ""
    single = []
    for start in re.finditer(r"\bassert\w*\(", body[2]):
        value = _first_argument(body[2][start.end():]).strip()
        calls = set(re.findall(r"([\w$]+)\s*\(", value))
        if value and calls <= HARMLESS and not re.search(r"\bawait\b|=>|(?<![=!<>])=(?!=)|\+\+|--|^[\d\"']", value):
            single.append(value)
    plain = re.sub(r"//[^\n]*|\"[^\"\n]*\"|'[^'\n]*'", "", body[2])
    whole = [n for n in dict.fromkeys(re.findall(r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*\.", plain)) if n not in KNOWN][:4]
    watch = lambda names: "[" + ", ".join(f"[{json.dumps(n)}, () => ({n})]" for n in dict.fromkeys(names)) + "]"
    rows = []
    for part in parts:
        shown = re.sub(r"\s+", " ", re.sub(r"^\s*//[^\n]*$", "", part, flags=re.M)).strip()
        rows.append(part)
        if shown and not re.match(r"return\b", shown):
            rows.append(f"\n__note({json.dumps(shown[:140])}, {watch(single[:8])}, {watch(whole)});")
    return JS % (header, "".join(rows))


def told(rows, limit):
    lines = [f"{line}\n    -> {'; '.join(changed) if changed else 'nothing changes'}" for line, changed in rows if line]
    return cut_middle("\n".join(lines), limit)


ALONE = ("\n\nTHIS TEST PASSES WHEN IT RUNS ALONE, and fails after the other tests. All tests share one page, so something that an earlier test changed was still there. A user sees the same after starting a second time. "
         "Look at every variable that changes while the program runs: does the function that starts it set each of them back? If not, the code is wrong, not the test. "
         "But if the test only counts what earlier tests had added, such as cards or entries, the code is right, and the test should begin with: await reopen()")


def passes_alone(keeper, code, block):
    """True for a page test that only fails because of what the tests before it left behind. MEASURED: the values were traced in a run of its own, where it passed, and the judge blamed the test."""
    if not block.lstrip().startswith("test(") or len(re.findall(r"^test\(", code, re.M)) < 2:
        return False
    header = re.match(r"\s*//\s*(?:load|page):[^\n]*(?:\n\s*//\s*(?:load|page):[^\n]*)*", code)
    before = code[header.end() if header else 0:code.index(block)]
    helpers = "" if re.search(r"^test\(", before, re.M) else before
    try:
        rows = pages.run_page_tests(keeper.space, {f"test_alone_{secrets.token_hex(3)}.js": f"{header[0].strip() if header else ''}\n{helpers}\n{block}\n"}).tests
    except CommandError:
        return False
    return bool(rows) and all(r["ok"] for r in rows)


def watch(keeper, name, code, block, python=None, limits=None, stop=None, limit=3500):
    """What really happens in this test, line by line, as text. An empty string if that cannot be found out.

    name is the test, code the whole test file, block only this test."""
    try:
        if block.lstrip().startswith("test("):
            header = re.match(r"\s*//\s*(?:load|page):[^\n]*(?:\n\s*//\s*(?:load|page):[^\n]*)*", code)
            text = watched_page_test(block, header[0].strip() if header else "")
            before = code[header.end() if header else 0:code.index(block)]
            helpers = "" if re.search(r"^test\(", before, re.M) else before      # what stands above the first test belongs to all of them
            text = text.replace("const __rows", helpers + "\nconst __rows", 1)
            file = f"test_watch_{secrets.token_hex(3)}.js"
            if not text or syntax_problem(file, text):
                return ""
            rows = pages.run_page_tests(keeper.space, {file: text}).tests
        else:
            text = re.sub(r"\n(?:if __name__ == .*)$", "\n", textwrap.dedent(code), flags=re.S) + PY % name
            file = f"test_watch_{secrets.token_hex(3)}.py"
            if syntax_problem(file, text):
                return ""
            keeper.save(file, text)
            try:
                rows = keeper.run([file], python, *([limits] if limits else []), stop=stop).rows
            finally:
                keeper.remove(file)
        found = re.search(r"@@(\[.*\])@@", next((r["error"] for r in rows if not r["ok"]), ""), re.S)
        return told(json.loads(found[1]), limit) if found else ""
    except (OSError, ValueError):
        return ""
