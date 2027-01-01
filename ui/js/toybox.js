// What all toys use: colours, chance, sparks and cell pictures.
import { state } from "./state.js";

export const COLOURS = ["#d8412f", "#eab021", "#3f9b6c", "#62b5e0", "#4668d6", "#a05cb8", "#f09aa6"];
export const between = (a, b) => a + Math.random() * (b - a), any = (list) => list[Math.floor(Math.random() * list.length)];
export const disc = (pen, x, y, r) => { pen.beginPath(); pen.arc(x, y, r, 0, 6.2832); pen.fill(); };

const INKS = [[0, 216, 65, 47], [38, 232, 135, 44], [70, 234, 184, 60], [120, 111, 163, 92], [165, 47, 143, 118], [205, 98, 181, 224], [240, 70, 104, 214], [285, 146, 88, 176], [325, 224, 122, 150], [360, 216, 65, 47]];
/** A colour from the round of inks, 0 to 360 like a hue, but with the unevenness of printed paint and no neon. light: 62 is as printed, more is paler. */
export function ink(turn, light = 62, full = 70) {
  const t = ((turn % 360) + 360) % 360, k = INKS.findIndex((c) => c[0] > t), a = INKS[k - 1], b = INKS[k], u = (t - a[0]) / (b[0] - a[0]), to = light > 62 ? 255 : 0, by = Math.min(1, light > 62 ? (light - 62) / 38 : (62 - light) / 62), dull = Math.max(0, 1 - full / 55);
  const c = [1, 2, 3].map((i) => a[i] + (b[i] - a[i]) * u), grey = (c[0] + c[1] + c[2]) / 3;
  return `rgb(${c.map((v) => { const x = v + (grey - v) * dull; return Math.round(x + (to - x) * by); }).join(" ")})`;
}
const looks = new Map();
/** A round thing with light on it: bright where the lamp is, darker round the edge, and a little light back from the floor. Painted once for each colour. */
export function ball(pen, x, y, r, colour) {
  const small = r < 11, key = `${colour}${small}`; let look = looks.get(key);
  if (!look) {
    if (looks.size > 120) looks.clear();
    const size = small ? 40 : 160, m = size / 2, R = m - 1; look = document.createElement("canvas"); look.width = look.height = size;
    const p = look.getContext("2d"), layer = (x0, y0, r0, r1, stops) => { const g = p.createRadialGradient(m + x0 * R, m + y0 * R, r0 * R, m + x0 * R, m + y0 * R, r1 * R); for (const [at, c] of stops) g.addColorStop(at, c); p.fillStyle = g; p.fillRect(0, 0, size, size); };
    p.fillStyle = colour; disc(p, m, m, R); p.globalCompositeOperation = "source-atop";
    layer(-0.3, -0.38, 0, 1.5, [[0, "rgb(255 255 255 / .34)"], [0.36, "rgb(255 255 255 / 0)"], [0.62, "rgb(10 8 24 / .12)"], [1, "rgb(10 8 24 / .62)"]]);
    layer(0.34, 0.62, 0, 0.62, [[0, "rgb(255 240 220 / .2)"], [1, "rgb(255 240 220 / 0)"]]);
    if (!small) layer(-0.36, -0.45, 0, 0.2, [[0, "rgb(255 255 255 / .85)"], [0.45, "rgb(255 255 255 / .5)"], [1, "rgb(255 255 255 / 0)"]]);
    looks.set(key, look);
  }
  pen.drawImage(look, x - r, y - r, r * 2, r * 2);
}
let lamp = null;
/** Only the light and the shade of a round thing, without its colour, to lay over something else. */
export function light() {
  if (lamp) return lamp;
  lamp = document.createElement("canvas"); lamp.width = lamp.height = 128; const p = lamp.getContext("2d");
  for (const [x, y, far, stops] of [[44, 38, 100, [[0, "rgb(255 255 255 / .4)"], [0.42, "rgb(255 255 255 / 0)"], [0.6, "rgb(10 8 24 / .08)"], [1, "rgb(10 8 24 / .5)"]]], [44, 38, 17, [[0, "rgb(255 255 255 / .6)"], [1, "rgb(255 255 255 / 0)"]]]]) { const g = p.createRadialGradient(x, y, 0, x, y, far); for (const [at, c] of stops) g.addColorStop(at, c); p.fillStyle = g; p.fillRect(0, 0, 128, 128); }
  return lamp;
}
/** The tail behind something quick, thin at the end. trail: x and y in turns, the oldest first. */
export function streak(pen, trail, r, colour, strong = 0.5) {
  const n = trail.length / 2; if (n < 3) return;
  pen.fillStyle = colour; const before = pen.globalAlpha;
  for (const part of [1, 0.62, 0.32]) {
    const first = Math.floor(n * (1 - part)), many = n - 1 - first; if (many < 2) continue;
    const side = (i, s) => { const a = Math.max(first, i - 1), b = Math.min(n - 1, i + 1), dx = trail[b * 2] - trail[a * 2], dy = trail[b * 2 + 1] - trail[a * 2 + 1], far = Math.hypot(dx, dy) || 1, wide = r * 0.92 * ((i - first) / many) ** 0.8 * s; pen.lineTo(trail[i * 2] - dy / far * wide, trail[i * 2 + 1] + dx / far * wide); };
    pen.globalAlpha = strong / 3; pen.beginPath(); for (let i = first; i < n; i++) side(i, 1); for (let i = n - 1; i >= first; i--) side(i, -1); pen.fill();
  }
  pen.globalAlpha = before;
}

/** Sparks and pieces that fly off. Every toy has some. */
export function sparks() {
  let all = [];
  return {
    add(x, y, colour, n, speed, size = 2.4) { for (let i = 0; i < n && all.length < 260; i++) { const a = between(0, 6.28), v = speed * between(0.25, 1); all.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1, fade: between(0.8, 1.9), size: size * between(0.6, 1.3), colour }); } },
    draw(pen, dt) {
      all = all.filter((s) => (s.life -= dt * s.fade) > 0);
      pen.lineCap = "round"; for (const s of all) { s.vy += 420 * dt; s.x += s.vx * dt; s.y += s.vy * dt; const long = Math.min(0.03, s.size * 3.2 / (Math.hypot(s.vx, s.vy) + 1)); pen.globalAlpha = Math.min(1, s.life * 1.6); pen.strokeStyle = s.colour; pen.lineWidth = Math.max(0.3, s.size * 1.15 * s.life); pen.beginPath(); pen.moveTo(s.x - s.vx * long, s.y - s.vy * long); pen.lineTo(s.x, s.y); pen.stroke(); }
      pen.globalAlpha = 1;
    },
  };
}

/** A small picture made of cells, shown big. paint(i) gives [red, green, blue, alpha] for each cell. */
export function cells(cols, rows) {
  const canvas = document.createElement("canvas"); canvas.width = cols; canvas.height = rows;
  const small = canvas.getContext("2d"), image = small.createImageData(cols, rows);
  return { data: image.data,
    fresh() { small.putImageData(image, 0, 0); }, lay(pen, w, tall) { pen.drawImage(canvas, -w / 2, -tall / 2, w, tall); },      // in two steps, for a big one that does not change with every frame
    draw(pen, w, tall, smooth) { small.putImageData(image, 0, 0); pen.imageSmoothingEnabled = smooth; pen.drawImage(canvas, -w / 2, -tall / 2, w, tall); pen.imageSmoothingEnabled = true; } };
}
export const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

/** The model needs the graphics chip too. When the pictures come too slowly, the next ones are drawn a bit less finely. Give it the time of each frame and the size, it answers with the sharpness. A big picture never gets more than 1.1 million dots: MEASURED with tests/toys_gpu.py, dots times pictures per second is what costs the graphics chip, and no toy may use more than 5% of it. A toy with slow: true gets 30 pictures a second on purpose, and may ask for more dots. */
function saving() {
  const levels = [1.5, 1.2, 1, 0.8]; let level = 0, last = 0, slow = 0;
  return (time, w, tall, toy) => { const took = time - last; last = time; if (took > 0 && took < 200) slow += (took - slow) * 0.03; if (slow > (toy?.slow ? 48 : 25) && level < levels.length - 1) { level++; slow = toy?.slow ? 33 : 16; } return Math.min(levels[level], devicePixelRatio || 1, Math.sqrt((toy?.dots || 1.1e6) / (w * tall || 1))); };
}

/** The games that count something, and what. */
const COUNTS = { portal: "rooms in one go", clicker: "acorns", patience: "wins in a row", pinball: "points", pegshooter: "points", run: "acorns", stack: "floors", tetris: "lines", sandtetris: "grains", chain: "%", merge: "points", slice: "points", hole: "points", bricks: "bricks in a row", swing: "levels in a row", space: "points", match: "points", hands: "wins in a row", blackjack: "chips", poker: "chips", lastleaf: "wins in a row", pool: "wins in a row", curldle: "words in a row", mahjong: "boards cleared", hedgehogs: "gardens cleared", cupboard: "cupboards in one go", golf: "strokes for nine holes", guard: "waves", slingshot: "levels in a row", pins: "levels in a row", curllion: "points" };
const LOW = ["golf"];                                             // fewer is better there
/** The best that the person has reached in a game. A toy only offers what was played by hand from the start: what it reaches by itself is never kept. In private mode nothing is kept either. */
export function scores(name) {
  const key = `toy-${name === "run" ? "acornrun" : name}`; let best = 0;
  try { best = Number(localStorage.getItem(key)) || 0; } catch { /* then it starts at nothing */ }
  return {
    get best() { return best; },
    /** Says whether it is a new best. */
    offer(score) { if (LOW.includes(name) ? best && score >= best : !(score > best)) return false; best = score; if (!state.private) try { localStorage.setItem(key, String(score)); } catch { /* it is only a score */ } return true; },
  };
}
export const bestOf = (name) => { const best = COUNTS[name] ? scores(name).best : 0; return best ? `Your best: ${best.toLocaleString("en")}${COUNTS[name] === "%" ? "%" : ` ${best === 1 ? COUNTS[name].replace(/^(\w+)s\b/, "$1") : COUNTS[name]}`}` : ""; };

/** Performance mode: as many pictures a second as the screen shows, and every dot of it. Without a choice it is on for a computer with a graphics card of its own.
 * free: the Toys section is open and nothing else runs. Then every computer gets the best, whatever is chosen. */
export const power = {
  usual: false, free: false,
  get best() { return this.free || this.on; },
  get on() { try { const said = localStorage.getItem("toys-power"); return said === null ? this.usual : said === "1"; } catch { return this.usual; } },
  flip() { try { localStorage.setItem("toys-power", this.on ? "0" : "1"); } catch { this.usual = !this.usual; } return this.on; },
  /** Milliseconds that have to pass before the next picture. busy: a model works, and it needs the graphics chip too. */
  wait(toy, busy) { return this.best ? (busy ? 14 : 3) : toy?.slow || busy ? 30 : 14; },
};
let quickest = 1000;                                             // the time between two pictures that this screen can do
/** Only when a powerful computer cannot keep up either, the pictures get less sharp. At most as many dots as a 4K screen has. */
function full() {
  const levels = [2, 1.5, 1.2, 1, 0.8]; let level = 0, last = 0, usual = 0, seen = 0;
  return (time, w, tall) => {
    const took = time - last; last = time;
    if (took > 0 && took < 200) { usual = usual ? usual + (took - usual) * 0.03 : took; if (++seen > 40) quickest = Math.min(quickest, usual); }
    if (seen > 90 && usual > Math.max(power.free ? 22 : 12, quickest * 1.7) && level < levels.length - 1) { level++; seen = 0; usual = 0; }
    return Math.min(levels[level], devicePixelRatio || 1, Math.sqrt(8.3e6 / (w * tall || 1)));
  };
}
export function pace() { const [a, b] = [saving(), full()]; return (time, w, tall, toy) => (power.best ? b : a)(time, w, tall, toy); }

/** For toys with many long lines: the processor paints them, and only the finished picture goes to the graphics chip. MEASURED: such lines took 300 to 380 MB of graphics memory, this way it is 70 to 90 MB, and faster too. fine below 1 paints fewer dots. */
export const inked = (make, fine = 1) => (w, tall) => {
  const toy = make(w, tall), canvas = document.createElement("canvas"), ink = canvas.getContext("2d", { willReadFrequently: true }), draw = toy.frame.bind(toy);
  toy.frame = (pen, dt, seen) => {
    if (!(pen.canvas instanceof HTMLCanvasElement)) return draw(pen, dt, seen);          // fast forward draws nothing
    const sharp = pen.getTransform().a * fine, wide = Math.round(w * sharp), high = Math.round(tall * sharp);
    if (canvas.width !== wide || canvas.height !== high) { canvas.width = wide; canvas.height = high; }
    ink.setTransform(sharp, 0, 0, sharp, wide / 2, high / 2); ink.clearRect(-w / 2, -tall / 2, w, tall); draw(ink, dt, seen); pen.drawImage(canvas, -w / 2, -tall / 2, w, tall);
  };
  return toy;
};

const nothing = () => {}, shine = { addColorStop: nothing }, blank = new Proxy({}, { get: (own, name) => (name in own ? own[name] : name === "getTransform" ? () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }) : name === "measureText" ? () => ({ width: 0 }) : /^create/.test(String(name)) ? () => shine : nothing), set: (own, name, value) => { own[name] = value; return true; } });
/** Lets a toy live a few extra steps without drawing them, for fast forward. Stops after 9 ms, so that it never gets slow instead. */
/** A toy whose size follows from its height would be cut at the sides of an upright phone. It gets a stage that is at most `most` times as high as wide, in the middle. film: nothing is drawn outside of it. */
export const narrow = (make, most, film = false) => (w, tall) => {
  const high = Math.min(tall, w * most), toy = make(w, high); if (!film || high === tall) return toy;
  const draw = toy.frame; toy.frame = (pen, dt, seen) => { pen.save(); pen.beginPath(); pen.rect(-w / 2, -high / 2, w, high); pen.clip(); draw.call(toy, pen, dt, seen); pen.restore(); }; return toy;
};
export function hurry(toy, times, dt, seen) { const until = performance.now() + 9; for (let k = 1; k < times && performance.now() < until; k++) toy.frame(blank, dt, seen); }
export const SPEEDS = [1, 2, 4, 8];

/** The size a toy was made for. When the window gets another size, a toy that nobody has touched is made anew, to fill it.
 * One that somebody plays with goes on where it was, only bigger or smaller: nobody loses a game by making the window bigger. */
export function seat() {
  let wide = 0, high = 0, touched = false;
  return {
    size: 1,
    fresh() { wide = high = 0; touched = false; this.size = 1; },
    touch() { touched = true; },
    /** Does the toy have to be made anew? */
    stale(w, tall) {
      if (wide && (touched || Math.abs(wide - w) <= 60 && Math.abs(high - tall) <= 60)) { this.size = Math.min(w / wide, tall / high); return false; }
      wide = w; high = tall; this.size = 1; return true;
    },
    /** Puts the pen in the middle, and lets nothing be painted beside the toy. */
    ready(pen, ratio, w, tall) { const s = ratio * this.size; pen.setTransform(ratio, 0, 0, ratio, w / 2 * ratio, tall / 2 * ratio); pen.clearRect(-w / 2, -tall / 2, w, tall); pen.setTransform(s, 0, 0, s, w / 2 * ratio, tall / 2 * ratio); pen.save(); if (this.size !== 1) { pen.beginPath(); pen.rect(-wide / 2, -high / 2, wide, high); pen.clip(); } },
  };
}

/** Toys that only speed up do so with the right button, so that a click never does two things. A finger has one way to hold, so it does it too. */
export const rushing = (mouse) => Boolean(mouse?.right || (mouse?.touch && mouse.down));
/** Tells a toy about the mouse. The left button pokes and holds, the right one calls the toy's own second(), if it has one, also while the left one is held.
 * set gets { x, y, down, right, touch }, or null when the mouse has left or the finger is up. */
export function listen(canvas, place, set, toy, first = () => {}) {
  const at = (event) => ({ ...place(event), down: Boolean(event.buttons & 1), right: Boolean(event.buttons & 2), touch: Boolean(event.pointerType) && event.pointerType !== "mouse" });
  const press = (event) => { const m = { ...at(event), down: true }; set(m); first(); toy()?.poke?.(m.x, m.y); };
  canvas.addEventListener("pointermove", (event) => set(at(event)));
  canvas.addEventListener("pointerleave", () => set(null));
  canvas.addEventListener("pointerdown", (event) => { canvas.setPointerCapture(event.pointerId); if (event.pointerType !== "mouse") press(event); });
  canvas.addEventListener("pointerup", (event) => { if (event.pointerType !== "mouse") set(at(event)); });
  canvas.addEventListener("mousedown", (event) => { if (event.button === 0) press(event); else if (event.button === 2) { const m = at(event); set(m); first(); toy()?.second?.(m.x, m.y); } });      // a pointer event only comes for the first button, a mouse event for each
  canvas.addEventListener("mouseup", (event) => set(at(event)));
}
