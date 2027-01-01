// Plays a finished game that is made with Play, a minute of its time in a moment, and says what is broken. FOUND by a real job: 47 green tests, and yet a missed enemy flew away for ever
// while the next wave waited for it, and one touch cost all three lives within 0.2 seconds. Every test had called update() once.
// names: the let, const and class names of the page, which are not on window. Answers a list of sentences.
async (names) => {
  const game = window.Play?.last; if (!game) return [];
  window.requestAnimationFrame = () => 0;              // from here on the game's time is ours
  Play.muted = true;
  const clean = document.body.appendChild(document.createElement("iframe")), usual = new Set(Object.getOwnPropertyNames(clean.contentWindow)); clean.remove();
  const own = Object.getOwnPropertyNames(window).filter((n) => !usual.has(n) && n !== "Play"), KIT = new Set(["held", "sparks", "mouse", "canvas", "ctx"]);
  const reach = (name) => { try { return (0, eval)(name); } catch { return undefined; } }, plain = (v) => v && typeof v === "object" && !(v instanceof Node) && v !== window && !ArrayBuffer.isView(v) && !(v instanceof Set) && !(v instanceof Map);
  const placed = (v) => v && typeof v === "object" && typeof v.x === "number" && typeof v.y === "number", started = performance.now(), W = game.width, H = game.height, found = [];

  /** Where the game keeps its things: lists of something with x and y, and how many lives are left. */
  function look() {
    const seen = new Set(), lists = new Map(), lives = []; let count = 0;
    const walk = (v, path, deep) => {
      if (!plain(v) || seen.has(v) || ++count > 3000) return; seen.add(v);
      if (Array.isArray(v)) { if (v.length && v.every(placed)) lists.set(path, v); else if (deep < 4 && v.length < 60) v.forEach((x, i) => walk(x, `${path}[${i}]`, deep + 1)); return; }
      for (const key of Object.keys(v)) {
        if (v === game && KIT.has(key)) continue;
        let value; try { value = v[key]; } catch { continue; }
        if (/^(lives|lifes|hearts|leben)$/i.test(key) && typeof value === "number") lives.push([v, key]);
        else if (deep < 4) walk(value, path ? `${path}.${key}` : key, deep + 1);
      }
    };
    walk(game, "", 0);
    for (const name of [...names, ...own]) { const value = reach(name); if (/^(lives|lifes|hearts|leben)$/i.test(name) && typeof value === "number") lives.push([null, name]); else walk(value, name, 1); }
    return { lists, lives };
  }
  /** A real click: many games listen to the mouse themselves. Play hears it too. */
  const click = (x, y) => {
    const r = game.canvas.getBoundingClientRect(), at = { clientX: r.x + x / W * r.width, clientY: r.y + y / H * r.height, bubbles: true, cancelable: true, button: 0 }; let heard = false; const tap = game.tap;
    game.tap = (...rest) => { heard = true; return tap.apply(game, rest); };
    try { for (const kind of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) game.canvas.dispatchEvent(new (kind.startsWith("pointer") ? PointerEvent : MouseEvent)(kind, at)); } finally { game.tap = tap; }
    if (!heard) game.tap(game, x, y);
  };
  const livesNow = (lives) => lives.map(([where, key]) => (where ? where[key] : reach(key)));
  const beyond = (t) => Math.max(-t.x, t.x - W, -t.y, t.y - H), say = (text) => { if (!found.includes(text)) found.push(text); };
  const s = (n) => `${Math.round(n * 10) / 10} seconds`;

  let listener = ""; window.addEventListener("error", (e) => { listener ||= e.message; });      // what a listener of the page's own throws does not come back to the click
  for (const busy of [false, true]) {
    const how = busy ? "while shooting, clicking and moving left and right" : "without touching anything";
    game.held.clear(); game.state = "ready";
    try { game.begin(); } catch (error) { say(`Starting the game stops with an error: ${error.message}`); break; }
    let lives = look().lives, before = livesNow(lives), drops = [], last = new Map(), gone = new Map(), broken = false, ways = new Map(); const points = game.score;
    for (let n = 1; n <= 3600 && game.state === "playing" && performance.now() - started < 9000; n++) {
      const t = n / 60;
      try {
        if (busy) {
          const left = Math.floor(t / 1.5) % 2; game.held.delete(left ? "right" : "left"); game.held.add(left ? "left" : "right"); game.held.add("space");
          game.mouse.x = W * (0.5 + 0.45 * Math.sin(t)); game.mouse.y = H * 0.7;
          if (n % 15 === 0) game.press(game, "space"); if (n % 20 === 0) click(game.mouse.x, game.mouse.y * (n % 40 ? 1 : 0.5)); if (n % 90 === 1) game.press(game, left ? "left" : "right");
        }
        game.step(1 / 60); if (listener) throw new Error(listener);
        if (n % 60 === 0) { game.ctx.save(); game.draw(game, game.ctx); game.ctx.restore(); }
      } catch (error) { say(`After ${s(t)} of playing ${how}, the game stops with an error: ${error.message}`); broken = true; break; }
      const now = livesNow(lives);
      now.forEach((v, i) => { if (v < before[i]) drops.push([t, v, lives[i][1]]); }); before = now;
      const three = drops.length > 1 && drops.at(-1)[0] - drops.at(-2)[0] < 0.4;
      if (three) { say(`${drops.at(-1)[2]} goes down twice within ${s(Math.max(0.1, drops.at(-1)[0] - drops.at(-2)[0]))} (${how}). One touch counts again in every frame. After a hit, take away what hit the player, or protect the player for a second.`); drops = []; }
      if (n % 30) continue;
      const all = look(); if (!lives.length) { lives = all.lives; before = livesNow(lives); }
      if (!Number.isFinite(game.score)) { say(`After ${s(t)} of playing ${how}, the score is ${game.score}.`); broken = true; break; }
      let moves = false; const out = [];
      for (const [path, list] of all.lists) {
        const lost = list.find((v) => !Number.isFinite(v.x) || !Number.isFinite(v.y)); if (lost) { say(`After ${s(t)} of playing ${how}, something in ${path} is at x ${lost.x}, y ${lost.y}.`); broken = true; break; }
        let away = 0;
        for (const v of list) { const was = last.get(v), far = beyond(v) - Math.max(v.r || 0, v.w || v.width || 0, v.h || v.height || 0, v.size || 0, v.radius || 0); if (far <= 0) { if (was && (was.x !== v.x || was.y !== v.y)) moves = true; } else if (was && far > was.far) away++; last.set(v, { x: v.x, y: v.y, far });
          const w = ways.get(v); if (!w) ways.set(v, { path, since: t, until: t, way: 0, x: v.x, y: v.y }); else { w.way += Math.hypot(v.x - w.x, v.y - w.y); w.x = v.x; w.y = v.y; w.until = t; } }
        if (away === list.length) out.push(path);
      }
      if (broken) break;
      for (const path of [...gone.keys()]) if (moves || !out.includes(path)) gone.delete(path);
      if (!moves) for (const path of out) if (!gone.has(path)) gone.set(path, t);
      const stuck = [...gone].find(([, since]) => t - since >= 10);
      if (stuck) { const list = all.lists.get(stuck[0]), one = list[0]; say(`Playing ${how}, nothing happens any more after ${s(stuck[1])}: all that is left is ${list.length} in ${stuck[0]}, outside of the field and flying further away (x ${Math.round(one.x)}, y ${Math.round(one.y)}, the field is ${W} by ${H}). Take away what leaves the field, or bring it back, so that the game goes on.`); break; }
    }
    // FOUND by a real job: enemies that walk 1.2 pixels in a second. The first life was lost after ten minutes, and all tests were green
    if (!broken && !busy && !drops.length && game.score === points && game.state === "playing") {
      const foes = [...ways.values()].filter((w) => w.until - w.since >= 15 && /enem|monster|foe|creep|alien|zombie|invader|ghost|attack|asteroid|meteor|rock|obstacle|beetle|bug/i.test(w.path)), fast = Math.max(0, ...foes.map((w) => w.way / (w.until - w.since)));
      const cross = Math.max(W, H) / fast; if (fast > 0.05 && cross > 90) say(`The things in ${foes[0].path} move only ${Math.round(fast * 10) / 10} pixels in a second, so they need ${Math.round(cross / 60)} minutes for a field that is ${Math.max(W, H)} wide. In the first minute without touching anything, neither the score nor the lives change. The speed is probably meant per frame, or is far too small: 40 to 150 pixels in a second can be played. Tests that fix the old speed have to change too.`);
    }
    if (!broken && !busy && game.state === "over" && game.time < 1) say(`The game is over ${s(Math.max(0.1, game.time))} after the start, without touching anything.`);
    if (broken) break;
  }
  // The score line that Play draws, and one of the page's own beside it
  try {
    const words = [], real = game.ctx.fillText; game.held.clear(); game.state = "ready"; game.begin(); game.step(1 / 60);
    game.ctx.fillText = function (text, ...rest) { words.push(String(text)); return real.call(this, text, ...rest); };
    game.paint(); delete game.ctx.fillText;
    const page = (document.body.innerText || "").split("\n");
    for (const word of ["Score", "Best"]) if ([...words, ...page].filter((t) => new RegExp(`\\b${word}\\b\\W*\\d`, "i").test(t)).length > 1) { say(`The ${word.toLowerCase()} stands there twice: Play writes it at the top of the canvas, and the page writes its own. Keep one of them: either remove your own, or make the game with new Play.Game({ board: false, ... }).`); break; }
  } catch { /* said above already, if it matters */ }
  return found.slice(0, 4);
}
