"""Questions, the plan, splitting big steps, and plan reviews."""
import builtins
import re
from pathlib import Path

import config
from harness import library, notes, recipes, scheduler, survey
from harness.context import plan_text, prompt, step_text
from harness.models import NoUse

TEXT = {"type": "string"}
TEXTS = {"type": "array", "items": TEXT, "maxItems": 8}
RULE = {"type": "string", "maxLength": 450}                 # MEASURED: one "rule" went on for thousands of letters; faults() refuses longer ones anyway


def obj(**fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


STEP = obj(title=TEXT, goal=TEXT, files={"type": "array", "items": TEXT, "maxItems": 4},
           depends={"type": "array", "items": {"type": "integer"}, "maxItems": 8},
           role={"enum": ["code", "image", "write"]}, test={"enum": ["python", "page", "none"]},
           interface=TEXT, must={"type": "array", "items": RULE, "maxItems": 7}, big={"type": "boolean"})


def step_list(low, high):
    return {"type": "array", "items": STEP, "minItems": low, "maxItems": high}


UNDERSTAND = obj(title=TEXT, brief=TEXT, assumptions={"type": "array", "items": TEXT, "maxItems": 6},
                 questions={"type": "array", "maxItems": 4, "items": obj(question=TEXT, default=TEXT, why=TEXT)})
FAULT = obj(steps=TEXT, now=TEXT, right=TEXT)
UNDERSTAND_CHANGE = {**UNDERSTAND, "properties": {**UNDERSTAND["properties"], "faults": {"type": "array", "items": FAULT, "maxItems": 3}}, "required": [*UNDERSTAND["required"], "faults"]}
FILTER = obj(ask={"type": "boolean"}, reason=TEXT, default=TEXT)
REVIEW = obj(reasons=TEXTS, verdict={"enum": ["approve", "simplify", "redo"]},
             remove={"type": "array", "items": {"type": "integer"}, "maxItems": 30})


def rewritten(count):
    """New versions of up to count steps. Only numbers that exist: the model once made up a step 2, and then could not stop."""
    return {"type": "array", "maxItems": count, "items": obj(number={"enum": list(range(1, count + 1))}, interface=TEXT, must={"type": "array", "items": RULE, "maxItems": 7})}


def words(text):
    return set(re.findall(r"[a-z0-9]{3,}", text.lower()))


def same_step(child, parent):
    """True if a child says the same thing as its parent."""
    a, b = words(child["title"] + " " + child["goal"]), words(parent["title"] + " " + parent["goal"])
    return bool(a and b) and len(a & b) / len(a | b) > 0.85


def whole_page(step, steps):
    """A page with its own script, beside a step that makes the rules, is one piece of work: a page with nothing working in it cannot be checked."""
    ends = {Path(f).suffix for f in step["files"]}
    return {".html", ".js"} <= ends and len(step["files"]) <= 4 and any(s["id"] != step["id"] and any(f.endswith(".js") for f in s["files"]) for s in steps)


CODE_FILES = (".js", ".html", ".css", ".py")


HEAD = re.compile(r"^[ \t]*(?:(?:async|static|export|default)\s+)*(?:function\s+)?(?!if\b|for\b|while\b|switch\b|catch\b|constructor\b|function\b)\w+\s*\([^\n]*\)\s*\{[ \t]*(?=\n)", re.M)


def no_bodies(interface):
    """An interface is a list of names. MEASURED: when whole functions are copied into it, they are read again in each of 30 replies, and the coder types them over, mistakes included."""
    if len(interface) < 900:
        return interface
    text, at = "", 0
    for head in HEAD.finditer(interface):
        if head.start() < at:                                    # inside a function that was taken out
            continue
        depth, end = 1, head.end()
        while end < len(interface) and depth:
            depth += (interface[end] == "{") - (interface[end] == "}")
            end += 1
        if depth:
            break                                                # not balanced: leave the rest as it is
        text += interface[at:head.end()].rstrip() + " ... }"
        at = end
    return text + interface[at:]


def clean_step(raw):
    """Fixes the small slips models make, so later code can rely on the shape."""
    files = []
    for name in raw.get("files", []):
        name = str(name).strip().strip("`'\"").replace("\\", "/").removeprefix("./").lstrip("/")
        if name and not name.startswith("tests/") and not library.is_one(name) and name not in files:
            files.append(name)
    step = {**raw, "files": files, "interface": no_bodies(raw.get("interface") or ""), "must": without_thoughts([m.strip() for m in raw.get("must", []) if m.strip()])}
    if step["role"] == "write" and any(f.endswith(CODE_FILES) for f in files):       # code is always written by the coder and tested
        step["role"] = "code"
    if step["role"] == "code" and step["test"] == "none" and files and all(f.endswith(".py") for f in files):
        step["test"] = "python"
    if step["role"] == "code" and step["test"] == "none" and any(f.endswith((".js", ".html")) for f in files):
        step["test"] = "page"
    if step["role"] == "code" and step["test"] == "python" and files and all(f.endswith((".js", ".html", ".css")) for f in files):
        step["test"] = "page"
    if step["role"] == "code" and step["test"] == "page" and files and all(f.endswith(".py") for f in files):
        step["test"] = "python"
    if step["role"] != "code" or not step["must"]:
        step["test"] = "none"
    return step


def problems_with(step):
    """Why a step is not ready to run (PLAN.md section 5), or an empty list."""
    found = []
    if len(step["goal"].strip()) < 15:
        found.append("the goal is too vague")
    if not step["files"]:
        found.append("it names no files")
    if step["role"] == "code" and not step["must"]:
        found.append("nothing says how to check it")
    if step["role"] == "image" and not (step["files"] and step["files"][0].lower().endswith(".png")):
        found.append("an image step needs one .png file")
    return found


def wants_picture(request):
    return bool(re.search(r"\b(picture|photo|photograph|image|illustration|drawing|painting|banner|logo|background)s?\b", request, re.I))


def is_detailed(item, group, existing=False):
    """Small models sometimes send a stub or a summary. Those must never replace a detailed step."""
    if not 0 < item["number"] <= len(group):
        return False
    if existing:                                                 # a small change needs few words
        return len(item["interface"].strip()) >= 30 and any(len(m.strip()) >= 20 for m in item["must"])
    old, must = group[item["number"] - 1], [m for m in item["must"] if m.strip()]
    now = old["interface"] if len(old["interface"]) < 1500 else old["interface"][:1500]
    return len(item["interface"]) >= max(80, 0.7 * len(now)) and len(must) >= 2 and sum(map(len, must)) >= 25 * len(must)


THINKING_ALOUD = re.compile(r"\b(wait,|let's|let us|re-verify|re-check|hmm|actually,|corrected:|the prompt says|i need to|i will)", re.I)
BUILT_IN = set(dir(builtins)) | set("""floor ceil round min max abs random sqrt parseInt parseFloat Number String Array Set Map Date querySelector querySelectorAll
    getElementById getComputedStyle getItem setItem click focus dispatchEvent push pop slice includes join trim toFixed translate scale rotate rgb rgba url calc var""".split())


PLAY = re.compile(r"\bPlay\.Game\b|\bplay\.js\b")               # this kit draws its own start screen, score and buttons on one canvas, so the page has no elements to name
SMALL_FAULTS = ("it makes a page, but", "the interface does not say which globals", "'must' uses ")      # a version with one of these is still far better than the first, vague plan


PRETEND = re.compile(r"\b(?:mock|fake|dummy|stub)_\w+|\b(?:mock|fake|dummy|stub)[A-Z]\w*")
SECONDS = re.compile(r"(?<![\w.])1[4-9](?!\d*0{6}\b)\d{8}(?:\d{3})?\b(?!\.\d)")      # not a round number: that is a size


def faults(item, group, known="", existing=False):
    """Why a new version of a step cannot be used, in words the model can act on. No model is needed to see these."""
    number = item["number"]
    if not is_detailed(item, group, existing):
        return ["it has less detail than the old version. Write the interface in full"]
    found, interface = [], item["interface"]
    for text in item["must"]:
        if THINKING_ALOUD.search(text) or len(text) >= 450:
            found.append("a 'must' item holds thinking or many statements at once. Each item is one short statement")
            break
    if THINKING_ALOUD.search(interface):
        found.append("the interface holds thinking. Write only the result")
    for n, other in enumerate(group, 1):
        if n != number and " ".join(other["interface"].split()) == " ".join(interface.split()):
            found.append(f"its interface is the same as that of step {n}. Describe what the files of step {number} themselves contain")
    files = group[number - 1].get("files", ())
    if any(f.endswith(".html") for f in files) and not existing:
        if not re.search(r"#[A-Za-z]", interface) and not PLAY.search(f"{interface} {item['must']} {group[number - 1].get('goal', '')}"):
            found.append("it makes a page, but the interface names no elements such as #start or #board")
        if any(f.endswith(".js") for f in files) and len(group) > 1 and not re.search(r"\bglobals?\b", interface, re.I):
            found.append("the interface does not say which globals hold the state, so tests cannot reach it. Add a line such as: Globals in game.js: game is the current Game(20, 20). running is true while a game is played")
    if re.search(r"^\W*(step \d+ )?must( be true)?:", interface, re.I | re.M):
        found.append("the interface repeats the 'must' list. Put functions, globals, keys and starting values there instead")
    if not existing and (found_one := PRETEND.search(f"{interface} {' '.join(item['must'])}")):      # MEASURED: a program that sorts files only ever looked at "mock_files". All its tests would have passed
        found.append(f"{found_one[0]} is pretend data. The program must work with the real thing: its functions take the real folder, file or text as an argument, and a test makes a temporary folder with real files")
    if seconds := SECONDS.search(" ".join(item["must"])):       # MEASURED: 1711929600 was taken for a day in March. It is 1 April, and in some countries 31 March
        found.append(f"{seconds[0]} is a moment in seconds, which nobody can check and which is another day in another country. Write the date, such as 5 March 2024")
    names = {n for text in item["must"] for n in re.findall(r"\b([A-Za-z_]\w+)\(", text)} - BUILT_IN
    missing = sorted(n for n in names if not re.search(rf"\b{n}\b", f"{interface} {known}"))
    if missing:
        found.append(f"'must' uses {', '.join(missing[:6])}, but the interface does not describe it. Say what goes in and what it does")
    return found


def _same_idea(text, ideas):
    """Is this the same as an idea that was just turned down? FOUND by a real job: 40 seconds after the correction, the user was asked with the wrong idea as the default."""
    parts = lambda t: {w[:5] for w in re.findall(r"[^\W_]{4,}", t.lower())}
    mine = parts(text)
    return len(mine) >= 2 and any(len(mine & parts(idea)) >= 0.8 * len(mine) for idea in ideas)


CHOICES = re.compile(r"\b\w+%?(?:, ?\w+%?)+,? or \w+%?(?= (\w{3,}))")
OPENS_UP = re.compile(r"\b(?:custom|any|others?|additional|further|arbitrary|different)\b", re.I)


def beyond_the_choices(wishes, decision):
    """The words of the request that name all choices, if the decision lets in others, or "".
    MEASURED with a small model: "choose 10, 15 or 20 percent" against "allow custom tip percentages" was noticed once in 4 times, however it was asked."""
    if not OPENS_UP.search(decision) or re.search(r"\b(?:no|not|never|only|without|cannot|isn't|aren't|don't)\b", decision, re.I):
        return ""
    words = re.findall(r"\w+", decision.lower())
    for m in CHOICES.finditer(wishes):
        thing = m[1].lower()
        if thing not in ("and", "for", "with", "that", "how", "when", "the", "which", "from", "then", "but") and any(w.startswith(thing[:7].rstrip("s")) for w in words):
            return f"{m[0]} {m[1]}"
    return ""


MUSING = re.compile(r"\bwait\s*[:,.!]|\b(?:calculation check|let me|let's (?:see|check|recalculate)|hmm+|recalculat\w+|on second thought)\b", re.I)


def without_thoughts(must):
    """Leaves out statements that hold thinking. FOUND by a real job: "wpm is 20 (since (10/5)/(30/60) = 2/0.5 = 4, wait: ...". It said 20 and 4, and only 4 was right, so no part of such a line can be kept."""
    return [text for text in must if not MUSING.search(text)] or list(must)


def meant_for(found, n, count):
    """The problems that are about step n. FOUND by a real job: they began with "2: After clicking ...", nobody saw that this means step 2, and it kept its wrong sums."""
    heads = [int(m[1]) if (m := re.match(r"\W*(?:step )?(\d+)\s*[:.)]", p, re.I)) else 0 for p in found]
    if len(found) > 1 and heads == list(range(1, len(found) + 1)):      # it only counts its own list
        heads = [0] * len(found)
    return [p for p, head in zip(found, heads) if head == n or (not 0 < head <= count) and re.search(rf"\bstep {n}\b", p, re.I)]


def corrected(must, problems):
    """Puts a corrected value into the statements themselves. FOUND: "returns '$25.00'" stayed there, with the correction to 28.75 below it, and everybody who came later stumbled over the two."""
    number, must = r"\d+(?:\.\d+)?", list(must)
    for problem in problems:
        pair = re.search(rf"({number})['\"]?,? (?:and )?not ['\"]?\$?({number})(?![\d.]*\d)", problem)
        right, wrong = (pair[1], pair[2]) if pair else ("", "")
        if not pair and (pair := re.search(r"(['\"])([^'\"]+)\1[^'\"]*?\bshould (?:be|show|return|say|give|read)\s+(['\"])([^'\"]+)\3", problem)):
            wrong, right = pair[2], pair[4]
        if not wrong or wrong == right:
            continue
        place = re.compile(rf"(?<![\w.]){re.escape(wrong)}(?![\w]|\.\d)")
        said = place.search(problem)
        setting = set(re.findall(number, re.sub(r"^\W*(?:step )?\d+\s*[:.)]", "", problem[:said.start()], flags=re.I))) if said else set()
        for i, text in enumerate(must):
            spots = list(place.finditer(text))
            if setting and len(spots) == 1 and setting <= set(re.findall(number, text[:spots[0].start()])):      # the same case, with the same numbers, and no doubt which value is meant
                must[i] = text[:spots[0].start()] + right + text[spots[0].end():]
    return must


class Planner:
    """Uses engine.ask_json() to talk to models, so it can be tested with the fake model."""

    def __init__(self, engine):
        self.engine, self.store = engine, engine.store

    # ------------------------------------------------------------ understanding
    def understand(self, job):
        """Returns the questions that are worth asking (maybe none)."""
        round_number = job.get("round", 0) + 1
        said = [f"REQUEST\n{job['request']}"]
        if job.get("existing"):
            said.append(self.project(job, 20_000))
        elif job.get("existing_files"):
            said.append(f"THE FOLDER ALREADY CONTAINS\n{job['existing_files']}")
        if not job.get("existing") and library.for_request(job["request"]):
            said.append(library.for_request(job["request"]))
        for qa in job.get("answers", []):
            said.append(f"You asked: {qa['question']}\nThe user said: {qa['answer']}")
        if round_number > 1:
            said.append("Update the brief with these answers. Only ask something new if an answer made it necessary.")
        found = self.engine.ask_json("understand", self.engine.cast.planner, "\n\n".join(said), UNDERSTAND_CHANGE if job.get("existing") else UNDERSTAND, job, thinking=True)
        faults_said = [f for f in found.get("faults", []) if f["steps"].strip() and f["right"].strip()]
        if faults_said:                                          # everybody who plans, tests, writes or checks sees the brief
            found["brief"] += "\n\nWHAT GOES WRONG NOW (after the change, exactly these steps must go right)\n" + "\n".join(f"- Do: {f['steps']}\n  Now: {f['now']}\n  Right: {f['right']}" for f in faults_said)
        if not job.get("existing") and recipes.for_request(job["request"]):
            found["brief"] += "\n\n" + recipes.for_request(job["request"])
        assumptions = [a for a in job.get("assumptions", []) if a.get("source") != "planner"]
        own = self._as_asked(job, [a for a in found["assumptions"] if a.strip()], found)
        assumptions += [{"text": a, "source": "planner"} for a in own]
        self.store.update_job(job["id"], title=found["title"][:60] or job["title"], brief=found["brief"], round=round_number, faults=bool(faults_said))
        asked = {qa["question"].lower() for qa in job.get("answers", [])}
        questions = [q for q in found["questions"] if q["question"].strip() and q["question"].lower() not in asked and not _same_idea(q["default"], found.get("wrong", []))]
        keep = []
        if round_number <= config.MAX_QUESTION_ROUNDS:
            for question in questions:
                verdict = self.engine.ask_json(
                    "filter_question", self.engine.cast.helper,
                    f"REQUEST\n{job['request']}\n\nALREADY DECIDED\n" + "\n".join(f"- {a['text']}" for a in assumptions) +
                    f"\n\nQUESTION\n{question['question']}\nPossible default: {question['default']}\nWhy it matters: {question['why']}",
                    FILTER, job)
                if verdict["ask"]:
                    keep.append({**question, "default": question["default"] or verdict["default"]})
                else:
                    assumptions.append({"text": verdict["default"] or question["default"], "source": "helper",
                                        "question": question["question"]})
                self.store.event(job["id"], "question_filtered", {"question": question["question"], "asked": verdict["ask"],
                                                                  "reason": verdict["reason"], "default": verdict["default"]})
        else:
            assumptions += [{"text": q["default"], "source": "limit", "question": q["question"]} for q in questions]
        late = [a for a in assumptions if a.get("source") in ("helper", "limit") and a not in (job.get("assumptions") or [])]
        if late:                                                 # FOUND by a real job: "choose 10, 15 or 20 percent", and the answer to a question that nobody was asked was "allow custom percentages"
            for a, text in zip(late, self._as_asked(job, [a["text"] for a in late], found)):
                a["text"] = text
            self.store.update_job(job["id"], brief=found["brief"])
        self.store.update_job(job["id"], assumptions=assumptions)
        return keep

    def _as_asked(self, job, own, found):
        """FOUND by a real job: the planner decided against the main word of the request, with a wrong reason, and nobody noticed. So what the user asked for wins."""
        if not own:
            return own
        wishes = "\n".join([job["request"], *(f"Asked: {qa['question']} The user said: {qa['answer']}" for qa in job.get("answers", []))])
        said = self.engine.ask_json("assumptions", self.engine.cast.planner, f"REQUEST\n{wishes}\n\nDECISIONS\n" + "\n".join(f"{n}. {a}" for n, a in enumerate(own, 1)),
                                    obj(against={"type": "array", "maxItems": 3, "items": obj(number={"type": "integer"}, asked=TEXT)}), job)["against"]
        plain = lambda text: " ".join(re.findall(r"\w+", text.lower()))
        real = {a["number"]: a for a in said if 0 < a["number"] <= len(own) and plain(a["asked"]) and plain(a["asked"]) in plain(wishes)}      # it has to show the words
        real |= {n: {"asked": words} for n, a in enumerate(own, 1) if n not in real and (words := beyond_the_choices(wishes, a))}
        if real:
            found["brief"] += "\n\nAS THE USER ASKED (this counts more than anything above)\n" + "\n".join(f"- “{a['asked']}” is done as the user said it. This idea is wrong, do not follow it: {own[n - 1]}" for n, a in real.items())
            found["wrong"] = found.get("wrong", []) + [own[n - 1] for n in real]
            self.store.event(job["id"], "note", {"text": "A decision went against what you asked for, so it was changed: " + "; ".join(f"“{a['asked']}” instead of: {own[n - 1]}" for n, a in real.items())})
        return [f"As you asked: {real[n]['asked']}" if n in real else a for n, a in enumerate(own, 1)]      # MEASURED: asked what to do instead, a small model wrote the wrong decision down once more

    # ------------------------------------------------------------ planning
    def project(self, job, room):
        """An existing project: its map, what it says about itself, its latest changes and the code that matters most."""
        space = self.engine.space
        found = survey.survey(space)
        paths = [p for p in job.get("reading") or [] if (space.root / p).exists()] or [p for p in survey.rank(space, found, job["request"]) if not survey.is_test(p)][:6]
        lines = ["THE PROJECT AS IT IS NOW (names and line numbers come from the real files)\n" + survey.map_text(found, 4200 if room > 12_000 else 2600, paths)]
        if room > 15_000:
            lines += [survey.own_rules(space)]
            log = notes.recent(space)
            lines += [f"ITS LATEST CHANGES (from {notes.LOG})\n{log}"] if log else []
        lines += [job["facts"]] if job.get("facts") else []
        lines = [line for line in lines if line]
        wanted = f"{job['request']} {job.get('brief', '')}"
        return "\n\n".join([*lines, survey.code_view(self.engine.space, paths, max(3000, room - sum(map(len, lines))), wanted)])

    def choose_files(self, job):
        """What to read before planning. In a small project that is everything."""
        space = self.engine.space
        found = survey.survey(space)
        ranked = [p for p in survey.rank(space, found, job["request"]) if not survey.is_test(p)]
        size = {f["path"]: f["chars"] for f in found["files"]}
        if sum(size[p] for p in ranked) <= 13_000 or len(ranked) <= 2:
            return ranked
        reply = self.engine.ask_json("choose_files", self.engine.cast.planner, f"REQUEST\n{job['request']}\n\n{survey.own_rules(space)}\n\nMAP\n{survey.map_text(found, 9000, ranked[:12])}",
                                     obj(files={"type": "array", "items": TEXT, "maxItems": 8}, search={"type": "array", "items": TEXT, "maxItems": 4}), job, thinking=True, max_tokens=900)
        chosen = [p for p in reply["files"] if p in size]
        for text in reply["search"]:                             # the map does not show everything, such as words on the screen
            if len(text.strip()) > 2:
                holders = [line.split(":")[0] for line in space.search(text.strip()).splitlines() if ":" in line]
                chosen += [p for p in dict.fromkeys(holders) if p in size and not survey.is_test(p)][:2]
        shared = [p for p in ranked[:6] if any(p in f["uses"] for f in found["files"] if f["path"] in chosen)]      # what the chosen files get it from
        return list(dict.fromkeys(shared + chosen + ranked[:2]))[:9]

    def describe(self, job, room=9000):
        lines = [f"REQUEST\n{job['request']}", f"BRIEF\n{job.get('brief', '')}"]
        if job.get("assumptions"):
            lines.append("DECIDED\n" + "\n".join(f"- {a['text']}" for a in job["assumptions"]))
        if job.get("instructions"):
            lines.append("THE USER ALSO SAID\n" + "\n".join(f"- {i}" for i in job["instructions"]))
        if job.get("existing"):
            lines.append(self.project(job, room))
        elif job.get("existing_files"):
            lines.append(f"THE FOLDER ALREADY CONTAINS\n{job['existing_files']}")
        if not job.get("existing") and library.for_request(job["request"]):
            lines.append(library.for_request(job["request"]))
        return "\n\n".join(lines)

    def make_plan(self, job, feedback=""):
        for step in self.store.steps(job["id"]):
            self.store.delete_step(step["id"])
        said = self.describe(job, 20_000) + (f"\n\nYOUR LAST PLAN WAS REJECTED\n{feedback}" if feedback else "")
        steps, reminded = [], False
        for _ in range(3):
            reply = self.engine.ask_json("plan", self.engine.cast.planner, said, obj(steps=step_list(1, 12)), job, thinking=True,
                                         abilities=self.engine.abilities(job), max_tokens=4500)
            steps = [clean_step(s) for s in reply["steps"]]
            problems = [f"Step {i} ({s['title']}): {p}" for i, s in enumerate(steps, 1) for p in problems_with(s)]
            if wants_picture(job["request"]) and not reminded and not any(s["role"] == "image" for s in steps):
                reminded = True
                problems.append("The user asks for a picture, but no step makes one. If it should be drawn, add an image step before the page and use its file in the page. "
                                "If the picture comes from somewhere else, send the plan again as it is")
            if not problems:
                break
            said += "\n\nFIX THESE PROBLEMS IN YOUR PLAN\n" + "\n".join(f"- {p}" for p in problems)
        self.add_steps(job, steps)
        self.split_big_steps(job)
        self.engine.mark_untestable(job)
        self.refine(job)
        job = self.store.job(job["id"])
        leaves = scheduler.leaves(self.store.steps(job["id"]))
        self.store.update_job(job["id"], simple=bool(job.get("existing") and not job.get("faults") and job["persistence"] != "relentless" and len(leaves) == 1 and len(leaves[0]["files"]) <= 2))

    def refine(self, job):
        """Makes the names and checks exact, so that tests and code cannot disagree about them."""
        steps = [s for s in scheduler.leaves(self.store.steps(job["id"])) if s["role"] == "code" and s["test"] != "none"]
        for start in range(0, len(steps), 5):                    # a few at a time, so the reply stays short
            group = steps[start:start + 5]
            earlier = "\n".join(f"- {self.store.step(s['id'])['interface']}" for s in steps[:start])
            about = f"{self.describe(job, 11_000)}\n\n" + (f"INTERFACES OF EARLIER STEPS (fixed)\n{earlier}\n\n" if earlier else "")
            if not job.get("existing") or any(faults({**s, "number": n}, group, f"{about} {s['interface']}", True) for n, s in enumerate(group, 1)):      # real code is exact already
                self._make_exact(job, group, about)         # measured: more complete without thinking, and three times faster
            if job["persistence"] == "quick":
                continue
            group = [self.store.step(s["id"]) for s in group]
            text = "\n\n".join(step_text(s, n) for n, s in enumerate(group, 1))
            reply = self.engine.ask_json("check_plan", self.engine.cast.planner, f"{about}THE PLAN\n{text}", obj(problems=TEXTS, steps=rewritten(len(group))), job, mend=True,
                                         thinking=True, max_tokens=5000, budget=2000 if job.get("existing") and len(group) < 3 else None)      # a small change has less to check
            found = [p.strip() for p in reply["problems"] if p.strip()][:6]
            self.store.event(job["id"], "plan_checked", {"problems": found})
            if found:
                known = " ".join([about] + [s["interface"] for s in group] + [s["interface"] for s in reply["steps"]])
                good = {s["number"]: s for s in reply["steps"] if not faults(s, group, known, job.get("existing", False))}
                self._use(group, good.values())
                for n, step in enumerate(group, 1):              # a new version that lost details is not used: keep the old one and add what was found
                    about_it = meant_for(found, n, len(group)) or ([] if good else found)
                    if n not in good and about_it:
                        self.store.update_step(step["id"], must=corrected(step["must"], about_it), interface=step["interface"] + "\nCORRECTIONS (these win over anything above and over 'must be true'):\n"
                                               + "\n".join(f"- {p}" for p in about_it))

    def _make_exact(self, job, group, about):
        """Asks again, with the reasons, for steps that cannot be used. A good step is kept, whatever happens to the others."""
        done, why, best = set(), "", {}
        for _ in range(4):
            now = [self.store.step(s["id"]) for s in group]
            text = f"{about}THE PLAN\n" + "\n\n".join(step_text(s, n) for n, s in enumerate(now, 1))
            try:
                steps = self.engine.ask_json("refine", self.engine.cast.coder, text + why, obj(steps=rewritten(len(group))), job, max_tokens=5000)["steps"]
            except NoUse as error:                               # the plan can be used as it is. FOUND: it was thrown away and made again, for an hour
                self.store.event(job["id"], "note", {"text": f"The plan could not be made more exact, so it is used as it is. {error}"})
                return
            known = " ".join([about] + [s["interface"] for s in now] + [s["interface"] for s in steps])
            reasons = []
            for item in sorted(steps, key=lambda s: s["number"]):
                if item["number"] in done:
                    continue
                wrong = faults(item, now, known, job.get("existing", False))
                if wrong:
                    reasons.append(f"- Step {item['number']}: {'; '.join(wrong)}.")
                    if len(wrong) == 1 and wrong[0].startswith(SMALL_FAULTS):
                        best.setdefault(item["number"], item)       # the first one: later versions tend to get worse
                    continue
                self._use(group, [item])
                now = [self.store.step(s["id"]) for s in group]
                done.add(item["number"])
            if len(done) == len(group) or not steps:
                return
            reasons += [f"- Step {n} was left out." for n in range(1, len(group) + 1) if n not in done and n not in {s["number"] for s in steps}]
            self.store.event(job["id"], "note", {"text": "The plan was not exact enough and is written again:\n" + "\n".join(reasons)})
            why = "\n\nYOUR LAST VERSION COULD NOT BE USED\n" + "\n".join(reasons)
            if done:
                why += f"\n\nFinished and fixed: step {', '.join(map(str, sorted(done)))}. Do not send those again."
            why += f"\nWrite only step {', '.join(str(n) for n in range(1, len(group) + 1) if n not in done)} now, complete, and fitting the finished steps."
        self._use(group, [item for number, item in best.items() if number not in done])

    def _use(self, group, items):
        for item in items:
            must = [m.strip() for text in item["must"] for m in re.split(r"\n\s*[-*]\s+", text) if m.strip()]      # sometimes a whole list comes as one item
            if 0 < item["number"] <= len(group) and item["interface"].strip() and must:
                self.store.update_step(group[item["number"] - 1]["id"], interface=item["interface"].strip(), must=without_thoughts(must))

    def add_steps(self, job, raw_steps, parent=None, extra_depends=(), after=None):
        """Saves steps, turning "depends on number 2" into real ids."""
        ids, position = [], after
        for index, raw in enumerate(raw_steps, 1):
            depends = [ids[n - 1] for n in raw["depends"] if 0 < n < index]
            if position is not None:
                position += 0.001
            ids.append(self.store.add_step(
                job["id"], raw["title"][:80], raw["goal"], parent=parent, position=position, state="draft",
                files=raw["files"], depends=list(dict.fromkeys(depends + ([] if depends else list(extra_depends)))),
                role=raw["role"], test=raw["test"], must=raw["must"], interface=raw["interface"], big=raw.get("big", False)))
        return ids

    def split_big_steps(self, job):
        """Splits until every step is ready to run. The plan is reviewed again whenever it has grown a lot."""
        next_review = config.REVIEW_STEPS
        reviewed_depth = False
        while True:
            steps = self.store.steps(job["id"])
            if len(steps) >= config.MAX_STEPS:
                self.store.event(job["id"], "warning", {"text": f"The plan reached the limit of {config.MAX_STEPS} steps."})
                return
            if len(steps) > next_review or (self.depth(steps) > config.REVIEW_DEPTH and not reviewed_depth):
                reviewed_depth = reviewed_depth or self.depth(steps) > config.REVIEW_DEPTH
                while len(steps) > next_review:
                    next_review *= 2
                if self.review(job):
                    return
                continue
            step = next((s for s in scheduler.leaves(steps) if s.get("big") and s["role"] == "code"), None)
            if step is None:
                return
            if whole_page(step, scheduler.leaves(steps)) or not self.split(job, step):
                self.store.update_step(step["id"], big=False)

    def split(self, job, step, raw_steps=None):
        """Replaces a step with smaller ones underneath it. Returns False if the split makes no sense."""
        if raw_steps is None:
            reply = self.engine.ask_json(
                "split", self.engine.cast.coder, f"{self.describe(job)}\n\nTHE BIG STEP\n{step_text(step)}",
                obj(steps=step_list(2, 4)), job, step=step, thinking=True)
            raw_steps = reply["steps"]
        parts = [clean_step(s) for s in raw_steps]
        elsewhere = {f for s in scheduler.leaves(self.store.steps(job["id"])) if s["id"] != step["id"] for f in s["files"]} - set(step["files"])
        if len(parts) < 2 or any(problems_with(p) for p in parts) or any(same_step(p, step) for p in parts) or any(elsewhere & set(p["files"]) for p in parts):
            self.store.event(job["id"], "note", {"text": f"Kept “{step['title']}” whole: the split did not make it simpler."}, step["id"])
            return False
        self.add_steps(job, parts, parent=step["id"], after=step["position"])
        self.store.event(job["id"], "split", {"title": step["title"], "into": [p["title"] for p in parts]}, step["id"])
        return True

    @staticmethod
    def depth(steps):
        parents = {s["id"]: s["parent"] for s in steps}

        def level(step_id):
            return 1 + (level(parents[step_id]) if parents.get(step_id) in parents else 0)
        return max((level(s) for s in parents), default=0)

    def review(self, job):
        """Returns True if the whole plan was thrown away and made again."""
        steps = self.store.steps(job["id"])
        verdict = self.engine.ask_json("review_plan", self.engine.cast.coder, f"{self.describe(job)}\n\nPLAN\n{plan_text(steps)}", REVIEW, job,
                                       thinking=True)
        self.store.event(job["id"], "plan_review", {"verdict": verdict["verdict"], "reasons": verdict["reasons"], "steps": len(steps)})
        if verdict["verdict"] == "simplify":
            for number in verdict["remove"]:
                if 0 < number <= len(steps) and len(self.store.steps(job["id"])) > 1:
                    self.store.delete_step(steps[number - 1]["id"])
        if verdict["verdict"] == "redo" and not job.get("redone"):
            self.store.update_job(job["id"], redone=True)
            self.make_plan({**job, "redone": True}, "\n".join(verdict["reasons"]) + "\nMake a smaller plan.")
            return True
        return False
