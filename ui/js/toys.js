// Small physics toys on a canvas. make(w, tall) builds one; frame(pen, dt, {time, shape, mouse}) moves and draws it, with 0,0 in the middle.
// shape goes from 0 to 1 with the work that is done. mouse is {x, y, down} or null. poke(x, y) is a click.
import { h } from "./util.js";
import { any, between, COLOURS, disc, sparks, inked, ball, streak, narrow, rushing } from "./toybox.js";
import { sfx } from "./sound.js";
import { MORE } from "./more_toys.js";
import { SOOTHING } from "./soothing_toys.js";
import { ARCADE } from "./arcade_toys.js";
import { BRAINS } from "./brain_toys.js";
import { SORTS } from "./sort_toys.js";
import { WORLDS } from "./world_toys.js";
import { CLEVER } from "./clever_toys.js";
import { LIVELY } from "./lively_toys.js";
import { TOWNS } from "./town_toys.js";
import { HANDS } from "./hand_toys.js";
import { ROLLS } from "./roll_toys.js";
import { PARKS } from "./parking_toys.js";
import { SWINGS } from "./swing_toys.js";
import { WONDERS } from "./wonder_toys.js";
import { CLASSICS } from "./classic_toys.js";
import { SQUIRRELS } from "./squirrel_toys.js";
import { TABLES } from "./table_toys.js";
import { LITTLE } from "./little_toys.js";
import { CARDS } from "./card_toys.js";
import { PUZZLES } from "./puzzle_toys.js";
import { FIELDS } from "./field_toys.js";
import { FOREST } from "./forest_toys.js";
import { QUIET } from "./quiet_toys.js";
import { HOME } from "./home_toys.js";
import { OVALS } from "./oval_toys.js";
import { CLICKERS } from "./clicker_toy.js";
import { LOOPS } from "./loop_toy.js";
import { GOLF } from "./golf_toy.js";

const FIGURES = ["🦊", "🐙", "🚀", "🦋", "🍄", "🐢", "🐳", "🌵", "🦉", "🎈", "🐝", "🍉", "🦖", "🌻", "🐧", "🍩", "⛵", "🐸"];
export const pick = (list, not) => { const others = list.filter((x) => x !== not); return others[Math.floor(Math.random() * others.length)]; };

/** The coloured dots that make up an emoji, with places from -0.5 to 0.5. */
function dotsOf(figure, grid) {
  const canvas = h("canvas", { width: grid, height: grid }), pen = canvas.getContext("2d", { willReadFrequently: true });
  pen.font = `${grid * 0.78}px "Segoe UI Emoji", sans-serif`;
  pen.textAlign = "center"; pen.textBaseline = "middle";
  pen.fillText(figure, grid / 2, grid / 2 + grid * 0.04);
  const data = pen.getImageData(0, 0, grid, grid).data, dots = [];
  for (let y = 0; y < grid; y++) for (let x = 0; x < grid; x++) {
    const at = (y * grid + x) * 4;
    if (data[at + 3] > 120) dots.push({ tx: x / grid - 0.5, ty: y / grid - 0.5, colour: `rgb(${data[at]},${data[at + 1]},${data[at + 2]})` });
  }
  return dots;
}

/** Balls that bounce inside turning rings and break out through the gaps, one ring after the other. */
function ringToy(w, tall) {
  const big = tall * 0.47, r = tall * 0.028, bits = sparks(), balls = [];
  let rings = [], grown = 0, shake = 0;
  const build = () => { grown = 0; rings = Array.from({ length: 6 }, (_, i) => ({ r: big * (0.34 + i * 0.132), turn: between(0, 6.28), spin: between(0.7, 1.25) * (i % 2 ? -1 : 1), gap: Math.max(0.62, 1.15 - i * 0.1), colour: COLOURS[i % COLOURS.length], hot: 0 })); };
  const fresh = (x = 0, y = 0) => ({ x, y, vx: between(-1, 1) * tall * 0.6, vy: -tall * 0.6, colour: any(COLOURS), trail: [], level: 0 });
  build(); balls.push(fresh());
  return {
    frame(pen, dt, { mouse }) {
      grown = Math.min(1, grown + dt * 1.6); shake *= Math.exp(-dt * 7);
      if (!rings.length && balls.every((b) => Math.hypot(b.x, b.y) > big * 1.1)) { build(); balls.length = 0; balls.push(fresh()); }
      const steps = 3, h1 = dt / steps;
      for (let s = 0; s < steps; s++) {
        for (const ring of rings) ring.turn += ring.spin * h1;
        for (const b of balls) {
          b.vy += tall * 1.9 * h1;
          if (mouse) { const dx = mouse.x - b.x, dy = mouse.y - b.y, far = Math.hypot(dx, dy) + 30; b.vx += dx / far * tall * 2.2 * h1; b.vy += dy / far * tall * 2.2 * h1; }
          b.x += b.vx * h1; b.y += b.vy * h1;
          const ring = rings[0], far = Math.hypot(b.x, b.y);
          if (!ring || far + r < ring.r) continue;
          const nx = b.x / far, ny = b.y / far, out = b.vx * nx + b.vy * ny;
          let at = (Math.atan2(b.y, b.x) - ring.turn) % 6.2832; if (at < 0) at += 6.2832;
          if (at > 0.05 && at < ring.gap - 0.05) {               // through the gap: the ring falls apart
            if (far > ring.r + r * 0.4) {
              for (let a = ring.gap; a < 6.28; a += 0.13) bits.add(Math.cos(a + ring.turn) * ring.r, Math.sin(a + ring.turn) * ring.r, ring.colour, 1, tall * 0.75, tall * 0.014);
              sfx.smash(0.5); sfx.chime(12 - rings.length); rings.shift(); shake = tall * 0.02; b.colour = ring.colour;
              if (balls.length < 4) balls.push(fresh(b.x * 0.4, b.y * 0.4));
            }
            continue;
          }
          if (out > 0) {
            b.vx -= 2 * out * nx; b.vy -= 2 * out * ny;
            b.vx += -ny * ring.spin * tall * 0.07; b.vy += nx * ring.spin * tall * 0.07;           // the turning wall takes it along
            const speed = Math.hypot(b.vx, b.vy), want = Math.max(tall * 0.95, Math.min(tall * 1.75, speed)); b.vx *= want / speed; b.vy *= want / speed;
            ring.hot = 1; b.colour = any(COLOURS); sfx.tock(11 - rings.length + Math.floor(between(0, 3)), 0.35); bits.add(nx * ring.r, ny * ring.r, b.colour, 5, tall * 0.4);
          }
          b.x = nx * (ring.r - r); b.y = ny * (ring.r - r);
        }
      }
      for (let i = balls.length - 1; i >= 0; i--) if (balls.length > 1 && Math.hypot(balls[i].x, balls[i].y) > w) balls.splice(i, 1);
      pen.save(); pen.translate(between(-shake, shake), between(-shake, shake));
      pen.lineCap = "round";
      rings.forEach((ring, i) => {
        const size = ring.r * Math.min(1, Math.max(0, grown * 2 - i * 0.16)) ** 0.5;
        ring.hot *= Math.exp(-dt * 6);
        pen.strokeStyle = ring.colour; pen.globalAlpha = 0.55 + 0.45 * ring.hot; pen.lineWidth = tall * (0.013 + 0.012 * ring.hot);
        pen.beginPath(); pen.arc(0, 0, Math.max(1, size), ring.turn + ring.gap, ring.turn + 6.2832); pen.stroke();
      });
      for (const b of balls) {
        b.trail.push(b.x, b.y); if (b.trail.length > 36) b.trail.splice(0, 2);
        pen.globalAlpha = 1; streak(pen, b.trail, r, b.colour); ball(pen, b.x, b.y, r * 1.1, b.colour);
      }
      bits.draw(pen, dt); pen.restore();
    },
    poke(x, y) { sfx.whoosh(); bits.add(x, y, "#fff", 14, tall * 0.8); for (const b of balls) { const dx = b.x - x, dy = b.y - y, far = Math.hypot(dx, dy) + 10; b.vx += dx / far * tall * 1.1; b.vy += dy / far * tall * 1.1; } if (balls.length < 4) balls.push(fresh()); },
  };
}

/** Marbles that rattle down over pegs and pile up in a glass. When it is full the bottom opens. */
function marbleToy(w, tall) {
  const half = Math.min(w, tall * 1.7) / 2, r = tall * 0.031, floor = tall / 2 - 4, bits = sparks(), marbles = [], pegs = [], gap = tall * 0.155;
  for (let row = 0; row < 4; row++) for (let x = -half + gap * (row % 2 ? 0.95 : 0.45); x < half - r; x += gap) pegs.push({ x, y: -tall * 0.3 + row * gap * 0.72, hot: 0, colour: "#fff" });
  const most = Math.round(half * 2 / (r * 2) * 7.2);
  let next = 0, open = 0, age = 0;
  return {
    frame(pen, dt, { mouse }) {
      age += dt; next -= dt; if (open > 0) sfx.hold("rattle", 0.35, 900);
      if (open > 0) open -= dt;
      else if (marbles.length >= most) open = 1.5;
      else if (next < 0) { next = 0.085; marbles.push({ x: Math.sin(age * 1.3) * half * 0.8 + between(-3, 3), y: -tall / 2 - r, vx: Math.cos(age * 1.3) * half * 0.7, vy: tall * 0.4, colour: COLOURS[Math.floor(age * 0.9) % COLOURS.length] }); }
      const steps = 4, h1 = dt / steps;
      for (let s = 0; s < steps; s++) {
        for (const m of marbles) {
          m.vy += tall * 3.4 * h1; m.x += m.vx * h1; m.y += m.vy * h1;
          if (mouse) { const dx = m.x - mouse.x, dy = m.y - mouse.y, far = Math.hypot(dx, dy), reach = tall * 0.15; if (far < reach && far > 0) { m.vx += dx / far * (reach - far) * 130 * h1; m.vy += dy / far * (reach - far) * 130 * h1; } }
          for (const p of pegs) {
            const dx = m.x - p.x, dy = m.y - p.y, need = r * 1.45, d2 = dx * dx + dy * dy;
            if (d2 >= need * need || !d2) continue;
            const far = Math.sqrt(d2), nx = dx / far, ny = dy / far, into = m.vx * nx + m.vy * ny;
            m.x = p.x + nx * need; m.y = p.y + ny * need;
            if (into < 0) { m.vx -= 1.55 * into * nx; m.vy -= 1.55 * into * ny; if (into < -tall * 0.25) { p.hot = 1; p.colour = m.colour; sfx.tick(Math.round((1 - p.y / tall) * 5), 0.16); } }
          }
          if (Math.abs(m.x) > half - r && m.y < floor + r) { m.x = Math.sign(m.x) * (half - r); if (m.vx * m.x > 0) m.vx *= -0.5; }
          if (open <= 0 && m.y > floor - r && m.y < floor + r * 2) { m.y = floor - r; if (m.vy > 0) m.vy *= -0.25; m.vx *= 0.985; }
        }
        marbles.sort((a, b) => a.x - b.x);                       // so that only neighbours are compared
        for (let i = 0; i < marbles.length; i++) for (let j = i + 1; j < marbles.length && marbles[j].x - marbles[i].x < r * 2; j++) {
          const a = marbles[i], b = marbles[j], dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy;
          if (d2 >= r * r * 4 || !d2) continue;
          const far = Math.sqrt(d2), nx = dx / far, ny = dy / far, push = (r * 2 - far) * 0.42, into = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny;
          a.x -= nx * push; a.y -= ny * push; b.x += nx * push; b.y += ny * push;
          if (into < 0) { const kick = into * (into < -tall * 0.3 ? 0.68 : 0.5); a.vx += kick * nx; a.vy += kick * ny; b.vx -= kick * nx; b.vy -= kick * ny; }
        }
      }
      for (let i = marbles.length - 1; i >= 0; i--) if (marbles[i].y > tall / 2 + r * 3) { if (Math.random() < 0.3) bits.add(marbles[i].x, floor, marbles[i].colour, 2, tall * 0.5); marbles.splice(i, 1); }
      for (const p of pegs) { p.hot *= Math.exp(-dt * 5); pen.fillStyle = p.colour; pen.globalAlpha = 0.3 + 0.7 * p.hot; disc(pen, p.x, p.y, r * (0.42 + 0.5 * p.hot)); }
      for (const m of marbles) { pen.globalAlpha = 1; ball(pen, m.x, m.y, r * 0.99, m.colour); }
      pen.globalAlpha = 0.35; pen.strokeStyle = "#858b92"; pen.lineWidth = 2; pen.beginPath();
      const swing = open > 0 ? Math.min(1, (1.5 - open) * 5, open * 4) * 1.35 : 0;
      pen.moveTo(-half, -tall * 0.36); pen.lineTo(-half, floor); pen.lineTo(-half + Math.cos(swing) * half, floor + Math.sin(swing) * half); pen.moveTo(half, -tall * 0.36); pen.lineTo(half, floor); pen.lineTo(half - Math.cos(swing) * half, floor + Math.sin(swing) * half); pen.stroke();
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { sfx.boom(0.6); bits.add(x, y, "#fff", 18, tall); for (const m of marbles) { const dx = m.x - x, dy = m.y - y, far = Math.hypot(dx, dy) + 8, kick = Math.max(0, 1 - far / (tall * 0.5)) * tall * 2.6; m.vx += dx / far * kick; m.vy += dy / far * kick - kick * 0.35; } },
  };
}

/** Dots that gather into a creature as the real work gets done. */
let figure = "";
function creatureToy(w, tall) {
  figure = pick(FIGURES, figure);
  const grid = tall < 220 ? 32 : 46, size = tall * 0.92, dots = dotsOf(figure, grid).map((d) => ({ ...d, x: between(-1.2, 1.2), y: between(-0.55, 0.55), vx: 0, vy: 0, turn: between(0, 6.28), slow: between(0.6, 1.6) }));
  return {
    frame(pen, dt, { time, shape, mouse }) {
      const order = Math.min(1, shape * 1.15) ** 1.2, dot = Math.max(1.6, size / grid) * (0.55 + 0.5 * order), wander = (1 - order) * 0.42;
      for (const d of dots) {
        const t = time / 1000 * d.slow + d.turn, gx = d.tx * (0.35 + 0.65 * order) + Math.cos(t * 0.7 + d.ty * 5) * wander * (w / tall) * 0.75, gy = d.ty * (0.35 + 0.65 * order) + Math.sin(t * 0.9 + d.tx * 5) * wander;
        d.vx += (gx - d.x) * dt * 14; d.vy += (gy - d.y) * dt * 14;
        if (mouse) { const dx = d.x - mouse.x / size, dy = d.y - mouse.y / size, away = dx * dx + dy * dy; if (away < 0.03) { d.vx += dx * (0.03 - away) * dt * 900; d.vy += dy * (0.03 - away) * dt * 900; } }
        const drag = Math.exp(-dt * 4.5); d.vx *= drag; d.vy *= drag; d.x += d.vx * dt * 4; d.y += d.vy * dt * 4;
        pen.globalAlpha = 0.45 + 0.55 * order; pen.fillStyle = d.colour; disc(pen, d.x * size, d.y * size, dot / 1.7);
      }
      pen.globalAlpha = 1;
    },
    poke(x, y) { sfx.pop(0.7); sfx.whoosh(); for (const d of dots) { const dx = d.x - x / size, dy = d.y - y / size, far = Math.hypot(dx, dy) + 0.05; d.vx += dx / far * 1.6 / (1 + far * 3); d.vy += dy / far * 1.6 / (1 + far * 3); } },
  };
}

/** Pendulums of slightly different lengths: they drift apart into waves and meet again after a minute. */
function pendulumToy(w, tall) {
  const n = 17, top = -tall * 0.46, r = tall * 0.027, wide = Math.min(w * 0.86, tall * 1.7), start = 0.62, aside = Math.min(0.62, (w / 2 - wide * 0.275 - r * 1.3) / (tall * 0.49));
  let age = 0, push = 0;
  const all = Array.from({ length: n }, (_, i) => ({ x: (i / (n - 1) - 0.5) * wide, beat: 6.2832 * (24 + i) / 60, colour: COLOURS[i % COLOURS.length], trail: [] }));
  return {
    frame(pen, dt, { mouse }) {
      age += dt * (rushing(mouse) ? 3 : 1); push *= Math.exp(-dt * 1.5);
      pen.strokeStyle = "#858b92"; pen.lineWidth = 2; pen.globalAlpha = 0.6; pen.beginPath(); pen.moveTo(-wide * 0.54, top); pen.lineTo(wide * 0.54, top); pen.stroke();
      all.forEach((p, i) => {
        const long = tall * (0.84 - 0.42 * i / n), a = (start + push * Math.sin(age * 9 + i)) * Math.cos(p.beat * age), x = p.x * 0.55 + Math.sin(a) * long * aside, y = top + Math.cos(a) * long;
        const way = Math.sign(Math.cos(p.beat * age)); if (p.way && way !== p.way) sfx.chime(i, 0.16); p.way = way;
        p.trail.push(x, y); if (p.trail.length > 28) p.trail.splice(0, 2);
        pen.globalAlpha = 0.28; pen.lineWidth = 1; pen.beginPath(); pen.moveTo(p.x * 0.55, top); pen.lineTo(x, y); pen.stroke();
        pen.globalAlpha = 1; streak(pen, p.trail, r, p.colour, 0.36); ball(pen, x, y, r, p.colour);
      });
      pen.globalAlpha = 1;
    },
    poke() { push = 0.3; },
  };
}

/** Newton's cradle. Pull a ball aside and let go. */
function cradleToy(w, tall) {
  const n = 7, room = Math.min(tall, w * 0.46), r = room * 0.068, long = room * 0.62, top = -tall * 0.36, bits = sparks(), balls = Array.from({ length: n }, (_, i) => ({ home: (i - (n - 1) / 2) * r * 2, a: i < 2 ? -0.95 : 0, v: 0, hot: 0, colour: COLOURS[i % COLOURS.length] }));
  let held = -1;
  const at = (b) => ({ x: b.home + Math.sin(b.a) * long, y: top + Math.cos(b.a) * long });
  return {
    frame(pen, dt, { mouse }) {
      if (!mouse?.down) held = -1;
      const steps = 6, h1 = dt / steps;
      for (let s = 0; s < steps; s++) {
        balls.forEach((b, i) => {
          if (i === held) { const want = Math.max(-1.2, Math.min(1.2, Math.atan2(mouse.x - b.home, Math.max(tall * 0.05, mouse.y - top)))); b.v = 0; b.a += (want - b.a) * 0.2; return; }
          b.v += -16 * Math.sin(b.a) * h1; b.v *= 1 - 0.012 * h1; b.a += b.v * h1;
        });
        for (let k = 0; k < n; k++) for (let i = 0; i < n - 1; i++) {
          const a = balls[i], b = balls[i + 1], into = a.v - b.v;
          if (a.a > b.a) {
            if (into > 0) { [a.v, b.v] = [b.v, a.v]; if (into > 0.25) sfx.clack(into / 5); if (into > 0.9) { a.hot = b.hot = 1; const p = at(a); bits.add(p.x + r, p.y, b.colour, 6, tall * 0.4 * Math.min(2, into / 2)); } }
            const mid = (a.a + b.a) / 2; if (i === held) b.a = a.a; else if (i + 1 === held) a.a = b.a; else a.a = b.a = mid;
          }
        }
      }
      if (held < 0 && balls.every((b) => Math.abs(b.a) < 0.12 && Math.abs(b.v) < 0.45)) { const side = Math.random() < 0.5, many = 1 + Math.floor(Math.random() * 3); balls.forEach((b, i) => { if (side ? i < many : i >= n - many) b.v = side ? -3.6 : 3.6; }); }
      pen.strokeStyle = "#858b92"; pen.globalAlpha = 0.6; pen.lineWidth = 4; pen.beginPath(); pen.moveTo(-n * r * 1.3, top); pen.lineTo(n * r * 1.3, top); pen.stroke();
      for (const b of balls) {
        const p = at(b); b.hot *= Math.exp(-dt * 7);
        pen.globalAlpha = 0.4; pen.lineWidth = 1.4; pen.beginPath(); pen.moveTo(b.home, top); pen.lineTo(p.x, p.y); pen.stroke();
        pen.globalAlpha = 1; ball(pen, p.x, p.y, r * 0.99, b.colour);
      }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { held = balls.findIndex((b) => { const p = at(b); return Math.hypot(p.x - x, p.y - y) < r * 1.3; }); },
  };
}

/** A cloth in the wind. Drag to pull it, click to cut it. */
function clothToy(w, tall) {
  const cols = 30, rows = 18, gap = Math.min(w * 0.8 / cols, tall * 0.7 / rows), top = -tall * 0.44, points = [];
  let links = [], age = 0, torn = 0;
  const build = () => {
    points.length = 0; links = []; torn = 0;
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) { const px = (x - (cols - 1) / 2) * gap, py = top + y * gap; points.push({ x: px, y: py, ox: px, oy: py, pin: y === 0 && (x % 4 === 0 || x === cols - 1) }); }
    for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) { const i = y * cols + x; if (x < cols - 1) links.push([points[i], points[i + 1], y]); if (y < rows - 1) links.push([points[i], points[i + cols], y]); }
  };
  build();
  return {
    frame(pen, dt, { mouse }) {
      age += dt;
      sfx.hold("wind", 0.25 * Math.abs(Math.sin(age * 0.8) * Math.sin(age * 0.37)), 420);
      const wind = Math.sin(age * 0.8) * Math.sin(age * 0.37) * tall * 1.1, full = (cols - 1) * rows + cols * (rows - 1);
      for (const p of points) {
        if (p.pin) continue;
        const vx = (p.x - p.ox) * 0.985, vy = (p.y - p.oy) * 0.985;
        p.ox = p.x; p.oy = p.y;
        p.x += vx + wind * (0.6 + 0.4 * Math.sin(p.y * 0.03 + age * 3)) * dt * dt; p.y += vy + tall * 1.9 * dt * dt;
        if (mouse) { const dx = mouse.x - p.x, dy = mouse.y - p.y, far = Math.hypot(dx, dy), reach = gap * 3.2; if (far < reach) { const pull = (mouse.down ? 0.3 : -0.1) * (1 - far / reach); p.x += dx * pull; p.y += dy * pull; } }
      }
      for (let k = 0; k < 5; k++) for (const link of links) {
        const [a, b] = link, dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy) || 1;
        if (far > gap * 4) { link.cut = true; sfx.slash(0.12); continue; }
        if (far <= gap) continue;
        const off = (far - gap) / far * (a.pin || b.pin ? 1 : 0.5);
        if (!a.pin) { a.x += dx * off; a.y += dy * off; }
        if (!b.pin) { b.x -= dx * off; b.y -= dy * off; }
      }
      links = links.filter((l) => !l.cut && (l[0].y < tall || l[1].y < tall));
      if (links.length < full * 0.55 && (torn += dt) > 2.5) build();
      pen.lineWidth = Math.max(1, gap * 0.13);
      for (let c = 0; c < COLOURS.length; c++) { pen.strokeStyle = COLOURS[c]; pen.beginPath(); for (const [a, b, y] of links) if (Math.floor(y / rows * COLOURS.length) === c) { pen.moveTo(a.x, a.y); pen.lineTo(b.x, b.y); } pen.stroke(); }
      pen.fillStyle = "#858b92"; for (const p of points) if (p.pin) disc(pen, p.x, p.y, gap * 0.22);
    },
    poke(x, y) { sfx.slash(0.35); links = links.filter(([a, b]) => Math.hypot((a.x + b.x) / 2 - x, (a.y + b.y) / 2 - y) > gap * 1.1); },
  };
}

/** Soft blobs that wobble, squash and pile up. */
function jellyToy(w, tall) {
  const half = Math.min(w, tall * 1.8) / 2, floor = tall / 2 - 4, n = 16, blobs = [];
  let next = 0, held = null;
  const blob = (x, r) => { const colour = pick(COLOURS, blobs.at(-1)?.colour); return { r, colour, area: Math.PI * r * r * 0.975, side: 2 * r * Math.sin(Math.PI / n), p: Array.from({ length: n }, (_, i) => { const a = i / n * 6.2832, px = x + Math.cos(a) * r, py = -tall * 0.62 + Math.sin(a) * r; return { x: px, y: py, ox: px, oy: py - tall * 0.004 }; }) }; };
  const middle = (b) => { let x = 0, y = 0; for (const p of b.p) { x += p.x / n; y += p.y / n; } return { x, y }; };
  return {
    frame(pen, dt, { mouse }) {
      next -= dt;
      if (next < 0 && blobs.length < 9) { blobs.push(blob(between(-half * 0.7, half * 0.7), tall * between(0.085, 0.14))); next = 1.1; }
      else if (next < -5) { blobs.shift(); next = 0.3; }
      if (!mouse?.down) held = null;
      const steps = 3, g = tall * 2.4 * (dt / steps) ** 2;
      for (let s = 0; s < steps; s++) {
        for (const b of blobs) for (const p of b.p) { const vx = (p.x - p.ox) * 0.997, vy = (p.y - p.oy) * 0.997; p.ox = p.x; p.oy = p.y; p.x += vx; p.y += vy + g; }
        if (held) { const c = middle(held); for (const p of held.p) { p.x += (mouse.x - c.x) * 0.05; p.y += (mouse.y - c.y) * 0.05; } }
        for (let k = 0; k < 4; k++) {
          for (const b of blobs) {
            let area = 0;
            for (let i = 0; i < n; i++) {
              const a = b.p[i], c = b.p[(i + 1) % n], dx = c.x - a.x, dy = c.y - a.y, far = Math.hypot(dx, dy) || 1, off = (far - b.side) / far * 0.35;
              a.x += dx * off; a.y += dy * off; c.x -= dx * off; c.y -= dy * off;
            }
            for (let i = 0; i < n; i++) { const a = b.p[i], c = b.p[(i + 1) % n]; area += (a.x * c.y - c.x * a.y) / 2; }
            const press = Math.max(-b.r * 0.2, Math.min(b.r * 0.2, (b.area - area) / (n * b.side) * 0.55));
            for (let i = 0; i < n; i++) { const a = b.p[(i + n - 1) % n], c = b.p[(i + 1) % n], dx = c.x - a.x, dy = c.y - a.y, far = Math.hypot(dx, dy) || 1; b.p[i].x += dy / far * press; b.p[i].y -= dx / far * press; }
            for (const p of b.p) { if (p.y > floor) { if (p.y - p.oy > tall * 0.006) sfx.boing(Math.round(8 - b.r / tall * 50), 0.22); p.y = floor; p.ox += (p.x - p.ox) * 0.2; } if (Math.abs(p.x) > half) p.x = Math.sign(p.x) * half; }
          }
          for (let i = 0; i < blobs.length; i++) for (let j = i + 1; j < blobs.length; j++) {
            const a = blobs[i], b = blobs[j], reach = (b.r + a.r) * 0.16;
            const ca = middle(a), cb = middle(b); if (Math.hypot(ca.x - cb.x, ca.y - cb.y) > (a.r + b.r) * 1.7) continue;
            for (const p of a.p) for (const q of b.p) { const dx = q.x - p.x, dy = q.y - p.y, far = Math.hypot(dx, dy); if (far < reach && far > 0) { const off = (reach - far) / far * 0.3; p.x -= dx * off; p.y -= dy * off; q.x += dx * off; q.y += dy * off; } }
            const dx = cb.x - ca.x, dy = cb.y - ca.y, far = Math.hypot(dx, dy) || 1, need = (a.r + b.r) * 0.82; if (far < need) { const off = (need - far) / far * 0.12; for (const p of a.p) { p.x -= dx * off; p.y -= dy * off; } for (const p of b.p) { p.x += dx * off; p.y += dy * off; } }
          }
        }
      }
      for (const b of blobs) {
        const c = middle(b), p = b.p;
        pen.fillStyle = pen.strokeStyle = b.colour; pen.lineWidth = b.r * 0.14; pen.lineJoin = "round"; pen.beginPath();
        for (let i = 0; i <= n; i++) { const a = p[i % n], d = p[(i + 1) % n]; i ? pen.quadraticCurveTo(a.x, a.y, (a.x + d.x) / 2, (a.y + d.y) / 2) : pen.moveTo((a.x + d.x) / 2, (a.y + d.y) / 2); }
        pen.globalAlpha = 0.8; pen.fill(); pen.globalAlpha = 1; pen.stroke();
        const fall = Math.max(-1, Math.min(1, (p[0].y - p[0].oy) / (tall * 0.012))), look = b.r * 0.1 * fall;
        for (const side of [-1, 1]) { pen.fillStyle = "#fff"; disc(pen, c.x + side * b.r * 0.3, c.y - b.r * 0.14, b.r * 0.17); pen.fillStyle = "#17191d"; disc(pen, c.x + side * b.r * 0.3, c.y - b.r * 0.14 + look, b.r * 0.09); }
      }
    },
    poke(x, y) { held = blobs.find((b) => { const c = middle(b); return Math.hypot(c.x - x, c.y - y) < b.r * 1.15; }) || null; sfx.bloop(held ? 4 : 1); if (!held) for (const b of blobs) for (const p of b.p) p.oy += tall * 0.0075; },
  };
}

/** Dust around a star. Hold the mouse for a second star, click for a new planet. */
function planetToy(w, tall) {
  const pull = tall ** 3 * 0.16, dust = [], planets = [];
  const around = (r, colour) => { const a = between(0, 6.28), v = Math.sqrt(pull / r); return { x: Math.cos(a) * r, y: Math.sin(a) * r, vx: -Math.sin(a) * v, vy: Math.cos(a) * v, colour }; };
  const grain = () => { const r = tall * between(0.13, 0.48); return around(r, COLOURS[Math.min(6, Math.floor((r / tall - 0.13) / 0.35 * 7))]); };
  for (let i = 0; i < 620; i++) dust.push(grain());
  for (const r of [0.24, 0.4]) planets.push({ ...around(tall * r, any(COLOURS)), size: tall * between(0.014, 0.022), trail: [] });
  return {
    frame(pen, dt, { mouse, time }) {
      const step = (p) => {
        const d = Math.hypot(p.x, p.y) + tall * 0.02, f = pull / d ** 3; p.vx -= p.x * f * dt; p.vy -= p.y * f * dt;
        if (mouse) { const dx = mouse.x - p.x, dy = mouse.y - p.y, far = Math.hypot(dx, dy) + tall * 0.05, m = pull * (mouse.down ? 0.7 : 0.05) / far ** 3; p.vx += dx * m * dt; p.vy += dy * m * dt; }
      };
      const lost = (p) => Math.hypot(p.x, p.y) > Math.max(w, tall) * 0.8 || Math.hypot(p.x, p.y) < tall * 0.03;
      for (const p of planets) { step(p); p.x += p.vx * dt; p.y += p.vy * dt; p.trail.push(p.x, p.y); if (p.trail.length > 160) p.trail.splice(0, 2); if (lost(p)) sfx.bloop(-5, 0.25); if (lost(p)) Object.assign(p, around(tall * between(0.2, 0.45), any(COLOURS)), { trail: [] }); }
      dust.forEach((p, i) => {
        step(p);
        for (const q of planets) { const dx = q.x - p.x, dy = q.y - p.y, far = Math.hypot(dx, dy) + tall * 0.012; if (far < tall * 0.16) { const m = pull * 0.012 / far ** 3; p.vx += dx * m * dt; p.vy += dy * m * dt; } }
        p.x += p.vx * dt; p.y += p.vy * dt; if (lost(p)) dust[i] = grain();
      });
      for (const c of COLOURS) { pen.fillStyle = c; pen.globalAlpha = 0.8; const s = Math.max(1.3, tall * 0.0052); for (const p of dust) if (p.colour === c) pen.fillRect(p.x - s / 2, p.y - s / 2, s, s); }
      for (const p of planets) { pen.strokeStyle = pen.fillStyle = p.colour; pen.globalAlpha = 0.35; pen.lineWidth = p.size * 0.5; pen.beginPath(); for (let i = 0; i < p.trail.length; i += 2) pen.lineTo(p.trail[i], p.trail[i + 1]); pen.stroke(); pen.globalAlpha = 1; disc(pen, p.x, p.y, p.size); }
      pen.fillStyle = "#f3c969"; const glow = 1 + 0.08 * Math.sin(time / 300); for (const [size, light] of [[0.085, 0.12], [0.06, 0.22], [0.038, 1]]) { pen.globalAlpha = light; disc(pen, 0, 0, tall * size * glow); }
      if (mouse?.down) { pen.globalAlpha = 0.5; disc(pen, mouse.x, mouse.y, tall * 0.03); }
      pen.globalAlpha = 1;
    },
    poke(x, y) { sfx.chime(Math.floor(between(0, 10)), 0.4); const r = Math.max(tall * 0.08, Math.hypot(x, y)), v = Math.sqrt(pull / r); if (planets.length > 6) planets.shift(); planets.push({ x, y, vx: -y / r * v, vy: x / r * v, colour: any(COLOURS), size: tall * between(0.012, 0.024), trail: [] }); },
  };
}

/** Water that tips from side to side. The right button shakes it. */
function waterToy(w, tall) {
  const half = Math.min(w, tall * 2) / 2, floor = tall / 2 + 2, reach = tall * 0.075, all = [];
  for (let i = 0; i < 420; i++) all.push({ x: -half + reach * 0.4 * (1 + i % 24), y: floor - reach * 0.45 * Math.floor(i / 24) - tall * 0.05, vx: 0, vy: 0, px: 0, py: 0, d: 0 });
  let age = 0, shake = 0;
  return {
    frame(pen, dt, { mouse }) {
      age += dt; shake = shake < 0.03 ? 0 : shake * Math.exp(-dt * 1.7);
      const steps = 2, h1 = Math.min(dt, 0.02) / steps, side = Math.sin(age * 0.9) * tall * 1.3 + Math.sin(age * 21) * shake * tall * 26, lift = Math.max(0, Math.sin(age * 13)) * shake * tall * 13;
      for (let s = 0; s < steps; s++) {
        for (const p of all) {
          p.vx += side * h1; p.vy += (tall * 2.6 - lift) * h1;
          if (mouse) { const dx = p.x - mouse.x, dy = p.y - mouse.y, far = Math.hypot(dx, dy), size = tall * 0.17; if (far < size && far > 0) { const f = (mouse.down ? -1 : 1) * (1 - far / size) * tall * 16 * h1; p.vx += dx / far * f; p.vy += dy / far * f; } }
          p.px = p.x; p.py = p.y; p.x += p.vx * h1; p.y += p.vy * h1;
        }
        all.sort((a, b) => a.x - b.x);
        for (let i = 0; i < all.length; i++) {
          const a = all[i], near = []; let dense = 0, close = 0;
          for (const way of [1, -1]) for (let j = i + way; j >= 0 && j < all.length && Math.abs(all[j].x - a.x) < reach; j += way) {
            const b = all[j], dx = b.x - a.x, dy = b.y - a.y; if (Math.abs(dy) >= reach) continue;
            const far = Math.hypot(dx, dy); if (far >= reach) continue;
            const q = 1 - far / reach; dense += q * q; close += q * q * q; near.push(b, far ? dx / far : 0, far ? dy / far : 1, q);
          }
          a.d = dense;
          const p = Math.max(-0.0015, (dense - 2.6) * 0.0042), pn = close * 0.011;
          let mx = 0, my = 0;
          for (let k = 0; k < near.length; k += 4) { const b = near[k], q = near[k + 3], off = Math.min(0.1, p * q + pn * q * q) * reach, ox = near[k + 1] * off, oy = near[k + 2] * off; b.x += ox; b.y += oy; mx -= ox; my -= oy; }
          a.x += mx; a.y += my;
        }
        for (const p of all) {
          if (p.x < -half + 3) p.x = -half + 3 + Math.random() * 0.5; else if (p.x > half - 3) p.x = half - 3 - Math.random() * 0.5;
          if (p.y > floor - 3) p.y = floor - 3 - Math.random() * 0.5; else if (p.y < -tall * 0.7) p.y = -tall * 0.7;
          p.vx = (p.x - p.px) / h1 * 0.998; p.vy = (p.y - p.py) / h1 * 0.998;
          const speed = Math.hypot(p.vx, p.vy), most = tall * 3.2; if (speed > most) { p.vx *= most / speed; p.vy *= most / speed; }
        }
      }
      let flow = 0; for (const p of all) flow += Math.hypot(p.vx, p.vy); flow /= all.length * tall; sfx.hold("water", Math.min(0.7, flow * 0.6), 420 + flow * 500); if (Math.random() < flow * dt * 5) sfx.drip(0.08);
      const size = reach * 0.42;
      pen.fillStyle = "#4668d6"; pen.globalAlpha = 0.35; for (const p of all) disc(pen, p.x, p.y, size * 1.25);
      for (const p of all) { const fast = Math.min(1, Math.hypot(p.vx, p.vy) / (tall * 1.3)); pen.globalAlpha = 0.85; pen.fillStyle = fast > 0.75 || p.d < 0.8 ? "#d4ecff" : fast > 0.45 ? "#7dbcf5" : "#4668d6"; disc(pen, p.x, p.y, size * 0.85); }
      pen.globalAlpha = 1;
    },
    poke(x, y) { sfx.splash(0.6); for (const p of all) { const dx = p.x - x, dy = p.y - y, far = Math.hypot(dx, dy) + 5, kick = Math.max(0, 1 - far / (tall * 0.4)) * tall * 2.4; p.vx += dx / far * kick; p.vy += dy / far * kick - kick * 0.5; } },
    second() { shake = 1; sfx.whoosh(0.5); sfx.splash(0.7); },
    now: () => ({ shake, high: all.reduce((sum, p) => sum + floor - p.y, 0) / all.length / tall, wild: all.reduce((sum, p) => sum + Math.hypot(p.vx, p.vy), 0) / all.length / tall }),
  };
}

export const TOYS = {
  rings: { name: "Ring escape", hint: "The balls follow your mouse. Click to kick them.", make: narrow(ringToy, 1) },
  marbles: { name: "Marbles", hint: "Push them with the mouse. Click to blow them up.", make: marbleToy },
  water: { name: "Water", hint: "Push it with the mouse, hold to suck it up, click to splash. A right click shakes it.", make: waterToy },
  jelly: { name: "Jelly", hint: "Drag a blob around. Click beside them to make them jump.", make: jellyToy },
  cloth: { name: "Cloth", hint: "Click to cut it, hold and drag to pull it.", make: inked(clothToy) },
  planets: { name: "Planets", hint: "Click for a new planet. Hold for a second star.", make: planetToy },
  pendulums: { name: "Pendulum waves", hint: "They line up again every minute. Hold the right button to go faster.", make: narrow(pendulumToy, 1.35) },
  cradle: { name: "Newton's cradle", hint: "Drag a ball aside and let go.", make: cradleToy },
  creature: { name: "Creature", hint: "Stir the dots with the mouse. Click to burst them.", make: creatureToy },
  ...CLASSICS,
  ...SQUIRRELS, ...TABLES, ...LITTLE, ...CARDS, ...PUZZLES, ...FIELDS, ...FOREST, ...QUIET, ...HOME, ...OVALS, ...CLICKERS, ...LOOPS, ...GOLF,
  ...TOWNS,
  ...HANDS,
  ...ROLLS,
  ...PARKS,
  ...SWINGS,
  ...WONDERS,
  ...WORLDS,
  ...BRAINS,
  ...ARCADE,
  ...SORTS,
  ...MORE,
  ...CLEVER,
  ...LIVELY,
  ...SOOTHING,
};

let bag = [];
/** A random toy. Nothing comes twice before all have had their turn. */
export function lucky(not) { if (!bag.length) bag = Object.keys(TOYS).sort(() => Math.random() - 0.5); const name = bag.pop(); return name === not ? lucky(not) : name; }
