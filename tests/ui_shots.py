"""Opens the control centre in a hidden browser, plays the demo and saves screenshots. For checking the look.

Usage: python tests/ui_shots.py <output folder> [dark|light] [width] [height] [live | paused | change | database of a finished job]
"""
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness.pages import PageResult, _Browser, _Tab        # noqa: E402
from main import Harness                                    # noqa: E402

out, theme = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "dark"
size = tuple(map(int, sys.argv[3:5])) if len(sys.argv) > 4 else (1440, 900)
out.mkdir(parents=True, exist_ok=True)
database = out / f"{theme}-{time.time():.0f}.db"
scene = sys.argv[5] if len(sys.argv) > 5 else "live"       # "live" plays the demo; "paused" adds a step and pauses it; a database shows its finished job
if scene not in ("live", "paused", "change", "surprise"):
    for end in ("", "-wal"):
        if Path(scene + end).exists():
            shutil.copy(scene + end, str(database) + end)
harness = Harness(database, port=0, demo_delay=0.012)
harness.start()
harness.store.set_settings({"theme": theme})


class Site:
    origin = f"http://{harness.centre.address}"


result = PageResult()
browser = _Browser(Site.origin, size)
tab = _Tab(browser, result, Site)


def js(code):
    return tab.evaluate(code, 20)


def shot(name, wait=0.5):
    tab.pump(wait)
    tab.screenshot(out / f"{theme}-{name}.png")


def click_text(text, where="button"):
    found = js(f"(() => {{ const b = [...document.querySelectorAll({json.dumps(where)})].find(b => b.textContent.trim().startsWith({json.dumps(text)})); if (b) b.click(); return !!b; }})()")
    if not found:
        print("NOT FOUND:", text)


def until(state, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        job = harness.engine.current()
        if job and job["state"] in (state if isinstance(state, tuple) else (state,)):
            return
        tab.pump(0.1)
    print("TIMED OUT waiting for", state, harness.engine.current()["state"])


try:
    tab.open(harness.centre.launch_address())
    tab.pump(1)
    shot("chat-home", 3)
    click_text("Agent", ".link")
    tab.pump(0.5)
    if scene == "live":
        shot("home", 1)
        click_text("Watch a demo")
        until("approval")
        shot("approval", 1)
        js("document.querySelectorAll('.node')[1].click()")
        shot("step", 0.8)
        click_text("Edit", "#drawer button")
        shot("step-edit", 0.8)
        js("document.querySelector('#drawer [aria-label=Close]').click()")
        click_text("Approve")
        tab.pump(5)
        shot("working")
        tab.pump(8)
        click_text("Activity", ".tabs button")
        shot("activity")
        raise SystemExit
    if scene == "surprise":
        tab.pump(1)
        shot("surprise-before", 0.6)
        click_text("Surprise me")
        shot("surprise", 1)
        click_text("Three more")
        shot("surprise-more", 1)
        raise SystemExit
    if scene == "change":
        tab.pump(1)
        click_text("Change a project")
        shot("change-empty", 0.6)
        js("(() => { const f = document.querySelector('.place input'); f.value = 'C:/AI/projects/python-program-that-reads'.replaceAll('/', String.fromCharCode(92)); f.dispatchEvent(new Event('change')); })()")
        shot("change", 1.5)
        js("document.querySelector('#nav [aria-label=Settings]').click()")
        shot("change-settings", 0.6)
        raise SystemExit
    if scene == "paused":
        click_text("Watch a demo")
        until("approval")
        tab.pump(1)
        click_text("Add step", ".banner button")
        shot("add-step", 0.8)
        js("document.querySelector('#sheet [aria-label=Close]').click()")
        click_text("Approve")
        tab.pump(5)
        click_text("Pause")
        until("paused")
        shot("paused", 1)
        raise SystemExit
    tab.pump(1)
    shot("recent")
    js("document.querySelector('#nav .slot-row').click()")
    tab.pump(1.5)
    click_text("Map", ".tabs button")
    shot("finished", 1)
    js("(() => { const i = [...document.querySelectorAll('.activity')]; return i.length; })()")
    click_text("Activity", ".tabs button")
    js("document.querySelectorAll('.act button')[4].click()")
    shot("activity-open", 0.8)
    click_text("Files", ".tabs button")
    tab.pump(0.6)
    click_text("main.js", ".files nav button")
    shot("files", 0.8)
    click_text("Changes", ".file-view button")
    shot("files-changes", 0.8)
    click_text("Gallery", ".tabs button")
    shot("gallery", 1)
    click_text("Timeline", ".tabs button")
    shot("timeline")
    js("(() => { const s = document.querySelector('.rail input'); s.value = 420; s.dispatchEvent(new Event('input')); })()")
    shot("timeline-past", 0.8)
    js("document.querySelector('#nav [aria-label=Settings]').click()")
    shot("settings", 0.6)
    js("document.querySelector('#sheet [aria-label=Close]').click()")
    js("document.querySelector('#top [aria-label=\"Python environments\"]').click()")
    shot("environments", 1)
    print("page memory (MB):", js("Math.round(performance.memory.usedJSHeapSize / 1048576)"), "nodes:", js("document.querySelectorAll('*').length"))
finally:
    print("errors:", result.errors, "console:", result.console[:10])
    browser.close()
    harness.stop()
