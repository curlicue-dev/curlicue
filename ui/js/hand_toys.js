// Toys for the hands: a magnet, things that open for ever, and presents to unwrap. How a toy works is told at the top of toys.js.
import { any, between, COLOURS, disc, sparks, rushing } from "./toybox.js";
import { sfx } from "./sound.js";

const clamp = (v, low, high) => Math.max(low, Math.min(high, v)), mix = (a, b, t) => a + (b - a) * t, soft = (t) => t * t * (3 - 2 * t), part = (t, a, b) => clamp((t - a) / (b - a), 0, 1);
const say = (pen, text, x, y, size, align = "left", alpha = 0.8, colour = "#858b92") => { pen.globalAlpha = alpha; pen.fillStyle = colour; pen.font = `600 ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillText(text, x, y); pen.globalAlpha = 1; };
const sheet = (w, h, sharp = 1, often = false) => { const canvas = document.createElement("canvas"); canvas.width = Math.ceil(w * sharp); canvas.height = Math.ceil(h * sharp); const q = canvas.getContext("2d", { willReadFrequently: often }); q.scale(sharp, sharp); return [canvas, q]; };

// name: [length between its two ends, thickness (or both ends: [left, right]), does a magnet pull it, how it is drawn]. Lengths in units of the picture.
const line = (q, wide, colour, ...p) => { q.strokeStyle = colour; q.lineWidth = wide; q.lineCap = q.lineJoin = "round"; q.beginPath(); p.forEach(([x, y], i) => (i ? q.lineTo(x, y) : q.moveTo(x, y))); q.stroke(); };
const THINGS = {
  clip: [30, 7, true, (q, c) => { for (const [wide, colour] of [[3.4, "rgba(0,0,0,.35)"], [2.5, c]]) { q.strokeStyle = colour; q.lineWidth = wide; q.lineCap = "round"; q.beginPath(); q.moveTo(-10, -2.5); q.lineTo(12, -2.5); q.arc(12, 0.8, 3.3, -1.57, 1.57); q.lineTo(-15, 4.1); q.arc(-15, -0.9, 5, 1.57, 4.71); q.lineTo(15, -5.9); q.arc(15, -0.6, 5.3, -1.57, 0.6); q.stroke(); } }],
  nail: [44, 3.6, true, (q) => { line(q, 4.6, "#6f777e", [-20, 0], [19, 0]); line(q, 2, "#c9d0d5", [-19, -1], [17, -1]); q.fillStyle = "#6f777e"; q.beginPath(); q.moveTo(18, -2.3); q.lineTo(26, 0); q.lineTo(18, 2.3); q.fill(); line(q, 4, "#8b949b", [-23, -5.5], [-23, 5.5]); }],
  screw: [32, 5, true, (q) => { line(q, 6.4, "#9a7b34", [-12, 0], [15, 0]); for (let x = -9; x < 17; x += 3.6) line(q, 1.4, "#e6c873", [x, -4], [x + 2, 4]); q.fillStyle = "#c39c45"; q.beginPath(); q.moveTo(-20, -8); q.lineTo(-10, -3.4); q.lineTo(-10, 3.4); q.lineTo(-20, 8); q.fill(); line(q, 1.6, "#6d5520", [-20, -3], [-20, 3]); }],
  key: [42, 8, true, (q, c) => { line(q, 5, c, [-6, 0], [25, 0]); line(q, 4, c, [16, 0], [16, 7]); line(q, 4, c, [23, 0], [23, 8]); q.lineWidth = 5; q.beginPath(); q.arc(-16, 0, 9, 0, 6.3); q.stroke(); line(q, 1.2, "rgba(255,255,255,.55)", [-5, -1.5], [23, -1.5]); }],
  pin: [38, 6, true, (q) => { line(q, 2.2, "#aab3ba", [-18, 5], [18, 5]); line(q, 2.2, "#dbe1e5", [-18, -4], [16, -5]); q.lineWidth = 2.2; q.beginPath(); q.arc(-19, 0.5, 4.6, 1.2, 5.1); q.stroke(); q.fillStyle = "#c9d1d7"; q.beginPath(); q.roundRect(14, -7, 9, 14, 4); q.fill(); }],
  spoon: [66, 7, true, (q) => { line(q, 4.6, "#8e979e", [-34, 0], [14, 0]); line(q, 1.8, "#e8edf0", [-33, -0.8], [14, -0.8]); q.fillStyle = "#a9b2b9"; q.beginPath(); q.ellipse(27, 0, 14, 9, 0, 0, 6.3); q.fill(); q.fillStyle = "#dfe5e9"; q.beginPath(); q.ellipse(25, -2, 8, 4, 0, 0, 6.3); q.fill(); }],
  scissors: [56, 8, true, (q, c) => { line(q, 5, "#aeb7be", [-4, -3], [32, 3]); line(q, 5, "#d5dce1", [-4, 3], [32, -3]); q.strokeStyle = c; q.lineWidth = 4.4; for (const s of [1, -1]) { q.beginPath(); q.ellipse(-18, 7 * s, 11, 6.4, 0.35 * -s, 0, 6.3); q.stroke(); } q.fillStyle = "#59626a"; disc(q, 2, 0, 2.4); }],
  nut: [0, 11, true, (q) => { q.fillStyle = "#8d979f"; q.beginPath(); for (let k = 0; k < 6; k++) q.lineTo(Math.cos(k * 1.0472) * 12, Math.sin(k * 1.0472) * 12); q.fill(); q.fillStyle = "#c3ccd2"; q.beginPath(); for (let k = 0; k < 6; k++) q.lineTo(Math.cos(k * 1.0472) * 9.5 - 1, Math.sin(k * 1.0472) * 9.5 - 1); q.fill(); q.fillStyle = "#33383d"; disc(q, 0, 0, 5.4); }],
  washer: [0, 11, true, (q) => { q.strokeStyle = "#b4bdc4"; q.lineWidth = 5.5; q.beginPath(); q.arc(0, 0, 8.2, 0, 6.3); q.stroke(); q.strokeStyle = "rgba(255,255,255,.6)"; q.lineWidth = 1.3; q.beginPath(); q.arc(0, 0, 9, 3.3, 5); q.stroke(); }],
  cap: [0, 13, true, (q, c) => { q.fillStyle = c; q.beginPath(); for (let k = 0; k < 42; k++) { const r = k % 2 ? 14 : 12; q.lineTo(Math.cos(k * 0.1496) * r, Math.sin(k * 0.1496) * r); } q.fill(); q.fillStyle = "rgba(255,255,255,.22)"; disc(q, 0, 0, 9.4); q.fillStyle = "#fff"; q.font = "700 11px Segoe UI, sans-serif"; q.textAlign = "center"; q.textBaseline = "middle"; q.fillText("★", 0, 0.6); }],
  battery: [26, 8, true, (q) => { q.fillStyle = "#2e3338"; q.beginPath(); q.roundRect(-20, -8, 27, 16, 2.5); q.fill(); q.fillStyle = "#d58b3a"; q.beginPath(); q.roundRect(5, -8, 14, 16, 2.5); q.fill(); q.fillStyle = "#c9d0d5"; q.fillRect(19, -3.4, 3.4, 6.8); q.fillStyle = "rgba(255,255,255,.25)"; q.fillRect(-19, -5.6, 37, 2.8); say(q, "+", 12, 0.6, 11, "center", 0.9, "#fff"); }],
  // the big ones
  pan: [104, [7, 38], true, (q) => { line(q, 11, "#2b2f34", [-56, 0], [22, 0]); line(q, 3, "#5b636b", [-52, -2.5], [10, -2.5]); q.fillStyle = "#1d2023"; disc(q, -54, 0, 2.4); q.fillStyle = "#33383e"; disc(q, 52, 0, 39); q.fillStyle = "#4b535b"; disc(q, 52, 0, 35); q.fillStyle = "#3d444b"; disc(q, 52, 0, 31); q.strokeStyle = "rgba(255,255,255,.16)"; q.lineWidth = 3; q.beginPath(); q.arc(52, 0, 26, 3.4, 5); q.stroke(); }],
  hammer: [104, [7, 19], true, (q) => { line(q, 12, "#b9793f", [-52, 0], [44, 0]); line(q, 3, "#dba66a", [-50, -3], [40, -3]); q.fillStyle = "#59626a"; q.beginPath(); q.roundRect(42, -22, 18, 44, 4); q.fill(); q.fillStyle = "#8b959d"; q.beginPath(); q.roundRect(40, -30, 22, 15, 3); q.fill(); q.beginPath(); q.moveTo(42, 18); q.lineTo(60, 18); q.lineTo(55, 34); q.lineTo(50, 34); q.fill(); q.fillStyle = "rgba(255,255,255,.3)"; q.fillRect(44, -28, 4, 48); }],
  spanner: [100, [12, 17], true, (q) => { line(q, 13, "#8a949c", [-46, 0], [44, 0]); line(q, 4, "#c6ced4", [-40, -2], [38, -2]); q.strokeStyle = "#8a949c"; q.lineWidth = 9; q.beginPath(); q.arc(52, 0, 13, 0.75, 5.53); q.stroke(); q.lineWidth = 7; q.beginPath(); q.arc(-50, 0, 9, 0, 6.3); q.stroke(); }],
  padlock: [16, 22, true, (q) => { q.strokeStyle = "#aeb7be"; q.lineWidth = 7; q.beginPath(); q.arc(-8, 0, 14, 1.57, 4.71); q.stroke(); line(q, 7, "#aeb7be", [-8, -14], [4, -14]); line(q, 7, "#aeb7be", [-8, 14], [4, 14]); q.fillStyle = "#d3a13a"; q.beginPath(); q.roundRect(0, -22, 31, 44, 6); q.fill(); q.fillStyle = "#f0c866"; q.fillRect(4, -18, 5, 36); q.fillStyle = "#4a3710"; disc(q, 15, 0, 4.4); q.fillRect(15, -2, 10, 4); }],
  tin: [24, 23, true, (q) => { q.fillStyle = "#aab3ba"; q.beginPath(); q.roundRect(-32, -23, 64, 46, 4); q.fill(); q.fillStyle = "#cf3f36"; q.fillRect(-25, -23, 50, 46); q.fillStyle = "#fff"; q.fillRect(-25, -8, 50, 16); say(q, "BEANS", 0, 0.8, 12, "center", 1, "#cf3f36"); q.fillStyle = "rgba(255,255,255,.28)"; q.fillRect(-32, -18, 64, 5); }],
  cog: [0, 31, true, (q) => { q.fillStyle = "#78838b"; for (let k = 0; k < 10; k++) { q.save(); q.rotate(k * 0.6283); q.beginPath(); q.moveTo(-6.5, -22); q.lineTo(-4.4, -33); q.lineTo(4.4, -33); q.lineTo(6.5, -22); q.fill(); q.restore(); } disc(q, 0, 0, 26); q.fillStyle = "#9da7ae"; disc(q, 0, 0, 21); q.fillStyle = "#1e1d1b"; disc(q, 0, 0, 7.5); q.fillStyle = "#6a747c"; for (let k = 0; k < 5; k++) disc(q, Math.cos(k * 1.2566) * 14, Math.sin(k * 1.2566) * 14, 3.6); }],
  pot: [22, 37, true, (q) => { line(q, 8, "#3d444a", [-54, -10], [-44, -10]); line(q, 8, "#3d444a", [44, -10], [54, -10]); q.fillStyle = "#4f8fb8"; q.beginPath(); q.roundRect(-46, -20, 92, 56, [4, 4, 16, 16]); q.fill(); q.fillStyle = "#79b4d8"; q.fillRect(-46, -20, 92, 8); q.fillStyle = "rgba(255,255,255,.25)"; q.fillRect(-38, -8, 8, 34); q.fillStyle = "#3f7698"; q.beginPath(); q.ellipse(0, -21, 45, 9, 0, Math.PI, 0); q.fill(); q.fillStyle = "#2f3439"; q.beginPath(); q.roundRect(-9, -37, 18, 9, 4); q.fill(); }],
  // these do not care for magnets
  duck: [0, 30, false, (q) => { q.fillStyle = "#f4c531"; q.beginPath(); q.ellipse(-2, 10, 27, 18, 0, 0, 6.3); q.fill(); disc(q, 10, -12, 15); q.beginPath(); q.moveTo(-24, 6); q.lineTo(-33, -7); q.lineTo(-14, -3); q.fill(); q.fillStyle = "#ee7f2e"; q.beginPath(); q.ellipse(27, -9, 8, 4, 0, 0, 6.3); q.fill(); q.fillStyle = "#26221c"; disc(q, 14, -16, 2.6); q.fillStyle = "#dca51f"; q.beginPath(); q.ellipse(-7, 9, 13, 8, -0.2, 0, 6.3); q.fill(); }],
  cork: [16, 9, false, (q) => { q.fillStyle = "#c59b67"; q.beginPath(); q.roundRect(-16, -9, 32, 18, 4); q.fill(); q.fillStyle = "rgba(110,70,30,.5)"; for (const [x, y] of [[-9, -3], [-2, 4], [5, -5], [10, 3], [-12, 5]]) disc(q, x, y, 1.4); }],
  button: [0, 12, false, (q, c) => { q.fillStyle = c; disc(q, 0, 0, 12); q.strokeStyle = "rgba(255,255,255,.4)"; q.lineWidth = 1.6; q.beginPath(); q.arc(0, 0, 9, 0, 6.3); q.stroke(); q.fillStyle = "rgba(0,0,0,.45)"; for (const [x, y] of [[-3, -3], [3, -3], [-3, 3], [3, 3]]) disc(q, x, y, 1.6); }],
  pencil: [54, 5, false, (q) => { q.fillStyle = "#e6b23c"; q.fillRect(-24, -5, 42, 10); q.fillStyle = "#cf9a2b"; q.fillRect(-24, 1.5, 42, 3.5); q.fillStyle = "#e9cfa5"; q.beginPath(); q.moveTo(18, -5); q.lineTo(31, 0); q.lineTo(18, 5); q.fill(); q.fillStyle = "#33302c"; q.beginPath(); q.moveTo(27, -1.6); q.lineTo(31, 0); q.lineTo(27, 1.6); q.fill(); q.fillStyle = "#b9c0c5"; q.fillRect(-29, -5, 6, 10); q.fillStyle = "#e38a94"; q.beginPath(); q.roundRect(-34, -5, 6, 10, 2); q.fill(); }],
};
/** A horseshoe magnet over a drawer full of household things. What hangs on it becomes a small magnet too, so whole chains form. */
function magnetToy(w, tall) {
  const U = Math.min(w / 1000, tall / 600) * 1.12, floor = tall / 2 - 16 * U, names = Object.keys(THINGS), rough = (t, s) => t.e[0] + (t.e[1] - t.e[0]) * s, pictures = new Map(), items = [], bits = sparks(), METAL = ["#c9d1d7", "#eab021", "#d8412f", "#62b5e0", "#4668d6", "#f09aa6"];
  const count = Math.round(clamp((w / U) * 0.062, 38, 62));
  for (let i = 0; i < count; i++) {
    const name = i < names.length ? names[i] : any(["clip", "clip", "clip", "clip", "nail", "nail", "screw", "screw", "key", "pin", "nut", "nut", "washer", "cap", "cap", "battery", "spoon", "button", "cork"]), [long, thick2, iron, draw] = THINGS[name], both = [].concat(thick2), rl = both[0], rr = both[both.length - 1], r = Math.max(rl, rr), colour = any(name === "key" ? ["#d8b24c", "#b9c1c7", "#c98b5a"] : METAL), id = name + colour;
    if (!pictures.has(id)) { const size = long + r * 2 + 26, [canvas, q] = sheet(size * U, size * U, 1.5); q.scale(U, U); q.translate(size / 2, size / 2); draw(q, colour); pictures.set(id, [canvas, size * U]); }
    const x = between(-0.45, 0.45) * w, y = between(-0.1, 0.4) * tall, a = between(0, 6.28), L = long * U;
    items.push({ name, iron, id, L, r: r * U, e: [rl * U, rr * U], light: clamp(13 / (r + long * 0.12), 0.16, 1), turn: a, hop: 99, was: 99, noise: 0, p: [x - Math.cos(a) * L / 2, y - Math.sin(a) * L / 2, x + Math.cos(a) * L / 2, y + Math.sin(a) * L / 2], o: null });
  }
  for (const i of items) i.o = [...i.p];
  const M = { x: 0, y: -0.2 * tall, vx: 0, vy: 0, on: true, glow: 1 }, gapX = 40 * U, legs = 74 * U, thick = 15 * U; let plan = 0, step = 0, goal = [0, -0.2 * tall], by = 0, off = 0, best = 0;
  const [horse, q] = sheet(150 * U, 170 * U, 1.5); q.scale(U, U); q.translate(75, 62);
  for (const [wide, colour] of [[34, "#8f2320"], [30, "#d8352f"]]) { q.strokeStyle = colour; q.lineWidth = wide; q.beginPath(); q.moveTo(-40, 62); q.lineTo(-40, 0); q.arc(0, 0, 40, Math.PI, 0); q.lineTo(40, 62); q.stroke(); }
  q.strokeStyle = "rgba(255,255,255,.35)"; q.lineWidth = 5; q.beginPath(); q.arc(0, 0, 47, 3.5, 5); q.stroke(); for (const x of [-40, 40]) { q.fillStyle = "#cfd6db"; q.fillRect(x - 15, 52, 30, 26); q.fillStyle = "#8c959c"; q.fillRect(x + 9, 52, 6, 26); say(q, x < 0 ? "N" : "S", x, 38, 17, "center", 0.95, "#fff"); }
  const [wood, d] = sheet(w, 34 * U); d.fillStyle = "#a87a4d"; d.fillRect(0, 0, w, 40 * U); d.fillStyle = "#c39564"; d.fillRect(0, 0, w, 5 * U); for (let i = 0; i < 26; i++) line(d, 1, "rgba(80,45,15,.25)", [between(0, 1) * w, (8 + i) * U], [between(0, 1) * w, (8 + i) * U]);

  /** Keeps a ball at p[k] of a thing out of a capsule from (ax, ay) to (bx, by). */
  function shove(t, k, ax, ay, bx, by2, reach) {
    const dx = bx - ax, dy = by2 - ay, m = dx * dx + dy * dy, u = m ? clamp(((t.p[k] - ax) * dx + (t.p[k + 1] - ay) * dy) / m, 0, 1) : 0, x = t.p[k] - ax - dx * u, y = t.p[k + 1] - ay - dy * u, far = Math.hypot(x, y), need = reach + t.e[k / 2];
    if (far < need + 2.5 * U) t.touch = true; if (far >= need || !far) return; const push = (need - far) / far; t.p[k] += x * push; t.p[k + 1] += y * push;
  }
  function solve(h) {
    const px = [M.x - gapX, M.x + gapX], py = M.y + legs, range = 0.36 * Math.max(tall, w * 0.45), hung = M.on ? items.filter((t) => t.hop < 6) : [];
    for (const t of items) {
      const ends = t.L ? 2 : 1, held = t.hop < 7 && M.on;
      for (let e = 0; e < ends; e++) {
        const k = e * 2; let ax = 0, ay = 1500 * U, x = t.p[k], y = t.p[k + 1];
        if (M.on && t.iron) {
          let top = 0, sx = 0, sy = 0;
          for (let n = 0; n < 2; n++) { const dx = px[n] - x, dy = py - y, real = Math.hypot(dx, dy), far = Math.max(0, real - t.e[e] * 0.7), f = real < range ? 1 / (1 + (far / (0.115 * range)) ** 2) * (1 - far / range) + 0.045 * (1 - far / range) : 0; if (f > top) { top = f; sx = dx / (real || 1); sy = dy / (real || 1); } }
          for (const s of hung) if (s !== t && s.hop < t.hop) for (let m = 0; m < (s.L ? 4 : 2); m += 2) { const dx = s.p[m] - x, dy = s.p[m + 1] - y; const near2 = 70 * U + t.r + s.r; if (Math.abs(dx) > near2 || Math.abs(dy) > near2) continue; const real = Math.hypot(dx, dy), far = Math.max(0, real - (t.e[e] + s.e[m / 2]) * 0.7), f = 0.75 * 0.8 ** s.hop / (1 + (far / (26 * U)) ** 2); if (f > top) { top = f; sx = dx / (real || 1); sy = dy / (real || 1); } }
          ax += sx * top * 21000 * U; ay += sy * top * 21000 * U;
        }
        let vx = (x - t.o[k]) / h, vy = (y - t.o[k + 1]) / h; if (held) { vx += (M.vx - vx) * Math.min(1, h * 26); vy += (M.vy - vy) * Math.min(1, h * 26); }
        const v = Math.hypot(vx, vy), most = 2300 * U; if (v > most) { vx *= most / v; vy *= most / v; }
        t.o[k] = x; t.o[k + 1] = y; t.p[k] += (vx * 0.998 + ax * h) * h; t.p[k + 1] += (vy * 0.998 + ay * h) * h;
      }
      t.touch = false;
    }
    for (let round = 0; round < 3; round++) {
      for (let i = 0; i < items.length; i++) {
        const a = items[i], ar = a.L ? 2 : 0, ax = a.p[ar] - a.p[0], ay = a.p[ar + 1] - a.p[1], am = ax * ax + ay * ay;
        for (let j = i + 1; j < items.length; j++) {
          const b = items[j], wide = a.r + b.r + (a.L + b.L) / 2 + 2 * U, cx = (a.p[0] + a.p[ar]) / 2, cy = (a.p[1] + a.p[ar + 1]) / 2, br = b.L ? 2 : 0; if (Math.abs(cx - (b.p[0] + b.p[br]) / 2) > wide || Math.abs(cy - (b.p[1] + b.p[br + 1]) / 2) > wide) continue;
          const bx = b.p[br] - b.p[0], by2 = b.p[br + 1] - b.p[1], bm = bx * bx + by2 * by2, rx = a.p[0] - b.p[0], ry = a.p[1] - b.p[1], ab = ax * bx + ay * by2, c = ax * rx + ay * ry, f = bx * rx + by2 * ry, den = am * bm - ab * ab;
          let s = am ? (den > 1e-6 ? clamp((ab * f - c * bm) / den, 0, 1) : 0.5) : 0, t = bm ? (ab * s + f) / bm : 0; if (bm && (t < 0 || t > 1)) { t = clamp(t, 0, 1); if (am) s = clamp((ab * t - c) / am, 0, 1); }
          let nx = rx + ax * s - bx * t, ny = ry + ay * s - by2 * t, far = Math.hypot(nx, ny); const reach = rough(a, s) + rough(b, t); if (far > reach + 3 * U) continue; if (!far) { nx = 0.1; ny = 1; far = 1; }
          if (!round && a.iron && b.iron) { if (a.hop + 1 < b.near) b.near = a.hop + 1; if (b.hop + 1 < a.near) a.near = b.hop + 1; }
          if (far >= reach) continue;
          const wa = [1 - s, s], wb = [1 - t, t], la = a.light, lb = b.light, sum = la * (wa[0] ** 2 + (a.L ? s * s : 0)) + lb * (wb[0] ** 2 + (b.L ? t * t : 0)), push = ((reach - far) / far / (sum || 1)) * 0.75;
          for (let e = 0; e < (a.L ? 2 : 1); e++) { a.p[e * 2] += nx * push * wa[e] * la; a.p[e * 2 + 1] += ny * push * wa[e] * la; } for (let e = 0; e < (b.L ? 2 : 1); e++) { b.p[e * 2] -= nx * push * wb[e] * lb; b.p[e * 2 + 1] -= ny * push * wb[e] * lb; }
        }
      }
      for (const t of items) {
        if (t.L) { const dx = t.p[2] - t.p[0], dy = t.p[3] - t.p[1], far = Math.hypot(dx, dy) || 1, half = ((far - t.L) / far) * 0.5; t.p[0] += dx * half; t.p[1] += dy * half; t.p[2] -= dx * half; t.p[3] -= dy * half; }
        for (let k = 0; k < (t.L ? 4 : 2); k += 2) {
          shove(t, k, px[0], M.y, px[0], py - thick * 0.9, thick); shove(t, k, px[1], M.y, px[1], py - thick * 0.9, thick); if (Math.abs(t.p[k + 1] - M.y) < 80 * U) shove(t, k, px[0], M.y - 22 * U, px[1], M.y - 22 * U, 34 * U);
          const low = floor - t.e[k / 2]; if (t.p[k + 1] > low) { const fast = (t.p[k + 1] - t.o[k + 1]) / h; if (!round && fast > 330 * U && t.noise <= 0) { sfx.clack(clamp(fast / (2600 * U), 0.05, 0.4)); t.noise = 0.2; if (t.r > 18 * U) sfx.thud(0.25); } t.p[k + 1] = low; if (!round) t.o[k + 1] = t.p[k + 1] + Math.min(0, (fast * h) * -0.0) + Math.max(0, fast) * h * 0.18; t.o[k] += (t.p[k] - t.o[k]) * 0.16; }
          const side = w / 2 - t.r; if (Math.abs(t.p[k]) > side) t.p[k] = Math.sign(t.p[k]) * side; if (t.p[k + 1] < -tall / 2 - 60 * U) t.p[k + 1] = -tall / 2 - 60 * U;
        }
      }
    }
  }
  return {
    poke() { M.on = !M.on; off = 0; sfx.tock(M.on ? 5 : 0); if (!M.on) sfx.whoosh(0.15); },
    frame(pen, dt, { time, mouse }) {
      by = mouse ? 1.5 : by - dt;
      if (by > 0) { if (mouse) goal = [mouse.x, mouse.y - legs]; if (!M.on && (off += dt) > 5) { M.on = true; sfx.tock(5); } plan = 0; step = 0; }
      else {                                                      // left alone, it carries things from one side to the other
        plan -= dt; if (plan <= 0) { step = (step + 1) % 4; if (step === 1) { const loose = items.filter((t) => t.iron), t = any(loose); M.on = true; goal = [clamp(t.p[0], -0.38 * w, 0.38 * w), floor - legs - 30 * U]; plan = 2.3; } if (step === 2) { goal = [M.x, -0.24 * tall]; plan = 1.7; } if (step === 3) { goal = [M.x > 0 ? between(-0.36, -0.12) * w : between(0.12, 0.36) * w, -0.27 * tall]; plan = 2.4; } if (step === 0) { M.on = false; plan = 1.5; sfx.tock(0); } }
      }
      const [gx, gy] = [clamp(goal[0], -w / 2 + 50 * U, w / 2 - 50 * U), clamp(goal[1], -tall / 2 + 40 * U, floor - legs - 6 * U)], quick = by > 0 ? 13 : 3.2; let vx = (gx - M.x) * quick, vy = (gy - M.y) * quick; const v = Math.hypot(vx, vy), most = 1500 * U; if (v > most) { vx *= most / v; vy *= most / v; } M.vx += (vx - M.vx) * Math.min(1, dt * 18); M.vy += (vy - M.vy) * Math.min(1, dt * 18);
      const h = Math.min(dt, 0.025) / 3; for (let n = 0; n < 3; n++) { M.x += M.vx * h; M.y += M.vy * h; if (n === 0) for (const t of items) t.near = 99; solve(h); if (n === 0) for (const t of items) t.hop = M.on && t.iron ? Math.min(t.touch ? 0 : 99, t.near > 8 ? 99 : t.near) : 99; else for (const t of items) if (t.touch && M.on && t.iron) t.hop = 0; }
      for (const t of items) { t.noise -= dt; if (t.hop < 7 && t.was >= 7 && t.noise <= 0) { sfx.clack(0.32); t.noise = 0.25; bits.add(t.p[0], t.p[1], "#fff3c4", 3, 90 * U, 1.8 * U); } t.was = t.hop; if (!t.L) t.turn += (t.p[0] - t.o[0]) / t.r; }
      const hangs = items.filter((t) => t.hop < 7).length; best = Math.max(best, hangs); M.glow += ((M.on ? 1 : 0) - M.glow) * Math.min(1, dt * 9);
      pen.drawImage(wood, -w / 2, floor, w, 34 * U);
      if (M.glow > 0.03) { pen.lineCap = "round"; for (let k = 0; k < 4; k++) { const u = (time * 0.0007 + k / 4) % 1, r = (18 + u * 78) * U; pen.strokeStyle = `rgba(110,170,240,${0.5 * M.glow * (1 - u) * Math.min(1, u * 5)})`; pen.lineWidth = 2 * U; pen.beginPath(); for (const x of [-gapX, gapX]) { pen.moveTo(M.x + x + r * Math.cos(0.45), M.y + legs + r * Math.sin(0.45)); pen.arc(M.x + x, M.y + legs, r, 0.45, 2.69); } pen.stroke(); } }
      for (const t of items) { const [canvas, size] = pictures.get(t.id), x = t.L ? (t.p[0] + t.p[2]) / 2 : t.p[0], y = t.L ? (t.p[1] + t.p[3]) / 2 : t.p[1]; pen.save(); pen.translate(x, y); pen.rotate(t.L ? Math.atan2(t.p[3] - t.p[1], t.p[2] - t.p[0]) : t.turn); pen.drawImage(canvas, -size / 2, -size / 2, size, size); pen.restore(); }
      pen.save(); pen.translate(M.x, M.y); pen.rotate(clamp(M.vx / (9000 * U), -0.16, 0.16)); if (!M.on) pen.globalAlpha = 0.72; pen.drawImage(horse, -75 * U, -62 * U, 150 * U, 170 * U); pen.restore();
      bits.draw(pen, dt); say(pen, `${hangs} hanging · most so far ${best}`, -w / 2 + 14, -tall / 2 + 18, Math.max(11, 14 * U));
    },
  };
}

/** Every wall has something that opens, and behind it is the next wall. The camera flies through, for ever. */
function openToy(w, tall) {
  const Q = 0.4, a = (w * Q) / 2, b = (tall * Q) / 2, R = Math.hypot(a, b) * 1.01, S = Math.min(w, tall * 1.5) / 1000; let far = 0;                        // far: how much of the wall can be seen
  const from = (step) => -Math.ceil(far / step) * step, tiles = {};
  /** A small picture, repeated over the whole wall. */
  const tiled = (pen, name, wide, high, draw) => { const t = (tiles[name] ??= (() => { const [canvas, q] = sheet(Math.round(wide * 3), Math.round(high * 3)); q.scale(canvas.width / wide, canvas.height / high); draw(q); return { canvas, x: wide / canvas.width, y: high / canvas.height }; })()); t.fill ??= pen.createPattern(t.canvas, "repeat"); t.fill?.setTransform?.(new DOMMatrix([t.x, 0, 0, t.y, 0, 0])); pen.fillStyle = t.fill || "#888"; pen.fillRect(-far, -far, far * 2, far * 2); };
  const box = (p) => p.rect(-a, -b, a * 2, b * 2), ring = (p) => { p.moveTo(R, 0); p.arc(0, 0, R, 0, 6.2832); };
  const frame = (pen, wide, colour) => { pen.strokeStyle = colour; pen.lineWidth = wide; pen.strokeRect(-a - wide / 2, -b - wide / 2, a * 2 + wide, b * 2 + wide); };
  const fill = (pen, colour) => { pen.fillStyle = colour; pen.fillRect(-far, -far, far * 2, far * 2); };
  const inside = (pen, draw) => { pen.save(); pen.beginPath(); box(pen); pen.clip(); draw(); pen.restore(); };
  const BRICK = ["#b45f43", "#a85239", "#bd6b4d"];
  const KINDS = {
    door: { hole: box, sound: () => sfx.tock(0, 0.5), wall(pen, c) { fill(pen, c.wall); pen.fillStyle = "rgba(255,255,255,.09)"; for (let x = from(56 * S); x < far; x += 56 * S) pen.fillRect(x, -far, 26 * S, far * 2); pen.fillStyle = "rgba(0,0,0,.16)"; pen.fillRect(-far, b + 12 * S, far * 2, far); frame(pen, 18 * S, "#f0e6d2"); frame(pen, 5 * S, "#cbbd9f"); },
      cover(pen, t, c) { const u = Math.cos(soft(t) * 1.52); for (const s of [-1, 1]) { pen.save(); pen.translate(s * a, 0); pen.transform(u, -s * (1 - u) * 0.12, 0, 1, 0, 0); pen.scale(-s, 1); pen.fillStyle = c.main; pen.fillRect(0, -b, a, b * 2); pen.fillStyle = "rgba(0,0,0,.16)"; for (const y of [-0.86, 0.06]) pen.fillRect(a * 0.16, b * y, a * 0.68, b * 0.8); pen.fillStyle = "rgba(255,255,255,.13)"; for (const y of [-0.82, 0.1]) pen.fillRect(a * 0.2, b * y, a * 0.6, b * 0.72); pen.fillStyle = "#f2cf63"; disc(pen, a * 0.92, 0, 7 * S); pen.fillStyle = `rgba(0,0,0,${0.35 * (1 - u)})`; pen.fillRect(0, -b, a, b * 2); pen.restore(); } } },
    vault: { hole: ring, sound: () => sfx.clack(0.7), wall(pen) { fill(pen, "#5b656e"); pen.fillStyle = "rgba(255,255,255,.12)"; const g = 74 * S; for (let y = -Math.ceil(far / g) * g; y < far; y += g) for (let x = -Math.ceil(far / g) * g; x < far; x += g) pen.fillRect(x, y, 6 * S, 6 * S); pen.strokeStyle = "#8d99a3"; pen.lineWidth = 26 * S; pen.beginPath(); pen.arc(0, 0, R + 13 * S, 0, 6.3); pen.stroke(); pen.fillStyle = "#3d454c"; for (let k = 0; k < 16; k++) disc(pen, Math.cos(k * 0.3927) * (R + 13 * S), Math.sin(k * 0.3927) * (R + 13 * S), 5 * S); },
      cover(pen, t) { const turn = soft(part(t, 0, 0.45)) * 6, u = Math.cos(soft(part(t, 0.45, 1)) * 1.54); pen.save(); pen.translate(-R, 0); pen.scale(u, 1); pen.translate(R, 0); pen.fillStyle = "#a9b4bd"; disc(pen, 0, 0, R); pen.fillStyle = "#88949e"; disc(pen, 0, 0, R * 0.86); pen.fillStyle = "#b8c3cb"; disc(pen, 0, 0, R * 0.8); const out = 1 - part(t, 0.25, 0.45); pen.fillStyle = "#59636c"; for (let k = 0; k < 8; k++) { pen.save(); pen.rotate(k * 0.7854); pen.fillRect(R * (0.7 + 0.12 * out), -8 * S, R * 0.17, 16 * S); pen.restore(); } pen.rotate(turn); pen.strokeStyle = "#d8b24c"; pen.lineCap = "round"; pen.lineWidth = 11 * S; pen.beginPath(); pen.arc(0, 0, R * 0.36, 0, 6.3); pen.stroke(); for (let k = 0; k < 5; k++) { pen.beginPath(); pen.moveTo(0, 0); pen.lineTo(Math.cos(k * 1.2566) * R * 0.48, Math.sin(k * 1.2566) * R * 0.48); pen.stroke(); } pen.fillStyle = "#f2d582"; disc(pen, 0, 0, R * 0.1); pen.restore(); } },
    curtain: { hole: box, sound: () => sfx.whoosh(0.35), wall(pen) { fill(pen, "#2a1c2e"); pen.fillStyle = "rgba(255,210,120,.08)"; for (let k = 0; k < 9; k++) { pen.beginPath(); pen.moveTo(0, -far); pen.lineTo((k - 4) * 190 * S - 40 * S, far); pen.lineTo((k - 4) * 190 * S + 40 * S, far); pen.fill(); } frame(pen, 24 * S, "#b98a2f"); frame(pen, 9 * S, "#f0cf73"); pen.fillStyle = "#ffe9a8"; for (let k = -8; k <= 8; k++) disc(pen, (k / 8) * a, -b - 34 * S, 5 * S); },
      cover(pen, t, c, time) { const u = 1 - soft(t) * 0.97; for (const s of [-1, 1]) for (let k = 0; k < 9; k++) { const x = (k / 9) * a * u, wide = (a * u) / 9, sway = Math.sin(time * 0.002 + k) * 3 * S; pen.fillStyle = k % 2 ? "#b3262e" : "#8c1a24"; pen.beginPath(); pen.moveTo(s * (a - x), -b); pen.lineTo(s * (a - x - wide * 1.04), -b); pen.quadraticCurveTo(s * (a - x - wide) + sway, 0, s * (a - x - wide * 1.04) + sway * (1 - t), b); pen.lineTo(s * (a - x) + sway * (1 - t), b); pen.fill(); } pen.fillStyle = "#d8a93f"; pen.fillRect(-a, -b, a * 2, 13 * S); } },
    lift: { hole: box, sound: () => { sfx.chime(5, 0.3); sfx.chime(3, 0.3, 0.3); }, wall(pen, c) { fill(pen, "#d9d4c8"); pen.strokeStyle = "rgba(120,105,80,.25)"; pen.lineWidth = 2 * S; const g = 150 * S; pen.beginPath(); for (let k = -Math.ceil(far / g); k * g < far; k++) { pen.moveTo(k * g, -far); pen.lineTo(k * g, far); pen.moveTo(-far, k * g); pen.lineTo(far, k * g); } pen.stroke(); frame(pen, 14 * S, "#8a9299"); pen.fillStyle = "#20242a"; pen.beginPath(); pen.roundRect(-52 * S, -b - 62 * S, 104 * S, 38 * S, 6 * S); pen.fill(); say(pen, `▲ ${c.floor}`, 0, -b - 42 * S, 24 * S, "center", 1, "#ff8a4c"); pen.fillStyle = "#8a9299"; pen.fillRect(a + 34 * S, -22 * S, 22 * S, 48 * S); pen.fillStyle = "#ffcf5c"; disc(pen, a + 45 * S, -8 * S, 6 * S); },
      cover(pen, t) { inside(pen, () => { for (const s of [-1, 1]) { const x = s * soft(t) * a; pen.fillStyle = s < 0 ? "#aab3ba" : "#b7c0c6"; pen.fillRect(s < 0 ? -a + x : x, -b, a, b * 2); pen.fillStyle = "rgba(255,255,255,.2)"; for (let k = 1; k < 5; k++) pen.fillRect((s < 0 ? -a : 0) + x + (a * k) / 5, -b, 3 * S, b * 2); pen.fillStyle = "rgba(0,0,0,.4)"; pen.fillRect(x + (s < 0 ? -2 * S : 0), -b, 2 * S, b * 2); } }); } },
    zip: { hole: box, sound: () => sfx.slash(0.4), wall(pen, c) { fill(pen, c.main); const g = 14 * S; tiled(pen, "cloth", g, g, (q) => { q.strokeStyle = "rgba(255,255,255,.13)"; q.lineWidth = 1.6 * S; q.beginPath(); for (const k of [-1, 0, 1]) { q.moveTo((k - 0.5) * g, -g * 0.5); q.lineTo((k + 1.5) * g, g * 1.5); } q.stroke(); }); pen.setLineDash([13 * S, 8 * S]); pen.strokeStyle = "#f3d9a0"; pen.lineWidth = 3 * S; pen.strokeRect(-a - 20 * S, -b - 20 * S, a * 2 + 40 * S, b * 2 + 40 * S); pen.setLineDash([]); },
      cover(pen, t, c) { inside(pen, () => { const down = mix(-b, b * 1.05, soft(part(t, 0, 0.62))), wide = part(t, 0.5, 1), edge = (y) => Math.min(a * 1.02, Math.max(0, (down - y) / (2 * b)) ** 0.8 * a * (0.55 + 0.75 * wide) + a * wide * wide); for (const s of [-1, 1]) { pen.fillStyle = c.main; pen.beginPath(); pen.moveTo(s * a * 1.05, -b); for (let k = 0; k <= 16; k++) { const y = mix(-b, b, k / 16); pen.lineTo(s * edge(y), y); } pen.lineTo(s * a * 1.05, b); pen.fill(); pen.fillStyle = "rgba(0,0,0,.1)"; pen.fill(); pen.fillStyle = "#e6c25a"; for (let k = 0; k < 30; k++) { const y = mix(-b, b, (k + (s > 0 ? 0.5 : 0)) / 30); pen.fillRect(s * edge(y) - 5 * S, y, 10 * S, (b / 30) * 1.1); } } pen.fillStyle = "#f7dc86"; pen.beginPath(); pen.roundRect(-10 * S, down - 14 * S, 20 * S, 26 * S, 5 * S); pen.fill(); pen.beginPath(); pen.roundRect(-5 * S, down + 8 * S, 10 * S, 36 * S, 5 * S); pen.fill(); }); } },
    iris: { hole: ring, sound: () => sfx.whoosh(0.3), wall(pen) { fill(pen, "#1d2733"); pen.strokeStyle = "#33465a"; pen.lineWidth = 3 * S; pen.beginPath(); for (let k = 0; k < 12; k++) { const q = k * 0.5236; pen.moveTo(Math.cos(q) * R, Math.sin(q) * R); pen.lineTo(Math.cos(q) * far * 1.4, Math.sin(q) * far * 1.4); } for (const r of [1.35, 1.9, 2.5]) { pen.moveTo(R * r, 0); pen.arc(0, 0, R * r, 0, 6.3); } pen.stroke(); pen.strokeStyle = "#4fd0e0"; pen.lineWidth = 8 * S; pen.beginPath(); pen.arc(0, 0, R + 6 * S, 0, 6.3); pen.stroke(); },
      cover(pen, t) { const u = soft(t), r = R * 1.09 * u, turn = u * 1.1, at = (k, q) => [Math.cos(k * 0.7854 + turn) * q, Math.sin(k * 0.7854 + turn) * q]; pen.save(); pen.beginPath(); ring(pen); pen.clip(); for (let k = 0; k < 8; k++) { const [x, y] = at(k, r), [x2, y2] = at(k + 1, r), q = k * 0.7854 + turn; pen.fillStyle = k % 2 ? "#6b7f92" : "#7d92a5"; pen.beginPath(); pen.moveTo(x, y); pen.lineTo(x2, y2); pen.lineTo(x2 + Math.cos(q + 2.75) * R * 2.2 * -1, y2 + Math.sin(q + 2.75) * R * 2.2 * -1); pen.lineTo(x + Math.cos(q + 1.96) * R * 2.2 * -1, y + Math.sin(q + 1.96) * R * 2.2 * -1); pen.closePath(); pen.fill(); } pen.beginPath(); pen.rect(-R, -R, 2 * R, 2 * R); for (let k = 0; k < 8; k++) { const [x, y] = at(k, r); k ? pen.lineTo(x, y) : pen.moveTo(x, y); } pen.closePath(); pen.fillStyle = "#70869a"; pen.fill("evenodd"); pen.strokeStyle = "rgba(15,25,35,.75)"; pen.lineWidth = 3 * S; pen.beginPath(); for (let k = 0; k < 8; k++) { const [x, y] = at(k, r), q = k * 0.7854 + turn - 0.95; pen.moveTo(x, y); pen.lineTo(x + Math.cos(q) * R * 2, y + Math.sin(q) * R * 2); } pen.stroke(); pen.restore(); } },
    box: { hole: box, sound: () => sfx.thud(0.35), wall(pen) { fill(pen, "#8f6b45"); pen.strokeStyle = "rgba(60,35,10,.35)"; pen.lineWidth = 3 * S; pen.beginPath(); for (let y = from(86 * S); y < far; y += 86 * S) { pen.moveTo(-far, y); pen.lineTo(far, y); } pen.stroke(); pen.fillStyle = "rgba(0,0,0,.25)"; pen.fillRect(-a - 8 * S, -b - 2 * S, a * 2 + 30 * S, b * 2 + 26 * S); frame(pen, 9 * S, "#b98a55"); },
      cover(pen, t) { const flap = (u, turned) => { const c = Math.cos(u * 2.5), [x, y] = turned ? [b, a] : [a, b]; for (const s of [-1, 1]) { pen.save(); if (turned) pen.rotate(Math.PI / 2); pen.translate(0, s * y); pen.scale(1, c * -s); const lean = 1 + (1 - Math.abs(c)) * 0.12; pen.fillStyle = c > 0 ? (turned ? "#c89a63" : "#d6a870") : "#b5864f"; pen.beginPath(); pen.moveTo(-x, 0); pen.lineTo(x, 0); pen.lineTo(x * lean, y); pen.lineTo(-x * lean, y); pen.fill(); pen.strokeStyle = "rgba(80,50,20,.4)"; pen.lineWidth = 2 * S; pen.stroke(); pen.restore(); } }; flap(soft(part(t, 0.5, 1)), true); flap(soft(part(t, 0.25, 0.72)), false); const tape = 1 - part(t, 0, 0.28); pen.fillStyle = "rgba(240,225,180,.85)"; if (tape > 0) pen.fillRect(-a, -13 * S, a * 2 * tape, 26 * S); } },
    shutter: { hole: box, sound: () => sfx.crackle(0.2), wall(pen, c) { const g = 34 * S; tiled(pen, "wall", 80 * S, g * 2, (q) => { q.fillStyle = "#a8553f"; q.fillRect(0, 0, 80 * S, g * 2); q.fillStyle = "#c9b8a4"; for (const r of [0, 1]) { q.fillRect(0, r * g, 80 * S, 4 * S); q.fillRect(r * 40 * S, r * g, 4 * S, g); } }); frame(pen, 16 * S, "#4a525a"); pen.fillStyle = "#4a525a"; pen.fillRect(-a - 16 * S, -b - 58 * S, a * 2 + 32 * S, 46 * S); say(pen, ["CURLICUE GARAGE", "NIGHT MARKET", "TOY WORKSHOP", "SECRET BAKERY"][c.floor % 4], 0, -b - 35 * S, 24 * S, "center", 1, "#ffd98a"); },
      cover(pen, t, c) { inside(pen, () => { const up = -soft(t) * b * 2.03, slat = b / 8; for (let k = 0; k < 16; k++) { pen.fillStyle = c.main; pen.fillRect(-a, -b + k * slat + up, a * 2, slat); pen.fillStyle = "rgba(255,255,255,.2)"; pen.fillRect(-a, -b + k * slat + up, a * 2, slat * 0.3); pen.fillStyle = "rgba(0,0,0,.28)"; pen.fillRect(-a, -b + (k + 0.84) * slat + up, a * 2, slat * 0.16); } pen.fillStyle = "#30363c"; pen.fillRect(-a, b - 10 * S + up, a * 2, 10 * S); }); } },
    bricks: { hole: box, sound: () => sfx.smash(0.35), wall(pen, c) { const x1 = a / 4, y1 = b / 4; tiled(pen, "bricks", x1 * 3, y1 * 3, (q) => { q.fillStyle = "#d9cdb8"; q.fillRect(0, 0, x1 * 3, y1 * 3); for (let r = 0; r < 3; r++) for (let k = 0; k < 3; k++) { q.fillStyle = BRICK[(r + k * 2) % 3]; q.fillRect(k * x1 + 2 * S, r * y1 + 2 * S, x1 - 4 * S, y1 - 4 * S); } }); },
      cover(pen, t) { const x1 = a / 4, y1 = b / 4; for (let r = -4; r < 4; r++) for (let k = -4; k < 4; k++) { const mid = Math.hypot(r + 0.5, k + 0.5) / 5.6, u = Math.max(0, t * 1.35 - mid * 0.55 - (Math.abs(r * 5 + k * 11) % 7) * 0.02) / 0.75; if (u > 1.05) continue; pen.save(); pen.translate((k + 0.5) * x1 * (1 + u * 0.5), (r + 0.5) * y1 + u * u * tall * 0.62 - u * 26 * S); pen.rotate(u * ((Math.abs(r * 3 + k * 5) % 7) - 3) * 0.7); pen.scale(1 + u * 0.35, 1 + u * 0.35); pen.fillStyle = "#d9cdb8"; pen.fillRect(-x1 / 2, -y1 / 2, x1, y1); pen.fillStyle = BRICK[(r + k * 2 + 12) % 3]; pen.fillRect(-x1 / 2 + 2 * S, -y1 / 2 + 2 * S, x1 - 4 * S, y1 - 4 * S); pen.restore(); } } },
    ice: { hole: ring, sound: () => sfx.smash(0.5), wall(pen) { fill(pen, "#e9f2f7"); pen.fillStyle = "rgba(150,190,215,.35)"; for (let k = 0; k < 26; k++) { const q = k * 2.4, r = R * (1.15 + (k % 9) * 0.19); pen.beginPath(); pen.ellipse(Math.cos(q) * r, Math.sin(q) * r, 70 * S, 26 * S, q, 0, 6.3); pen.fill(); } pen.strokeStyle = "#fff"; pen.lineWidth = 22 * S; pen.beginPath(); pen.arc(0, 0, R + 11 * S, 0, 6.3); pen.stroke(); },
      cover(pen, t) { const cut = [0, 0.34, 0.68, 1.01], crack = part(t, 0, 0.45), fall = part(t, 0.42, 1), n = 11; for (let i = 0; i < 3; i++) for (let k = 0; k < n; k++) { const q0 = (k + i * 0.35) * (6.2832 / n), q1 = q0 + 6.2832 / n, m = (q0 + q1) / 2, u = Math.max(0, fall * 1.4 - (Math.abs(k * 5 + i * 3) % 8) * 0.05), lift = u * R * 0.35, r0 = cut[i] * R, r1 = cut[i + 1] * R; if (u > 1.2) continue; pen.save(); pen.translate(Math.cos(m) * lift, Math.sin(m) * lift + u * u * tall * 0.55); const mx = Math.cos(m) * (r0 + r1) / 2, my = Math.sin(m) * (r0 + r1) / 2; pen.translate(mx, my); pen.rotate(u * ((k % 5) - 2) * 0.6); pen.translate(-mx, -my); pen.beginPath(); pen.moveTo(Math.cos(q0) * r0, Math.sin(q0) * r0); if (i === 2) pen.arc(0, 0, r1, q0, q1); else { pen.lineTo(Math.cos(q0) * r1, Math.sin(q0) * r1); pen.lineTo(Math.cos(q1) * r1, Math.sin(q1) * r1); } pen.lineTo(Math.cos(q1) * r0, Math.sin(q1) * r0); pen.closePath(); pen.fillStyle = ["#bfe0ee", "#aed6e8", "#cce8f3"][(k + i) % 3]; pen.fill(); pen.strokeStyle = `rgba(255,255,255,${part(crack, i * 0.25, i * 0.25 + 0.4)})`; pen.lineWidth = 3.5 * S; pen.stroke(); pen.restore(); } } },
  };
  let bag = [], floor = 1, z = 0, t = 0, wait = 0.8, played = false, here, next;
  const make = () => { if (!bag.length) bag = Object.keys(KINDS).sort(() => Math.random() - 0.5); let kind = bag.pop(); if (here && kind === here.kind) { bag.unshift(kind); kind = bag.pop(); } const main = any(COLOURS); return { kind, floor: floor++, main, wall: any(COLOURS.filter((c) => c !== main)) }; };
  here = make(); next = make();
  const bound = Math.max(w, tall) / 2 + 4;
  return {
    slow: true, dots: 2.2e6,
    poke() { wait = 0; if (t > 0) t = Math.max(t, 0.45); },
    frame(pen, dt, { time, mouse }) {
      const quick = rushing(mouse) ? 2.6 : 1; wait -= dt * quick;
      if (wait <= 0) { if (!played) { played = true; KINDS[here.kind].sound(); } t = Math.min(1, t + dt * quick * 0.85); if (t > 0.62) z += dt * quick * 0.95; }
      if (z >= 1) { here = next; next = make(); z = 0; t = 0; wait = 0.55; played = false; sfx.bloop(here.floor % 10, 0.14); }
      const k = (1 / Q) ** soft(clamp(z, 0, 1)); pen.save(); pen.beginPath(); pen.rect(-w / 2, -tall / 2, w, tall); pen.clip(); pen.scale(k, k);
      const kind = KINDS[here.kind];
      far = bound / k; kind.wall(pen, here);
      if (t > 0) { pen.save(); pen.beginPath(); kind.hole(pen); pen.clip(); pen.scale(Q, Q); far = Math.min(bound / k, R) / Q; KINDS[next.kind].wall(pen, next); KINDS[next.kind].cover(pen, 0, next, time); pen.restore(); const dim = 0.6 * (1 - Math.min(1, t * 0.55 + z)); if (dim > 0.01) { pen.fillStyle = `rgba(0,0,0,${dim})`; pen.beginPath(); kind.hole(pen); pen.fill(); } }
      if (t < 1) kind.cover(pen, t, here, time);
      pen.restore(); const size = Math.max(11, 15 * S); pen.fillStyle = "rgba(20,20,24,.55)"; pen.beginPath(); pen.roundRect(-w / 2 + 10, -tall / 2 + 10, size * 7, size * 1.9, size); pen.fill(); say(pen, `Layer ${here.floor}`, -w / 2 + 10 + size * 3.5, -tall / 2 + 10 + size, size, "center", 0.95, "#fff");
    },
  };
}

const INSIDE = ["🧸", "🚂", "🦖", "🎸", "🪁", "🚀", "🎨", "🐧", "🛹", "🎮", "📷", "🦄", "⛵", "🎩", "🍩", "🥁", "🔭", "🐙", "🪀", "🎺", "🤖", "👑", "🌵", "🧩"];
/** Presents with several layers of paper. The paper tears where the hand goes. */
function wrapToy(w, tall) {
  const S = Math.min(w * 0.52, tall * 0.68), bits = sparks(), COLS = 12, ROWS = 10, shelf = []; let gift, scraps = [], hand = null, last = null, idle = 0, clock = 0, given = 0, paper = {};
  const midY = -tall * 0.045, inkOf = (c, f) => `rgb(${[1, 3, 5].map((i) => Math.round(clamp(parseInt(c.slice(i, i + 2), 16) * f, 0, 255))).join()})`;
  const [bow, bq] = sheet(S * 0.4, S * 0.4, 1.5);
  const PAPERS = [
    (q, W, H, c) => { q.fillStyle = "#fff"; for (let y = 0, r = 0; y < H + 20; y += S * 0.075, r++) for (let x = (r % 2) * S * 0.045; x < W + 20; x += S * 0.09) disc(q, x, y, S * 0.016); },
    (q, W, H, c) => { q.fillStyle = "rgba(255,255,255,.8)"; for (let x = -H; x < W; x += S * 0.1) { q.beginPath(); q.moveTo(x, 0); q.lineTo(x + S * 0.045, 0); q.lineTo(x + S * 0.045 + H, H); q.lineTo(x + H, H); q.fill(); } },
    (q, W, H, c) => { q.fillStyle = "#ffe9a0"; q.font = `${S * 0.075}px "Segoe UI Symbol", sans-serif`; for (let y = S * 0.06, r = 0; y < H + 20; y += S * 0.11, r++) for (let x = (r % 2) * S * 0.065; x < W; x += S * 0.13) q.fillText("★", x, y); },
    (q, W, H, c) => { q.fillStyle = inkOf(c, 0.75); const g = S * 0.06; for (let y = 0; y < H; y += g) for (let x = ((y / g) % 2) * g; x < W; x += g * 2) q.fillRect(x, y, g, g); },
    (q, W, H, c) => { q.lineWidth = S * 0.012; q.strokeStyle = "rgba(255,255,255,.75)"; for (let y = 0; y < H + 20; y += S * 0.07) { q.beginPath(); for (let x = 0; x <= W; x += 6) q.lineTo(x, y + Math.sin(x / (S * 0.03)) * S * 0.014); q.stroke(); } },
    (q, W, H, c) => { q.fillStyle = "#fff"; q.font = `${S * 0.08}px "Segoe UI Symbol", sans-serif`; for (let y = S * 0.07, r = 0; y < H + 20; y += S * 0.12, r++) for (let x = (r % 2) * S * 0.07; x < W; x += S * 0.14) q.fillText("♥", x, y); },
  ];
  function layer(k) {
    const W = S * (1 - 0.055 * k), H = S * 0.8 * (1 - 0.055 * k), colour = any(COLOURS.filter((c) => c !== paper.colour)), print = any(PAPERS.filter((x) => x !== paper.print)), [canvas, q] = sheet(W, H, 1); paper = { colour, print };                      // never the same paper twice in a row
    q.beginPath(); q.roundRect(0, 0, W, H, S * 0.018); q.clip(); q.fillStyle = colour; q.fillRect(0, 0, W, H); print(q, W, H, colour);
    const light = q.createLinearGradient(0, 0, W, H); light.addColorStop(0, "rgba(255,255,255,.22)"); light.addColorStop(0.5, "rgba(255,255,255,0)"); light.addColorStop(1, "rgba(0,0,0,.22)"); q.fillStyle = light; q.fillRect(0, 0, W, H); q.strokeStyle = "rgba(0,0,0,.13)"; q.lineWidth = 1.5; q.beginPath(); q.moveTo(0, H * 0.16); q.lineTo(W, H * 0.13); q.moveTo(W * 0.1, 0); q.lineTo(W * 0.13, H); q.stroke();
    return { W, H, colour, canvas, q, ribbon: any(COLOURS.filter((c) => c !== colour)), tied: true, open: new Uint8Array(COLS * ROWS), left: COLS * ROWS, slip: 0 };
  }
  function wrap() { gift = { layers: Array.from({ length: 2 + Math.floor(Math.random() * 3) }, (_, k) => layer(k)), thing: any(INSIDE.filter((x) => !shelf.includes(x))), rise: 0, come: 0, shake: 0, cheer: false }; }
  function paintBow(colour) { bq.clearRect(0, 0, S, S); bq.save(); bq.translate(S * 0.2, S * 0.2); for (const s of [-1, 1]) { bq.fillStyle = inkOf(colour, 0.85); bq.beginPath(); bq.moveTo(0, 0); bq.lineTo(s * S * 0.11, S * 0.15); bq.lineTo(s * S * 0.055, S * 0.16); bq.fill(); bq.fillStyle = colour; bq.beginPath(); bq.moveTo(0, 0); bq.bezierCurveTo(s * S * 0.06, -S * 0.15, s * S * 0.2, -S * 0.12, s * S * 0.17, 0); bq.bezierCurveTo(s * S * 0.15, S * 0.07, s * S * 0.06, S * 0.05, 0, 0); bq.fill(); bq.fillStyle = "rgba(0,0,0,.2)"; bq.beginPath(); bq.ellipse(s * S * 0.11, -S * 0.025, S * 0.035, S * 0.022, 0, 0, 6.3); bq.fill(); } bq.fillStyle = inkOf(colour, 1.12); bq.beginPath(); bq.roundRect(-S * 0.03, -S * 0.03, S * 0.06, S * 0.06, S * 0.018); bq.fill(); bq.restore(); }
  function untie(l) {
    l.tied = false; sfx.slash(0.35); sfx.pop(0.8); const T = S * 0.055;
    for (const [x, y, wide, high] of [[-l.W / 4, 0, l.W / 2, T], [l.W / 4, 0, l.W / 2, T], [0, -l.H / 4, T, l.H / 2], [0, l.H / 4, T, l.H / 2]]) scraps.push({ x, y: midY + y, vx: x * 3 + between(-60, 60), vy: between(-340, -160), a: 0, spin: between(-5, 5), turn: 0, roll: 0, shape: [[-wide / 2, -high / 2], [wide / 2, -high / 2], [wide / 2, high / 2], [-wide / 2, high / 2]], colour: l.ribbon, back: inkOf(l.ribbon, 0.75), life: 2 });
    paintBow(l.ribbon); scraps.push({ x: 0, y: midY, vx: between(-120, 120), vy: -420, a: 0, spin: between(-4, 4), turn: 0, roll: 0, bow: true, life: 2 }); bits.add(0, midY, l.ribbon, 14, 220, 3);
  }
  /** Tears a strip out of the paper, from one place to another. */
  function tear(l, x0, y0, x1, y1, wide) {
    const long = Math.hypot(x1 - x0, y1 - y0) || 1, ux = (x1 - x0) / long, uy = (y1 - y0) / long, n = Math.max(3, Math.ceil(long / (S * 0.035))), side = (s) => Array.from({ length: n + 1 }, (_, i) => { const u = i / n, half = (wide / 2) * (0.75 + 0.4 * Math.sin(u * 3)) * between(0.82, 1.18) * s; return [x0 + ux * long * u - uy * half, y0 + uy * long * u + ux * half]; });
    const shape = [...side(1), ...side(-1).reverse()], q = l.q, path = () => { q.beginPath(); for (const [x, y] of shape) q.lineTo(x + l.W / 2, y + l.H / 2); q.closePath(); };
    q.globalCompositeOperation = "source-atop"; q.strokeStyle = "#fbf8f0"; q.lineWidth = S * 0.02; q.lineJoin = "round"; path(); q.stroke(); q.globalCompositeOperation = "destination-out"; q.fillStyle = "#000"; path(); q.fill(); q.globalCompositeOperation = "source-over";
    let fresh = 0; for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) { const k = r * COLS + c; if (l.open[k]) continue; const x = ((c + 0.5) / COLS - 0.5) * l.W - x0, y = ((r + 0.5) / ROWS - 0.5) * l.H - y0, u = x * ux + y * uy, v = Math.abs(y * ux - x * uy); if (u > -S * 0.03 && u < long + S * 0.03 && v < wide * 0.52) { l.open[k] = 1; l.left--; fresh++; } }
    if (!fresh) return; const mx = (x0 + x1) / 2, my = (y0 + y1) / 2; sfx.slash(clamp(0.12 + long / S * 0.35, 0.1, 0.45));
    if (scraps.length < 70) scraps.push({ x: mx, y: my + midY, vx: ux * 260 + between(-70, 70), vy: uy * 200 - between(90, 240), a: 0, spin: between(-3.5, 3.5), turn: 0, roll: between(3, 8), shape: shape.map(([x, y]) => [x - mx, y - my]), colour: l.colour, back: "#f7f3ea", life: 2.2 });
    bits.add(mx, my + midY, any([l.colour, "#fff"]), 3, 130, 2.2);
  }
  const now = () => gift.layers.find((l) => !l.slip), within = (l, x, y) => Math.abs(x) < l.W * 0.6 && Math.abs(y - midY) < l.H * 0.62;
  function pull(l, x0, y0, x1, y1, wide) { if (l.tied) untie(l); else tear(l, x0, y0 - midY, x1, y1 - midY, wide); }
  wrap();
  return {
    poke(x, y) { idle = 1.6; last = { x, y }; const l = now(); if (!l) { if (gift.rise > 0.9) gift.hold = 0; return; } if (l.tied) { if (within(l, x, y)) untie(l); } else if (within(l, x, y)) { const q = between(0, 6.28), r = S * 0.13; pull(l, x - Math.cos(q) * r, y - Math.sin(q) * r, x + Math.cos(q) * r, y + Math.sin(q) * r, S * 0.15); } },
    frame(pen, dt, { time, mouse }) {
      clock += dt; idle -= dt; gift.come = Math.min(1, gift.come + dt * 1.7); const l = now();
      if (mouse?.down) { idle = 1.6; if (last && l) { const d = Math.hypot(mouse.x - last.x, mouse.y - last.y); if (d > S * 0.085) { if (within(l, mouse.x, mouse.y) || within(l, last.x, last.y)) pull(l, last.x, last.y, mouse.x, mouse.y, S * 0.16); last = { ...mouse }; } } else last = { ...mouse }; } else last = null;
      if (l && idle <= 0 && gift.come >= 1) {                     // nobody there: a hand does it
        if (!hand) {
          if (l.tied) hand = { x0: 0, y0: midY, x1: S * 0.24, y1: midY - S * 0.3, u: -0.3, tie: true };
          else { const shut = []; for (let k = 0; k < COLS * ROWS; k++) if (!l.open[k]) shut.push(k); const k = any(shut), x = ((k % COLS + 0.5) / COLS - 0.5) * l.W, y = ((Math.floor(k / COLS) + 0.5) / ROWS - 0.5) * l.H, q = Math.atan2(-y, -x) + between(-0.9, 0.9), r = S * between(0.32, 0.5); hand = { x0: x - Math.cos(q) * S * 0.06, y0: y + midY - Math.sin(q) * S * 0.06, x1: x + Math.cos(q) * r, y1: y + midY + Math.sin(q) * r, u: -0.35 }; }
        }
        const was = Math.max(0, hand.u); hand.u += dt * 2.7; const u = clamp(hand.u, 0, 1), at = (v) => [mix(hand.x0, hand.x1, v), mix(hand.y0, hand.y1, v)];
        if (hand.tie) { if (u > 0.25 && l.tied) untie(l); } else { hand.torn = hand.torn ?? 0; if (u - hand.torn > 0.34 || (u >= 1 && hand.torn < 1)) { tear(l, at(hand.torn)[0], at(hand.torn)[1] - midY, at(u)[0], at(u)[1] - midY, S * 0.17); hand.torn = u; } }
        if (hand.u > 1.12 || (was > 0 && !l)) hand = null;
      } else if (idle > 0) hand = null;
      if (l && !l.tied && l.left < COLS * ROWS * 0.24) { l.slip = 0.001; hand = null; sfx.whoosh(0.3); sfx.chime(gift.layers.indexOf(l) * 2, 0.25); bits.add(0, midY, l.colour, 24, 300, 3); }
      for (const x of gift.layers) if (x.slip) x.slip += dt;
      if (!l && now() === undefined) {
        gift.shake += dt; if (gift.shake > 0.75) { if (!gift.cheer) { gift.cheer = true; gift.hold = 2.2; sfx.party(); sfx.pop(1.2); for (const c of COLOURS) bits.add(0, midY - S * 0.1, c, 14, 520, 4); } gift.rise = Math.min(1, gift.rise + dt * 1.6); if (gift.rise >= 1 && (gift.hold -= dt) < 0) { gift.leave = (gift.leave || 0) + dt * 1.8; if (gift.leave >= 1) { shelf.push(gift.thing); given++; if (shelf.length > 9) shelf.shift(); wrap(); sfx.bloop(3, 0.3); } } }
      }
      // the floor, the shelf, the present
      const small = S * 0.1, place = (i) => [(i - 4) * small * 1.35, tall / 2 - small * 0.75]; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillStyle = "rgba(138,135,128,.28)"; pen.beginPath(); pen.roundRect(-small * 6.4, tall / 2 - small * 0.16, small * 12.8, small * 0.09, 3); pen.fill(); pen.fillStyle = "#000"; pen.font = `${small * 0.86}px "Segoe UI Emoji", sans-serif`; shelf.forEach((x, i) => pen.fillText(x, ...place(i)));
      const c = gift.come, bounce = 1 - (1 - c) ** 3, wob = gift.shake && !gift.cheer ? Math.sin(clock * 55) * 0.03 : 0, y0 = midY - (1 - bounce) * tall * 0.9; if (c >= 1 && !gift.landed) { gift.landed = true; sfx.thud(0.4); }
      const gone = gift.leave || 0;
      pen.save(); pen.globalAlpha = 1 - clamp(gone * 1.4, 0, 1); pen.fillStyle = "rgba(0,0,0,.2)"; pen.beginPath(); pen.ellipse(0, midY + S * 0.42, S * 0.5 * bounce, S * 0.045 * bounce, 0, 0, 6.3); pen.fill(); pen.translate(0, y0); pen.rotate(wob);
      const core = gift.layers[gift.layers.length - 1], W = core.W * 0.93, H = core.H * 0.93, shown = gift.layers.filter((x) => !x.slip), top = shown[0], open = gift.cheer;
      if (!shown.length || shown.length === 1) { pen.fillStyle = "#c99b62"; pen.fillRect(-W / 2, -H / 2, W, H); pen.fillStyle = "#b5874f"; pen.fillRect(-W / 2, -H / 2, W, H * 0.2); if (open) { pen.fillStyle = "#6e4c28"; pen.fillRect(-W / 2, -H / 2, W, H * 0.2); } else { pen.fillStyle = "rgba(245,230,190,.8)"; pen.fillRect(-W * 0.06, -H / 2, W * 0.12, H * 0.34); } pen.strokeStyle = "rgba(90,55,20,.5)"; pen.lineWidth = 2; pen.strokeRect(-W / 2, -H / 2, W, H); }
      for (const x of shown.slice(0, 2).reverse()) { pen.drawImage(x.canvas, -x.W / 2, -x.H / 2, x.W, x.H); if (x.tied) { const T = S * 0.055; pen.fillStyle = x.ribbon; pen.fillRect(-x.W / 2, -T / 2, x.W, T); pen.fillRect(-T / 2, -x.H / 2, T, x.H); pen.fillStyle = "rgba(255,255,255,.25)"; pen.fillRect(-x.W / 2, -T * 0.3, x.W, T * 0.14); pen.fillRect(-T * 0.3, -x.H / 2, T * 0.14, x.H); if (x === top) { if (gift.bowOf !== x) { gift.bowOf = x; paintBow(x.ribbon); } pen.drawImage(bow, -S * 0.2, -S * 0.2, S * 0.4, S * 0.4); } } }
      for (const x of gift.layers) if (x.slip && x.slip < 1.1) { pen.save(); pen.globalAlpha = clamp(1.6 - x.slip * 1.6, 0, 1); pen.translate(x.slip * S * 0.12, x.slip * x.slip * tall * 0.8); pen.rotate(x.slip * 0.35); pen.drawImage(x.canvas, -x.W / 2, -x.H / 2, x.W, x.H); pen.restore(); }
      pen.restore();
      if (gift.cheer) { const u = gift.rise, up = 1 - (1 - u) ** 3, hop = u >= 1 ? Math.abs(Math.sin(clock * 5)) * S * 0.03 : 0, [sx, sy] = place(Math.min(shelf.length, 8)), g = soft(clamp(gone, 0, 1)), size = mix(S * (0.12 + 0.36 * up), small * 0.86, g); pen.save(); pen.translate(mix(0, sx, g), mix(midY - S * 0.3 * up - hop, sy, g)); pen.rotate(Math.sin(clock * 3) * 0.1 * (1 - g)); if (g < 0.1) { pen.globalAlpha = 0.5 * up; pen.fillStyle = "#ffe9a0"; for (let k = 0; k < 10; k++) { pen.rotate(0.6283); pen.beginPath(); pen.moveTo(0, 0); pen.lineTo(-S * 0.03, -S * 0.36 * up); pen.lineTo(S * 0.03, -S * 0.36 * up); pen.fill(); } pen.globalAlpha = 1; } pen.fillStyle = "#000"; pen.font = `${size}px "Segoe UI Emoji", sans-serif`; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillText(gift.thing, 0, 0); pen.restore(); }
      scraps = scraps.filter((s) => (s.life -= dt) > 0 && s.y < tall / 2 + S);
      for (const s of scraps) { s.vy += 760 * dt; s.vx *= 1 - dt * 0.9; if (s.vy > 330) s.vy = 330; s.x += (s.vx + Math.sin(clock * 5 + s.spin * 9) * 50) * dt; s.y += s.vy * dt; s.a += s.spin * dt; s.turn += s.roll * dt; const flip = s.roll ? Math.cos(s.turn) : 1; pen.save(); pen.globalAlpha = Math.min(1, s.life * 2); pen.translate(s.x, s.y); pen.rotate(s.a); pen.scale(1, flip || 0.01); if (s.bow) pen.drawImage(bow, -S * 0.2, -S * 0.2, S * 0.4, S * 0.4); else { pen.fillStyle = flip > 0 ? s.colour : s.back; pen.beginPath(); for (const [x, y] of s.shape) pen.lineTo(x, y); pen.fill(); } pen.restore(); }
      bits.draw(pen, dt);
      if (hand) { const u = clamp(hand.u, 0, 1); pen.globalAlpha = clamp((hand.u + 0.35) * 4, 0, 1); pen.fillStyle = "#000"; pen.font = `${S * 0.13}px "Segoe UI Emoji", sans-serif`; pen.textAlign = "center"; pen.fillText("🤏", mix(hand.x0, hand.x1, u), mix(hand.y0, hand.y1, u)); pen.globalAlpha = 1; }
      if (given) say(pen, `${given} unwrapped`, -w / 2 + 14, -tall / 2 + 18, Math.max(11, S * 0.03));
    },
  };
}

export const HANDS = {
  magnet: { name: "Magnet", hint: "Move the magnet over the pile. Click to switch it off and drop everything.", make: magnetToy },
  opening: { name: "Behind every door", hint: "Something always opens, and there is always more behind it. Click to open it now, hold the right button to rush through.", make: openToy },
  unwrap: { name: "Unwrapping", hint: "Pull the ribbon, then drag over the paper to tear it off. Every present has several layers.", make: wrapToy },
};
