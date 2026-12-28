// Two quiet ones: seven questions where the rare answer counts, and shapes that fit together however you pull them.
import { any, between, disc, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { plate } from "./table_toys.js";
import { buttons } from "./card_toys.js";
import { POINTS, QUESTIONS, judge } from "./rare_answers.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc", GOLD = "#dcc79a", DARK = "#1c1a17", DIM = "rgb(243 236 220 / .62)";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };
const fits = (pen, text, size, look, wide) => { pen.font = `${look} ${size}px ${SERIF}`; const l = pen.measureText(text).width; return l > wide ? size * wide / l : size; };
const proud = (name) => name.replace(/(^|[ -])([a-z])/g, (_, a, b) => a + b.toUpperCase()).replace(/ (Of|And|The|In|To) /g, (x) => x.toLowerCase());

// ---------------------------------------------------------------- seven questions
const TIME = 25, MANY = 7, WORDS = ["Nearly everybody says that", "Many say that", "Few say that", "Hardly anybody says that"], BAND = ["#8f887a", "#7fa3b8", "#c99a4a", "#e8c86a"];
function rareToy(w, tall) {
  const z = clamp(Math.min(w / 800, tall / 560) * 18, 11, 25), K = Math.min(w * 0.92 / 10.6, z * 2.15), record = scores("curllion"), bits = sparks(), fy = -tall * 0.17, keyTop = tall / 2 - K * 4.35, keys = [];
  ["qwertyuiop", "asdfghjkl", "zxcvbnm"].forEach((row, r) => [...row].forEach((key, i) => keys.push({ key, x: (i - (row.length - 1) / 2) * K, y: keyTop + (r + 0.5) * K, w: K * 0.9 }))); keys.push({ key: "backspace", label: "⌫", x: K * 4.65, y: keyTop + 2.5 * K, w: K * 1.4 }, { key: " ", label: "space", x: -K * 1.2, y: keyTop + 3.5 * K, w: K * 5 }, { key: "enter", label: "That's it", x: K * 3.1, y: keyTop + 3.5 * K, w: K * 3.2 });
  let mine = false, list, at, text, left, state, clock, got, points, best = false, shown = 0, demo = null, sum = 0, others = [];
  function ask(n) { at = n; text = ""; left = TIME; state = "ask"; clock = 0; got = null; shown = 0; if (!mine) { const band = any([0, 1, 1, 2, 3]); demo = { answer: any(list[n].all[band]), wait: 1.5, typed: 0 }; } }
  function begin() { const bag = [...QUESTIONS]; list = Array.from({ length: MANY }, () => bag.splice(Math.floor(Math.random() * bag.length), 1)[0]); points = []; sum = 0; best = false; ask(0); } begin();
  function done() {
    if (state !== "ask") return; got = judge(list[at], text); const p = got ? POINTS[got.band] : 0; points.push(p); sum += p; state = "told"; clock = 0; shown = 0; const q = list[at]; others = []; for (const band of [3, 2]) { const pool = q.all[band].filter((n) => n !== got?.name); for (let k = 0; k < (band === 3 ? 3 : 1) && pool.length; k++) others.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]); }
    if (got) { for (let k = 0; k <= got.band; k++) sfx.chime(3 + k * 2 + got.band, 0.24, 0.35 + k * 0.13); if (got.band === 3) bits.add(0, fy, "#f2d98f", 44, K * 9, K * 0.09); } else sfx.tock(0, 0.3);
  }
  function next() { if (at + 1 < MANY) ask(at + 1); else { state = "end"; clock = 0; if (mine) best = record.offer(sum); if (best) for (const k of [4, 7, 9, 12]) sfx.chime(k, 0.25, (k - 4) * 0.05); } }
  function type(key) { if (state === "told") { if (key === "enter" && clock > 0.8) next(); return; } if (state !== "ask") return; if (key === "enter") { if (text.trim()) done(); } else if (key === "backspace") { text = text.slice(0, -1); sfx.tick(1, 0.14); } else if (text.length < 34 && !(key === " " && (!text || text.endsWith(" ")))) { text += key; sfx.tick(4 + (key.charCodeAt(0) % 3), 0.12); } }
  return {
    typing: false, spaces: true, type(key) { if (mine) type(key); },
    now: () => ({ mine, at, state, text, sum, points: [...points], ask: list[at].ask, list, got: got?.name, field: [0, fy], keys: keys.map((k) => [k.key, k.x, k.y]) }),
    frame(pen, dt, { mouse, time }) {
      clock += dt; if (state === "ask") { const was = Math.ceil(left); left -= dt; if (mine && left < 5 && Math.ceil(left) < was && left > 0) sfx.tock(3, 0.16); if (left <= 0) done(); }
      if (!mine) { if (state === "ask") { demo.wait -= dt; if (demo.wait < 0) { demo.wait = between(0.07, 0.2); if (demo.typed < demo.answer.length) text = demo.answer.slice(0, ++demo.typed); else { demo.wait = 9; done(); } } } else if (state === "told" ? clock > 4.2 : clock > 5) state === "told" ? next() : begin(); }
      const q = list[at], wide = Math.min(w * 0.9, z * 34), tick = clamp(left / TIME, 0, 1);
      if (state === "end") {
        say(pen, `${sum} points`, 0, -tall * 0.36, z * 2.6, GOLD, "600"); say(pen, best ? "Your best so far" : mine && record.best ? `Your best is ${record.best}` : `${MANY * 100} would be perfect`, 0, -tall * 0.36 + z * 2.2, z, DIM);
        list.forEach((one, i) => { const y = -tall * 0.18 + i * z * 1.75; say(pen, one.ask, -wide * 0.34, y, z * 0.95, CREAM, "", "left"); pen.fillStyle = "rgb(243 236 220 / .1)"; plate(pen, wide * 0.18, y - z * 0.18, wide * 0.17, z * 0.36, z * 0.18); pen.fill(); const p = clamp(clock * 2 - i * 0.2, 0, 1) * points[i] / 100; if (p > 0.02) { pen.fillStyle = BAND[Math.max(0, POINTS.indexOf(points[i]))]; plate(pen, wide * 0.18, y - z * 0.18, wide * 0.17 * p, z * 0.36, z * 0.18); pen.fill(); } say(pen, String(points[i]), wide * 0.42, y, z, points[i] ? GOLD : DIM, "600", "right"); }); say(pen, mine ? "Click for seven new questions" : "Click to play yourself", 0, tall / 2 - z * 1.6, z, CREAM, "italic"); bits.draw(pen, dt); return;
      }
      for (let i = 0; i < MANY; i++) { const x = (i - (MANY - 1) / 2) * z * 1.5, y = -tall / 2 + z * 1.3; pen.fillStyle = i < points.length ? (points[i] ? BAND[POINTS.indexOf(points[i])] : "#5a4a42") : "rgb(243 236 220 / .16)"; disc(pen, x, y, z * 0.36); if (i === at) { pen.strokeStyle = CREAM; pen.lineWidth = 1.5; pen.beginPath(); pen.arc(x, y, z * 0.55, 0, 7); pen.stroke(); } } say(pen, `${sum} points`, w / 2 - z, -tall / 2 + z * 1.3, z, GOLD, "600", "right"); if (record.best) say(pen, `Best ${record.best}`, -w / 2 + z, -tall / 2 + z * 1.3, z * 0.9, DIM, "", "left");
      const big = fits(pen, q.ask, z * 2.1, "600", w * 0.92); say(pen, q.ask, 0, fy - z * 4.1, big, CREAM, "600"); const high = z * 2.9; pen.fillStyle = "rgb(243 236 220 / .07)"; plate(pen, -wide / 2, fy - high / 2, wide, high, high * 0.3); pen.fill(); const on = this.typing && state === "ask"; pen.strokeStyle = on ? "rgb(220 199 154 / .8)" : "rgb(243 236 220 / .18)"; pen.lineWidth = on ? 2 : 1.2; pen.stroke();
      if (state === "ask") { pen.save(); plate(pen, -wide / 2, fy - high / 2, wide, high, high * 0.3); pen.clip(); pen.fillStyle = left < 5 ? "#c2603f" : GOLD; pen.fillRect(-wide / 2, fy + high / 2 - 4, wide * tick, 4); pen.restore(); }
      const size = fits(pen, text || " ", z * 1.8, "", wide * 0.9); if (text || state !== "ask") say(pen, state === "told" ? (got ? proud(got.name) : text ? `“${text}”` : "No answer") : text, 0, fy, size, state === "told" ? (got ? BAND[got.band] : DIM) : CREAM); else if (!on) say(pen, mine ? "Click here and type, or use the keys below" : "Click to play yourself", 0, fy, z * 1.05, DIM, "italic"); if (on && Math.floor(time / 500) % 2) { pen.font = `${size}px ${SERIF}`; const l = pen.measureText(text).width; pen.fillStyle = GOLD; pen.fillRect(l / 2 + 3, fy - size * 0.5, 2, size); }
      if (state === "told") {
        const p = got ? POINTS[got.band] : 0, y = fy + z * 4.4, len = wide * 0.86; shown += (p - shown) * Math.min(1, dt * 5); pen.fillStyle = "rgb(243 236 220 / .1)"; plate(pen, -len / 2, y - z * 0.4, len, z * 0.8, z * 0.4); pen.fill(); if (shown > 1.5) { pen.fillStyle = BAND[got.band]; plate(pen, -len / 2, y - z * 0.4, len * shown / 100, z * 0.8, z * 0.4); pen.fill(); }
        say(pen, got ? WORDS[got.band] : text ? "That is not on the list" : "The time is over", 0, y - z * 1.3, z * 1.05, DIM); say(pen, `${Math.round(shown)} points`, 0, y + z * 1.8, z * 1.8, p ? GOLD : DIM, "600"); if (clock > 0.9) { say(pen, "These would have been rare:", 0, y + z * 4, z, DIM); const line = others.map(proud).join(", "); say(pen, line, 0, y + z * 5.5, fits(pen, line, z * 1.15, "", w * 0.9), CREAM); if (mine) say(pen, at + 1 < MANY ? "Click for the next question" : "Click for the result", 0, tall / 2 - z * 1.5, z, GOLD, "italic"); }
      } else { say(pen, `${Math.max(0, Math.ceil(left))} seconds. The rarer your answer, the more it counts`, 0, fy + z * 2.5, z * 0.95, DIM); for (const k of keys) { const over = mouse && Math.abs(mouse.x - k.x) < k.w / 2 && Math.abs(mouse.y - k.y) < K * 0.45, yes = k.key === "enter" && text.trim(); pen.fillStyle = yes ? GOLD : over ? "rgb(243 236 220 / .24)" : "rgb(243 236 220 / .11)"; plate(pen, k.x - k.w / 2, k.y - K * 0.43, k.w, K * 0.86, K * 0.16); pen.fill(); say(pen, k.label || k.key.toUpperCase(), k.x, k.y, K * (k.label ? 0.34 : 0.42), yes ? DARK : CREAM, "600"); } }
      bits.draw(pen, dt);
    },
    poke(x, y) {
      if (!mine) { mine = true; begin(); return; } if (state === "end") { if (clock > 0.8) begin(); return; } if (state === "told") { if (clock > 0.8) next(); return; }
      const k = keys.find((n) => Math.abs(x - n.x) < n.w / 2 + 1 && Math.abs(y - n.y) < K * 0.5); if (k) { type(k.key); return; } this.typing = Math.abs(x) < Math.min(w * 0.9, z * 34) / 2 && Math.abs(y - fy) < z * 1.7; if (this.typing) sfx.tick(3, 0.14);
    },
  };
}

// ---------------------------------------------------------------- shapes that fit together
/** A shape is a ring of corners, where the edge i and the edge i + half have the same line, moved over: whatever is taken away on one side comes back on the other. */
export const KINDS = {
  squares: { corners: [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]], steps: [[1, 0], [0, 1]], paint: (i, j) => (((i + j) % 2) + 2) % 2 },
  hexagons: { corners: Array.from({ length: 6 }, (_, k) => [Math.cos(k * PI / 3 - PI / 2) * 0.62, Math.sin(k * PI / 3 - PI / 2) * 0.62]), steps: [[0.62 * Math.sqrt(3), 0], [0.62 * Math.sqrt(3) / 2, 0.93]], paint: (i, j) => (((i - j) % 3) + 3) % 3 },
  bricks: { corners: [[-0.7, -0.4], [0, -0.4], [0.7, -0.4], [0.7, 0.4], [0, 0.4], [-0.7, 0.4]], steps: [[1.4, 0], [0.7, 0.8]], paint: (i, j) => (((i - j) % 3) + 3) % 3 },
};
const POINTS_ON = 4;
/** The outline of one shape from the pulls of its first half of edges: [[x, y], …]. */
export function outline(kind, pulls) {
  const { corners } = KINDS[kind], n = corners.length, half = n / 2, out = [];
  for (let e = 0; e < n; e++) { const back = e >= half, base = back ? e - half : e, a = corners[base], b = corners[(base + 1) % n], far = back ? [corners[(e + 1) % n][0] - a[0], corners[(e + 1) % n][1] - a[1]] : [0, 0], line = [[...a, 1], ...pulls[base].map(([dx, dy], k) => [a[0] + (b[0] - a[0]) * (k + 1) / (POINTS_ON + 1) + dx, a[1] + (b[1] - a[1]) * (k + 1) / (POINTS_ON + 1) + dy])].map(([x, y, c]) => [x + far[0], y + far[1], c]); if (back) { line.push([b[0] + far[0], b[1] + far[1], 1]); line.reverse(); line.pop(); } out.push(...line); } return out;
}
const SETS = [["#c98f4a", "#2f4a4f", "#e6dcc3"], ["#7f9a74", "#e9dfc6", "#3b3a34"], ["#b9654a", "#ecdcc0", "#40545c"], ["#d8b765", "#51606b", "#a9553f"], ["#8a9db0", "#f0e6d2", "#4a4038"]];
function tilesToy(w, tall) {
  const z = clamp(Math.min(w / 800, tall / 520) * 16, 11, 21), keys = buttons(z), names = Object.keys(KINDS); let kind = "squares", dyes = SETS[0], size = Math.min(w, tall) * 0.3, pulls, goal, mine = false, hold = null, eye = [0.12, -0.16], eyes = true, clock = 0, hover = null, tick = 0;
  const flat = (k) => KINDS[k].corners.slice(0, KINDS[k].corners.length / 2).map(() => Array.from({ length: POINTS_ON }, () => [0, 0])), wild = (k) => flat(k).map((e) => { const a = between(-0.17, 0.17), b = between(-0.17, 0.17); return e.map((_, i) => [between(-0.05, 0.05) + (i < 2 ? a : b) * (i % 3 ? 1 : 0.5), between(-0.05, 0.05) + (i < 2 ? a : b) * (i % 3 ? 1 : 0.5)]); }); pulls = flat(kind); goal = wild(kind);
  /** Which tile is nearest to a spot, in units: [i, j, x and y within it]. */
  const place = (x, y) => { const [[ax], [bx, by]] = KINDS[kind].steps, u = x / size, v = y / size; let best = null, far = 9e9; const j0 = Math.round(v / by); for (let j = j0 - 1; j <= j0 + 1; j++) { const i0 = Math.round((u - j * bx) / ax); for (let i = i0 - 1; i <= i0 + 1; i++) { const dx = u - i * ax - j * bx, dy = v - j * by, d = dx * dx + dy * dy; if (d < far) { far = d; best = [i, j, dx, dy]; } } } return best; };
  /** The point that can be pulled near a spot: {edge, point, i, j, moved over by}. */
  function near(x, y) { const [i, j, u, v] = place(x, y), { corners } = KINDS[kind], n = corners.length, half = n / 2; let best = null, far = 0.13; if (eyes && Math.hypot(u - eye[0], v - eye[1]) < 0.09) return { eye: true, i, j }; for (let e = 0; e < n; e++) { const back = e >= half, base = back ? e - half : e, a = corners[base], b = corners[(base + 1) % n], o = back ? [corners[(e + 1) % n][0] - a[0], corners[(e + 1) % n][1] - a[1]] : [0, 0]; pulls[base].forEach(([dx, dy], k) => { const px = a[0] + (b[0] - a[0]) * (k + 1) / (POINTS_ON + 1), py = a[1] + (b[1] - a[1]) * (k + 1) / (POINTS_ON + 1), d = Math.hypot(u - px - dx - o[0], v - py - dy - o[1]); if (d < far) { far = d; best = { edge: base, point: k, i, j, base: [px + o[0], py + o[1]] }; } }); } return best; }
  const local = (m, h) => { const [[ax], [bx, by]] = KINDS[kind].steps; return [m.x / size - h.i * ax - h.j * bx, m.y / size - h.j * by]; };
  function act(id) { if (id === "shape") { kind = names[(names.indexOf(kind) + 1) % names.length]; pulls = flat(kind); goal = wild(kind); } else if (id === "wild") goal = wild(kind); else if (id === "flat") goal = flat(kind); else if (id === "eyes") eyes = !eyes; else if (id === "dye") dyes = SETS[(SETS.indexOf(dyes) + 1) % SETS.length]; else if (id === "big") { size = size > Math.min(w, tall) * 0.4 ? Math.min(w, tall) * 0.14 : size * 1.4; } sfx.tock(any([1, 2, 3]), 0.25); }
  return {
    now: () => ({ kind, mine, pulls, eyes, size, holding: Boolean(hold), buttons: keys.list().map((b) => [b.id, b.x, b.y, b.on]), knob: (e, k) => { const { corners } = KINDS[kind], a = corners[e], b = corners[(e + 1) % corners.length], t = (k + 1) / (POINTS_ON + 1); return [(a[0] + (b[0] - a[0]) * t + pulls[e][k][0]) * size, (a[1] + (b[1] - a[1]) * t + pulls[e][k][1]) * size]; } }),
    frame(pen, dt, { mouse, time }) {
      clock += dt; if (!mine && clock > 4.5) { clock = 0; tick++; if (tick % 4 === 0) { kind = names[(names.indexOf(kind) + 1) % names.length]; pulls = flat(kind); dyes = any(SETS); } goal = wild(kind); eye = [between(-0.15, 0.15), between(-0.2, 0)]; }
      if (goal) { let far = 0; pulls.forEach((e, i) => e.forEach((p, k) => { for (const d of [0, 1]) { p[d] += (goal[i][k][d] - p[d]) * Math.min(1, dt * (mine ? 6 : 1.6)); far = Math.max(far, Math.abs(goal[i][k][d] - p[d])); } })); if (mine && far < 0.002) goal = null; }
      if (hold) { if (!mouse?.down) { hold = null; sfx.tock(2, 0.2); } else { const [u, v] = local(mouse, hold); if (hold.eye) eye = [clamp(u, -0.45, 0.45), clamp(v, -0.45, 0.45)]; else { let dx = u - hold.base[0], dy = v - hold.base[1]; const l = Math.hypot(dx, dy), k = l > 0.36 ? 0.36 / l : 1, p = pulls[hold.edge][hold.point]; dx *= k; dy *= k; if (Math.hypot(dx - p[0], dy - p[1]) > 0.03) sfx.tick(2 + Math.round(l * 9), 0.05); p[0] = dx; p[1] = dy; } } } hover = !hold && mine && mouse ? near(mouse.x, mouse.y) : null;
      const ring = outline(kind, pulls), n = ring.length, path = new Path2D(); let k = ring.findIndex((p) => p[2]); const at = (i) => ring[(i + n) % n]; path.moveTo(at(k)[0] * size, at(k)[1] * size); for (let i = k + 1; i <= k + n; i++) { const p = at(i), q = at(i + 1); if (p[2]) path.lineTo(p[0] * size, p[1] * size); else { const mx = q[2] ? q[0] : (p[0] + q[0]) / 2, my = q[2] ? q[1] : (p[1] + q[1]) / 2; path.quadraticCurveTo(p[0] * size, p[1] * size, mx * size, my * size); } } path.closePath();
      const { steps: [[ax], [bx, by]], paint } = KINDS[kind], J = Math.ceil(tall / 2 / size / by) + 1, I = Math.ceil(w / 2 / size / ax) + 1; pen.save(); plate(pen, -w / 2, -tall / 2, w, tall, 12); pen.clip(); pen.fillStyle = dyes[1]; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.lineJoin = "round";
      for (let j = -J; j <= J; j++) { const off = Math.round(-j * bx / ax); for (let i = -I + off; i <= I + off; i++) { const x = (i * ax + j * bx) * size, y = j * by * size, c = paint(i, j); pen.save(); pen.translate(x, y); pen.fillStyle = dyes[c]; pen.fill(path); pen.strokeStyle = "rgb(20 16 12 / .5)"; pen.lineWidth = Math.max(1, size * 0.012); pen.stroke(path); if (eyes) { const ex = eye[0] * size, ey = eye[1] * size, r = size * 0.055, blink = Math.sin(time / 900 + i * 2.1 + j * 3.7) > 0.985; pen.fillStyle = "#fbf6ea"; if (!blink) disc(pen, ex, ey, r); pen.fillStyle = "#1a1612"; if (!blink) { const a = mouse ? Math.atan2(mouse.y - y - ey, mouse.x - x - ex) : time / 2400; disc(pen, ex + Math.cos(a) * r * 0.35, ey + Math.sin(a) * r * 0.35, r * 0.52); } else pen.fillRect(ex - r, ey - 1, r * 2, 2); } pen.restore(); } }
      const spot = hold || hover; if (spot && !spot.eye) { const { corners } = KINDS[kind], a = corners[spot.edge], b = corners[(spot.edge + 1) % corners.length], t = (spot.point + 1) / (POINTS_ON + 1), p = pulls[spot.edge][spot.point], [ox, oy] = [spot.base[0] - a[0] - (b[0] - a[0]) * t, spot.base[1] - a[1] - (b[1] - a[1]) * t], x = (spot.i * ax + spot.j * bx + a[0] + (b[0] - a[0]) * t + p[0] + ox) * size, y = (spot.j * by + a[1] + (b[1] - a[1]) * t + p[1] + oy) * size; pen.fillStyle = "#fff8e6"; disc(pen, x, y, z * 0.42); pen.strokeStyle = DARK; pen.lineWidth = 2; pen.beginPath(); pen.arc(x, y, z * 0.42, 0, 7); pen.stroke(); } pen.restore();
      const y = tall / 2 - z * 1.5; if (mine) { const list2 = [["shape", names[(names.indexOf(kind) + 1) % names.length].replace(/^./, (c) => c.toUpperCase())], ["wild", "Surprise me", true, true], ["flat", "Straight"], ["eyes", eyes ? "No eyes" : "Eyes"], ["dye", "Colours"], ["big", "Size"]]; pen.fillStyle = "rgb(28 26 23 / .82)"; plate(pen, -w * 0.47, y - z * 1.25, w * 0.94, z * 2.5, z * 0.8); pen.fill(); keys.set(pen, list2, 0, y, w * 0.9); keys.draw(pen, dt, mouse); } else { keys.set(pen, [["go", "Pull the shapes yourself", true, true]], 0, y, w * 0.6); keys.draw(pen, dt, mouse); }
    },
    poke(x, y) { if (!mine) { mine = true; goal = null; return; } const id = keys.hit(x, y); if (id) return act(id); if (y > tall / 2 - z * 2.8) return; const n = near(x, y); if (n) { hold = n; goal = null; sfx.tick(3, 0.2); } },
  };
}

export const QUIET = {
  curllion: { name: "Curllion", since: "1.17", hint: "Seven questions with many right answers. The one that hardly anybody thinks of gives the most points.", make: rareToy },
  tiles: { name: "Shapes that fit", since: "1.17", hint: "Pull an edge, and every shape follows, without a gap between them.", make: tilesToy },
};
