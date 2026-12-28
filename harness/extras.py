"""The tools of Chat: things a model can make that are more than text, such as a page, a recipe or a chart.
Each one is switched on by the user. Only then the model is told about it, so that the others take no room in the conversation.
The model writes a block of plain lines, and the window (ui/js/cards.js, ui/js/stage.js) turns it into something to use. Plain lines and not JSON: small models make fewer mistakes, and it can be shown while it is written."""
import re
import shutil
import threading

import config
from harness import connectors, sandbox
from harness.files import CommandError

TOOLS = {
    "pages": ("Pages and sites", "Web pages, small games and tools that open beside the chat",
              "PAGES. When the user wants a web page, site, game, animation, drawing or small app, write one complete HTML file in a ```html block, with its CSS and JavaScript inside it and a short <title>. "
              "It has no internet: no outside files, fonts, libraries or pictures. Draw with CSS, inline SVG or canvas. A site with several pages is one file whose menu shows one <section> at a time. "
              "Make it look finished: a clear layout, good spacing, a few colours that fit together, and it works on a phone too. To change a page, send the whole file again with only that change. Outside the block write at most two sentences."),
    "recipes": ("Recipes", "Cards that scale the amounts and time each step",
                "RECIPES. When the user wants to cook or bake something, write the recipe as a block like this, one thing on each line, amounts first, and the minutes of a step first (or - when it has none):\n"
                "```recipe\ntitle: Lemon pasta\nserves: 2\ntime: 15 min\ningredient: 200 g | spaghetti\ningredient: 1 | lemon\nstep: 9 | Boil the spaghetti in salted water.\nstep: - | Stir in the lemon juice.\ntip: Keep some of the water.\n```"),
    "study": ("Study cards", "Quizzes and flash cards you can answer",
              # MEASURED: when the model had to mark the right one in a list, in a different place each time, it put the mark on a wrong answer in 2 of 5 questions. The app mixes them
              "STUDY. For trivia, a quiz, a test or practice, write a quiz as a block, and for words or facts to learn, flash cards. In a quiz each question has one right answer, first, and 1 to 3 wrong ones. The app mixes them:\n"
              "```quiz\ntitle: Planets\nq: Which planet is the largest?\nright: Jupiter\nwrong: Mars\nwrong: Saturn\nwhy: Jupiter is bigger than all the others together.\n```\nor\n```cards\ntitle: French\nle chat | the cat\n```"),
    "charts": ("Charts", "Bars, lines and shares drawn from numbers",
               "CHARTS. When numbers are easier to see than to read, draw them. type is bar, line (over time) or share (parts of a whole). Each further line is a series with as many numbers as there are labels. Only use numbers that the user gave or that you are sure of:\n"
               "```chart\ntitle: Rain in 2025\ntype: bar\nunit: mm\nlabels: Jan, Feb, Mar\nSydney: 90, 131, 120\nPerth: 17, 14, 16\n```"),
    "sums": ("Live sums", "Budgets and calculations where you can change the numbers",
             "SUMS. For a calculation, budget or comparison write the formulas in a block and let the app work them out. Do not work out any result yourself and never write one outside the block, because the app shows the right one. "
             "One line each: name = number or formula | unit. Formulas use names from other lines, + - * / ^ ( ) and min, max, round, sqrt:\n"
             "```sums\ntitle: Road trip\ndistance = 640 | km\nuse per 100 km = 7.5 | litres\nprice = 1.9 | $\nfuel cost = distance / 100 * use per 100 km * price | $\n```"),
    "lists": ("Checklists", "Plans and packing lists to tick off",
              "CHECKLISTS. When the user has things to do, pack, buy or prepare, write them as a block. A line with ## starts a group, and a detail can follow a |:\n```checklist\ntitle: Camping\n## Kitchen\n[ ] Stove | with a full gas bottle\n[ ] Matches\n```"),
    "maps": ("Maps", "Places on a dark map or a satellite picture. Needs the internet",
             "MAPS. When the user asks where something is, or for places to see, eat, stay or travel to, show them on a map. One line for each place: its real name with town and country, so that it can be found, then | and a few words. "
             "Never write coordinates or links, because the app looks the places up:\n```map\ntitle: A day in Paris\nplace: Louvre Museum, Paris, France | art, go early\nplace: Jardin du Luxembourg, Paris, France | a walk\n```"),
    "code": ("Run Python", "A Run button on Python code, in the locked sandbox",
             "PYTHON. The user can press Run on a ```python block. It has Python 3.13 with only the standard library, no internet, no files of the user, no input() and 20 seconds. Write complete programs that print their result. You do not see the output unless the user sends it to you, so never make one up."),
}


NOT_PRIVATE = ("code", "maps")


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
    return ("\n\nThis app can show more than text. The user switched on the following because they want it used. When a request fits one of them, use it right away, also when they do not name it, and do not only offer it. When none fits, such as for a plain question or a talk, answer as usual. Write its block exactly in this form.\n\n" + "\n\n".join(TOOLS[t][2] for t in tools)
            + ("\n\nThese blocks are text that you write in your answer, not functions. Call a function only when the question is about what that function is for." if len(given) > len(tools) else ""))


def choices(private=False):
    """For the window. cost: about how many tokens each one takes in the conversation. Code cannot run in private mode, because the sandbox works with files, and maps go online."""
    return [{"key": k, "name": name, "about": about, "cost": round(len(text) / 4, -1)} for k, (name, about, text) in TOOLS.items() if not (private and k in NOT_PRIVATE)]


_one = threading.Lock()


def run_python(code):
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
        ran = sandbox.run(config.SANDBOX_PYTHON, ["-X", "utf8", "main.py"], project, folder, limits=config.Limits(seconds=20))
        return {"output": re.sub(r"\x1b\[[0-9;]*m", "", ran.output)[:20_000], "good": ran.ok, "seconds": round(ran.seconds, 1), "stopped": ran.stopped or ""}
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
