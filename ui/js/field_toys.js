// Two games seen from above: mini golf with nine holes, and a path through the forest that you defend.
import { any, between, disc, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { plate, sheet } from "./table_toys.js";
import { banner, buttons } from "./card_toys.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc", GOLD = "#dcc79a", DIM = "rgb(243 236 220 / .62)";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };
const trace = (p, points) => { p.beginPath(); for (const [x, y] of points) p.lineTo(x, y); p.closePath(); };
const inside = (points, x, y) => { let yes = false; for (let i = 0, j = points.length - 1; i < points.length; j = i++) { const [a, b] = points[i], [c, d] = points[j]; if (b > y !== d > y && x < ((c - a) * (y - b)) / (d - b) + a) yes = !yes; } return yes; };
const box = (x, y, w, h) => [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];

// ---------------------------------------------------------------- mini golf, on a field of 16 by 9
export const HOLES = [
  { name: "The straight one", par: 2, edge: box(1, 2.9, 14, 3.2), tee: [2.3, 4.5], cup: [13.4, 4.5] },
  { name: "Round the corner", par: 2, edge: [[1, 5.4], [10.4, 5.4], [10.4, 0.8], [14.6, 0.8], [14.6, 6], [12, 8.6], [1, 8.6]], tee: [2.3, 7], cup: [12.5, 2.1] },
  { name: "The gate", par: 2, edge: box(1, 1.4, 14, 6.2), blocks: [box(7, 1.4, 1, 2.3), box(7, 5, 1, 2.6)], tee: [2.3, 6.2], cup: [13.3, 3] },
  { name: "The pond", par: 3, edge: box(1, 1.2, 14, 6.8), water: [[[5.6, 3.6], [7, 3], [9.4, 3.2], [10.6, 4], [10.2, 8], [5.4, 8]]], sand: [[[11.6, 2.4], [13, 1.9], [14, 2.9], [13.2, 4], [11.8, 3.6]]], tee: [2.5, 6.4], cup: [13, 6.4] },
  { name: "The windmill", par: 3, edge: box(1, 2.9, 14, 3.2), mill: [8, 4.5, 1.5, 1.15], tee: [2.3, 4.5], cup: [13.4, 4.5] },
  { name: "The slope", par: 3, edge: [[1, 1], [15, 1], [15, 4], [10, 8.4], [1, 8.4]], slope: [{ at: box(5.2, 1, 5.2, 7.4), push: [0, 3.4] }], tee: [2.4, 6.9], cup: [13.2, 2.4] },
  { name: "Three floors", par: 4, edge: box(1, 0.8, 14, 7.9), blocks: [box(1, 3.2, 10.4, 0.45), box(4.6, 5.8, 10.4, 0.45)], tee: [2.3, 2], cup: [13.5, 7.5] },
  { name: "Mushrooms", par: 3, edge: [[2.6, 0.9], [13.4, 0.9], [15.2, 2.7], [15.2, 6.7], [13.4, 8.5], [2.6, 8.5], [0.8, 6.7], [0.8, 2.7]], caps: [[5.6, 3, 0.62], [5.6, 6.4, 0.62], [8, 4.7, 0.8], [10.4, 3, 0.62], [10.4, 6.4, 0.62]], tee: [2.2, 4.7], cup: [13.7, 4.7] },
  { name: "The bridge", par: 3, edge: box(1, 1.2, 14, 6.8), water: [box(4.2, 1.2, 4.6, 2.35), box(4.2, 5.45, 4.6, 2.55)], slide: [11, 0.5, 2.2, 3, 6.2, 1.1], tee: [2.3, 4.5], cup: [13.4, 2.4] },
];
const R = 0.17, CUP = 0.3, FAST = 15;
/** The ball on one hole. step() moves it on by a moment, and says what happened: "wall", "cap", "water", "in" or nothing. */
export class Ball {
  constructor(hole, clock = 0) { this.hole = hole; this.clock = clock; this.x = hole.tee[0]; this.y = hole.tee[1]; this.vx = 0; this.vy = 0; this.home = false; this.lines = [hole.edge, ...(hole.blocks || [])]; this.last = [this.x, this.y]; }
  get still() { return !this.vx && !this.vy; }
  hit(vx, vy) { const v = Math.hypot(vx, vy), k = v > FAST ? FAST / v : 1; this.last = [this.x, this.y]; this.vx = vx * k; this.vy = vy * k; }
  /** The wall that moves, and the arms of the mill, at this moment. */
  moving() {
    const out = [], { mill, slide } = this.hole; if (mill) { const [x, y, long, speed] = mill, a = this.clock * speed; for (let k = 0; k < 2; k++) { const c = Math.cos(a + k * PI / 2) * long, s = Math.sin(a + k * PI / 2) * long; out.push([[x - c, y - s], [x + c, y + s]]); } }
    if (slide) { const [x, wide, high, from, to, speed] = slide, y = (from + to) / 2 + Math.sin(this.clock * speed) * (to - from) / 2; out.push(box(x - wide / 2, y - high / 2, wide, high)); } return out;
  }
  against(points, spring, thick = 0) {
    let hit = 0; const n = points.length, reach = R + thick; for (let i = 0; i < (n === 2 ? 1 : n); i++) {
      const [ax, ay] = points[i], [bx, by] = points[(i + 1) % n], dx = bx - ax, dy = by - ay, t = clamp(((this.x - ax) * dx + (this.y - ay) * dy) / (dx * dx + dy * dy), 0, 1), ex = this.x - ax - dx * t, ey = this.y - ay - dy * t, far = Math.hypot(ex, ey);
      if (far < reach && far > 1e-6) { const nx = ex / far, ny = ey / far, into = this.vx * nx + this.vy * ny; this.x += nx * (reach - far); this.y += ny * (reach - far); if (into < 0) { this.vx -= (1 + spring) * into * nx; this.vy -= (1 + spring) * into * ny; hit = Math.max(hit, -into); } }
    } return hit;
  }
  step(dt) {
    this.clock += dt; const { hole } = this; if (this.home) return "";
    let wall = 0; for (const m of this.moving()) wall = Math.max(wall, this.against(m, 0.6, m.length === 2 ? 0.09 : 0)); if (this.still && !wall) return "";
    let grip = 2.1; for (const s of hole.sand || []) if (inside(s, this.x, this.y)) grip = 11; for (const s of hole.slope || []) if (inside(s.at, this.x, this.y)) { this.vx += s.push[0] * dt; this.vy += s.push[1] * dt; }
    const v = Math.hypot(this.vx, this.vy), less = Math.max(0, v - grip * dt - v * 0.32 * dt); if (v) { this.vx *= less / v; this.vy *= less / v; }
    if (less < 0.06 && !(hole.slope || []).some((s) => inside(s.at, this.x, this.y))) { this.vx = this.vy = 0; }
    this.x += this.vx * dt; this.y += this.vy * dt; for (const l of this.lines) wall = Math.max(wall, this.against(l, 0.72)); let cap = 0;
    for (const [x, y, r] of hole.caps || []) { const dx = this.x - x, dy = this.y - y, far = Math.hypot(dx, dy); if (far < r + R) { const nx = dx / far, ny = dy / far, into = this.vx * nx + this.vy * ny; this.x = x + nx * (r + R); this.y = y + ny * (r + R); if (into < 0) { const out = Math.min(9, -into * 1.05 + 1.4); this.vx += nx * (out - into); this.vy += ny * (out - into); cap = 1; this.cap = [x, y]; } } }
    for (const p of hole.water || []) if (inside(p, this.x, this.y)) { this.wet = [this.x, this.y]; [this.x, this.y] = this.last; this.vx = this.vy = 0; return "water"; }
    const dx = hole.cup[0] - this.x, dy = hole.cup[1] - this.y, far = Math.hypot(dx, dy); if (far < CUP) { if (less < 6.5) { this.home = true; this.vx = this.vy = 0; [this.x, this.y] = hole.cup; return "in"; } this.vx += dx * 14 * dt * 8; this.vy += dy * 14 * dt * 8; }
    if (cap) return "cap"; this.force = wall; return wall > 0.5 ? "wall" : "";
  }
}
/** How far it is to the cup from each spot, round the walls and the water, in steps of a quarter. */
export function ways(hole) {
  const W = 64, H = 38, far = new Float32Array(W * H).fill(1e9), ok = (i, j) => { const x = i / 4, y = j / 4; return i >= 0 && j >= 0 && i < W && j < H && inside(hole.edge, x, y) && ![...(hole.blocks || []), ...(hole.water || [])].some((b) => inside(b, x, y)); };
  const line = [[Math.round(hole.cup[0] * 4), Math.round(hole.cup[1] * 4)]]; far[line[0][1] * W + line[0][0]] = 0;
  for (let k = 0; k < line.length; k++) { const [i, j] = line[k], d = far[j * W + i]; for (const [a, b, c] of [[1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1], [1, 1, 1.41], [1, -1, 1.41], [-1, 1, 1.41], [-1, -1, 1.41]]) { const x = i + a, y = j + b; if (ok(x, y) && far[y * W + x] > d + c + 0.01) { far[y * W + x] = d + c; line.push([x, y]); } } }
  return (x, y) => far[Math.round(y * 4) * W + Math.round(x * 4)] / 4;
}
/** Plays one stroke in the head: where would the ball end? Lower is better, below 0 is in. */
export function think(ball, map, a, v) { const b = Object.assign(new Ball(ball.hole, ball.clock), { x: ball.x, y: ball.y }); b.hit(Math.cos(a) * v, Math.sin(a) * v); for (let k = 0; k < 700; k++) { const said = b.step(1 / 90); if (said === "in") return -1; if (said === "water") return 99; if (b.still) break; } return Math.min(98, map(b.x, b.y)); }

function golfToy(w, tall) {
  const z = clamp(Math.min(w / 820, tall / 540) * 17, 11.5, 23), bar = z * 2.1, U = Math.min(w / 16.2, (tall - bar - 6) / 9.3), X = -8 * U, Y = -tall / 2 + bar + (tall - bar - 9.3 * U) / 2, record = scores("golf"), bits = sparks(), px = (x) => X + x * U, py = (y) => Y + y * U;
  let at = 0, ball, strokes = 0, card = [], mine = false, aim = null, back, map, wait = 1.2, tries = [], sunk = 0, trail = [], splash = null, done = false, best = false, bumps = {}, rest = 0;
  function begin(n) { at = n; ball = new Ball(HOLES[n]); map = ways(HOLES[n]); strokes = 0; sunk = 0; trail = []; aim = null; tries = []; wait = 1.2; paint(); }
  function paint() {
    const hole = HOLES[at], sharp = Math.min(2, Math.max(1, 950 / tall)); back = sheet(w, tall, sharp, (p) => {
      p.translate(w / 2 + X, tall / 2 + Y); p.scale(U, U); p.lineJoin = "round"; p.save(); p.shadowColor = "rgb(0 0 0 / .5)"; p.shadowBlur = 0.5 * U * sharp; p.shadowOffsetY = 0.16 * U * sharp; trace(p, hole.edge); p.lineWidth = 0.62; p.strokeStyle = "#6b4a30"; p.stroke(); p.restore(); p.lineWidth = 0.46; p.strokeStyle = "#94694a"; trace(p, hole.edge); p.stroke();
      p.save(); trace(p, hole.edge); p.clip(); p.fillStyle = "#4f8058"; p.fillRect(0, 0, 16, 10); for (let k = 0; k < 18; k += 2) { p.fillStyle = "rgb(255 255 255 / .045)"; p.fillRect(k * 0.95, 0, 0.95, 10); } for (let k = 0; k < 900; k++) { p.fillStyle = k % 2 ? "rgb(20 50 24 / .16)" : "rgb(210 240 180 / .08)"; p.fillRect(between(0, 16), between(0, 9.4), 0.035, 0.1); }
      for (const s of hole.slope || []) { p.save(); trace(p, s.at); p.clip(); const ys = s.at.map((q) => q[1]), top = Math.min(...ys), low = Math.max(...ys), g = p.createLinearGradient(0, top, 0, low); g.addColorStop(0, "rgb(235 250 200 / .3)"); g.addColorStop(1, "rgb(10 30 14 / .34)"); p.fillStyle = g; p.fillRect(0, 0, 16, 10); p.strokeStyle = "rgb(240 250 220 / .26)"; p.lineWidth = 0.07; p.lineCap = "round"; for (let y = top + 0.7; y < low; y += 1.3) for (let x = s.at[0][0] + 0.7; x < s.at[1][0]; x += 1.25) { p.beginPath(); p.moveTo(x - 0.17, y - 0.1); p.lineTo(x, y + 0.08); p.lineTo(x + 0.17, y - 0.1); p.stroke(); } p.restore(); }
      for (const s of hole.sand || []) { trace(p, s); p.lineWidth = 0.35; p.strokeStyle = p.fillStyle = "#d9c08a"; p.stroke(); p.fill(); p.save(); p.clip(); for (let k = 0; k < 160; k++) { p.fillStyle = "rgb(120 90 40 / .3)"; p.fillRect(between(11, 15), between(1, 5), 0.04, 0.04); } p.restore(); }
      for (const s of hole.water || []) { trace(p, s); p.lineWidth = 0.22; p.strokeStyle = "#39604a"; p.stroke(); p.fillStyle = "#3f7391"; p.fill(); }
      trace(p, hole.edge); p.lineWidth = 0.5; p.strokeStyle = "rgb(10 30 12 / .25)"; p.stroke(); p.restore();
      for (const b of hole.blocks || []) { p.fillStyle = "rgb(0 0 0 / .25)"; p.save(); p.translate(0.08, 0.16); trace(p, b); p.fill(); p.restore(); p.fillStyle = "#94694a"; trace(p, b); p.fill(); p.strokeStyle = "rgb(255 230 190 / .25)"; p.lineWidth = 0.05; p.stroke(); }
      p.fillStyle = "rgb(20 50 24 / .35)"; plate(p, hole.tee[0] - 0.42, hole.tee[1] - 0.42, 0.84, 0.84, 0.12); p.fill(); const [cx, cy] = hole.cup; p.fillStyle = "rgb(255 255 255 / .16)"; disc(p, cx, cy, CUP * 1.25); p.fillStyle = "#17150f"; disc(p, cx, cy, CUP);
    });
  }
  begin(0); const live = () => mine && ball.still && !ball.home && !done, total = () => card.reduce((n, c) => n + c, 0), par = (n = HOLES.length) => HOLES.slice(0, n).reduce((s, q) => s + q.par, 0);
  function next() { card.push(strokes); if (at + 1 < HOLES.length) begin(at + 1); else { done = true; rest = 0; if (mine) best = record.offer(total()); } }
  const strike = (vx, vy) => { ball.hit(vx, vy); strokes++; trail = []; sfx.clack(clamp(Math.hypot(vx, vy) / 16, 0.15, 0.7)); };
  return {
    now: () => ({ at, mine, done, strokes, card: [...card], still: ball.still && !ball.home, ball: [px(ball.x), py(ball.y)], unit: U, sunk, real: ball }), score: total,
    frame(pen, dt, { mouse, time }) {
      let left = dt; while (left > 1e-4) { const d = Math.min(left, 1 / 90); left -= d; const said = ball.step(d); if (said === "wall") sfx.tock(1, clamp(ball.force / 22, 0.05, 0.35)); else if (said === "cap") { sfx.boing(any([2, 4, 7]), 0.3); bumps[ball.cap] = 1; } else if (said === "water") { sfx.splash(0.4); strokes++; splash = { at: ball.wet, t: 0 }; } else if (said === "in") { sunk = 0.001; sfx.pop(0.7); for (const k of strokes <= HOLES[at].par ? [4, 7, 9, 12] : [4, 7]) sfx.chime(k, 0.25, 0.1 + (k - 4) * 0.04); bits.add(px(ball.x), py(ball.y), GOLD, 18, U * 5, U * 0.06); } }
      if (sunk) { sunk += dt; if (!done && sunk > (mine ? 1.7 : 1.3)) next(); } if (done) { rest += dt; if (!mine && rest > 4) { done = false; card = []; begin(0); } }
      if (!mine && ball.still && !ball.home && !done) { wait -= dt; for (let k = 0; k < 3 && tries.length < 90; k++) { const a = tries.length < 30 ? Math.atan2(HOLES[at].cup[1] - ball.y, HOLES[at].cup[0] - ball.x) + between(-0.35, 0.35) : between(0, PI * 2), v = between(3, 14); tries.push([think(ball, map, a, v), a, v]); } if (wait < 0 && tries.length >= 90) { const [, a, v] = tries.reduce((p, q) => (q[0] < p[0] ? q : p)); strike(Math.cos(a) * v, Math.sin(a) * v); tries = []; wait = 0.7; } }
      if (aim && !mouse?.down) { const [vx, vy] = pull(aim), v = Math.hypot(vx, vy); aim = null; if (v > 0.7 && live()) strike(vx, vy); } else if (aim && mouse) aim = mouse;
      const hole = HOLES[at]; pen.drawImage(back, -w / 2, -tall / 2, w, tall); pen.save(); pen.translate(X, Y); pen.scale(U, U); pen.lineCap = "round"; pen.lineJoin = "round";
      for (const s of hole.water || []) { pen.save(); trace(pen, s); pen.clip(); pen.strokeStyle = "rgb(220 240 250 / .2)"; pen.lineWidth = 0.05; for (let k = 0; k < 14; k++) { const y = 1.5 + k * 0.52, x = 4.4 + ((k * 2.7 + time / 2600) % 6); pen.beginPath(); pen.moveTo(x, y); pen.quadraticCurveTo(x + 0.3, y + Math.sin(time / 500 + k) * 0.12, x + 0.6, y); pen.stroke(); } pen.restore(); }
      if (splash && (splash.t += dt * 1.5) < 1) { pen.strokeStyle = `rgb(230 245 250 / ${1 - splash.t})`; pen.lineWidth = 0.06; for (const k of [0.4, 0.8]) { pen.beginPath(); pen.arc(...splash.at, splash.t * k, 0, 7); pen.stroke(); } }
      if (!ball.still) { trail.push([ball.x, ball.y]); if (trail.length > 26) trail.shift(); } else trail.shift(); trail.forEach(([x, y], i) => { pen.fillStyle = `rgb(255 255 255 / ${i / trail.length * 0.16})`; disc(pen, x, y, R * (0.3 + 0.6 * i / trail.length)); });
      if (aim && live()) { const [vx, vy] = pull(aim), v = Math.hypot(vx, vy); if (v > 0.7) { const b = Object.assign(new Ball(hole, ball.clock), { x: ball.x, y: ball.y }); b.hit(vx, vy); let k = 0, seen = 0; while (k++ < 60 && seen < 9) { const was = [b.x, b.y]; for (let j = 0; j < 3; j++) b.step(1 / 90); if (b.still) break; seen += Math.hypot(b.x - was[0], b.y - was[1]) > 0 ? 0.55 : 1; if (k % 2) { pen.fillStyle = `rgb(255 250 235 / ${0.75 - seen * 0.075})`; disc(pen, b.x, b.y, 0.06); } } const part = Math.min(1, v / FAST), dx = vx / v, dy = vy / v; pen.strokeStyle = `rgb(${Math.round(140 + part * 90)} ${Math.round(190 - part * 100)} 80)`; pen.lineWidth = 0.13; pen.beginPath(); pen.moveTo(ball.x - dx * 0.35, ball.y - dy * 0.35); pen.lineTo(ball.x - dx * (0.35 + part * 2), ball.y - dy * (0.35 + part * 2)); pen.stroke(); } }
      if (!ball.home || sunk < 0.25) { const s = ball.home ? Math.max(0, 1 - sunk * 4) : 1; pen.fillStyle = "rgb(0 0 0 / .3)"; disc(pen, ball.x + 0.05, ball.y + 0.08, R * s); const g = pen.createRadialGradient(ball.x - 0.05, ball.y - 0.06, 0.01, ball.x, ball.y, R); g.addColorStop(0, "#ffffff"); g.addColorStop(1, "#c9c6bb"); pen.fillStyle = g; disc(pen, ball.x, ball.y, R * s); if (live() && !aim) { pen.strokeStyle = `rgb(255 250 235 / ${0.35 + 0.25 * Math.sin(time / 260)})`; pen.lineWidth = 0.045; pen.beginPath(); pen.arc(ball.x, ball.y, 0.36, 0, 7); pen.stroke(); } }
      for (const [x, y, r] of hole.caps || []) { const k = bumps[[x, y]] || 0; bumps[[x, y]] = Math.max(0, k - dt * 5); const s = r * (1 + Math.sin(k * PI) * 0.13); pen.fillStyle = "rgb(0 0 0 / .28)"; disc(pen, x + 0.07, y + 0.15, s); pen.fillStyle = "#b8492f"; disc(pen, x, y, s); pen.fillStyle = "rgb(255 220 190 / .16)"; disc(pen, x - s * 0.2, y - s * 0.24, s * 0.66); pen.fillStyle = "#f6ead2"; for (const [a, b, c] of [[0, 0, 0.2], [0.5, 0.3, 0.13], [-0.52, 0.22, 0.14], [0.1, -0.6, 0.13], [-0.2, 0.62, 0.11], [0.55, -0.35, 0.1]]) disc(pen, x + a * s, y + b * s, c * s); }
      for (const m of ball.moving()) { if (m.length === 2) { for (const [o, c, l] of [[0.12, "rgb(0 0 0 / .3)", 0.2], [0, "#e9dcc0", 0.18]]) { pen.strokeStyle = c; pen.lineWidth = l; pen.beginPath(); pen.moveTo(m[0][0] + o * 0.5, m[0][1] + o); pen.lineTo(m[1][0] + o * 0.5, m[1][1] + o); pen.stroke(); } pen.fillStyle = "#b8492f"; disc(pen, hole.mill[0], hole.mill[1], 0.22); } else { pen.fillStyle = "rgb(0 0 0 / .3)"; pen.save(); pen.translate(0.07, 0.14); trace(pen, m); pen.fill(); pen.restore(); pen.fillStyle = "#c98f3d"; trace(pen, m); pen.fill(); pen.strokeStyle = "rgb(60 34 12 / .55)"; pen.lineWidth = 0.09; for (let k = 1; k < 4; k++) { const y = m[0][1] + (m[2][1] - m[0][1]) * k / 4; pen.beginPath(); pen.moveTo(m[0][0] + 0.08, y + 0.12); pen.lineTo(m[1][0] - 0.08, y - 0.12); pen.stroke(); } } }
      { const [x, y] = hole.cup, up = clamp(1.5 - Math.hypot(ball.x - x, ball.y - y), 0, 1) * 0.8 * (ball.home ? 0 : 1); pen.strokeStyle = "rgb(0 0 0 / .25)"; pen.lineWidth = 0.06; pen.beginPath(); pen.moveTo(x, y); pen.lineTo(x + 0.8, y + 0.2); pen.stroke(); pen.strokeStyle = "#f3ecdc"; pen.beginPath(); pen.moveTo(x, y - up); pen.lineTo(x, y - 1.45 - up); pen.stroke(); pen.fillStyle = "#c2472f"; pen.beginPath(); pen.moveTo(x, y - 1.45 - up); pen.quadraticCurveTo(x + 0.4, y - 1.38 - up + Math.sin(time / 260) * 0.08, x + 0.78, y - 1.17 - up); pen.lineTo(x, y - 0.95 - up); pen.fill(); } pen.restore(); bits.draw(pen, dt);
      const y = -tall / 2 + bar * 0.56, sum = total(), diff = sum - par(card.length); say(pen, `${at + 1}. ${hole.name}`, -w / 2 + z, y, z * 1.05, CREAM, "600", "left"); say(pen, `Par ${hole.par}    ${strokes} ${strokes === 1 ? "stroke" : "strokes"}`, 0, y, z, GOLD, "600"); say(pen, card.length ? `${sum} so far${diff ? `, ${Math.abs(diff)} ${diff < 0 ? "under" : "over"} par` : ", on par"}` : record.best ? `Best ${record.best}` : "", w / 2 - z, y, z * 0.9, DIM, "", "right");
      if (sunk && !done) { const n = strokes - hole.par; banner(pen, strokes === 1 ? "Hole in one!" : n < 0 ? `${-n} under par` : n === 0 ? "Par" : `${n} over par`, 0, py(4.6), z * 1.6, n <= 0 ? GOLD : CREAM); }
      if (done) { banner(pen, `${sum} strokes for nine holes, par is ${par()}`, 0, py(4.2), z * 1.45, GOLD); if (mine) banner(pen, best ? "Your best round. Click for another" : "Click for another round", 0, py(5.4), z); } else if (!mine) banner(pen, "Click to play", 0, tall / 2 - z * 1.2, z); else if (!at && !strokes && !aim) banner(pen, "Drag back from the ball, and let go", 0, tall / 2 - z * 1.2, z);
    },
    poke(x, y) { if (!mine) { mine = true; card = []; done = false; begin(0); return; } if (done) { if (rest > 0.7) { done = false; card = []; begin(0); } return; } if (sunk > 0.4) return next(); if (live() && Math.hypot(x - px(ball.x), y - py(ball.y)) < U * 2.2) aim = { x, y, down: true }; },
  };
  function pull(m) { return [(px(ball.x) - m.x) / U * 4.2, (py(ball.y) - m.y) / U * 4.2]; }
}

// ---------------------------------------------------------------- the defended path, on the same field
const PATHS = [
  [[-0.6, 2], [4, 2], [4, 6.5], [8, 6.5], [8, 2.5], [12, 2.5], [12, 7], [14.6, 7]],
  [[-0.6, 7], [3, 7], [3, 1.8], [6.5, 1.8], [6.5, 5], [10, 5], [10, 1.8], [13.5, 1.8], [13.5, 6.6]],
];
/** cost, how far, shots a second, how hard, and what is special */
export const GUARDS = {
  nut: { name: "Nut thrower", cost: 50, far: 2.7, rate: 1.7, hard: 11, about: "Quick, hits one" }, cone: { name: "Cone launcher", cost: 90, far: 3.2, rate: 0.55, hard: 24, wide: 1.05, about: "Slow, hits all around" }, sap: { name: "Sap sprayer", cost: 60, far: 2.2, rate: 1.1, hard: 3, slow: 0.45, about: "Makes them slow" },
};
const PESTS = { ant: { hp: 26, v: 1.5, pay: 5, size: 0.2, dye: "#3c2a22" }, beetle: { hp: 95, v: 0.85, pay: 10, size: 0.31, dye: "#3f6b57" }, wasp: { hp: 42, v: 2.3, pay: 8, size: 0.22, dye: "#d6a02c" }, snail: { hp: 420, v: 0.48, pay: 34, size: 0.42, dye: "#9a6b4b" } };
/** Who comes in a wave: a list of [kind, seconds after the start]. */
export function wave(n) { const out = []; let t = 0; const add = (kind, many, gap) => { for (let k = 0; k < many; k++) { out.push([kind, t]); t += gap; } t += 0.8; }; add("ant", 5 + Math.floor(n * 1.2), Math.max(0.28, 0.8 - n * 0.03)); if (n > 1) add("beetle", Math.floor(n * 0.8), 0.95); if (n > 3) add("wasp", Math.floor(n * 0.9), 0.45); if (n % 5 === 0) add("snail", n / 5, 2.4); return out; }
/** The game without the pictures. step(dt) answers what happened in it: ["shot" | "hit" | "gone" | "through", …]. */
export class Path {
  constructor(which = 0) { this.way = PATHS[which]; this.coins = 150; this.nuts = 10; this.wave = 0; this.held = 0; this.guards = []; this.pests = []; this.shots = []; this.coming = []; this.clock = 0; this.over = false; this.long = 0; this.legs = this.way.slice(1).map((b, i) => { const a = this.way[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]); this.long += l; return { a, l, dx: (b[0] - a[0]) / l, dy: (b[1] - a[1]) / l }; }); }
  spot(s) { for (const g of this.legs) { if (s <= g.l) return [g.a[0] + g.dx * s, g.a[1] + g.dy * s, g.dx, g.dy]; s -= g.l; } const g = this.legs.at(-1); return [...this.way.at(-1), g.dx, g.dy]; }
  free(x, y) { if (x < 0 || y < 0 || x > 15 || y > 8) return false; const cx = x + 0.5, cy = y + 0.5; return !this.guards.some((g) => g.x === x && g.y === y) && this.legs.every((g) => { const t = clamp((cx - g.a[0]) * g.dx + (cy - g.a[1]) * g.dy, 0, g.l); return Math.hypot(cx - g.a[0] - g.dx * t, cy - g.a[1] - g.dy * t) > 0.8; }) && Math.hypot(cx - this.way.at(-1)[0], cy - this.way.at(-1)[1]) > 1.2; }
  build(kind, x, y) { const g = GUARDS[kind]; if (this.coins < g.cost || !this.free(x, y) || this.over) return null; this.coins -= g.cost; const made = { kind, x, y, level: 1, wait: 0, a: 0, kick: 0, spent: g.cost }; this.guards.push(made); return made; }
  price(g) { return g.level < 4 ? Math.round(GUARDS[g.kind].cost * (0.7 + g.level * 0.45) / 5) * 5 : 0; }
  better(g) { const p = this.price(g); if (!p || p > this.coins) return false; this.coins -= p; g.spent += p; g.level++; return true; }
  sell(g) { this.coins += Math.floor(g.spent * 0.7); this.guards = this.guards.filter((o) => o !== g); }
  reach(g) { return GUARDS[g.kind].far * (1 + (g.level - 1) * 0.12); }
  call() { if (this.coming.length || this.pests.length || this.over) return false; this.wave++; this.coming = wave(this.wave); this.clock = 0; return true; }
  get quiet() { return !this.coming.length && !this.pests.length; }
  hurt(p, n, said) { p.hp -= n; p.hit = 1; if (p.hp <= 0 && !p.dead) { p.dead = true; this.coins += PESTS[p.kind].pay; said.push(["gone", p]); } }
  step(dt) {
    const said = []; if (this.over) return said; const busy = !this.quiet; this.clock += dt;
    while (this.coming.length && this.coming[0][1] <= this.clock) { const [kind] = this.coming.shift(), hp = PESTS[kind].hp * 1.155 ** (this.wave - 1); this.pests.push({ kind, hp, full: hp, s: 0, slow: 0, hit: 0, x: this.way[0][0], y: this.way[0][1], dx: 1, dy: 0, t: this.pests.length * 0.7 }); }
    for (const p of this.pests) { p.slow = Math.max(0, p.slow - dt); p.hit = Math.max(0, p.hit - dt * 6); p.s += PESTS[p.kind].v * (p.slow ? 1 - GUARDS.sap.slow : 1) * dt; [p.x, p.y, p.dx, p.dy] = this.spot(p.s); if (p.s >= this.long) { p.dead = true; this.nuts = Math.max(0, this.nuts - (p.kind === "snail" ? 3 : 1)); said.push(["through", p]); } }
    for (const g of this.guards) {
      const k = GUARDS[g.kind], far = this.reach(g); g.wait -= dt; g.kick = Math.max(0, g.kick - dt * 6); let aim = null; for (const p of this.pests) if (!p.dead && Math.hypot(p.x - g.x - 0.5, p.y - g.y - 0.5) < far && (!aim || (g.kind === "sap" && (p.slow > 0) !== (aim.slow > 0) ? aim.slow > 0 : p.s > aim.s))) aim = p;
      if (aim) { g.a = Math.atan2(aim.y - g.y - 0.5, aim.x - g.x - 0.5); if (g.wait <= 0) { g.wait = 1 / (k.rate * (1 + (g.level - 1) * 0.16)); g.kick = 1; this.shots.push({ kind: g.kind, x: g.x + 0.5, y: g.y + 0.5, to: aim, hard: k.hard * 1.55 ** (g.level - 1), t: 0 }); said.push(["shot", g]); } }
    }
    for (const s of this.shots) { const v = s.kind === "cone" ? 6 : 10, dx = s.to.x - s.x, dy = s.to.y - s.y, far = Math.hypot(dx, dy); s.t += dt; if (far <= v * dt + 0.1) { s.done = true; const k = GUARDS[s.kind]; if (k.wide) { for (const p of this.pests) if (!p.dead && Math.hypot(p.x - s.to.x, p.y - s.to.y) < k.wide) this.hurt(p, s.hard, said); } else if (!s.to.dead) this.hurt(s.to, s.hard, said); if (k.slow && !s.to.dead) s.to.slow = 1.5; said.push(["hit", { ...s, x: s.to.x, y: s.to.y }]); } else { s.x += dx / far * v * dt; s.y += dy / far * v * dt; s.a = Math.atan2(dy, dx); } }
    this.shots = this.shots.filter((s) => !s.done); this.pests = this.pests.filter((p) => !p.dead);
    if (!this.nuts) { this.over = true; said.push(["over"]); } else if (busy && this.quiet) { this.held = this.wave; this.coins += 25 + this.wave * 4; said.push(["held"]); } return said;
  }
  /** What a computer player does with its coins: the spots with the most path in reach first. */
  clever() {
    const count = (k) => this.guards.filter((g) => g.kind === k).length, kind = count("nut") < 2 ? "nut" : count("cone") * 2 < count("nut") ? "cone" : count("sap") * 3 < count("nut") + count("cone") ? "sap" : "nut";
    if (this.guards.length > 5 && Math.random() < 0.6) { const g = this.guards.filter((o) => this.price(o) && this.price(o) <= this.coins).sort((a, b) => a.level - b.level)[0]; if (g) return this.better(g); } if (this.coins < GUARDS[kind].cost) return false;
    let top = null, most = -1; for (let x = 0; x < 16; x++) for (let y = 0; y < 9; y++) if (this.free(x, y)) { let n = Math.random() * 1.5; for (let s = 0; s < this.long; s += 0.4) { const [a, b] = this.spot(s); if (Math.hypot(a - x - 0.5, b - y - 0.5) < GUARDS[kind].far) n++; } if (n > most) { most = n; top = [x, y]; } } return Boolean(top && this.build(kind, ...top));
  }
}
function guardToy(w, tall) {
  const z = clamp(Math.min(w / 860, tall / 560) * 16, 11, 22), bar = z * 3.1, U = Math.min(w / 16, (tall - bar) / 9), X = -8 * U, Y = -tall / 2 + (tall - bar - 9 * U) / 2, record = scores("guard"), bits = sparks(), keys = buttons(z), cell = (v, o) => Math.floor((v - o) / U);
  let which = 0, game, back, mine = false, chosen = "nut", picked = null, wait = 0.4, notes = [], best = false, ended = 0;
  function paint() {
    const sharp = Math.min(2, Math.max(1, 950 / tall)); back = sheet(w, tall, sharp, (p) => {
      p.translate(w / 2 + X, tall / 2 + Y); p.scale(U, U); p.save(); plate(p, 0.04, 0.04, 15.92, 8.92, 0.4); p.clip(); const g = p.createLinearGradient(0, 0, 4, 9); g.addColorStop(0, "#4a6b46"); g.addColorStop(1, "#38553a"); p.fillStyle = g; p.fillRect(0, 0, 16, 9); for (let k = 0; k < 1300; k++) { p.fillStyle = k % 3 ? "rgb(20 40 18 / .16)" : "rgb(200 225 160 / .09)"; const x = between(0, 16), y = between(0, 9); p.beginPath(); p.moveTo(x, y); p.lineTo(x + 0.03, y - 0.13); p.lineTo(x + 0.06, y); p.fill(); }
      p.lineJoin = "round"; p.lineCap = "round"; for (const [wide, dye] of [[1.02, "rgb(20 30 14 / .3)"], [0.92, "#8d7352"], [0.78, "#a98c66"]]) { p.strokeStyle = dye; p.lineWidth = wide; p.beginPath(); for (const [x, y] of game.way) p.lineTo(x, y); p.stroke(); } for (let k = 0; k < 260; k++) { const [x, y] = game.spot(between(0, game.long)); p.fillStyle = k % 2 ? "rgb(70 50 26 / .22)" : "rgb(240 220 180 / .2)"; disc(p, x + between(-0.35, 0.35), y + between(-0.35, 0.35), between(0.02, 0.06)); }
      for (let k = 0; k < 26; k++) { const x = Math.floor(between(0, 16)), y = Math.floor(between(0, 9)); if (!game.free(x, y)) continue; const cx = x + between(0.3, 0.7), cy = y + between(0.3, 0.7); if (k % 3 === 0) { p.fillStyle = "#6e6f66"; p.beginPath(); p.ellipse(cx, cy, 0.17, 0.12, 0.3, 0, 7); p.fill(); p.fillStyle = "rgb(255 255 255 / .15)"; p.beginPath(); p.ellipse(cx - 0.03, cy - 0.03, 0.1, 0.06, 0.3, 0, 7); p.fill(); } else { const c = ["#e8d9ae", "#d98f7c", "#b9a4cf"][k % 3]; p.fillStyle = c; for (let a = 0; a < 5; a++) disc(p, cx + Math.cos(a * 1.257) * 0.055, cy + Math.sin(a * 1.257) * 0.055, 0.042); p.fillStyle = "#c98f2d"; disc(p, cx, cy, 0.035); } } p.restore();
    });
  }
  const begin = () => { which = 1 - which; game = new Path(which); picked = null; notes = []; best = false; ended = 0; paint(); }; begin();
  const px = (x) => X + x * U, py = (y) => Y + y * U;
  function guard(pen, g, ghost = 1) {
    pen.save(); pen.translate(g.x + 0.5, g.y + 0.5); pen.globalAlpha = ghost; pen.fillStyle = "rgb(0 0 0 / .28)"; pen.beginPath(); pen.ellipse(0.04, 0.12, 0.42, 0.36, 0, 0, 7); pen.fill(); pen.fillStyle = "#6b4c34"; disc(pen, 0, 0.03, 0.4); pen.fillStyle = "#d3b283"; disc(pen, 0, -0.03, 0.36); pen.strokeStyle = "rgb(110 76 44 / .6)"; pen.lineWidth = 0.025; for (const r of [0.12, 0.2, 0.28]) { pen.beginPath(); pen.arc(0.02, -0.02, r, 0, 7); pen.stroke(); }
    pen.save(); pen.rotate(g.a); const back2 = -g.kick * 0.09; pen.translate(back2, 0);
    if (g.kind === "nut") { pen.strokeStyle = "#5a3d28"; pen.lineWidth = 0.09; pen.lineCap = "round"; pen.beginPath(); pen.moveTo(-0.16, 0); pen.lineTo(0.1, 0); pen.moveTo(0.1, 0); pen.lineTo(0.3, -0.17); pen.moveTo(0.1, 0); pen.lineTo(0.3, 0.17); pen.stroke(); pen.strokeStyle = "#c2472f"; pen.lineWidth = 0.04; pen.beginPath(); pen.moveTo(0.3, -0.17); pen.lineTo(0.04 + g.kick * 0.2, 0); pen.lineTo(0.3, 0.17); pen.stroke(); pen.fillStyle = "#a5652c"; disc(pen, 0.06, 0, 0.075); }
    else if (g.kind === "cone") { pen.fillStyle = "#4d5b63"; plate(pen, -0.2, -0.15, 0.52, 0.3, 0.1); pen.fill(); pen.fillStyle = "#36424a"; plate(pen, 0.24, -0.18, 0.13, 0.36, 0.04); pen.fill(); pen.fillStyle = "#7d8c94"; disc(pen, -0.1, 0, 0.12); }
    else { pen.fillStyle = "#b9791f"; disc(pen, -0.06, 0, 0.2); pen.fillStyle = "#eab44c"; disc(pen, -0.1, -0.05, 0.12); pen.fillStyle = "#6e4a1c"; plate(pen, 0.1, -0.06, 0.26, 0.12, 0.03); pen.fill(); }
    pen.restore(); for (let k = 1; k < g.level; k++) { pen.fillStyle = GOLD; disc(pen, (k - g.level / 2) * 0.17, 0.4, 0.055); } pen.restore();
  }
  function pest(pen, p) {
    const k = PESTS[p.kind], s = k.size, step = Math.sin((p.s + p.t) * 16); pen.save(); pen.translate(p.x, p.y); pen.fillStyle = "rgb(0 0 0 / .25)"; pen.beginPath(); pen.ellipse(0, s * (p.kind === "wasp" ? 1.8 : 0.55), s * 1.1, s * 0.45, 0, 0, 7); pen.fill(); pen.rotate(Math.atan2(p.dy, p.dx)); if (p.kind === "wasp") pen.translate(0, step * 0.02);
    pen.strokeStyle = "#231a15"; pen.lineWidth = s * 0.13; pen.lineCap = "round"; if (p.kind !== "snail" && p.kind !== "wasp") for (const q of [-1, 0, 1]) for (const e of [-1, 1]) { pen.beginPath(); pen.moveTo(q * s * 0.4, 0); pen.lineTo(q * s * 0.6 + step * e * (q ? 1 : -1) * s * 0.2, e * s * 0.95); pen.stroke(); }
    pen.fillStyle = k.dye;
    if (p.kind === "ant") { disc(pen, -s * 0.75, 0, s * 0.5); disc(pen, 0, 0, s * 0.34); disc(pen, s * 0.62, 0, s * 0.4); } else if (p.kind === "beetle") { pen.fillStyle = "#24332c"; disc(pen, s * 0.75, 0, s * 0.42); pen.fillStyle = k.dye; pen.beginPath(); pen.ellipse(-s * 0.1, 0, s * 0.95, s * 0.74, 0, 0, 7); pen.fill(); pen.fillStyle = "rgb(255 255 255 / .2)"; pen.beginPath(); pen.ellipse(-s * 0.1, -s * 0.28, s * 0.6, s * 0.2, 0, 0, 7); pen.fill(); pen.strokeStyle = "#1c2a24"; pen.lineWidth = s * 0.08; pen.beginPath(); pen.moveTo(-s, 0); pen.lineTo(s * 0.6, 0); pen.stroke(); }
    else if (p.kind === "wasp") { pen.fillStyle = `rgb(235 240 245 / ${0.45 + step * 0.2})`; for (const e of [-1, 1]) { pen.beginPath(); pen.ellipse(0, e * s * 0.75, s * 0.4, s * 0.85, e * 0.4, 0, 7); pen.fill(); } pen.fillStyle = k.dye; pen.beginPath(); pen.ellipse(-s * 0.4, 0, s * 0.85, s * 0.44, 0, 0, 7); pen.fill(); pen.fillStyle = "#2a2018"; for (const q of [-0.8, -0.4, 0]) pen.fillRect(q * s - s * 0.08, -s * 0.4, s * 0.17, s * 0.8); disc(pen, s * 0.58, 0, s * 0.34); }
    else { pen.fillStyle = "#c9ad86"; pen.beginPath(); pen.ellipse(s * 0.2, s * 0.2, s * 1.2, s * 0.36, 0, 0, 7); pen.fill(); pen.fillStyle = k.dye; disc(pen, -s * 0.15, -s * 0.05, s * 0.75); pen.strokeStyle = "#5e3d28"; pen.lineWidth = s * 0.12; pen.beginPath(); for (let a = 0; a < 11; a += 0.3) pen.lineTo(-s * 0.15 + Math.cos(a) * s * 0.06 * a, -s * 0.05 + Math.sin(a) * s * 0.06 * a); pen.stroke(); }
    if (p.slow) { pen.fillStyle = "rgb(234 180 76 / .45)"; disc(pen, 0, 0, s * 1.05); } if (p.hit) { pen.fillStyle = `rgb(255 255 255 / ${p.hit * 0.45})`; disc(pen, 0, 0, s * 0.9); } pen.restore(); if (p.hp < p.full) { const x = p.x - 0.3, y = p.y - s - 0.25; pen.fillStyle = "rgb(0 0 0 / .5)"; plate(pen, x, y, 0.6, 0.08, 0.04); pen.fill(); pen.fillStyle = p.hp / p.full > 0.4 ? "#a9c77e" : "#d9694a"; plate(pen, x, y, 0.6 * Math.max(0.05, p.hp / p.full), 0.08, 0.04); pen.fill(); }
  }
  function act(id) { if (GUARDS[id]) { chosen = id; picked = null; sfx.tick(3, 0.2); } else if (id === "wave") { if (game.call()) sfx.whoosh(0.3); } else if (id === "better" && game.better(picked)) { sfx.chime(5 + picked.level, 0.24); bits.add(px(picked.x + 0.5), py(picked.y + 0.5), GOLD, 12, U * 3, U * 0.05); } else if (id === "sell") { game.sell(picked); picked = null; sfx.clack(0.3); } else if (id === "again") begin(); }
  return {
    now: () => ({ mine, over: game.over, wave: game.wave, held: game.held, coins: game.coins, nuts: game.nuts, guards: game.guards.length, quiet: game.quiet, picked: Boolean(picked), unit: U, spot: (x, y) => [px(x + 0.5), py(y + 0.5)], free: (x, y) => game.free(x, y), buttons: keys.list().map((b) => [b.id, b.x, b.y, b.on]) }),
    frame(pen, dt, { mouse }) {
      for (const [what, at] of game.step(dt)) {
        if (what === "shot") at.kind === "cone" ? sfx.thud(0.13) : sfx.tick(at.kind === "sap" ? 1 : 4, 0.08); else if (what === "hit") { bits.add(px(at.x), py(at.y), at.kind === "sap" ? "#eab44c" : at.kind === "cone" ? "#c9a26a" : "#a5652c", at.kind === "cone" ? 9 : 3, U * 2.4, U * 0.04); if (at.kind === "cone") notes.push({ ring: true, x: at.x, y: at.y, t: 0 }); } else if (what === "gone") { sfx.pop(0.8); notes.push({ text: `+${PESTS[at.kind].pay}`, x: at.x, y: at.y, t: 0 }); }
        else if (what === "through") { sfx.quack(); notes.push({ text: "−1 nut", x: at.x - 0.4, y: at.y - 0.4, t: 0, bad: true }); } else if (what === "held") { for (const k of [4, 7, 9]) sfx.chime(k, 0.22, (k - 4) * 0.04); wait = mine ? 9 : 1.4; } else if (what === "over") { sfx.boom(0.4); ended = 0; if (mine) best = record.offer(game.held); }
      }
      if (!mine) { wait -= dt; if (game.over) { ended += dt; if (ended > 3.5) begin(); } else if (wait < 0) { wait = 0.45; if (!game.clever() && game.quiet && game.guards.length > 1) game.call(); } } else if (game.over) ended += dt;
      pen.drawImage(back, -w / 2, -tall / 2, w, tall); pen.save(); pen.translate(X, Y); pen.scale(U, U);
      const cx = mouse ? cell(mouse.x, X) : -1, cy = mouse ? cell(mouse.y, Y) : -1, free = mine && mouse && !game.over && game.free(cx, cy), over = mouse && game.guards.find((g) => g.x === cx && g.y === cy), show = picked || over; if (mine && !game.over && mouse && cy < 9 && cy >= 0 && free) { pen.fillStyle = game.coins >= GUARDS[chosen].cost ? "rgb(243 236 220 / .16)" : "rgb(200 80 50 / .2)"; plate(pen, cx + 0.04, cy + 0.04, 0.92, 0.92, 0.14); pen.fill(); }
      if (show || (free && !picked)) { const far = show ? game.reach(show) : GUARDS[chosen].far, x = (show ? show.x : cx) + 0.5, y = (show ? show.y : cy) + 0.5; pen.fillStyle = "rgb(243 236 220 / .08)"; disc(pen, x, y, far); pen.strokeStyle = "rgb(243 236 220 / .35)"; pen.lineWidth = 0.03; pen.beginPath(); pen.arc(x, y, far, 0, 7); pen.stroke(); }
      { const [x, y] = game.way.at(-1); pen.fillStyle = "rgb(0 0 0 / .25)"; pen.beginPath(); pen.ellipse(x, y + 0.2, 0.75, 0.35, 0, 0, 7); pen.fill(); pen.fillStyle = "#7c5a3b"; pen.beginPath(); pen.ellipse(x, y + 0.08, 0.68, 0.36, 0, 0, 7); pen.fill(); for (let k = 0; k < game.nuts; k++) { const row = k < 4 ? 0 : k < 7 ? 1 : k < 9 ? 2 : 3, of = [4, 3, 2, 1][row], at = k - [0, 4, 7, 9][row], nx = x + (at - (of - 1) / 2) * 0.27, ny = y - row * 0.19; pen.fillStyle = "#b5743a"; disc(pen, nx, ny + 0.02, 0.135); pen.fillStyle = "#6b4627"; pen.beginPath(); pen.arc(nx, ny - 0.02, 0.135, PI, 0); pen.fill(); } }
      for (const g of [...game.guards].sort((a, b) => a.y - b.y)) guard(pen, g); if (free && !picked && game.coins >= GUARDS[chosen].cost) guard(pen, { kind: chosen, x: cx, y: cy, a: 0, kick: 0, level: 1 }, 0.55); for (const p of game.pests) pest(pen, p);
      for (const s of game.shots) { pen.fillStyle = s.kind === "nut" ? "#b5743a" : s.kind === "sap" ? "#eab44c" : "#7a5636"; if (s.kind === "cone") { const up = Math.sin(Math.min(1, s.t * 2) * PI) * 0.25; pen.save(); pen.translate(s.x, s.y - up); pen.rotate(s.t * 9); pen.beginPath(); pen.ellipse(0, 0, 0.17, 0.12, 0, 0, 7); pen.fill(); pen.restore(); } else disc(pen, s.x, s.y, 0.085); }
      notes = notes.filter((n) => (n.t += dt * 1.3) < 1); for (const n of notes) if (n.ring) { pen.strokeStyle = `rgb(245 225 180 / ${0.6 * (1 - n.t)})`; pen.lineWidth = 0.07; pen.beginPath(); pen.arc(n.x, n.y, Math.min(1, n.t * 2.5) * 1.05, 0, 7); pen.stroke(); } pen.restore(); for (const n of notes) if (n.text) { pen.globalAlpha = 1 - n.t; say(pen, n.text, px(n.x), py(n.y - 0.3 - n.t * 0.7), z * 0.95, n.bad ? "#f0a08a" : "#f7e2a8", "700"); pen.globalAlpha = 1; } bits.draw(pen, dt);
      const y = tall / 2 - bar * 0.48, status = `Wave ${game.wave}`; say(pen, status, -w / 2 + z * 0.6, y - z * 0.6, z, CREAM, "600", "left"); say(pen, `${game.coins} coins`, -w / 2 + z * 0.6, y + z * 0.65, z, GOLD, "600", "left"); say(pen, record.best ? `Best ${record.best}` : "", w / 2 - z * 0.6, y, z * 0.85, DIM, "", "right");
      if (!mine) keys.set(pen, [["join", "Defend the nuts yourself", true, true]], 0, y, w * 0.6); else if (game.over) keys.set(pen, [["again", "Try again", true, true]], 0, y, w * 0.6);
      else if (picked) { const p = game.price(picked); keys.set(pen, [["better", p ? `Make it stronger, ${p}` : "As strong as it gets", Boolean(p) && game.coins >= p, true], ["sell", `Sell for ${Math.floor(picked.spent * 0.7)}`]], 0, y, w * 0.66); } else keys.set(pen, [...Object.entries(GUARDS).map(([id, g]) => [id, `${id === chosen ? "● " : ""}${g.name} ${g.cost}`, game.coins >= g.cost || id === chosen]), ["wave", game.wave ? "Next wave" : "Start", game.quiet, true]], w * 0.02, y, w * 0.76); keys.draw(pen, dt, mouse);
      if (game.over) { banner(pen, `The nuts are gone. You held ${game.held} ${game.held === 1 ? "wave" : "waves"}`, 0, py(4), z * 1.4, GOLD); if (best) banner(pen, "Your best so far", 0, py(5.2), z); } else if (mine && !game.guards.length) banner(pen, "Put guards beside the path, then press Start", 0, py(0.7), z * 1.05);
    },
    poke(x, y) {
      if (!mine) { mine = true; begin(); return; } const id = keys.hit(x, y); if (id) return act(id); if (game.over) return; const cx = cell(x, X), cy = cell(y, Y), there = game.guards.find((g) => g.x === cx && g.y === cy); if (there) { picked = picked === there ? null : there; sfx.tick(5, 0.18); return; } if (picked) { picked = null; return; }
      if (game.build(chosen, cx, cy)) { sfx.tock(2, 0.35); bits.add(px(cx + 0.5), py(cy + 0.5), "#d3b283", 8, U * 2.5, U * 0.05); } else if (cy < 9) sfx.thud(0.12);
    },
  };
}

export const FIELDS = {
  golf: { name: "Mini golf", since: "1.17", hint: "Drag back from the ball and let go. Nine holes, with a pond, a windmill and mushrooms.", make: golfToy },
  guard: { name: "Guard the nuts", since: "1.17", hint: "A small tower defence: put guards beside the path before the beetles come. Click a guard to make it stronger.", make: guardToy },
};
