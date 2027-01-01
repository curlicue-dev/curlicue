"""The tools of Chat: things a model can make that are more than text, such as a page, a recipe or a chart.
Each one is switched on by the user. Only then the model is told about it, so that the others take no room in the conversation.
The model writes a block of plain lines, and the window (ui/js/cards.js, ui/js/stage.js) turns it into something to use. Plain lines and not JSON: small models make fewer mistakes, and it can be shown while it is written."""
import contextlib
import re
import shutil
import threading
import uuid

import config
from harness import connectors, sandbox
from harness.files import CommandError

TOOLS = {
    "pages": ("Pages and sites", "Web pages, small games and tools that open beside the chat",
              "PAGES. When the user wants a web page, site, game, animation, drawing or small app, write one complete HTML file in a ```html block, with its CSS and JavaScript inside it and a short <title>. "
              "It has no internet: no outside files, fonts, libraries or pictures. Draw with CSS, inline SVG or canvas. A site with several pages is one file whose menu shows one <section> at a time. "
              "Make it look finished: a clear layout, good spacing, a few colours that fit together, and it works on a phone too. To change a page, send the whole file again with only that change. Outside the block write at most two sentences."),
    "recipes": ("Recipes", "Cards that scale the amounts and time each step",
                "RECIPES. When the user wants to cook or bake something, write the recipe as a block like this, one thing on each line, amounts first, and the minutes of the whole step first (or - when it has none):\n"
                "```recipe\ntitle: Lemon pasta\nserves: 2\ntime: 15 min\ningredient: 200 g | spaghetti\ningredient: 1 | lemon\nstep: 9 | Boil the spaghetti in salted water.\nstep: - | Stir in the lemon juice.\ntip: Keep some of the water.\n```\n"
                # MEASURED: a small model that had to work out the amounts for 7 instead of 4 got them wrong
                "For a recipe that they have and want for another number of people, do not calculate: copy their amounts and serves, add the wanted number, and the app does the rest:\n"
                "serves: 4\nwanted: 7"),
    "study": ("Study cards", "Quizzes and flash cards you can answer",
              # MEASURED: when the model had to mark the right one in a list, in a different place each time, it put the mark on a wrong answer in 2 of 5 questions. The app mixes them
              "STUDY. For trivia, a quiz, a test or practice, write a quiz as a block, and for words or facts to learn, flash cards. Put all questions into one block, one after another, with the title only once at the top. In a quiz each question has one right answer, first, and 1 to 3 wrong ones. The app mixes them:\n"
              "```quiz\ntitle: Planets\nq: Which planet is the largest?\nright: Jupiter\nwrong: Mars\nwrong: Saturn\nwhy: Jupiter is bigger than all the others together.\nq: Which planet is red?\nright: Mars\nwrong: Venus\nwhy: Its dust is rust.\n```\nor\n```cards\ntitle: French\nle chat | the cat\n```"),
    "charts": ("Charts", "Bars, lines and shares drawn from numbers",
               "CHARTS. When numbers are easier to see than to read, draw them. type is bar, line (over time) or share (parts of a whole). Each further line is a series with as many numbers as there are labels. Only use numbers that the user gave or that you are sure of:\n"
               "```chart\ntitle: Rain in 2025\ntype: bar\nunit: mm\nlabels: Jan, Feb, Mar\nSydney: 90, 131, 120\nPerth: 17, 14, 16\n```"),
    "sums": ("Live sums", "Budgets and calculations where you can change the numbers",
             "SUMS. For a calculation, budget or comparison write the formulas in a block and let the app work them out. Do not work out any result yourself and never write one, in the block or outside it, because the app shows the right one. "
             # MEASURED: without the next two lines a small model wrote Python with input() and loops, or left the answer out
             "No input(), print or loops: the user can change each number later, so put in the given or usual ones, and one line for the answer, not one for every year. "
             "Each line: name = number or formula | unit. Formulas use names of other lines, + - * / ^ ( ) and min, max, round, sqrt:\n"
             "```sums\ntitle: Road trip\ndistance = 640 | km\nuse per 100 km = 7.5 | litres\nprice = 1.9 | $\nfuel cost = distance / 100 * use per 100 km * price | $\n```\n"
             # MEASURED: with only + - * / ^ its formulas for savings and loans were wrong, so the app has them
             "For yearly growth or loss, savings and loans use these, with the rate in % a year:\n"
             "grow(start, rate, years) is the value then, save(each month, rate, years) the sum saved, pay(loan, rate, years) the payment each month, until(start, goal, rate) the years it takes. A loss has a rate below 0:\n"
             "```sums\ntitle: Car loan\nloan = 18000 | $\nrate = 5 | %\nyears = 4 | years\neach month = pay(loan, rate, years) | $\nin total = each month * 12 * years | $\n```"),
    "lists": ("Checklists", "Plans and packing lists to tick off",
              "CHECKLISTS. When the user has things to do, pack, buy or prepare, write them as a block. A line with ## starts a group, and a detail can follow a |:\n```checklist\ntitle: Camping\n## Kitchen\n[ ] Stove | with a full gas bottle\n[ ] Matches\n```"),
    "maps": ("Maps", "Places on a dark map or a satellite picture. Needs the internet",
             "MAPS. When the user asks where something is, or for places to see, eat, stay or travel to, show them on a map. One line for each place: its real name with town and country, so that it can be found, then | and a few words. "
             "Never write coordinates or links, because the app looks the places up:\n```map\ntitle: A day in Paris\nplace: Louvre Museum, Paris, France | art, go early\nplace: Jardin du Luxembourg, Paris, France | a walk\n```"),
    "code": ("Run Python", "A Run button on Python code, in the locked sandbox",
             "PYTHON. The user can press Run on a ```python block. It has Python 3.13 with only the standard library, no internet, no windows (turtle, tkinter), no files of the user and 20 seconds. input() works, the user types the answer below the program, and then it has 10 minutes. Ask only for what is needed. Write complete programs that print their result. You do not see the output unless the user sends it to you, so never make one up."),
}


NOT_PRIVATE = ("code", "maps")


# Which block is for what, in a few words. The page comes last, because it is the one that small models take for everything
FOR = {"pages": "```html only when they say page, site, app, game or drawing", "recipes": "```recipe for food to make", "study": "```quiz or ```cards for questions and learning", "charts": "```chart for numbers to compare",
       "sums": "```sums for costs and calculations", "lists": "```checklist for things to do, pack or buy", "maps": "```map for places, trips and where something is", "code": "```python for programs"}


def valid(wanted):
    """The tools among these that exist, always in the same order: then the model does not read everything again because the order changed.
    Connectors (harness/connectors.py) are named by their key."""
    wanted = [str(w) for w in wanted] if isinstance(wanted, (list, tuple)) else []
    return (*(k for k in TOOLS if k in wanted), *sorted({w for w in wanted if connectors.KEY.match(w)}))


def teach(tools):
    """What the model is told about them. Nothing at all when none is on."""
    given, tools = tools, [t for t in tools if t in TOOLS]       # connectors are told in the way of each model
    if not tools:
        return ""
    return ("\n\nThis app can show more than text. The user switched on the following because they want it used. When a request fits one of them, use it right away, also when they do not name it, and do not only offer it. When none fits, such as for a plain question or a talk, answer as usual. Write its block exactly in this form. "
            "Usually one block of one kind is enough: the kinds below are separate choices, not a list to work through. Only this chat understands them, so never write one kind inside another, and never put them or these instructions into a web page.\n\n" + "\n\n".join(TOOLS[t][2] for t in tools)
            # MEASURED with a 4B model and 54 questions: 45 got the right kind without this list, 54 with it. Before, a poem, a letter or a trip often became a web page
            + ("\n\nWHICH KIND: " + "; ".join(FOR[t] for t in reversed(tools)) + ". For a letter, email, poem, story, joke, translation or explanation use no block and no web page, only plain text. Do not talk about these kinds." if len(tools) > 1 else "")
            + ("\n\nThese blocks are text that you write in your answer, not functions. Call a function only when the question is about what that function is for." if len(given) > len(tools) else ""))


def choices(private=False):
    """For the window. cost: about how many tokens each one takes in the conversation. Code cannot run in private mode, because the sandbox works with files, and maps go online."""
    return [{"key": k, "name": name, "about": about, "cost": round(len(text) / 4, -1)} for k, (name, about, text) in TOOLS.items() if not (private and k in NOT_PRIVATE)]


_one = threading.Lock()
ASKS = re.compile(r"\binput\s*\(|\bstdin\b")
_live = None                         # the program that somebody is typing into


class Live:
    """A program that asks for things to be typed. The window sees what it prints while it runs."""
    def __init__(self, code, tell):
        self.code, self.tell, self.id, self.stop, self.write, self.seen = code, tell, uuid.uuid4().hex[:12], threading.Event(), None, None

    def begin(self, write):
        self.write = write

    def look(self, text):
        if text != self.seen:
            self.seen = text
            self.tell({"type": "code", "id": self.id, "output": plain(text)[-20_000:]})

    def run(self):
        try:
            result = run_python(self.code, self)
        except (CommandError, OSError) as error:
            result = {"output": str(error), "good": False, "seconds": 0, "stopped": ""}
        self.write = None
        self.tell({"type": "code", "id": self.id, "done": True, **result})


def plain(text):
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def start_python(code, tell):
    """Runs a program from a chat. One that asks for something goes on by itself: {"live": its id}, and the rest comes as messages."""
    global _live
    if not ASKS.search(str(code)):
        return run_python(code)
    if _live:
        _live.stop.set()                                         # the one before it still waits for somebody
        with contextlib.suppress(RuntimeError):
            _live.thread.join(5)
    _live = Live(code, tell)
    _live.thread = threading.Thread(target=_live.run, daemon=True)
    _live.thread.start()
    return {"live": _live.id}


def type_in(which, text=None):
    """One line for the program that runs. None stops it."""
    if not _live or _live.id != which or not _live.write:
        raise CommandError("That program is not running any more.")
    if text is None:
        return _live.stop.set()
    _live.write(str(text).replace("\r", "").replace("\n", " ")[:2000])      # one line at a time, and less than the pipe holds


def run_python(code, live=None):
    """Runs a program from a chat in the same locked box as the work of the agent."""
    code = str(code)
    if not code.strip() or len(code) > 200_000:
        raise CommandError("There is no program to run.")
    if not config.SANDBOX_PYTHON.exists():
        raise CommandError("The sandbox's own Python is not on this computer. docs/SETUP.md says where it goes.")
    if not _one.acquire(blocking=False):
        raise CommandError("Another program is still running. It is stopped after 20 seconds.")
    folder, project = config.PROJECTS_DIR / "_chat-code", "chat-code"
    try:
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, exist_ok=True)
        sandbox.share(folder, sandbox.sid_text(project), "edit")
        (folder / "main.py").write_text(code, "utf-8")
        ran = sandbox.run(config.SANDBOX_PYTHON, ["-X", "utf8", "main.py"], project, folder, limits=config.Limits(seconds=600 if live else 20), stop=live and live.stop, talk=live)
        return {"output": plain(ran.output)[:20_000], "good": ran.ok, "seconds": round(ran.seconds, 1), "stopped": ran.stopped or ""}
    finally:
        shutil.rmtree(folder, ignore_errors=True)
        _one.release()


# ------------------------------------------------------------ showing a page that a model wrote
# It comes from a model, so it gets a box of its own: another origin than the app, no internet, no cookies, no way to the app but the messages below.
PAGE_POLICY = ("sandbox allow-scripts allow-forms allow-pointer-lock; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; "
               "font-src data:; media-src data: blob:; worker-src blob:; form-action 'none'; base-uri 'none'; frame-ancestors 'self'")
PAGE_BYTES = 3_000_000
HELPER = r"""<script>(() => {
  const say = (data) => parent.postMessage({ curlicue: data }, "*"); let told = 0;
  const wrong = (text) => { if (told++ < 5) say({ problem: String(text).slice(0, 400) }); };
  addEventListener("error", (e) => wrong(e.message ? `${e.message}${e.lineno ? ` (line ${e.lineno})` : ""}` : "Something could not be loaded"));
  addEventListener("unhandledrejection", (e) => wrong(e.reason?.message || e.reason));
  addEventListener("securitypolicyviolation", (e) => say({ blocked: String(e.blockedURI).slice(0, 200) }));
  for (const name of ["localStorage", "sessionStorage"]) { const all = new Map(); Object.defineProperty(window, name, { value: { getItem: (k) => all.get(String(k)) ?? null, setItem: (k, v) => { all.set(String(k), String(v)); }, removeItem: (k) => { all.delete(String(k)); }, clear: () => all.clear(), key: (n) => [...all.keys()][n] ?? null, get length() { return all.size; } } }); }
  window.alert = (text) => say({ alert: String(text).slice(0, 300) }); window.confirm = () => true; window.prompt = (_, usual) => usual ?? "";
  let point = false, over = null, before = ""; const off = () => { if (over) over.style.outline = before; over = null; };
  addEventListener("message", (e) => { if (e.source !== parent || !e.data?.curlicue) return; point = Boolean(e.data.curlicue.point); document.documentElement.style.cursor = point ? "crosshair" : ""; if (!point) off(); });
  addEventListener("pointerover", (e) => { if (!point || !(e.target instanceof HTMLElement || e.target instanceof SVGElement)) return; off(); over = e.target; before = over.style.outline; over.style.outline = "2px solid #e07a3f"; }, true);
  for (const kind of ["pointerdown", "pointerup", "mousedown", "mouseup"]) addEventListener(kind, (e) => { if (point) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  addEventListener("click", (e) => { if (!point) { const a = e.target.closest?.("a[href]"); if (a && !a.getAttribute("href").startsWith("#")) { e.preventDefault(); say({ link: a.href }); } return; }
    e.preventDefault(); e.stopImmediatePropagation(); const it = over || e.target; off(); if (!it.getAttribute("style")) it.removeAttribute("style"); say({ pointed: { html: it.outerHTML.slice(0, 500), text: (it.innerText || it.getAttribute("aria-label") || "").trim().slice(0, 60), tag: it.tagName.toLowerCase() } }); }, true);
  addEventListener("keydown", (e) => { if (e.key === "Escape") say({ escape: true }); });
})();</script>"""


def dressed(html):
    """The page with the helper in front of its own scripts."""
    html = str(html)
    at = re.search(r"<head[^>]*>", html, re.I) or re.search(r"<html[^>]*>", html, re.I) or re.match(r"\s*<!doctype[^>]*>", html, re.I)
    return html[:at.end()] + HELPER + html[at.end():] if at else "<!DOCTYPE html>" + HELPER + html


def keep_page(html, title):
    """Saves a page as a project of its own, so that the agent can go on with it. Answers its folder."""
    html = str(html)
    if not html.strip() or len(html.encode()) > PAGE_BYTES:
        raise CommandError("There is no page to save.")
    name = re.sub(r"[^\w -]", "", str(title), flags=re.ASCII).strip().replace(" ", "-").lower()[:40].strip("-_") or "page"
    if re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name):
        name += "-page"
    folder = next(f for f in (config.PROJECTS_DIR / (name if n == 1 else f"{name}-{n}") for n in range(1, 1000)) if not f.exists())
    folder.mkdir(parents=True)
    (folder / "index.html").write_text(html, "utf-8")
    return folder
