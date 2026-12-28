"""Puts the page for the phone together, and publishes it with the small server: python tools/cloud.py [folder of wrangler] [deploy | dev | build | www | www-dev]
Only for whoever runs the server. The app itself never needs this."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
CLOUD, SHARED = HOME / "cloud", ("util.js", "motion.js", "markdown.js", "squirrel.js", "pdf.js")
HEADERS = """/*
  Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self'; connect-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
{more}  Cache-Control: no-cache, no-transform
  Permissions-Policy: camera=(), microphone=(), geolocation=()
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
    shutil.copytree(HOME / "ui" / "pdf", out / "pdf")
    (out / "_headers").write_text(HEADERS.format(more="  X-Robots-Tag: noindex\n"), "utf-8", newline="\n")
    return out


def build_site(out=None, public=False):
    """The website, with a few toys of the app. The app itself is not there: what they ask it for gets an empty answer."""
    out = _fill(CLOUD / "www", out or CLOUD / "built-www", ("squirrel.js", "toys.js", "toybox.js", "sound.js"))
    (out / "js" / "state.js").write_text("export const state = { latest: {}, private: false }, on = () => {}, tell = () => {}, simple = () => false; export const post = async () => null, get = async () => null;\n", "utf-8", newline="\n")
    shutil.copy(CLOUD / "site" / "icon-180.png", out / "icon-180.png")
    (out / "art").mkdir()
    for name in ("chat.png", "cooking.png", "agent.png", "toys.png", "social.png"):
        shutil.copy(HOME / "docs" / "art" / name, out / "art" / name)
    (out / "_headers").write_text(HEADERS.format(more="" if public else "  X-Robots-Tag: noindex\n"), "utf-8", newline="\n")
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
