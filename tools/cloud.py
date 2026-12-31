"""Puts the page for the phone together, and publishes it with the small server: python tools/cloud.py [folder of wrangler] [deploy | dev | build | www | www-dev]
Only for whoever runs the server. The app itself never needs this."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HOME))
from harness import extras                                       # noqa: E402  (the path comes first)

CLOUD, SHARED = HOME / "cloud", ("util.js", "motion.js", "markdown.js", "squirrel.js", "pdf.js", "cards.js", "cook.js", "stage.js", "toys.js", "toybox.js", "toy_shelf.js", "sound.js")
HEADERS = """/*
  Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; worker-src 'self'; {frames}base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
{more}  Cache-Control: no-cache, no-transform
  Permissions-Policy: camera=(), microphone=(), geolocation=()
"""


# The frame for a page that a model wrote. It has the rules of the app's own frame (harness/extras.py): no internet, and an origin of its own, so it gets at
# neither the chats nor the key. The page beside it sends the words, because a frame that is written there would have the rules of that page
FRAME = """
/page/*
  ! Content-Security-Policy
  Content-Security-Policy: {policy}
"""
SHELL = """<!doctype html><meta charset="utf-8"><title>Page</title><script>(() => {{
  const helper = {helper};
  const dressed = (html) => {{ const at = /<head[^>]*>/i.exec(html) || /<html[^>]*>/i.exec(html) || /^\\s*<!doctype[^>]*>/i.exec(html); return at ? html.slice(0, at.index + at[0].length) + helper + html.slice(at.index + at[0].length) : "<!DOCTYPE html>" + helper + html; }};
  addEventListener("message", (event) => {{ if (event.source !== parent || typeof event.data?.html !== "string") return; const html = dressed(event.data.html); document.open(); document.write(html); document.close(); }}, {{ once: true }});
  parent.postMessage({{ curlicue: {{ ready: true }} }}, "*");
}})();</script>
"""


def _files(first):
    """A script and all that it needs, wherever they are in ui/js."""
    found, todo = {}, list(first)
    while todo:
        name = todo.pop()
        if name in found or name == "state.js":
            continue
        found[name] = text = (HOME / "ui" / "js" / name).read_text("utf-8")
        todo += re.findall(r"""(?:from|import|URL\()\s*["']\./([\w-]+\.js)["']""", text)
    return found


def _fill(source, out, scripts):
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(source, out)
    (out / "js").mkdir(exist_ok=True)
    for name, text in _files(scripts).items():
        (out / "js" / name).write_text(text, "utf-8", newline="\n")
    shutil.copy(HOME / "ui" / "icon.svg", out / "icon.svg")
    return out


def build(out=None):
    """The page for the phone."""
    out = _fill(CLOUD / "site", out or CLOUD / "built", SHARED)
    for name in ("pdf", "maplibre"):
        shutil.copytree(HOME / "ui" / name, out / name)
    shutil.copy(HOME / "ui" / "css" / "cards.css", out / "cards.css")
    (out / "page").mkdir()
    (out / "page" / "index.html").write_text(SHELL.format(helper=json.dumps(extras.HELPER).replace("</", "<\\/")), "utf-8", newline="\n")
    (out / "_headers").write_text(HEADERS.format(more="  X-Robots-Tag: noindex\n", frames="frame-src 'self'; ") + FRAME.format(policy=extras.PAGE_POLICY), "utf-8", newline="\n")
    return out


def build_site(out=None):
    """The website, with a few toys of the app. The app itself is not there: what they ask it for gets an empty answer.
    Search engines are kept out as long as a password is asked for."""
    public = '"DOOR": "open"' in (CLOUD / "site.wrangler.jsonc").read_text("utf-8")
    out = _fill(CLOUD / "www", out or CLOUD / "built-www", ("squirrel.js", "toys.js", "toybox.js", "sound.js"))
    (out / "js" / "state.js").write_text("export const state = { latest: {}, private: false }, on = () => {}, tell = () => {}, simple = () => false; export const post = async () => null, get = async () => null;\n", "utf-8", newline="\n")
    shutil.copy(CLOUD / "site" / "icon-180.png", out / "icon-180.png")
    (out / "art").mkdir()
    for name in ("chat.png", "cooking.png", "agent.png", "toys.png", "social.png"):
        shutil.copy(HOME / "docs" / "art" / name, out / "art" / name)
    (out / "_headers").write_text(HEADERS.format(more="" if public else "  X-Robots-Tag: noindex\n", frames=""), "utf-8", newline="\n")
    return out


def main():
    """what: deploy, dev or build for the phone, www or www-dev for the website"""
    what, site = sys.argv[-1], sys.argv[-1].startswith("www")
    print(build_site() if site else build())
    if what == "build":
        return 0
    tools, port = Path(sys.argv[1]).resolve(), ["--port", sys.argv[2]] if len(sys.argv) > 3 else []
    order = ["dev", *port] if what.endswith("dev") else ["deploy"]
    return subprocess.call([str(tools / "node" / "node.exe"), str(tools / "node_modules" / "wrangler" / "bin" / "wrangler.js"), *order, *(["--config", "site.wrangler.jsonc"] if site else [])],
                           cwd=CLOUD, env={**os.environ, "PATH": f"{tools / 'node'}{os.pathsep}{os.environ['PATH']}", "WRANGLER_SEND_METRICS": "false"})


if __name__ == "__main__":
    sys.exit(main())
