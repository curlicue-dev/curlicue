"""Runs the tests for steps, protects them from the coder, and breaks code on purpose to test the tests."""
import difflib
import json
import random
import re
import secrets
import shutil
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import config
from harness import pages, sandbox
from harness.commands import cut_middle, never_closed, syntax_problem
from harness.pack import pack
from harness.files import CommandError, Refused, Workspace, decode

RUNNER = Path(__file__).with_name("runner_script.py")
WINDOW = Path(__file__).parent / "page_tools" / "window_player.py"
RUNNER_DIR = config.DATA_DIR / "runner"


@dataclass
class TestReport:
    rows: list = field(default_factory=list)              # [{"file", "name", "ok", "error"}]
    note: str = ""

    @property
    def ok(self):
        return bool(self.rows) and all(r["ok"] for r in self.rows) and not self.note

    @property
    def passed(self):
        return sum(r["ok"] for r in self.rows)

    def summary(self, limit=5):
        if self.ok:
            return f"All {len(self.rows)} tests passed."
        lines = [self.note] if self.note else []
        if self.rows:
            lines.append(f"{self.passed} of {len(self.rows)} tests passed. Failures:")
        bad = [r for r in self.rows if not r["ok"]]
        lines += [f"- {r['name']} ({r['file']}): {r['error']}" for r in bad[:limit]]
        if any("of null" in r["error"] for r in bad):
            lines.append("Hint: a script used an element before it existed. Put the <script> tags at the end of <body>, and check that every id is in the page.")
        if len(bad) > limit:
            lines.append(f"... and {len(bad) - limit} more.")
        return cut_middle("\n".join(lines), 5000)


TEST_START = re.compile(r"""^(?:test\(\s*(["'`])(?P<js>.+?)\1\s*,|(?:[ \t]+@[^\n]*\n)*[ \t]+(?:async[ ]+)?def[ ](?P<py>test\w*)\()""", re.M)


def allow_await(code):
    """Models often use await in a function that is not async, and that one slip stops the whole file."""
    return re.sub(r"""^(test\(\s*(["'`]).+?\2\s*,\s*)(\(\)\s*=>|function\b)""", r"\1async \3", code, flags=re.M)


def without_musings(code):
    """Models think in comments, and these files stay in the user's project. Takes out whole lines of comments that are long or talk to themselves."""
    def keep(run):
        text = run[0].strip("\n").split("\n")
        first = re.match(r"\s*//\s*(load|page):", text[0])
        return run[0] if first or (len(text) < 3 and not re.search(r"\b(wait,|actually|let's|let me|we (?:can|need|rely|set|simply|should)|the (?:prompt|step|user) says|i will|hmm|if i )", run[0], re.I)) else ""
    return re.sub(r"(?:^[ \t]*(?://|#).*\n)+", keep, code, flags=re.M)


def tidy_names(code, interface, earlier=""):
    """Repairs two slips that make good code fail: getElementById("#id"), and game.start() where the page itself has start().

    interface is that of the step being tested, earlier is that of the steps before it, which own the names of the classes."""
    code = re.sub(r"""(getElementById\(\s*["'`])#""", r"\1", code)
    if re.search(r"\bclass \w+", interface):                # then step() may well belong to the class: game.step() is right
        return code
    own = set(re.findall(r"(?:^|[.:;\n]\s*|- )(\w+)\([^()]*\)\s*:", interface))
    listed = re.search(r"\bglobals?\b[^:]*:(.*)", interface, re.I | re.S)
    own |= set(re.findall(r"(?:^\s*|[.;,]\s+)(\w+) (?:is|starts|holds)\b", listed[1])) if listed else set()
    for name in sorted(own):
        if len(name) > 2 and not re.search(rf"\b{name}\b", earlier):
            code = re.sub(rf"(?<![\w.])(?!document\.|window\.|console\.|Math\.|style\.)[A-Za-z_]\w*\.({name})\b(?!\s*:)", r"\1", code)
    return code


def test_blocks(code):
    """Where each test is in a file: {name: (start, end)}."""
    found, blocks = list(TEST_START.finditer(code)), {}
    for match, after in zip(found, [*found[1:], None]):
        end = after.start() if after else len(code)
        if match["py"]:                                          # a new class or a line at the left edge also ends a method
            edge = re.compile(r"^\S", re.M).search(code, match.end(), end)
            end = edge.start() if edge else end
        blocks[match["js"] or match["py"]] = (match.start(), end)
    return blocks


def without_doubles(code):
    """Page tests with the same name twice: only the last one stays."""
    found = [m for m in TEST_START.finditer(code) if m["js"]]
    for number in range(len(found) - 2, -1, -1):
        if found[number]["js"] in [m["js"] for m in found[number + 1:]]:
            code = code[:found[number].start()] + code[found[number + 1].start():]
    return code


def shared_fault(errors, file):
    """The error in setUp or tearDown of the test file itself, if there is one. No change to the program can fix that."""
    for error in errors:
        frames = re.findall(r'File "([^"]+)", line \d+, in (\S+)', error)
        ours = [i for i, (path, _) in enumerate(frames) if path.replace("\\", "/").endswith(f"tests/{file}")]
        if ours and re.fullmatch(r"(setUp|tearDown)(Class|Module)?", frames[ours[-1]][1]) and all(
                re.search(r"[\\/]lib[\\/]", path, re.I) for path, _ in frames[ours[-1] + 1:]):      # a crash deeper down, in the project, can be the program's fault
            return error
    return ""


def replace_shared(code, new):
    """Swaps everything before the first test. Returns None if the result does not work."""
    if not test_blocks(code):
        return None
    start = min(place[0] for place in test_blocks(code).values())
    new = re.sub(r"^```\w*\n|\n?```\s*$", "", new.strip("\n")).rstrip()
    classes = re.compile(r"^class (\w+)", re.M)
    if test_blocks(new) or classes.findall(new) != classes.findall(code[:start]):
        return None
    result = new + "\n\n" + code[start:]
    return None if syntax_problem("test_x.py", result) else result


def replace_test(code, name, new):
    """Swaps one test for a corrected one, or takes it out if `new` is empty. Returns None if that cannot be done safely."""
    blocks = test_blocks(code)
    if name not in blocks:
        return None
    start, end = blocks[name]
    new = re.sub(r"^```\w*\n|\n?```\s*$", "", new.strip("\n")).strip("\n")
    if new.strip():
        if not code[start:].startswith("test("):
            space = re.match(r"[ \t]*", code[start:])[0]
            new = textwrap.indent(textwrap.dedent(new), space)
            patches = re.match(r"(?:[ \t]+@[^\n]*\n)*", code[start:])[0]
            if patches and "@" not in new.split("def ")[0] and re.search(r"def \w+\(self\s*,\s*\w", new):      # it still wants what the old @patch lines gave it
                new = patches + new
        if len(test_blocks(new)) != 1 or test_blocks(new).popitem()[1][0] != 0:
            return None
        new = new.rstrip() + "\n\n"
    elif len(blocks) < 3:                                        # never leave a step with next to no tests
        return None
    return code[:start] + new + code[end:].lstrip("\n")


def test_file_name(step):
    return f"test_{step['id']}.{'js' if step['test'] == 'page' else 'py'}"


class TestKeeper:
    """Holds the master copy of a job's tests outside the project, and puts it back before every run."""

    def __init__(self, job_id, space: Workspace, project_id):
        self.master = config.JOBS_DIR / job_id / "tests"
        self.master.mkdir(parents=True, exist_ok=True)
        self.space, self.project_id = space, project_id
        self.sid = sandbox.sid_text(project_id)
        self.locked = False

    def save(self, name, code):
        tidy = without_musings(code)
        code = code if syntax_problem(name, tidy) else tidy
        code = allow_await(code) if name.endswith(".js") else code
        (self.master / name).write_text(code, "utf-8", newline="\n")
        self.restore(force=True)

    def read(self, name):
        file = self.master / name
        return file.read_text("utf-8") if file.exists() else ""

    def remove(self, name):
        (self.master / name).unlink(missing_ok=True)
        copy = self.space.root / "tests" / name
        if copy.exists():
            self._unlock()
            copy.unlink()

    def _unlock(self):
        if (self.space.root / "tests").exists():
            sandbox.unlock(self.space.root / "tests")
        self.locked = False

    def restore(self, force=False):
        folder = self.space.root / "tests"
        if folder.is_symlink() or folder.is_junction():
            raise OSError("The tests folder is a link, so it cannot be trusted.")
        files = [f for f in self.master.iterdir() if f.is_file()]
        if not files:
            return
        same = all((folder / f.name).is_file() and (folder / f.name).read_bytes() == f.read_bytes() for f in files)
        if same and self.locked and not force:
            return
        self._unlock()
        folder.mkdir(exist_ok=True)
        for file in files:
            shutil.copyfile(file, folder / file.name)
        sandbox.lock(folder, self.sid)
        self.locked = True

    # ------------------------------------------------------------ running
    def run(self, names, python=None, limits=config.LIMITS, stop=None, alone=False):
        """Runs these test files and returns one TestReport. alone: see run_page_tests."""
        self.restore()
        names = [n for n in names if (self.master / n).exists()]
        report = TestReport()
        if not names:
            report.note = "There are no tests to run."
            return report
        python_files = [n for n in names if n.endswith(".py")]
        page_files = [n for n in names if n.endswith(".js")]
        if python_files:
            self._run_python([f"tests/{n}" for n in python_files], report, python or config.SANDBOX_PYTHON, limits, stop)
            for row in report.rows:
                row["file"] = row["file"].removeprefix("tests/")
        if page_files:
            result = pages.run_page_tests(self.space, {n: self.read(n) for n in page_files}, alone=alone)
            extra = [e for e in result.errors if not e.startswith("Missing file: favicon")]
            for row in result.tests:
                if not row["ok"] and extra:
                    row["error"] += " | Page errors: " + "; ".join(extra[:4]) + self._never_closed(extra)
            report.rows += result.tests
        return report

    def _never_closed(self, errors):
        """Which comment or bracket of a script was never closed. The browser names only the end of the file."""
        for file in dict.fromkeys(m[1] for e in errors if (m := re.search(r"SyntaxError: .*\(([\w./ -]+\.m?js) line \d+\)", e))):
            try:
                place = never_closed(self.space.read_text(file))
            except (CommandError, Refused, OSError):
                continue
            if place:
                return f". In {file}, {place}"
        return ""

    def run_in_place(self, paths, python=None, limits=config.LIMITS, stop=None):
        """Runs tests that were in the project already. {(file, test): "" or the error}. One that hangs does not spoil the others."""
        rows, scripts, pages_ = {}, [p for p in paths if p.endswith(".py")], {}
        for path in paths:
            if path.endswith(".js"):
                code = self.space.read_text(path)
                if re.match(r"\s*//\s*(load|page):", code):       # made by this agent before. Others need their own tools
                    pages_[path.replace("/", "~")] = code
        groups = [scripts] if scripts else []
        while groups:
            group, report = groups.pop(0), TestReport()
            self._run_python(group, report, python or config.SANDBOX_PYTHON, limits, stop)
            if stop is not None and stop.is_set():
                return rows
            if report.note and len(group) > 1:
                groups += [[path] for path in group]
                continue
            if report.note:
                rows[group[0], "the test file"] = report.note
            for row in report.rows:
                rows[row["file"], row["name"]] = "" if row["ok"] else (row["error"] or "it fails")
        if pages_:
            for row in pages.run_page_tests(self.space, pages_).tests:
                rows[row["file"].replace("~", "/"), row["name"]] = "" if row["ok"] else (row["error"] or "it fails")
        return rows

    def _own_files(self):
        """The program itself, as it was before its tests ran. What it stores, such as a .json file, is its own business."""
        kept = {}
        for file in self.space.walk():
            name = self.space.name(file)
            if file.suffix.lower() in (".py", ".js", ".html", ".css") and not name.startswith("tests/") and len(kept) < 400:
                try:
                    if not file.is_symlink() and file.stat().st_size < 1_000_000:
                        kept[name] = file.read_bytes()
                except OSError:
                    continue
        return kept

    def _put_back(self, kept):
        """FOUND by a real job: a test wrote "<form>...</form>" over index.html and deleted it afterwards. The finished project had no page any more."""
        harmed = []
        for name, content in kept.items():
            try:
                file = self.space.resolve(name, write=True)      # a test may have put a link there that leads out of the project
                if file.is_file() and file.read_bytes() == content:
                    continue
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(content)
                harmed.append(name)
            except (OSError, CommandError, Refused):
                continue
        return harmed

    def _run_python(self, names, report, python, limits, stop):
        runner = lent(RUNNER)
        marker = f"@@{secrets.token_hex(8)}@@"
        folder = self.space.root
        kept = self._own_files()
        result = sandbox.run(python, [runner, folder, marker, *(folder / n for n in names)],
                             self.project_id, folder, limits=limits, stop=stop)
        harmed = self._put_back(kept)
        before, found, data = result.output.rpartition(marker)
        if found:
            rows = json.loads(data.strip().split("\n")[0])
            for row in rows:
                if harmed and not row["ok"]:
                    row["error"] += f"\nThis run of the tests changed or deleted {', '.join(harmed[:4])} of the project. That was put back. A test makes its files in a tempfile.TemporaryDirectory() and never writes into the project."
            report.rows += rows
            return
        reason = f"The tests were stopped because {result.stopped}." if result.stopped else (
            f"The program ended with code {result.exit_code} before the tests finished.")
        report.note = (reason + " Look for an endless loop, waiting for input, or a window that is never closed.\n"
                       + pack(result.output.strip(), 1500)).strip()


def lent(script):
    """Our own script where programs in the sandbox can read it."""
    RUNNER_DIR.mkdir(exist_ok=True)
    runner = RUNNER_DIR / script.name
    if not runner.exists() or runner.read_bytes() != script.read_bytes():
        shutil.copyfile(script, runner)
        sandbox.share(RUNNER_DIR, sandbox.ALL_APP_PACKAGES, "read")
    return runner


# ---------------------------------------------------------------- a finished window program
def window_file(space):
    """The file that opens the window of a Python program, or an empty string."""
    files = [f.name for f in space.root.glob("*.py") if re.search(r"^\s*(import|from) (tkinter|customtkinter)\b", f.read_text("utf-8", errors="replace"), re.M)]
    begins = [n for n in files if "mainloop(" in (code := (space.root / n).read_text("utf-8", errors="replace")) and ("__main__" in code or len(files) == 1)]
    return next((n for n in ("main.py", "app.py") if n in begins), begins[0] if begins else "")


def play_window(keeper: TestKeeper, python=None, limits=config.LIMITS, stop=None):
    """Starts the program in a copy where nobody sees it, and presses every button. What went wrong, or an empty list."""
    file, marker, folder = window_file(keeper.space), f"@@{secrets.token_hex(8)}@@", keeper.space.root
    if not file:
        return []
    result = sandbox.run(python or config.SANDBOX_PYTHON, [lent(WINDOW), folder, file, marker], keeper.project_id, folder, limits=limits, stop=stop)
    _, told, data = result.output.rpartition(marker)
    return json.loads(data.strip().split("\n")[0])["found"] if told else []      # it may have ended by itself: then nothing is known, and nothing is claimed


# ---------------------------------------------------------------- is a reported bug real?
JS_PROOF = """test("proof", async () => {
%s
const got = await (%s), same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
throw new Error("@@" + JSON.stringify({ got: String(JSON.stringify(got)), now: same(got, (%s)), right: same(got, (%s)) }));
});
"""
PY_PROOF = """def test_proof():
    import json
%s
    got = (%s)
    raise AssertionError("@@" + json.dumps({"got": repr(got), "now": got == (%s), "right": got == (%s)}))
"""


def try_proof(keeper: TestKeeper, proof, header="", python=None, limits=config.LIMITS, stop=None):
    """A reviewer says that something is wrong: after these lines (run) this value (look_at) is `now`, and should be `right`. Looks what it really is.

    Returns ("real", what it gives), ("not there", what it gives) when the code does it right already, or ("unclear", why).
    A whole test from the reviewer did not work: MEASURED, one expected the wrong value on purpose, so it passed and a real bug was dropped."""
    lines, value, now, right = (re.sub(r"^```\w*\n|\n?```\s*$", "", str(proof.get(k) or "").strip("\n")).rstrip().rstrip(";") for k in ("run", "look_at", "now", "right"))
    value, now, right = value.strip(), now.strip(), right.strip()
    if not value or not now or not right or now == right:
        return "unclear", "it does not say what to look at"
    page = bool(header)
    if page:
        name, code = f"test_proof_{secrets.token_hex(3)}.js", header + "\n" + JS_PROOF % (lines, value, now, right)
    else:
        name = f"test_proof_{secrets.token_hex(3)}.py"
        code = PY_PROOF % (textwrap.indent(textwrap.dedent(lines) or "pass", "    "), value, now, right)
    problem = syntax_problem(name, code)
    if problem:
        return "unclear", problem
    if page:
        rows = pages.run_page_tests(keeper.space, {name: code}).tests
    else:
        keeper.save(name, code)
        try:
            rows = keeper.run([name], python, limits, stop).rows
        finally:
            keeper.remove(name)
    error = next((r["error"] for r in rows if not r["ok"]), "it did not run")
    found = re.search(r"@@(\{.*\})", error)
    if not found:
        return "unclear", error
    try:
        found = json.loads(found[1])
    except ValueError:
        return "unclear", error
    if found["now"] == found["right"]:
        return "unclear", f"{value} is {found['got']}"
    return ("real" if found["now"] else "not there"), f"{value} is {found['got']}, and should be {right}"


# ---------------------------------------------------------------- breaking code on purpose
SWAPS = [(r"(?<![=!<>])===(?!=)", "!=="), (r"!==", "==="), (r"(?<![=!<>])==(?!=)", "!="), (r"!=(?!=)", "=="),
         (r"<=", "<"), (r">=", ">"), (r"(?<=\s)<(?=\s)", ">="), (r"(?<=\s)>(?=\s)", "<="),
         (r"(?<=[\w)\]] )\+(?= )", "-"), (r"(?<=[\w)\]] )-(?= )", "+"), (r"&&", "||"), (r"\|\|", "&&"),
         (r"\band\b", "or"), (r"\bTrue\b", "False"), (r"\bFalse\b", "True"), (r"\btrue\b", "false"), (r"\bfalse\b", "true"),
         (r"(?<![\w.#])\d+(?![\w.%])", lambda m: str(int(m[0]) + 1))]
SIMPLE_LINE = re.compile(r"^\s*(?!return\b|const\b|let\b|var\b|import\b|from\b|def\b|class\b|if\b|for\b|while\b|else\b)[\w.\[\]]+(\s*[-+]?=\s*|\().*[^{:,(]$")


def breakages(path, code, count, seed=0, only=None):
    """Small deliberate mistakes: [(description, broken code)]. only: the line numbers that may be broken."""
    python, lines, found = path.endswith(".py"), code.split("\n"), []
    comment = "#" if python else "//"
    in_doc = False
    for number, line in enumerate(lines):
        bare = line.strip()
        quotes = bare.count('"""') + bare.count("'''")
        if in_doc or quotes or not bare or (only is not None and number + 1 not in only) or bare.startswith((comment, "*", "/*")):
            in_doc = in_doc != (quotes % 2 == 1)
            continue
        strings = [m.span() for m in re.finditer(r"\"[^\"]*\"|'[^']*'|`[^`]*`", line)]
        cut = line.find(" " + comment)
        for pattern, new in SWAPS:
            for match in re.finditer(pattern, line):
                if any(a <= match.start() < b for a, b in strings) or 0 <= cut < match.start():
                    continue
                text = new(match) if callable(new) else new
                found.append((number, f"line {number + 1}: changed {match[0]} to {text}",
                              line[:match.start()] + text + line[match.end():]))
        if SIMPLE_LINE.match(line):
            indent = line[:len(line) - len(line.lstrip())]
            found.append((number, f"line {number + 1}: removed {bare[:50]}", indent + ("pass" if python else ";")))
    chooser = random.Random(seed)
    chooser.shuffle(found)
    result, used = [], set()
    for number, what, line in found:
        broken = "\n".join(lines[:number] + [line] + lines[number + 1:])
        if number in used or (python and syntax_problem(path, broken)):
            continue
        used.add(number)
        result.append((f"{path} {what}", broken))
        if len(result) == count:
            break
    return result


def changed_lines(before, after):
    """Numbers (from 1) of the lines in `after` that are new or different."""
    matcher = difflib.SequenceMatcher(None, before.split("\n"), after.split("\n"), autojunk=False)
    return {n + 1 for kind, _, _, start, end in matcher.get_opcodes() if kind != "equal" for n in range(start, end)}


def try_breakages(keeper: TestKeeper, names, files, count=config.MUTATIONS, python=None, limits=config.LIMITS, stop=None, progress=None, only=None):
    """Breaks the code in small ways and checks that the tests notice. Always puts the code back.

    only: {path: line numbers} keeps to the lines that a change touched."""
    choices = []
    for path in files:
        file = keeper.space.resolve(path)
        if file.suffix in (".py", ".js") and file.is_file():
            code, encoding = decode(file.read_bytes())
            code = code.replace("\r\n", "\n")
            choices += [(file, encoding, *b) for b in breakages(path, code, count, seed=len(code), only=only.get(path) if only is not None else None)]
    random.Random(1).shuffle(choices)
    caught, missed = [], []
    for file, encoding, what, broken in choices[:count]:
        if stop is not None and stop.is_set():
            break
        original = file.read_bytes()
        try:
            file.write_bytes(broken.encode(encoding, "replace"))
            report = keeper.run(names, python, limits, stop)
        finally:
            file.write_bytes(original)
        (missed if report.ok else caught).append(what)
        if progress:
            progress(what, not report.ok)
    return caught, missed
