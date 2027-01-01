// Classics: chess against the computer, the logo that hopes for a corner, a laser between mirrors, a pinball machine, and pegs to clear.
import { any, between, COLOURS, disc, sparks, inked, ball, streak, scores, rushing } from "./toybox.js";
import { inCheck, ended, legal, LEVELS, keyOf, nameOf, play, setUp, undo } from "./chess.js";
import { sfx } from "./sound.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI;
const read = (key, usual) => { try { return Number(localStorage.getItem(`toy-${key}`) ?? usual); } catch { return usual; } }, keep = (key, value) => { try { localStorage.setItem(`toy-${key}`, value); } catch { /* it is only a score */ } };
const plate = (pen, x, y, w, h, r) => { pen.beginPath(); pen.roundRect(x, y, w, h, r); };

// ---------------------------------------------------------------- chess
let brain = null, asked = 0; const waits = new Map();
/** Asks the player for a move. It thinks beside the page. */
function ask(game, level, then) {
  if (!brain) { brain = new Worker(new URL("./chess_worker.js", import.meta.url), { type: "module" }); brain.onmessage = ({ data }) => { waits.get(data.id)?.(data.move); waits.delete(data.id); }; }
  const id = ++asked; waits.set(id, then); brain.postMessage({ id, level, game: { ...game, b: [...game.b] } });
}
const FIGURES = { 1: "♟", 2: "♞", 3: "♝", 4: "♜", 5: "♛", 6: "♚" }, NAMES = " PNBRQK";
const ENDS = { stalemate: "Stalemate: a draw", repeated: "The same position three times: a draw", fifty: "Fifty moves without a capture: a draw", material: "Too few pieces left: a draw" };

/** You are white. Until you touch it, it plays against itself. */
function chessToy(w, tall) {
  const roomy = w > tall * 1.35, S = Math.min(tall * 0.94, w * 0.96) / 8, X = roomy ? -S * 5.4 : -S * 4, Y = -S * 4, bits = sparks(), side = X + S * 8.4;
  let g, past, picked = 0, mine = false, thinking = 0, over = "", moving = [], held = null, was = false, rest = 0.6, level = clamp(read("chess-level", 1), 0, 2), asks = null, clock = 0, round = 0;
  const xy = (s) => [X + (s % 10 - 0.5) * S, Y + (Math.floor(s / 10) - 1.5) * S], at = (x, y) => { const c = Math.floor((x - X) / S), r = Math.floor((y - Y) / S); return c >= 0 && c < 8 && r >= 0 && r < 8 ? 21 + r * 10 + c : 0; };
  const begin = () => { g = setUp(); past = []; picked = 0; thinking = 0; over = ""; moving = []; held = asks = null; rest = 0.7; round++; };
  begin();
  const slide = (m, quick) => { moving = [{ from: m.from, to: m.to, t: quick ? 1 : 0 }]; if (m.castle) moving.push(m.castle === 1 ? { from: m.to + 1, to: m.to - 1, t: 0 } : { from: m.to - 2, to: m.to + 1, t: 0 }); };
  function go(m, quick = false) {
    const text = `${NAMES[Math.abs(m.piece)].replace("P", "")}${m.took ? "×" : ""}${nameOf(m.to)}`, [x, y] = xy(m.to);
    past.push({ m, was: play(g, m), text: m.castle ? (m.castle === 1 ? "0-0" : "0-0-0") : text }); g.before.push(keyOf(g));
    slide(m, quick); picked = 0; rest = mine ? 0.25 : 0.7;
    if (m.took) { bits.add(x, y, m.took > 0 ? "#f3ead9" : "#4b423c", 12, S * 4, S * 0.06); sfx.clack(0.6); }
    sfx.tock(m.took ? 0 : 4, 0.4);
    over = ended(g); if (over === "mate") { if (mine && g.side < 0) sfx.party(); else sfx.thud(0.6); rest = 6; } else if (over) rest = 6; else if (inCheck(g)) { sfx.chime(7, 0.3); past.at(-1).text += "+"; }
    if (over === "mate") past.at(-1).text += "#";
  }
  const choices = (s) => legal(g).filter((m) => m.from === s);
  const back = () => { let n = g.side > 0 ? 2 : 1; while (n-- && past.length) { const p = past.pop(); g.before.pop(); undo(g, p.m, p.was); } thinking = 0; round++; over = ""; picked = 0; moving = []; asks = null; };
  function drop(to) {
    const fits = choices(picked).filter((m) => m.to === to); if (!fits.length) return false;
    if (fits.length > 1) asks = { to, fits }; else go(fits[0], Boolean(held)); return true;
  }
  const buttons = roomy ? [["New game", () => { begin(); mine = true; }], [() => LEVELS[level].name, () => { level = (level + 1) % 3; keep("chess-level", level); }], ["Take back", back]].map(([name, run], i) => ({ name, run, x: side, y: Y + S * (4.9 + i * 1.02), w: S * 2.7, h: S * 0.84 })) : [];
  return {
    /** How it stands, for the tests. */
    now: () => ({ moves: past.map((p) => p.text), side: g.side, over, mine }),
    frame(pen, dt, { mouse }) {
      clock += dt; const down = Boolean(mouse?.down);
      if (held && !down) { const to = mouse ? at(mouse.x, mouse.y) : 0; if (to && to !== held.s && !drop(to)) picked = 0; held = null; }      // let go of a piece
      was = down; if (rest > 0) rest -= dt;
      if (over && rest <= 0 && !mine) begin();
      if (!over && !thinking && rest <= 0 && !asks && (!mine || g.side < 0)) { const mark = thinking = ++round, start = clock; ask(g, mine ? level : 1, (m) => { if (mark !== round || !m) return; thinking = 0; if (clock - start < 0.4) rest = 0; go(m); }); }
      for (const m of moving) m.t = Math.min(1, m.t + dt * 5.5);
      const wood = pen.createLinearGradient(0, Y, 0, Y + S * 8); wood.addColorStop(0, "#54402f"); wood.addColorStop(1, "#3b2c20"); pen.fillStyle = wood; plate(pen, X - S * 0.16, Y - S * 0.16, S * 8.32, S * 8.32, S * 0.14); pen.fill();
      for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) { pen.fillStyle = (r + c) % 2 ? "#a97c55" : "#ecd9b8"; pen.fillRect(X + c * S, Y + r * S, S + 0.5, S + 0.5); }
      const mark = (s, colour) => { const [x, y] = xy(s); pen.fillStyle = colour; pen.fillRect(x - S / 2, y - S / 2, S, S); }, last = past.at(-1)?.m;
      if (last) { mark(last.from, "#e6b93c55"); mark(last.to, "#e6b93c77"); }
      if (picked) mark(picked, "#4f9b6b88");
      if (inCheck(g)) mark(g.kings[g.side > 0 ? 0 : 1], "#d8412f88");
      pen.font = `600 ${S * 0.17}px "Segoe UI", sans-serif`; pen.textAlign = "left"; pen.textBaseline = "alphabetic";
      for (let k = 0; k < 8; k++) { pen.fillStyle = k % 2 ? "#a97c55" : "#ecd9b8"; pen.fillText("abcdefgh"[k], X + (k + 0.83) * S, Y + S * 7.94); pen.fillStyle = k % 2 ? "#ecd9b8" : "#a97c55"; pen.fillText(String(8 - k), X + S * 0.05, Y + (k + 0.21) * S); }
      const figure = (v, x, y, size = 1) => {
        pen.font = `${S * 0.84 * size}px "Segoe UI Symbol", "Noto Sans Symbols 2", sans-serif`; pen.textAlign = "center"; pen.textBaseline = "alphabetic"; const sign = `${FIGURES[Math.abs(v)]}\uFE0E`, low = y + S * 0.3 * size;
        pen.fillStyle = "#0003"; pen.beginPath(); pen.ellipse(x + S * 0.03, y + S * 0.33 * size, S * 0.27 * size, S * 0.075 * size, 0, 0, 7); pen.fill();
        const skin = pen.createLinearGradient(0, y - S * 0.4, 0, y + S * 0.4); for (const [k, c] of v > 0 ? [[0, "#fffdf7"], [1, "#dfd0b4"]] : [[0, "#5d524b"], [1, "#221d1a"]]) skin.addColorStop(k, c);
        pen.lineJoin = "round"; pen.lineWidth = S * 0.055 * size; pen.strokeStyle = v > 0 ? "#4a3a2c" : "#120f0d"; pen.strokeText(sign, x, low); pen.fillStyle = skin; pen.fillText(sign, x, low);
      };
      const lifted = held && mouse ? held.s : 0, late = [];
      for (let s = 21; s < 99; s++) {
        const v = g.b[s]; if (!v || v === 7) continue; if (s === lifted) continue;
        const m = moving.find((k) => k.to === s && k.t < 1); if (m) { late.push([v, m]); continue; } figure(v, ...xy(s));
      }
      if (picked) for (const m of choices(picked)) { const [x, y] = xy(m.to); pen.fillStyle = pen.strokeStyle = "#2f6b48aa"; if (m.took) { pen.lineWidth = S * 0.07; pen.beginPath(); pen.arc(x, y, S * 0.43, 0, 7); pen.stroke(); } else disc(pen, x, y, S * 0.13); }
      for (const [v, m] of late) { const [x0, y0] = xy(m.from), [x1, y1] = xy(m.to), u = m.t * m.t * (3 - 2 * m.t); figure(v, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u - Math.sin(u * PI) * S * 0.18, 1 + Math.sin(u * PI) * 0.08); }
      if (lifted) figure(g.b[lifted], mouse.x, mouse.y - S * 0.1, 1.12);
      if (roomy) {
        const said = over === "mate" ? (g.side < 0 ? "Checkmate: white wins" : "Checkmate: black wins") : over ? ENDS[over] : !mine ? "Move a white piece to play" : g.side > 0 ? "Your move" : "It is thinking";
        pen.textAlign = "left"; pen.textBaseline = "middle"; pen.fillStyle = "#c9ab78"; pen.font = `600 ${S * 0.29}px "Segoe UI", sans-serif`; let line = "", y = Y + S * 0.3; for (const word of said.split(" ")) { if (pen.measureText(line + word).width > w / 2 - side - S * 0.1) { pen.fillText(line, side, y); y += S * 0.36; line = ""; } line += `${word} `; } pen.fillText(line, side, y);
        const dead = (sign) => { const all = { 1: 8, 2: 2, 3: 2, 4: 2, 5: 1 }; for (const v of g.b) if (v !== 7 && v * sign > 0 && v * sign < 6) all[v * sign]--; return Object.entries(all).flatMap(([k, n]) => Array(Math.max(0, n)).fill(k * sign)); };
        [-1, 1].forEach((sign, row) => dead(sign).forEach((v, i) => figure(v, side + S * (0.18 + (i % 8) * 0.33), Y + S * (1.35 + row * 0.95 + Math.floor(i / 8) * 0.42), 0.42)));
        pen.textBaseline = "middle"; pen.textAlign = "left"; pen.font = `${S * 0.22}px "Segoe UI", sans-serif`; pen.fillStyle = "#8d8f8a"; const first = Math.max(0, Math.ceil(past.length / 2) - 4); for (let k = first; k < first + 4; k++) if (past[k * 2]) pen.fillText(`${k + 1}. ${past[k * 2].text}   ${past[k * 2 + 1]?.text || ""}`, side, Y + S * (3.2 + (k - first) * 0.36));
        for (const b of buttons) { const on = mouse && mouse.x > b.x && mouse.x < b.x + b.w && mouse.y > b.y && mouse.y < b.y + b.h; pen.fillStyle = on ? "#8885" : "#8883"; plate(pen, b.x, b.y, b.w, b.h, S * 0.18); pen.fill(); pen.fillStyle = "#a9a59b"; pen.textAlign = "center"; pen.font = `600 ${S * 0.27}px "Segoe UI", sans-serif`; pen.fillText(typeof b.name === "string" ? b.name : b.name(), b.x + b.w / 2, b.y + b.h / 2); }
      }
      if (asks) { pen.fillStyle = "#0009"; pen.fillRect(X, Y, S * 8, S * 8); pen.fillStyle = "#f1e4cb"; plate(pen, X + S * 1.8, Y + S * 3.3, S * 4.4, S * 1.4, S * 0.2); pen.fill(); [5, 4, 3, 2].forEach((v, i) => figure(v, X + S * (2.45 + i * 1.03), Y + S * 4)); }
      bits.draw(pen, dt);
      if (over && clock % 1.2 < dt && over === "mate" && g.side < 0) bits.add(X + between(1, 7) * S, Y + between(1, 5) * S, any(COLOURS), 16, S * 5, S * 0.07);
    },
    poke(x, y) {
      const b = buttons.find((k) => x > k.x && x < k.x + k.w && y > k.y && y < k.y + k.h); if (b) { sfx.tick(3, 0.3); return b.run(); }
      if (asks) { const i = Math.floor((x - X - S * 1.93) / (S * 1.03)), m = asks.fits.find((f) => f.up === [5, 4, 3, 2][i]); if (m && Math.abs(y - Y - S * 4) < S * 0.7) { asks = null; go(m); } return; }
      const s = at(x, y); if (!s) return;
      if (!mine || over) { const again = over || past.length; if (again) begin(); mine = true; rest = 0; thinking = 0; if (again && !(g.b[s] > 0 && g.b[s] < 7)) return; }
      if (g.side < 0) return;
      if (picked && picked !== s && drop(s)) return;
      if (g.b[s] > 0 && g.b[s] < 7) { picked = s; held = { s }; sfx.tick(2, 0.2); } else picked = 0;
    },
  };
}

// ---------------------------------------------------------------- the logo that hopes for a corner
/** Three letters and a flat disc, drawn here, that cross the screen and change colour at each side. */
function logoToy(w, tall) {
  const H = Math.min(tall * 0.17, w * 0.1), W = H * 2.05, bits = sparks(), make = (x = between(-w / 2 + W, w / 2 - W), y = between(-tall / 2 + H, tall / 2 - H)) => ({ x: clamp(x, -w / 2 + W / 2, w / 2 - W / 2), y: clamp(y, -tall / 2 + H / 2, tall / 2 - H / 2), vx: tall * 0.27 * any([-1, 1]), vy: tall * 0.27 * any([-1, 1]) * between(0.9, 1.1), colour: any(COLOURS), glow: 0 });
  let all = [make()], corners = 0, sides = 0, flash = 0, party = null;
  const wide = w / 2 - W / 2, high = tall / 2 - H / 2;
  /** How far the next corner is, in seconds, if there is one within two minutes. */
  const ahead = (b) => { let { x, y, vx, vy } = b; for (let t = 0; t < 120;) { const tx = ((vx > 0 ? wide : -wide) - x) / vx, ty = ((vy > 0 ? high : -high) - y) / vy, d = Math.min(tx, ty); if (Math.abs(tx - ty) * Math.abs(vx) < H * 0.07) return t + d; x += vx * d; y += vy * d; t += d; if (tx < ty) vx = -vx; else vy = -vy; } return 0; };
  function letters(pen, b) {
    pen.save(); pen.translate(b.x, b.y); pen.fillStyle = b.colour; if (b.glow > 0.02) { pen.shadowColor = b.colour; pen.shadowBlur = H * 0.5 * b.glow; }
    pen.save(); pen.transform(1, 0, -0.2, 1, 0, 0); pen.lineWidth = H * 0.15; pen.strokeStyle = b.colour; pen.lineJoin = "round"; const top = -H * 0.42, low = H * 0.12, r = (low - top) / 2;
    for (const x of [-W * 0.42, W * 0.16]) { pen.beginPath(); pen.moveTo(x, top); pen.lineTo(x + H * 0.2, top); pen.arc(x + H * 0.2, top + r, r, -PI / 2, PI / 2); pen.lineTo(x, low); pen.closePath(); pen.stroke(); }
    pen.beginPath(); pen.moveTo(-W * 0.12, top); pen.lineTo(W * 0.005, low); pen.lineTo(W * 0.1, top); pen.stroke(); pen.restore();
    pen.beginPath(); pen.ellipse(0, H * 0.36, W * 0.46, H * 0.12, 0, 0, 7); pen.ellipse(0, H * 0.36, W * 0.1, H * 0.03, 0, 7, 0, true); pen.fill(); pen.restore();
  }
  return {
    frame(pen, dt, { mouse }) {
      const quick = rushing(mouse) ? 4 : 1; flash *= Math.exp(-dt * 2.2);
      pen.fillStyle = "#0d0e11"; pen.fillRect(-w / 2, -tall / 2, w, tall); if (flash > 0.01) { pen.globalAlpha = flash * 0.5; pen.fillStyle = party; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.globalAlpha = 1; }
      for (const b of all) {
        b.x += b.vx * dt * quick; b.y += b.vy * dt * quick; b.glow *= Math.exp(-dt * 3);
        const atX = Math.abs(b.x) >= wide && b.x * b.vx > 0, atY = Math.abs(b.y) >= high && b.y * b.vy > 0; if (!atX && !atY) continue;
        const near = H * 0.07, corner = (atX && Math.abs(b.y) > high - near) || (atY && Math.abs(b.x) > wide - near);
        if (atX || corner) b.vx = -Math.sign(b.x) * Math.abs(b.vx); if (atY || corner) b.vy = -Math.sign(b.y) * Math.abs(b.vy);
        b.x = clamp(b.x, -wide, wide); b.y = clamp(b.y, -high, high); b.colour = any(COLOURS.filter((c) => c !== b.colour)); b.glow = 0.6; sides++;
        if (corner) { corners++; flash = b.glow = 1; party = b.colour; sfx.party(); for (const c of COLOURS) bits.add(Math.sign(b.x) * w / 2, Math.sign(b.y) * tall / 2, c, 16, tall * 1.3, tall * 0.009); } else sfx.tock(sides % 7, 0.16);
      }
      for (const b of all) letters(pen, b);
      bits.draw(pen, dt);
      const next = all.length === 1 ? ahead(all[0]) : 0; pen.fillStyle = "#8d9096"; pen.textAlign = "center"; pen.textBaseline = "alphabetic"; pen.font = `${Math.max(11, tall * 0.026)}px "Segoe UI", sans-serif`;
      pen.globalAlpha = 0.75; pen.fillText(`${corners} ${corners === 1 ? "corner" : "corners"} · ${sides} sides${next && next < 20 ? ` · a corner in ${Math.ceil(next / quick)} s!` : ""}`, 0, tall / 2 - tall * 0.03); pen.globalAlpha = 1;
    },
    poke(x, y) { const b = all.find((k) => Math.abs(k.x - x) < W / 2 && Math.abs(k.y - y) < H / 2); if (b) { b.vy *= any([0.86, 1.16]); b.vy = clamp(Math.abs(b.vy), tall * 0.16, tall * 0.4) * Math.sign(b.vy); b.colour = any(COLOURS); b.glow = 1; sfx.boing(2); } else { if (all.length > 11) all = []; all.push(make(x, y)); sfx.pop(); } },
  };
}

// ---------------------------------------------------------------- a laser between mirrors
/** The beam goes where the mouse is. Only mirrors turn it, four at most: walls and pillars swallow it, so a small move of the hand stays a small move of the light. A crystal fills while the beam rests on it, and stays lit for some seconds. All lit together open the next room. */
function laserToy(w, tall) {
  const L = -w / 2 + 8, R = w / 2 - 8, T = -tall / 2 + 8, B = tall / 2 - 8, u = tall / 100, bits = sparks(), gun = { x: L + u * 6, y: 0 };
  let mirrors, drums, gems, colour = COLOURS[0], aim = 0, room = 0, won = 0, age = 0, touched = -9, path = [], fresh = 1;
  const free = (x, y, far) => [gun, ...mirrors, ...drums, ...gems].every((o) => Math.hypot(o.x - x, o.y - y) > far + (o.r || o.half * 0.6 || u * 6)), spot = (far) => { for (let k = 0; k < 90; k++) { const x = between(L + u * 20, R - u * 9), y = between(T + u * 9, B - u * 9); if (free(x, y, far - k * u * 0.08)) return { x, y }; } return { x: between(0, R - u * 9), y: between(T + u * 9, B - u * 9) }; };
  const seen = () => { const found = new Set(), was = aim; for (let k = -230; k <= 230; k++) { aim = k / 230 * 1.5; trace(); for (const g of gems) if (g.on) found.add(g); } aim = was; return found.size === gems.length; };      // every crystal can be reached as the room is
  const build = () => { for (let k = 0; k < 40; k++) { lay(); if (seen()) break; } };
  const lay = () => { mirrors = []; drums = []; gems = []; const more = clamp(w / tall, 0.8, 2.2); fresh = 0; won = 0; colour = COLOURS[(room * 2 + 3) % COLOURS.length]; for (let k = 0; k < Math.round(2.2 * more); k++) mirrors.push({ ...spot(u * 15), turn: between(0, PI), half: u * between(8, 13), spin: 0, hot: 0 }); for (let k = 0; k < Math.round(1.4 * more); k++) drums.push({ ...spot(u * 13), r: u * between(4, 7), hot: 0 }); for (let k = 0; k < Math.min(8, 3 + room); k++) gems.push({ ...spot(u * 9), r: u * 3, lit: 0, full: 0, note: k }); };
  /** Where the beam goes: the places where it turns, and what it meets. */
  function trace() {
    let x = gun.x, y = gun.y, dx = Math.cos(aim), dy = Math.sin(aim), skip = null; const points = [x, y];
    for (const g of gems) g.on = false;
    for (let k = 0; k < 5; k++) {
      let best = Infinity, nx = 0, ny = 0, thing = null;
      const wall = (t, a, b, name) => { if (t > 1e-6 && t < best) { best = t; nx = a; ny = b; thing = name; } };
      if (dx > 0) wall((R - x) / dx, -1, 0, "r"); if (dx < 0) wall((L - x) / dx, 1, 0, "l"); if (dy > 0) wall((B - y) / dy, 0, -1, "b"); if (dy < 0) wall((T - y) / dy, 0, 1, "t");
      for (const m of mirrors) { if (m === skip) continue; const ex = Math.cos(m.turn), ey = Math.sin(m.turn), cross = dx * ey - dy * ex; if (Math.abs(cross) < 1e-7) continue; const qx = m.x - x, qy = m.y - y, t = (qx * ey - qy * ex) / cross, s = (qx * dy - qy * dx) / cross; if (t > 1e-6 && t < best && Math.abs(s) <= m.half) { best = t; nx = -ey; ny = ex; thing = m; } }
      for (const d of drums) { if (d === skip) continue; const qx = d.x - x, qy = d.y - y, along = qx * dx + qy * dy, off = qx * qx + qy * qy - along * along; if (along < 0 || off > d.r * d.r) continue; const t = along - Math.sqrt(d.r * d.r - off); if (t > 1e-6 && t < best) { best = t; nx = (x + dx * t - d.x) / d.r; ny = (y + dy * t - d.y) / d.r; thing = d; } }
      if (!thing || !Number.isFinite(best)) break;
      for (const g of gems) { const qx = g.x - x, qy = g.y - y, along = clamp(qx * dx + qy * dy, 0, best); if (Math.hypot(qx - along * dx, qy - along * dy) < g.r * 1.15) g.on = true; }
      x += dx * best; y += dy * best; points.push(x, y); if (typeof thing === "object") thing.hot = 1; if (!mirrors.includes(thing)) break;
      const into = dx * nx + dy * ny; dx -= 2 * into * nx; dy -= 2 * into * ny; skip = typeof thing === "object" ? thing : null;
    }
    return points;
  }
  build();
  return {
    frame(pen, dt, { mouse }) {
      age += dt; fresh = Math.min(1, fresh + dt * 1.6); if (mouse) touched = age;
      const want = mouse ? Math.atan2(mouse.y - gun.y, mouse.x - gun.x) : Math.sin(age * 0.23) * 1.15, slow = mouse?.down ? 1.2 : 9, left = Math.atan2(Math.sin(want - aim), Math.cos(want - aim)); aim += left * Math.min(1, dt * (age - touched < 1.5 ? slow : 2));
      for (const m of mirrors) { m.turn += m.spin * dt; m.hot *= Math.exp(-dt * 7); } for (const d of drums) d.hot *= Math.exp(-dt * 7);
      const old = path.length; path = trace(); if (old && path.length !== old) sfx.tick(path.length / 2 % 12, 0.07);
      for (const g of gems) { g.full = clamp(g.full + (g.on ? dt / 0.35 : -dt * 1.5), 0, 1); if (g.full >= 1 && g.lit <= 0) { sfx.chime(g.note * 2, 0.28); bits.add(g.x, g.y, colour, 9, tall * 0.5, u * 0.5); } g.lit = g.full >= 1 ? 1 : Math.max(0, g.lit - dt / (6 + gems.length * 1.5)); }
      if (!won && fresh >= 1 && gems.every((g) => g.lit > 0)) { won = 0.01; room++; sfx.party(); for (const g of gems) bits.add(g.x, g.y, any(COLOURS), 24, tall * 0.9, u * 0.6); }
      if (won) { won += dt; if (won > 1.5) build(); }
      pen.fillStyle = "#0e1016"; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.strokeStyle = "#59606e"; pen.lineWidth = 3; pen.strokeRect(L, T, R - L, B - T);
      pen.save(); pen.globalCompositeOperation = "lighter"; pen.lineJoin = "round"; pen.lineCap = "round"; pen.strokeStyle = colour; const n = path.length / 2 - 1;
      for (const [wide, light] of [[u * 2.4, 0.1], [u * 0.8, 0.8]]) for (let part = 0; part < 4; part++) { const from = Math.floor(n * part / 4), to = Math.floor(n * (part + 1) / 4); if (to <= from) continue; pen.globalAlpha = light * (1 - part * 0.22); pen.lineWidth = wide; pen.beginPath(); for (let k = from; k <= to; k++) pen.lineTo(path[k * 2], path[k * 2 + 1]); pen.stroke(); }
      pen.strokeStyle = "#fff"; pen.lineWidth = u * 0.35; pen.globalAlpha = 0.85; pen.beginPath(); for (let k = 0; k <= n; k++) pen.lineTo(path[k * 2], path[k * 2 + 1]); pen.stroke();
      pen.lineWidth = u * 0.8; pen.globalAlpha = 0.55; pen.setLineDash([u * 3, u * 22]); pen.lineDashOffset = -age * u * 90; pen.stroke(); pen.setLineDash([]);
      pen.fillStyle = colour; for (let k = 1; k <= n; k++) { pen.globalAlpha = 0.5 * (1 - k / (n + 4)); disc(pen, path[k * 2], path[k * 2 + 1], u * (1.7 + 0.4 * Math.sin(age * 30 + k))); } pen.restore();
      const size = 1 - (1 - fresh) ** 3;
      for (const m of mirrors) { const x = Math.cos(m.turn) * m.half * size, y = Math.sin(m.turn) * m.half * size; pen.lineCap = "round"; pen.strokeStyle = "#5b6577"; pen.lineWidth = u * 1.9; pen.beginPath(); pen.moveTo(m.x - x, m.y - y); pen.lineTo(m.x + x, m.y + y); pen.stroke(); pen.strokeStyle = m.hot > 0.3 ? "#ffffff" : "#c9d6e6"; pen.lineWidth = u * 0.8; pen.stroke(); pen.fillStyle = "#e9eef5"; disc(pen, m.x, m.y, u * (m.spin ? 1.5 : 0.9)); }
      for (const d of drums) { ball(pen, d.x, d.y, d.r * size, "#8996aa"); if (d.hot > 0.05) { pen.globalAlpha = d.hot * 0.4; pen.fillStyle = colour; disc(pen, d.x, d.y, d.r * size); pen.globalAlpha = 1; } }
      for (const g of gems) { const r = g.r * size * (1 + 0.1 * Math.sin(age * 5 + g.note) * g.lit); if (g.lit > 0) { pen.fillStyle = colour; pen.globalAlpha = 0.22 * g.lit; disc(pen, g.x, g.y, r * 2.1); pen.globalAlpha = 0.9; pen.strokeStyle = colour; pen.lineWidth = u * 0.6; pen.beginPath(); pen.arc(g.x, g.y, r * 1.7, -PI / 2, -PI / 2 + g.lit * 6.283); pen.stroke(); } if (!g.lit && g.full > 0) { pen.globalAlpha = 0.9; pen.strokeStyle = "#fff"; pen.lineWidth = u * 0.5; pen.beginPath(); pen.arc(g.x, g.y, r * 1.7, -PI / 2, -PI / 2 + g.full * 6.283); pen.stroke(); } pen.globalAlpha = 1; pen.beginPath(); for (let k = 0; k < 6; k++) pen.lineTo(g.x + Math.cos(k * PI / 3 + PI / 6) * r, g.y + Math.sin(k * PI / 3 + PI / 6) * r); pen.closePath(); pen.fillStyle = g.lit > 0 ? "#fff" : "#39404e"; pen.fill(); pen.strokeStyle = g.lit > 0 ? colour : "#8a94a6"; pen.lineWidth = u * 0.6; pen.stroke(); }
      pen.save(); pen.translate(gun.x, gun.y); pen.fillStyle = "#59606e"; disc(pen, 0, 0, u * 4.2); pen.rotate(aim); pen.fillStyle = "#c9ced8"; plate(pen, -u * 1.5, -u * 1.7, u * 7, u * 3.4, u * 0.8); pen.fill(); pen.fillStyle = colour; disc(pen, 0, 0, u * 1.8); pen.restore();
      bits.draw(pen, dt); pen.fillStyle = "#8d9096"; pen.textAlign = "right"; pen.textBaseline = "top"; pen.font = `${Math.max(11, tall * 0.027)}px "Segoe UI", sans-serif`; pen.fillText(`Room ${room + 1} · ${gems.filter((g) => g.lit > 0).length} of ${gems.length}`, R - u * 2, T + u * 2);
    },
    poke(x, y) {
      const m = mirrors.find((k) => Math.hypot(k.x - x, k.y - y) < k.half); if (m) { m.turn += PI / 8; sfx.clack(0.4); return; }
      if (drums.some((d) => Math.hypot(d.x - x, d.y - y) < d.r + u * 3) || gems.some((g) => Math.hypot(g.x - x, g.y - y) < u * 5) || Math.hypot(gun.x - x, gun.y - y) < u * 12) return;
      if (mirrors.length > 11) mirrors.shift(); mirrors.push({ x, y, turn: Math.atan2(y - gun.y, x - gun.x) + PI / 4, half: u * 9, spin: 0, hot: 1 }); sfx.pop();
    },
  };
}

// ---------------------------------------------------------------- pinball
// The machine is one from about 1960: a wooden cabinet, printed wood under the ball, plastic caps, and drums that count.
const PAPER = "#efe2c1", BLACK = "#25232a", BRICK = "#b83e2b", OCHRE = "#d99a2b", PETROL = "#2d6f70", ROCK = 'Rockwell, Cambria, "Times New Roman", serif';
const canvasOf = (w, h, sharp, paint) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(w * sharp)); c.height = Math.max(1, Math.ceil(h * sharp)); const q = c.getContext("2d"); q.scale(sharp, sharp); paint(q); return c; };
/** Boards of wood, with the grain along x or along y. */
function boards(q, x, y, w, h, light, dark, along = true) { q.save(); q.beginPath(); q.rect(x, y, w, h); q.clip(); q.fillStyle = light; q.fillRect(x, y, w, h); q.strokeStyle = dark; const n = Math.max(6, (along ? h : w) / 2.6); for (let k = 0; k < n; k++) { q.globalAlpha = between(0.05, 0.24); q.lineWidth = between(0.4, 1.5); const a = (k + Math.random()) / n * (along ? h : w), b = between(-3, 3), c = between(-3, 3); q.beginPath(); if (along) { q.moveTo(x, y + a); q.bezierCurveTo(x + w * 0.3, y + a + b, x + w * 0.7, y + a + c, x + w, y + a); } else { q.moveTo(x + a, y); q.bezierCurveTo(x + a + b, y + h * 0.3, x + a + c, y + h * 0.7, x + a, y + h); } q.stroke(); } q.restore(); }
/** Drums with digits that roll to the number. at: where each drum stands now. */
function drums(pen, at, value, x, y, wide, high, dt) {
  const n = at.length, W = wide / n; pen.save(); pen.fillStyle = "#17151a"; plate(pen, x - W * 0.12, y - high * 0.1, wide + W * 0.24, high * 1.2, W * 0.1); pen.fill(); pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `700 ${high * 0.72}px ${ROCK}`;
  for (let k = 0; k < n; k++) { const want = Math.floor(value / 10 ** (n - 1 - k)) % 10; let way = ((want - at[k]) % 10 + 10) % 10; if (way > 9.9) way = 0; at[k] = (at[k] + Math.min(way, dt * (9 + way * 3))) % 10; const left = x + k * W, base = Math.floor(at[k]), part = at[k] - base; pen.save(); pen.beginPath(); pen.rect(left + W * 0.04, y, W * 0.92, high); pen.clip(); pen.fillStyle = "#f4ecd8"; pen.fillRect(left, y, W, high); pen.fillStyle = "#1f1c22"; for (const d of [0, 1]) pen.fillText(String((base + d) % 10), left + W / 2, y + high * (0.53 + (d - part))); pen.fillStyle = "#17151a"; for (const [a, b, o] of [[0, 0.12, 0.45], [0.12, 0.12, 0.2], [0.24, 0.1, 0.07], [0.66, 0.1, 0.07], [0.76, 0.12, 0.2], [0.88, 0.12, 0.5]]) { pen.globalAlpha = o; pen.fillRect(left, y + high * a, W, high * b); } pen.restore(); }
  pen.restore();
}

/** A table of 120 by 128 units, nearly square, so that it is big on a low screen too. M is its middle. Holding pulls the plunger while the ball waits; after that, the button moves both flippers. */
function pinballToy(w, tall) {
  const U = Math.min(tall * 0.985 / 128, w * 0.98 / 120), roomy = w > U * 222, OX = (roomy ? -108.3 : -60) * U, OY = -64 * U, r = 2.3, M = 56.25, bits = sparks(), G = 135;
  const walls = [], wall = (list, bounce = 0.45, more = {}) => { for (let i = 0; i + 3 < list.length; i += 2) walls.push({ a: list[i], b: list[i + 1], c: list[i + 2], d: list[i + 3], wide: 0.8, bounce, ...more }); };
  const arc = []; for (let k = 0; k <= 22; k++) arc.push(60 - Math.cos(k / 22 * PI) * 56, 38.5 - Math.sin(k / 22 * PI) * 36); wall(arc, 0.35);
  wall([4, 38.5, 4, 128]); wall([116, 38.5, 116, 128], 0.2); wall([108.5, 45, 108.5, 128], 0.35); wall([116, 124, 108.5, 124], 0.12); wall([116, 38, 108.5, 45], 0.4, { gate: true });
  const turned = (list) => list.map((v, i) => (i % 2 ? v : M * 2 - v)); for (const side of [(l) => l, turned]) { wall(side([12, 86, 12, 95, 35.55, 104.5]), 0.3); wall(side([21, 79, 21, 88, 38, 95.5]), 0.35); wall(side([21, 79, 38, 95.5]), 0.5, { sling: true, hot: 0 }); }
  wall([4, 74, 7, 78, 4, 82], 0.55); wall([108.5, 74, 105.5, 78, 108.5, 82], 0.55);      // they send the ball to the middle
  for (const x of [39.75, 50.75, 61.75, 72.75]) wall([x, 14.5, x, 21], 0.4);
  const bumpers = [[36, 38, BRICK], [76.5, 38, PETROL], [M, 50, OCHRE]].map(([x, y, colour]) => ({ x, y, r: 7.2, colour, hot: 0 })), lanes = [M - 11, M, M + 11].map((x) => ({ x, y: 18, on: false })), drops = [6, 106.5].flatMap((x, side) => [50.5, 60, 69.5].map((y) => ({ x, y, side, down: 0 })));
  const flips = [{ x: 36.05, y: 105.5, way: 1 }, { x: 76.45, y: 105.5, way: -1 }].map((f) => ({ ...f, turn: 0.5, speed: 0, on: false })), LONG = 17;
  let balls = [], left = 3, score = 0, times = 1, pull = 0, saver = 0, over = 0, mine = false, clock = 0, shake = 0, notes = [], robot = [0, 0], flash = 0; const wheels = [0, 0, 0, 0, 0, 0], best = scores("pinball");
  const waiting = () => balls.find((b) => !b.out && b.x > 109 && b.y > 116 && Math.abs(b.vy) < 12), serve = () => balls.push({ x: 112.25, y: 120, vx: 0, vy: 0, out: false, trail: [], still: 0 });
  const begin = () => { balls = []; left = 3; score = 0; times = 1; over = 0; pull = 0; for (const l of lanes) l.on = false; for (const d of drops) d.down = 0; serve(); };
  begin();
  const X = (x) => OX + x * U, Y = (y) => OY + y * U, sharp = Math.min(2, Math.max(1, 1200 / tall));
  // everything that does not move: the cabinet, the printed wood, and the glass at the back with the drums
  const board = canvasOf(w, tall, sharp, (q) => {
    q.translate(w / 2, tall / 2); q.lineJoin = "round"; const text = (t, x, y, size, colour, weight = 700) => { q.font = `${weight} ${size * U}px ${ROCK}`; q.fillStyle = colour; q.fillText(t, X(x), Y(y)); }; q.textAlign = "center"; q.textBaseline = "middle";
    q.fillStyle = "#0004"; plate(q, X(-1), Y(1), U * 122.5, U * 128, U * 5); q.fill(); q.save(); plate(q, X(-1.5), Y(-0.9), U * 122.5, U * 129.8, U * 4); q.clip(); boards(q, X(-2), Y(-2), U * 124, U * 133, "#7d5234", "#2a1509", false); q.restore(); q.strokeStyle = "#2a1509"; q.lineWidth = U * 0.5; plate(q, X(-1.5), Y(-0.9), U * 122.5, U * 129.8, U * 4); q.stroke();
    const field = () => { q.beginPath(); q.moveTo(X(4), Y(129)); q.lineTo(X(4), Y(38.5)); q.ellipse(X(60), Y(38.5), U * 56, U * 36, 0, PI, 0); q.lineTo(X(116), Y(129)); q.closePath(); };
    field(); q.save(); q.clip(); boards(q, X(3), Y(0), U * 114, U * 130, PAPER, "#b48a4e", false);
    // rays of the sun behind the bumpers, hills below, all in flat inks
    q.fillStyle = "#e8c67c"; for (let k = 0; k < 18; k++) { const a = k * PI / 9; q.beginPath(); q.moveTo(X(M), Y(42)); q.lineTo(X(M) + Math.cos(a) * U * 110, Y(42) + Math.sin(a) * U * 110); q.lineTo(X(M) + Math.cos(a + PI / 18) * U * 110, Y(42) + Math.sin(a + PI / 18) * U * 110); q.fill(); }
    const hill = (colour, list) => { q.fillStyle = colour; q.strokeStyle = BLACK; q.lineWidth = U * 0.45; q.beginPath(); q.moveTo(X(2), Y(133)); q.lineTo(X(2), Y(list[0])); q.bezierCurveTo(X(list[1]), Y(list[2]), X(list[3]), Y(list[4]), X(111), Y(list[5])); q.lineTo(X(111), Y(133)); q.fill(); q.stroke(); }; hill("#7fa69a", [68, 36, 50, 72, 74, 58]); hill(PETROL, [82, 31, 70, 74, 88, 74]); hill("#1f5054", [100, 36, 86, 72, 102, 92]);
    // the red ring behind the bumpers, and our squirrel's tail in the middle of the table
    q.lineWidth = U * 1.6; q.strokeStyle = BRICK; q.beginPath(); q.arc(X(M), Y(42), U * 25.5, 0, 7); q.stroke(); q.lineWidth = U * 0.4; q.strokeStyle = BLACK; for (const R of [24.4, 26.6]) { q.beginPath(); q.arc(X(M), Y(42), U * R, 0, 7); q.stroke(); }
    q.fillStyle = OCHRE; disc(q, X(M), Y(84), U * 15); q.strokeStyle = BLACK; q.lineWidth = U * 0.5; q.beginPath(); q.arc(X(M), Y(84), U * 15, 0, 7); q.stroke(); q.lineCap = "round"; const tail = () => { q.beginPath(); for (let k = 0; k <= 70; k++) { const v = k / 70, a = PI * 0.5 + (1 - v) * 9.6, R = 0.9 + v * 5.6; q.lineTo(X(M + Math.cos(a) * R), Y(85.8 + Math.sin(a) * R)); } q.stroke(); }; q.strokeStyle = BLACK; q.lineWidth = U * 2.2; tail(); q.strokeStyle = PAPER; q.lineWidth = U * 1.4; tail();
    // an oak leaf in each corner that no ball needs
    const leaf = (x, y, size, turn, colour) => { q.save(); q.translate(X(x), Y(y)); q.rotate(turn); q.scale(size * U, size * U); q.beginPath(); q.moveTo(0, 1); for (const s of [1, -1]) { const p = s > 0 ? [[0.16, 0.8, 0.5, 0.75, 0.4, 0.45], [0.75, 0.5, 0.75, 0.1, 0.42, 0.08], [0.7, 0, 0.62, -0.42, 0.3, -0.36], [0.42, -0.7, 0.2, -0.95, 0, -1]] : [[-0.2, -0.95, -0.42, -0.7, -0.3, -0.36], [-0.62, -0.42, -0.7, 0, -0.42, 0.08], [-0.75, 0.1, -0.75, 0.5, -0.4, 0.45], [-0.5, 0.75, -0.16, 0.8, 0, 1]]; for (const c of p) q.bezierCurveTo(...c); } q.fillStyle = colour; q.fill(); q.strokeStyle = BLACK; q.lineWidth = 0.06; q.stroke(); q.beginPath(); q.moveTo(0, 1.25); q.lineTo(0, -0.7); q.stroke(); q.restore(); }; leaf(17, 33, 6.5, -0.5, BRICK); leaf(M * 2 - 17, 33, 6.5, 0.5, BRICK); leaf(24, 63, 5, 0.3, OCHRE); leaf(M * 2 - 24, 63, 5, -0.3, OCHRE);
    text("SPELL  NUT", M, 9.6, 2.6, BLACK); q.fillStyle = PAPER; plate(q, X(M - 17.75), Y(61.2), U * 35.5, U * 4.2, U); q.fill(); q.strokeStyle = BLACK; q.lineWidth = U * 0.35; q.stroke(); text("ALL SIX: TWO MORE BALLS", M, 63.4, 2.3, BLACK); q.restore();
    // the shooter lane, and the apron with its cards
    q.save(); field(); q.clip(); q.fillStyle = "#0000002e"; q.fillRect(X(108.5), Y(44), U * 8, U * 86); q.fillStyle = BLACK; q.beginPath(); q.moveTo(X(4), Y(109)); q.lineTo(X(35), Y(122)); q.lineTo(X(77.5), Y(122)); q.lineTo(X(108.5), Y(109)); q.lineTo(X(108.5), Y(130)); q.lineTo(X(4), Y(130)); q.fill(); for (const [x, a] of [[16.5, 0.48], [96, -0.48]]) { q.save(); q.translate(X(x), Y(121.8)); q.rotate(a * 0.35); q.fillStyle = PAPER; q.fillRect(-U * 7, -U * 2.7, U * 14, U * 5.4); q.font = `700 ${U * 2}px ${ROCK}`; q.fillStyle = BLACK; q.fillText(x < 40 ? "3 BALLS" : "CLICK: FLIP", 0, 0); q.restore(); } q.restore();
    if (roomy) {      // the glass at the back
      const x = X(138), y = Y(12), W = U * 80, H = U * 104; q.fillStyle = "#0004"; plate(q, x + U, y + U * 2, W, H, U * 3); q.fill(); q.save(); plate(q, x, y, W, H, U * 3); q.clip(); boards(q, x, y, W, H, "#7d5234", "#2a1509", false); q.restore(); q.save(); plate(q, x + U * 4, y + U * 4, W - U * 8, H - U * 8, U * 1.5); q.clip(); q.fillStyle = PETROL; q.fillRect(x, y, W, H); q.fillStyle = "#3b8483"; for (let k = 0; k < 9; k++) { const a = PI + k * PI / 8.5; q.beginPath(); q.moveTo(X(178), Y(72)); q.lineTo(X(178) + Math.cos(a) * U * 90, Y(72) + Math.sin(a) * U * 90); q.lineTo(X(178) + Math.cos(a + 0.18) * U * 90, Y(72) + Math.sin(a + 0.18) * U * 90); q.fill(); } q.fillStyle = "#17383c"; q.fillRect(x, Y(68), W, H); q.restore(); q.strokeStyle = BLACK; q.lineWidth = U * 0.5; plate(q, x + U * 4, y + U * 4, W - U * 8, H - U * 8, U * 1.5); q.stroke();
      q.font = `700 ${U * 11.5}px ${ROCK}`; q.lineWidth = U * 2.4; q.strokeStyle = BLACK; q.strokeText("Acorns", X(178) + U * 0.4, Y(31) + U * 0.6); q.fillStyle = "#ffd97a"; q.fillText("Acorns", X(178), Y(31)); leaf(151, 38, 5, -0.7, BRICK); leaf(205, 38, 5, 0.7, BRICK);
    }
  });
  const rails = canvasOf(w, tall, sharp, (q) => { q.translate(w / 2, tall / 2); q.lineCap = q.lineJoin = "round"; const lines = (colour, wide, dx = 0, dy = 0) => { q.strokeStyle = colour; q.lineWidth = U * wide; q.beginPath(); for (const a of walls) if (!a.gate && !a.sling && !(a.a === 21 || a.a === M * 2 - 21)) { q.moveTo(X(a.a + dx), Y(a.b + dy)); q.lineTo(X(a.c + dx), Y(a.d + dy)); } q.stroke(); }; lines("#00000047", 1.9, 0.7, 1.4); lines("#5a5558", 1.75); lines("#c8c5c4", 1.15); lines("#ffffff", 0.4, -0.15, -0.25); q.strokeStyle = "#8b888c"; q.lineWidth = U * 0.45; q.beginPath(); q.moveTo(X(116), Y(38)); q.lineTo(X(108.5), Y(45)); q.stroke(); });
  const win = (n, x, y, text = "") => { score += n * times; notes.push({ x, y, t: 0, text: text || `${n * times}` }); if (notes.length > 14) notes.shift(); };
  const bounce = (b, nx, ny, how, vx = 0, vy = 0) => { const into = (b.vx - vx) * nx + (b.vy - vy) * ny; if (into >= 0) return 0; b.vx -= (1 + how) * into * nx; b.vy -= (1 + how) * into * ny; return -into; };
  function touch(b, a) {                                          // a wall, thick and round at its ends
    const ex = a.c - a.a, ey = a.d - a.b, t = clamp(((b.x - a.a) * ex + (b.y - a.b) * ey) / (ex * ex + ey * ey), 0, 1), dx = b.x - a.a - ex * t, dy = b.y - a.b - ey * t, far = Math.hypot(dx, dy), need = r + a.wide; if (far >= need || !far) return;
    b.x += dx / far * (need - far); b.y += dy / far * (need - far); const hard = bounce(b, dx / far, dy / far, a.bounce);
    if (a.sling && hard > 14) { b.vx += dx / far * 95; b.vy += dy / far * 95; a.hot = 1; win(10, b.x, b.y); sfx.boing(4, 0.4); } else if (hard > 45) sfx.tock(1, Math.min(0.3, hard / 700));
  }
  function step(b, dt) {
    b.vy += G * dt; const speed = Math.hypot(b.vx, b.vy); if (speed > 310) { b.vx *= 310 / speed; b.vy *= 310 / speed; } b.x += b.vx * dt; b.y += b.vy * dt;
    if (!b.out && b.x < 106) { b.out = true; saver = Math.max(saver, 9); }
    for (const a of walls) if (!a.gate || b.out) touch(b, a);
    for (const p of bumpers) { const dx = b.x - p.x, dy = b.y - p.y, far = Math.hypot(dx, dy), need = p.r + r; if (far >= need || !far) continue; b.x = p.x + dx / far * need; b.y = p.y + dy / far * need; bounce(b, dx / far, dy / far, 0.6); b.vx += dx / far * 105; b.vy += dy / far * 105; p.hot = 1; shake = 1; win(100, p.x, p.y - 8); sfx.boing(bumpers.indexOf(p) * 3 + 2, 0.5); bits.add(OX + b.x * U, OY + b.y * U, "#ffe7a6", 6, U * 90, U * 0.6); }
    for (const l of lanes) if (!l.on && Math.abs(b.x - l.x) < 4 && Math.abs(b.y - l.y) < 3) { l.on = true; win(50, l.x, l.y); sfx.chime(lanes.indexOf(l) * 2 + 3, 0.3); if (lanes.every((k) => k.on)) { times = Math.min(6, times + 1); win(500, M, 30, `×${times}`); sfx.party(); flash = 1; for (const k of lanes) k.on = false; } }
    for (const d of drops) if (!d.down && Math.abs(b.x - d.x) < r + 1 && Math.abs(b.y - d.y) < 4.6) { const n = d.side ? -1 : 1; b.x = d.x + n * (r + 1); bounce(b, n, 0, 0.5); d.down = 0.01; win(200, d.x + n * 8, d.y); sfx.clack(0.6); bits.add(OX + d.x * U, OY + d.y * U, PAPER, 8, U * 70, U * 0.8);
      if (drops.every((k) => k.down)) { for (const k of drops) k.down = 0; win(3000, M, 72, "Two more balls!"); sfx.party(); flash = 1; for (let k = 0; k < 2 && balls.length < 3; k++) balls.push({ x: M - 6 + k * 12, y: 8, vx: between(-30, 30), vy: 0, out: true, trail: [], still: 0 }); saver = 12; } }
    for (const f of flips) {
      const ax = Math.cos(f.turn) * f.way, ay = Math.sin(f.turn), t = clamp(((b.x - f.x) * ax + (b.y - f.y) * ay), 0, LONG), dx = b.x - f.x - ax * t, dy = b.y - f.y - ay * t, far = Math.hypot(dx, dy), need = r + 2 - t / LONG * 0.75; if (far >= need || !far) continue;
      b.x += dx / far * (need - far); b.y += dy / far * (need - far); const s = f.speed * t, hard = bounce(b, dx / far, dy / far, f.speed ? 0.25 : 0.3, -ay * f.way * s, ax * f.way * s); if (hard > 60) sfx.tock(3, 0.25);
    }
  }
  const press = (i, on) => { const f = flips[i]; if (f.on !== on) { f.on = on; if (on) sfx.clack(0.35); } };
  return {
    /** How it stands, for the tests. */
    now: () => ({ score, left, balls: balls.length, over, times, at: balls.map((b) => [b.x, b.y, b.out]) }),
    frame(pen, dt, { mouse }) {
      clock += dt; const ready = waiting(), held = Boolean(mouse?.down); saver = Math.max(0, saver - dt); shake *= Math.exp(-dt * 9); flash *= Math.exp(-dt * 2);
      if (over) { over += dt; if (over > 6 && !mine) begin(); }
      if (ready) { if (!mine) { pull += dt * 0.9; if (pull > 0.95) { ready.vy = -between(196, 245); pull = 0; sfx.whoosh(0.5); } } else if (held) pull = Math.min(1, pull + dt * 1.1); else if (pull > 0) { ready.vy = -(125 + pull * 125); pull = 0; sfx.whoosh(0.5); } } else pull = 0;
      if (mine) { const up = Boolean(mouse?.down) && !ready; press(0, up); press(1, up); }
      else flips.forEach((f, i) => { robot[i] -= dt; if (robot[i] < -0.12 && balls.some((b) => b.out && b.vy > -10 && b.y > 97 && b.y < 110 && (b.x - f.x) * f.way > 6 && (b.x - f.x) * f.way < LONG + 1)) robot[i] = 0.16; press(i, robot[i] > 0); });
      const n = 12, h = dt / n;
      for (let s = 0; s < n; s++) {
        for (const f of flips) { const was = f.turn; f.turn = f.on ? Math.max(-0.52, f.turn - 15 * h) : Math.min(0.5, f.turn + 9 * h); f.speed = (f.turn - was) / h; }
        for (const b of balls) step(b, h);
        for (let i = 0; i < balls.length; i++) for (let j = i + 1; j < balls.length; j++) { const a = balls[i], b = balls[j], dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); if (far >= r * 2 || !far) continue; const nx = dx / far, ny = dy / far, push = r - far / 2, into = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny; a.x -= nx * push; a.y -= ny * push; b.x += nx * push; b.y += ny * push; if (into < 0) { a.vx += into * nx * 0.9; a.vy += into * ny * 0.9; b.vx -= into * nx * 0.9; b.vy -= into * ny * 0.9; } }
      }
      for (const b of balls) { b.still = b.out && Math.hypot(b.vx, b.vy) < 7 && !(mine && flips.some((f) => f.on)) ? b.still + dt : 0; if (b.still > 2.5) { b.vx += between(-70, 70); b.vy -= 70; b.still = 0; } b.trail.push(OX + b.x * U, OY + b.y * U); if (b.trail.length > 22) b.trail.splice(0, 2); }
      const lost = balls.filter((b) => b.y > 134 || b.x < -9 || b.x > 129 || b.y < -9); balls = balls.filter((b) => !lost.includes(b));
      for (const b of lost) { if (saver > 0 && balls.length < 1) { serve(); win(0, M, 108, "Saved"); saver = 0; sfx.chime(4); } else if (!balls.length && !over) { left--; sfx.thud(0.6); times = 1; if (left > 0) serve(); else { over = 0.01; if (mine && best.offer(score)) sfx.party(); } } }
      // ------------------------------------------------ the picture
      pen.save(); pen.translate(between(-1, 1) * shake * U * 0.4, between(-1, 1) * shake * U * 0.4); pen.drawImage(board, -w / 2, -tall / 2, w, tall); pen.textAlign = "center"; pen.textBaseline = "middle";
      const type = (text, x, y, size, colour, weight = 700) => { pen.font = `${weight} ${size * U}px ${ROCK}`; pen.fillStyle = colour; pen.fillText(text, X(x), Y(y)); }, glow = (x, y, size, colour, strong) => { pen.save(); pen.globalCompositeOperation = "lighter"; const g = pen.createRadialGradient(X(x), Y(y), 0, X(x), Y(y), size * U); g.addColorStop(0, colour); g.addColorStop(1, "#0000"); pen.globalAlpha = strong; pen.fillStyle = g; disc(pen, X(x), Y(y), size * U); pen.restore(); };
      /** A lamp under a coloured insert in the wood. */
      const lamp = (x, y, size, on, text, colour = "#ffd97a") => { pen.fillStyle = BLACK; disc(pen, X(x), Y(y), U * (size + 0.45)); pen.fillStyle = on ? colour : "#c9b48a"; disc(pen, X(x), Y(y), U * size); if (on) { pen.fillStyle = "#fff8dc"; disc(pen, X(x - size * 0.2), Y(y - size * 0.25), U * size * 0.55); glow(x, y, size * 2.6, "#ffb43c", 0.42); } if (text) type(text, x, y + 0.15, size * 1.15, on ? BLACK : "#7c6a48"); };
      for (let k = 2; k <= 6; k++) { const a = PI * (1.16 + (k - 2) * 0.17); lamp(M + Math.cos(a) * 11.2, 84 + Math.sin(a) * 11.2, 2.3, k <= times, `×${k}`); }
      lanes.forEach((l, k) => lamp(l.x, l.y + 7.6, 2.2, l.on, "NUT"[k])); lamp(M, 110.5, 2.7, saver > 0 && balls.some((b) => b.out) && (saver > 3 || Math.floor(clock * 7) % 2 === 0), "", "#ff9d5c"); type("SAVED", M, 114.9, 1.7, PAPER);
      drops.forEach((d, k) => { const n = d.side ? -1 : 1; lamp(d.x + n * 7, d.y, 1.3, Boolean(d.down), "", "#ffd97a"); if (d.down) { pen.fillStyle = "#0000004d"; pen.fillRect(X(d.x) - U * 0.8, Y(d.y - 4), U * 1.6, U * 8); return; } pen.fillStyle = "#0004"; pen.fillRect(X(d.x) - U * 0.6, Y(d.y - 3.4), U * 2.3, U * 8); pen.fillStyle = "#fbf5e6"; plate(pen, X(d.x) - U * 1.25, Y(d.y - 4), U * 2.5, U * 8, U * 0.4); pen.fill(); pen.strokeStyle = BLACK; pen.lineWidth = U * 0.28; pen.stroke(); pen.fillStyle = BRICK; pen.fillRect(X(d.x) - U * 1.25, Y(d.y - 2.9), U * 2.5, U * 0.6); pen.fillRect(X(d.x) - U * 1.25, Y(d.y + 2.3), U * 2.5, U * 0.6); type("ACORNS"[k], d.x, d.y + 0.1, 2.9, BLACK); });
      // the kickers above the flippers: plastic on posts, with a rubber around it
      for (const side of [(x) => x, (x) => M * 2 - x]) { const a = walls.filter((k) => k.sling)[side(0) ? 1 : 0]; a.hot *= Math.exp(-dt * 8); const shape = (dy, grow = 0) => { pen.beginPath(); pen.moveTo(X(side(21 - grow)), Y(79 - grow * 2 + dy)); pen.lineTo(X(side(21 - grow)), Y(88 + grow * 0.4 + dy)); pen.lineTo(X(side(38 + grow)), Y(95.5 + grow * 0.8 + dy)); pen.closePath(); }; pen.lineJoin = "round"; pen.fillStyle = "#0004"; shape(1.6); pen.fill(); shape(0); pen.fillStyle = a.hot > 0.12 ? "#ffd97a" : BRICK; pen.fill(); pen.save(); pen.clip(); pen.fillStyle = a.hot > 0.12 ? "#fff4cf" : PAPER; pen.beginPath(); pen.moveTo(X(side(21)), Y(82.5)); pen.lineTo(X(side(21)), Y(86)); pen.lineTo(X(side(38)), Y(96.5)); pen.lineTo(X(side(38)), Y(93)); pen.closePath(); pen.fill(); pen.restore(); pen.strokeStyle = "#f8f3e8"; pen.lineWidth = U * 1.5; shape(0); pen.stroke(); pen.strokeStyle = "#0003"; pen.lineWidth = U * 0.25; shape(0, 0.75); pen.stroke(); for (const [x, y] of [[21, 79], [21, 88], [38, 95.5]]) { pen.fillStyle = "#6d6a70"; disc(pen, X(side(x)), Y(y), U * 1.25); pen.fillStyle = "#e9e6df"; disc(pen, X(side(x)) - U * 0.2, Y(y) - U * 0.25, U * 0.7); } }
      pen.drawImage(rails, -w / 2, -tall / 2, w, tall);
      for (const p of bumpers) { p.hot *= Math.exp(-dt * 7); const x = X(p.x), y = Y(p.y), R = U * p.r, up = 1 + p.hot * 0.05; pen.fillStyle = "#0005"; disc(pen, x + U * 0.6, y + U * 1.9, R * 1.02); if (p.hot > 0.05) glow(p.x, p.y, 15, "#ffcf6b", p.hot * 0.9); pen.fillStyle = "#cfc7b6"; disc(pen, x, y, R); pen.fillStyle = "#f8f3e8"; disc(pen, x, y - U * 0.25, R * 0.94); pen.save(); pen.translate(x, y - U * (0.9 - p.hot * 0.7)); pen.scale(up, up); pen.fillStyle = BLACK; disc(pen, 0, 0, R * 0.83); pen.fillStyle = p.hot > 0.25 ? "#fff1c4" : PAPER; disc(pen, 0, 0, R * 0.79); pen.fillStyle = p.colour; for (let k = 0; k < 12; k++) { const a = k * PI / 6 + 0.1; pen.beginPath(); pen.moveTo(0, 0); pen.arc(0, 0, R * 0.79, a, a + PI / 12); pen.fill(); } pen.fillStyle = PAPER; disc(pen, 0, 0, R * 0.5); pen.strokeStyle = BLACK; pen.lineWidth = U * 0.22; pen.beginPath(); pen.arc(0, 0, R * 0.5, 0, 7); pen.stroke(); pen.fillStyle = BLACK; pen.font = `700 ${U * 3.1}px ${ROCK}`; pen.fillText("100", 0, U * 0.15); pen.globalAlpha = 0.35; pen.fillStyle = "#fff"; pen.beginPath(); pen.ellipse(-R * 0.3, -R * 0.42, R * 0.3, R * 0.15, -0.6, 0, 7); pen.fill(); pen.restore(); }
      for (const f of flips) { const tx = f.x + Math.cos(f.turn) * f.way * LONG, ty = f.y + Math.sin(f.turn) * LONG; for (const [colour, a, b, dy] of [["#0005", 2.1, 1.35, 1.5], [BRICK, 2.1, 1.35, 0], ["#8f2c1d", 1.55, 0.85, 0.12], ["#fbf5e6", 1.45, 0.75, -0.1]]) { const nx = -Math.sin(f.turn), ny = Math.cos(f.turn) * f.way; pen.fillStyle = colour; pen.beginPath(); pen.moveTo(X(f.x + nx * a), Y(f.y + ny * a + dy)); pen.lineTo(X(tx + nx * b), Y(ty + ny * b + dy)); pen.lineTo(X(tx - nx * b), Y(ty - ny * b + dy)); pen.lineTo(X(f.x - nx * a), Y(f.y - ny * a + dy)); pen.fill(); disc(pen, X(f.x), Y(f.y + dy), U * a); disc(pen, X(tx), Y(ty + dy), U * b); } pen.fillStyle = "#8b888c"; disc(pen, X(f.x), Y(f.y), U * 0.9); pen.fillStyle = "#e9e6df"; disc(pen, X(f.x - 0.2), Y(f.y - 0.2), U * 0.45); }
      const head = 123.5 + pull * 3; pen.strokeStyle = "#8b888c"; pen.lineWidth = U * 0.55; pen.beginPath(); for (let k = 0; k <= 10; k++) pen.lineTo(X(k % 2 ? 110.5 : 114), Y(head + (128 - head) * k / 10)); pen.stroke(); pen.fillStyle = "#e9e6df"; plate(pen, X(109.9), Y(head - 0.8), U * 4.7, U * 1.5, U * 0.4); pen.fill();
      for (const b of balls) { const x = X(b.x), y = Y(b.y); pen.fillStyle = "#0006"; pen.beginPath(); pen.ellipse(x + U * 0.8, y + U * 1.2, U * r, U * r * 0.9, 0, 0, 7); pen.fill(); if (Math.hypot(b.vx, b.vy) > 120) streak(pen, b.trail, U * r, "#fffaf0", 0.22); ball(pen, x, y, U * r, "#b9bcc4"); }
      if (flash > 0.02) { pen.globalAlpha = flash * 0.35; pen.fillStyle = "#ffe7a6"; pen.fillRect(X(4), Y(2), U * 112, U * 126); pen.globalAlpha = 1; }
      bits.draw(pen, dt); notes = notes.filter((k) => (k.t += dt) < 1); for (const k of notes) { const big = k.text.length > 5; pen.globalAlpha = Math.min(1, 2 - k.t * 2); pen.lineJoin = "round"; pen.font = `700 ${U * (big ? 6 : 4)}px ${ROCK}`; pen.strokeStyle = PAPER; pen.lineWidth = U * 1.1; const at = [X(clamp(k.x, 14, 98)), Y(k.y - k.t * 7)]; pen.strokeText(k.text, ...at); pen.fillStyle = big ? BRICK : BLACK; pen.fillText(k.text, ...at); } pen.globalAlpha = 1;
      const says = over ? (mine && score >= best.best && score ? "The best so far. Click to play again" : "Game over. Click to play again") : !mine ? "Click to play" : ready ? "Hold, then let go" : `Ball ${4 - left} of 3`;
      if (roomy) { drums(pen, wheels, score, X(147), Y(49), U * 62, U * 17, dt); type(best.best ? `Your best ${best.best.toLocaleString("en")}` : "Six drums, three balls", 178, 75, 4.4, PAPER, 600); for (let k = 0; k < 3; k++) { const x = X(166 + k * 12), y = Y(88); pen.fillStyle = "#17151a"; disc(pen, x, y, U * 4.1); if (k < left) ball(pen, x, y, U * 3.4, "#b9bcc4"); } type(says, 178, 103, 4.4, over ? "#ffd97a" : PAPER, 600); }
      else { drums(pen, wheels, score, X(M - 18), Y(117.8), U * 36, U * 8.4, dt); if (over) { pen.fillStyle = BLACK; plate(pen, X(M - 34.75), Y(66), U * 69.5, U * 13, U * 1.5); pen.fill(); type(says, M, 72.6, 3.4, PAPER, 600); } }
      pen.restore();
    },
    poke() { if (!mine || over > 0.6) { mine = true; if (over || score) begin(); pull = 0; } },
  };
}

// ---------------------------------------------------------------- pegs to clear
const PEGS = { orange: "#e2702a", blue: "#4d86b0", green: "#6fa24c", purple: "#a2649c" };
/** Views cut from coloured paper, one for each board: the sky, the sun or the moon, then the layers from far to near, and what stands on them. */
const VIEWS = [
  { sky: "#d9b98c", disc: ["#f4dfae", 0.3, -20, 13], layers: ["#b98d63", "#94694b", "#6d4a3a", "#49322b"], on: "pines" },
  { sky: "#8fb3b0", disc: ["#f1e6c8", -0.27, -24, 10], layers: ["#6d9896", "#4c7b7d", "#335e64", "#1f434b"], on: "waves" },
  { sky: "#c98462", disc: ["#f3c98b", 0, -8, 17], layers: ["#b0664c", "#8d4a3c", "#683432", "#432328"], on: "mesas" },
  { sky: "#31405c", disc: ["#e9e2c9", 0.28, -26, 8], layers: ["#2b3850", "#243044", "#1c2638", "#141b2a"], on: "roofs", stars: true },
  { sky: "#a9b9c4", disc: ["#f7f2e4", -0.3, -22, 9], layers: ["#8fa3b1", "#74899a", "#587083", "#3c5264"], on: "firs", snow: true },
];
/** Paints a view. 0,0 is the middle, u the size of a unit, W the width in units. */
function paperView(q, view, W, u) {
  q.fillStyle = view.sky; q.fillRect(-W / 2 * u, -50 * u, W * u, 100 * u); if (view.stars) { q.fillStyle = "#e9e2c9"; for (let k = 0; k < 70; k++) disc(q, between(-0.5, 0.5) * W * u, between(-50, 5) * u, between(0.12, 0.34) * u); }
  q.save(); q.shadowColor = "#0000004d"; q.shadowBlur = u * 2.2; q.shadowOffsetY = u * 0.5; const [c, x, y, r] = view.disc; q.fillStyle = c; disc(q, x * W * u, y * u, r * u);
  view.layers.forEach((colour, k) => {
    const base = -2 + k * 13, seed = k * 2.7 + W; const high = (a) => base - (Math.sin(a * 0.055 + seed) * 6 + Math.sin(a * 0.13 + seed * 2) * 2.4) * (view.on === "waves" ? 0.35 : 1); q.fillStyle = colour; q.shadowOffsetY = -u * 0.4; q.beginPath(); q.moveTo(-W / 2 * u - 9, 60 * u);
    if (view.on === "mesas") { let a = -W / 2 - 4, flat = 0; q.lineTo(a * u, base * u); while (a < W / 2) { flat = flat ? 0 : between(6, 17) - k * 2; const long = flat ? between(12, 26) : between(8, 22); q.lineTo((a + 1.5) * u, (base - flat) * u); a += long; q.lineTo(a * u, (base - flat) * u); } q.lineTo(W / 2 * u + 9, base * u); }
    else if (view.on === "roofs") { let a = -W / 2 - 2; while (a < W / 2) { const long = between(6, 12), up = base - between(3, 14); q.lineTo(a * u, up * u); if (Math.random() < 0.6) q.lineTo((a + long / 2) * u, (up - long * 0.42) * u); q.lineTo((a + long) * u, up * u); a += long; } }
    else if (view.on === "waves") { const n = Math.ceil(W / 7) + 1; for (let i = 0; i < n; i++) { const a = -W / 2 - 3.5 + i * 7 + (k % 2) * 3.5; q.lineTo(a * u, base * u); q.quadraticCurveTo((a + 4.6) * u, (base + 1) * u, (a + 5.6) * u, (base - 4.4) * u); q.quadraticCurveTo((a + 7) * u, (base - 2.6) * u, (a + 7) * u, base * u); } }
    else for (let a = -W / 2 - 3; a <= W / 2 + 3; a += 1.5) q.lineTo(a * u, high(a) * u);
    q.lineTo(W / 2 * u + 9, 60 * u); q.closePath(); q.fill();
    if (view.on === "pines" || view.on === "firs") for (let a = -W / 2 + between(0, 6); a < W / 2; a += between(4, 13) / (0.7 + k * 0.2)) { const tallness = between(5, 9) * (0.6 + k * 0.28), y0 = high(a) + 1; q.fillStyle = colour; q.beginPath(); for (let t = 0; t < 3; t++) { const y1 = y0 - tallness * (0.12 + t * 0.27), wide = tallness * (0.27 - t * 0.06); q.moveTo((a - wide) * u, y1 * u); q.lineTo(a * u, (y1 - tallness * 0.42) * u); q.lineTo((a + wide) * u, y1 * u); } q.rect((a - 0.3) * u, (y0 - 2) * u, 0.6 * u, 3 * u); q.fill(); if (view.snow) { q.save(); q.shadowColor = "#0000"; q.fillStyle = "#eef2f2"; const y1 = y0 - tallness * 1.08; q.beginPath(); q.moveTo((a - tallness * 0.055) * u, (y1 + tallness * 0.14) * u); q.lineTo(a * u, y1 * u); q.lineTo((a + tallness * 0.055) * u, (y1 + tallness * 0.14) * u); q.fill(); q.restore(); } }
    if (view.on === "roofs") { q.save(); q.shadowColor = "#0000"; q.fillStyle = "#e7b45c"; for (let i = 0; i < W / 7; i++) if (Math.random() < 0.6) q.fillRect(between(-0.5, 0.5) * W * u, (base + between(1, 9)) * u, u * 0.9, u * 1.3); q.restore(); }
  });
  q.restore(); for (let k = 0; k < W * 26; k++) { q.fillStyle = k % 2 ? "#ffffff0d" : "#0000000f"; q.fillRect(between(-0.5, 0.5) * W * u, between(-50, 50) * u, 1.4, 1.4); }      // the grain of the paper
}
/** Patterns of pegs, in units: 0,0 is the middle, and the field is `W` wide and 100 high. */
const LAYOUTS = [
  (add, W) => { for (let r = 0; r < 7; r++) for (let x = -W / 2 + 8 + (r % 2) * 5; x < W / 2 - 7; x += 10) add(x, -20 + r * 9 + Math.sin(x * 0.12) * 4); },
  (add, W) => { for (const [cx, R] of [[-W * 0.27, 17], [W * 0.27, 17], [0, 25]]) for (const k of [1, 0.62, 0.28]) { const n = Math.round(R * k * 0.95) + 3; for (let i = 0; i < n; i++) add(cx + Math.cos(i / n * PI * 2) * R * k, 8 + (cx ? -6 : 8) + Math.sin(i / n * PI * 2) * R * k); } },
  (add, W) => { for (let r = 0; r < 5; r++) for (let i = 0; i <= 15; i++) { const u = i / 15 - 0.5; add(u * (W - 14), -14 + r * 11.5 + (1 - 4 * u * u) * (r % 2 ? -9 : 9)); } },
  (add, W) => { for (let x = -W / 2 + 8; x < W / 2 - 7; x += 6.2) for (const y of [-14, 10, 34]) { const k = Math.round((x + W / 2) / 6.2); if (k % 5) add(x, y + (k % 5 - 2.5) * 3.4 * (y === 10 ? -1 : 1)); } },
  (add, W) => { for (let i = 0; i < 78; i++) { const a = i * 2.39996, R = 4.6 * Math.sqrt(i); add(clamp(Math.cos(a) * R * W / 104, -W / 2 + 5, W / 2 - 5), 10 + Math.sin(a) * R * 0.78); } },
];
/** Clear the orange pegs with ten balls. The bucket gives a ball back, a green peg makes two more, and the fewer orange ones are left the more each counts. */
function pegShooterToy(w, tall) {
  const u = tall / 100, wide = w / u > 128, SIDE = 17, W = wide ? Math.min(w / u * 0.985 - SIDE * 2, 128) : w / u * 0.985, sharp = Math.min(2, Math.max(1, 1200 / tall)), wheels = [0, 0, 0, 0, 0, 0], r = 1.35, R = 1.95, G = 95, V = 84, bits = sparks(), top = -46;
  let pegs, balls = [], left, score = 0, level = 0, aim = PI / 2, clock = 0, mine = false, notes = [], clear = [], due = 0, rest = 1, state = "play", hits = 0, zoom = 0, look = 0;
  const best = scores("pegshooter"), alive = (kind) => pegs.filter((p) => !p.gone && !p.lit && (!kind || p.kind === kind)), times = () => { const n = alive("orange").length; return n > 15 ? 1 : n > 10 ? 2 : n > 6 ? 3 : n > 3 ? 5 : 10; };
  const violet = () => { for (const p of pegs) if (p.kind === "purple" && !p.lit) p.kind = "blue"; const p = any(alive("blue")); if (p) p.kind = "purple"; };
  let view = null; const pins = new Map();
  /** A peg: an enamelled pin that stands off the board a little. */
  const pin = (kind, lit) => { const key = kind + lit; let c = pins.get(key); if (!c) { const m = R * 1.7 * u; c = canvasOf(m * 2, m * 2, sharp, (q) => { q.translate(m, m); const s = R * u; if (lit) { const g = q.createRadialGradient(0, 0, s * 0.8, 0, 0, s * 1.68); g.addColorStop(0, "#fff3cfcc"); g.addColorStop(1, "#fff3cf00"); q.fillStyle = g; disc(q, 0, 0, s * 1.68); } else { q.fillStyle = "#00000052"; disc(q, s * 0.18, s * 0.34, s * 1.02); } q.fillStyle = lit ? "#fff6dc" : "#2b221e"; disc(q, 0, 0, s); q.fillStyle = PEGS[kind]; disc(q, 0, 0, s * 0.86); q.fillStyle = "#ffffff"; q.globalAlpha = lit ? 0.62 : 0.2; disc(q, 0, 0, s * 0.6); q.globalAlpha = lit ? 0.9 : 0.75; q.strokeStyle = "#fff"; q.lineWidth = s * 0.15; q.lineCap = "round"; q.beginPath(); q.arc(0, 0, s * 0.63, PI * 1.08, PI * 1.5); q.stroke(); }); pins.set(key, c); } return c; };
  function build() {
    view = canvasOf(w, tall, sharp, (q) => { q.translate(w / 2, tall / 2); const F = 1.7; q.save(); plate(q, -W / 2 * u, -50 * u, W * u, 100 * u, u * 2); q.clip(); boards(q, -W / 2 * u, -50 * u, W * u, 100 * u, "#8a5b39", "#2a1509"); q.restore(); q.save(); plate(q, (-W / 2 + F) * u, (-50 + F) * u, (W - F * 2) * u, (100 - F * 2) * u, u); q.clip(); paperView(q, VIEWS[level % VIEWS.length], W, u); q.shadowColor = "#000"; q.shadowBlur = u * 4; q.strokeStyle = "#1a0d06"; q.lineWidth = u * 0.8; plate(q, (-W / 2 + F - 0.4) * u, (-50 + F - 0.4) * u, (W - F * 2 + 0.8) * u, (100 - F * 2 + 0.8) * u, u); q.stroke(); q.restore();
      if (wide) for (const s of [-1, 1]) { const x = s < 0 ? -W / 2 - SIDE + 0.8 : W / 2 + 0.8, wideness = SIDE - 1.6; q.save(); plate(q, x * u, -50 * u, wideness * u, 100 * u, u * 1.6); q.clip(); boards(q, x * u, -50 * u, wideness * u, 100 * u, "#8a5b39", "#2a1509", false); q.restore(); } });
    pegs = []; LAYOUTS[level % LAYOUTS.length]((x, y) => { if (Math.abs(x) < W / 2 - 3 && y > -34 && y < 42 && pegs.every((p) => Math.hypot(p.x - x, p.y - y) > R * 2.1)) pegs.push({ x, y, kind: "blue", lit: 0, gone: 0, hot: 0 }); }, W);
    const mix = [...pegs].sort(() => Math.random() - 0.5); mix.slice(0, Math.min(25, Math.round(pegs.length * 0.36))).forEach((p) => { p.kind = "orange"; }); mix.slice(-2).forEach((p) => { p.kind = "green"; });
    balls = []; clear = []; left = 10; state = "play"; rest = 1; hits = 0; violet();
  }
  build();
  const say = (x, y, text, big = false) => { notes.push({ x, y, text, big, t: 0 }); if (notes.length > 16) notes.shift(); };
  const shoot = (a) => { left--; hits = 0; balls.push({ x: Math.cos(a) * 7, y: top + Math.sin(a) * 7, vx: Math.cos(a) * V, vy: Math.sin(a) * V, trail: [], still: 0 }); sfx.pop(0.7); sfx.whoosh(0.25); };
  const bucket = () => ({ x: Math.sin(clock * 0.75) * (W / 2 - 12), y: 47, half: 9 });
  function hit(b, p) {
    if (p.lit) return; p.lit = 1; p.hot = 1; hits++; const worth = { blue: 10, orange: 100, green: 10, purple: 500 }[p.kind] * times() * (hits > 9 ? 2 : 1); score += worth; if (p.kind !== "blue") say(p.x, p.y - 3, String(worth)); sfx.chime(Math.min(16, hits), 0.24); bits.add(p.x * u, p.y * u, PEGS[p.kind], 5, tall * 0.35, u * 0.4);
    if (p.kind === "green") { for (const s of [-1, 1]) if (balls.length < 6) balls.push({ x: b.x, y: b.y, vx: b.vx * 0.6 + s * 26, vy: -Math.abs(b.vy) * 0.6 - 12, trail: [], still: 0 }); say(p.x, p.y - 6, "Three balls!", true); sfx.bloop(6); }
    if (p.kind === "orange" && !alive("orange").length) { state = "won"; rest = 4.5; score += left * 1000; say(0, -6, left ? `All clear! ${left} left: +${(left * 1000).toLocaleString("en")}` : "All clear!", true); sfx.party(); for (const c of COLOURS) for (const x of [-W / 3, 0, W / 3]) bits.add(x * u, -10 * u, c, 9, tall * 1.1, u * 0.8); }
  }
  function step(b, h) {
    b.vy += G * h; b.x += b.vx * h; b.y += b.vy * h; if (Math.abs(b.x) > W / 2 - r) { b.x = Math.sign(b.x) * (W / 2 - r); if (b.vx * b.x > 0) { b.vx *= -0.8; sfx.tick(0, 0.1); } } if (b.y < -50 + r && b.vy < 0) { b.y = -50 + r; b.vy *= -0.7; }
    for (const p of pegs) { if (p.gone) continue; const dx = b.x - p.x, dy = b.y - p.y; if (Math.abs(dx) > R + r || Math.abs(dy) > R + r) continue; const far = Math.hypot(dx, dy); if (far >= R + r || !far) continue; const nx = dx / far, ny = dy / far, into = b.vx * nx + b.vy * ny; b.x = p.x + nx * (R + r); b.y = p.y + ny * (R + r); if (into < 0) { b.vx -= 1.76 * into * nx; b.vy -= 1.76 * into * ny; b.vx += between(-0.6, 0.6); } p.hot = 1; b.on = p; hit(b, p); }
  }
  /** The way of a ball until it meets the first peg. */
  const preview = (a) => { const b = { x: Math.cos(a) * 7, y: top + Math.sin(a) * 7, vx: Math.cos(a) * V, vy: Math.sin(a) * V }, points = []; for (let k = 0; k < 130; k++) { b.vy += G / 60; b.x += b.vx / 60; b.y += b.vy / 60; if (Math.abs(b.x) > W / 2 - r) b.vx = -b.vx * 0.8; if (k % 3 === 0) points.push(b.x, b.y); if (b.y > 48 || pegs.some((p) => !p.gone && Math.hypot(p.x - b.x, p.y - b.y) < R + r)) break; } points.push(b.x, b.y); return points; };
  return {
    frame(pen, dt, { mouse }) {
      const last = state === "play" && alive("orange").length === 1 ? alive("orange")[0] : null, close = last && balls.some((b) => Math.hypot(b.x - last.x, b.y - last.y) < 13 && (last.x - b.x) * b.vx + (last.y - b.y) * b.vy > 0); zoom += ((close ? 1 : 0) - zoom) * Math.min(1, dt * 6); if (last) look = last; const slow = 1 - zoom * 0.8; clock += dt * slow;
      const free = !balls.length && !clear.length && state === "play" && left > 0; if (rest > 0) rest -= dt;
      if (mouse && Math.abs(mouse.x) < (W / 2 + 2) * u) { const a = Math.atan2(mouse.y / u - top, mouse.x / u); aim = clamp(a < -PI / 2 ? PI : a, 0.06, PI - 0.06); } else if (free && !mine) aim += (PI / 2 + Math.sin(clock * 0.9) * 1.1 - aim) * Math.min(1, dt * 3);
      if (free && !mine && rest <= 0) { shoot(aim); rest = 1.4; }
      if (state !== "play" && rest <= 0 && !balls.length && !clear.length && (!mine || state === "won")) { if (state === "won") level++; else score = 0; build(); }
      const n = 8; for (let s = 0; s < n; s++) for (const b of balls) step(b, dt * slow / n);
      const cup = bucket(), gone = [];
      for (const b of balls) {
        b.trail.push(b.x * u, b.y * u); if (b.trail.length > 26) b.trail.splice(0, 2); b.still = Math.hypot(b.vx, b.vy) < 9 ? b.still + dt : 0;
        if (b.still > 1.1 && b.on) { b.on.gone = 0.01; b.still = 0; b.vy -= 8; }        // it lies on pegs: they go
        if (b.y > cup.y - 1 && b.y < cup.y + 3 && Math.abs(b.x - cup.x) < cup.half - 1 && b.vy > 0) { gone.push(b); if (state === "play") { left++; say(cup.x, 40, "Free ball", true); } sfx.chime(9, 0.4); sfx.chime(13, 0.4, 0.09); bits.add(b.x * u, cup.y * u, "#f3c969", 16, tall * 0.7, u * 0.5); } else if (b.y > 53) gone.push(b);
      }
      if (gone.length) { balls = balls.filter((b) => !gone.includes(b)); if (!balls.length) { clear = pegs.filter((p) => p.lit && !p.gone); due = 0; } }
      if (clear.length && (due -= dt) < 0) { due = Math.min(0.05, 0.9 / clear.length); const p = clear.shift(); p.gone = 0.01; sfx.pop(1.1); bits.add(p.x * u, p.y * u, PEGS[p.kind], 4, tall * 0.3, u * 0.4); if (!clear.length) violet(); }
      if (state === "play" && !balls.length && !clear.length && left <= 0) { state = "lost"; rest = 4; sfx.thud(0.5); }
      if (mine) best.offer(score);
      pen.save(); if (zoom > 0.01 && look) { const z = 1 + zoom * 0.9; pen.scale(z, z); pen.translate(-look.x * u * zoom * 0.75, -look.y * u * zoom * 0.75); }
      pen.drawImage(view, -w / 2, -tall / 2, w, tall);
      if (free && rest < 0.6) { const way = preview(aim); pen.fillStyle = "#fff"; for (let k = 0; k < way.length; k += 2) { pen.globalAlpha = 0.65 * (1 - k / way.length * 0.7); disc(pen, way[k] * u, way[k + 1] * u, u * 0.42); } pen.globalAlpha = 1; }
      for (const p of pegs) { if (p.gone) { p.gone += dt * 5; if (p.gone > 1) { p.gone = 1; continue; } } p.hot *= Math.exp(-dt * 6); const size = u * R * (1 + p.hot * 0.22) * (p.gone ? 1 - p.gone : 1); const m = size * 1.7; pen.drawImage(pin(p.kind, Boolean(p.lit)), p.x * u - m, p.y * u - m, m * 2, m * 2); }
      pegs = pegs.filter((p) => p.gone < 1);
      // a basket on a cord catches the ball
      pen.strokeStyle = "#1a0d06"; pen.lineWidth = u * 0.35; pen.beginPath(); pen.moveTo((-W / 2 + 1.7) * u, 47.9 * u); pen.lineTo((W / 2 - 1.7) * u, 47.9 * u); pen.stroke(); const basket = () => { pen.beginPath(); pen.moveTo((cup.x - cup.half) * u, (cup.y - 1.6) * u); pen.bezierCurveTo((cup.x - cup.half * 0.95) * u, 48 * u, (cup.x - cup.half * 0.8) * u, 49.4 * u, (cup.x - cup.half * 0.7) * u, 50 * u); pen.lineTo((cup.x + cup.half * 0.7) * u, 50 * u); pen.bezierCurveTo((cup.x + cup.half * 0.8) * u, 49.4 * u, (cup.x + cup.half * 0.95) * u, 48 * u, (cup.x + cup.half) * u, (cup.y - 1.6) * u); pen.closePath(); };
      pen.fillStyle = "#c08a4e"; basket(); pen.fill(); pen.save(); pen.clip(); pen.lineWidth = u * 0.4; for (let k = -10; k <= 10; k++) for (const s of [-1, 1]) { pen.strokeStyle = s > 0 ? "#8f5f31" : "#dcae74"; pen.beginPath(); pen.moveTo((cup.x + k * 1.3) * u, 44 * u); pen.lineTo((cup.x + k * 1.3 + s * 4) * u, 51 * u); pen.stroke(); } pen.restore(); pen.strokeStyle = "#5d3a1d"; pen.lineWidth = u * 0.45; basket(); pen.stroke(); pen.lineCap = "round"; pen.strokeStyle = "#5d3a1d"; pen.lineWidth = u * 1.7; pen.beginPath(); pen.moveTo((cup.x - cup.half) * u, (cup.y - 1.5) * u); pen.lineTo((cup.x + cup.half) * u, (cup.y - 1.5) * u); pen.stroke(); pen.strokeStyle = "#dcae74"; pen.lineWidth = u * 0.95; pen.stroke();
      for (const b of balls) { pen.fillStyle = "#0005"; disc(pen, (b.x + 0.35) * u, (b.y + 0.7) * u, u * r); streak(pen, b.trail, u * r, "#fffaf0", 0.3); ball(pen, b.x * u, b.y * u, u * r, "#b9bcc4"); }
      // the gun: a brass barrel in a wooden block
      pen.save(); pen.translate(0, top * u); pen.fillStyle = "#0004"; disc(pen, 0.4 * u, 0.9 * u, 4.9 * u); pen.rotate(aim); const brass = pen.createLinearGradient(0, -2.2 * u, 0, 2.2 * u); for (const [at, c] of [[0, "#7a5520"], [0.3, "#f0d48a"], [0.5, "#c9973e"], [1, "#5f3f14"]]) brass.addColorStop(at, c); pen.fillStyle = brass; plate(pen, 0, -2 * u, 7 * u, 4 * u, 0.5 * u); pen.fill(); plate(pen, 5.9 * u, -2.5 * u, 1.7 * u, 5 * u, 0.5 * u); pen.fill(); pen.restore(); pen.fillStyle = "#5b3a26"; disc(pen, 0, top * u, 4.7 * u); pen.fillStyle = "#c9973e"; disc(pen, 0, top * u, 3.9 * u); pen.fillStyle = "#5b3a26"; disc(pen, 0, top * u, 3.4 * u); pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillStyle = PAPER; pen.font = `700 ${u * 4.2}px ${ROCK}`; pen.fillText(String(left), 0, top * u + u * 0.3);
      bits.draw(pen, dt); notes = notes.filter((k) => (k.t += dt / (k.big ? 2 : 1)) < 1); for (const k of notes) { pen.globalAlpha = 1 - k.t ** 2; pen.lineJoin = "round"; pen.strokeStyle = "#2b221e"; pen.lineWidth = u * (k.big ? 1.3 : 0.8); pen.font = `700 ${u * (k.big ? 5 : 3)}px ${ROCK}`; pen.strokeText(k.text, k.x * u, (k.y - k.t * 6) * u); pen.fillStyle = k.big ? "#ffd97a" : "#fffaf0"; pen.fillText(k.text, k.x * u, (k.y - k.t * 6) * u); } pen.globalAlpha = 1; pen.restore();
      const n2 = alive("orange").length, line = (text, x, y, size, colour, side = "center") => { pen.textAlign = side; pen.textBaseline = "middle"; pen.fillStyle = colour; pen.font = `700 ${u * size}px ${ROCK}`; pen.fillText(text, x * u, y * u); };
      if (wide) {      // on the left the balls and the score, on the right how much each peg counts
        const a = -W / 2 - SIDE / 2, b = W / 2 + SIDE / 2; drums(pen, wheels, score, (a - 6.6) * u, -45 * u, 13.2 * u, 5 * u, dt); line(best.best ? `Best ${best.best.toLocaleString("en")}` : "No best yet", a, -36, 1.9, PAPER); pen.fillStyle = "#17110d"; plate(pen, (a - 2.6) * u, -30 * u, 5.2 * u, 74 * u, 2.6 * u); pen.fill(); for (let k = 0; k < Math.min(left, 17); k++) ball(pen, a * u, (41.4 - k * 4.25) * u, 2 * u, "#b9bcc4"); pen.fillStyle = "#ffffff1f"; plate(pen, (a - 1.9) * u, -28 * u, 0.8 * u, 70 * u, 0.4 * u); pen.fill();
        ball(pen, b * u, -42 * u, 2.4 * u, PEGS.orange); line(`${n2} left`, b, -36.4, 2.6, PAPER); [10, 5, 3, 2, 1].forEach((t, k) => { const on = t === times(), y = -24 + k * 14.5; pen.fillStyle = "#17110d"; disc(pen, b * u, y * u, 5.5 * u); pen.fillStyle = on ? "#ffd97a" : "#a07c55"; disc(pen, b * u, y * u, 4.9 * u); if (on) { pen.fillStyle = "#fff6d6"; disc(pen, (b - 0.6) * u, (y - 0.8) * u, 3.4 * u); } line(`×${t}`, b, y + 0.2, 3.9, on ? "#2b221e" : "#5b3a26"); });
      } else { pen.fillStyle = "#17110dcc"; const box = Math.min(24, W / 2 - 11.5), k = box / 24, at = W / 2 - 3 - box / 2; plate(pen, (-at - box / 2) * u, -47 * u, box * u, 8 * u, u); pen.fill(); plate(pen, (at - box / 2) * u, -47 * u, box * u, 8 * u, u); pen.fill(); line(score.toLocaleString("en"), -at, -42.8, 4.4 * k, "#ffd97a"); line(`${n2} left  ×${times()}`, at, -42.8, 3.4 * k, PAPER); }
      if (state === "lost") { pen.fillStyle = "#17110d"; plate(pen, -33 * u, -10 * u, 66 * u, 21 * u, u * 1.4); pen.fill(); pen.fillStyle = PAPER; plate(pen, -32 * u, -9 * u, 64 * u, 19 * u, u); pen.fill(); line(`${n2} orange ${n2 === 1 ? "peg" : "pegs"} left`, 0, -2, 5.2, BRICK); line("Click to try again", 0, 5, 3, BLACK); }
    },
    poke(x, y) {
      if (!mine) { mine = true; score = 0; return build(); }
      if (state === "lost" && rest < 3.4) { score = 0; return build(); }
      if (balls.length || clear.length || state !== "play" || left <= 0) return;
      const a = Math.atan2(y / u - top, x / u); aim = clamp(a < -PI / 2 ? PI : a, 0.06, PI - 0.06); shoot(aim);
    },
  };
}

export const CLASSICS = {
  chess: { name: "Chess", hint: "You are white: drag a piece, or click it and then where it goes. It plays by itself until you do.", make: chessToy },
  corner: { name: "Corner logo", hint: "Will it hit the corner? Click for another one, or click a logo to nudge it. Hold the right button to go faster.", make: logoToy },
  laser: { name: "Laser room", hint: "Light all the crystals. Only mirrors turn the beam: click to put one down or to turn one. Hold for a steady hand.", make: inked(laserToy) },
  pegshooter: { name: "Peg shooter", hint: "Aim and click. Clear the orange pegs with ten balls; the bucket gives one back, green makes three.", make: inked(pegShooterToy) },
  pinball: { name: "Pinball", hint: "Hold and let go to shoot the ball. After that a click moves both flippers.", make: inked(pinballToy) },
};
