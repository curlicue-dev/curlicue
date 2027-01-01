"""The app plays a finished game for a minute of its time. What a real job delivered with 47 green tests must be found, and a good game must be left in peace."""
import shutil
import tempfile
import unittest
from pathlib import Path

import tests.helpers                                        # noqa: F401  (sets the import path)
from harness import library, pages
from harness.files import Workspace

PAGE = '<!doctype html><html><body>%s<canvas id="game"></canvas><script src="lib/play.js"></script><script src="main.js"></script></body></html>'
GOOD = """
let enemies = [], shots = [], lives = 3, safe = 0, ship;
const game = new Play.Game({ title: "Good", help: "Arrows and Space",
  start(g) { enemies = []; shots = []; lives = 3; safe = 0; ship = { x: 400, y: 500, r: 16 }; g.next = 0; },
  update(g, dt) {
    safe -= dt; g.next -= dt; if (g.next < 0) { g.next = 0.8; enemies.push({ x: Play.random(20, 780), y: -20, r: 18 }); }
    ship.x = Play.clamp(ship.x + ((g.key("right") ? 1 : 0) - (g.key("left") ? 1 : 0)) * 300 * dt, 16, 784);
    for (const e of enemies) e.y += 160 * dt; for (const s of shots) s.y -= 500 * dt;
    for (const s of shots) for (const e of enemies) if (!s.gone && !e.gone && Play.touch(s, e)) { s.gone = e.gone = true; g.score += 10; }
    for (const e of enemies) if (!e.gone && safe <= 0 && Play.touch(e, ship)) { e.gone = true; safe = 1; if (--lives < 1) g.end(); }
    enemies = enemies.filter((e) => !e.gone && e.y < 600); shots = shots.filter((s) => !s.gone && s.y > -10);
  },
  press(g, key) { if (key === "space") shots.push({ x: ship.x, y: 480, r: 4 }); },
  draw(g, c) { c.fillRect(ship.x, ship.y, 9, 9); g.text(`Lives ${lives}`, 400, 24, 20); } });
game.run("#game");
"""
STUCK = """
class World { constructor() { this.enemies = []; this.wave = 0; this.player = { x: 400, y: 500, r: 16, lives: 3 }; }
  update(dt) { if (!this.enemies.length) { this.wave++; this.enemies = [{ x: 0, y: 90, r: 15, vx: 90 }, { x: 800, y: 90, r: 15, vx: -90 }]; } for (const e of this.enemies) e.x += e.vx * dt; } }
let world;
const game = new Play.Game({ start() { world = new World(); }, update(g, dt) { world.update(dt); }, draw(g, c) { g.text("Score: " + g.score, 90, 24, 20); } });
game.run("#game");
"""
TOUCH = """
const game = new Play.Game({ start(g) { g.lives = 3; g.rocks = [{ x: 400, y: 0, r: 30 }]; g.me = { x: 400, y: 300, r: 20 }; },
  update(g, dt) { g.rocks[0].y += 100 * dt; if (Play.touch(g.rocks[0], g.me) && --g.lives < 1) g.end(); }, draw() {} });
game.run("#game");
"""
BREAKS = "const game = new Play.Game({ start(g) { g.n = 0; }, update(g, dt) { g.n += dt; if (g.n > 20) g.missing.push(1); }, draw() {} }); game.run('#game');"

SLOW = """
let enemies = [], towers = [], next = 0, lives = 5;
const game = new Play.Game({ start(g) { enemies = []; towers = []; next = 0; lives = 5; }, update(g, dt) { next -= dt; if (next < 0) { next = 10; enemies.push({ x: 0, y: 280, speed: %s }); } for (const e of enemies) { e.x += e.speed * dt; if (e.x > 800) { e.gone = true; if (--lives < 1) g.end(); } } enemies = enemies.filter((e) => !e.gone); }, draw() {} });
game.run("#game"); document.getElementById("game").addEventListener("mousedown", (e) => { towers.push({ x: e.offsetX, y: e.offsetY }); %s });
"""


class Player(unittest.TestCase):
    def play(self, script, above=""):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "index.html").write_text(PAGE % above, "utf-8")
        (folder / "main.js").write_text(script, "utf-8")
        space = Workspace(folder)
        library.supply(space)
        result = pages.open_page(space, keys=("space",), explore=True, play=True)
        self.assertEqual(result.errors, [])
        return result.played

    def test_a_good_game_is_left_in_peace(self):
        self.assertEqual(self.play(GOOD), [])

    def test_what_the_real_job_delivered(self):
        said = self.play(STUCK)
        self.assertEqual(len(said), 3, said)
        self.assertIn("Playing without touching anything, nothing happens any more after", said[0])
        self.assertIn("2 in world.enemies, outside of the field and flying further away", said[0])
        self.assertIn("The score stands there twice", said[2])

    def test_one_touch_that_costs_every_life(self):
        said = self.play(TOUCH, above="<p>Score: 0</p>")
        self.assertIn("lives goes down twice within", said[0])
        self.assertIn("The score stands there twice", said[-1])

    def test_enemies_that_hardly_move(self):
        """FOUND by a real job: a tower defence game in which the first life was lost after ten minutes."""
        said = self.play(SLOW % ("1.2", ""))
        self.assertEqual(len(said), 1, said)
        self.assertIn("The things in enemies move only 1.2 pixels in a second, so they need 11 minutes", said[0])
        self.assertEqual(self.play(SLOW % ("80", "")), [])
        self.assertIn("the game stops with an error: Uncaught ReferenceError: money", self.play(SLOW % ("80", "money -= 5;"))[0])      # a listener of the page's own

    def test_an_error_that_comes_late(self):
        said = self.play(BREAKS)
        self.assertEqual(len(said), 1, said)
        self.assertRegex(said[0], "After 20[.\\d]* seconds of playing without touching anything, the game stops with an error")

    def test_games_without_the_kit_run_on_too(self):
        """With the clock of the browser turned forward: requestAnimationFrame, timers and Date.now() all follow."""
        loop = """const c = document.getElementById("game"), pen = c.getContext("2d"); let begun = Date.now(), score = 0, last = performance.now(), time = 0; window.most = 0;
function frame(now) { const dt = (now - last) / 1000; last = now; time += dt; window.most = Math.max(window.most, dt); pen.fillRect(time * 9 %% 300, 20, 9, 9); %s document.getElementById("score").textContent = "Score " + score; requestAnimationFrame(frame); }
requestAnimationFrame(frame); setInterval(() => { score += 1; }, 1000);"""
        above = '<p id="score"></p>'
        self.assertEqual(self.play(loop % "", above), [])
        self.assertRegex(self.play(loop % "if (Date.now() - begun > 20000) missing.push(1);", above)[0], r"After about (1\d|2\d)[.\d]* seconds of playing, the game reports an error: ReferenceError: missing is not defined")
        self.assertRegex(self.play(loop % "if (score > 9) score = NaN;", above)[0], "the page shows “Score NaN”")


if __name__ == "__main__":
    unittest.main()
