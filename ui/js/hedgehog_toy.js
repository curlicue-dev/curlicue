// Sleeping hedgehogs: brush the leaves aside without waking anybody. A number says how many sleep right beside it. No garden needs a guess.
import { any, between, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { plate, sheet } from "./table_toys.js";
import { banner, buttons } from "./card_toys.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };
const INKS = ["", "#2f5f9e", "#2f7a45", "#b5342b", "#5b3d94", "#8a4b1f", "#1f7f86", "#33302b", "#6d675d"], LEAVES = ["#c8742b", "#b4512a", "#d79a35", "#a5632f", "#c05a35", "#8f6a33"];

/** The squares around a square. */
export function around(i, cols, rows) { const x = i % cols, y = (i / cols) | 0, out = []; for (let b = Math.max(0, y - 1); b <= Math.min(rows - 1, y + 1); b++) for (let a = Math.max(0, x - 1); a <= Math.min(cols - 1, x + 1); a++) if (a !== x || b !== y) out.push(b * cols + a); return out; }

/** What can be known for sure: {safe, hogs}. open: Map of a square to its number. */
export function think(open, near, total, count) {
  const hogs = new Set(), safe = new Set(); let more = true;
  while (more) {
    more = false; const groups = [];
    for (const [i, n] of open) { const shut = near[i].filter((k) => !open.has(k) && !safe.has(k)), left = shut.filter((k) => !hogs.has(k)), want = n - (shut.length - left.length); if (left.length) groups.push([left, want]); }
    const settle = (list, into) => { for (const k of list) if (!into.has(k)) { into.add(k); more = true; } };
    for (const [left, want] of groups) { if (want === 0) settle(left, safe); else if (want === left.length) settle(left, hogs); }
    if (more) continue;
    for (const [a, na] of groups) { const A = new Set(a); for (const [b, nb] of groups) { if (b.length <= a.length || Math.abs(b[0] - a[0]) > 200) continue; if (!a.every((k) => b.includes(k))) continue; const rest = b.filter((k) => !A.has(k)); if (nb === na) settle(rest, safe); else if (nb - na === rest.length) settle(rest, hogs); } }
    if (more) continue;
    const shut = []; for (let i = 0; i < total; i++) if (!open.has(i) && !hogs.has(i) && !safe.has(i)) shut.push(i);
    if (shut.length && hogs.size === count) settle(shut, safe); else if (shut.length && shut.length + hogs.size === count) settle(shut, hogs);
  }
  return { safe, hogs };
}

/** Opens a square, and everything around it if nobody sleeps there. Answers the squares in the order in which they open. */
export function sweep(i, open, near, numbers) { const line = [[i, 0]], out = []; for (const [k, far] of line) { if (open.has(k)) continue; open.set(k, numbers[k]); out.push([k, far]); if (!numbers[k]) for (const n of near[k]) if (!open.has(n)) line.push([n, far + 1]); } return out; }

/** A garden in which nobody sleeps at the first square, and which can be finished without a guess. */
export function plant(cols, rows, count, first, near) {
  const total = cols * rows, calm = new Set([first, ...near[first]]); let best = null, most = -1; const until = performance.now() + 400;
  for (let t = 0; t < 400 && (t < 12 || performance.now() < until); t++) {
    const places = []; for (let i = 0; i < total; i++) if (!calm.has(i)) places.push(i); for (let i = places.length - 1; i > 0; i--) { const k = Math.floor(Math.random() * (i + 1)); [places[i], places[k]] = [places[k], places[i]]; }
    const hogs = new Set(places.slice(0, count)), numbers = Array.from({ length: total }, (_, i) => near[i].filter((k) => hogs.has(k)).length), open = new Map(); sweep(first, open, near, numbers);
    for (;;) { const { safe } = think(open, near, total, count); if (!safe.size) break; for (const k of safe) sweep(k, open, near, numbers); }
    if (open.size > most) { most = open.size; best = { hogs, numbers, fair: open.size === total - count }; if (best.fair) break; }
  }
  return best;
}

export function hedgehogToy(w, tall) {
  const z = clamp(Math.min(w / 860, tall / 560) * 16, 11.5, 22), bar = z * 3, record = scores("hedgehogs"), keys = buttons(z), bits = sparks(), upright = tall > w, SIZES = [["Small garden", 9, 8, 10], ["Medium garden", 14, 10, 23], ["Large garden", 20, 13, 46]].filter(([, c, r]) => Math.min((w * 0.96) / (upright ? r : c), (tall - bar - 12) / (upright ? c : r)) > 17);
  if (!SIZES.length) SIZES.push(["Small garden", 7, 6, 6]);
  let size = Math.min(1, SIZES.length - 1), cols, rows, count, S, ox, oy, near, garden, open, marks, shown, leaves, mine = false, marking = false, woke = -1, done = false, best = false, clock = 0, wait = 1, helped = false, looks, hint = -1, grow = 0;
  function begin() {
    [, cols, rows, count] = SIZES[size]; if (upright) [cols, rows] = [rows, cols]; S = Math.min((w * 0.96) / cols, (tall - bar - 12) / rows, 64); ox = -cols * S / 2; oy = -tall / 2 + (tall - bar - rows * S) / 2;
    near = Array.from({ length: cols * rows }, (_, i) => around(i, cols, rows)); garden = null; open = new Map(); marks = new Set(); shown = new Map(); leaves = Array.from({ length: cols * rows }, () => [Math.floor(Math.random() * 6), any([0, 1, 2, 3])]); woke = hint = -1; done = best = helped = false; clock = grow = 0; wait = 0.8; looks = paint();
  }
  const at = (i) => [ox + (i % cols) * S, oy + ((i / cols) | 0) * S];
  function leaf(p, x, y, r, turn, colour) { p.save(); p.translate(x, y); p.rotate(turn); p.fillStyle = colour; p.beginPath(); p.moveTo(-r, 0); p.quadraticCurveTo(-r * 0.2, -r * 0.75, r, 0); p.quadraticCurveTo(-r * 0.2, r * 0.75, -r, 0); p.fill(); p.strokeStyle = "rgb(60 30 10 / .35)"; p.lineWidth = Math.max(0.6, r * 0.07); p.beginPath(); p.moveTo(-r * 1.15, 0); p.lineTo(r * 0.8, 0); p.stroke(); p.restore(); }
  function hog(p, awake) {
    p.save(); p.translate(S / 2, S * 0.56); const r = S * 0.33; p.fillStyle = "rgb(0 0 0 / .18)"; p.beginPath(); p.ellipse(0, r * 0.72, r * 1.05, r * 0.25, 0, 0, 7); p.fill();
    p.fillStyle = "#6b4a31"; p.beginPath(); for (let k = 0; k <= 22; k++) { const a = Math.PI * 0.93 + k / 22 * Math.PI * 1.2, R = r * (k % 2 ? 1.16 : 0.92); p.lineTo(Math.cos(a) * R, Math.sin(a) * R * 0.92); } p.quadraticCurveTo(r * 0.2, r * 0.95, -r * 0.9, r * 0.35); p.fill();
    p.strokeStyle = "#8d6745"; p.lineWidth = r * 0.09; p.lineCap = "round"; for (const [x, y] of [[-0.35, -0.35], [0.1, -0.5], [0.5, -0.25], [0.15, -0.08], [-0.15, 0.1], [0.55, 0.15]]) { p.beginPath(); p.moveTo(x * r, y * r); p.lineTo((x + 0.1) * r, (y - 0.2) * r); p.stroke(); }
    p.fillStyle = "#e6c79c"; p.beginPath(); p.ellipse(-r * 0.55, r * 0.35, r * 0.5, r * 0.36, -0.15, 0, 7); p.fill(); p.fillStyle = "#2b211a"; p.beginPath(); p.arc(-r * 1.02, r * 0.36, r * 0.12, 0, 7); p.fill();
    if (awake) { p.fillStyle = "#fff"; p.beginPath(); p.arc(-r * 0.55, r * 0.2, r * 0.17, 0, 7); p.fill(); p.fillStyle = "#2b211a"; p.beginPath(); p.arc(-r * 0.6, r * 0.21, r * 0.09, 0, 7); p.fill(); } else { p.strokeStyle = "#2b211a"; p.lineWidth = r * 0.08; p.beginPath(); p.arc(-r * 0.55, r * 0.17, r * 0.14, 0.3, 2.8); p.stroke(); }
    p.restore();
  }
  function paint() {
    const sharp = Math.min(2.5, Math.max(1.3, 1100 / tall)), made = (draw) => sheet(S, S, sharp, draw);
    return {
      pile: Array.from({ length: 6 }, (_, k) => made((p) => { p.fillStyle = "#7c4f27"; plate(p, S * 0.03, S * 0.03, S * 0.94, S * 0.94, S * 0.2); p.fill(); p.save(); plate(p, S * 0.03, S * 0.03, S * 0.94, S * 0.94, S * 0.2); p.clip(); for (let n = 0; n < 10; n++) leaf(p, between(0.1, 0.9) * S, between(0.1, 0.9) * S, S * between(0.24, 0.34), between(0, 6.28), LEAVES[(n * 5 + k) % 6]); const g = p.createLinearGradient(0, 0, 0, S); g.addColorStop(0, "rgb(255 236 190 / .2)"); g.addColorStop(0.5, "rgb(0 0 0 / 0)"); g.addColorStop(1, "rgb(40 18 5 / .35)"); p.fillStyle = g; p.fillRect(0, 0, S, S); p.restore(); })),
      ground: [0, 1].map((k) => made((p) => { p.fillStyle = k ? "#d9d6a4" : "#d2d09b"; p.fillRect(0, 0, S, S); p.strokeStyle = "rgb(110 125 60 / .25)"; p.lineWidth = Math.max(0.7, S * 0.025); for (let n = 0; n < 5; n++) { const x = between(0.1, 0.9) * S, y = between(0.2, 0.95) * S; p.beginPath(); p.moveTo(x, y); p.lineTo(x + between(-0.05, 0.05) * S, y - S * 0.1); p.stroke(); } })),
      asleep: made((p) => hog(p, false)), awake: made((p) => hog(p, true)),
      flag: made((p) => { p.fillStyle = "rgb(0 0 0 / .25)"; p.beginPath(); p.ellipse(S * 0.5, S * 0.82, S * 0.2, S * 0.06, 0, 0, 7); p.fill(); p.fillStyle = "#f6ead0"; plate(p, S * 0.41, S * 0.16, S * 0.07, S * 0.66, S * 0.03); p.fill(); p.fillStyle = "#a9ddf7"; p.strokeStyle = "#1f4e68"; p.lineWidth = S * 0.035; p.lineJoin = "round"; p.beginPath(); p.moveTo(S * 0.48, S * 0.14); p.lineTo(S * 0.9, S * 0.33); p.lineTo(S * 0.48, S * 0.52); p.closePath(); p.fill(); p.stroke(); }),
    };
  }
  begin();
  function brush(i) {
    if (done || woke >= 0 || marks.has(i) || open.has(i)) return; garden ??= plant(cols, rows, count, i, near); hint = -1;
    if (garden.hogs.has(i)) { woke = i; clock = 0; shown.set(i, 0); sfx.thud(0.25); sfx.tock(-5, 0.3); return; }
    const fresh = sweep(i, open, near, garden.numbers), [x, y] = at(i); for (const [k, far] of fresh) { shown.set(k, -far * 0.045); marks.delete(k); } sfx.whoosh(Math.min(0.35, 0.06 + fresh.length * 0.01)); if (fresh.length < 3) sfx.tick(garden.numbers[i] + 2, 0.15);
    bits.add(x + S / 2, y + S / 2, any(LEAVES), 6, S * 4, S * 0.07); if (open.size === cols * rows - count) { done = true; clock = 0; for (const k of garden.hogs) marks.add(k); if (mine && !helped) best = record.offer(record.best + 1); for (const k of [2, 5, 9, 12]) sfx.chime(k, 0.26, 0.2 + k * 0.03); }
  }
  function mark(i) { if (done || woke >= 0 || open.has(i)) return; if (marks.has(i)) { marks.delete(i); sfx.tock(0, 0.15); } else { marks.add(i); sfx.tick(6, 0.2); } hint = -1; }
  /** A click on a number whose hedgehogs are all marked opens the rest around it. */
  function rest(i) { const n = open.get(i); if (!n || near[i].filter((k) => marks.has(k)).length !== n) return; for (const k of near[i]) if (!open.has(k) && !marks.has(k)) brush(k); }
  const under = (x, y) => { const a = Math.floor((x - ox) / S), b = Math.floor((y - oy) / S); return a >= 0 && b >= 0 && a < cols && b < rows ? b * cols + a : -1; };
  function sure() { const { safe, hogs } = think(open, near, cols * rows, count); for (const k of hogs) if (!marks.has(k)) return [k, true]; for (const k of marks) if (!hogs.has(k)) return [k, true]; const one = [...safe].find((k) => !open.has(k)); return one === undefined ? null : [one, false]; }
  function step() { if (!open.size) return brush(Math.floor(rows / 2) * cols + Math.floor(cols / 2)); const next = sure(); if (next) return next[1] ? mark(next[0]) : brush(next[0]); const shut = []; for (let i = 0; i < cols * rows; i++) if (!open.has(i) && !marks.has(i)) shut.push(i); if (shut.length) brush(any(shut)); }
  function act(id) {
    if (id === "new") begin(); else if (id === "size") { size = (size + 1) % SIZES.length; begin(); } else if (id === "mark") marking = !marking;
    else if (id === "tip" && open.size) { const { safe } = think(open, near, cols * rows, count); const one = [...safe].find((k) => !open.has(k)); hint = one ?? -1; if (hint >= 0 && marks.has(hint)) marks.delete(hint); helped = true; clock = 0; sfx.tick(5, 0.2); }
  }
  return {
    now: () => ({ mine, done, woke, open: open.size, marks: marks.size, cols, rows, count, fair: garden?.fair, middle: (i) => at(i).map((v) => v + S / 2), sure: () => sure(), hogs: garden ? [...garden.hogs] : [], buttons: keys.list().map((b) => [b.id, b.x, b.y]) }),
    frame(pen, dt, { mouse }) {
      clock += dt; grow = Math.min(1, grow + dt * 1.3); if (!mine) { wait -= dt; if (wait < 0) { if (done || woke >= 0) { if (clock > 3.5) { size = (size + 1) % SIZES.length; begin(); } } else { step(); wait = open.size < 2 ? 0.9 : 0.24; } } }
      pen.fillStyle = "rgb(0 0 0 / .3)"; plate(pen, ox - 5, oy - 2, cols * S + 10, rows * S + 10, S * 0.25); pen.fill(); pen.fillStyle = "#4d5a30"; plate(pen, ox - 5, oy - 5, cols * S + 10, rows * S + 10, S * 0.25); pen.fill();
      const over = mouse && !done && woke < 0 ? under(mouse.x, mouse.y) : -1;
      for (let i = 0; i < cols * rows; i++) {
        const [x, y] = at(i), t = shown.has(i) ? shown.get(i) + dt : null; if (t !== null) shown.set(i, t); const gone = t === null ? 0 : clamp(t / 0.32, 0, 1), sleeps = garden?.hogs.has(i), peek = (done || woke >= 0) && sleeps ? clamp(clock * 3 - ((i % cols) + ((i / cols) | 0)) * 0.05, 0, 1) : 0, away = Math.max(gone, peek);
        if (away > 0) { pen.drawImage(looks.ground[(i + ((i / cols) | 0) * (cols % 2 ? 0 : 1)) % 2], x, y, S + 0.5, S + 0.5); if (sleeps) { const hop = i === woke ? Math.abs(Math.sin(clock * 9)) * Math.exp(-clock * 2) * S * 0.25 : 0; pen.drawImage(woke >= 0 && i === woke ? looks.awake : looks.asleep, x, y - hop, S, S); if (i !== woke) say(pen, "z", x + S * (0.72 + 0.05 * Math.sin(clock * 2 + i)), y + S * (0.24 - 0.04 * Math.sin(clock * 1.6 + i)), S * 0.24, "rgb(60 50 35 / .7)", "italic"); } else if (open.get(i)) say(pen, String(open.get(i)), x + S / 2, y + S * 0.53, S * 0.56, INKS[open.get(i)], "700"); }
        if (away < 1) { const [kind, turn] = leaves[i], lift = i === over && !away ? S * 0.05 : 0, show = clamp(grow * 2.2 - ((i % cols) / cols + ((i / cols) | 0) / rows) * 0.6, 0, 1); pen.save(); pen.globalAlpha = (1 - away) * show; pen.translate(x + S / 2, y + S / 2 - lift - away * S * 0.5); pen.rotate(turn * Math.PI / 2 + away * 0.9); const s = 1 + away * 0.35; pen.scale(s, s); pen.drawImage(looks.pile[kind], -S / 2, -S / 2, S, S); pen.restore();
          if (marks.has(i) && !away) pen.drawImage(looks.flag, x, y - lift, S, S); if (i === hint) { pen.strokeStyle = `rgb(255 240 190 / ${0.6 + 0.4 * Math.sin(clock * 6)})`; pen.lineWidth = S * 0.08; plate(pen, x + S * 0.06, y + S * 0.06, S * 0.88, S * 0.88, S * 0.18); pen.stroke(); } }
      }
      bits.draw(pen, dt); const y = tall / 2 - bar / 2, left = count - marks.size;
      if (done) banner(pen, mine ? (best ? `Nobody woke up. ${record.best} ${record.best === 1 ? "garden" : "gardens"} cleared` : "Nobody woke up") : "Nobody woke up", 0, oy + rows * S / 2, z * 1.5); else if (woke >= 0) banner(pen, mine ? "One woke up. Click for a new garden" : "One woke up", 0, oy + rows * S / 2, z * 1.3);
      if (!mine) keys.set(pen, [["join", "Play yourself", true, true]], 0, y, w * 0.5); else if (done || woke >= 0) keys.set(pen, [["new", "Next garden", true, true], ["size", "Another size"]], 0, y, w * 0.6); else keys.set(pen, [["mark", marking ? "Marking" : "Mark", true, marking], ["tip", "Help me", open.size > 0], ["size", SIZES[size][0]]], 0, y, w * 0.6); keys.draw(pen, dt, mouse);
      if (!done) say(pen, `${Math.max(0, left)} asleep`, -w / 2 + z, y, z, "rgb(243 236 220 / .7)", "", "left"); if (record.best && w > 560) say(pen, `${record.best} cleared`, w / 2 - z, y, z * 0.85, "rgb(243 236 220 / .5)", "", "right");
    },
    poke(x, y) { if (!mine) { mine = true; begin(); return; } const id = keys.hit(x, y); if (id) return act(id); if (done || woke >= 0) return act("new"); const i = under(x, y); if (i < 0) return; if (open.has(i)) rest(i); else if (marking) mark(i); else brush(i); },
    second(x, y) { if (!mine) return; const i = under(x, y); if (i >= 0) mark(i); },
  };
}
