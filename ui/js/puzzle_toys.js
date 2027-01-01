// Three quiet puzzles: Curldle, where you guess a word, mahjong for one, and a cupboard to tidy.
import { any, between, disc, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { plate, sheet } from "./table_toys.js";
import { banner, buttons } from "./card_toys.js";
import { FIVE } from "./five_words.js";
import { hedgehogToy } from "./hedgehog_toy.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc", GOLD = "#dcc79a", DARK = "#1c1a17";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };
const shuffled = (list) => { const all = [...list]; for (let i = all.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [all[i], all[j]] = [all[j], all[i]]; } return all; };

// ---------------------------------------------------------------- Curldle
/** 2: the right letter in the right place, 1: it is somewhere else in the word, 0: not in it, or not that often. */
export function marks(guess, word) {
  const out = Array(guess.length).fill(0), left = {}; for (let i = 0; i < word.length; i++) if (guess[i] === word[i]) out[i] = 2; else left[word[i]] = (left[word[i]] || 0) + 1;
  for (let i = 0; i < guess.length; i++) if (!out[i] && left[guess[i]]) { out[i] = 1; left[guess[i]]--; } return out;
}
const KEYS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"];
function curldleToy(w, tall) {
  const N = 5, TRIES = 7, wide = w > tall * 1.75, head = clamp(tall * 0.07, 18, 34), S = wide ? Math.min((tall - head - 14) / TRIES, w * 0.42 / N) : Math.min((tall * 0.66 - head) / TRIES, w * 0.9 / N), kw = wide ? w * 0.5 : Math.min(w * 0.94, tall * 0.98), K = Math.min(kw / 10, wide ? tall * 0.15 : Math.min(tall * 0.085, (w / 2 - 6) / 5.4)), gx = wide ? -w * 0.25 : 0, kx = wide ? w * 0.225 : 0, top = -tall / 2 + head, ky = wide ? -K * 1.1 : tall / 2 - K * 3.35 - 6;
  const record = scores("curldle"), bits = sparks(); let word, rows, now, clock, state, mine = false, streak = 0, shake = 0, known, best = false, wait = 1, note = "", noted = 0, demo = "";
  const begin = () => { word = any(FIVE); rows = []; now = ""; clock = 9; state = "guess"; known = {}; best = false; wait = 1; note = ""; }; begin();
  const at = (r, c) => [gx + (c - (N - 1) / 2) * S, top + (r + 0.5) * S], turned = (c) => clamp((clock - c * 0.16) / 0.32, 0, 1);
  function enter() {
    if (state !== "guess") return; if (now.length < N) { shake = 1; sfx.thud(0.15); return; } if (rows.some((r) => r.text === now)) { note = "You had that one"; noted = 1.6; shake = 1; return; }
    rows.push({ text: now, marks: marks(now, word) }); now = ""; clock = 0; state = "turn";
  }
  function type(key) {
    if (state === "won" || state === "lost") { if (key === "enter" && clock > 1.6) begin(); return; } if (state !== "guess") return;
    if (key === "enter") enter(); else if (key === "backspace") { now = now.slice(0, -1); sfx.tick(0, 0.14); } else if (now.length < N) { now += key; sfx.tick(now.length + 1, 0.2); }
  }
  const board = () => { const all = []; KEYS.forEach((line, r) => [...line].forEach((key, i) => all.push({ key, text: key.toUpperCase(), x: kx + (i - (line.length - 1) / 2) * K, y: ky + r * K * 1.12, w: K * 0.9 }))); all.push({ key: "enter", text: "Enter", x: kx - K * 4.55, y: ky + 2 * K * 1.12, w: K * 1.65 }, { key: "backspace", text: "⌫", x: kx + K * 4.55, y: ky + 2 * K * 1.12, w: K * 1.65 }); return all; }, keys = board();
  const LOOK = ["#35312b", "#5a7fa0", "#c9973f"];
  /** The shapes say the same as the colours: a full disc is right, a ring is somewhere else, a faded letter is not in the word. */
  function stone(pen, x, y, r, letter, mark, squash = 1) {
    pen.save(); pen.translate(x, y); pen.scale(1, Math.max(0.03, squash));
    if (mark === 2) { pen.fillStyle = "rgb(0 0 0 / .3)"; disc(pen, 0, r * 0.08, r); pen.fillStyle = LOOK[2]; disc(pen, 0, 0, r); pen.strokeStyle = "rgb(255 246 220 / .55)"; pen.lineWidth = r * 0.07; pen.beginPath(); pen.arc(0, 0, r * 0.84, PI * 1.05, PI * 1.75); pen.stroke(); }
    else if (mark === 1) { pen.strokeStyle = LOOK[1]; pen.lineWidth = r * 0.2; pen.beginPath(); pen.arc(0, 0, r * 0.88, 0, 7); pen.stroke(); } else { pen.fillStyle = mark === 0 ? "rgb(255 255 255 / .035)" : "rgb(255 255 255 / .06)"; disc(pen, 0, 0, r); if (mark === -2) { pen.strokeStyle = "rgb(243 236 220 / .5)"; pen.lineWidth = 1.6; pen.beginPath(); pen.arc(0, 0, r, 0, 7); pen.stroke(); } }
    if (letter) say(pen, letter.toUpperCase(), 0, r * 0.06, r * 1.12, mark === 2 ? "#2a1d08" : mark === 0 ? "rgb(243 236 220 / .38)" : CREAM, "600"); pen.restore();
  }
  return {
    typing: false, type(key) { if (mine) type(key); },
    now: () => ({ word, rows, text: now, state, mine, streak, field: at(rows.length, 2), keys: keys.map((k) => [k.key, k.x, k.y]) }),
    frame(pen, dt, { mouse, time }) {
      clock += dt; shake = Math.max(0, shake - dt * 3.2); noted -= dt;
      if (state === "turn") { for (let c = 0; c < N; c++) { const t = clock - c * 0.16; if (t >= 0.16 && t - dt < 0.16) { const m = rows.at(-1).marks[c]; m === 2 ? sfx.chime(c + 3, 0.24) : m === 1 ? sfx.tock(c + 2, 0.22) : sfx.tick(0, 0.16); } }
        if (clock > 1.15) { const last = rows.at(-1); [...last.text].forEach((l, c) => { known[l] = Math.max(known[l] ?? 0, last.marks[c]); }); const won = last.text === word; state = won ? "won" : rows.length === TRIES ? "lost" : "guess";
          if (won) { for (let c = 0; c < N; c++) bits.add(...at(rows.length - 1, c), any(["#c9973f", "#5a7fa0", "#f3ecdc"]), 8, S * 6, S * 0.06); for (const k of [4, 7, 9, 12]) sfx.chime(k, 0.26, (k - 4) * 0.035); if (mine) { streak++; best = record.offer(streak); } } else if (state === "lost") { if (mine) streak = 0; sfx.tock(0, 0.25); } } }
      if (!mine) { wait -= dt; if (wait < 0) { if (state === "guess") { if (!demo) demo = any(FIVE.filter((f) => rows.every((r) => marks(r.text, f).join() === r.marks.join()))) || word; if (now.length < N) { now += demo[now.length]; wait = 0.13; } else { enter(); demo = ""; wait = 2; } } else if (state !== "turn") { if (clock > 4) begin(); } } }
      const r = S * 0.42, wob = Math.sin(shake * 22) * shake * S * 0.12, live = state === "guess" ? rows.length : -1;
      for (let y = 0; y < TRIES; y++) for (let c = 0; c < N; c++) {
        const [px, py] = at(y, c), row = rows[y]; if (!row) { const letter = y === live ? now[c] : ""; stone(pen, px + (y === live ? wob : 0), py, r * (letter ? 1 : 0.94), letter, letter ? -2 : -1); continue; }
        const t = y === rows.length - 1 && state === "turn" ? turned(c) : 1, hop = state === "won" && y === rows.length - 1 ? Math.max(0, Math.sin((clock - 1.15 - c * 0.09) * 7)) * (clock < 1.7 + c * 0.09 ? 1 : 0) * S * 0.18 : 0; stone(pen, px, py - hop, r, row.text[c], t < 0.5 ? -2 : row.marks[c], Math.abs(1 - t * 2));
      }
      if (live >= 0 && mine) { const [x, y] = at(live, Math.min(now.length, N - 1)); if (this.typing && now.length < N && Math.floor(time / 500) % 2) { pen.fillStyle = GOLD; pen.fillRect(x - 1, y - r * 0.5, 2, r); } if (this.typing) { pen.strokeStyle = "rgb(220 199 154 / .5)"; pen.lineWidth = 1.4; plate(pen, gx - S * N / 2 - 4, top + live * S, S * N + 8, S, S * 0.5); pen.stroke(); } }
      for (const k of keys) { const m = k.key.length > 1 ? -1 : known[k.key] ?? -1, over = mouse && Math.abs(mouse.x - k.x) < k.w / 2 && Math.abs(mouse.y - k.y) < K * 0.52; pen.fillStyle = m === 2 ? LOOK[2] : m === 1 ? LOOK[1] : m === 0 ? "rgb(255 255 255 / .03)" : over ? "#4a453c" : "#35312b"; plate(pen, k.x - k.w / 2, k.y - K * 0.49, k.w, K * 0.98, K * 0.24); pen.fill(); if (over && m > -1) { pen.strokeStyle = CREAM; pen.lineWidth = 1.2; pen.stroke(); } say(pen, k.text, k.x, k.y + 1, K * (k.key === "enter" ? 0.36 : 0.44), m === 2 ? "#2a1d08" : m === 0 ? "rgb(243 236 220 / .3)" : CREAM, "600"); }
      bits.draw(pen, dt); const z = head * 0.5; say(pen, !mine ? "Click to guess a word yourself" : state === "won" ? (best ? `${streak} in a row, your best so far. Click for the next` : "Yes! Click for the next word") : state === "lost" ? `It was “${word}”. Click for a new word` : noted > 0 ? note : this.typing ? "Type a word, then Enter" : rows.length ? `${TRIES - rows.length} left` : "Click the word field to type, or use the keys here", gx, -tall / 2 + head * 0.5, z, state === "won" ? GOLD : "rgb(243 236 220 / .8)", state === "guess" ? "italic" : "600");
      if (streak > 0 || record.best) say(pen, record.best ? `Best ${record.best} in a row` : "", w / 2 - 12, -tall / 2 + head * 0.5, z * 0.85, "rgb(243 236 220 / .5)", "", "right");
    },
    poke(x, y) {
      if (!mine) { mine = true; streak = 0; begin(); demo = ""; return; } if (state === "won" || state === "lost") { if (clock > 1.6) begin(); return; }
      const k = keys.find((n) => Math.abs(x - n.x) < n.w / 2 + 2 && Math.abs(y - n.y) < K * 0.55); if (k) { type(k.key); return; } this.typing = Math.abs(x - gx) < S * N / 2 + 10 && y > top && y < top + S * TRIES; if (this.typing) sfx.tick(3, 0.14);
    },
  };
}

// ---------------------------------------------------------------- mahjong for one
const block = (z, x0, x1, y0, y1) => { const out = []; for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) out.push({ x, y, z }); return out; };
export const LAYOUTS = [
  { name: "Hill", spots: [...block(0, 0, 7, 0, 5), ...block(1, 1.5, 5.5, 1, 4), ...block(2, 3, 4, 2, 3)] },
  { name: "Turtle", spots: [...[12, 8, 10, 12, 12, 10, 8, 12].flatMap((n, y) => block(0, 7 - n / 2, 6 + n / 2, y, y)), { x: 0, y: 3.5, z: 0 }, { x: 13, y: 3.5, z: 0 }, { x: 14, y: 3.5, z: 0 }, ...block(1, 4, 9, 1, 6), ...block(2, 5, 8, 2, 5), ...block(3, 6, 7, 3, 4), { x: 6.5, y: 3.5, z: 4 }] },
];
const near = (a, b) => Math.abs(a - b) < 1;
/** A tile can go when nothing lies on it, and nothing touches it on the left or on the right. */
export function loose(t, all) { let left = false, right = false; for (const o of all) { if (o === t || !near(o.y, t.y)) continue; if (o.z > t.z && near(o.x, t.x)) return false; if (o.z === t.z) { if (o.x === t.x - 1) left = true; if (o.x === t.x + 1) right = true; } } return !(left && right); }
/** Gives the tiles faces so that they can surely all be taken away: it takes pairs of loose places away itself, and notes them. Answers the order, or null if it got stuck. */
export function faces(spots, kinds) {
  const left = [...spots], order = [], names = shuffled(kinds);
  while (left.length) { const free = shuffled(left.filter((t) => loose(t, left))); if (free.length < 2) return null; const pair = free.slice(0, 2), kind = names[order.length]; for (const t of pair) { t.kind = kind; left.splice(left.indexOf(t), 1); } order.push(pair); }
  return order;
}
const WHEEL = "一二三四五六七八九", WINDS = [["東", "E"], ["南", "S"], ["西", "W"], ["北", "N"]], HAN = '"Microsoft YaHei", "Yu Gothic", "SimSun", "Noto Sans CJK SC", sans-serif';
/** What is on a tile. kind: 0-8 circles, 9-17 bamboo, 18-26 numbers, 27-30 winds, 31-33 dragons, 34 flowers, 35 seasons. In a square from 0 to 1, and 1.3 high. */
function drawFace(p, kind, twin) {
  const red = "#b03a2e", green = "#2f7048", blue = "#2f5078", put = (text, x, y, size, colour, font = HAN) => { p.fillStyle = colour; p.textAlign = "center"; p.textBaseline = "middle"; p.font = `700 ${size}px ${font}`; p.fillText(text, x, y); }, index = (text, colour) => put(text, 0.13, 0.15, 0.17, colour, SERIF);
  const spots = { 1: [[0.5, 0.65]], 2: [[0.5, 0.36], [0.5, 0.94]], 3: [[0.26, 0.32], [0.5, 0.65], [0.74, 0.98]], 4: [[0.3, 0.38], [0.7, 0.38], [0.3, 0.92], [0.7, 0.92]], 5: [[0.27, 0.34], [0.73, 0.34], [0.5, 0.65], [0.27, 0.96], [0.73, 0.96]], 6: [[0.32, 0.32], [0.68, 0.32], [0.32, 0.65], [0.68, 0.65], [0.32, 0.98], [0.68, 0.98]], 7: [[0.24, 0.24], [0.5, 0.36], [0.76, 0.48], [0.33, 0.76], [0.67, 0.76], [0.33, 1.04], [0.67, 1.04]], 8: [[0.32, 0.24], [0.68, 0.24], [0.32, 0.51], [0.68, 0.51], [0.32, 0.79], [0.68, 0.79], [0.32, 1.06], [0.68, 1.06]], 9: [[0.22, 0.28], [0.5, 0.28], [0.78, 0.28], [0.22, 0.65], [0.5, 0.65], [0.78, 0.65], [0.22, 1.02], [0.5, 1.02], [0.78, 1.02]] };
  if (kind < 9) { const n = kind + 1, r = [0.32, 0.21, 0.165, 0.17, 0.15, 0.145, 0.125, 0.125, 0.125][kind]; spots[n].forEach(([x, y], i) => { const c = n === 1 ? red : [blue, green, red][(i + n) % 3]; p.fillStyle = c; disc(p, x, y, r); p.strokeStyle = "#f7f0df"; p.lineWidth = r * 0.16; p.beginPath(); p.arc(x, y, r * 0.66, 0, 7); p.stroke(); p.fillStyle = "#f7f0df"; if (n === 1) for (let k = 0; k < 8; k++) disc(p, x + Math.cos(k * PI / 4) * r * 0.38, y + Math.sin(k * PI / 4) * r * 0.38, r * 0.09); disc(p, x, y, r * 0.17); }); return; }
  if (kind < 18) { const n = kind - 8; if (n > 1) index(String(n), green); (n === 1 ? [[0.5, 0.65]] : spots[n]).forEach(([x, y], i) => { const c = n > 4 && i === Math.floor(n / 2) ? red : i % 3 === 1 && n > 5 ? blue : green, high = n === 1 ? 0.95 : n < 4 ? 0.42 : n < 7 ? 0.3 : 0.23, wide = n === 1 ? 0.16 : 0.085; p.fillStyle = c; for (const s of [-1, 1]) { p.beginPath(); p.roundRect(x - wide / 2, y + (s < 0 ? -high / 2 : high * 0.03), wide, high * 0.47, wide * 0.4); p.fill(); } p.fillRect(x - wide * 0.8, y - high * 0.035, wide * 1.6, high * 0.07); if (n === 1) for (const s of [-1, 1]) { p.beginPath(); p.moveTo(x, y); p.quadraticCurveTo(x + s * 0.34, y - 0.34, x + s * 0.36, y - 0.06); p.quadraticCurveTo(x + s * 0.18, y - 0.02, x, y); p.fill(); } }); return; }
  if (kind < 27) { index(String(kind - 17), blue); put(WHEEL[kind - 18], 0.52, 0.42, 0.48, blue); put("萬", 0.52, 0.94, 0.5, red); return; }
  if (kind < 31) { const [sign, letter] = WINDS[kind - 27]; index(letter, blue); put(sign, 0.52, 0.7, 0.74, blue); return; }
  if (kind === 31) return put("中", 0.5, 0.67, 0.8, red); if (kind === 32) return put("發", 0.5, 0.67, 0.74, green); if (kind === 33) { p.strokeStyle = blue; p.lineWidth = 0.055; p.strokeRect(0.2, 0.24, 0.6, 0.82); p.lineWidth = 0.02; p.strokeRect(0.27, 0.31, 0.46, 0.68); return; }
  if (kind === 34) { const c = [red, "#c98a2f", "#8c5aa0", "#c4607a"][twin % 4]; p.strokeStyle = green; p.lineWidth = 0.05; p.beginPath(); p.moveTo(0.5, 0.6); p.quadraticCurveTo(0.42, 0.9, 0.55, 1.12); p.stroke(); p.fillStyle = green; p.beginPath(); p.ellipse(0.66, 0.92, 0.16, 0.07, -0.6, 0, 7); p.fill(); p.fillStyle = c; for (let k = 0; k < 5; k++) { const a = k * PI * 0.4 - PI / 2; disc(p, 0.5 + Math.cos(a) * 0.17, 0.5 + Math.sin(a) * 0.17, 0.14); } p.fillStyle = "#f0d27a"; disc(p, 0.5, 0.5, 0.1); return; }
  const c = [["#7fae5c", 0], ["#d9a33a", 1], ["#b8552f", 2], ["#5f86a8", 3]][twin % 4]; p.strokeStyle = p.fillStyle = c[0]; p.lineWidth = 0.05; p.lineCap = "round";
  if (c[1] === 3) for (let k = 0; k < 6; k++) { p.save(); p.translate(0.5, 0.65); p.rotate(k * PI / 3); p.beginPath(); p.moveTo(0, 0); p.lineTo(0, -0.34); p.moveTo(-0.09, -0.3); p.lineTo(0, -0.2); p.lineTo(0.09, -0.3); p.stroke(); p.restore(); }
  else if (c[1] === 1) { disc(p, 0.5, 0.65, 0.18); for (let k = 0; k < 10; k++) { const a = k * PI / 5; p.beginPath(); p.moveTo(0.5 + Math.cos(a) * 0.25, 0.65 + Math.sin(a) * 0.25); p.lineTo(0.5 + Math.cos(a) * 0.36, 0.65 + Math.sin(a) * 0.36); p.stroke(); } }
  else { p.beginPath(); p.moveTo(0.5, 0.26); p.bezierCurveTo(0.88, 0.5, 0.78, 0.9, 0.5, 0.98); p.bezierCurveTo(0.22, 0.9, 0.12, 0.5, 0.5, 0.26); p.fill(); p.strokeStyle = "#f7f0df"; p.lineWidth = 0.03; p.beginPath(); p.moveTo(0.5, 0.36); p.lineTo(0.5, 1.1); for (const y of [0.55, 0.7, 0.84]) { p.moveTo(0.5, y); p.lineTo(0.34, y - 0.09); p.moveTo(0.5, y); p.lineTo(0.66, y - 0.09); } p.stroke(); }
}
function mahjongToy(w, tall) {
  const z = clamp(Math.min(w / 860, tall / 560) * 16, 11.5, 22), bar = z * 2.9, record = scores("mahjong"), keys = buttons(z), bits = sparks(), looks = new Map();
  let which = tall < 380 || w < 620 ? 0 : Math.random() < 0.5 ? 1 : 0, tiles, order, TW, TH, D, ox, oy, picked = null, gone = [], flying = [], mine = false, wait = 1, clock = 0, tip = null, shaking = null, helped = false, done = false, best = false, born = 0, ended = 0, again = 0;
  function begin() {
    const L = LAYOUTS[which].spots, cols = Math.max(...L.map((t) => t.x)) + 1, rows = Math.max(...L.map((t) => t.y)) + 1, deep = Math.max(...L.map((t) => t.z)); TW = Math.min((w * 0.95) / (cols + deep * 0.11 + 0.2), (tall - bar - 14) / (rows * 1.3 + deep * 0.11 + 0.2)); TH = TW * 1.3; D = TW * 0.12; ox = -(cols * TW) / 2 + deep * D / 2; oy = -tall / 2 + (tall - bar - rows * TH) / 2 + deep * D / 2;
    const pairs = L.length / 2, kinds = Array.from({ length: pairs }, (_, i) => i % 36); do { tiles = L.map((t) => ({ ...t })); order = faces(tiles, kinds); } while (!order); const seen = {}; for (const t of tiles) { seen[t.kind] = (seen[t.kind] || 0) + 1; t.twin = seen[t.kind] - 1; } looks.clear();
    tiles.sort((a, b) => a.z - b.z || a.y - b.y || a.x - b.x); picked = tip = null; gone = []; flying = []; done = false; helped = false; best = false; clock = 0; born = 0; ended = again = 0;
  }
  begin();
  const spot = (t) => [ox + t.x * TW - t.z * D, oy + t.y * TH - t.z * D], sharp = Math.min(2.5, Math.max(1.2, 1100 / tall));
  function look(t) {
    const key = t.kind > 33 ? `${t.kind}-${t.twin % 4}` : t.kind; let made = looks.get(key); if (made) return made;
    made = sheet(TW + D * 1.3, TH + D * 1.3, sharp, (p) => { const R = TW * 0.1; p.fillStyle = "#2c5b45"; plate(p, D * 1.1, D * 1.1, TW - 1, TH - 1, R); p.fill(); p.fillStyle = "#cdbd98"; plate(p, D * 0.55, D * 0.55, TW - 1, TH - 1, R); p.fill(); const g = p.createLinearGradient(0, 0, TW, TH); g.addColorStop(0, "#fffaf0"); g.addColorStop(1, "#ecdfc4"); p.fillStyle = g; plate(p, 0, 0, TW - 1, TH - 1, R); p.fill(); p.strokeStyle = "rgb(90 70 40 / .45)"; p.lineWidth = 0.8; p.stroke(); p.save(); p.translate(TW * 0.07, TH * 0.07); p.scale(TW * 0.86, TW * 0.86); drawFace(p, t.kind, t.twin); p.restore(); });
    looks.set(key, made); return made;
  }
  const free = () => tiles.filter((t) => loose(t, tiles)), pairs = () => { const f = free(), out = []; for (let i = 0; i < f.length; i++) for (let j = i + 1; j < f.length; j++) if (f[i].kind === f[j].kind) out.push([f[i], f[j]]); return out; };
  let can = null; const chances = () => (can ??= pairs());
  function take(a, b) {
    tiles = tiles.filter((t) => t !== a && t !== b); gone.push([a, b]); can = null; picked = tip = null; const [ax, ay] = spot(a), [bx, by] = spot(b), mx = (ax + bx) / 2, my = (ay + by) / 2;
    flying.push({ a, b, from: [[ax, ay], [bx, by]], mid: [mx, my], t: 0 }); sfx.clack(0.4);
    if (!tiles.length) { done = true; clock = 0; if (mine) best = record.offer(record.best + 1); for (const k of [2, 5, 9, 12]) sfx.chime(k, 0.26, 0.3 + (k - 2) * 0.03); }
  }
  /** Answers false, with every tile as it was, when no order works out. */
  function mixed() { const before = tiles.map((t) => t.kind), kinds = []; const count = {}; for (const t of tiles) count[t.kind] = (count[t.kind] || 0) + 1; for (const [k, n] of Object.entries(count)) for (let i = 0; i < n / 2; i++) kinds.push(Number(k)); for (let k = 0; k < 200; k++) { const found = faces(tiles, kinds); if (found) { const seen = {}; for (const t of tiles) { seen[t.kind] = (seen[t.kind] || 0) + 1; t.twin = seen[t.kind] - 1; } looks.clear(); order = found; can = picked = tip = null; born = 0.4; sfx.whoosh(0.3); return true; } } tiles.forEach((t, i) => { t.kind = before[i]; }); return false; }
  /** Tiles that lie on each other may have no order that works out. Then pairs come back until there is one. When the last four are all the same, mixing them changes nothing, and the same end comes again: so each time one pair more comes back. */
  function act(id) {
    if (id === "tip") { const c = chances(); if (c.length) { tip = any(c); clock = 0; helped = true; sfx.tick(5, 0.2); } } else if (id === "back" && gone.length) { const pair = gone.pop(); tiles.push(...pair); tiles.sort((a, b) => a.z - b.z || a.y - b.y || a.x - b.x); flying = []; can = null; tip = picked = null; sfx.tock(2, 0.2); }
    else if (id === "mix") { if (!chances().length) { again = tiles.length === ended ? again + 1 : 0; ended = tiles.length; for (let k = 0; k < again && gone.length; k++) act("back"); } while (!mixed() && gone.length) act("back"); } else if (id === "new") { which = (which + 1) % 2; can = null; begin(); sfx.whoosh(0.3); }
  }
  return {
    now: () => ({ left: tiles.length, mine, done, pairs: chances().map((p) => p.map((t) => { const [x, y] = spot(t); return [x + TW * 0.3, y + TH * 0.3]; })), stuck: !done && !chances().length, picked: Boolean(picked), buttons: keys.list().map((b) => [b.id, b.x, b.y, b.on]) }),
    frame(pen, dt, { mouse }) {
      clock += dt; born = Math.min(1, born + dt * 1.1); if (shaking && (shaking.t -= dt * 3) < 0) shaking = null;
      if (!mine) { wait -= dt; if (wait < 0 && born === 1) { if (done) { if (clock > 3) { which = tall < 380 || w < 620 ? 0 : 1 - which; can = null; begin(); } } else { const next = order.shift(); if (next) take(...next); wait = 1; } } }
      const over = mouse && this.under(mouse.x, mouse.y);
      for (const t of tiles) {
        const [x, y] = spot(t), f = (t.open ??= { of: null, v: false }); if (f.of !== tiles) { f.of = tiles; f.v = loose(t, tiles); } const drop = clamp(born * 2.4 - t.z * 0.25 - t.x * 0.05, 0, 1), up = t === picked ? D * 0.9 : t === over && f.v ? D * 0.35 : 0, sh = shaking?.tile === t ? Math.sin(shaking.t * 20) * shaking.t * TW * 0.07 : 0; if (drop <= 0) continue;
        pen.globalAlpha = drop; if (t.z || t === picked) { pen.fillStyle = "rgb(0 0 0 / .2)"; plate(pen, x + D * 1.5, y + D * 1.7, TW, TH, TW * 0.12); pen.fill(); } const py = y - up - (1 - drop) ** 2 * TH; pen.drawImage(look(t), x - up + sh, py, TW + D * 1.3, TH + D * 1.3);
        if (!f.v) { pen.fillStyle = "rgb(42 32 20 / .2)"; plate(pen, x + sh, py, TW - 1, TH - 1, TW * 0.1); pen.fill(); } if (t === picked || (tip && tip.includes(t))) { pen.strokeStyle = t === picked ? "#d08a2e" : `rgb(208 138 46 / ${0.5 + 0.5 * Math.sin(clock * 6)})`; pen.lineWidth = TW * 0.07; plate(pen, x - up + 1.5, py + 1.5, TW - 4, TH - 4, TW * 0.1); pen.stroke(); } pen.globalAlpha = 1;
      }
      flying = flying.filter((f) => (f.t += dt * 2.3) < 1); for (const f of flying) { const go = Math.min(1, f.t * 1.7), e = go * go * (3 - 2 * go), out = clamp((f.t - 0.62) / 0.38, 0, 1); [f.a, f.b].forEach((t, i) => { const [x, y] = f.from[i], side = (i ? 1 : -1) * (f.from[0][0] <= f.from[1][0] ? 1 : -1) * TW * 0.5; pen.globalAlpha = 1 - out; const s = 1 + Math.sin(go * PI) * 0.12; pen.drawImage(look(t), x + (f.mid[0] + side - x) * e, y + (f.mid[1] - y) * e - out * TH * 0.3, (TW + D * 1.3) * s, (TH + D * 1.3) * s); }); pen.globalAlpha = 1; if (f.t > 0.58 && !f.hit) { f.hit = true; bits.add(f.mid[0] + TW / 2, f.mid[1] + TH / 2, GOLD, 12, TW * 5, TW * 0.05); sfx.tock(any([2, 4, 6]), 0.2); } } bits.draw(pen, dt);
      const y = tall / 2 - bar / 2, stuck = !done && mine && !chances().length; if (done) banner(pen, mine ? `All gone. ${record.best} ${record.best === 1 ? "board" : "boards"} cleared` : "All gone", 0, -z, z * 1.5, GOLD); else if (stuck) banner(pen, "No pair is free any more", 0, oy + z, z * 1.15);
      if (!mine) keys.set(pen, [["join", "Play yourself", true, true]], 0, y, w * 0.5); else if (done) keys.set(pen, [["new", "Next board", true, true]], 0, y, w * 0.5); else keys.set(pen, [["tip", "Show a pair", !stuck], ["back", "Undo", gone.length > 0], ["mix", "Mix the rest", true, stuck], ["new", "Another board"]], 0, y, w * 0.66); keys.draw(pen, dt, mouse);
      say(pen, done ? "" : `${tiles.length} left`, -w / 2 + z, y, z, "rgb(243 236 220 / .7)", "", "left"); if (record.best) say(pen, `${record.best} cleared`, w / 2 - z, y, z * 0.85, "rgb(243 236 220 / .5)", "", "right");
    },
    under(x, y) { for (let i = tiles.length - 1; i >= 0; i--) { const [px, py] = spot(tiles[i]); if (x > px && x < px + TW && y > py && y < py + TH) return tiles[i]; } return null; },
    poke(x, y) {
      if (!mine) { mine = true; can = null; begin(); return; } const id = keys.hit(x, y); if (id) return act(id); if (done) return act("new"); const t = this.under(x, y); if (!t) { picked = null; return; }
      if (!loose(t, tiles)) { shaking = { tile: t, t: 1 }; sfx.thud(0.12); return; } if (picked === t) { picked = null; return; } if (picked && picked.kind === t.kind) take(picked, t); else { picked = t; sfx.tick(3, 0.22); }
    },
  };
}

// ---------------------------------------------------------------- a cupboard to tidy
// Each thing: how wide and high it is, and how it is drawn from its middle at the bottom, up from there. d: a darker tone, l: a lighter one
const body = (p, points, fill) => { p.fillStyle = fill; p.beginPath(); for (const [k, ...v] of points) k === "M" ? p.moveTo(...v) : k === "L" ? p.lineTo(...v) : p.quadraticCurveTo(...v); p.closePath(); p.fill(); };
const THINGS = {
  mug: [0.74, 0.62, (p, c, d, l) => { p.strokeStyle = d; p.lineWidth = 0.075; p.beginPath(); p.ellipse(0.24, -0.32, 0.13, 0.16, 0, -PI / 2, PI / 2); p.stroke(); p.fillStyle = c; plate(p, -0.34, -0.6, 0.56, 0.6, 0.08); p.fill(); p.fillStyle = l; p.fillRect(-0.34, -0.42, 0.56, 0.1); }],
  jar: [0.62, 0.92, (p, c, d, l) => { p.fillStyle = "#c9d3cc"; plate(p, -0.29, -0.76, 0.58, 0.76, 0.1); p.fill(); p.fillStyle = c; plate(p, -0.25, -0.56, 0.5, 0.52, 0.07); p.fill(); p.fillStyle = d; plate(p, -0.26, -0.92, 0.52, 0.18, 0.04); p.fill(); p.fillStyle = "#f7f0df"; plate(p, -0.17, -0.42, 0.34, 0.2, 0.02); p.fill(); p.fillStyle = "rgb(255 255 255 / .4)"; p.fillRect(-0.24, -0.7, 0.05, 0.6); }],
  bottle: [0.4, 1.16, (p, c, d, l) => { body(p, [["M", -0.18, 0], ["L", -0.18, -0.6], ["Q", -0.18, -0.76, -0.07, -0.84], ["L", -0.07, -1.06], ["L", 0.07, -1.06], ["L", 0.07, -0.84], ["Q", 0.18, -0.76, 0.18, -0.6], ["L", 0.18, 0]], c); p.fillStyle = d; plate(p, -0.085, -1.16, 0.17, 0.13, 0.03); p.fill(); p.fillStyle = "#f7f0df"; p.fillRect(-0.18, -0.48, 0.36, 0.26); p.fillStyle = d; p.fillRect(-0.1, -0.38, 0.2, 0.05); }],
  teapot: [1.16, 0.8, (p, c, d, l) => { p.strokeStyle = d; p.lineWidth = 0.08; p.beginPath(); p.ellipse(0.38, -0.36, 0.17, 0.2, 0, -PI / 2, PI / 2); p.stroke(); body(p, [["M", -0.3, -0.42], ["Q", -0.5, -0.4, -0.56, -0.66], ["L", -0.47, -0.68], ["Q", -0.38, -0.56, -0.24, -0.58]], d); p.fillStyle = c; p.beginPath(); p.ellipse(0.02, -0.32, 0.4, 0.32, 0, 0, 7); p.fill(); p.fillStyle = d; p.fillRect(-0.18, -0.06, 0.4, 0.06); p.beginPath(); p.ellipse(0.02, -0.62, 0.2, 0.07, 0, 0, 7); p.fill(); disc(p, 0.02, -0.73, 0.06); p.fillStyle = l; for (const x of [-0.18, 0.02, 0.22]) disc(p, x, -0.32, 0.05); }],
  bowl: [0.96, 0.42, (p, c, d, l) => { body(p, [["M", -0.46, -0.4], ["Q", -0.4, -0.04, -0.17, -0.04], ["L", 0.17, -0.04], ["Q", 0.4, -0.04, 0.46, -0.4]], c); p.fillStyle = d; p.fillRect(-0.16, -0.06, 0.32, 0.06); p.fillStyle = l; p.fillRect(-0.45, -0.4, 0.9, 0.07); }],
  plates: [1.04, 0.36, (p, c, d, l) => { for (let k = 0; k < 4; k++) { body(p, [["M", -0.5, -0.1 - k * 0.08], ["Q", -0.3, -0.01 - k * 0.08, -0.2, -k * 0.08], ["L", 0.2, -k * 0.08], ["Q", 0.3, -0.01 - k * 0.08, 0.5, -0.1 - k * 0.08]], k % 2 ? l : c); } }],
  books: [0.86, 0.96, (p, c, d, l) => { [[c, 0.2, 0.9], [l, 0.15, 0.78], [d, 0.22, 0.95], ["#8a7a5c", 0.17, 0.84]].reduce((x, [f, b, t]) => { p.fillStyle = f; plate(p, x, -t, b, t, 0.02); p.fill(); p.fillStyle = "rgb(255 248 225 / .6)"; p.fillRect(x + 0.03, -t + 0.1, b - 0.06, 0.035); p.fillRect(x + 0.03, -0.16, b - 0.06, 0.035); return x + b + 0.015; }, -0.4); }],
  plant: [0.76, 1.12, (p, c, d, l) => { p.fillStyle = "#4f7d4c"; for (const [a, r] of [[-0.9, 0.5], [-0.45, 0.62], [0, 0.68], [0.45, 0.62], [0.9, 0.5]]) { p.save(); p.translate(0, -0.42); p.rotate(a); p.beginPath(); p.moveTo(0, 0); p.quadraticCurveTo(-0.14, -r * 0.6, 0, -r); p.quadraticCurveTo(0.14, -r * 0.6, 0, 0); p.fill(); p.restore(); } body(p, [["M", -0.25, -0.4], ["L", 0.25, -0.4], ["L", 0.18, 0], ["L", -0.18, 0]], c); p.fillStyle = d; plate(p, -0.29, -0.48, 0.58, 0.13, 0.03); p.fill(); }],
  clock: [0.72, 0.8, (p, c, d, l) => { p.fillStyle = d; for (const s of [-1, 1]) { p.save(); p.translate(s * 0.2, -0.04); p.rotate(-s * 0.4); p.fillRect(-0.035, -0.06, 0.07, 0.12); p.restore(); disc(p, s * 0.19, -0.71, 0.09); } p.fillStyle = c; disc(p, 0, -0.38, 0.34); p.fillStyle = "#f9f3e4"; disc(p, 0, -0.38, 0.27); p.strokeStyle = "#2c2620"; p.lineWidth = 0.035; p.lineCap = "round"; p.beginPath(); p.moveTo(0, -0.55); p.lineTo(0, -0.38); p.lineTo(0.12, -0.31); p.stroke(); }],
  candle: [0.36, 0.86, (p, c, d, l) => { p.fillStyle = l; plate(p, -0.1, -0.62, 0.2, 0.56, 0.03); p.fill(); p.fillStyle = c; plate(p, -0.18, -0.1, 0.36, 0.1, 0.04); p.fill(); p.strokeStyle = "#3a3028"; p.lineWidth = 0.025; p.beginPath(); p.moveTo(0, -0.62); p.lineTo(0, -0.7); p.stroke(); body(p, [["M", 0, -0.86], ["Q", 0.09, -0.72, 0, -0.67], ["Q", -0.09, -0.72, 0, -0.86]], "#e7a63c"); }],
  tin: [0.8, 0.56, (p, c, d, l) => { p.fillStyle = c; plate(p, -0.38, -0.46, 0.76, 0.46, 0.05); p.fill(); p.fillStyle = d; plate(p, -0.4, -0.56, 0.8, 0.15, 0.04); p.fill(); p.fillStyle = l; disc(p, 0, -0.205, 0.14); }],
  pot: [1.12, 0.66, (p, c, d, l) => { p.fillStyle = d; for (const s of [-1, 1]) { plate(p, s < 0 ? -0.55 : 0.39, -0.4, 0.16, 0.08, 0.03); p.fill(); } p.fillStyle = c; plate(p, -0.42, -0.47, 0.84, 0.47, 0.08); p.fill(); p.fillStyle = l; plate(p, -0.44, -0.54, 0.88, 0.1, 0.04); p.fill(); p.fillStyle = d; p.fillRect(-0.09, -0.61, 0.18, 0.08); }],
  vase: [0.56, 1.04, (p, c, d, l) => { body(p, [["M", -0.13, 0], ["Q", -0.34, -0.3, -0.24, -0.6], ["Q", -0.08, -0.78, -0.13, -1.02], ["L", 0.13, -1.02], ["Q", 0.08, -0.78, 0.24, -0.6], ["Q", 0.34, -0.3, 0.13, 0]], c); p.strokeStyle = l; p.lineWidth = 0.05; p.beginPath(); p.moveTo(-0.27, -0.42); p.quadraticCurveTo(0, -0.33, 0.27, -0.42); p.moveTo(-0.27, -0.54); p.quadraticCurveTo(0, -0.45, 0.27, -0.54); p.stroke(); }],
  basket: [1.0, 0.62, (p, c, d, l) => { body(p, [["M", -0.46, -0.46], ["L", 0.46, -0.46], ["L", 0.38, 0], ["L", -0.38, 0]], "#b58a52"); p.strokeStyle = "#8a6536"; p.lineWidth = 0.03; for (let k = 0; k < 4; k++) { p.beginPath(); p.moveTo(-0.45 + k * 0.02, -0.36 + k * 0.1); p.lineTo(0.45 - k * 0.02, -0.36 + k * 0.1); p.stroke(); } for (let k = -4; k < 5; k++) { p.beginPath(); p.moveTo(k * 0.1, -0.46); p.lineTo(k * 0.085, 0); p.stroke(); } p.fillStyle = c; body(p, [["M", -0.46, -0.46], ["Q", -0.2, -0.68, 0, -0.52], ["Q", 0.24, -0.7, 0.46, -0.46]], c); }],
};
const DYES = [["#b8573f", "#8a3c2a", "#efd0bd"], ["#c99a3e", "#93692a", "#f5e3b8"], ["#5c8a68", "#3d6248", "#d5e6d3"], ["#4f7597", "#345271", "#d2e0ec"], ["#8b6a96", "#614670", "#e4d6e8"], ["#d8cbb0", "#a3916d", "#fbf6e8"]];
function cupboardToy(w, tall) {
  const bw = Math.min(w * 0.9, tall * 1.15), lying = tall * 0.235, top = -tall / 2 + tall * 0.03, high = tall - lying - tall * 0.05, frameW = clamp(bw * 0.028, 7, 20), record = scores("cupboard"), bits = sparks(), z = clamp(tall * 0.03, 11, 20);
  let level = 1, things, shelves, U, mine = false, held = null, wait = 1, done = false, clock = 0, back, helping = null, wrong = 0, best = false, tidied = 0;
  function begin() {
    const rows = level < 3 ? 2 : level < 6 ? 3 : 4, inner = bw - frameW * 2, each = (high - frameW) / rows; U = (each - frameW) * 0.82; things = []; shelves = []; const sizes = {};      // two of a kind never have the same size, so each fits one shadow only
    for (let r = 0; r < rows; r++) {
      const y = top + frameW + (r + 1) * each - frameW, line = []; let left = inner - U * 0.24; const names = shuffled(Object.keys(THINGS)).filter((n) => THINGS[n][1] < 1.2);
      for (let tries = 0; tries < 60 && line.length < (level < 2 ? 3 : 9); tries++) { const name = any(names), scale = any((level > 3 ? [0.58, 0.72, 0.86, 1] : [0.72, 0.86, 1]).filter((n) => !sizes[name]?.includes(n))); if (!scale) continue; const dye = Math.floor(Math.random() * DYES.length), wide = THINGS[name][0] * U * scale + U * 0.13; if (wide > left) continue; (sizes[name] ||= []).push(scale); left -= wide; line.push({ name, scale, dye, wide }); }
      shelves.push(y); let x = -inner / 2 + U * 0.12 + left / 2; for (const t of line) { things.push({ ...t, tx: x + t.wide / 2, ty: y, home: false, a: 0, drop: 0, shelf: r }); x += t.wide; }
    }
    // the heap on the floor: spread out in the order of a shuffle, so that all can be reached
    const order = shuffled(things), small = Math.min(1, (w * 0.96) / order.reduce((n, t) => n + t.wide * 0.62, 0)); let x = -order.reduce((n, t) => n + t.wide * 0.62 * small, 0) / 2; for (const t of order) { x += t.wide * 0.31 * small; t.x = t.lx = x; t.y = t.ly = tall / 2 - z * 1.7 - lying * between(0, 0.16); t.la = t.a = between(-0.22, 0.22); t.size = t.rest = 0.72; x += t.wide * 0.31 * small; } things = order; held = null; helping = null; done = false; clock = 0; best = false; paintBack();
  }
  function outline(p, t, sharp) { const [, , draw] = THINGS[t.name], c = document.createElement("canvas"), W = t.wide * 1.3, H = U * 1.3; c.width = W * sharp; c.height = H * sharp; const q = c.getContext("2d"); q.scale(sharp, sharp); q.translate(W / 2, H * 0.94); q.scale(U * t.scale, U * t.scale); draw(q, "#000", "#000", "#000"); q.setTransform(1, 0, 0, 1, 0, 0); q.globalCompositeOperation = "source-in"; q.fillStyle = "rgb(26 16 8)"; q.fillRect(0, 0, c.width, c.height); p.globalAlpha = 0.36; p.drawImage(c, t.tx - W / 2, t.ty - H * 0.94, W, H); p.globalAlpha = 1; }
  function paintBack() {
    const sharp = Math.min(2, Math.max(1, 900 / tall));
    back = sheet(w, tall, sharp, (p) => {
      p.translate(w / 2, tall / 2); p.save(); p.shadowColor = "rgb(0 0 0 / .4)"; p.shadowBlur = 22 * sharp; p.shadowOffsetY = 8 * sharp; p.fillStyle = "#7b5536"; plate(p, -bw / 2, top, bw, high + frameW * 0.6, frameW * 0.5); p.fill(); p.restore(); p.fillStyle = "#a9815a"; p.fillRect(-bw / 2 + frameW, top + frameW, bw - frameW * 2, high - frameW * 1.4);
      p.save(); p.beginPath(); p.rect(-bw / 2 + frameW, top + frameW, bw - frameW * 2, high - frameW * 1.4); p.clip(); for (let x = -bw / 2 + frameW; x < bw / 2; x += bw / 9) { p.fillStyle = "rgb(50 28 12 / .22)"; p.fillRect(x, top, 1.6, high); } p.strokeStyle = "rgb(60 34 14 / .13)"; for (let k = 0; k < 70; k++) { const x = between(-bw / 2, bw / 2); p.lineWidth = between(0.5, 1.6); p.beginPath(); p.moveTo(x, top); p.bezierCurveTo(x + between(-6, 6), top + high / 3, x + between(-6, 6), top + high * 0.7, x, top + high); p.stroke(); }
      const g = p.createLinearGradient(0, top, 0, top + high); g.addColorStop(0, "rgb(30 16 6 / .34)"); g.addColorStop(0.2, "rgb(30 16 6 / .05)"); g.addColorStop(1, "rgb(30 16 6 / .16)"); p.fillStyle = g; p.fillRect(-bw / 2, top, bw, high); p.restore();
      for (const t of things) outline(p, t, sharp); for (const y of shelves) { p.fillStyle = "rgb(30 16 6 / .28)"; p.fillRect(-bw / 2 + frameW, y + frameW * 0.8, bw - frameW * 2, frameW * 0.55); const s = p.createLinearGradient(0, y, 0, y + frameW); s.addColorStop(0, "#9b7048"); s.addColorStop(1, "#6b4629"); p.fillStyle = s; p.fillRect(-bw / 2 + frameW * 0.6, y, bw - frameW * 1.2, frameW); }
    });
  }
  begin();
  const draw = (pen, t) => { const [, , paint] = THINGS[t.name], s = U * t.scale * t.size; pen.save(); pen.translate(t.x, t.y); pen.rotate(t.a); pen.scale(s * (1 + t.drop * 0.09), s * (1 - t.drop * 0.13)); paint(pen, ...DYES[t.dye]); pen.restore(); };
  const near2 = (t) => Math.hypot(t.x - t.tx, t.y - t.ty) < U * 0.36, hit = (x, y) => [...things].reverse().find((t) => { if (t.home) return false; const [a, b] = THINGS[t.name], s = U * t.scale * t.size; return Math.abs(x - t.x) < a * s / 2 + 5 && y < t.y + 8 && y > t.y - b * s - 6; });
  function put(t) { t.home = true; t.x = t.tx; t.y = t.ty; t.a = 0; t.size = 1; t.drop = 1; sfx.tock(t.shelf * 2 + 1, 0.32); bits.add(t.tx, t.ty, "#f5e3b8", 5, U * 2.2, U * 0.025); if (things.every((o) => o.home)) { done = true; clock = 0; if (mine) { tidied++; best = record.offer(tidied); } for (const k of [2, 5, 7, 11]) sfx.chime(k, 0.24, 0.15 + (k - 2) * 0.04); } }
  return {
    now: () => ({ mine, level, done, tidied, held: Boolean(held), things: things.map((t) => ({ name: t.name, scale: t.scale, home: t.home, x: t.x, y: t.y - THINGS[t.name][1] * U * t.scale * t.size / 2, base: t.y, tx: t.tx, ty: t.ty })) }),
    frame(pen, dt, { mouse }) {
      clock += dt; pen.drawImage(back, -w / 2, -tall / 2, w, tall);
      if (!mine) { wait -= dt; if (done) { if (clock > 2.6) { level = level > 4 ? 1 : level + 1; begin(); wait = 0.8; } } else if (!helping && wait < 0) { helping = things.find((t) => !t.home); if (helping) { helping.t = 0; helping.from = [helping.x, helping.y]; things.push(things.splice(things.indexOf(helping), 1)[0]); } }
        if (helping) { const t = helping; t.t = Math.min(1, t.t + dt * 1.5); const e = t.t * t.t * (3 - 2 * t.t); t.x = t.from[0] + (t.tx - t.from[0]) * e; t.y = t.from[1] + (t.ty - t.from[1]) * e - Math.sin(e * PI) * tall * 0.05; t.a = t.la * (1 - e); t.size = t.rest + (1 - t.rest) * e; if (t.t === 1) { put(t); helping = null; wait = 0.2; } } }
      if (held) { if (!mouse?.down) { const spot = near2(held), t = held; held = null; if (spot) put(t); else if (t.y < top + high) { wrong++; sfx.thud(0.12); } }
        else { held.x += (mouse.x - held.dx - held.x) * Math.min(1, dt * 26); held.y += (mouse.y - held.dy - held.y) * Math.min(1, dt * 26); held.a += -held.a * Math.min(1, dt * 12); held.size += (1 - held.size) * Math.min(1, dt * 12); if (near2(held)) { pen.fillStyle = "rgb(255 236 190 / .25)"; pen.beginPath(); const [a, b] = THINGS[held.name], s = U * held.scale; pen.arc(held.tx, held.ty - b * s / 2, Math.hypot(a, b) * s / 2 + U * 0.05, 0, 7); pen.fill(); } } }
      for (const t of things) { t.drop = Math.max(0, t.drop - dt * 5); if (!t.home && t !== held && t !== helping) { const k = Math.min(1, dt * 9); t.x += (t.lx - t.x) * k; t.y += (t.ly - t.y) * k; t.a += (t.la - t.a) * k; t.size += (t.rest - t.size) * k; } if (t.home) draw(pen, t); }
      const over = mouse && mine && !held && hit(mouse.x, mouse.y); for (const t of things) if (!t.home && t !== held) { if (t === over) { pen.save(); pen.translate(0, -3); draw(pen, t); pen.restore(); } else { pen.fillStyle = "rgb(0 0 0 / .25)"; pen.beginPath(); pen.ellipse(t.x, t.y, t.wide * t.size * 0.42, U * 0.05, 0, 0, 7); pen.fill(); draw(pen, t); } } if (held) draw(pen, held); bits.draw(pen, dt);
      if (done) banner(pen, mine ? (best ? `Tidy. ${tidied} in one go, your best. Click for the next` : "Tidy. Click for the next one") : "Tidy", 0, top + high * 0.5, z * 1.4, GOLD); else if (!mine) say(pen, "Click to tidy it yourself", 0, tall / 2 - z * 0.7, z, "rgb(243 236 220 / .75)", "italic"); else if (level === 1 && !things.some((t) => t.home)) say(pen, "Drag each thing to its shadow", 0, tall / 2 - z * 0.7, z, "rgb(243 236 220 / .75)", "italic");
    },
    poke(x, y) { if (!mine) { mine = true; level = 1; tidied = 0; begin(); return; } if (done) { if (clock > 0.5) { level++; begin(); } return; } const t = hit(x, y); if (!t) return; held = t; t.dx = x - t.x; t.dy = y - t.y; things.push(things.splice(things.indexOf(t), 1)[0]); sfx.pop(1.1); },
  };
}

export const PUZZLES = {
  hedgehogs: { name: "Sleeping hedgehogs", since: "1.53", hint: "Brush the leaves away and wake nobody. A number says how many sleep right beside it. A right click puts a flag. No garden needs a guess.", make: hedgehogToy },
  curldle: { name: "Curldle", since: "1.17", hint: "Guess the word with five letters. A full disc is right, a ring stands somewhere else in the word. Click the word field to type.", make: curldleToy },
  mahjong: { name: "Mahjong", since: "1.17", hint: "Take away equal tiles, two at a time. A tile is free when nothing lies on it and one side is open. Every board can be solved.", make: mahjongToy },
  cupboard: { name: "Tidy cupboard", since: "1.17", hint: "Drag each thing to the shadow that it fits. Two of a kind differ in size. Very calming.", make: cupboardToy },
};
