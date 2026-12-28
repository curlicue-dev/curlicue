"""Puts the page for the phone together, and publishes it with the small server: python tools/cloud.py [folder of wrangler] [deploy | dev | build]
Only for whoever runs the server. The app itself never needs this."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent
CLOUD, SHARED = HOME / "cloud", ("util.js", "motion.js", "markdown.js", "squirrel.js")
HEADERS = """/*
  Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
  Referrer-Policy: no-referrer
  X-Content-Type-Options: nosniff
  X-Robots-Tag: noindex
  Cache-Control: no-cache
  Permissions-Policy: camera=(), microphone=(), geolocation=()
"""


def build(out=None):
    out = out or CLOUD / "built"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(CLOUD / "site", out)
    (out / "js").mkdir()
    for name in SHARED:
        shutil.copy(HOME / "ui" / "js" / name, out / "js" / name)
    shutil.copy(HOME / "ui" / "icon.svg", out / "icon.svg")
    (out / "_headers").write_text(HEADERS, "utf-8", newline="\n")
    return out


def main():
    what = sys.argv[-1]
    print(build())
    if what == "build":
        return 0
    tools = Path(sys.argv[1]).resolve()
    return subprocess.call([str(tools / "node" / "node.exe"), str(tools / "node_modules" / "wrangler" / "bin" / "wrangler.js"), *((what, "--port", sys.argv[2]) if what == "dev" and len(sys.argv) > 3 else (what,))],
                           cwd=CLOUD, env={**os.environ, "PATH": f"{tools / 'node'}{os.pathsep}{os.environ['PATH']}", "WRANGLER_SEND_METRICS": "false"})


if __name__ == "__main__":
    sys.exit(main())
