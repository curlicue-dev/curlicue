// A full car park: slide the cars out of the way until the red one can leave. How a toy works is told at the top of toys.js.
import { any, between, disc, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

const N = 6, ROW = 2, clamp = (v, low, high) => Math.max(low, Math.min(high, v));
const PAINT = ["#3f8fd2", "#e6a93a", "#58a866", "#9a7bd6", "#e6e9ec", "#3fb0a8", "#d977a4", "#7d8b98", "#c98a55", "#44556b", "#a9c94f"];
const shade = (c, f) => `rgb(${[1, 3, 5].map((i) => Math.round(clamp(parseInt(c.slice(i, i + 2), 16) * f, 0, 255))).join()})`;

// A car is { long, wide: does it drive left and right, line: the row or column it stays in }. Where the cars are is a list of numbers.
function grid(cars, at) { const g = new Int8Array(N * N).fill(-1); cars.forEach((c, i) => { for (let k = 0; k < c.long; k++) g[c.wide ? c.line * N + at[i] + k : (at[i] + k) * N + c.line] = i; }); return g; }
const cell = (c, k) => (c.wide ? c.line * N + k : k * N + c.line);
/** The fewest moves that let the first car out: a list of [car, new place], or null. Looks at no more than `most` positions. */
export function solve(cars, start, most) {
  const seen = new Map([[start.join(""), null]]), line = [start];
  for (let q = 0; q < line.length && line.length < most; q++) {
    const at = line[q], key = at.join(""), g = grid(cars, at);
    for (let i = 0; i < cars.length; i++) for (const way of [-1, 1]) {
      const c = cars[i]; let to = at[i];
      while (true) {
        const next = to + way, edge = way < 0 ? next : next + c.long - 1; if (edge < 0 || edge >= N || g[cell(c, edge)] >= 0) break; to = next;
        const now = at.slice(); now[i] = to; const name = now.join(""); if (seen.has(name)) continue; seen.set(name, [key, i, to]);
        if (i === 0 && to === N - c.long) { const path = []; for (let k = name; seen.get(k); k = seen.get(k)[0]) path.unshift(seen.get(k).slice(1)); return path; }
        line.push(now);
      }
    }
  }
  return null;
}
/** One try at a new car park: random cars, and how many moves it takes. */
function attempt(full) {
  const cars = [{ long: 2, wide: true, line: ROW }], at = [Math.random() < 0.7 ? 0 : 1], g = grid(cars, at);
  for (let k = 0; k < 90 && cars.length < full; k++) {
    const c = { long: Math.random() < 0.68 ? 2 : 3, wide: Math.random() < 0.46, line: Math.floor(Math.random() * N) }, from = Math.floor(Math.random() * (N - c.long + 1)); if (c.wide && c.line === ROW) continue;
    const cells = Array.from({ length: c.long }, (_, j) => cell(c, from + j)); if (cells.some((x) => g[x] >= 0)) continue;
    cells.forEach((x) => { g[x] = cars.length; }); cars.push(c); at.push(from);
  }
  const path = solve(cars, at, 5000); return path && { cars, at, best: path.length };
}

/** A car seen from above, driving to the right. The middle is 0,0 and one place in the car park is 100 long. */
function paintCar(q, long, colour, kind) {
  const L = long * 100 - 16, W = 74, box = (x, y, w, h, r, c) => { q.fillStyle = c; q.beginPath(); q.roundRect(x, y, w, h, r); q.fill(); }, glass = "#23303c", shine = "rgba(255,255,255,.2)";
  box(-L / 2 + 3, -W / 2 + 7, L, W, 20, "rgba(0,0,0,.3)"); for (const x of [-L * 0.31, L * 0.29]) for (const y of [-W / 2 - 3, W / 2 - 6]) box(x - 13, y, 26, 9, 3, "#17191c");
  if (kind === "lorry") { box(L / 2 - 62, -W / 2 + 2, 62, W - 4, 14, colour); box(L / 2 - 34, -W / 2 + 8, 16, W - 16, 6, glass); box(-L / 2, -W / 2, L - 68, W, 6, "#eceff1"); box(-L / 2 + 6, -W / 2 + 6, L - 80, W - 12, 4, "#dde2e5"); for (let k = 1; k < 6; k++) box(-L / 2 + (k * (L - 68)) / 6, -W / 2 + 6, 3, W - 12, 0, "#c8cfd4"); box(-L / 2 + 6, -9, L - 80, 18, 0, colour); }
  else if (kind === "bus") { box(-L / 2, -W / 2, L, W, 13, colour); box(-L / 2 + 8, -W / 2 + 8, L - 16, W - 16, 9, shade(colour, 1.16)); box(L / 2 - 17, -W / 2 + 7, 11, W - 14, 5, glass); for (const x of [-L * 0.3, 0, L * 0.24]) { box(x - 24, -17, 48, 34, 7, shade(colour, 0.86)); box(x - 18, -11, 36, 22, 5, glass); } }
  else {
    const g = q.createLinearGradient(0, -W / 2, 0, W / 2); g.addColorStop(0, shade(colour, 1.2)); g.addColorStop(0.5, colour); g.addColorStop(1, shade(colour, 0.78)); box(-L / 2, -W / 2, L, W, kind === "van" ? 16 : 26, g);
    const back = kind === "van" ? -L * 0.42 : -L * 0.33, front = kind === "van" ? L * 0.3 : L * 0.2; box(back, -W / 2 + 7, front - back, W - 14, 14, glass); box(back + (kind === "van" ? 8 : 17), -W / 2 + 11, front - back - (kind === "van" ? 32 : 45), W - 22, 9, shade(colour, 1.08));
    if (kind === "van") for (const y of [-14, 12]) box(back + 16, y, front - back - 48, 4, 2, "#39424a"); if (kind === "star") { q.fillStyle = "#fff"; q.beginPath(); for (let k = 0; k < 10; k++) { const r = k % 2 ? 6 : 14, a = k * 0.6283; q.lineTo(-7 + Math.cos(a) * r, Math.sin(a) * r); } q.fill(); box(L * 0.24, -12, L * 0.2, 6, 3, "#fff"); box(L * 0.24, 6, L * 0.2, 6, 3, "#fff"); }
    q.fillStyle = shine; q.beginPath(); q.roundRect(-L / 2 + 14, -W / 2 + 3, L - 34, 5, 3); q.fill();
  }
  for (const y of [-W / 2 + 13, W / 2 - 13]) { box(L / 2 - 8, y - 7, 7, 14, 3, "#fff6cf"); box(-L / 2 + 1, y - 7, 5, 14, 2, "#a8261f"); }
}

function parkingToy(w, tall) {
  const U = Math.min((tall * 0.98) / (N + 1.25), (w * 0.97) / (N + 2.4)), left = (-N / 2 - 0.35) * U, top = (-N / 2 + 0.12) * U, bits = sparks(), sharp = Math.min(2, Math.max(1, 1000 / tall)), f = clamp(U * 0.23, 10, 19);
  const pictures = new Map(), picture = (c) => { const key = `${c.long}${c.paint}${c.kind}`; let p = pictures.get(key); if (!p) { p = document.createElement("canvas"); p.width = Math.ceil(c.long * U * sharp); p.height = Math.ceil(U * sharp); const q = p.getContext("2d"), s = (U * sharp) / 100; q.translate(p.width / 2, p.height / 2); q.scale(s, s); paintCar(q, c.long, c.paint, c.kind); pictures.set(key, p); } return p; };
  // everything that does not move
  const lot = document.createElement("canvas"); lot.width = Math.ceil(w * sharp); lot.height = Math.ceil(tall * sharp);
  { const q = lot.getContext("2d"); q.scale(sharp, sharp); q.translate(w / 2, tall / 2); q.fillStyle = "#5f9950"; q.fillRect(-w / 2, -tall / 2, w, tall); for (let k = 0; k < (w * tall) / 260; k++) { q.fillStyle = Math.random() < 0.5 ? "rgba(255,255,255,.06)" : "rgba(0,0,0,.06)"; q.fillRect(between(-0.5, 0.5) * w, between(-0.5, 0.5) * tall, 2, between(3, 6)); }
    const size = N * U, edge = U * 0.17, road = left + size + edge; q.fillStyle = "#4b5157"; q.fillRect(road + U * 0.62, -tall / 2, U * 1.7, tall); q.fillRect(left + size - 2, top + ROW * U, U * 1.2, U); q.fillStyle = "#cfcabd"; q.fillRect(road + U * 0.55, -tall / 2, U * 0.07, top + ROW * U + tall / 2); q.fillRect(road + U * 0.55, top + (ROW + 1) * U, U * 0.07, tall); q.fillRect(road + U * 2.32, -tall / 2, U * 0.07, tall); q.fillStyle = "#e9e3c8"; for (let y = -tall / 2 + U * 0.2; y < tall / 2; y += U * 0.8) q.fillRect(road + U * 1.45, y, U * 0.05, U * 0.4);
    q.fillStyle = "rgba(0,0,0,.2)"; q.beginPath(); q.roundRect(left - edge + 4, top - edge + 6, size + edge * 2, size + edge * 2, U * 0.16); q.fill(); q.fillStyle = "#d6d1c4"; q.beginPath(); q.roundRect(left - edge, top - edge, size + edge * 2, size + edge * 2, U * 0.16); q.fill(); q.fillStyle = "#565d64"; q.fillRect(left, top, size, size); q.fillRect(left + size - 1, top + ROW * U, edge + 2, U);
    for (let k = 0; k < size * size * 0.012; k++) { q.fillStyle = Math.random() < 0.5 ? "rgba(255,255,255,.05)" : "rgba(0,0,0,.09)"; q.fillRect(left + Math.random() * size, top + Math.random() * size, 1.6, 1.6); }
    q.strokeStyle = "rgba(255,255,255,.2)"; q.lineWidth = Math.max(1, U * 0.022); const arm = U * 0.13; for (let i = 0; i <= N; i++) for (let j = 0; j <= N; j++) { const x = left + i * U, y = top + j * U; q.beginPath(); q.moveTo(Math.max(left, x - arm), y); q.lineTo(Math.min(left + size, x + arm), y); q.moveTo(x, Math.max(top, y - arm)); q.lineTo(x, Math.min(top + size, y + arm)); q.stroke(); }
    q.fillStyle = "rgba(255,226,122,.32)"; for (let k = 0; k < 3; k++) { const x = left + (N - 2.3 + k * 0.75) * U, y = top + (ROW + 0.5) * U; q.beginPath(); q.moveTo(x, y - U * 0.16); q.lineTo(x + U * 0.2, y); q.lineTo(x, y + U * 0.16); q.lineTo(x + U * 0.1, y); q.fill(); }
    for (const side of [left - edge - U * 0.42, w > U * (N + 5) ? road + U * 2.85 : 1e9]) for (let y = -tall / 2 + U * 0.3; y < tall / 2; y += U * between(0.75, 1.05)) for (const [d, c] of [[0.34, "rgba(0,0,0,.18)"], [0.32, "#3f7a3f"], [0.24, "#4f9350"], [0.13, "#68ad63"]]) { q.fillStyle = c; const x = side + (d === 0.34 ? 4 : 0) - (0.32 - d) * U * 0.2; for (let k = 0; k < 5; k++) disc(q, x + Math.cos(k * 1.257 + y) * U * d * 0.4, y + (d === 0.34 ? 5 : 0) + Math.sin(k * 1.257 + y) * U * d * 0.4, U * d * 0.72); } }
  let cars, level = 0, moves = 0, best = 0, next = null, made = null, tries = 0, held = null, path = null, quiet = 1e9, wait = 1.2, gate = 0, out = 0, away = 0, tip = null, clock = 0, record = "", smoke = 0, yours = false;
  const goal = () => Math.min(5 + level * 1.4, 17), at = () => cars.map((c) => c.at);
  function look() { const one = attempt(9 + Math.floor(Math.random() * 5)); tries++; if (one && (!made || Math.abs(one.best - goal()) < Math.abs(made.best - goal()))) made = one; if (made && (Math.abs(made.best - goal()) < 1 || tries > 70)) { next = made; made = null; tries = 0; } }
  function open() {
    const lot2 = next; next = null; level++; const paints = [...PAINT].sort(() => Math.random() - 0.5);
    cars = lot2.cars.map((c, i) => ({ ...c, at: lot2.at[i], x: lot2.at[i], v: 0, paint: i ? paints[i % paints.length] : "#dc3b32", kind: i ? (c.long === 3 ? any(["lorry", "bus"]) : any(["car", "car", "van"])) : "star", way: i ? any([-1, 1]) : 1, born: -0.06 * i, hit: 0, turn: 0 }));
    moves = 0; best = lot2.best; path = null; wait = 1.3; gate = out = away = 0; held = tip = null; record = ""; yours = false;
  }
  while (!next) look(); open();
  const spot = (c, x = c.x) => (c.wide ? [left + (x + c.long / 2) * U, top + (c.line + 0.5) * U] : [left + (c.line + 0.5) * U, top + (x + c.long / 2) * U]);
  function room(i) { const c = cars[i], g = grid(cars, at()); let low = c.at, high = c.at; while (low > 0 && g[cell(c, low - 1)] < 0) low--; while (high + c.long < N && g[cell(c, high + c.long)] < 0) high++; return [low, high]; }
  function put(i, to) { const c = cars[i]; if (to === c.at) return; c.at = to; moves++; sfx.tock(3 + (moves % 8), 0.3); if (i === 0 && to === N - c.long) leave(); }
  function leave() { out = 0.001; held = null; quiet = quiet > 1e8 ? quiet : 0; sfx.party(); record = quiet > 1e8 ? "" : moves <= best ? "Perfect!" : moves <= best + 3 ? "Very good!" : "Out!"; }
  return {
    peek: () => ({ cars, U, left, top, moves, best, level, out }),          // for the test
    poke(x, y) {
      if (out) return; quiet = 0; path = null; tip = null;
      const i = cars.findIndex((c) => { const [cx, cy] = spot(c), a = (c.long * U) / 2, b = U / 2; return Math.abs(x - cx) < (c.wide ? a : b) && Math.abs(y - cy) < (c.wide ? b : a); });
      if (i >= 0) { const c = cars[i]; yours = true; held = { i, from: (c.wide ? x : y) / U - c.x, room: room(i), stuck: false }; sfx.tick(2, 0.15); }
      else { const way = solve(cars, at(), 60000); if (way) { tip = { i: way[0][0], to: way[0][1], age: 0 }; sfx.chime(4, 0.2); } }
    },
    frame(pen, dt, { mouse }) {
      clock += dt; quiet += dt; if (!next && (out || tries < 1e4)) look();
      if (held) {
        const c = cars[held.i];
        if (!mouse?.down) { put(held.i, clamp(Math.round(held.to ?? c.x), ...held.room)); held = null; }
        else { const want = (c.wide ? mouse.x : mouse.y) / U - held.from, to = clamp(want, held.room[0] - 0.045, held.room[1] + 0.045), before = c.x; c.x += clamp(to - c.x, -dt * 34, dt * 34); held.to = to; c.v = 0; const stuck = want !== to; if (stuck && !held.stuck) { sfx.thud(0.28); c.hit = 1; for (const o of cars) if (o !== c) { const [ox, oy] = spot(o), [cx, cy] = spot(c); if (Math.hypot(ox - cx, oy - cy) < U * 2.2) o.hit = 0.5; } } held.stuck = stuck; sfx.hold("tyres", Math.min(0.35, Math.abs(c.x - before) * 3), 420, 0.7); quiet = 0; if (held.i === 0 && to >= N - c.long - 0.12) put(0, N - c.long); }
      } else if (!out && !yours && quiet > 45) {                   // nobody has moved a car: it solves itself
        if ((wait -= dt) < 0) { path ??= solve(cars, at(), 60000) || []; const step = path.shift(); wait = 0.62; if (step) put(...step); else path = null; }
      }
      cars.forEach((c, i) => { c.born += dt; c.hit = Math.max(0, c.hit - dt * 4); if (held?.i === i || (out && i === 0)) return; c.v += ((c.at - c.x) * 190 - c.v * 21) * Math.min(dt, 0.03); c.x += c.v * Math.min(dt, 0.03); });
      gate += ((out ? 1 : 0) - gate) * Math.min(1, dt * 9);
      if (out) { out += dt; const c = cars[0]; c.v = Math.min(4.6, Math.max(c.v, 0.4) + dt * 6); if (c.x > N - 2.2 && gate < 0.6) c.v = Math.min(c.v, 1.2); c.x = Math.min(N, c.x + c.v * dt); if (c.x >= N - 0.3) away += dt; if (Math.random() < dt * 22 && c.x < N - 0.2) { const [x, y] = spot(c); bits.add(x - U * 0.95, y + U * 0.2, "rgba(255,255,255,.5)", 1, 40, U * 0.05); } if (away) { const u = away; c.turn = Math.min(1, u * 2.6); c.down = u > 0.2 ? (u - 0.2) ** 2 * U * 13 : 0; if (!smoke) { smoke = 1; sfx.whoosh(0.35); } } if (away > 1.7 && next) { smoke = 0; open(); } }
      pen.drawImage(lot, -w / 2, -tall / 2, w, tall);
      const fade = away > 1.15 ? clamp((1.7 - away) / 0.5, 0, 1) : 1;
      cars.forEach((c, i) => {
        let [x, y] = spot(c); const u = clamp(c.born * 3.4, 0, 1), pop = u * (1 + 0.35 * Math.sin(u * 3.1416)) * (i ? fade : 1); if (pop <= 0.01) return; const p = picture(c); let a = c.wide ? 0 : Math.PI / 2; if (c.way < 0) a += Math.PI; if (c.turn) { a += c.turn * Math.PI * 0.5; x += c.turn * U * 0.18; y += c.down; }
        const lift = held?.i === i ? 1.045 : 1, shake = c.hit * Math.sin(clock * 70) * U * 0.018, dance = out && i ? Math.sin(clock * 11 + i) * 0.035 * fade : 0; pen.save(); pen.translate(x + (c.wide ? shake : 0), y + (c.wide ? 0 : shake)); pen.rotate(a + dance); pen.scale(pop * lift, pop * lift); pen.drawImage(p, (-c.long * U) / 2, -U / 2, c.long * U, U);
        if (i === 0 && !c.turn && Math.sin(clock * 8) > 0.2) { pen.fillStyle = "#ffb52e"; for (const s of [-1, 1]) disc(pen, U * 0.86, s * U * 0.3, U * 0.045); }
        if (out && i && Math.sin(clock * 13 + i * 2) > 0) { pen.fillStyle = "rgba(255,240,170,.75)"; for (const s of [-1, 1]) disc(pen, c.long * U * 0.5 - U * 0.1, s * U * 0.24, U * 0.085); } pen.restore();
      });
      if (tip) { tip.age += dt; const c = cars[tip.i], [x, y] = spot(c), s = Math.sign(tip.to - c.at), push = (0.5 + 0.5 * Math.sin(tip.age * 7)) * U * 0.14; pen.save(); pen.translate(x, y); pen.strokeStyle = `rgba(255,226,122,${0.55 + 0.45 * Math.sin(tip.age * 7)})`; pen.lineWidth = U * 0.05; const a = (c.wide ? c.long * U : U) * 0.94, b = (c.wide ? U : c.long * U) * 0.94; pen.beginPath(); pen.roundRect(-a / 2, -b / 2, a, b, U * 0.2); pen.stroke(); if (!c.wide) pen.rotate(Math.PI / 2); pen.scale(s, 1); pen.fillStyle = "#ffe27a"; pen.beginPath(); pen.moveTo(push + U * 0.3, 0); pen.lineTo(push - U * 0.02, -U * 0.2); pen.lineTo(push - U * 0.02, U * 0.2); pen.fill(); pen.fillRect(push - U * 0.26, -U * 0.075, U * 0.26, U * 0.15); pen.restore(); if (tip.age > 3) tip = null; }
      // the barrier: it turns up out of the way
      const gx = left + N * U + U * 0.1, gy = top + (ROW + 1) * U + U * 0.02; pen.save(); pen.translate(gx, gy); pen.fillStyle = "#e6e9ec"; pen.beginPath(); pen.roundRect(-U * 0.11, -U * 0.08, U * 0.22, U * 0.24, U * 0.04); pen.fill(); pen.rotate(gate * 1.45); for (let k = 0; k < 6; k++) { pen.fillStyle = k % 2 ? "#fff" : "#e2463c"; pen.fillRect(-U * 0.035, -U * 0.98 + k * U * 0.155, U * 0.07, U * 0.157); } pen.restore(); pen.fillStyle = out ? "#6fdc7c" : "#ff5a4c"; disc(pen, gx, gy + U * 0.05, U * 0.055); bits.draw(pen, dt);
      const say = (text, x, y, size, align, colour = "#fff") => { pen.font = `650 ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillStyle = "rgba(0,0,0,.45)"; pen.fillText(text, x + 1, y + 1.5); pen.fillStyle = colour; pen.fillText(text, x, y); }, line = -tall / 2 + Math.max(f * 0.95, (top - U * 0.17 + tall / 2) / 2);
      say(`Car park ${level}`, left, line, f, "left"); say(`${moves} ${moves === 1 ? "move" : "moves"} · can be done in ${best}`, left + N * U, line, f, "right");
      if (out > 0.4 && record) say(record, left + (N * U) / 2, top + N * U * 0.5, U * 0.62 * Math.min(1, (out - 0.4) * 5), "center", "#ffe27a");
    },
  };
}

export const PARKS = {
  parking: { name: "Car park", hint: "Drag the cars out of the way so that the red one can leave. Click the ground for a hint. It solves itself when you do nothing.", make: parkingToy },
};
