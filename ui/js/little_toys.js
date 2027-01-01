// Small games and a wonder: a row of three with things from the forest, scissors paper rock against the squirrel, and a fractal without an end.
import { any, between, cells, disc, power, rgb, scores, sparks } from "./toybox.js";
import { INSIDE, WIDE, rows } from "./fractal.js";
import { sfx } from "./sound.js";
import { LOGO } from "./squirrel.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', INK = "#ece6da", GOLD = "#dcc79a";
const ease = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
const say = (pen, text, x, y, size, colour = INK, alpha = 1, look = "") => { pen.globalAlpha = alpha; pen.fillStyle = colour; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); pen.globalAlpha = 1; };

// ---------------------------------------------------------------- things from the forest, in a square from -1 to 1
const slope = (p, x0, y0, x1, y1, ...stops) => { const g = p.createLinearGradient(x0, y0, x1, y1); stops.forEach((c, i) => g.addColorStop(i / (stops.length - 1), c)); return g; };
const glow = (p, x, y, r, ...stops) => { const g = p.createRadialGradient(x, y, 0, x, y, r); stops.forEach((c, i) => g.addColorStop(i / (stops.length - 1), c)); return g; };
const shape = (p, d, fill) => { p.fillStyle = fill; p.fill(new Path2D(d)); };
const THINGS = [
  function acorn(p) {
    shape(p, "M-.56-.16C-.56.38-.24.7 0 .92C.24.7.56.38.56-.16Z", slope(p, -0.5, 0, 0.6, 0.2, "#e0a55c", "#c27f38", "#7d4a1c"));
    shape(p, "M-.72-.1C-.76-.6-.34-.74 0-.74C.34-.74.76-.6.72-.1C.4.04-.4.04-.72-.1Z", slope(p, -0.6, -0.6, 0.6, 0, "#8d6239", "#5d3c20"));
    p.strokeStyle = "rgb(30 16 6 / .35)"; p.lineWidth = 0.05; for (let k = -2; k < 3; k++) { p.beginPath(); p.moveTo(k * 0.26 - 0.16, -0.66); p.lineTo(k * 0.26 + 0.2, -0.06); p.moveTo(k * 0.26 + 0.16, -0.66); p.lineTo(k * 0.26 - 0.2, -0.06); p.stroke(); }
    p.strokeStyle = "#5d3c20"; p.lineWidth = 0.13; p.lineCap = "round"; p.beginPath(); p.moveTo(0, -0.72); p.quadraticCurveTo(0.02, -0.88, 0.12, -0.92); p.stroke();
    shape(p, "M-.34.02C-.36.3-.26.46-.16.58C-.2.4-.22.2-.2.03Z", "rgb(255 240 210 / .45)");
  },
  function leaf(p) {
    shape(p, "M-.72.74C-.98-.1-.4-.84.82-.84C.9.36.2.98-.72.74Z", slope(p, -0.7, -0.6, 0.6, 0.7, "#a4cf74", "#5f9c4a", "#34693a"));
    p.strokeStyle = "rgb(236 248 205 / .6)"; p.lineCap = "round"; p.lineWidth = 0.07; p.beginPath(); p.moveTo(-0.86, 0.9); p.quadraticCurveTo(-0.2, 0.2, 0.6, -0.62); p.stroke();
    p.lineWidth = 0.04; for (const [x, y, a, b] of [[-0.36, 0.34, -0.5, -0.08], [-0.04, 0.02, -0.1, -0.46], [0.24, -0.26, 0.24, -0.62], [-0.3, 0.29, 0.1, 0.56], [0.02, -0.04, 0.46, 0.2], [0.3, -0.32, 0.64, -0.14]]) { p.beginPath(); p.moveTo(x, y); p.lineTo(a, b); p.stroke(); }
  },
  function berry(p) {
    p.fillStyle = glow(p, -0.28, -0.3, 1.25, "#9fb6ee", "#5570c4", "#2b3a83", "#1d2760"); disc(p, 0, 0.04, 0.82);
    p.fillStyle = "#1b2354"; p.beginPath(); for (let k = 0; k < 10; k++) { const a = k * PI / 5 - PI / 2, r = k % 2 ? 0.13 : 0.32; p.lineTo(0.1 + Math.cos(a) * r, -0.14 + Math.sin(a) * r * 0.8); } p.fill();
    p.fillStyle = "rgb(255 255 255 / .5)"; p.beginPath(); p.ellipse(-0.4, -0.38, 0.17, 0.1, -0.7, 0, 7); p.fill();
  },
  function mushroom(p) {
    shape(p, "M-.26-.02C-.2.4-.4.86-.34.9C-.1 1 .16 1 .36.9C.4.8.2.4.26-.02Z", slope(p, -0.3, 0, 0.36, 0, "#fff6e4", "#e8d6b8", "#b39c78"));
    shape(p, "M-.92.06C-.92-.62-.42-.88 0-.88C.42-.88.92-.62.92.06C.5.24-.5.24-.92.06Z", glow(p, -0.25, -0.5, 1.3, "#f0745c", "#cf3f30", "#86201d"));
    p.fillStyle = "#fdf1dd"; for (const [x, y, r] of [[-0.42, -0.4, 0.15], [0.08, -0.6, 0.12], [0.5, -0.32, 0.14], [0.02, -0.16, 0.17], [-0.68, -0.04, 0.09], [0.72, -0.02, 0.08]]) { p.beginPath(); p.ellipse(x, y, r, r * 0.8, 0, 0, 7); p.fill(); }
  },
  function flower(p) {
    for (let k = 0; k < 9; k++) { p.save(); p.rotate(k * 2 * PI / 9); p.fillStyle = slope(p, 0, -0.9, 0, -0.1, "#fffaf0", "#f3e6d2", "#cdb79a"); p.beginPath(); p.ellipse(0, -0.56, 0.21, 0.36, 0, 0, 7); p.fill(); p.strokeStyle = "rgb(120 90 60 / .22)"; p.lineWidth = 0.03; p.stroke(); p.restore(); }
    p.fillStyle = glow(p, -0.08, -0.1, 0.36, "#ffe38a", "#e9ae2f", "#b5761a"); disc(p, 0, 0, 0.3);
  },
  function pumpkin(p) {
    for (const [x, r] of [[-0.52, 0.36], [0.52, 0.36], [-0.27, 0.4], [0.27, 0.4], [0, 0.36]]) { p.fillStyle = glow(p, x - 0.08, -0.2, 0.95, "#ffb45e", "#e57f27", "#a84c12"); p.beginPath(); p.ellipse(x, 0.14, r, 0.64, 0, 0, 7); p.fill(); p.strokeStyle = "rgb(110 44 8 / .35)"; p.lineWidth = 0.035; p.stroke(); }
    p.strokeStyle = "#5c7a3a"; p.lineWidth = 0.17; p.lineCap = "round"; p.beginPath(); p.moveTo(0, -0.46); p.quadraticCurveTo(0, -0.74, 0.18, -0.82); p.stroke();
  },
];
const TINTS = ["#d99a4e", "#86bd63", "#6f8ade", "#de5a48", "#f4e4c4", "#ee9340"];
/** A thing painted once, with a soft shadow under it. */
function stamp(paint, size) {
  const m = Math.max(24, Math.ceil(size * 2)), c = document.createElement("canvas"); c.width = c.height = m;
  const p = c.getContext("2d"); p.translate(m / 2, m / 2); p.scale(m * 0.42, m * 0.42); p.shadowColor = "rgb(0 0 0 / .4)"; p.shadowBlur = m * 0.05; p.shadowOffsetY = m * 0.03;
  const flat = document.createElement("canvas"); flat.width = flat.height = m; const q = flat.getContext("2d"); q.translate(m / 2, m / 2); q.scale(m * 0.42, m * 0.42); paint(q);
  p.setTransform(1, 0, 0, 1, 0, 0); p.drawImage(flat, 0, 0); return c;
}

// ---------------------------------------------------------------- three in a row
function matchToy(w, tall) {
  const N = 8, MOVES = 30, head = Math.min(64, tall * 0.13), S = Math.min(w * 0.96, tall - head - 12) / N, X = -S * N / 2, Y = -tall / 2 + head + (tall - head - S * N) / 2;
  const art = THINGS.map((t) => stamp(t, S)), bits = sparks(), record = scores("match");
  let g = [], state = "idle", clock = 0, pair = null, picked = null, chain = 0, points = 0, shown = 0, left = MOVES, mine = false, wait = 1, held = null, calls = [], best = false, idle = 0;
  const at = (c, r) => (g[r] && g[r][c]) || null, piece = (k, y = 0) => ({ k, x: 0, y, v: 0, gone: 0 });
  function matched() {
    const out = new Set();
    for (const [dc, dr] of [[1, 0], [0, 1]]) for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) {
      const k = at(c, r)?.k; if (k === undefined || at(c - dc, r - dr)?.k === k) continue;
      let n = 1; while (at(c + dc * n, r + dr * n)?.k === k) n++;
      if (n > 2) for (let i = 0; i < n; i++) out.add((r + dr * i) * N + c + dc * i);
    }
    return out;
  }
  const flip = (a, b) => { const t = g[a[1]][a[0]]; g[a[1]][a[0]] = g[b[1]][b[0]]; g[b[1]][b[0]] = t; };
  function chances() {
    const out = [];
    for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) for (const to of [[c + 1, r], [c, r + 1]]) if (to[0] < N && to[1] < N) { flip([c, r], to); const n = matched().size; flip([c, r], to); if (n) out.push([[c, r], to, n]); }
    return out;
  }
  function deal() { do { g = []; for (let r = 0; r < N; r++) { g.push([]); for (let c = 0; c < N; c++) { let k; do k = Math.floor(Math.random() * THINGS.length); while ((at(c - 1, r)?.k === k && at(c - 2, r)?.k === k) || (at(c, r - 1)?.k === k && at(c, r - 2)?.k === k)); g[r].push(piece(k, -N - (N - r) * 0.25 - c * 0.12)); } } } while (!chances().length); state = "fall"; chain = 0; }
  const begin = () => { points = shown = 0; left = MOVES; best = false; calls = []; deal(); };
  begin();
  function swap(a, b) {
    if (state !== "idle" || left < 1) return false;
    pair = [a, b]; flip(a, b); state = "swap"; chain = 0; picked = null;
    const [p, q] = [at(...a), at(...b)]; p.x = b[0] - a[0]; p.y = b[1] - a[1]; q.x = -p.x; q.y = -p.y; sfx.tick(4, 0.2); return true;
  }
  function burst(found) {
    chain++; const list = [...found]; points += list.length * 10 * chain; state = "pop"; clock = 0;
    let sx = 0, sy = 0; for (const i of list) { const c = i % N, r = Math.floor(i / N), p = at(c, r); p.gone = 0.001; sx += c; sy += r; bits.add(X + (c + 0.5) * S, Y + (r + 0.5) * S, TINTS[p.k], 6, S * 4, S * 0.05); }
    calls.push({ x: X + (sx / list.length + 0.5) * S, y: Y + (sy / list.length + 0.5) * S, text: `+${list.length * 10 * chain}`, life: 1, big: Math.min(1.7, 0.9 + chain * 0.15 + list.length * 0.03) });
    for (let k = 0; k < Math.min(4, list.length - 1); k++) sfx.chime(chain * 2 + k * 2, 0.24, k * 0.06); sfx.pop(0.9 + chain * 0.12);
  }
  const over = () => left < 1 && state === "idle";
  return {
    now: () => ({ state, points, left, mine, over: over(), kinds: g.map((row) => row.map((p) => p.k)), chances: chances().length, spot: (c, r) => [X + (c + 0.5) * S, Y + (r + 0.5) * S], next: chances()[0], cell: S, left_top: [X, Y] }),
    frame(pen, dt, { mouse }) {
      if (state === "swap") { let still = false; for (const s of pair) { const p = at(...s); for (const k of ["x", "y"]) { const go = dt * 7; p[k] = Math.abs(p[k]) <= go ? 0 : p[k] - Math.sign(p[k]) * go; still ||= p[k] !== 0; } }
        if (!still) { if (pair.done) { pair = null; state = "idle"; } else { const found = matched(); if (found.size) { left--; pair = null; burst(found); } else { const back = pair; state = "idle"; swap(...back); pair.done = true; sfx.thud(0.2); } } } }
      else if (state === "pop") { clock += dt; for (const row of g) for (const p of row) if (p.gone) p.gone = Math.min(1, clock / 0.2);
        if (clock > 0.2) { for (let c = 0; c < N; c++) { const stay = []; for (let r = N - 1; r >= 0; r--) { const p = at(c, r); if (!p.gone) stay.push([p, r]); } const need = N - stay.length; for (let r = N - 1, i = 0; r >= 0; r--, i++) { if (i < stay.length) { const [p, was] = stay[i]; p.y = was - r; p.v = 0; g[r][c] = p; } else g[r][c] = piece(Math.floor(Math.random() * THINGS.length), -need - 0.15 * (i - stay.length)); } } state = "fall"; } }
      else if (state === "fall") { let still = false, hit = 0; for (const row of g) for (const p of row) { if (p.y < 0) { p.v += 46 * dt; p.y += p.v * dt; if (p.y >= 0) { hit = Math.max(hit, p.v); p.y = 0; p.sq = Math.min(1, p.v / 14); p.v = 0; } else still = true; } } if (hit) sfx.tock(Math.floor(between(0, 4)), Math.min(0.16, hit / 90));
        if (!still) { const found = matched(); if (found.size) burst(found); else { state = "idle"; if (!chances().length) deal(); else if (left < 1) { best = mine && record.offer(points); sfx.chime(9, 0.3); sfx.chime(12, 0.3, 0.12); } } } }
      if (state === "idle") { idle += dt; if (!mine) { wait -= dt; if (over()) { if (wait < -3) { begin(); wait = 1; } } else if (wait < 0) { const list = chances(); swap(...any(list)); wait = 0.55; } } } else idle = 0;
      if (mouse?.down && held && state === "idle") { const dx = mouse.x - held.x, dy = mouse.y - held.y; if (Math.max(Math.abs(dx), Math.abs(dy)) > S * 0.42) { const to = Math.abs(dx) > Math.abs(dy) ? [held.c + Math.sign(dx), held.r] : [held.c, held.r + Math.sign(dy)]; const from = [held.c, held.r]; held = null; if (at(...to)) swap(from, to); } }
      if (!mouse?.down) held = null;
      shown += (points - shown) * Math.min(1, dt * 9); if (points - shown < 0.6) shown = points;
      pen.fillStyle = "rgb(255 255 255 / .035)"; pen.beginPath(); pen.roundRect(X - 6, Y - 6, S * N + 12, S * N + 12, S * 0.24); pen.fill();
      pen.fillStyle = "rgb(0 0 0 / .13)"; for (let r = 0; r < N; r++) for (let c = r % 2; c < N; c += 2) { pen.beginPath(); pen.roundRect(X + c * S + 1.5, Y + r * S + 1.5, S - 3, S - 3, S * 0.16); pen.fill(); }
      const over2 = mouse && state === "idle" && at(Math.floor((mouse.x - X) / S), Math.floor((mouse.y - Y) / S)), tip = mine && idle > 7 && !over() && chances()[0];
      pen.save(); pen.beginPath(); pen.rect(-w / 2, Y - 6, w, S * N + 12); pen.clip();
      for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) {
        const p = at(c, r), hint = tip && tip.slice(0, 2).some((t) => t[0] === c && t[1] === r), me = picked && picked[0] === c && picked[1] === r;
        p.sq = Math.max(0, (p.sq || 0) - dt * 5); const sq = Math.sin(p.sq * PI) * 0.14, big = S * (1 - p.gone) * (1 + p.gone * 0.9 + (p === over2 ? 0.07 : 0) + (me ? 0.09 + Math.sin(performance.now() / 130) * 0.03 : 0) + (hint ? 0.07 * Math.sin(performance.now() / 160) : 0));
        if (me) { pen.fillStyle = "rgb(220 199 154 / .2)"; pen.beginPath(); pen.roundRect(X + c * S + 2, Y + r * S + 2, S - 4, S - 4, S * 0.18); pen.fill(); }
        if (big > 0) pen.drawImage(art[p.k], X + (c + 0.5 + p.x) * S - big * (1 + sq) / 2, Y + (r + 1 + p.y) * S - S * 0.5 - big * (1 - sq) / 2 + sq * S * 0.4, big * (1 + sq), big * (1 - sq));
      }
      pen.restore(); bits.draw(pen, dt);
      calls = calls.filter((c) => (c.life -= dt * 1.1) > 0); for (const c of calls) { pen.lineWidth = S * 0.09; pen.lineJoin = "round"; pen.strokeStyle = "rgb(24 20 14 / .8)"; pen.globalAlpha = Math.min(1, c.life * 2); pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `600 ${S * 0.42 * c.big}px ${SERIF}`; pen.strokeText(c.text, c.x, c.y - (1 - c.life) * S * 0.9); say(pen, c.text, c.x, c.y - (1 - c.life) * S * 0.9, S * 0.42 * c.big, "#fff6df", Math.min(1, c.life * 2), "600"); }
      const y = -tall / 2 + head / 2 + 2, z = clamp(head * 0.44, 15, 28); pen.textBaseline = "middle"; say(pen, Math.round(shown).toLocaleString("en"), 0, y, z * 1.25, GOLD, 1, "600"); pen.font = `${z * 0.6}px ${SERIF}`; pen.fillStyle = INK; pen.globalAlpha = 0.65; pen.textAlign = "left"; pen.fillText(`${left} ${left === 1 ? "move" : "moves"} left`, X, y); pen.textAlign = "right"; pen.fillText(record.best ? `Best ${record.best.toLocaleString("en")}` : "", X + S * N, y); pen.globalAlpha = 1;
      if (over()) { pen.fillStyle = "rgb(20 18 15 / .72)"; pen.beginPath(); pen.roundRect(X - 6, Y - 6, S * N + 12, S * N + 12, S * 0.24); pen.fill(); const m = Y + S * N / 2; say(pen, points.toLocaleString("en"), 0, m - S * 0.45, S * 1.3, GOLD, 1, "600"); say(pen, best ? "Your best so far" : "That was the last move", 0, m + S * 0.5, S * 0.42); if (mine) say(pen, "Click for a new round", 0, m + S * 1.15, S * 0.32, INK, 0.65, "italic"); }
    },
    poke(x, y) {
      if (!mine) { mine = true; begin(); return; } if (over()) return begin(); if (state !== "idle") return;
      const c = Math.floor((x - X) / S), r = Math.floor((y - Y) / S); if (!at(c, r)) { picked = null; return; }
      if (picked && Math.abs(picked[0] - c) + Math.abs(picked[1] - r) === 1) { swap(picked, [c, r]); return; }
      picked = picked && picked[0] === c && picked[1] === r ? null : [c, r]; held = { c, r, x, y }; sfx.tick(2, 0.15);
    },
  };
}

// ---------------------------------------------------------------- scissors, paper, rock
const HANDS = ["scissors", "paper", "rock"];       // each beats the next one
const SIGNS = {
  scissors(p, open = 0.32) {
    for (const s of [-1, 1]) { p.save(); p.translate(0, 0.12); p.rotate(s * open); const steel = slope(p, -0.1, 0, 0.1, 0, "#f4f6f7", "#b9c3c8", "#7d8a91"); shape(p, s < 0 ? "M-.1.06L-.09-.72L.06-1.06L.1.06Z" : "M.1.06L.09-.72L-.06-1.06L-.1.06Z", steel);
      p.strokeStyle = s < 0 ? "#c4503f" : "#d96551"; p.lineWidth = 0.15; p.beginPath(); p.ellipse(s * 0.05, 0.56, 0.2, 0.28, s * -0.12, 0, 7); p.stroke(); p.lineWidth = 0.17; p.lineCap = "round"; p.beginPath(); p.moveTo(0, 0.02); p.lineTo(s * 0.02, 0.26); p.stroke(); p.restore(); }
    p.fillStyle = "#59636a"; disc(p, 0, 0.12, 0.075); p.fillStyle = "#dfe5e8"; disc(p, -0.02, 0.1, 0.03);
  },
  paper(p) {
    p.save(); p.rotate(-0.09); shape(p, "M-.62-.86L.34-.86L.64-.56L.64.88L-.62.88Z", slope(p, -0.6, -0.8, 0.6, 0.9, "#fffdf6", "#f3ead8", "#d9cbb0")); shape(p, "M.34-.86L.34-.56L.64-.56Z", "#c6b592");
    p.strokeStyle = "rgb(80 110 160 / .38)"; p.lineWidth = 0.035; for (let k = 0; k < 6; k++) { p.beginPath(); p.moveTo(-0.44, -0.4 + k * 0.21); p.lineTo(k === 5 ? 0.1 : 0.46, -0.4 + k * 0.21); p.stroke(); } p.restore();
  },
  rock(p) {
    shape(p, "M-.86.3L-.74-.3L-.3-.74L.28-.7L.76-.28L.88.3L.5.72L-.46.74Z", "#6f6a63"); shape(p, "M-.74-.3L-.3-.74L.28-.7L.02-.26L-.42-.1Z", "#b5afa4"); shape(p, "M.28-.7L.76-.28L.4.02L.02-.26Z", "#9b958b"); shape(p, "M-.74-.3L-.42-.1L-.5.4L-.86.3Z", "#8d877d"); shape(p, "M-.42-.1L.02-.26L.4.02L.24.46L-.5.4Z", "#847e75"); shape(p, "M.76-.28L.88.3L.5.72L.24.46L.4.02Z", "#5d5852");
  },
};
function handsToy(w, tall) {
  const record = scores("hands"), bits = sparks(), U = Math.min(w / 5.2, tall / 5), art = HANDS.map((n) => stamp((p) => { p.scale(0.86, 0.86); SIGNS[n](p); }, U * 1.9)), up = -U * 0.82, low = tall / 2 - U * 0.72, side = Math.min(w * 0.26, U * 1.9), said = {};
  let state = "wait", clock = 0, yours = 0, theirs = 1, won = 0, row = 0, count = -1, mine = false, before = null, best = false, waited = 0, hot = -1;
  const button = (i) => [(i - 1) * U * 1.45, low], logo = LOGO.lines.map((l) => new Path2D(`M${l.map((p) => p.join(" ")).join("L")}`));
  /** Mostly chance. Now and then it remembers what you like to do next, so habits lose. */
  function think() {
    const seen = before !== null && said[before]; if (!seen || Math.random() > 0.3) return Math.floor(Math.random() * 3);
    const next = seen.indexOf(Math.max(...seen)); return (next + 2) % 3;
  }
  function play(i) { theirs = think(); if (mine) { if (before !== null) (said[before] ||= [0, 0, 0])[i]++; before = i; } yours = i; state = "count"; clock = 0; count = -1; best = false; }
  function reveal() {
    won = yours === theirs ? 0 : (yours + 1) % 3 === theirs ? 1 : -1; state = "show"; clock = 0; sfx.thud(0.45);
    if (won > 0) { row++; for (let k = 0; k < 3; k++) sfx.chime(4 + k * 2 + Math.min(6, row), 0.25, 0.25 + k * 0.08); if (mine) best = record.offer(row); } else if (won < 0) { row = 0; sfx.boing(-3, 0.3); }
  }
  const words = () => { const [a, b] = won > 0 ? [yours, theirs] : [theirs, yours]; return won ? ["Scissors cut paper", "Paper wraps rock", "Rock blunts scissors"][a] : "The same: again"; };
  return {
    now: () => ({ state, yours, theirs, won, row, best: record.best, button }),
    frame(pen, dt, { mouse }) {
      clock += dt; hot = -1; for (let i = 0; i < 3; i++) if (mouse && Math.hypot(mouse.x - button(i)[0], mouse.y - button(i)[1]) < U * 0.62) hot = i;
      if (!mine && state !== "count" && (waited += dt) > (state === "wait" ? 0.8 : 2.4)) { waited = 0; play(Math.floor(Math.random() * 3)); }
      if (state === "count") { const n = Math.floor(clock / 0.3); if (n !== count && n < 3) { count = n; sfx.tock(n * 2, 0.35); } if (clock >= 0.9) reveal(); }
      const swing = state === "count" ? -Math.abs(Math.sin(clock / 0.3 * PI)) * U * 0.5 : 0, show = state === "show", t = show ? clock : 0;
      for (const s of [-1, 1]) {
        const me = s < 0, k = me ? yours : theirs, lost = show && won !== 0 && (won > 0) !== me, wins = show && won !== 0 && !lost, hit = ease((t - 0.18) / 0.14) * (1 - ease((t - 0.5) / 0.3));
        const x = s * side - (wins ? s * hit * side * 0.95 : 0) + (lost ? s * ease((t - 0.3) / 0.25) * U * 0.25 : 0), y = up + swing + (lost ? ease((t - 0.3) / 0.3) * U * 0.16 : 0), big = U * 1.9 * (show ? 1 + Math.max(0, 0.18 - t) * 1.4 : 1);
        pen.fillStyle = "rgb(0 0 0 / .22)"; pen.beginPath(); pen.ellipse(x, up + U * 1.02, U * 0.62 * (1 + swing / U * 0.5), U * 0.1, 0, 0, 7); pen.fill();
        pen.save(); pen.translate(x, y); pen.rotate(lost ? s * ease((t - 0.3) / 0.3) * 0.5 : wins ? -s * hit * 0.35 : state === "count" ? s * 0.12 : 0); pen.globalAlpha = lost ? 1 - ease((t - 0.35) / 0.5) * 0.55 : 1;
        if (show) pen.drawImage(art[k], -big / 2, -big / 2, big, big); else { pen.fillStyle = me ? "#c9b488" : "#8f8168"; pen.beginPath(); pen.roundRect(-U * 0.55, -U * 0.55, U * 1.1, U * 1.1, U * 0.3); pen.fill(); say(pen, "?", 0, U * 0.04, U * 0.72, "#2a261f", 0.75, "600"); }
        pen.restore();
        if (lost && t > 0.3 && t - dt <= 0.3) { bits.add(x, y, GOLD, 16, U * 3.4, U * 0.035); sfx.clack(0.5); }
      }
      say(pen, "You", -side, up - U * 1.28, U * 0.26, INK, 0.75);
      pen.save(); pen.translate(side - U * 0.23, up - U * 1.5); pen.scale(U * 0.0046, U * 0.0046); pen.strokeStyle = GOLD; pen.lineWidth = LOGO.width; pen.lineCap = pen.lineJoin = "round"; for (const l of logo) pen.stroke(l); pen.fillStyle = GOLD; for (const [x, y, r] of [LOGO.eye, LOGO.nut]) disc(pen, x, y, r); pen.restore();
      bits.draw(pen, dt);
      if (show) say(pen, words(), 0, up + U * 1.5, U * 0.3, won > 0 ? GOLD : INK, ease((t - 0.3) / 0.2), "600"); else if (state === "wait") say(pen, "Pick one", 0, up + U * 1.5, U * 0.28, INK, 0.7, "italic");
      if (row || record.best) say(pen, `${row ? `${row} in a row` : ""}${row && record.best ? "  ·  " : ""}${best ? "your best so far" : record.best ? `best ${record.best}` : ""}`, 0, -tall / 2 + U * 0.3, U * 0.2, best ? GOLD : INK, 0.75);
      for (let i = 0; i < 3; i++) { const [x, y] = button(i), on = hot === i || (state !== "wait" && yours === i); pen.fillStyle = on ? "rgb(220 199 154 / .2)" : "rgb(255 255 255 / .05)"; disc(pen, x, y, U * 0.6); pen.strokeStyle = on ? GOLD : "rgb(255 255 255 / .16)"; pen.lineWidth = 1.5; pen.beginPath(); pen.arc(x, y, U * 0.6, 0, 7); pen.stroke(); const s = U * (hot === i ? 0.96 : 0.86); pen.drawImage(art[i], x - s / 2, y - s / 2, s, s); }
    },
    poke(x, y) { if (state === "count") return; for (let i = 0; i < 3; i++) if (Math.hypot(x - button(i)[0], y - button(i)[1]) < U * 0.66) { if (!mine) { mine = true; row = 0; } play(i); return; } },
  };
}

// ---------------------------------------------------------------- the fractal
const SHADES = (() => { const stops = ["#12172c", "#24406b", "#5f93a8", "#efe6cc", "#e2a94f", "#a8472c", "#3b1a2b", "#12172c"].map(rgb), out = new Uint8Array(1024 * 3); for (let i = 0; i < 1024; i++) { const v = i / 1024 * (stops.length - 1), k = Math.floor(v), u = ease(v - k); for (let c = 0; c < 3; c++) out[i * 3 + c] = stops[k][c] + (stops[k + 1][c] - stops[k][c]) * u; } return out; })();
const SPOTS = [[-0.743643887037151, 0.13182590420533], [-0.7746806106269039, -0.1374168856037867], [0.2869513150, 0.0142837640], [-1.2561120832, 0.3820740014], [-0.1010963638, 0.9562865109], [-1.7499219297, 0.0000000100]];
const INKS = Uint32Array.from({ length: 1024 }, (_, i) => 0xff000000 | SHADES[i * 3 + 2] << 16 | SHADES[i * 3 + 1] << 8 | SHADES[i * 3]), BLACK = 0xff140b0b;
/** Mandelbrot's set, as fine as the screen. Each picture is counted in the background, a little larger than what is seen, while the one before it is shown. When nothing moves, one more with four times the dots makes every line smooth. */
function fractalToy(w, tall) {
  const DEEP = 2e-11, MOST = 3e6, home = () => ({ x: -0.6, y: 0, s: Math.max(WIDE, 2.7 * w / tall) });
  let seen = null, next = null, spare = [], place = 0, view = home(), speed = 0, clock = 0, fade = 0, painted = -1, mine = false, rest = 0, sharp = 1, grain = 1, team = null, number = 0, away = 0, looked = 0;
  /** One processor stays free for the rest, and with a model at work most of them do. */
  const hands = () => clamp(Math.floor((navigator.hardwareConcurrency || 4) / (power.best && power.free ? 1.4 : 4)), 1, power.best && power.free ? 8 : 3);
  function gather() {
    const wanted = hands(); if (team?.length === wanted) return;
    dismiss(); team = Array.from({ length: wanted }, () => { const one = new Worker(new URL("./fractal_worker.js", import.meta.url), { type: "module" }); one.onmessage = ({ data }) => take(one, data); return one; });
  }
  const dismiss = () => { team?.forEach((one) => one.terminate()); team = null; next = null; clearInterval(away); away = 0; };
  const sheet = (cols, high) => { const at = spare.findIndex((p) => p.cols === cols && p.high === high); if (at >= 0) return spare.splice(at, 1)[0]; spare = []; const art = cells(cols, high); return { cols, high, v: new Uint16Array(cols * high), art, dots: new Uint32Array(art.data.buffer) }; };
  /** Begins a picture that is `more` times as wide as what is seen, with `fine` dots for each dot of the screen. */
  function aim(more, fine, still = false) {
    const wide = w * sharp * more * fine, high = tall * sharp * more * fine, fit = Math.min(1, Math.sqrt(MOST / (wide * high))), cols = Math.max(80, Math.round(wide * fit / 16) * 16), lines = Math.max(50, Math.round(cols * tall / w));
    next = Object.assign(sheet(cols, lines), { id: ++number, x: view.x, y: view.y, s: view.s * more, still, row: 0, done: 0, begun: performance.now() });
    gather(); for (const one of team) give(one);
  }
  const give = (one) => { if (!next || next.row >= next.high) return; const from = next.row, to = Math.min(next.high, from + Math.max(4, Math.ceil(next.high / 40))); next.row = to; one.postMessage({ id: next.id, x: next.x, y: next.y, s: next.s, cols: next.cols, high: next.high, from, to }); };
  function take(one, { id, from, out }) {
    if (next && id === next.id) {
      next.v.set(out, from * next.cols); next.done += out.length / next.cols;
      if (next.done >= next.high) { const took = performance.now() - next.begun; if (!next.still) grain = clamp(grain * clamp(Math.sqrt(350 / Math.max(20, took)), 0.75, 1.3), 0.9, 1.3); show(next); next = null; return; }      // a quick computer gets more dots than the screen has. A slow one dives slower, and stays sharp
    }
    give(one);
  }
  function show(one) { if (seen) spare = [seen]; seen = one; painted = -1; }
  function paint(one) { const { v, dots } = one, shift = Math.floor(clock * 22); for (let i = 0; i < v.length; i++) { const n = v[i]; dots[i] = n === INSIDE ? BLACK : INKS[n + shift & 1023]; } }
  const covers = (one) => Math.abs(one.x - view.x) * 2 <= one.s - view.s && Math.abs(one.y - view.y) * 2 <= (one.s - view.s) * tall / w;
  const start = () => { place = (place + 1) % SPOTS.length; view = home(); next = null; first(); fade = 1; };
  /** The very first one is there at once, and coarse. */
  function first() { const cols = 240, high = Math.max(50, Math.round(cols * tall / w)), one = Object.assign(sheet(cols, high), { x: view.x, y: view.y, s: view.s * 1.06, still: false }); one.v.set(rows({ ...one, from: 0, to: high })); show(one); }
  return {
    slow: false, dots: 3.2e6,                                      // it is one picture for the graphics chip, whatever its size
    now: () => ({ deep: WIDE / view.s, covered: Boolean(seen) && Math.abs(seen.x - view.x) * 2 <= seen.s - view.s + view.s / 200 && Math.abs(seen.y - view.y) * 2 <= (seen.s - view.s + view.s / 200) * tall / w, x: view.x, y: view.y, ready: Boolean(seen), mine, inside: seen ? seen.v.filter((n) => n === INSIDE).length / seen.v.length : 0,
      fine: seen ? seen.cols * view.s / seen.s / (w * sharp) : 0, still: Boolean(seen?.still), busy: Boolean(next) }),      // fine: dots of the picture for each dot of the screen
    frame(pen, dt, { mouse }) {
      clock += dt; sharp = clamp(Math.hypot(pen.getTransform().a, pen.getTransform().b), 0.5, 3); if (!seen) first();
      if (!away) away = setInterval(() => { if (performance.now() - looked > 3000) dismiss(); }, 1500); looked = performance.now();      // nobody looks any more: the helpers go home
      const by = view.s / w; let want = 0, tx = SPOTS[place][0], ty = SPOTS[place][1];
      if (mouse?.down || mouse?.right) { mine = true; rest = 0; want = mouse.down ? 0.85 : -1.1; tx = view.x + mouse.x * by; ty = view.y + mouse.y * by; } else if (!mine) want = 0.42; else if ((rest += dt) > 25) { mine = false; start(); return; }
      const behind = seen.s / view.s; if (want > 0 && behind > 1.4) want *= clamp((1.9 - behind) / 0.5, 0.03, 1); if (want < 0 && behind < 1.3) want *= clamp((behind - 1.02) * 3.5, 0, 1);                    // waits for the finer picture
      speed += (want - speed) * Math.min(1, dt * 3); if (Math.abs(speed) < 0.002) speed = 0;
      const was = { ...view }, f = Math.exp(-speed * dt), s = clamp(view.s * f, DEEP, home().s), g = s / view.s;
      if (mine) { view.x = tx + (view.x - tx) * g; view.y = ty + (view.y - ty) * g; } else { const pull = Math.min(1, dt * (0.9 + speed)); view.x = tx + (view.x - tx) * g * (1 - pull * 0.5); view.y = ty + (view.y - ty) * g * (1 - pull * 0.5); }
      view.s = s; if (speed < 0 && !covers(seen)) { view = was; speed = -0.01; }                    // never past the edge of the picture: the wider one is on its way
      if (s <= DEEP * 1.01) { if (!mine) return start(); speed = Math.min(speed, 0); }
      const moves = speed !== 0 || g !== 1, fits = Math.abs(seen.x - view.x) < view.s * 1e-3 && Math.abs(seen.y - view.y) < view.s * 1e-3 && Math.abs(seen.s / view.s - 1.02) < 2e-3;
      if (next && (Math.abs(next.x - view.x) > next.s * 0.3 || next.s < view.s * 0.6 || next.s > view.s * 2.6 || (speed < 0 && next.s < view.s * 1.2) || (next.still && moves))) next = null;
      if (!next) { if (moves) aim(speed < 0 ? 2.2 : 1.06, grain); else if (!seen.still || !fits) aim(1.02, 2, true); }      // standing still: two by two dots for each of the screen, once, and then nothing is counted
      const beat = Math.floor(clock * (seen.v.length > 2e6 ? 10 : 15)); if (beat !== painted) { painted = beat; paint(seen); seen.art.fresh(); }
      const z = seen.s / view.s; pen.fillStyle = "#12172c"; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.save(); pen.translate((seen.x - view.x) / view.s * w, (seen.y - view.y) / view.s * w); pen.scale(z, z); pen.imageSmoothingQuality = "high"; seen.art.lay(pen, w, w * seen.high / seen.cols); pen.restore();
      if (fade > 0) { fade -= dt * 1.2; pen.fillStyle = `rgb(18 23 44 / ${clamp(fade, 0, 1)})`; pen.fillRect(-w / 2, -tall / 2, w, tall); }
      const deep = WIDE / view.s, text = deep < 1000 ? `${deep.toFixed(deep < 10 ? 1 : 0)}×` : deep < 1e6 ? `${Math.round(deep / 1000)} thousand ×` : deep < 1e9 ? `${Math.round(deep / 1e6)} million ×` : `${Math.round(deep / 1e9)} billion ×`;
      pen.font = `${clamp(tall * 0.03, 12, 17)}px ${SERIF}`; pen.textAlign = "right"; pen.textBaseline = "alphabetic"; const wide = pen.measureText(text).width; pen.fillStyle = "rgb(12 14 26 / .5)"; pen.beginPath(); pen.roundRect(w / 2 - wide - 30, tall / 2 - 38, wide + 20, 27, 13); pen.fill(); pen.fillStyle = INK; pen.fillText(text, w / 2 - 20, tall / 2 - 19);
    },
    poke() { mine = true; rest = 0; },
  };
}

export const LITTLE = {
  match: { name: "Forest match", since: "1.16", hint: "Swap two neighbours to get three in a row: drag one, or click both. 30 moves a round.", make: matchToy },
  hands: { name: "Scissors paper rock", since: "1.16", hint: "Pick one of the three. The squirrel notices your habits. How many can you win in a row?", make: handsToy },
  fractal: { name: "Endless fractal", since: "1.16", hint: "Hold to dive in where your mouse is, hold the right button to come back out. Left alone, it finds its own way.", make: fractalToy },
};
