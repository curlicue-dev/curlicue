"""The libraries on the shelf work in the real browser, by the same guides that the models get."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from harness import ideas, library, pages, survey
from harness.context import step_context
from harness.files import Workspace

SCRIPTS = {
    "three.min.js": "const scene = new THREE.Scene(); const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 1000); camera.position.z = 3; const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); renderer.setSize(300, 300); document.body.appendChild(renderer.domElement);"
                    "scene.add(new THREE.HemisphereLight(0xffffff, 0x444444, 2)); scene.add(new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color: 0x3399ff }))); renderer.render(scene, camera);"
                    "const p = new Uint8Array(4), gl = renderer.getContext(); gl.readPixels(150, 150, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, p); window.works = p[2] > 60;",
    "cannon.min.js": "const world = new CANNON.World({ gravity: new CANNON.Vec3(0, -9.82, 0) }); const floor = new CANNON.Body({ mass: 0, shape: new CANNON.Plane() }); floor.quaternion.setFromEuler(-Math.PI / 2, 0, 0); world.addBody(floor);"
                     "const body = new CANNON.Body({ mass: 1, shape: new CANNON.Sphere(0.5), position: new CANNON.Vec3(0, 5, 0) }); world.addBody(body); for (let i = 0; i < 400; i++) world.step(1 / 60); window.works = Math.abs(body.position.y - 0.5) < 0.1;",
    "phaser.min.js": "class MainScene extends Phaser.Scene { constructor() { super('main'); } create() { const g = this.make.graphics({ add: false }); g.fillStyle(0xffcc00).fillCircle(16, 16, 16); g.generateTexture('ball', 32, 32); this.ball = this.physics.add.sprite(100, 100, 'ball');"
                     " this.cursors = this.input.keyboard.createCursorKeys(); window.scene = this; } update() { if (this.cursors.left.isDown) window.leftSeen = true; this.ball.setVelocityX(200); if (this.ball.x > 110) window.works = true; } }"
                     "const game = new Phaser.Game({ type: Phaser.CANVAS, width: 400, height: 300, physics: { default: 'arcade', arcade: { gravity: { y: 0 } } }, scene: [MainScene] });",
    "bounce.js": "window.works = false; const world = new Bounce.World({ gravity: 400 }); const ring = world.addRing({ radius: 200, gap: 0.8, spin: 1 }); const ball = world.addBall({ vx: 100 }); world.on('escape', (b, r) => { window.works = b === ball && r === ring; });"
                 "for (let i = 0; i < 1200 && !window.works; i++) world.step(0.1); const canvas = document.createElement('canvas'); document.body.append(canvas); world.run(canvas);",
    "play.js": "const game = new Play.Game({ title: 'Test', start(g) { g.player = { x: 400, y: 500, r: 16 }; g.rock = { x: 200, y: 480, w: 40, h: 40 }; }, update(g, seconds) { if (g.key('left')) g.player.x -= 300 * seconds; g.score = Math.round(400 - g.player.x); if (Play.touch(g.player, g.rock)) g.end(); }, draw(g, ctx) { ctx.fillRect(g.player.x, g.player.y, 9, 9); } });"
               "document.body.append(document.createElement('canvas')); game.run('canvas'); game.begin(); game.keyDown('ArrowLeft'); for (let i = 0; i < 20; i++) game.step(0.1); window.works = game.state === 'over' && game.score === game.best && game.best > 100;",
    "matter.min.js": "const { Engine, Bodies, Composite } = Matter; const engine = Engine.create(); const box = Bodies.rectangle(100, 0, 40, 40); Composite.add(engine.world, [box, Bodies.rectangle(100, 200, 400, 20, { isStatic: true })]);"
                     "for (let i = 0; i < 200; i++) Engine.update(engine, 1000 / 60); window.works = Math.abs(box.position.y - 170) < 3;",
    "tone.min.js": "const synth = new Tone.PolySynth(Tone.Synth).toDestination(); document.addEventListener('click', async () => { await Tone.start(); synth.triggerAttackRelease('C4', '8n'); window.works = Tone.getContext().state === 'running'; });",
    "chart.min.js": "document.body.innerHTML += '<div style=\"position:relative;height:200px\"><canvas id=\"chart\"></canvas></div>'; const chart = new Chart(document.getElementById('chart'), { type: 'bar', data: { labels: ['A', 'B'], datasets: [{ label: 'Sales', data: [3, 5] }] }, options: { responsive: true, maintainAspectRatio: false, animation: false } });"
                    "chart.data.datasets[0].data = [1, 9]; chart.update(); window.works = chart.getDatasetMeta(0).data.length === 2;",
}


class Shelf(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(dir=config.PROJECTS_DIR, prefix="_lib-"))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.space = Workspace(self.folder)

    def test_everybody_gets_the_guide(self):
        request = "Make a simulation with Bounce: a ball escapes from 6 rings"
        self.assertIn("addRing", library.for_request(request))
        self.assertEqual(library.for_request("a program that sorts my files"), "")
        step = {"id": 1, "title": "Page", "goal": "Rings", "files": ["index.html"], "depends": [], "interface": "index.html loads lib/bounce.js. world is a global.", "must": ["x"], "test": "page"}
        text = step_context({"request": request}, step, [step], self.space)
        self.assertEqual(text.count("world.addRing({"), 1)
        self.assertNotIn("LIBRARIES", step_context({"request": request}, {**step, "files": ["main.js"], "interface": "main.js"}, [step], self.space))
        blocks = {"own": "const w = new Bounce.World({});", "page": "world.paused = true; world.step(0.1);"}
        self.assertEqual(library.tests_only_itself(blocks, step["interface"]), ["own"])
        self.assertEqual(library.tests_only_itself(blocks, "main.js"), [])

    def test_every_new_page_gets_the_stylesheet(self):
        request = "A website for a bakery"
        step = {"id": 1, "title": "Page", "goal": "The bakery's page", "files": ["index.html", "style.css"], "depends": [], "interface": "index.html", "must": ["x"], "test": "page"}
        self.assertIn('class="hero"', step_context({"request": request}, step, [step], self.space))
        self.assertNotIn('class="hero"', step_context({"request": request, "existing": True}, step, [step], self.space))      # somebody's own page keeps its own look
        self.assertEqual(library.look(["rules.js"]), "")
        self.assertEqual(library.fitting("it should look.css good"), [])

    def test_the_stylesheet_makes_plain_html_look_good(self):
        (self.folder / "index.html").write_text("""<!doctype html><html lang="en"><head><title>Bakery</title><link rel="stylesheet" href="lib/look.css"></head><body>
<header><strong>Bakery</strong><nav><a href="#a">Bread</a></nav></header><section class="hero"><h1>Fresh bread</h1><a class="button" href="#a">Order</a></section>
<main><div class="cards"><article>One</article><article>Two</article><article>Three</article></div><form><label>Name<input id="name"></label><button id="send">Send</button></form></main></body></html>""")
        self.assertEqual(library.supply(self.space), ["look.css"])
        test = """// page: index.html
test('looks good by itself', () => { const box = (s) => document.querySelector(s).getBoundingClientRect(), cards = [...document.querySelectorAll('.cards > *')].map((c) => c.getBoundingClientRect());
  assert(cards[0].top === cards[2].top && cards[2].left > cards[0].left, 'cards side by side'); assert(box('#send').height >= 44, 'a button to hit'); assert(box('.hero').width >= innerWidth - 20, 'a wide top');
  assert(document.documentElement.scrollWidth <= innerWidth, 'fits'); assertEqual(getComputedStyle(document.querySelector('#send')).backgroundColor, 'rgb(180, 86, 47)'); });
"""
        result = pages.run_page_tests(self.space, {"t.js": test})
        self.assertTrue(result.tests and result.tests[0]["ok"], f"{result.tests} {result.errors}")

    def test_every_library_has_its_script_here(self):
        self.assertEqual(set(SCRIPTS) | {"look.css"}, set(library.LIBRARIES))

    def works(self, name):
        """Each library is a test of its own, so that they can run side by side."""
        self.assertIn(name, library.ready())
        (self.folder / "index.html").write_text(f'<!doctype html><html><body><button id="b">Start</button><script src="lib/{name}"></script><script src="main.js"></script></body></html>')
        (self.folder / "main.js").write_text(SCRIPTS[name])
        self.assertEqual(library.supply(self.space), [name])
        self.assertEqual(library.supply(self.space), [])
        test = "// page: index.html\ntest('works', async () => { click('#b'); await wait(700); assertEqual(window.works, true); });\n"
        result = pages.run_page_tests(self.space, {"t.js": test})
        self.assertTrue(result.tests and result.tests[0]["ok"], f"{result.tests} {result.errors}")
        self.assertEqual(result.errors, [])

    def test_bounce_keeps_its_promises(self):
        """The rules that a simulation must not break: nothing gets through a wall, nothing goes wild, the same seed gives the same run."""
        (self.folder / "index.html").write_text('<!doctype html><html><body><script src="lib/bounce.js"></script></body></html>')
        library.supply(self.space)
        test = """// page: index.html
test('stays inside a closed ring', () => { const w = new Bounce.World({ gravity: 500 }); w.addRing({ radius: 250, gap: 0, spin: 3 }); for (let i = 0; i < 12; i++) w.addBall({ x: 280 + i * 14, y: 300 + (i % 3) * 30, vx: w.random() * 900 - 450, vy: 700 });
  for (let i = 0; i < 600; i++) w.step(0.1); for (const b of w.balls) assert(Math.hypot(b.x - 360, b.y - 360) < 250, 'a ball got out'); });
test('one bouncing ball keeps its height', () => { const w = new Bounce.World({ gravity: 500 }); w.addWall(0, 700, 720, 700); const b = w.addBall({ x: 360, y: 300 }); let top = 720; for (let i = 0; i < 1200; i++) { w.step(1 / 60); if (i > 900) top = Math.min(top, b.y); } assert(Math.abs(top - 300) < 25, 'height is now ' + top); });
test('the same seed gives the same run', () => { const go = () => { const w = new Bounce.World({ gravity: 300, seed: 7 }); w.addRing({ gap: 0.5 }); for (let i = 0; i < 5; i++) w.addBall({ x: 300 + i * 30, vx: w.random() * 300 }); for (let i = 0; i < 100; i++) w.step(0.1); return w.balls.map((b) => b.x).join(); }; assertEqual(go(), go()); });
test('a fight ends', () => { const w = new Bounce.World(); w.addBox(60, 60, 660, 660); let out = 0; w.on('out', () => out++); w.addBall({ x: 200, vx: 200, radius: 24, speed: 260, health: 40, weapon: { kind: 'sword', length: 60, damage: 10 } }); w.addBall({ x: 500, vy: 200, radius: 24, speed: 260, health: 40, weapon: { kind: 'bow', every: 0.5, damage: 5 } });
  for (let i = 0; i < 3000 && !out; i++) w.step(0.1); assertEqual(out, 1); assertEqual(w.balls.filter((b) => b.fullHealth).length, 1); });
test('a turning wall pushes', () => { const w = new Bounce.World(); w.addWall(260, 360, 460, 360, { spin: 3 }); const b = w.addBall({ x: 440, y: 400 }); for (let i = 0; i < 20; i++) w.step(0.1); assert(Math.hypot(b.vx, b.vy) > 50, 'not pushed'); });
"""
        result = pages.run_page_tests(self.space, {"t.js": test})
        self.assertEqual(len(result.tests), 5, result.errors)
        for row in result.tests:
            with self.subTest(row["name"]):
                self.assertTrue(row["ok"], row.get("error"))

    def test_pictures_fit_the_window(self):
        """A kit draws with extra pixels, which must not make the picture bigger than the window. A size in the page's own CSS wins."""
        (self.folder / "index.html").write_text('<!doctype html><html><head><style>#own { width: 200px; }</style></head><body><canvas id="free"></canvas><canvas id="own"></canvas><canvas id="game"></canvas>'
                                                '<script src="lib/bounce.js"></script><script src="lib/play.js"></script></body></html>')
        library.supply(self.space)
        test = """// page: index.html
const size = (id) => { const r = document.getElementById(id).getBoundingClientRect(); return [r.width, r.height]; };
test('free', async () => { for (let i = 0; i < 3; i++) new Bounce.World({ width: 720, height: 1280 }).run(document.getElementById('free')).stop(); const [w, h] = size('free');
  assert(h > 100 && h <= innerHeight * 0.81, `${h} high in a window of ${innerHeight}`); assertEqual(Math.round(h / w * 100), 178); assertEqual(document.querySelectorAll('#bounce-fit').length, 1); });
test('own', () => { new Bounce.World().run(document.getElementById('own')).stop(); assertEqual(size('own')[0], 200); });
test('play', () => { new Play.Game({ width: 480, height: 1600, start() {}, update() {}, draw() {} }).run('#game'); const [w, h] = size('game'); assert(h > 100 && h <= innerHeight * 0.86, `${h} high`); });
"""
        rows = pages.run_page_tests(self.space, {"t.js": test}).tests
        self.assertEqual([(r["name"], r["ok"], r.get("error") or "") for r in rows], [("free", True, ""), ("own", True, ""), ("play", True, "")])

    def test_a_script_without_its_page_still_gets_its_library(self):
        (self.folder / "index.html").write_text('<!doctype html><html><body><canvas id="game"></canvas><script src="lib/play.js"></script><script src="main.js"></script></body></html>')
        (self.folder / "main.js").write_text("const game = new Play.Game({ start(g) { g.x = 1; } }); game.run('#game');")
        library.supply(self.space)
        result = pages.run_page_tests(self.space, {"t.js": "// load: main.js\ntest('starts', () => { game.begin(); assertEqual(game.x, 1); });\n"})
        self.assertEqual(([r["ok"] for r in result.tests], result.errors), ([True], []))

    def test_a_script_above_its_canvas_still_shows_the_game(self):
        (self.folder / "index.html").write_text('<!doctype html><html><head><script src="lib/play.js"></script><script src="main.js"></script></head><body><canvas id="game"></canvas></body></html>')
        (self.folder / "main.js").write_text("const game = new Play.Game({ width: 640 }); game.run('#game');")
        library.supply(self.space)
        test = "// page: index.html\ntest('shown', () => { assertEqual(game.canvas, document.getElementById('game')); assert(game.canvas.width >= 640); assertEqual(document.querySelectorAll('canvas').length, 1); });\n"
        result = pages.run_page_tests(self.space, {"t.js": test})
        self.assertEqual(([r["ok"] for r in result.tests], result.errors), ([True], []), result.tests)

    def test_play_keeps_its_promises(self):
        """The course of a game: start, pause, end, best score, restart, and nothing moves when it should not."""
        (self.folder / "index.html").write_text('<!doctype html><html><body><canvas id="game"></canvas><script src="lib/play.js"></script><script src="main.js"></script></body></html>')
        (self.folder / "main.js").write_text("const log = []; const game = new Play.Game({ title: 'Promises', start(g) { g.x = 0; }, update(g, s) { g.x += s; if (g.key('right')) g.score += 1; }, draw(g, ctx) { ctx.fillRect(1, 1, 5, 5); }, press(g, key) { log.push(key); }, tap(g, x, y) { log.push([Math.round(x), Math.round(y)].join()); } }); game.run('#game');")
        library.supply(self.space)
        test = """// page: index.html
test('the page shows a start screen and space starts it', async () => { game.state = 'ready'; await wait(50); assertEqual(game.state, 'ready'); pressKey(' '); assertEqual(game.state, 'playing'); await wait(150); assert(game.x > 0.05, 'nothing moved'); });
test('nothing moves before the start, in a pause or after the end', () => { game.state = 'ready'; game.x = 0; game.step(0.2); assertEqual(game.x, 0); game.begin(); game.pause(); game.step(0.2); assertEqual(game.x, 0); game.pause(); game.step(0.2); assert(Math.abs(game.x - 0.2) < 1e-6, game.x); game.end(); game.step(0.2); assert(Math.abs(game.x - 0.2) < 1e-6, game.x); });
test('the best score is kept and a worse one does not replace it', () => { game.best = 0; game.begin(); game.score = 7; game.end(); assertEqual(game.best, 7); assertEqual(game.newBest, true); game.begin(); assertEqual(game.score, 0); game.score = 3; game.end(); assertEqual(game.best, 7); assertEqual(game.newBest, false); assertEqual(new Play.Game({ title: 'Promises' }).best, 7); });
test('keys', () => { game.begin(); log.length = 0; game.held.clear(); game.keyDown('ArrowRight'); game.keyDown('ArrowRight', true); assertEqual(log.join(), 'right'); assert(game.key('right'), 'held'); game.held.clear(); game.keyDown('D'); assert(game.key('right'), 'D is right'); game.held.clear(); assert(!game.key('right'), 'let go'); });
test('things touch', () => { assert(Play.touch({ x: 0, y: 0, r: 5 }, { x: 8, y: 0, r: 5 })); assert(!Play.touch({ x: 0, y: 0, r: 5 }, { x: 11, y: 0, r: 5 })); assert(Play.touch({ x: 0, y: 0, w: 10, h: 10 }, { x: 13, y: 5, r: 4 })); assert(!Play.touch({ x: 0, y: 0, w: 10, h: 10 }, { x: 13, y: 13, r: 4 })); assert(!Play.touch({ x: 0, y: 0, w: 10, h: 10 }, { x: 10, y: 0, w: 5, h: 5 })); });
test('every sound and picture works', async () => { game.begin(); for (const s of ['click', 'coin', 'jump', 'hit', 'shoot', 'win', 'lose', 'nothing']) Play.sound(s); game.burst(100, 100); game.shake(); await wait(100); game.pause(); await wait(60); game.pause(); game.end(true); await wait(60); assertEqual(Play.shuffle([1, 2, 3]).length, 3); });
"""
        result = pages.run_page_tests(self.space, {"t.js": test})
        self.assertEqual((len(result.tests), result.errors), (6, []))
        for row in result.tests:
            with self.subTest(row["name"]):
                self.assertTrue(row["ok"], row.get("error"))

    def test_only_what_is_named_is_supplied_and_explained(self):
        (self.folder / "index.html").write_text("<p>no scripts</p>")
        self.assertEqual(library.supply(self.space), [])
        self.assertEqual(library.guide("a plain page"), "")
        self.assertIn("HALF the size", library.guide("load lib/cannon.min.js"))
        self.assertIn("three.min.js", library.fitting("a 3D racing game"))
        self.assertEqual(library.fitting("make me a Snake game"), [])

    def test_nobody_reads_or_changes_a_library(self):
        from harness.commands import Command, Tools
        from harness.files import Refused
        from harness.planner import clean_step
        self.assertTrue(library.is_one("./lib/three.min.js"))
        self.assertFalse(library.is_one("lib/mine.js"))
        with self.assertRaises(Refused):
            Tools(self.space, ("read",)).execute(Command("read", {"path": "lib/three.min.js"}, ""))
        step = {"title": "a", "goal": "b", "files": ["lib/three.min.js", "main.js"], "depends": [], "role": "code", "test": "page", "interface": "x", "must": [], "big": False}
        self.assertEqual(clean_step(step)["files"], ["main.js"])

    def test_surprises_fit_this_computer(self):
        self.assertEqual(len({i[1] for i in ideas.IDEAS}), len(ideas.IDEAS))
        first = ideas.pick()
        self.assertEqual(len({i["kind"] for i in first}), 3)
        again = ideas.pick(done=[first[0]["request"]], skip=[i["title"] for i in first])
        self.assertFalse({i["title"] for i in first} & {i["title"] for i in again})
        for kind, title, request, needs in ideas.IDEAS:          # an idea that names a library says that it needs it, and the other way round
            named = [n for n in library.LIBRARIES if {"three.min.js": "Three.js", "cannon.min.js": "cannon-es", "phaser.min.js": "Phaser", "matter.min.js": "Matter.js", "tone.min.js": "Tone.js", "chart.min.js": "Chart.js", "bounce.js": "Bounce", "play.js": "Play", "look.css": "lib/look.css"}[n] in request]
            self.assertEqual(sorted(named), sorted(n for n in needs if not n.startswith("python:")), title)
        shelf, library.SHELF = library.SHELF, Path("not here")
        self.addCleanup(setattr, library, "SHELF", shelf)
        self.assertFalse([i for i in ideas.pick(number=40) if i["kind"] in ("3D", "Sound")])

    def test_libraries_are_not_taken_for_the_users_code(self):
        (self.folder / "index.html").write_text('<script src="lib/matter.min.js"></script>')
        library.supply(self.space)
        self.assertNotIn("lib/matter.min.js", survey.survey(self.space)["files"])


for _name in SCRIPTS:
    setattr(Shelf, "test_it_works_in_the_browser_" + _name.replace(".", "_").replace("-", "_"), lambda self, name=_name: self.works(name))


if __name__ == "__main__":
    unittest.main()
