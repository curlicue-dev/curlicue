"""Reads command tags from a model's reply and runs them (PLAN.md section 6).

The tags look like XML but are not parsed as XML, because code is full of < and &.
"""
import html
import re
import shlex
from dataclasses import dataclass, field

from harness import library
from harness.files import CommandError, Refused

BLOCKS = ("write", "edit", "make_image", "done", "ask", "problem")            # have a closing tag
SINGLES = ("list", "search", "read", "move", "delete", "run", "test", "open_page", "view_image", "web_search", "web_read")
NAMES = BLOCKS + SINGLES
OPEN = re.compile(rf"^[ \t]*<({'|'.join(NAMES)})\b((?:\s+[\w-]+\s*=\s*(?:\"[^\"\n]*\"|'[^'\n]*'))*)\s*(/?)>", re.M)
ATTRIBUTE = re.compile(r"([\w-]+)\s*=\s*(?:\"([^\"\n]*)\"|'([^'\n]*)')")

HELP = {
    "list": '<list path=""/>\nShows the files in the project.',
    "search": '<search text="speed"/>\nFinds text in all files. Add files="*.js" to look only in some.',
    "read": '<read path="game.js"/>\nOpens a file. For part of a long file, add lines="40-90".',
    "write": '<write path="game.js">\nthe whole file\n</write>\nCreates or replaces a file. Never put ``` around the code.',
    "edit": ('<edit path="game.js">\n<find>\nspeed = 5\n</find>\n<replace>\nspeed = 8\n</replace>\n</edit>\n'
             "Changes part of a file. The find text must be copied exactly and must appear only once in the file."),
    "move": '<move path="old.js" to="new.js"/>\nMoves or renames a file.',
    "delete": '<delete path="old.js"/>\nDeletes a file.',
    "run": '<run file="main.py" args="--size 10"/>\nRuns a script and shows its output. It has no network and stops after {seconds} seconds.',
    "test": "<test/>\nRuns the tests for this step and shows the results.",
    "open_page": ('<open_page path="index.html" keys="Enter,Right,Down"/>\nLoads a page in a browser, clicks its Start button, '
                  "presses the keys and shows any errors."),
    "make_image": '<make_image path="images/cat.png" size="512x512">\nwhat the picture shows\n</make_image>\nMakes a picture.',
    "view_image": '<view_image path="images/cat.png"/>\nLooks at a picture.',
    "web_search": '<web_search text="snake game rules"/>\nSearches the web.',
    "web_read": '<web_read address="https://example.com/page"/>\nReads a web page as text.',
    "done": "<done>\none or two sentences saying what you did\n</done>\nUse this when the step is finished.",
    "ask": "<ask>\nyour question\n</ask>\nOnly for something you cannot continue without.",
    "problem": "<problem>\nwhat is wrong and why\n</problem>\nUse this if a test is wrong or the step is impossible.",
}


@dataclass
class Command:
    name: str
    values: dict = field(default_factory=dict)
    body: str = ""
    start: int = 0
    end: int = 0

    def short(self):
        """One line for the Activity list."""
        detail = self.values.get("path") or self.values.get("file") or self.values.get("text") or self.values.get("address") or ""
        if self.name == "move":
            detail += f" to {self.values.get('to', '')}"
        if self.name == "run" and self.values.get("args"):
            detail += " " + self.values["args"]
        return f"{self.name} {detail}".strip()


def _strip_outer(text):
    """Removes the line breaks next to the tags and any ``` fence the model added by habit."""
    text = re.sub(r"\A[ \t]*\r?\n", "", text)
    text = re.sub(r"\n?[ \t]*\Z", "", text)
    fenced = re.match(r"\A\s*```[\w+#.-]*[ \t]*\n(.*?)\n?[ \t]*```\s*\Z", text, re.S)
    return fenced[1] if fenced else text


def _find_end(text, name, start):
    """The last closing tag that belongs to this command: the last one before the next command begins."""
    closing = re.compile(rf"</{name}\s*>")
    ends = list(closing.finditer(text, start))
    if not ends:
        return None
    for index, end in enumerate(ends):
        later = OPEN.search(text, end.end())
        if later is None:
            return ends[-1]                                      # nothing follows: the very last closing tag wins
        if text[end.end():later.start()].strip() == "" or index == len(ends) - 1:
            return end
        if ends[index + 1].start() > later.start():
            return end
    return ends[-1]


# Some models fall back to the format they were trained with: <|tool_call>call:read path="game.js"<tool_call|>
OWN_FORMAT = re.compile(rf"<\|tool_call>\s*(?:call:)?\s*({'|'.join(SINGLES)})\b((?:\s+[\w-]+\s*=\s*(?:\"[^\"\n]*\"|'[^'\n]*'))*)\s*/?>?\s*(?:<tool_call\|>|\Z)")
EXAMPLES = ("the whole file", "what the picture shows")


# Others do the same. MEASURED: in 4 of 5 real prompts it wrote <function name="edit"><param name="path">a.js</param>...</function> or the mixture <function name="read path="a.js"/>
TAGGED = re.compile(rf"<function name=\"({'|'.join(NAMES)})\"\s*>((?:\s*<param name=\"\w+\"\s*>(?:\s*<!\[CDATA\[.*?\]\]>\s*|(?!\s*<!\[CDATA\[).*?)</param>)*)\s*</function>", re.S)
PARAM = re.compile(r"<param name=\"(\w+)\"\s*>(?:\s*<!\[CDATA\[(.*?)\]\]>\s*|(?!\s*<!\[CDATA\[)(.*?))</param>", re.S)
MIXTURE = re.compile(rf"<function name=\"({'|'.join(NAMES)})\"?((?:\s+[\w-]+\s*=\s*\"[^\"\n]*\")*)\s*/>")
BODIES = ("content", "body", "code", "summary", "message", "question", "description", "text")


def _function(match):
    """One command in the <function name=...> format, written in ours."""
    name, attributes, body = match[1], "", ""
    for key, exact, plain in PARAM.findall(match[2]):
        value = exact or (html.unescape(plain) if "<" not in plain else plain)
        if name == "edit" and key in ("find", "replace"):
            body += f"<{key}>\n{value}\n</{key}>\n"
        elif name in BLOCKS and name != "edit" and key in BODIES:
            body = f"{value}\n"
        else:
            quote = "'" if '"' in value else '"'
            attributes += f" {key}={quote}{value.strip()}{quote}"
    return f"\n<{name}{attributes}>\n{body}</{name}>\n" if name in BLOCKS else f"\n<{name}{attributes}/>\n"


# The <function=...> format (harness/native.py)
CALLED = re.compile(rf"(?:<tool_call>\s*)?<function=({'|'.join(NAMES)})>\s*((?:<parameter=\w+>.*?</parameter>\s*)*)</function>(?:\s*</tool_call>)?", re.S)
VALUE = re.compile(r"<parameter=(\w+)>\n?(.*?)\n?</parameter>", re.S)


def _called(match):
    name, attributes, body = match[1], "", ""
    for key, value in VALUE.findall(match[2]):
        if name == "edit" and key in ("find", "replace"):
            body += f"<{key}>\n{value}\n</{key}>\n"
        elif name in BLOCKS and name != "edit" and key in BODIES:
            body = f"{value}\n"
        else:
            quote = "'" if '"' in value else '"'
            attributes += f" {key}={quote}{value.strip()}{quote}"
    return f"\n<{name}{attributes}>\n{body}</{name}>\n" if name in BLOCKS else f"\n<{name}{attributes}/>\n"


def own_format(text):
    called = CALLED.search(text)
    if called and not OPEN.search(text[:called.start()]):
        return text[:called.start()] + _called(called) + text[called.end():]
    text = OWN_FORMAT.sub(lambda m: f"\n<{m[1]}{m[2]}/>\n", text)
    stray = re.search(rf"^[ \t]*>(?=<(?:{'|'.join(NAMES)})\b)", text, re.M)      # the same models again: ><edit path="a.js">
    if stray and not OPEN.search(text[:stray.start()]):
        text = text[:stray.start()] + text[stray.end():]
    at = text.find("<function name=")
    if at < 0 or OPEN.search(text[:at]):                         # inside a file that is being written it is code
        return text
    found = TAGGED.match(text, at)
    if found:
        return text[:at] + _function(found) + text[found.end():]
    found = MIXTURE.match(text, at)
    return f"{text[:at]}\n<{found[1]}{found[2]}/>\n{text[found.end():]}" if found else text


def parse(text, complete=False):
    """The first command in a reply, or None. Raises CommandError if it is there but broken.
    complete=True means the model stopped by itself, so a forgotten </write> at the very end can be filled in."""
    text = own_format(text)
    match = OPEN.search(text)
    if not match:
        if re.search(rf"<({'|'.join(NAMES)})\b", text):
            raise CommandError("That command is not written correctly. It must start on its own line, with values in double quotes. "
                               'Example: <read path="game.js"/>')
        return None
    name, attributes, closed = match[1], match[2], match[3]
    values = {key: double or single for key, double, single in ATTRIBUTE.findall(attributes)}
    command = Command(name, values, "", match.start(), match.end())
    if name not in BLOCKS:
        return command
    if closed:
        if name in ("done", "ask", "problem"):
            command.body = values.get("text") or values.get("summary") or ""
            return command
        raise CommandError(f"<{name}> needs content and a closing tag.\n{HELP[name]}")
    end = _find_end(text, name, match.end())
    if end is None:
        if name in ("done", "ask", "problem"):
            command.body, command.end = text[match.end():].strip(), len(text)
            return command
        if complete and name == "write" and not OPEN.search(text, match.end()):
            command.body, command.end = _strip_outer(re.sub(r"</?\w*\s*\Z", "", text[match.end():])), len(text)
            return command
        raise CommandError(f"The <{name}> command has no closing </{name}> tag, so nothing was saved. "
                           "If the file is long, write a shorter first part, then add the rest with edit.")
    command.body, command.end = text[match.end():end.start()], end.end()
    if name == "edit":
        parts = re.search(r"<find>(.*?)</find>\s*<replace>(.*)</replace>", command.body, re.S)
        if not parts:
            raise CommandError(f"<edit> needs a <find> part and a <replace> part.\n{HELP['edit']}")
        command.values["find"], command.values["replace"] = _strip_outer(parts[1]), _strip_outer(parts[2])
        command.body = ""
    else:
        command.body = _strip_outer(command.body)
    return command


def started(text):
    """True as soon as a command has been opened."""
    return any(f"<{name}" in text or f'<function name="{name}' in text or f"<function={name}>" in text for name in HELP)


TALK = 1200                                                  # letters. A message needs a few sentences


def finished(text):
    """While a reply streams in: true once its first command is complete, so no time is wasted on what comes after."""
    text = own_format(text)
    first = OPEN.search(text)
    if not first:
        return False
    if first[1] in BLOCKS and not first[3]:
        end = _find_end(text, first[1], first.end())
        if not end and first[1] in ("done", "ask", "problem") and len(text) - first.end() > TALK:      # MEASURED: such a message once went on for 8 minutes
            return True
        return bool(end and ("\n" in text[end.end():] or len(text) - end.end() > 3))      # MEASURED: with a forced format it went on for 4,500 tokens that nobody sees
    return len(text) - first.end() > 3 or "\n" in text[first.end():]


def help_text(names, seconds=60):
    return "\n\n".join(HELP[name].replace("{seconds}", str(seconds)) for name in names)


def cut_middle(text, limit=6000):
    if len(text) <= limit:
        return text
    head, tail = int(limit * 0.6), int(limit * 0.4)
    return f"{text[:head]}\n... {len(text) - limit:,} characters cut from the middle ...\n{text[-tail:]}"


def line_range(value):
    if not value:
        return None, None
    found = re.fullmatch(r"\s*(\d+)\s*(?:[-:,]\s*(\d+)?)?\s*", value)
    if not found:
        raise CommandError('Write lines like this: lines="40-90".')
    return int(found[1]), int(found[2]) if found[2] else (None if re.search(r"[-:,]", value) else int(found[1]))


MUSING = re.compile(r"(?:#|//|/\*|^\s*\*)\s*(?:wait,|hmm|actually,|let me |let's (?:check|think|see))|(?:#|//|/\*|^\s*\*).*?\b(?:we need to check|the logic should be|this part is tricky|to satisfy the test)", re.I)


class Tools:
    """Runs commands for one step. `actions` supplies the ones that need the engine: test, run, open_page..."""

    def __init__(self, space, allowed, actions=None, only_write=None):
        self.space, self.allowed = space, tuple(allowed)
        self.actions, self.only_write = actions or {}, only_write
        self.guard = lambda path, new: None                      # may refuse a change that would lose something. new is None for a deletion
        self.changes = []

    def execute(self, command: Command):
        """Returns the text shown to the model. Raises CommandError or Refused with a helpful message."""
        name, values = command.name, command.values
        if name not in self.allowed:
            raise Refused(f"The {name} command is not available here. You can use: {', '.join(self.allowed)}.")
        needed = {"read": "path", "write": "path", "edit": "path", "delete": "path", "move": "path", "run": "file",
                  "search": "text", "make_image": "path", "view_image": "path", "web_search": "text", "web_read": "address"}.get(name)
        if needed and not values.get(needed):
            raise CommandError(f"{name} needs {needed}=\"...\".\n{HELP[name]}")
        if name in ("write", "edit", "move", "delete") and self.only_write:
            if name in ("move", "delete") or self.space.resolve(values["path"]) != self.space.resolve(self.only_write):
                raise Refused(f"You may only change {self.only_write} in this step.")
        if name in ("read", "write", "edit", "move", "delete") and library.is_one(values["path"]):
            raise Refused(f"{values['path']} is a library that is there already. Nobody has to read or change it: just load it in the page and use it as the guide says.")
        if name in self.actions:
            return self.actions[name](command)
        if name == "list":
            return self.space.listing(values.get("path", ""))
        if name == "search":
            return self.space.search(values["text"], values.get("path", ""), values.get("files", "*"))
        if name == "read":
            return self.space.read(values["path"], *line_range(values.get("lines")))
        if name == "write":
            if not command.body.strip():
                raise CommandError("The file would be empty. Put its content between the tags.")
            if command.body.strip().lower() in EXAMPLES:         # MEASURED: it copied the example from the help, twice, over a working file
                raise CommandError(f"“{command.body.strip()}” was only the example. Put the real content between the tags, or use edit to change a part.")
            self._no_musing(values["path"], command.body)
            self.guard(values["path"], command.body + "\n")
            change = self.space.write(values["path"], command.body + "\n", allow_locked=bool(self.only_write))
            if change.before == change.after:
                return f"Nothing changed: {change.path} already had exactly this content."
            self.changes.append(change)
            return f"Saved {change.path} ({command.body.count(chr(10)) + 1} lines)." + self._check(change)
        if name == "edit":
            self._no_musing(values["path"], values["replace"], values["find"])
            change = self.space.edit(values["path"], values["find"], values["replace"], allow_locked=bool(self.only_write), check=lambda new: self.guard(values["path"], new))
            self.changes.append(change)
            return f"Changed {change.path}:\n{cut_middle(change.diff(), 1500)}" + self._check(change)
        if name == "move":
            if not values.get("to"):
                raise CommandError(f"move needs to=\"...\".\n{HELP['move']}")
            self.changes.append(self.space.move(values["path"], values["to"]))
            return "Moved."
        if name == "delete":
            self.guard(values["path"], None)
            self.changes.append(self.space.delete(values["path"]))
            return "Deleted."
        raise CommandError(f"{name} cannot be used here.")

    @staticmethod
    def _no_musing(path, new, old=""):
        """Small models sometimes think in comments inside the code. That leaves half a change behind, and they trip over it later."""
        found = [line.strip() for line in new.split("\n") if MUSING.search(line) and line not in old]
        if found and path.endswith((".py", ".js", ".mjs", ".html", ".css", ".ts")):
            raise CommandError(f"Not saved, because it has your thoughts in it as comments: {found[0][:120]}\nWork it out before the command. Then send only finished code.")

    @staticmethod
    def _check(change):
        problem = syntax_problem(change.path, change.after or "")
        return f"\nWARNING: this file has a syntax error: {problem}. Fix it." if problem else ""


NOTHING = r"(?:undefined|null|None)"


def contradiction(text):
    """Two checks, one right after the other, that cannot both pass: a value has to be undefined, and then it has to be something. Returns the first line."""
    empty = {}                                                   # value -> the line that says it is nothing
    for line in text.splitlines():
        code = re.sub(r"^\s*(//|#).*", "", line).strip()
        if not code:
            continue
        if not re.match(r"(self\.)?assert\w*\s*\(", code):
            empty = {}                                           # something happened in between, so the value may have changed
            continue
        for value, line_before in empty.items():
            v = re.escape(value)
            if re.match(rf"""(self\.)?assert\w*\(\s*(typeof\s+{v}\s*===?\s*["'](?!undefined|object)|{v}\s*(,\s*["'`]|\)\s*;?$)|{v}\s*!==?\s*{NOTHING}\b)""", code) and not code.startswith(("assertEqual", "self.assertEqual", "self.assertIsNone", "self.assertFalse")):
                return line_before
        found = re.match(rf"(?:self\.)?assertEqual\(\s*([\w.\[\]]+)\s*,\s*{NOTHING}\s*[,)]", code)
        if found:
            empty[found[1]] = line.strip()
    return ""


def impossible_check(text):
    """Finds a test that can never pass: a value is expected to be itself plus or minus something, or two checks exclude each other. Returns the line, or an empty string."""
    if contradiction(text):
        return contradiction(text)
    for line in text.splitlines():
        found = re.search(r"assertEqual\((.*)\)", line)
        depth = 0
        for i, c in enumerate(found[1] if found else ""):
            depth += (c in "([{") - (c in ")]}")
            if c == "," and depth == 0:
                actual, expected = found[1][:i].strip(), found[1][i + 1:]
                if re.search(r"[A-Za-z_]", actual) and re.search(rf"(?<![\w.]){re.escape(actual)}(?![\w(])[\w.\[\]]*\s*[-+]\s*\d", expected):
                    return line.strip()
                break
    return ""


PAGE_ID = re.compile(r"""\bid\s*=\s*\\?["']([\w-]+)|getElementById\(\s*["'`]([\w-]+)|(?<=["'`])#([\w-]+)""")


def same_ids(tests, interface):
    """Tests often write best-score where the interface says bestScore. Puts the interface's spelling in the tests."""
    ids = lambda text: {a or b or c for a, b, c in PAGE_ID.findall(text)}
    plain = lambda name: re.sub(r"[-_]", "", name).lower()
    wanted = ids(interface)
    for name in ids(tests) - wanted:
        right = [w for w in wanted if plain(w) == plain(name)]
        if len(right) == 1:
            tests = re.sub(rf"""((?:getElementById\(\s*|["'` ])["'`#]?#?){re.escape(name)}(?![\w-])""", lambda m: m[1] + right[0] if m[1].rstrip("\"'`#").endswith("(") or "#" in m[1] else m[0], tests)
    return tests


FUNCTION = re.compile(r"^\s*(?:export\s+|async\s+|static\s+)*(?:def\s+(\w+)|function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>|(?!if\b|for\b|while\b|switch\b|catch\b|return\b)(\w+)\s*\([^)]*\)\s*\{)")


def luck(files):
    """Which functions give different results each time, in {path: code}. A test that forgets this fails now and then."""
    lucky, bodies = {}, {}
    for path, code in files.items():
        name = ""
        for line in code.splitlines():
            found = FUNCTION.match(line)
            name = next((g for g in found.groups() if g), name) if found else name
            bodies.setdefault((path, name), []).append(line)
            if name and re.search(r"Math\.random\(|\brandom\.\w+\(|\brandint\(|\bshuffle\(", line):
                lucky[name] = path
    callers = {}
    for (path, name), lines in bodies.items():
        used = [n for n in lucky if n != name and any(re.search(rf"\b{re.escape(n)}\(", line) for line in lines)]
        if name and used and name not in lucky:
            callers[name] = (path, used[0])
    return [f"{name} in {path} uses random values" for name, path in lucky.items()] + [f"{name} in {path} calls {used}" for name, (path, used) in callers.items()]


def syntax_problem(path, text):
    """Finds broken Python or JSON straight away. Only parses the text, never runs it."""
    try:
        if path.endswith(".py"):
            import ast
            ast.parse(text)
        elif path.endswith(".json"):
            import json
            json.loads(text)
    except (SyntaxError, ValueError) as error:
        where = f"line {error.lineno}: {error.msg}" if isinstance(error, SyntaxError) else str(error)
        return where
    return ""


def never_closed(text):
    """Where a comment, a text or a bracket of a script begins that never ends, or "". A browser only says that the file ended too early."""
    return brackets(text)[1]


def brackets(text):
    """({place of { ( [: place of its end}, what was never closed or "") of a script."""
    open_, i, line, ends = [], 0, 1, {}
    pairs = {")": "(", "]": "[", "}": "{"}
    while i < len(text):
        c, two = text[i], text[i:i + 2]
        inside = bool(open_) and open_[-1][0] == "`"
        if two == "//" and not inside:
            i = text.find("\n", i)
            if i < 0:
                break
            continue
        if two == "/*" and not inside:
            end = text.find("*/", i + 2)
            if end < 0:
                return ends, f"the comment that starts in line {line} is never closed with */"
            line += text.count("\n", i, end)
            i = end + 2
            continue
        if c == "/" and not inside and re.search(r"(^|[(,=:\[!&|?{};>+]|\breturn)\s*$", text[max(0, i - 40):i]):      # a search pattern
            pattern = re.compile(r"/(?:[^/\\\[\n]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/").match(text, i)
            if pattern:
                i = pattern.end()
                continue
        if c in "\"'" and not inside:
            i += 1
            while i < len(text) and text[i] not in (c, "\n"):
                i += 2 if text[i] == "\\" else 1
            if i < len(text) and text[i] == "\n":
                continue
        elif c == "`" and open_ and open_[-1][0] == "`":
            open_.pop()
        elif c == "`":
            open_.append((c, line, i))
        elif open_ and open_[-1][0] == "`":                      # inside a text: only ${ counts
            if c == "\\":
                i += 1
            elif two == "${":
                open_.append(("{", line, i + 1))
                i += 1
        elif c in "([{":
            open_.append((c, line, i))
        elif c in pairs:
            if not open_ or open_[-1][0] != pairs[c]:
                return ends, ""                              # more than one thing is wrong, or a pattern was read as code: rather say nothing
            ends[open_.pop()[2]] = i
        line += i < len(text) and text[i] == "\n"
        i += 1
    return ends, f"the {open_[-1][0]} in line {open_[-1][1]} is never closed" if open_ else ""


def split_args(text):
    try:
        return [a.strip('"') for a in shlex.split(text or "", posix=False)]
    except ValueError as error:
        raise CommandError(f"The args could not be read: {error}") from None
