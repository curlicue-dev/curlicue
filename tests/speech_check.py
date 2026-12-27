"""Does the page cut a growing answer into sentences well? Runs ripe() of ui/js/speech.js in a hidden browser."""
import functools, http.server, json, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402
from harness.sandbox import Unseen                         # noqa: E402
PAGE = r"""<!doctype html><meta charset=utf-8><script type=module>
let out = []; try { const { ripe } = await import("/js/speech.js");
const cut = (text, by) => { const parts = []; let from = 0; for (let n = by; ; n += by) { const done = n >= text.length, now = text.slice(0, n); for (let k; from < now.length && (k = ripe(now.slice(from), done, !from));) { parts.push(now.slice(from, from + k)); from += k; } if (done) return parts; } };
const A = "Sure! Dr. Smith said 3.5 cups is fine, e.g. for two people. Then mix it well and leave it for ten minutes.\n\n1. Boil the water in a big pan until it bubbles a lot.\n2. Add salt.\n\n```js\nlet a = 1. ;\n\nb();\n```\nThat was the code. Here is a table:\n\n| a | b |\n|---|---|\n| One. Two. | 2 |\n\nAnd this is the end";
for (const by of [1, 7, 5000]) { const p = cut(A, by); if (p.join("") !== A) out.push("PROBLEM: lost text " + by); if (p.some((x) => x.includes("```") && (x.match(/```/g).length !== 2))) out.push("PROBLEM: code cut " + by); if (p.some((x) => /(Dr|e\.g)\.\s*$/.test(x))) out.push("PROBLEM: cut after Dr. or e.g. " + by); if (by === 7) out.push(...p); }
const long = "word ".repeat(300); if (cut(long, 9).some((x) => x.length > 430)) out.push("PROBLEM: too long"); } catch (e) { out.push("PROBLEM: " + e); }
await fetch("/done?" + encodeURIComponent(JSON.stringify(out)));</script>"""
done, got = threading.Event(), []
class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}
    def log_message(self, *_): pass
    def do_GET(self):
        if self.path == "/" or self.path.startswith("/done"):
            if self.path != "/": got.extend(json.loads(urllib.parse.unquote(self.path[6:])))
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
            if self.path != "/": done.set()
        else: super().do_GET()
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(config.UI_DIR))); threading.Thread(target=server.serve_forever, daemon=True).start()
folder = tempfile.mkdtemp(); edge = Unseen([str(config.EDGE), "--headless=new", "--no-first-run", "--disable-gpu", "--remote-debugging-port=0", f"--user-data-dir={folder}", f"http://127.0.0.1:{server.server_port}/"])
print("" if done.wait(30) else "PROBLEM: no answer", *[repr(x) for x in got], sep="\n"); edge.terminate(); edge.wait(10); time.sleep(.5); shutil.rmtree(folder, ignore_errors=True)
sys.exit(1 if not got or any("PROBLEM" in x for x in got) else 0)
