"""Reads an existing project without a model: what is in each file, what uses what, and which parts matter for a request.

Everything here comes from the files themselves, so it cannot be out of date or made up.
"""
import ast
import json
import math
import re
import sys
from pathlib import Path

import config
from harness.files import CommandError, Refused, inside

NOTES_DIR = "agent-notes"
KINDS = {".py": "Python", ".pyw": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".html": "HTML", ".htm": "HTML", ".css": "CSS",
         ".ts": "TypeScript", ".jsx": "JavaScript", ".tsx": "TypeScript", ".vue": "Vue", ".cs": "C#", ".cpp": "C++", ".c": "C", ".h": "C",
         ".java": "Java", ".rs": "Rust", ".go": "Go", ".php": "PHP", ".rb": "Ruby", ".lua": "Lua", ".ps1": "PowerShell", ".bat": "Batch",
         ".sh": "Shell", ".sql": "SQL"}
TEXTS = {".md", ".txt", ".json", ".toml", ".ini", ".cfg", ".yaml", ".yml", ".csv"}
NOT_OURS = {"dist", "build", "site-packages", ".next", "coverage", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", "vendor", NOTES_DIR}
MAX_FILES, MAX_CHARS = 400, 400_000
JS_LIKE = (".js", ".mjs", ".ts", ".jsx", ".tsx")
_known = {}                                                      # (path, time, size) -> what was found, so asking again is quick


# ================================================================ one file
def _comment_above(lines, number):
    """The one-line description right above a line (1-based), or an empty string."""
    index = number - 2
    while index >= 0 and lines[index].strip().startswith("@"):   # decorators
        index -= 1
    found = []
    while index >= 0 and re.match(r"^\s*(#(?!!)|//|\*|/\*)", lines[index]):
        found.insert(0, re.sub(r"^\s*(#+|//+|/?\*+/?)\s?|\s*\*/\s*$", "", lines[index]).strip())
        index -= 1
    found = [f for f in found if re.search(r"[A-Za-z]{3}", f) and not f.startswith("@") and not re.search(r"[-=*#_~]{5}", f)]      # "---- models ----" is a heading
    return found[0][:160] if found else ""


def _part(line, end, kind, name, sig, about, parent=""):
    return {"line": line, "end": end, "kind": kind, "name": name, "sig": sig, "about": about, "parent": parent}


def _python_parts(text):
    tree, lines, parts = ast.parse(text), text.split("\n"), []

    def about(node):
        doc = ast.get_docstring(node)
        return doc.strip().split("\n")[0][:160] if doc else _comment_above(lines, node.lineno)

    def function(node, parent=""):
        first = min([node.lineno, *(d.lineno for d in node.decorator_list)])
        given = ast.unparse(node.args)
        parts.append(_part(first, node.end_lineno, "method" if parent else "function", node.name, f"{node.name}({given if len(given) < 160 else given[:160] + '...'})", about(node), parent))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function(node)
        elif isinstance(node, ast.ClassDef):
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            parts.append(_part(min([node.lineno, *(d.lineno for d in node.decorator_list)]), node.end_lineno, "class", node.name, f"class {node.name}{f'({bases})' if bases else ''}", about(node)))
            for inner in node.body:
                if isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    function(inner, node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name) and not target.id.startswith("__"):
                    parts.append(_part(node.lineno, node.end_lineno, "value", target.id, f"{target.id} = {' '.join(ast.unparse(node.value).split())[:60] if node.value else '...'}", ""))
    return parts


JS_FUNCTION = re.compile(r"^(\s*)(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s*\*?\s*(\w+)\s*\(([^)]*)\)?")
JS_CLASS = re.compile(r"^(\s*)(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+(\w+)")
JS_ARROW = re.compile(r"^(\s*)(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?(?:function\s*\w*\s*)?(?:\(([^)]*)\)|(\w+))\s*(?::[^=]+)?(?:=>|\{)")
JS_VALUE = re.compile(r"^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*(?::[^=]+)?=\s*(.*)")
JS_METHOD = re.compile(r"^(\s+)(?:static\s+|async\s+|get\s+|set\s+|private\s+|public\s+)*(#?\w+)\s*\(([^)]*)\)\s*(?::[^{]+)?\{")


def _brace_end(lines, index):
    """The last line of a block that starts on lines[index]. Trusts the indentation, which is right for tidy code."""
    indent = re.match(r"\s*", lines[index])[0]
    if lines[index].count("{") and lines[index].count("{") <= lines[index].count("}"):
        return index + 1
    for later in range(index + 1, len(lines)):
        if lines[later].startswith(indent) and lines[later][len(indent):len(indent) + 1] in ("}", ")", "]"):
            return later + 1
    return index + 1


def _script_parts(text, offset=0, base=0):
    """Parts of JavaScript. base is the indentation of the outer level, for scripts inside a page."""
    lines, parts, owner = text.split("\n"), [], None
    for index, line in enumerate(lines):
        number, about = index + 1, None
        if owner and number > owner["end"]:
            owner = None
        depth = len(re.match(r"\s*", line)[0].expandtabs(4))
        found = JS_CLASS.match(line)
        if found and depth <= base:
            owner = _part(number, _brace_end(lines, index), "class", found[2], f"class {found[2]}", _comment_above(lines, number))
            parts.append(owner)
            continue
        found = JS_FUNCTION.match(line) or JS_ARROW.match(line)
        if found and depth <= base:
            given = found[3] or (found[4] if len(found.groups()) > 3 else "") or ""
            parts.append(_part(number, _brace_end(lines, index), "function", found[2], f"{found[2]}({' '.join(given.split())})", _comment_above(lines, number)))
            continue
        found = JS_VALUE.match(line[base:] if line[:base].isspace() or not base else line)
        if found and depth <= base:
            about = re.search(r"//\s*(.+)$", line)
            parts.append(_part(number, _brace_end(lines, index) if re.search(r"[\[{(]\s*$", line) else number, "value", found[1], f"{found[1]} = {re.sub(r'//.*', '', found[2]).strip()[:60]}", about[1][:160] if about else _comment_above(lines, number)))
            continue
        found = JS_METHOD.match(line)
        if owner and found and found[2] not in ("if", "for", "while", "switch", "catch", "function", "return") and depth > base and depth <= base + 4:
            parts.append(_part(number, _brace_end(lines, index), "method", found[2], f"{found[2]}({' '.join(found[3].split())})", _comment_above(lines, number), owner["name"]))
    for part in parts:
        part["line"], part["end"] = part["line"] + offset, part["end"] + offset
    return parts


def _page_parts(text):
    parts = []
    for match in re.finditer(r"<(\w+)[^>]*?\sid\s*=\s*[\"']([^\"']+)", text):
        line = text.count("\n", 0, match.end()) + 1
        parts.append(_part(line, line, "element", f"#{match[2]}", f"<{match[1]}> #{match[2]}", ""))
    for match in re.finditer(r"<script(?![^>]*\ssrc=)[^>]*>(.*?)</script>", text, re.S | re.I):
        code = match[1]
        steps = [len(re.match(r"\s*", line)[0].expandtabs(4)) for line in code.split("\n") if line.strip()]
        parts += _script_parts(code, text.count("\n", 0, match.start(1)), min(steps, default=0))
    return sorted(parts, key=lambda p: p["line"])


def _style_parts(text):
    parts, bare = [], re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
    for match in re.finditer(r"(?:^|(?<=[}{;]))\s*([^{};@]+?)\s*\{", bare):
        name = " ".join(match[1].split())
        line = bare.count("\n", 0, match.start(1)) + 1
        end = bare.find("}", match.end())
        parts.append(_part(line, bare.count("\n", 0, end) + 1 if end > 0 else line, "style", name[:80], name[:80], ""))
    return parts


OTHER_PART = re.compile(r"^\s*(?:pub\s+|public\s+|private\s+|protected\s+|internal\s+|static\s+|async\s+|export\s+|virtual\s+|override\s+)*(?:(class|struct|enum|interface|trait|impl|fn|func|function|def|sub)\s+(\w+)|[\w<>\[\],:*&]+\s+(\w+)\s*\([^;]*\)\s*\{?\s*$)", re.I)


def _other_parts(text):
    lines, parts = text.split("\n"), []
    for index, line in enumerate(lines):
        found = OTHER_PART.match(line)
        name = found and (found[2] or found[3])
        if name and name not in ("if", "for", "while", "switch", "return", "else", "new", "catch"):
            parts.append(_part(index + 1, _brace_end(lines, index), (found[1] or "function").lower(), name, " ".join(line.split()).rstrip("{ ")[:140], _comment_above(lines, index + 1)))
    return parts


def parts_of(path, text):
    """The named parts of a file, in order. A broken file gives an empty list."""
    end = Path(path).suffix.lower()
    try:
        if end in (".py", ".pyw"):
            return _python_parts(text)
        if end in JS_LIKE:
            return _script_parts(text)
        if end in (".html", ".htm", ".vue"):
            return _page_parts(text)
        if end == ".css":
            return _style_parts(text)
        return _other_parts(text) if end in KINDS else []
    except (SyntaxError, ValueError, RecursionError):
        return []


def names_of(path, text):
    """What other files or people may rely on: functions, classes, methods, ids and styles."""
    names = {f"{p['parent']}.{p['name']}" if p["parent"] else p["name"] for p in parts_of(path, text)}
    if path.endswith(".css"):                                    # "#score, #best" still has #score
        names = {one.strip() for name in names for one in name.split(",") if one.strip()}
    return names


ABOUT = re.compile(r"^\s*(?:#|//|/\*+|\*|<!--|\"\"\")?\s*@about\s+(.+?)\s*(?:\*/|-->|\"\"\")?\s*$")
NOTE = re.compile(r"^\s*(?:#|//|/\*+|\*|<!--).*?@note\s+(.+?)\s*(?:\*/|-->)?\s*$")


def about_of(path, text):
    """(what the file is for, where that was found). The place is "header", "docstring", "comment" or an empty string."""
    top = text.split("\n")[:15]
    for index, line in enumerate(top):
        if found := ABOUT.match(line):
            return found[1], "header"
    if path.endswith((".py", ".pyw")):
        try:
            doc = ast.get_docstring(ast.parse(text))
        except (SyntaxError, ValueError):
            doc = None
        if doc and doc.strip():
            return doc.strip().split("\n")[0][:200], "docstring"
    for line in top[:4]:
        found = re.match(r"^\s*(?:#(?!!)|//|/\*+|<!--)\s*(.{12,}?)\s*(?:\*/|-->)?\s*$", line)
        if found and not re.search(r"copyright|license|eslint|coding[:=]|prettier|@ts-|^(load|page):", found[1], re.I):
            return found[1][:200], "comment"
        if line.strip() and not found and not re.match(r"^\s*(#!|<!doctype|<html|['\"]use strict)", line, re.I):
            break
    return "", ""


def _links(path, text):
    """Names of files and packages this file asks for, as written."""
    end = Path(path).suffix.lower()
    if end in (".py", ".pyw"):
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            return []
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found += [("." * 0) + a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = "." * node.level + (node.module or "")
                found.append(base)
                found += [f"{base}.{a.name}" if node.module else f"{base}{a.name}" for a in node.names if a.name != "*"]
        return found
    if end in JS_LIKE or end == ".vue":
        return re.findall(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\(\s*)["']([^"']+)["']""", text)
    if end in (".html", ".htm"):
        return re.findall(r"""<(?:script|link|img|iframe|a)\b[^>]*?\s(?:src|href)\s*=\s*["']([^"'#?]+)""", text, re.I) + re.findall(r"""(?:\bfrom\s*|\bimport\s*\(?\s*)["']([^"']+)["']""", text)
    if end == ".css":
        return re.findall(r"""(?:@import\s+(?:url\()?|url\()\s*["']?([^"')]+)""", text)
    return []


def read_one(space, file):
    info = file.stat()
    key = (str(file), info.st_mtime_ns, info.st_size)
    if key not in _known:
        path, text = space.name(file), space.read_text(space.name(file))
        about, source = about_of(path, text)
        try:
            broken = "" if not path.endswith((".py", ".pyw")) else (ast.parse(text), "")[1]
        except (SyntaxError, ValueError) as error:
            broken = f"line {getattr(error, 'lineno', '?')}: {getattr(error, 'msg', error)}"
        if len(_known) > 3000:
            _known.clear()
        _known[key] = {"path": path, "kind": KINDS[file.suffix.lower()], "lines": text.count("\n") + (not text.endswith("\n")), "chars": len(text), "about": about,
                       "about_from": source, "parts": parts_of(path, text), "links": _links(path, text), "notes": [m[1] for line in text.split("\n") if (m := NOTE.match(line))], "broken": broken}
    return dict(_known[key])


# ================================================================ the whole project
def is_test(path):
    name = path.rsplit("/", 1)[-1]
    return bool(re.match(r"(test_.*|.*_test)\.py$", name) or re.match(r"(test_.*|.*[._-](test|spec))\.(js|mjs|ts|tsx|jsx)$", name))


def survey(space):
    """Everything the harness can find out by itself. Quick, and safe to call often."""
    files, others, left_out = [], [], 0
    for file in space.walk():
        path = space.name(file)
        if any(part.lower() in NOT_OURS for part in Path(path).parts[:-1]):
            continue
        end = file.suffix.lower()
        try:
            size = file.stat().st_size
            if end not in KINDS:
                others.append(path)
            elif len(files) >= MAX_FILES or size > MAX_CHARS or re.search(r"[.-]min\.(js|css)$", path):
                left_out += 1
            else:
                found = read_one(space, file)
                if found["chars"] > 4000 and found["chars"] / max(1, found["lines"]) > 400:      # squeezed code that nobody edits
                    left_out += 1
                else:
                    files.append(found)
        except (CommandError, Refused, OSError):
            left_out += 1
    _connect(space, files)
    result = {"files": files, "others": others, "left_out": left_out, "tests": [f["path"] for f in files if is_test(f["path"])]}
    result["packages"] = _packages(files)
    result["pages"] = [f["path"] for f in files if f["kind"] == "HTML"]
    result["npm"] = "package.json" in others
    return result


MODULE = re.compile(r"^\s*(?:export\s+(?:default\b|const\b|let\b|var\b|function\b|async\b|class\b|\{|\*)|import\s*(?:[\w{*\"']))", re.M)


def is_module(space, path):
    try:
        return path.endswith(".mjs") or (path.endswith(".js") and bool(MODULE.search(space.read_text(path))))
    except (CommandError, Refused, OSError):
        return False


def modules_from(space, path):
    """This module and every module of the project that it imports, each once, the first ones first."""
    found, queue = [], [path]
    while queue and len(found) < 60:
        path = queue.pop(0)
        if path in found:
            continue
        try:
            text = space.read_text(path)
        except (CommandError, Refused, OSError):
            continue
        found.append(path)
        for link in re.findall(r"""^\s*(?:import|export)\b[^;'"`]*?(?:from\s*)?["']([./][^"']+)["']""", text, re.M):
            queue += _guesses(link, path.rpartition("/")[0], "JavaScript")[:1]
    return found


def users_of(space, found, path, wanted):
    """Files that use this one, first those that use the very names this is about."""
    file = next((f for f in found["files"] if f["path"] == path), None)
    if not file:
        return []
    names = {p["name"] for p in file["parts"] if len(p["name"]) > 2} & set(re.findall(r"\w+", wanted))
    near = [p for p in dict.fromkeys(file["used_by"] + file["uses"]) if not is_test(p)]

    def score(other):
        text = space.read_text(other)
        return -sum(len(re.findall(rf"\b{re.escape(n)}\b", text)) for n in names)
    return sorted(near, key=score)


def _connect(space, files):
    """Fills in uses and used_by."""
    by_path = {f["path"].lower(): f for f in files}
    owners, modules = {}, {f["path"] for f in files if f["kind"] == "JavaScript" and MODULE.search(space.read_text(f["path"]))}
    for file in files:
        for part in file["parts"] if file["path"] not in modules else []:
            if file["kind"] == "JavaScript" and part["kind"] in ("class", "function", "value") and len(part["name"]) > 2:
                owners.setdefault(part["name"], file["path"])
    for file in files:
        uses, folder = [], file["path"].rpartition("/")[0]
        for link in file["links"]:
            for guess in _guesses(link, folder, file["kind"]):
                if guess.lower() in by_path and by_path[guess.lower()] is not file:
                    uses.append(by_path[guess.lower()]["path"])
                    break
        if file["kind"] == "JavaScript" and owners and file["path"] not in modules:      # modules say what they use. Plain scripts share their names without importing them
            words = set(re.findall(r"\w+", space.read_text(file["path"])))
            mine = {p["name"] for p in file["parts"]}
            uses += [owners[w] for w in words if w in owners and w not in mine and owners[w] != file["path"]]
        file["uses"] = list(dict.fromkeys(sorted(uses)))
    for file in files:
        file["used_by"] = [f["path"] for f in files if file["path"] in f["uses"]]


def _guesses(link, folder, kind):
    if kind == "Python":
        dots = len(link) - len(link.lstrip("."))
        base = folder.split("/") if folder else []
        inner = link.lstrip(".").replace(".", "/")
        starts = ["/".join(base[:len(base) - dots + 1])] if dots else ["", folder, "src"]
        return [f"{s + '/' if s else ''}{inner}{tail}" for s in starts for tail in (".py", "/__init__.py")]
    if re.match(r"^(\w+:)?//|^data:", link):
        return []
    joined = link.lstrip("/") if link.startswith("/") else f"{folder}/{link}" if folder else link
    clean = []
    for part in joined.split("/"):
        if part == ".." and clean:
            clean.pop()
        elif part not in ("", ".", ".."):
            clean.append(part)
    path = "/".join(clean)
    return [path, *(path + end for end in (".js", ".ts", ".tsx", ".jsx", ".mjs", "/index.js", "/index.ts"))]


def _packages(files):
    """Python packages that are asked for and are neither part of Python nor of the project: {package: [files]}."""
    own = {part for f in files if f["kind"] == "Python" for part in (Path(f["path"]).stem, *Path(f["path"]).parts[:-1])}
    found = {}
    for file in files:
        if file["kind"] == "Python":
            for name in {link.split(".")[0] for link in file["links"] if not link.startswith(".")}:
                if name and name not in sys.stdlib_module_names and name not in own:
                    found.setdefault(name, []).append(file["path"])
    return found


def installed(python):
    """Names that can be imported with this Python, besides its standard library."""
    folder = Path(python).parent
    found = set()
    for place in (folder / "Lib" / "site-packages", folder.parent / "Lib" / "site-packages"):
        if place.is_dir():
            found |= {p.name.split(".")[0] for p in place.iterdir()}
    return found


def cannot_run(found, paths, python):
    """Why files cannot be run or tested on this computer, or an empty string."""
    by_path = {f["path"]: f for f in found["files"]}
    queue, seen = [p for p in paths], set()
    missing = {name for name in found["packages"] if name not in installed(python)}
    ends = {Path(p).suffix.lower() for p in paths}
    odd = sorted(KINDS[e] for e in ends if e in KINDS and e not in (".py", ".pyw", ".js", ".mjs", ".html", ".htm", ".css"))
    if odd:
        return f"{' and '.join(odd)} cannot be run here"
    while queue:                                                 # also what the files themselves use
        file = by_path.get(queue.pop())
        if not file or file["path"] in seen:
            continue
        seen.add(file["path"])
        wanted = sorted(n for n in missing if file["path"] in found["packages"][n])
        if wanted:
            return f"it needs {', '.join(wanted)}, which is not installed here"
        if file["kind"] in ("JavaScript", "HTML"):
            bare = [l for l in file["links"] if file["kind"] == "JavaScript" and not l.startswith((".", "/", "http"))]
            if bare:
                return f"it needs {bare[0]}, which a page cannot load without a build tool"
        queue += file["uses"]
    if ends & {".js", ".mjs"} and found["npm"] and not found["pages"]:
        return "it runs in Node.js, which is not installed here"
    return ""


# ================================================================ what matters for a request
COMMON = set("""the and for that this with from have make makes made want please can could should would add adds change changes edit file files code project program app page when then into
    more less also just like some all any its it's new now use uses using not but are was were will has had you your they them there what which who how why where
    show shows shown over under example one two three big small many much each every only other than first last after before still does let thousands instead right wrong always never""".split())


def words_in(text):
    found = set()
    for word in re.findall(r"[A-Za-z][a-z]+|[A-Z]{2,}|[a-z]{3,}", re.sub(r"_", " ", text)):
        word = word.lower()
        if word in COMMON:
            continue
        word = re.sub(r"(ing|ers?|ed|s)$", "", word) if len(word) > 4 else word
        word = word[:-1] if len(word) > 3 and word.endswith("e") else word      # size, sizes and sizing are one word
        if len(word) > 2 and word not in COMMON:
            found.add(word)
    return found


def rank(space, found, request):
    """Paths of the code files, the ones that fit the request best first."""
    wanted, texts = words_in(request), {}
    for file in found["files"]:
        try:
            texts[file["path"]] = space.read_text(file["path"])
        except (CommandError, Refused, OSError):
            texts[file["path"]] = ""
    lower = {p: t.lower() for p, t in texts.items()}
    scores = {}
    for file in found["files"]:
        path, score = file["path"], 0.0
        for word in wanted:
            holders = sum(word in t for t in lower.values())
            if not holders:
                continue
            rare = math.log(1 + len(lower) / holders)
            if word in lower[path]:
                score += rare * min(3, 1 + math.log(lower[path].count(word))) / (1 + len(lower[path]) / 20_000)      # a huge file holds every word
            if word in path.lower():
                score += 3 * rare
            if any(word in p["name"].lower() or word in p["about"].lower() for p in file["parts"]) or word in file["about"].lower():
                score += 2 * rare
        if path in request:
            score += 50
        named = [p for p in file["parts"] if p["kind"] in ("function", "method", "class") and p["name"].lower() not in ("main", "init") and len(words_in(p["name"])) == 1 and words_in(p["name"]) <= wanted]
        if named:                                                # "sizes should..." and here is a function called size: that is where to look
            score += 6 + 2 * min(5, len(file.get("used_by", [])))
        if re.match(r"(main|app|index|__main__|cli|run)\.\w+$", path.rsplit("/", 1)[-1]):
            score += 1.5
        if is_test(path):
            score *= 0.3
        scores[path] = score + min(len(file.get("used_by", [])), 5) * 0.1
    return sorted(scores, key=lambda p: -scores[p])


# ================================================================ as text for a model
def _file_row(file, detail):
    row = f"{file['path']} ({file['lines']} lines)" + (f": {file['about']}" if file["about"] else "")
    if file.get("broken"):
        row += f" [HAS A SYNTAX ERROR, {file['broken']}]"
    if detail == "name" or is_test(file["path"]):
        return row
    parts = file["parts"]
    if detail == "short":
        names = [p["name"] for p in parts if p["kind"] not in ("method", "style")]
        return row + (f"\n    has: {', '.join(names[:14])}" if names else "")
    for part in parts[:60]:
        if part["kind"] == "style":
            continue
        row += f"\n  {'  ' if part['parent'] else ''}{part['line']}: {part['sig']}" + (f"  - {part['about']}" if part["about"] else "")
    styles = [p["name"] for p in parts if p["kind"] == "style"]
    if styles:
        row += f"\n  styles: {', '.join(dict.fromkeys(styles[:40]))}"
    if len(parts) > 60 and not styles:
        row += f"\n  ... {len(parts) - 60} more parts"
    if file.get("uses"):
        row += f"\n  uses: {', '.join(file['uses'][:8])}"
    for note in file["notes"][:3]:
        row += f"\n  take care: {note}"
    return row


def map_text(found, limit=5000, first=()):
    """The project as a list. The files in `first` get the most detail, the rest what still fits. Always fits in `limit`."""
    order = {p: i for i, p in enumerate(first)}
    files = sorted(found["files"], key=lambda f: order.get(f["path"], 999))
    others = [o for o in found["others"] if not o.startswith(".")]
    tail = f"Other files: {', '.join(others[:12])}{f' and {len(others) - 12} more' if len(others) > 12 else ''}"[:240] if others else ""
    left = limit - len(tail) - 60
    rows = {}
    for file in files:                                           # every file is at least named, if there is room
        row = file["path"]
        if len(row) + 1 > left:
            break
        rows[file["path"]] = row
        left -= len(row) + 1
    leading = [f for f in files if f["path"] in order] or files
    for detail, chosen in (("name", leading), ("short", leading), ("full", leading), ("name", files), ("short", files), ("full", files)):
        for file in chosen:
            old = rows.get(file["path"])
            row = _file_row(file, detail)
            if len(row) > limit * 0.4 and len(files) > 3:        # one huge file must not push the others out
                continue
            if old is not None and len(row) > len(old) and len(row) - len(old) <= left:
                left -= len(row) - len(old)
                rows[file["path"]] = row
    bare = [p for p in rows if rows[p] == p and p not in order]
    if len(bare) > 12:                                           # a long list of names helps nobody: count them per folder
        folders = {}
        for path in bare:
            folders.setdefault(path.rpartition("/")[0], []).append(path)
        for folder, inside in folders.items():
            if folder and len(inside) > 3:
                for path in inside:
                    del rows[path]
                rows[folder + "/"] = f"{folder}/ ({len(inside)} more files. See them with <list path=\"{folder}\"/>)"
    lines = list(rows.values())
    if sum(1 for f in files if f["path"] in rows) + sum(len(v) for k, v in (folders.items() if len(bare) > 12 else ()) if k + "/" in rows) < len(files):
        lines.append("... and more code files")
    return "\n".join(lines + [tail] * bool(tail))


def focused(path, text, wanted, room):
    """The parts of a long file that fit the wanted words, with their line numbers."""
    parts, lines = [p for p in parts_of(path, text)], text.split("\n")
    names = set(re.findall(r"\w+", wanted))
    words = words_in(wanted)

    def score(part):
        body = "\n".join(lines[part["line"] - 1:part["end"]]).lower()
        return (6 if part["name"].lstrip("#.") in names and len(part["name"]) > 2 else 0) + 3 * len(words & words_in(part["name"])) + sum(w in body for w in words) * (0.5 if part["kind"] != "class" else 0.1)

    inner = [p for p in parts if not (p["kind"] == "class" and any(q["parent"] == p["name"] for q in parts))]
    chosen, used = [(1, min(12, len(lines)))], sum(map(len, lines[:12]))
    for part in sorted(inner, key=score, reverse=True):
        length = sum(len(l) + 1 for l in lines[part["line"] - 1:part["end"]])
        if score(part) <= 0 or used + length > room:
            continue
        chosen.append((max(1, part["line"] - 1), part["end"]))
        used += length
    spans = []
    for start, end in sorted(chosen):
        if spans and start <= spans[-1][1] + 2:
            spans[-1] = (spans[-1][0], max(end, spans[-1][1]))
        else:
            spans.append((start, end))
    return "\n".join(f"[lines {a}-{b}]\n" + "\n".join(lines[a - 1:b]) for a, b in spans)


def code_view(space, paths, room, wanted="", whole=14_000):
    """The code of these files, in full while it fits, else only the parts that matter."""
    blocks, left = [], room
    for index, path in enumerate(paths):
        try:
            text = space.read_text(path)
        except (CommandError, Refused, OSError):
            continue
        if left < 400:
            break
        if len(text) <= min(left - 60, whole):
            block = f"CONTENT OF {path}\n{text}"
        else:
            share = max(1200, min(left - 200, int(left / max(1, min(3, len(paths) - index))) if len(text) > left else whole))
            view = focused(path, text, wanted, min(share, left - 200))
            if len(view) > left:
                view = view[:left - 200] + "\n... cut here"
            total = text.count("\n") + (not text.endswith("\n"))
            block = f"PARTS OF {path} (it has {total} lines, only some are shown. Read others with <read path=\"{path}\" lines=\"40-90\"/>)\n{view}"
        blocks.append(block)
        left -= len(block) + 2
    return "\n\n".join(blocks)


def page_for(found, paths):
    """The page that shows these files: one of them, or one that loads them."""
    pages = [p for p in paths if p.endswith((".html", ".htm"))]
    if pages:
        return pages[0]
    by_path, queue, seen = {f["path"]: f for f in found["files"]}, list(paths), set()
    while queue:
        file = by_path.get(queue.pop(0))
        if file and file["path"] not in seen:
            seen.add(file["path"])
            if file["kind"] == "HTML":
                return file["path"]
            queue += file["used_by"]
    return ""


def open_the_page(code, pages):
    """For a page that does not exist yet: a test that looks for page elements has to open the page. Loading only the script can never pass.
    MEASURED: it stopped a real job on 26 December 2026, because reading the tests did not show it."""
    first = re.match(r"\s*//\s*load:[^\n]*", code)
    looks = re.search(r"""\bclick\(\s*["'`]|\bgetElementById\(|\bquerySelector(?:All)?\(""", code)
    if not first or not looks or not pages or re.search(r"createElement|innerHTML\s*\+?=[^=]|insertAdjacentHTML", code):      # it makes its own elements
        return code
    return f"// page: {next((p for p in pages if p.endswith('index.html')), pages[0])}" + code[first.end():]


def test_place(space, code):
    """Makes a test open the whole page when the script that it loads cannot live without it: one that uses page elements, or names from other scripts."""
    first = re.match(r"\s*//\s*load:\s*(.+)", code)
    if not first:
        return code
    found = survey(space)
    files = {f["path"]: f for f in found["files"]}
    loaded = [f for f in re.split(r"[,\s]+", first[1].strip()) if f in files]
    page = page_for(found, loaded)
    if not page:
        return code
    if loaded and all(is_module(space, f) for f in loaded):      # modules bring what they need. The page is only needed for its elements
        texts = "\n".join(space.read_text(m) for f in loaded for m in modules_from(space, f))
        needs = re.search(r"\bdocument\b|\bclick\(|\bpressKey\(", code) or re.search(r"^(?:export\s+)?(?:const|let|var)\s[^\n]*=\s*document\.", texts, re.M)
        return code[:first.start()] + f"// page: {page}" + code[first.end():] if needs else code
    texts = "\n".join(space.read_text(f) for f in loaded)
    others = {p["name"] for f in files[page]["uses"] if f in files and f not in loaded for p in files[f]["parts"] if not p["parent"] and len(p["name"]) > 2}
    if re.search(r"\bdocument\b", texts + code) or any(re.search(rf"\b{re.escape(n)}\b", texts) for n in others):
        return code[:first.start()] + f"// page: {page}" + code[first.end():]
    return code


def own_rules(space):
    """What the project says about itself: the start of its README, and its own instructions."""
    found = []
    for name, room in (("AGENTS.md", 1200), ("README.md", 1400), ("README.txt", 800)):
        try:
            text = space.read_text(name).strip()
        except (CommandError, Refused, OSError):
            continue
        if text:
            found.append(f"FROM {name}\n{text[:room]}" + ("\n..." if len(text) > room else ""))
    return "\n\n".join(found[:2])


def in_words(found):
    """One sentence for the user."""
    kinds = {}
    for file in found["files"]:
        kinds[file["kind"]] = kinds.get(file["kind"], 0) + 1
    listed = ", ".join(f"{n} {k}" for k, n in sorted(kinds.items(), key=lambda x: -x[1])[:4])
    lines = sum(f["lines"] for f in found["files"])
    return f"{len(found['files'])} code file{'s' if len(found['files']) != 1 else ''} ({listed}) with {lines:,} lines" if found["files"] else "no code yet"


def same_folder(one, other):
    return inside(one, other) and inside(other, one)


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return default


def about_store(folder):
    """Where descriptions of a project's files are remembered, outside the project."""
    import hashlib
    return config.DATA_DIR / "about" / f"{hashlib.sha256(str(folder).lower().encode()).hexdigest()[:16]}.json"
