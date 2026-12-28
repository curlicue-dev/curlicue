// The rules of chess and a small player. No page and no clock of its own, so it can also think in the background (chess_worker.js).
// The board has 120 squares, with a border of 7s round the 64: white is 1 to 6 (pawn, knight, bishop, rook, queen, king), black the same below zero.
const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", LETTERS = " pnbrqk";
const KNIGHT = [-21, -19, -12, -8, 8, 12, 19, 21], ROUND = [-11, -10, -9, -1, 1, 9, 10, 11], WAYS = { 3: [-11, -9, 9, 11], 4: [-10, -1, 1, 10], 5: ROUND };
export const squareOf = (name) => 21 + (8 - Number(name[1])) * 10 + name.charCodeAt(0) - 97, nameOf = (s) => String.fromCharCode(97 + s % 10 - 1) + (8 - Math.floor(s / 10) + 2);

export function setUp(fen = START) {
  const [rows, side, castle, ep, rest = "0"] = fen.split(" "), b = new Int8Array(120).fill(7);
  let s = 21;
  for (const c of rows) { if (c === "/") { s += 2; continue; } if (c >= "1" && c <= "8") { for (let k = 0; k < Number(c); k++) b[s++] = 0; continue; } const k = LETTERS.indexOf(c.toLowerCase()); b[s++] = c === c.toLowerCase() ? -k : k; }
  const g = { b, side: side === "w" ? 1 : -1, castle: [..."KQkq"].reduce((sum, c, i) => sum + (castle.includes(c) ? 1 << i : 0), 0), ep: ep === "-" ? 0 : squareOf(ep), rest: Number(rest), kings: [0, 0], before: [] };
  for (let i = 21; i < 99; i++) if (Math.abs(b[i]) === 6) g.kings[b[i] > 0 ? 0 : 1] = i;
  g.before.push(keyOf(g));
  return g;
}
export const keyOf = (g) => `${String.fromCharCode(...g.b.map((v) => v + 40))}${g.side}${g.castle}${g.ep}`;

/** Can side `by` take on square s? */
export function attacked(g, s, by) {
  const { b } = g;
  if (b[s + 9 * by] === by || b[s + 11 * by] === by) return true;
  for (const d of KNIGHT) if (b[s + d] === 2 * by) return true;
  for (const d of ROUND) {
    if (b[s + d] === 6 * by) return true;
    let at = s + d; while (b[at] === 0) at += d;
    const v = b[at] * by; if (v === 5 || v === (d === 1 || d === -1 || d === 10 || d === -10 ? 4 : 3)) return true;
  }
  return false;
}
export const inCheck = (g) => attacked(g, g.kings[g.side > 0 ? 0 : 1], -g.side);

/** Every move by the way the pieces go. A move is {from, to, piece, took, up, ep, castle}; whether the king is then safe is not looked at yet. */
function moves(g, onlyTakes = false) {
  const { b, side } = g, list = [], add = (from, to, more) => list.push({ from, to, piece: b[from], took: b[to], up: 0, ep: 0, castle: 0, ...more });
  for (let s = 21; s < 99; s++) {
    const v = b[s] * side; if (v <= 0 || b[s] === 7) continue;
    if (v === 1) {
      const on = s - 10 * side, last = side > 0 ? on < 29 : on > 90, go = (to, more) => { if (last) for (const up of [5, 2, 4, 3]) add(s, to, { up: up * side }); else add(s, to, more); };
      if (b[on] === 0 && (!onlyTakes || last)) { go(on); if (!onlyTakes && !last && Math.floor(s / 10) === (side > 0 ? 8 : 3) && b[on - 10 * side] === 0) add(s, on - 10 * side); }
      for (const to of [on - 1, on + 1]) if (b[to] !== 7 && b[to] * side < 0) go(to); else if (to === g.ep && g.ep) add(s, to, { ep: 1, took: -side });
    } else if (v === 2 || v === 6) {
      for (const d of v === 2 ? KNIGHT : ROUND) { const t = b[s + d]; if (t !== 7 && t * side <= 0 && (t || !onlyTakes)) add(s, s + d); }
      if (v === 6 && !onlyTakes) {
        const [short, long] = side > 0 ? [1, 2] : [4, 8];
        if (g.castle & short && !b[s + 1] && !b[s + 2] && !attacked(g, s, -side) && !attacked(g, s + 1, -side)) add(s, s + 2, { castle: 1 });
        if (g.castle & long && !b[s - 1] && !b[s - 2] && !b[s - 3] && !attacked(g, s, -side) && !attacked(g, s - 1, -side)) add(s, s - 2, { castle: 2 });
      }
    } else for (const d of WAYS[v]) { let to = s + d; while (b[to] === 0) { if (!onlyTakes) add(s, to); to += d; } if (b[to] !== 7 && b[to] * side < 0) add(s, to); }
  }
  return list;
}
const KEEPS = { 95: ~3, 98: ~1, 91: ~2, 25: ~12, 28: ~4, 21: ~8 };
/** Plays a move and answers with what undo() needs. */
export function play(g, m) {
  const { b, side } = g, was = [g.castle, g.ep, g.rest];
  b[m.from] = 0; b[m.to] = m.up || m.piece;
  if (m.ep) b[m.to + 10 * side] = 0;
  if (m.castle) { const [from, to] = m.castle === 1 ? [m.to + 1, m.to - 1] : [m.to - 2, m.to + 1]; b[to] = b[from]; b[from] = 0; }
  if (m.piece === 6 * side) g.kings[side > 0 ? 0 : 1] = m.to;
  if (g.castle) g.castle &= (KEEPS[m.from] ?? ~0) & (KEEPS[m.to] ?? ~0);
  g.ep = m.piece === side && Math.abs(m.to - m.from) === 20 ? (m.from + m.to) / 2 : 0;
  g.rest = m.took || m.piece === side ? 0 : g.rest + 1;
  g.side = -side;
  return was;
}
export function undo(g, m, was) {
  const { b } = g, side = g.side = -g.side;
  b[m.from] = m.piece; b[m.to] = m.ep ? 0 : m.took;
  if (m.ep) b[m.to + 10 * side] = -side;
  if (m.castle) { const [from, to] = m.castle === 1 ? [m.to + 1, m.to - 1] : [m.to - 2, m.to + 1]; b[from] = b[to]; b[to] = 0; }
  if (m.piece === 6 * side) g.kings[side > 0 ? 0 : 1] = m.from;
  [g.castle, g.ep, g.rest] = was;
}
const safe = (g) => !attacked(g, g.kings[g.side > 0 ? 1 : 0], g.side);      // after a move: is the king of the one who moved safe?
export function legal(g) { return moves(g).filter((m) => { const was = play(g, m), fine = safe(g); undo(g, m, was); return fine; }); }
/** Counts all games of so many moves. The right numbers are known, so this shows whether the rules are right. */
export function count(g, deep) { let n = 0; for (const m of legal(g)) { if (deep < 2) { n++; continue; } const was = play(g, m); n += count(g, deep - 1); undo(g, m, was); } return n; }
/** How it stands: "" while it goes on, or "mate", "stalemate", "repeated", "fifty", "material". */
export function ended(g) {
  if (!legal(g).length) return inCheck(g) ? "mate" : "stalemate";
  if (g.rest >= 100) return "fifty";
  const now = keyOf(g); if (g.before.filter((k) => k === now).length > 2) return "repeated";
  const left = [...g.b].filter((v) => v && v !== 7 && Math.abs(v) !== 6).map(Math.abs);
  return !left.length || (left.length === 1 && (left[0] === 2 || left[0] === 3)) ? "material" : "";
}

// ---------------------------------------------------------------- the player
const WORTH = [0, 100, 320, 330, 500, 900, 0];
// What a square is worth to each piece, seen from white, in hundredths of a pawn
const PLACES = [null,
  "0 0 0 0 0 0 0 0 50 50 50 50 50 50 50 50 10 10 20 30 30 20 10 10 5 5 10 25 25 10 5 5 0 0 0 20 20 0 0 0 5 -5 -10 0 0 -10 -5 5 5 10 10 -20 -20 10 10 5 0 0 0 0 0 0 0 0",
  "-50 -40 -30 -30 -30 -30 -40 -50 -40 -20 0 0 0 0 -20 -40 -30 0 10 15 15 10 0 -30 -30 5 15 20 20 15 5 -30 -30 0 15 20 20 15 0 -30 -30 5 10 15 15 10 5 -30 -40 -20 0 5 5 0 -20 -40 -50 -40 -30 -30 -30 -30 -40 -50",
  "-20 -10 -10 -10 -10 -10 -10 -20 -10 0 0 0 0 0 0 -10 -10 0 5 10 10 5 0 -10 -10 5 5 10 10 5 5 -10 -10 0 10 10 10 10 0 -10 -10 10 10 10 10 10 10 -10 -10 5 0 0 0 0 5 -10 -20 -10 -10 -10 -10 -10 -10 -20",
  "0 0 0 0 0 0 0 0 5 10 10 10 10 10 10 5 -5 0 0 0 0 0 0 -5 -5 0 0 0 0 0 0 -5 -5 0 0 0 0 0 0 -5 -5 0 0 0 0 0 0 -5 -5 0 0 0 0 0 0 -5 0 0 0 5 5 0 0 0",
  "-20 -10 -10 -5 -5 -10 -10 -20 -10 0 0 0 0 0 0 -10 -10 0 5 5 5 5 0 -10 -5 0 5 5 5 5 0 -5 0 0 5 5 5 5 0 -5 -10 5 5 5 5 5 0 -10 -10 0 5 0 0 0 0 -10 -20 -10 -10 -5 -5 -10 -10 -20",
  "-30 -40 -40 -50 -50 -40 -40 -30 -30 -40 -40 -50 -50 -40 -40 -30 -30 -40 -40 -50 -50 -40 -40 -30 -30 -40 -40 -50 -50 -40 -40 -30 -20 -30 -30 -40 -40 -30 -30 -20 -10 -20 -20 -20 -20 -20 -20 -10 20 20 0 0 0 0 20 20 20 30 10 0 0 10 30 20"].map((t) => t && t.split(" ").map(Number));
const ENDING = Array.from({ length: 64 }, (_, i) => 30 - 10 * Math.round(Math.abs(i % 8 - 3.5) + Math.abs((i >> 3) - 3.5)));      // with few pieces left the king belongs in the middle
export function worth(g) {
  let sum = 0, heavy = 0; const { b } = g;
  for (let s = 21; s < 99; s++) { const v = b[s]; if (!v || v === 7) continue; const k = v < 0 ? -v : v, row = (s / 10 | 0) - 2, col = s % 10 - 1; if (k > 1 && k < 6) heavy += WORTH[k]; if (k === 6) continue; const at = WORTH[k] + PLACES[k][(v > 0 ? row : 7 - row) * 8 + col]; sum += v > 0 ? at : -at; }
  for (const [i, s] of g.kings.entries()) { const row = (s / 10 | 0) - 2, at = (i ? 7 - row : row) * 8 + s % 10 - 1; sum += (heavy < 2600 ? ENDING[at] : PLACES[6][at]) * (i ? -1 : 1); }
  return sum * g.side;
}
export const LEVELS = [{ name: "Easy", deep: 1, time: 200, slips: 130 }, { name: "Medium", deep: 3, time: 900, slips: 25 }, { name: "Hard", deep: 30, time: 2200, slips: 0 }];
const MATE = 30000;
/** The move that it finds best. Looks one step further each time, until the time is up. */
export function think(g, level = LEVELS[1], now = () => performance.now()) {
  const end = now() + level.time, killers = []; let seen = 0;
  const late = {}, sorted = (list, ply) => { for (const m of list) m.rank = m.took ? 10000 + WORTH[Math.abs(m.took)] * 10 - WORTH[Math.abs(m.piece)] : m.up ? 9000 : killers[ply] === m.from * 128 + m.to ? 8000 : 0; return list.sort((a, b) => b.rank - a.rank); };
  const check = () => { if ((++seen & 1023) === 0 && now() > end) throw late; };
  const quiet = (low, high, left) => {
    check(); const stand = worth(g); if (stand >= high || !left) return stand; if (stand > low) low = stand;
    for (const m of sorted(moves(g, true), 99)) { if (stand + WORTH[Math.abs(m.took)] + (m.up ? 800 : 0) + 200 < low) continue; const was = play(g, m); let v; try { if (!safe(g)) continue; v = -quiet(-high, -low, left - 1); } finally { undo(g, m, was); } if (v >= high) return v; if (v > low) low = v; }
    return low;
  };
  const look = (deep, low, high, ply) => {
    check(); if (g.rest >= 100) return 0;
    const danger = inCheck(g); if (danger && ply < 24) deep++;
    if (deep <= 0) return quiet(low, high, 8);
    let any = false;
    for (const m of sorted(moves(g), ply)) {
      const was = play(g, m); let v;
      try { if (!safe(g)) continue; v = any ? -look(deep - 1, -low - 1, -low, ply + 1) : -look(deep - 1, -high, -low, ply + 1); if (any && v > low && v < high) v = -look(deep - 1, -high, -low, ply + 1); } finally { undo(g, m, was); }
      any = true;
      if (v >= high) { if (!m.took) killers[ply] = m.from * 128 + m.to; return v; }
      if (v > low) low = v;
    }
    return any ? low : danger ? ply - MATE : 0;
  };
  let list = legal(g).map((m) => ({ ...m, slip: (Math.random() - 0.5) * 2 * level.slips, v: 0 })), best = list[0]; if (list.length < 2) return best || null;
  list = sorted(list, 0);
  try {
    for (let deep = 1; deep <= level.deep; deep++) {
      let top = -Infinity, first = null;
      for (const m of list) {
        const was = play(g, m), again = g.before.filter((k) => k === keyOf(g)).length; let v;
        try { v = again > 1 ? 0 : -look(deep - 1, -Infinity, level.slips ? Infinity : -top, 1) - (again ? 15 : 0); } finally { undo(g, m, was); }
        m.v = v + m.slip; if (m.v > top) { top = m.v; first = m; }
      }
      best = first; list.sort((a, b) => b.v - a.v);
      if (Math.abs(top) > MATE - 100) break;
    }
  } catch (error) { if (error !== late) throw error; }
  return best;
}
