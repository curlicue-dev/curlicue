"""Plays every toy sound into memory, not through the speakers, and measures it: python tests/sounds_check.py [another sound.js to compare with]
peak: over 1 crackles. loud: the loudest 50 ms. long: seconds until it is 40 dB softer. middle: the average height in Hz, higher is brighter."""
import functools
import http.server
import json
import shutil
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config                                               # noqa: E402
from harness.sandbox import Unseen                          # noqa: E402

UI = Path(__file__).resolve().parent.parent / "ui"
PAGE = """<script type=module>
const all = {};
for (const file of %s) {
  const { sfx, SOUNDS, sound, useContext } = await import(file); sound(true); const rows = all[file] = {};
  for (const name of [...SOUNDS, "hold"]) {
    let best = null; const begun = performance.now();
    for (let k = 0; k < 4; k++) {
      const c = new OfflineAudioContext(2, 44100 * 2.4, 44100); c.resume = () => {}; useContext(c); name === "note" ? sfx.note(64) : name === "hold" ? sfx.hold("wind", 0.5, 700) : sfx[name]();
      const data = (await c.startRendering()).getChannelData(0); let peak = 0, loud = 0, long = 0, turns = 0, energy = 0; const parts = [];
      for (let i = 0; i < data.length; i += 2205) { let sum = 0; for (let j = i; j < Math.min(i + 2205, data.length); j++) { peak = Math.max(peak, Math.abs(data[j])); sum += data[j] ** 2; } parts.push(Math.sqrt(sum / 2205)); }
      loud = Math.max(...parts); parts.forEach((p, i) => { if (p > loud / 100) long = (i + 1) * 0.05; });
      for (let i = 1; i < data.length; i++) { turns += (data[i] - data[i - 1]) ** 2; energy += data[i] ** 2; }
      const row = { peak, loud, long, middle: Math.sqrt(turns / (energy || 1)) * 44100 / 6.283 };
      best ??= { peak: 0, loud: 0, long: 0, middle: 0 }; best.peak = Math.max(best.peak, row.peak); for (const n of ["loud", "long", "middle"]) best[n] += row[n] / 4;
    }
    best.ms = (performance.now() - begun) / 4; rows[name] = best;
  }
}
await fetch("/done", { method: "POST", body: JSON.stringify(all) });
</script>"""
files, done, answer = ["/js/sound.js"], threading.Event(), {}
if len(sys.argv) > 1:
    files.append("/other.js")


class Site(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def _send(self, kind, body):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/t":
            self._send("text/html", (PAGE % json.dumps(files)).encode())
        elif self.path == "/other.js":
            self._send("text/javascript", Path(sys.argv[1]).read_bytes())
        else:
            super().do_GET()

    def do_POST(self):
        answer.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self._send("text/plain", b"")
        done.set()

    def log_message(self, *_):
        pass


folder = tempfile.mkdtemp()
site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=str(UI)))
threading.Thread(target=site.serve_forever, daemon=True).start()
edge = Unseen([str(config.EDGE), "--headless=new", "--no-first-run", "--remote-debugging-port=0", f"--user-data-dir={folder}", f"http://127.0.0.1:{site.server_port}/t"])
finished = done.wait(60)
edge.terminate()
edge.wait(10)
if not finished:
    sys.exit("PROBLEM: no answer within 60 s")
for name in answer[files[0]]:
    print(f"{name:9}", "   ".join("peak {peak:.2f} loud {loud:.3f} long {long:.2f} s middle {middle:5.0f} Hz made in {ms:3.0f} ms".format(**answer[f][name]) for f in files if name in answer[f]),
          "PROBLEM: it crackles" if answer[files[0]][name]["peak"] > 1 else "PROBLEM: silent" if answer[files[0]][name]["loud"] < 0.002 else "")
threading.Event().wait(0.5)
shutil.rmtree(folder, ignore_errors=True)
