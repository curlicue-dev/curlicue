"""Browser libraries kept on disk. A page that loads lib/<file> gets a copy in its own project, so it works offline and anywhere."""
import re
import shutil

import config

SHELF = config.APPS_DIR / "web-libraries"
KITS = config.PROJECT_DIR / "harness" / "kits"                # libraries made for this agent
FOLDER = "lib"
# file: (words that ask for it, one line for the planner, short guide for whoever writes code and tests)
LIBRARIES = {
    "three.min.js": (r"three\.?js|\bTHREE\b|\b3-?d\b", "Three.js, for 3D scenes and games. Global THREE", """THREE (version 0.170) is a global. Everything is on it: new THREE.Scene(), new THREE.PerspectiveCamera(60, width / height, 0.1, 1000).
- const renderer = new THREE.WebGLRenderer({ antialias: true }); renderer.setSize(width, height); document.body.appendChild(renderer.domElement);
- const cube = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color: 0x3399ff })); scene.add(cube);
- MeshStandardMaterial is black without light: add new THREE.HemisphereLight(0xffffff, 0x444444, 2) and a THREE.DirectionalLight(0xffffff, 2) with its position set.
- Move things by the time that passed (const clock = new THREE.Clock(); clock.getDelta()), then renderer.render(scene, camera) inside requestAnimationFrame.
- There is no OrbitControls, GLTFLoader, FontLoader or any other add-on. Do not use them. Build shapes from Box, Sphere, Cylinder, Cone, Torus and Plane geometry."""),
    "cannon.min.js": (r"cannon|3-?d physics", "cannon-es, for physics in 3D, together with Three.js. Global CANNON", """CANNON is a global. const world = new CANNON.World({ gravity: new CANNON.Vec3(0, -9.82, 0) });
- const body = new CANNON.Body({ mass: 1, shape: new CANNON.Sphere(0.5), position: new CANNON.Vec3(0, 5, 0) }); world.addBody(body); mass 0 never moves.
- new CANNON.Box(new CANNON.Vec3(x, y, z)) takes HALF the size of the Three.js box.
- A floor: mass 0, new CANNON.Plane(), body.quaternion.setFromEuler(-Math.PI / 2, 0, 0).
- Each frame: world.step(1 / 60, delta, 3); mesh.position.copy(body.position); mesh.quaternion.copy(body.quaternion);"""),
    "phaser.min.js": (r"phaser", "Phaser 3, for bigger 2D games with sprites, animation and simple physics. Global Phaser", """Phaser (version 3.90) is a global. new Phaser.Game({ type: Phaser.CANVAS, width: 800, height: 560, parent: 'game', physics: { default: 'arcade', arcade: { gravity: { y: 0 } } }, scene: [MainScene] });
- class MainScene extends Phaser.Scene { constructor() { super('main'); } preload() {} create() {} update(time, delta) {} }
- No picture files needed: in create, const g = this.make.graphics({ add: false }); g.fillStyle(0xffcc00).fillCircle(16, 16, 16); g.generateTexture('ball', 32, 32); then this.physics.add.sprite(100, 100, 'ball').
- Keys: this.cursors = this.input.keyboard.createCursorKeys(); in update: if (this.cursors.left.isDown) sprite.setVelocityX(-200);
- this.physics.add.collider(a, b), this.physics.add.overlap(a, b, (a, b) => {...}), this.add.text(16, 16, 'Score: 0', { fontSize: '24px' }), this.scene.restart().
- Keep the game in a global (const game = new Phaser.Game(...)) and the rules in their own file, so tests can reach them."""),
    "bounce.js": (r"bounc|\bballs?\b.*\b(ring|circle|gate|escape|fight|weapon|arena|square)|satisfying|marbles?\b.*\brac", "Bounce, for 2D simulations to watch: balls in turning rings with gates, balls that fight with weapons, marble runs. Global Bounce", """Bounce is a global. It does all physics and drawing, so never write your own. Speeds are pixels a second, angles radians, y goes down.
- const world = new Bounce.World({ width: 720, height: 720, gravity: 500, bounce: 1, seed: 1 }); gravity 0 for a view from above. Only what lies between 0 and width, 0 and height can be seen: with rings around the middle, the biggest radius stays below half the width. world.time is the seconds since the start. world.random() gives 0 to 1 and repeats for the same seed.
- world.addBall({ x, y, vx, vy, radius: 14, color, name, speed }) returns the ball. speed keeps it at that speed for ever. Read or change ball.x, ball.vx, ball.radius, ball.color at any time.
- world.addRing({ x, y, radius: 250, thickness: 8, gap: 0.6, angle, spin: 0.8, color }): a turning ring, gap is the size of its gate. Several rings around the same middle are fine.
- world.addWall(x1, y1, x2, y2), world.addBox(left, top, right, bottom), world.addPeg(x, y, radius), a turning wall: addWall(x1, y1, x2, y2, { spin: 2 }), world.remove(anything), world.shatter(ring) (breaks it in pieces and takes it away; this never causes an event, so it is safe inside one), world.burst(x, y, color, number).
- Fighters: addBall({ ..., speed: 260, health: 100, weapon: { kind: 'sword', length: 46, spin: 4, damage: 5, push: 180 } }). Kinds: sword, spear, hammer, and bow, which shoots if it has every: 1 (seconds) and shotSpeed: 420.
- After an escape the ball flies on by itself into the next ring around it. A ball never has to be put back. Good to watch: gravity 300 to 800 without speed, or gravity 0 with speed 400 or more. A slow ball without gravity can stay in one ring for minutes.
- Events: world.on('hit', (a, b) => {}), 'wall' (ball, wall), 'ring' (ball, ring), 'escape' (ball, ring), 'strike' (owner, target, damage), 'clash' (a, b), 'out' (ball, by). For your own rules: 'tick' (seconds) in every tiny step, and 'draw' (ctx) to paint behind the balls.
- A course longer than the screen: change world.camera.y while it runs, for example to follow the first ball.
- Show it: world.run(canvas, () => { /* every frame, for texts on the page */ }); world.paused = true; world.pace = 2; world.stop() before you make a new world for a restart.
- Sound: Bounce.note(Bounce.scale(step), 0.12); steps 0, 1, 2... go up a nice scale. Bounce.muted = true.
- Film it: const film = Bounce.record(canvas) in a click handler, later const blob = await film.stop(); then save it through a link with URL.createObjectURL(blob) and download.
- In a test, use the page's OWN world, never a new one, or you only test Bounce: world.paused = true; then move time on with world.step(0.1) (at most 60). To test the page's answer to an event, make it happen: world.tell('escape', ball, ring); then look at world.rings.length and at the texts on the page."""),
    "play.js": (r"\barcade\b|\bdodg|\bcatch(?:ing)? (?:the )?fall|\bshoot(?:er|ing|\s+\w+)?\b.*\bgame|\bgame\b.*\bshoot|flappy|\bpong\b|\bbreakout\b|play\.js", "Play, for small 2D action games on a canvas (dodge, catch, shoot, jump). Does the loop, keys, mouse, start and game-over screens, best score and sounds. Global Play", """Play is a global. It already does the loop, the keys, the mouse, the start, pause and game-over screens, the score line, the saved best score and the sounds, so never write those yourself. If the page must show a score of its own, say board: false, or it stands there twice.
- Time goes on in a game: take away what leaves the field and what was hit, together with the shot that hit it. After a hit, protect the player for a second, or one touch costs every life.
- One file is enough: const game = new Play.Game({ width: 800, height: 560, title: 'Rock dodge', help: 'Arrow keys to move', start(g) {}, update(g, seconds) {}, draw(g, ctx) {}, press(g, key) {}, tap(g, x, y) {} }); game.run('#game'); where #game is a canvas on the page.
- start(g): make everything new, for example g.player = { x: 400, y: 500, r: 16 }; g.rocks = []; It runs at the first start and at every restart. Score and time are set to 0 for you.
- update(g, seconds): move things by speed * seconds. Speeds are pixels a SECOND: 60 is slow, 150 to 250 is normal, 400 is fast. At 10 a thing needs a minute to cross the screen, which is no game. Good to play: a thing crosses the screen in 2 to 6 seconds, and a new one comes every 0.4 to 1.2 seconds. g.key('left') is true while it is held (left, right, up, down, space, or a letter; WASD counts as arrows). g.mouse.x, g.mouse.y, g.mouse.down. g.time is the seconds played.
- draw(g, ctx): paint your things. The background, score, best score and messages are painted for you. g.text(words, x, y, size, color) writes text.
- press(g, key) runs once for each key press, tap(g, x, y) once for each click. P, Escape and M are taken.
- g.score += 1; g.end() when the player loses, g.end(true) for a win. g.state is 'ready', 'playing', 'paused' or 'over'. g.save(key, value) and g.load(key, otherwise) keep other things.
- Play.touch(a, b): do two things touch? Circles are { x, y, r } around the middle, boxes { x, y, w, h } from the top left corner. Also Play.random(from, to), Play.whole(from, to), Play.pick(list), Play.shuffle(list), Play.clamp(value, low, high).
- Play.sound('coin'), also click, jump, hit, shoot, win, lose. g.burst(x, y, color, number) makes sparks, g.shake(10) shakes the picture.
- g is only the name of the game inside these functions. Everywhere else it is the global game. Never call its start, update or tap yourself: game.begin() starts a new game and calls start, game.step(seconds) adds to game.time and calls update many times, game.point(x, y) is a click and calls tap.
- In a test, use the page's OWN game, never a new one: game.begin(); then set things such as game.player.x, call game.step(0.1) (at most 60), and look at game.score and game.state. game.keyDown('ArrowLeft') holds a key, game.held.clear() lets go."""),
    "matter.min.js": (r"matter\.?js|\bmatter\b(?=.*physics)|2-?d physics", "Matter.js, for real 2D physics: stacking, bouncing, ropes. Global Matter", """Matter (version 0.20) is a global. const { Engine, Render, Runner, Bodies, Body, Composite, Events } = Matter;
- const engine = Engine.create(); const box = Bodies.rectangle(x, y, width, height, { restitution: 0.5 }); x and y are the MIDDLE. Composite.add(engine.world, [box]);
- Walls and floors: { isStatic: true }.
- To draw: Render.run(Render.create({ element: document.body, engine, options: { width: 800, height: 600, wireframes: false } })); Runner.run(Runner.create(), engine);
- In a test, move time on yourself: for (let i = 0; i < 60; i++) Engine.update(engine, 1000 / 60);"""),
    "tone.min.js": (r"tone\.?js|\bTone\b|music|melod|synth|piano|drum|sound|audio", "Tone.js, for music and sound effects made in code. Global Tone", """Tone (version 15) is a global. No sound files are needed.
- Browsers only allow sound after a click or key: call await Tone.start() inside the first click or keydown handler, before any sound.
- const synth = new Tone.Synth().toDestination(); synth.triggerAttackRelease('C4', '8n'); Several notes at once: new Tone.PolySynth(Tone.Synth).toDestination().
- Noises: new Tone.NoiseSynth().toDestination().triggerAttackRelease('16n'), drums: new Tone.MembraneSynth().toDestination().triggerAttackRelease('C1', '8n').
- Loops: new Tone.Sequence((time, note) => synth.triggerAttackRelease(note, '8n', time), ['C4', 'E4'], '4n').start(0); then Tone.getTransport().start() and .stop().
- Two sounds of one synth must not start at the same moment. Sound cannot be heard in a test, so test the notes and the rules, not the sound. Always give the page a mute button."""),
    "chart.min.js": (r"chart\.?js|\bcharts?\b|\bgraphs?\b|dashboard", "Chart.js, for charts. Global Chart", """Chart (version 4) is a global. const chart = new Chart(document.getElementById('chart'), { type: 'bar', data: { labels: ['A', 'B'], datasets: [{ label: 'Sales', data: [3, 5] }] }, options: { responsive: true, maintainAspectRatio: false, animation: false } });
- Put the canvas in a div with position: relative and a fixed height.
- To change data: chart.data.datasets[0].data = [...]; chart.update(); Never make a second chart on the same canvas without chart.destroy() first."""),
    "look.css": (r"look\.css", "Look, a stylesheet that makes plain HTML look good: websites, tools, lists, dashboards. Every new web page links it before its own style.css", """Look is a finished stylesheet. Write <link rel="stylesheet" href="lib/look.css"> in the head, before style.css. It already styles everything: text, buttons, links, forms, tables, lists. So write good HTML, and put into style.css only what is special here, often just a few lines. Never set fonts, colours, buttons or inputs again.
- Theme: <html lang="en" data-look="warm">. Others: fresh (green, clear), bold (violet, lively), paper (white, quiet), night (dark, good for games and timers). The colours of a theme go well together. Only if the user names a colour, set it in style.css with :root { --accent: ...; }.
- A website: <header><strong>Name</strong><nav><a href="#menu">Menu</a></nav></header>, then <section class="hero"><div class="pic">🥐</div><h1>...</h1><p>...</p><a class="button" href="#contact">...</a></section>, then <main> with <section id="menu"><h2>...</h2><div class="cards"><article><div class="pic">🍞</div><h3>...</h3><p>...</p><p class="price">...</p></article>...</div></section>, then <footer>.
- class="pic" with one fitting emoji stands for a picture. Use it in the hero and in cards, so that the page is never only text.
- <div class="two"> puts two parts side by side, class="card" is a box. Opening hours and the like go into a <table>, numbers in it into <td class="number">.
- A tool, list or small game, never a website: everything in <main class="app"> (class="app wide" for more room), <div class="stage"> centres the main thing, class="big" is a huge number, <div class="numbers"><div><b>5</b>rounds</div></div> shows figures, <div class="row"> puts things in a line, <ul class="list"> for entries (class="grow" on the text, class="done" when done), <p class="empty"> when there is nothing yet.
- Buttons: <button>, class="second" for the less important one, class="danger" to delete. Forms: <label>Name<input id="name"></label>, a message in <span class="error"> right after the input, and class="wrong" on the input."""),
}


def look(files, text=""):
    """What to add to the text of a step that makes a new page, so that it gets the stylesheet even if the plan forgot it. MEASURED: without it, three pages out of three were called plain or bare."""
    return f"{FOLDER}/look.css" if any(f.endswith(".html") for f in files) and f"{FOLDER}/look.css" not in text else ""


def source(name):
    return KITS / name if (KITS / name).exists() else SHELF / name


def ready():
    return [name for name in LIBRARIES if source(name).exists()]


def is_one(path):
    """True for a library's own file, such as lib/three.min.js."""
    folder, _, name = str(path).replace("\\", "/").removeprefix("./").rpartition("/")
    return folder == FOLDER and name in LIBRARIES


def for_planner():
    rows = [f"  - {FOLDER}/{name}: {LIBRARIES[name][1]}" for name in ready()]
    return "- Libraries for web pages, ready to use offline. A page loads one with <script src=\"" + FOLDER + "/...\"></script> before its own scripts (look.css with <link rel=\"stylesheet\">), and the file is then there by itself. " \
           "Name it in goal and interface, never in files. Use a script only if the request needs it: simple games are better without. Look is for every page.\n" + "\n".join(rows) if rows else ""


def used(text):
    """The libraries that this plan, page or request really names."""
    return [name for name in ready() if f"{FOLDER}/{name}" in text]


def fitting(text):
    """The libraries that a request seems to want."""
    return [name for name in ready() if name != "look.css" and re.search(LIBRARIES[name][0], text, re.I)]


def guide(text):
    names = used(text)
    return "LIBRARIES (already in the project, never read, change or write these files)\n" + "\n".join(f"{FOLDER}/{n}: {LIBRARIES[n][2]}" for n in names) if names else ""


OWN = {"bounce.js": r"new\s+Bounce\.World\b", "play.js": r"new\s+Play\.Game\b", "phaser.min.js": r"new\s+Phaser\.Game\b"}


def tests_only_itself(blocks, text):
    """The tests that make a world of their own, and so check the library and not the page. blocks: {test name: its code}."""
    return [name for name, code in blocks.items() if any(re.search(OWN[n], code) for n in used(text) if n in OWN)]


def for_request(text):
    """What planning has to know about the libraries that fit a request. MEASURED: with only the one line, the planner wrote "I don't have the source of Bounce" and planned its own physics."""
    named = sorted(fitting(text), key=lambda n: n.split(".")[0] not in text.lower())[:2]
    if not named:
        return ""
    return ("LIBRARIES THAT FIT THIS REQUEST (real and ready, use one only if it helps)\n" + "\n".join(f"{FOLDER}/{n}: {LIBRARIES[n][2]}" for n in named) +
            "\nWhat a library already does is never planned, written or tested again: no own physics, loop, collisions or drawing where the library has them. This wins over the rule about a separate file with rules: "
            "for something small that a library mostly does by itself, plan ONE step with index.html, style.css and one script, and only the user's own wishes in it. "
            f"Its interface says that the page loads the library (write {FOLDER}/ and the file name), which globals the script has, for example world, and what the script adds with which calls of the library. "
            "Its 'must' uses the library's own way to move time on in a test, never real waiting, and never a value that the library decides.")


GLOBALS = {"three.min.js": "THREE", "cannon.min.js": "CANNON", "phaser.min.js": "Phaser", "bounce.js": "Bounce", "play.js": "Play", "matter.min.js": "Matter", "tone.min.js": "Tone", "chart.min.js": "Chart"}


def needed_by(space, files):
    """The project's copies of the libraries that these scripts use. A test that loads a script without its page needs them too."""
    text = ""
    for file in files:
        path = space.root / file
        if path.is_file():
            text += path.read_text("utf-8", "replace")
    return [f"{FOLDER}/{name}" for name, word in GLOBALS.items() if re.search(rf"\b{word}\.", text) and (space.root / FOLDER / name).is_file() and f"{FOLDER}/{name}" not in files]


def supply(space, text=""):
    """Puts the libraries that the pages load into the project. Returns the new ones."""
    for file in sorted(space.root.glob("*.html")) + sorted(space.root.glob("*/*.html")):
        if file.stat().st_size < 500_000:
            text += file.read_text("utf-8", "replace")
    new = []
    for name in used(text):
        target = space.resolve(f"{FOLDER}/{name}")
        if not target.exists():
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(source(name), target)
            new.append(name)
    return new
