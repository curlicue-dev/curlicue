// Classics: chess against the computer, the logo that hopes for a corner, a laser between mirrors, a pinball machine, and pegs to clear.
import { any, between, COLOURS, disc, sparks, inked, ball, streak } from "./toybox.js";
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
      const quick = mouse?.down ? 4 : 1; flash *= Math.exp(-dt * 2.2);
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
/** The beam goes where the mouse is and bounces off walls, mirrors and drums. A crystal fills while the beam rests on it, and stays lit for some seconds. All lit together open the next room. */
function laserToy(w, tall) {
  const L = -w / 2 + 8, R = w / 2 - 8, T = -tall / 2 + 8, B = tall / 2 - 8, u = tall / 100, bits = sparks(), gun = { x: L + u * 6, y: 0 };
  let mirrors, drums, gems, colour = COLOURS[0], aim = 0, room = 0, won = 0, age = 0, touched = -9, path = [], fresh = 1;
  const free = (x, y, far) => [gun, ...mirrors, ...drums, ...gems].every((o) => Math.hypot(o.x - x, o.y - y) > far + (o.r || o.half * 0.6 || u * 6)), spot = (far) => { for (let k = 0; k < 90; k++) { const x = between(L + u * 20, R - u * 9), y = between(T + u * 9, B - u * 9); if (free(x, y, far - k * u * 0.08)) return { x, y }; } return { x: between(0, R - u * 9), y: between(T + u * 9, B - u * 9) }; };
  const build = () => { mirrors = []; drums = []; gems = []; const more = clamp(w / tall, 0.8, 2.2); fresh = 0; won = 0; colour = COLOURS[(room * 2 + 3) % COLOURS.length]; for (let k = 0; k < Math.round(3 * more); k++) mirrors.push({ ...spot(u * 15), turn: between(0, PI), half: u * between(8, 13), spin: k % 3 === 2 ? between(0.15, 0.3) * any([-1, 1]) : 0, hot: 0 }); for (let k = 0; k < Math.round(1.4 * more); k++) drums.push({ ...spot(u * 13), r: u * between(4, 7), hot: 0 }); for (let k = 0; k < Math.min(8, 3 + room); k++) gems.push({ ...spot(u * 9), r: u * 3, lit: 0, full: 0, note: k }); };
  build();
  /** Where the beam goes: the places where it turns, and what it meets. */
  function trace() {
    let x = gun.x, y = gun.y, dx = Math.cos(aim), dy = Math.sin(aim), skip = null; const points = [x, y];
    for (const g of gems) g.on = false;
    for (let k = 0; k < 11; k++) {
      let best = Infinity, nx = 0, ny = 0, thing = null;
      const wall = (t, a, b, name) => { if (t > 1e-6 && t < best) { best = t; nx = a; ny = b; thing = name; } };
      if (dx > 0) wall((R - x) / dx, -1, 0, "r"); if (dx < 0) wall((L - x) / dx, 1, 0, "l"); if (dy > 0) wall((B - y) / dy, 0, -1, "b"); if (dy < 0) wall((T - y) / dy, 0, 1, "t");
      for (const m of mirrors) { if (m === skip) continue; const ex = Math.cos(m.turn), ey = Math.sin(m.turn), cross = dx * ey - dy * ex; if (Math.abs(cross) < 1e-7) continue; const qx = m.x - x, qy = m.y - y, t = (qx * ey - qy * ex) / cross, s = (qx * dy - qy * dx) / cross; if (t > 1e-6 && t < best && Math.abs(s) <= m.half) { best = t; nx = -ey; ny = ex; thing = m; } }
      for (const d of drums) { if (d === skip) continue; const qx = d.x - x, qy = d.y - y, along = qx * dx + qy * dy, off = qx * qx + qy * qy - along * along; if (along < 0 || off > d.r * d.r) continue; const t = along - Math.sqrt(d.r * d.r - off); if (t > 1e-6 && t < best) { best = t; nx = (x + dx * t - d.x) / d.r; ny = (y + dy * t - d.y) / d.r; thing = d; } }
      if (!thing || !Number.isFinite(best)) break;
      for (const g of gems) { const qx = g.x - x, qy = g.y - y, along = clamp(qx * dx + qy * dy, 0, best); if (Math.hypot(qx - along * dx, qy - along * dy) < g.r * 1.15) g.on = true; }
      x += dx * best; y += dy * best; points.push(x, y); if (typeof thing === "object") thing.hot = 1;
      const into = dx * nx + dy * ny; dx -= 2 * into * nx; dy -= 2 * into * ny; skip = typeof thing === "object" ? thing : null;
    }
    return points;
  }
  return {
    frame(pen, dt, { mouse }) {
      age += dt; fresh = Math.min(1, fresh + dt * 1.6); if (mouse) touched = age;
      const want = mouse ? Math.atan2(mouse.y - gun.y, mouse.x - gun.x) : Math.sin(age * 0.23) * 1.15, slow = mouse?.down ? 1.2 : 14, left = Math.atan2(Math.sin(want - aim), Math.cos(want - aim)); aim += left * Math.min(1, dt * (age - touched < 1.5 ? slow : 2));
      for (const m of mirrors) { m.turn += m.spin * dt; m.hot *= Math.exp(-dt * 7); } for (const d of drums) d.hot *= Math.exp(-dt * 7);
      const old = path.length; path = trace(); if (old && path.length !== old) sfx.tick(path.length / 2 % 12, 0.07);
      for (const g of gems) { g.full = clamp(g.full + (g.on ? dt / 0.35 : -dt * 1.5), 0, 1); if (g.full >= 1 && g.lit <= 0) { sfx.chime(g.note * 2, 0.28); bits.add(g.x, g.y, colour, 9, tall * 0.5, u * 0.5); } g.lit = g.full >= 1 ? 1 : Math.max(0, g.lit - dt / (6 + gems.length * 1.5)); }
      if (!won && fresh >= 1 && gems.every((g) => g.lit > 0)) { won = 0.01; room++; sfx.party(); for (const g of gems) bits.add(g.x, g.y, any(COLOURS), 24, tall * 0.9, u * 0.6); }
      if (won) { won += dt; if (won > 1.5) build(); }
      pen.fillStyle = "#0e1016"; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.strokeStyle = "#59606e"; pen.lineWidth = 3; pen.strokeRect(L, T, R - L, B - T);
      pen.save(); pen.globalCompositeOperation = "lighter"; pen.lineJoin = "round"; pen.lineCap = "round"; pen.strokeStyle = colour; const n = path.length / 2 - 1;
      for (const [wide, light] of [[u * 5, 0.07], [u * 2.2, 0.16], [u * 0.9, 0.75]]) for (let part = 0; part < 4; part++) { const from = Math.floor(n * part / 4), to = Math.floor(n * (part + 1) / 4); if (to <= from) continue; pen.globalAlpha = light * (1 - part * 0.22); pen.lineWidth = wide; pen.beginPath(); for (let k = from; k <= to; k++) pen.lineTo(path[k * 2], path[k * 2 + 1]); pen.stroke(); }
      pen.strokeStyle = "#fff"; pen.lineWidth = u * 0.35; pen.globalAlpha = 0.85; pen.beginPath(); for (let k = 0; k <= n; k++) pen.lineTo(path[k * 2], path[k * 2 + 1]); pen.stroke();
      pen.lineWidth = u * 0.8; pen.globalAlpha = 0.55; pen.setLineDash([u * 3, u * 22]); pen.lineDashOffset = -age * u * 90; pen.stroke(); pen.setLineDash([]);
      pen.fillStyle = colour; for (let k = 1; k <= n; k++) { pen.globalAlpha = 0.5 * (1 - k / (n + 4)); disc(pen, path[k * 2], path[k * 2 + 1], u * (1.7 + 0.4 * Math.sin(age * 30 + k))); } pen.restore();
      const size = 1 - (1 - fresh) ** 3;
      for (const m of mirrors) { const x = Math.cos(m.turn) * m.half * size, y = Math.sin(m.turn) * m.half * size; pen.lineCap = "round"; pen.strokeStyle = "#5b6577"; pen.lineWidth = u * 1.9; pen.beginPath(); pen.moveTo(m.x - x, m.y - y); pen.lineTo(m.x + x, m.y + y); pen.stroke(); pen.strokeStyle = m.hot > 0.3 ? "#ffffff" : "#c9d6e6"; pen.lineWidth = u * 0.8; pen.stroke(); pen.fillStyle = "#e9eef5"; disc(pen, m.x, m.y, u * (m.spin ? 1.5 : 0.9)); }
      for (const d of drums) { ball(pen, d.x, d.y, d.r * size, "#8996aa"); if (d.hot > 0.05) { pen.globalAlpha = d.hot * 0.4; pen.fillStyle = colour; disc(pen, d.x, d.y, d.r * size); pen.globalAlpha = 1; } }
      for (const g of gems) { const r = g.r * size * (1 + 0.1 * Math.sin(age * 5 + g.note) * g.lit); if (g.lit > 0) { pen.fillStyle = colour; pen.globalAlpha = 0.22 * g.lit; disc(pen, g.x, g.y, r * 2.1); pen.globalAlpha = 0.9; pen.strokeStyle = colour; pen.lineWidth = u * 0.6; pen.beginPath(); pen.arc(g.x, g.y, r * 1.7, -PI / 2, -PI / 2 + g.lit * 6.283); pen.stroke(); } if (!g.lit && g.full > 0) { pen.globalAlpha = 0.9; pen.strokeStyle = "#fff"; pen.lineWidth = u * 0.5; pen.beginPath(); pen.arc(g.x, g.y, r * 1.7, -PI / 2, -PI / 2 + g.full * 6.283); pen.stroke(); } pen.globalAlpha = 1; pen.beginPath(); for (let k = 0; k < 6; k++) pen.lineTo(g.x + Math.cos(k * PI / 3 + PI / 6) * r, g.y + Math.sin(k * PI / 3 + PI / 6) * r); pen.closePath(); pen.fillStyle = g.lit > 0 ? "#fff" : "#39404e"; pen.fill(); pen.strokeStyle = g.lit > 0 ? colour : "#8a94a6"; pen.lineWidth = u * 0.6; pen.stroke(); }
      pen.save(); pen.translate(gun.x, gun.y); pen.fillStyle = "#59606e"; disc(pen, 0, 0, u * 4.2); pen.rotate(aim); pen.fillStyle = "#c9ced8"; plate(pen, -u * 1.5, -u * 1.7, u * 7, u * 3.4, u * 0.8); pen.fill(); pen.fillStyle = colour; disc(pen, 0, 0, u * 1.8); pen.restore();
      bits.draw(pen, dt); pen.fillStyle = "#8d9096"; pen.textAlign = "right"; pen.textBaseline = "top"; pen.font = `${Math.max(11, tall * 0.027)}px "Segoe UI", sans-serif`; pen.fillText(`Room ${room + 1} · ${gems.filter((g) => g.lit > 0).length} of ${gems.length} · ${n - 1} bounces`, R - u * 2, T + u * 2);
    },
    poke(x, y) {
      const m = mirrors.find((k) => Math.hypot(k.x - x, k.y - y) < k.half); if (m) { m.turn += PI / 8; sfx.clack(0.4); return; }
      if (drums.some((d) => Math.hypot(d.x - x, d.y - y) < d.r + u * 3) || gems.some((g) => Math.hypot(g.x - x, g.y - y) < u * 5) || Math.hypot(gun.x - x, gun.y - y) < u * 12) return;
      if (mirrors.length > 11) mirrors.shift(); mirrors.push({ x, y, turn: Math.atan2(y - gun.y, x - gun.x) + PI / 4, half: u * 9, spin: 0, hot: 1 }); sfx.pop();
    },
  };
}

// ---------------------------------------------------------------- pinball
/** A table of 100 by 180 units. The left half of the picture is the left flipper, the right half the right one; the arrow keys do the same. Holding pulls the plunger while the ball waits. */
function pinballToy(w, tall) {
  const U = Math.min(tall * 0.985 / 180, w * 0.98 / 100), OX = w > 160 * U ? -50 * U : -50 * U, OY = -90 * U, r = 2.3, bits = sparks(), G = 135, roomy = w > U * 190;
  const walls = [], wall = (list, bounce = 0.45, more = {}) => { for (let i = 0; i + 3 < list.length; i += 2) walls.push({ a: list[i], b: list[i + 1], c: list[i + 2], d: list[i + 3], wide: 0.8, bounce, ...more }); };
  const arc = []; for (let k = 0; k <= 22; k++) arc.push(50.5 - Math.cos(k / 22 * PI) * 46.5, 48 - Math.sin(k / 22 * PI) * 46.5); wall(arc, 0.35);
  wall([4, 48, 4, 180]); wall([97, 48, 97, 180], 0.2); wall([89.5, 62, 89.5, 180], 0.35); wall([97, 176, 89.5, 176], 0.12); wall([97, 50, 89.5, 61], 0.4, { gate: true });
  const turned = (list) => list.map((v, i) => (i % 2 ? v : 93.5 - v)); for (const side of [(l) => l, turned]) { wall(side([12, 128, 12, 146, 29.5, 156.5]), 0.3); wall(side([20.5, 124, 20.5, 139.5, 33, 147.5]), 0.35); wall(side([20.5, 124, 33, 147.5]), 0.5, { sling: true, hot: 0 }); }
  wall([4, 60, 13.5, 71, 4, 80], 0.55); wall([89.5, 62, 80.5, 71.5, 89.5, 80], 0.55);      // they send the ball to the middle
  for (const x of [31.75, 41.75, 51.75, 61.75]) wall([x, 23, x, 30], 0.4);
  const bumpers = [[33, 60, "#d8412f"], [60.5, 60, "#4668d6"], [46.75, 80, "#eab021"]].map(([x, y, colour]) => ({ x, y, r: 6.8, colour, hot: 0 })), lanes = [36.75, 46.75, 56.75].map((x) => ({ x, y: 27, on: false })), drops = [6, 87.5].flatMap((x, side) => [86, 96, 106].map((y) => ({ x, y, side, down: 0 })));
  const flips = [{ x: 30, y: 157.5, way: 1 }, { x: 63.5, y: 157.5, way: -1 }].map((f) => ({ ...f, turn: 0.5, speed: 0, on: false })), LONG = 14.6;
  let balls = [], left = 3, score = 0, best = read("pinball", 0), times = 1, pull = 0, saver = 0, over = 0, mine = false, clock = 0, shake = 0, notes = [], keysDown = {}, robot = [0, 0], flash = 0;
  const waiting = () => balls.find((b) => !b.out && b.x > 90 && b.y > 168 && Math.abs(b.vy) < 12), serve = () => balls.push({ x: 93.2, y: 172, vx: 0, vy: 0, out: false, trail: [], still: 0 });
  const begin = () => { balls = []; left = 3; score = 0; times = 1; over = 0; pull = 0; for (const l of lanes) l.on = false; for (const d of drops) d.down = 0; serve(); };
  begin();
  const win = (n, x, y, text = "") => { score += n * times; notes.push({ x, y, t: 0, text: text || `${n * times}` }); if (notes.length > 14) notes.shift(); };
  const bounce = (b, nx, ny, how, vx = 0, vy = 0) => { const into = (b.vx - vx) * nx + (b.vy - vy) * ny; if (into >= 0) return 0; b.vx -= (1 + how) * into * nx; b.vy -= (1 + how) * into * ny; return -into; };
  function touch(b, a) {                                          // a wall, thick and round at its ends
    const ex = a.c - a.a, ey = a.d - a.b, t = clamp(((b.x - a.a) * ex + (b.y - a.b) * ey) / (ex * ex + ey * ey), 0, 1), dx = b.x - a.a - ex * t, dy = b.y - a.b - ey * t, far = Math.hypot(dx, dy), need = r + a.wide; if (far >= need || !far) return;
    b.x += dx / far * (need - far); b.y += dy / far * (need - far); const hard = bounce(b, dx / far, dy / far, a.bounce);
    if (a.sling && hard > 14) { b.vx += dx / far * 95; b.vy += dy / far * 95; a.hot = 1; win(10, b.x, b.y); sfx.boing(4, 0.4); } else if (hard > 45) sfx.tock(1, Math.min(0.3, hard / 700));
  }
  function step(b, dt) {
    b.vy += G * dt; const speed = Math.hypot(b.vx, b.vy); if (speed > 310) { b.vx *= 310 / speed; b.vy *= 310 / speed; } b.x += b.vx * dt; b.y += b.vy * dt;
    if (!b.out && b.x < 87) { b.out = true; saver = Math.max(saver, 9); }
    for (const a of walls) if (!a.gate || b.out) touch(b, a);
    for (const p of bumpers) { const dx = b.x - p.x, dy = b.y - p.y, far = Math.hypot(dx, dy), need = p.r + r; if (far >= need || !far) continue; b.x = p.x + dx / far * need; b.y = p.y + dy / far * need; bounce(b, dx / far, dy / far, 0.6); b.vx += dx / far * 105; b.vy += dy / far * 105; p.hot = 1; shake = 1; win(100, p.x, p.y - 8); sfx.boing(bumpers.indexOf(p) * 3 + 2, 0.5); bits.add(OX + b.x * U, OY + b.y * U, p.colour, 7, U * 90, U * 0.8); }
    for (const l of lanes) if (!l.on && Math.abs(b.x - l.x) < 4 && Math.abs(b.y - l.y) < 3) { l.on = true; win(50, l.x, l.y); sfx.chime(lanes.indexOf(l) * 2 + 3, 0.3); if (lanes.every((k) => k.on)) { times = Math.min(6, times + 1); win(500, 46.75, 40, `×${times}`); sfx.party(); flash = 1; for (const k of lanes) k.on = false; } }
    for (const d of drops) if (!d.down && Math.abs(b.x - d.x) < r + 1 && Math.abs(b.y - d.y) < 4.6) { const n = d.side ? -1 : 1; b.x = d.x + n * (r + 1); bounce(b, n, 0, 0.5); d.down = 0.01; win(200, d.x + n * 8, d.y); sfx.clack(0.6); bits.add(OX + d.x * U, OY + d.y * U, "#eab021", 8, U * 70, U * 0.8);
      if (drops.every((k) => k.down)) { for (const k of drops) k.down = 0; win(3000, 46.75, 100, "Two more balls!"); sfx.party(); flash = 1; for (let k = 0; k < 2 && balls.length < 4; k++) balls.push({ x: 40 + k * 12, y: 14, vx: between(-30, 30), vy: 0, out: true, trail: [], still: 0 }); saver = 12; } }
    for (const f of flips) {
      const ax = Math.cos(f.turn) * f.way, ay = Math.sin(f.turn), t = clamp(((b.x - f.x) * ax + (b.y - f.y) * ay), 0, LONG), dx = b.x - f.x - ax * t, dy = b.y - f.y - ay * t, far = Math.hypot(dx, dy), need = r + 2 - t / LONG * 0.75; if (far >= need || !far) continue;
      b.x += dx / far * (need - far); b.y += dy / far * (need - far); const s = f.speed * t, hard = bounce(b, dx / far, dy / far, f.speed ? 0.25 : 0.3, -ay * f.way * s, ax * f.way * s); if (hard > 60) sfx.tock(3, 0.25);
    }
  }
  const press = (i, on) => { const f = flips[i]; if (f.on !== on) { f.on = on; if (on) sfx.clack(0.35); } };
  return {
    /** How it stands, for the tests. */
    now: () => ({ score, left, balls: balls.length, over, times }),
    frame(pen, dt, { mouse }) {
      clock += dt; const ready = waiting(), held = Boolean(mouse?.down) || keysDown.ArrowDown || keysDown[" "]; saver = Math.max(0, saver - dt); shake *= Math.exp(-dt * 9); flash *= Math.exp(-dt * 2);
      if (over) { over += dt; if (over > 6 && !mine) begin(); }
      if (ready) { if (!mine) { pull += dt * 0.9; if (pull > 0.95) { ready.vy = -between(238, 285); pull = 0; sfx.whoosh(0.5); } } else if (held) pull = Math.min(1, pull + dt * 1.1); else if (pull > 0) { ready.vy = -(150 + pull * 145); pull = 0; sfx.whoosh(0.5); } } else pull = 0;
      if (mine) { const at = mouse?.down && !ready ? (mouse.x < 0 ? 0 : 1) : -1; press(0, at === 0 || Boolean(keysDown.ArrowLeft)); press(1, at === 1 || Boolean(keysDown.ArrowRight)); }
      else flips.forEach((f, i) => { robot[i] -= dt; if (robot[i] < -0.12 && balls.some((b) => b.out && b.vy > -10 && b.y > 149 && b.y < 162 && (b.x - f.x) * f.way > 6 && (b.x - f.x) * f.way < LONG + 1)) robot[i] = 0.16; press(i, robot[i] > 0); });
      const n = 12, h = dt / n;
      for (let s = 0; s < n; s++) {
        for (const f of flips) { const was = f.turn; f.turn = f.on ? Math.max(-0.52, f.turn - 17 * h) : Math.min(0.5, f.turn + 9 * h); f.speed = (f.turn - was) / h; }
        for (const b of balls) step(b, h);
        for (let i = 0; i < balls.length; i++) for (let j = i + 1; j < balls.length; j++) { const a = balls[i], b = balls[j], dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); if (far >= r * 2 || !far) continue; const nx = dx / far, ny = dy / far, push = r - far / 2, into = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny; a.x -= nx * push; a.y -= ny * push; b.x += nx * push; b.y += ny * push; if (into < 0) { a.vx += into * nx * 0.9; a.vy += into * ny * 0.9; b.vx -= into * nx * 0.9; b.vy -= into * ny * 0.9; } }
      }
      for (const b of balls) { b.still = b.out && Math.hypot(b.vx, b.vy) < 7 && !(mine && flips.some((f) => f.on)) ? b.still + dt : 0; if (b.still > 2.5) { b.vx += between(-70, 70); b.vy -= 70; b.still = 0; } b.trail.push(OX + b.x * U, OY + b.y * U); if (b.trail.length > 22) b.trail.splice(0, 2); }
      const lost = balls.filter((b) => b.y > 186 || b.x < -9 || b.x > 109 || b.y < -9); balls = balls.filter((b) => !lost.includes(b));
      for (const b of lost) { if (saver > 0 && balls.length < 1) { serve(); win(0, 46.75, 165, "Saved"); saver = 0; sfx.chime(4); } else if (!balls.length && !over) { left--; sfx.thud(0.6); times = 1; if (left > 0) serve(); else { over = 0.01; if (score > best) { best = score; if (mine) keep("pinball", best); sfx.party(); } } } }
      // ------------------------------------------------ the picture
      const X = (x) => OX + x * U, Y = (y) => OY + y * U; pen.save(); pen.translate(between(-1, 1) * shake * U * 0.5, between(-1, 1) * shake * U * 0.5);
      const table = pen.createLinearGradient(0, Y(0), 0, Y(180)); table.addColorStop(0, "#23305a"); table.addColorStop(0.55, "#1f2444"); table.addColorStop(1, "#17182c"); pen.fillStyle = "#6b4a35"; plate(pen, X(-0.5), Y(-1.5), U * 101, U * 183, U * 6); pen.fill(); pen.fillStyle = table; pen.beginPath(); pen.moveTo(X(4), Y(180)); pen.lineTo(X(4), Y(48)); pen.arc(X(50.5), Y(48), U * 46.5, PI, 0); pen.lineTo(X(97), Y(180)); pen.closePath(); pen.fill();
      pen.save(); pen.clip(); pen.globalAlpha = 0.09 + flash * 0.25; pen.fillStyle = "#f3c969"; for (let k = 0; k < 12; k++) { const a = k * PI / 6 + clock * 0.05; pen.beginPath(); pen.moveTo(X(46.75), Y(100)); pen.lineTo(X(46.75) + Math.cos(a) * U * 130, Y(100) + Math.sin(a) * U * 130); pen.lineTo(X(46.75) + Math.cos(a + 0.26) * U * 130, Y(100) + Math.sin(a + 0.26) * U * 130); pen.fill(); } pen.restore();
      pen.textAlign = "center"; pen.textBaseline = "middle"; for (let k = 2; k <= 6; k++) { const x = X(46.75 + (k - 4) * 8), y = Y(116); pen.fillStyle = k <= times ? "#eab021" : "#ffffff1c"; disc(pen, x, y, U * 3.1); pen.fillStyle = k <= times ? "#2a2110" : "#ffffff55"; pen.font = `700 ${U * 2.9}px "Segoe UI", sans-serif`; pen.fillText(`×${k}`, x, y); }
      if (saver > 0 && balls.some((b) => b.out)) { pen.fillStyle = "#62b5e0"; pen.globalAlpha = saver < 3 ? 0.4 + 0.4 * Math.sin(clock * 14) : 0.8; pen.font = `700 ${U * 3.1}px "Segoe UI", sans-serif`; pen.fillText("BALL SAVED", X(46.75), Y(172)); pen.globalAlpha = 1; }
      for (const l of lanes) { pen.fillStyle = l.on ? "#f3c969" : "#ffffff22"; disc(pen, X(l.x), Y(l.y + 7), U * 1.9); }
      pen.lineCap = "round"; pen.lineJoin = "round"; for (const side of [(x) => x, (x) => 93.5 - x]) { const a = walls.filter((k) => k.sling)[side(0) ? 1 : 0]; a.hot *= Math.exp(-dt * 8); pen.fillStyle = a.hot > 0.1 ? "#f09aa6" : "#a05cb8"; pen.beginPath(); pen.moveTo(X(side(20.5)), Y(124)); pen.lineTo(X(side(20.5)), Y(139.5)); pen.lineTo(X(side(33)), Y(147.5)); pen.closePath(); pen.fill(); }
      const lines = (colour, wide, dy = 0) => { pen.strokeStyle = colour; pen.lineWidth = U * wide; pen.beginPath(); for (const a of walls) if (!a.gate) { pen.moveTo(X(a.a), Y(a.b + dy)); pen.lineTo(X(a.c), Y(a.d + dy)); } pen.stroke(); }; lines("#0005", 1.7, 0.9); lines("#8e99ad", 1.6); lines("#e3e8f0", 0.5, -0.3);
      pen.strokeStyle = "#62b5e0"; pen.lineWidth = U * 0.6; pen.beginPath(); pen.moveTo(X(97), Y(50)); pen.lineTo(X(89.5), Y(61)); pen.stroke();
      for (const d of drops) { const n = d.side ? -1 : 1; pen.fillStyle = d.down ? "#ffffff1a" : "#eab021"; plate(pen, X(d.x) - U * 0.9, Y(d.y - 4), U * 1.8, U * 8, U * 0.6); pen.fill(); pen.fillStyle = d.down ? "#f3c969" : "#ffffff22"; disc(pen, X(d.x + n * 6), Y(d.y), U * 1.2); }
      for (const p of bumpers) { p.hot *= Math.exp(-dt * 7); const R = U * (p.r + p.hot * 1.1); pen.fillStyle = "#0005"; disc(pen, X(p.x), Y(p.y + 1.6), R); if (p.hot > 0.05) { pen.globalAlpha = p.hot * 0.4; pen.fillStyle = p.colour; disc(pen, X(p.x), Y(p.y), R * 1.6); pen.globalAlpha = 1; } pen.fillStyle = "#eef0f4"; disc(pen, X(p.x), Y(p.y), R); ball(pen, X(p.x), Y(p.y), R * 0.76, p.colour); pen.fillStyle = "#fff"; pen.font = `700 ${U * 3.6}px "Segoe UI", sans-serif`; pen.fillText("100", X(p.x), Y(p.y)); }
      for (const f of flips) { const tx = f.x + Math.cos(f.turn) * f.way * LONG, ty = f.y + Math.sin(f.turn) * LONG; for (const [colour, a, b, dy] of [["#0005", 2, 1.25, 1], ["#d8412f", 2, 1.25, 0], ["#f3ead9", 1.2, 0.6, 0]]) { const nx = -Math.sin(f.turn), ny = Math.cos(f.turn) * f.way; pen.fillStyle = colour; pen.beginPath(); pen.moveTo(X(f.x + nx * a), Y(f.y + ny * a + dy)); pen.lineTo(X(tx + nx * b), Y(ty + ny * b + dy)); pen.lineTo(X(tx - nx * b), Y(ty - ny * b + dy)); pen.lineTo(X(f.x - nx * a), Y(f.y - ny * a + dy)); pen.fill(); disc(pen, X(f.x), Y(f.y + dy), U * a); disc(pen, X(tx), Y(ty + dy), U * b); } }
      const head = 175.5 + pull * 3; pen.strokeStyle = "#c9ced8"; pen.lineWidth = U * 0.7; pen.beginPath(); for (let k = 0; k <= 8; k++) pen.lineTo(X(k % 2 ? 91.6 : 94.9), Y(head + (180 - head) * k / 8)); pen.stroke(); pen.fillStyle = pull > 0 ? "#d8412f" : "#e3e8f0"; pen.fillRect(X(91), Y(head - 0.6), U * 4.5, U * 1.3);
      for (const b of balls) { const x = X(b.x), y = Y(b.y); streak(pen, b.trail, U * r, "#cfd8e6", 0.4); pen.fillStyle = "#0006"; disc(pen, x + U * 0.7, y + U, U * r); ball(pen, x, y, U * r, "#c3cbd8"); }
      bits.draw(pen, dt); notes = notes.filter((k) => (k.t += dt) < 1); for (const k of notes) { pen.globalAlpha = 1 - k.t; pen.fillStyle = "#fff"; pen.font = `700 ${U * (k.text.length > 5 ? 6 : 3.8)}px "Segoe UI", sans-serif`; pen.fillText(k.text, X(clamp(k.x, 12, 82)), Y(k.y - k.t * 9)); } pen.globalAlpha = 1;
      const line = (text, x, y, size, colour, weight = 600) => { pen.font = `${weight} ${size}px "Segoe UI", sans-serif`; pen.fillStyle = colour; pen.fillText(text, x, y); };
      if (over) { pen.fillStyle = "#0b0c14cc"; plate(pen, X(14), Y(84), U * 66, U * 34, U * 3); pen.fill(); line(score.toLocaleString("en"), X(47), Y(96), U * 9, "#f3c969", 700); line(score >= best ? "The best so far. Click to play again" : "Click to play again", X(47), Y(108), U * 3.6, "#e3e8f0"); }
      pen.restore();
      if (roomy) { const x = OX + U * 122; pen.textAlign = "left"; pen.textBaseline = "middle"; line("Score", x, Y(30), U * 5, "#8d9096"); line(score.toLocaleString("en"), x, Y(41), U * 11, "#eab021", 700); line(`Best ${best.toLocaleString("en")}`, x, Y(54), U * 5, "#8d9096"); for (let k = 0; k < 3; k++) { pen.globalAlpha = k < left ? 1 : 0.2; ball(pen, x + U * (4 + k * 10), Y(68), U * 3.4, "#c3cbd8"); } pen.globalAlpha = 1; if (!mine) line("Click to play", x, Y(84), U * 5, "#8d9096"); else if (ready) line("Hold, then let go", x, Y(84), U * 5, "#8d9096"); pen.textAlign = "center"; }
      else if (!over) { pen.textAlign = "center"; line(score.toLocaleString("en"), X(46.75), Y(14), U * 6, "#f3c969", 700); }
    },
    poke() { if (!mine || over > 0.6) { mine = true; if (over || score) begin(); pull = 0; } },
    /** Arrow keys, and the space bar for the plunger. Answers whether the key was used. */
    key(name, down) { if (!["ArrowLeft", "ArrowRight", "ArrowDown", " "].includes(name)) return false; if (down && (!mine || over > 0.6)) this.poke(); keysDown[name] = down; return true; },
  };
}

// ---------------------------------------------------------------- pegs to clear
const PEGS = { orange: "#e8872c", blue: "#4668d6", green: "#3f9b6c", purple: "#a05cb8" };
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
  const u = tall / 100, W = Math.min(w / u * 0.98, 150), r = 1.35, R = 1.95, G = 62, bits = sparks(), top = -46;
  let pegs, balls = [], left, score = 0, best = read("pegshooter", 0), level = 0, aim = PI / 2, clock = 0, mine = false, notes = [], clear = [], due = 0, rest = 1, state = "play", hits = 0, zoom = 0, look = 0;
  const alive = (kind) => pegs.filter((p) => !p.gone && !p.lit && (!kind || p.kind === kind)), times = () => { const n = alive("orange").length; return n > 15 ? 1 : n > 10 ? 2 : n > 6 ? 3 : n > 3 ? 5 : 10; };
  const violet = () => { for (const p of pegs) if (p.kind === "purple" && !p.lit) p.kind = "blue"; const p = any(alive("blue")); if (p) p.kind = "purple"; };
  function build() {
    pegs = []; LAYOUTS[level % LAYOUTS.length]((x, y) => { if (Math.abs(x) < W / 2 - 3 && y > -34 && y < 42 && pegs.every((p) => Math.hypot(p.x - x, p.y - y) > R * 2.1)) pegs.push({ x, y, kind: "blue", lit: 0, gone: 0, hot: 0 }); }, W);
    const mix = [...pegs].sort(() => Math.random() - 0.5); mix.slice(0, Math.min(25, Math.round(pegs.length * 0.36))).forEach((p) => { p.kind = "orange"; }); mix.slice(-2).forEach((p) => { p.kind = "green"; });
    balls = []; clear = []; left = 10; state = "play"; rest = 1; hits = 0; violet();
  }
  build();
  const say = (x, y, text, big = false) => { notes.push({ x, y, text, big, t: 0 }); if (notes.length > 16) notes.shift(); };
  const shoot = (a) => { left--; hits = 0; balls.push({ x: Math.cos(a) * 7, y: top + Math.sin(a) * 7, vx: Math.cos(a) * 74, vy: Math.sin(a) * 74, trail: [], still: 0 }); sfx.pop(0.7); sfx.whoosh(0.25); };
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
  const preview = (a) => { const b = { x: Math.cos(a) * 7, y: top + Math.sin(a) * 7, vx: Math.cos(a) * 74, vy: Math.sin(a) * 74 }, points = []; for (let k = 0; k < 130; k++) { b.vy += G / 60; b.x += b.vx / 60; b.y += b.vy / 60; if (Math.abs(b.x) > W / 2 - r) b.vx = -b.vx * 0.8; if (k % 3 === 0) points.push(b.x, b.y); if (b.y > 48 || pegs.some((p) => !p.gone && Math.hypot(p.x - b.x, p.y - b.y) < R + r)) break; } points.push(b.x, b.y); return points; };
  return {
    frame(pen, dt, { mouse }) {
      const last = state === "play" && alive("orange").length === 1 ? alive("orange")[0] : null, close = last && balls.some((b) => Math.hypot(b.x - last.x, b.y - last.y) < 13 && (last.x - b.x) * b.vx + (last.y - b.y) * b.vy > 0); zoom += ((close ? 1 : 0) - zoom) * Math.min(1, dt * 6); if (last) look = last; const slow = 1 - zoom * 0.8; clock += dt * slow;
      const free = !balls.length && !clear.length && state === "play" && left > 0; if (rest > 0) rest -= dt;
      if (mouse) { const a = Math.atan2(mouse.y / u - top, mouse.x / u); aim = clamp(a < -PI / 2 ? PI : a, 0.06, PI - 0.06); } else if (free && !mine) aim += (PI / 2 + Math.sin(clock * 0.9) * 1.1 - aim) * Math.min(1, dt * 3);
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
      if (score > best) { best = score; if (mine && !balls.length) keep("pegshooter", best); }
      pen.save(); if (zoom > 0.01 && look) { const z = 1 + zoom * 0.9; pen.scale(z, z); pen.translate(-look.x * u * zoom * 0.75, -look.y * u * zoom * 0.75); }
      const sky = pen.createLinearGradient(0, -tall / 2, 0, tall / 2); sky.addColorStop(0, "#26365c"); sky.addColorStop(1, "#171b30"); pen.fillStyle = sky; plate(pen, -W / 2 * u, -tall / 2, W * u, tall, u * 2); pen.fill();
      pen.save(); pen.clip(); pen.fillStyle = "#ffffff07"; for (let k = 0; k < 7; k++) disc(pen, Math.sin(k * 2.4 + level) * W * 0.42 * u, Math.cos(k * 1.7 + level) * 38 * u, u * (9 + k * 2.6)); pen.restore();
      if (free && rest < 0.6) { const way = preview(aim); pen.fillStyle = "#fff"; for (let k = 0; k < way.length; k += 2) { pen.globalAlpha = 0.65 * (1 - k / way.length * 0.7); disc(pen, way[k] * u, way[k + 1] * u, u * 0.42); } pen.globalAlpha = 1; }
      for (const p of pegs) { if (p.gone) { p.gone += dt * 5; if (p.gone > 1) { p.gone = 1; continue; } } p.hot *= Math.exp(-dt * 6); const size = u * R * (1 + p.hot * 0.22) * (p.gone ? 1 - p.gone : 1); if (p.lit || p.hot > 0.05) { pen.globalAlpha = 0.28; pen.fillStyle = PEGS[p.kind]; disc(pen, p.x * u, p.y * u, size * 1.75); pen.globalAlpha = 1; } ball(pen, p.x * u, p.y * u, size, PEGS[p.kind]); if (p.lit) { pen.globalAlpha = 0.55; pen.fillStyle = "#fff"; disc(pen, p.x * u, p.y * u, size * 0.78); pen.globalAlpha = 1; } }
      pegs = pegs.filter((p) => p.gone < 1);
      const cupPath = () => { pen.beginPath(); pen.moveTo((cup.x - cup.half) * u, (cup.y - 1.5) * u); pen.lineTo((cup.x - cup.half * 0.76) * u, 51 * u); pen.lineTo((cup.x + cup.half * 0.76) * u, 51 * u); pen.lineTo((cup.x + cup.half) * u, (cup.y - 1.5) * u); }; pen.fillStyle = "#0006"; cupPath(); pen.fill(); pen.lineJoin = pen.lineCap = "round"; pen.strokeStyle = "#eab021"; pen.lineWidth = u * 1.2; cupPath(); pen.stroke();
      for (const b of balls) { streak(pen, b.trail, u * r, "#dfe7f5", 0.45); ball(pen, b.x * u, b.y * u, u * r, "#d5dce8"); }
      pen.save(); pen.translate(0, top * u); pen.rotate(aim); pen.fillStyle = "#8b98b0"; plate(pen, 0, -u * 2.1, u * 7.2, u * 4.2, u); pen.fill(); pen.fillStyle = "#c9d2e2"; plate(pen, u * 5.6, -u * 2.5, u * 1.8, u * 5, u * 0.7); pen.fill(); pen.restore(); pen.fillStyle = "#59678a"; disc(pen, 0, top * u, u * 4.6); pen.fillStyle = "#fff"; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `700 ${u * 4}px "Segoe UI", sans-serif`; pen.fillText(String(left), 0, top * u + u * 0.2);
      bits.draw(pen, dt); notes = notes.filter((k) => (k.t += dt / (k.big ? 2 : 1)) < 1); for (const k of notes) { pen.globalAlpha = 1 - k.t ** 2; pen.fillStyle = k.big ? "#f3c969" : "#fff"; pen.font = `700 ${u * (k.big ? 5 : 2.8)}px "Segoe UI", sans-serif`; pen.fillText(k.text, k.x * u, (k.y - k.t * 6) * u); } pen.globalAlpha = 1; pen.restore();
      const line = (text, x, y, size, colour, side) => { pen.textAlign = side; pen.fillStyle = colour; pen.font = `600 ${u * size}px "Segoe UI", sans-serif`; pen.fillText(text, x * u, y * u); }; line(score.toLocaleString("en"), -W / 2 + 3, top + 1, 4.6, "#f3c969", "left"); line(`Best ${best.toLocaleString("en")}`, -W / 2 + 3, top + 6, 2.6, "#a9b2c6", "left"); const n2 = alive("orange").length; line(`${n2} orange left`, W / 2 - 3, top + 1, 3.2, "#e8a15c", "right"); line(`×${times()}`, W / 2 - 3, top + 6, 3.4, "#a9b2c6", "right");
      if (state === "lost") { pen.fillStyle = "#0b0c14cc"; plate(pen, -34 * u, -9 * u, 68 * u, 20 * u, u * 3); pen.fill(); line(`${n2} orange ${n2 === 1 ? "peg" : "pegs"} left`, 0, -2, 5.4, "#f3c969", "center"); line("Click to try again", 0, 5.5, 3.2, "#e3e8f0", "center"); }
    },
    poke(x, y) {
      if (!mine) { mine = true; score = 0; if (left < 10 || state !== "play") return build(); }
      if (state === "lost" && rest < 3.4) { score = 0; return build(); }
      if (balls.length || clear.length || state !== "play" || left <= 0) return;
      const a = Math.atan2(y / u - top, x / u); aim = clamp(a < -PI / 2 ? PI : a, 0.06, PI - 0.06); shoot(aim);
    },
  };
}

export const CLASSICS = {
  chess: { name: "Chess", hint: "You are white: drag a piece, or click it and then where it goes. It plays by itself until you do.", make: chessToy },
  corner: { name: "Corner logo", hint: "Will it hit the corner? Click for another one, or click a logo to nudge it. Hold to go faster.", make: logoToy },
  laser: { name: "Laser room", hint: "Rest the beam on each crystal until all are lit. Click to put down a mirror or turn one. Hold for a steady hand.", make: inked(laserToy) },
  pegshooter: { name: "Peg shooter", hint: "Aim and click. Clear the orange pegs with ten balls; the bucket gives one back, green makes three.", make: inked(pegShooterToy) },
  pinball: { name: "Pinball", hint: "Hold and let go to shoot. Left half, right half, or the arrow keys: the flippers.", make: inked(pinballToy) },
};
