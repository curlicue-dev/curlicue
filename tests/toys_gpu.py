"""How much of the graphics chip does each toy use? Shows them one after the other in a hidden browser and reads Windows' counters for that browser only.
python tests/toys_gpu.py [soft|gpu] [toy,toy,...|""] [WIDExHIGH] [pictures a second] [sharpness]   (soft = painted by the processor)"""
STRESS = "stress" in __import__("sys").argv and not __import__("sys").argv.remove("stress")
import ctypes, functools, glob, http.server, json, shutil, subprocess, sys, tempfile, threading, time, urllib.parse
from ctypes import wintypes as wt
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); from harness.sandbox import Unseen
UI = Path(__file__).resolve().parent.parent / "ui"
MODE, ONLY = (sys.argv[1] if len(sys.argv) > 1 else "soft"), (sys.argv[2] if len(sys.argv) > 2 else "")
(W, H), FPS, SHARP, SECONDS = map(int, (sys.argv[3] if len(sys.argv) > 3 else "1200x760").split("x")), int(sys.argv[4]) if len(sys.argv) > 4 else 60, sys.argv[5] if len(sys.argv) > 5 else "1.5", 2.6
PAGE = """<!doctype html><meta charset=utf-8><body style="margin:0;background:#1d1c1a"><canvas id=c style="width:%dpx;height:%dpx"></canvas><script type=module>
import { TOYS } from "/js/toys.js"; const names = ("%s" || Object.keys(TOYS).join()).split(","), pen = c.getContext("2d", { willReadFrequently: %s }), W = %d, H = %d, R = %s; c.width = W * R; c.height = H * R; const mouse = (n) => (%s ? { x: Math.sin(n * 0.05) * W * 0.4, y: Math.cos(n * 0.037) * H * 0.4, down: n %% 90 < 60 } : null); const wait = (s) => new Promise((r) => setTimeout(r, s));
await fetch("/now?-ready"); await wait(2500); for (const name of ["-empty", ...names]) { const toy = TOYS[name]?.make(W, H); let on = true, last = performance.now(), n = 0, busy = 0; const go = (t) => { if (!on) return; requestAnimationFrame(go); if (t - last < Math.max(toy?.slow ? 30 : 0, 1000 / %d - 3)) return; const dt = Math.min(0.033, (t - last) / 1000); last = t; n++; const b = performance.now(); pen.setTransform(R, 0, 0, R, W * R / 2, H * R / 2); pen.clearRect(-W / 2, -H / 2, W, H); toy?.frame(pen, dt, { time: t, shape: 1, mouse: mouse(n) }); if (%s && n %% 12 === 0) toy?.poke?.(Math.sin(n * 1.7) * W * 0.4, Math.cos(n * 2.3) * H * 0.4); busy += performance.now() - b; }; if (toy) for (let k = 0; k < 240; k++) toy.frame(pen, 0.0167, { time: k * 16, shape: 1, mouse: null }); requestAnimationFrame(go); await wait(700); await fetch("/now?" + name); n = busy = 0; await wait(%d); await fetch("/end?" + JSON.stringify([name, n / %s, busy / n])); on = false; } await fetch("/now?-done");
</script>""" % (W, H, ONLY, "true" if MODE == "soft" else "false", W, H, SHARP, "true" if STRESS else "false", FPS, "true" if STRESS else "false", SECONDS * 1000, SECONDS)
now, found, facts, used = ["-start"], {}, {}, {}
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/now": now[0] = query
        if path == "/end": name, fps, ms = json.loads(urllib.parse.unquote(query)); facts[name] = (fps, ms); now[0] = "-pause"
        if path in ("/now", "/end", "/"):
            body = PAGE.encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        else: super().do_GET()
Handler.extensions_map = {**Handler.extensions_map, ".js": "text/javascript"}
class Value(ctypes.Structure): _fields_ = [("status", wt.DWORD), ("value", ctypes.c_double)]
class Item(ctypes.Structure): _fields_ = [("name", wt.LPWSTR), ("v", Value)]
pdh = ctypes.WinDLL("pdh"); query, counter = ctypes.c_void_p(), ctypes.c_void_p()
memory, room_q = ctypes.c_void_p(), {}
def dedicated(pids):
    """Graphics memory of the browser in MB. This chip shares the normal memory, so Windows counts it as shared."""
    size, n = wt.DWORD(0), wt.DWORD(0); pdh.PdhGetFormattedCounterArrayW(memory, 0x200, ctypes.byref(size), ctypes.byref(n), None)
    if not size.value: return 0
    room = ctypes.create_string_buffer(size.value)
    if pdh.PdhGetFormattedCounterArrayW(memory, 0x200, ctypes.byref(size), ctypes.byref(n), room): return 0
    return sum(i.v.value for i in (Item * n.value).from_buffer(room) if int(i.name.split("_")[1]) in pids) / 1048576
def read(pids):
    size, n = wt.DWORD(0), wt.DWORD(0); pdh.PdhCollectQueryData(query); pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(n), None)
    if not size.value: return 0
    room = ctypes.create_string_buffer(size.value)
    if pdh.PdhGetFormattedCounterArrayW(counter, 0x200, ctypes.byref(size), ctypes.byref(n), room): return 0
    by = {}
    for item in (Item * n.value).from_buffer(room):
        part = item.name.split("_")
        if int(part[1]) in pids and not item.v.status: kind = item.name.rsplit("engtype_", 1)[-1]; by[kind] = by.get(kind, 0) + item.v.value
    return max(by.values(), default=0)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(UI))); threading.Thread(target=server.serve_forever, daemon=True).start()
edge = next(p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if glob.glob(p)); folder = tempfile.mkdtemp(prefix="toysgpu")
browser = Unseen([edge, "--headless=new", "--no-first-run", "--enable-gpu", "--ignore-gpu-blocklist", "--user-data-dir=" + folder, f"--window-size={W},{H}", "--remote-debugging-port=0", f"http://127.0.0.1:{server.server_port}/"])
try:
    until = time.time() + 20
    while now[0] == "-start" and time.time() < until: time.sleep(0.2)
    rows = json.loads(subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress"], capture_output=True, text=True).stdout)
    pids = {browser.pid}; [pids.add(r["ProcessId"]) for _ in range(3) for r in rows if r["ParentProcessId"] in pids]
    pdh.PdhOpenQueryW(None, None, ctypes.byref(query)); pdh.PdhAddEnglishCounterW(query, r"\GPU Engine(*)\Utilization Percentage", None, ctypes.byref(counter)); pdh.PdhAddEnglishCounterW(query, r"\GPU Process Memory(*)\Total Committed", None, ctypes.byref(memory)); read(pids)
    until = time.time() + 108
    while now[0] != "-done" and time.time() < until:
        before = now[0]; time.sleep(0.5); much = read(pids)
        if now[0] == before and before != "-pause": found.setdefault(before, []).append(much); used.setdefault(before, []).append(dedicated(pids))
finally:
    browser.terminate(); browser.wait(10); time.sleep(0.5); shutil.rmtree(folder, ignore_errors=True)
for name, (fps, ms) in sorted(facts.items(), key=lambda f: -sum(found.get(f[0], [0])) / max(1, len(found.get(f[0], [0])))):
    much = found.get(name, [0])[1:] or [0]; print(f"{name:12} graphics {sum(much) / len(much):5.1f} %   {fps:3.0f} pictures/s   {ms or 0:5.2f} ms of processor each   {max(used.get(name, [0])):4.0f} MB of graphics memory")
