"""The controls of a video in the Image section, in a hidden browser with a small video that it records itself."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import config

PAGE = r'''
import base64, json, sys
from pathlib import Path
import config
from main import Harness
from harness.pages import PageResult, _Browser, _Tab
box = Path(sys.argv[1])
harness = Harness(box / "h.db", port=0)
harness.store.set_settings({"toured": True})
harness.start()
class Site:
    origin = f"http://{harness.centre.address}"
result = PageResult()
browser = _Browser(Site.origin, (1200, 850))
tab = _Tab(browser, result, Site)
js = lambda code: tab.evaluate(code, 20)
def until(code):
    for _ in range(80):
        if js(code): return True
        tab.pump(0.1)
    raise AssertionError(code)
RECORD = """(() => { const c = document.createElement('canvas'); c.width = 320; c.height = 180; const x = c.getContext('2d'); let n = 0;
  const t = setInterval(() => { x.fillStyle = `hsl(${n * 7},60%,45%)`; x.fillRect(0, 0, 320, 180); x.fillStyle = '#fff'; x.fillRect(n * 5 % 320, 70, 40, 40); n++; }, 40);
  const r = new MediaRecorder(c.captureStream(25), { mimeType: 'video/webm' }), parts = []; r.ondataavailable = (e) => parts.push(e.data);
  r.onstop = async () => { clearInterval(t); const b = new Uint8Array(await new Blob(parts).arrayBuffer()); let s = ''; for (const v of b) s += String.fromCharCode(v); window.film = btoa(s); };
  r.start(); setTimeout(() => r.stop(), 2500); })()"""
said = {}
try:
    tab.open(harness.centre.launch_address())
    tab.pump(1)
    js(RECORD)
    until("Boolean(window.film)")
    config.PICTURES_DIR.mkdir(parents=True, exist_ok=True)
    name = "20260101-120000-1.webm"
    (config.PICTURES_DIR / name).write_bytes(base64.b64decode(js("window.film")))
    (config.PICTURES_DIR / name).with_suffix(".json").write_text(json.dumps({"prompt": "A white box flies by", "model": "M", "width": 320, "height": 180}))
    js("[...document.querySelectorAll('nav button')].find((b) => b.textContent.trim() === 'Image').click()")
    until("Boolean(document.querySelector('.wall button'))")
    js("document.querySelector('.wall button').click()")
    until("document.querySelector('.viewer .player input')?.getAttribute('aria-valuetext')?.endsWith('of 0:02')")      # also a file that does not say how long it is
    v, b = "document.querySelector('.viewer video')", "document.querySelector('.viewer .player-bar')"
    said["start"] = js(f"[{v}.muted, {v}.disablePictureInPicture, {v}.paused]")
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2] + "1.png"))
    js(f"{b}.querySelector('[aria-label=Pause]').click()")
    js(f"{b}.querySelector('[aria-label=\"Sound on\"]').click()")
    js(f"(() => {{ const i = {b}.querySelector('input'); i.value = 500; i.dispatchEvent(new Event('input')); i.dispatchEvent(new Event('change')); }})()")
    tab.pump(0.5)
    said["after"] = js(f"[{v}.muted, {v}.paused, Math.abs({v}.currentTime / {v}.duration - 0.5) < 0.1]")
    js(f"{b}.querySelector('[aria-label^=\"Keep it on top\"]').click()")
    js("document.querySelector('.viewer [aria-label=Close]').click()")
    js("[...document.querySelectorAll('nav button')].find((b) => b.textContent.trim() === 'Chat').click()")
    tab.pump(0.6)
    said["small"] = js("[document.querySelector('.float-head span').textContent, Math.abs(document.querySelector('.float video').currentTime - 1.2) < 0.5, document.querySelector('.float video').paused]")
    if len(sys.argv) > 2: tab.screenshot(Path(sys.argv[2] + "2.png"))
    js("document.querySelector('.float-head button').click()")
    said["gone"] = js("!document.querySelector('.float')")
    said["errors"] = [str(e) for e in result.errors]
finally:
    browser.close()
    harness.stop()
print("SAID" + json.dumps(said))
'''


class Player(unittest.TestCase):
    def test_pause_slider_sound_and_the_small_player(self):
        if not config.EDGE.exists():
            self.skipTest("needs Edge")
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
            (Path(place) / "machine.toml").write_text(f"[folders]\nhome = '{place}'\n", "utf-8")
            (Path(place) / "data").mkdir()
            env = {**os.environ, "PYTHONPATH": str(config.PROJECT_DIR), "PYTHONIOENCODING": "utf-8", "CURLICUE_DATA": str(Path(place) / "data"), "CURLICUE_MACHINE": str(Path(place) / "machine.toml"), "CURLICUE_NO_WINDOW": "1"}
            ran = subprocess.run([sys.executable, "-c", PAGE, place, *filter(None, [os.environ.get("SHOTS")])], cwd=config.PROJECT_DIR, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertIn("SAID", ran.stdout, ran.stderr[-2000:])
        said = json.loads(ran.stdout.split("SAID")[1])
        self.assertEqual((said["start"], said["after"]), ([True, True, False], [False, True, True]))
        self.assertEqual((said["small"], said["gone"], said["errors"]), (["A white box flies by", True, True], True, []))


if __name__ == "__main__":
    unittest.main()
