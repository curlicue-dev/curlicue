// Two things for the table: patience, which plays itself until you take over and ends with the bouncing cards, and dice to throw.
import { any, between, disc, scores } from "./toybox.js";
import { sfx } from "./sound.js";
import { banner, buttons } from "./card_toys.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif';
export const plate = (pen, x, y, w, h, r) => { pen.beginPath(); pen.roundRect(x, y, w, h, r); };
export const sheet = (w, h, sharp, paint) => { const c = document.createElement("canvas"); c.width = Math.max(1, Math.ceil(w * sharp)); c.height = Math.max(1, Math.ceil(h * sharp)); const p = c.getContext("2d"); p.scale(sharp, sharp); paint(p); return c; };

// ---------------------------------------------------------------- patience
const SIGNS = ["♠", "♥", "♣", "♦"], RANKS = ["", "A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"], RED = "#b5342b", INK = "#24221f";
const red = (c) => c.suit % 2 === 1;
// Where the signs stand on a card, from the left and from the top, in parts of the inner field
const PIPS = { 1: [[1, 2]], 2: [[1, 0], [1, 4]], 3: [[1, 0], [1, 2], [1, 4]], 4: [[0, 0], [2, 0], [0, 4], [2, 4]], 5: [[0, 0], [2, 0], [1, 2], [0, 4], [2, 4]], 6: [[0, 0], [2, 0], [0, 2], [2, 2], [0, 4], [2, 4]], 7: [[0, 0], [2, 0], [1, 1], [0, 2], [2, 2], [0, 4], [2, 4]], 8: [[0, 0], [2, 0], [1, 1], [0, 2], [2, 2], [1, 3], [0, 4], [2, 4]], 9: [[0, 0], [2, 0], [0, 1.33], [2, 1.33], [1, 2], [0, 2.67], [2, 2.67], [0, 4], [2, 4]], 10: [[0, 0], [2, 0], [1, 0.67], [0, 1.33], [2, 1.33], [0, 2.67], [2, 2.67], [1, 3.33], [0, 4], [2, 4]] };

/** Paints playing cards of one size, each only once. The answer takes { suit, rank }, or nothing for the back. */
export function cardLooks(cw, ch, sharp) {
  const looks = new Map();
  return function look(c) {
    const key = c ? `${c.suit}-${c.rank}` : "back"; let made = looks.get(key); if (made) return made;
    made = sheet(cw + 2, ch + 2, sharp, (p) => {
      p.translate(1, 1); const R = cw * 0.075; p.fillStyle = "#fbf8f0"; plate(p, 0, 0, cw, ch, R); p.fill(); p.strokeStyle = "#0000004d"; p.lineWidth = Math.max(0.6, cw * 0.009); p.stroke(); p.textAlign = "center"; p.textBaseline = "middle";
      if (!c) { const m = cw * 0.065; plate(p, m, m, cw - m * 2, ch - m * 2, R * 0.6); p.fillStyle = "#8f3a2e"; p.fill(); p.save(); p.clip(); p.strokeStyle = "#e8c9a4"; p.lineWidth = cw * 0.022; for (let y = 0; y < 7; y++) for (let x = 0; x < 5; x++) { const cx = m + (x + 0.5 + (y % 2 ? 0.5 : 0)) * cw * 0.2, cy = m + (y + 0.5) * ch * 0.137; p.beginPath(); for (let k = 0; k <= 26; k++) { const v = k / 26, a = v * 9.4 + PI, r = v * cw * 0.078; p.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); } p.stroke(); } p.restore(); plate(p, m * 1.6, m * 1.6, cw - m * 3.2, ch - m * 3.2, R * 0.4); p.stroke(); return; }
      const colour = red(c) ? RED : INK, sign = SIGNS[c.suit] + "\uFE0E", put = (size, x, y, text = sign) => { p.font = `${text === sign ? "" : "700 "}${size}px ${text === sign ? '"Segoe UI Symbol"' : SERIF}`; p.fillText(text, x, y); }; p.fillStyle = colour;
      const corner = () => { put(cw * 0.235, cw * 0.14, ch * 0.09, RANKS[c.rank]); put(cw * 0.2, cw * 0.14, ch * 0.225); }; const both = (paint) => { paint(); p.save(); p.translate(cw, ch); p.rotate(PI); paint(); p.restore(); }; both(corner);
      if (c.rank < 11) { const size = c.rank === 1 ? cw * 0.62 : cw * 0.25; for (const [x, y] of PIPS[c.rank]) { const px = cw * (0.32 + x * 0.18), py = ch * (0.17 + y * 0.165); if (y > 2) { p.save(); p.translate(px, py); p.rotate(PI); put(size, 0, 0); p.restore(); } else put(size, px, py); } return; }
      // the court: two halves, one upside down, with a crown, a coronet or a feather
      const x = cw * 0.27, y = ch * 0.1, W = cw * 0.46, H = ch * 0.8, dye = red(c) ? ["#b5342b", "#e3b04b"] : ["#33506b", "#d3a13f"]; plate(p, x, y, W, H, cw * 0.02); p.fillStyle = "#f3ead3"; p.fill();
      both(() => { p.save(); p.beginPath(); p.moveTo(x, y); p.lineTo(x + W, y); p.lineTo(x + W, y + H * 0.42); p.lineTo(x, y + H * 0.58); p.clip(); const m = x + W / 2, f = y + H * 0.27; p.fillStyle = dye[0]; p.beginPath(); p.moveTo(x, y + H * 0.62); p.quadraticCurveTo(x, y + H * 0.4, m, y + H * 0.38); p.quadraticCurveTo(x + W, y + H * 0.4, x + W, y + H * 0.62); p.fill(); p.fillStyle = dye[1]; p.beginPath(); p.moveTo(m - W * 0.13, y + H * 0.385); p.lineTo(m, y + H * 0.52); p.lineTo(m + W * 0.13, y + H * 0.385); p.fill();
        p.fillStyle = c.rank === 11 ? "#7a4a2a" : c.rank === 12 ? "#c98b3c" : "#6d6258"; p.beginPath(); p.ellipse(m, f, W * 0.27, H * 0.125, 0, 0, 7); p.fill(); p.fillRect(m - W * 0.27, f, W * 0.54, H * (c.rank === 12 ? 0.12 : 0.06)); p.fillStyle = "#f5d9bb"; p.beginPath(); p.ellipse(m, f + H * 0.015, W * 0.185, H * 0.1, 0, 0, 7); p.fill(); if (c.rank === 13) { p.fillStyle = "#6d6258"; p.beginPath(); p.ellipse(m, f + H * 0.075, W * 0.17, H * 0.065, 0, 0, PI); p.fill(); }
        p.fillStyle = INK; for (const s of [-1, 1]) disc(p, m + s * W * 0.075, f + H * 0.005, cw * 0.011); p.strokeStyle = "#a8543c"; p.lineWidth = cw * 0.011; p.beginPath(); p.arc(m, f + H * 0.04, W * 0.05, 0.3, 2.8); p.stroke();
        p.fillStyle = dye[1]; const b = f - H * 0.085; if (c.rank === 11) { p.fillStyle = dye[0]; p.beginPath(); p.ellipse(m, b, W * 0.31, H * 0.042, -0.1, 0, 7); p.fill(); p.fillStyle = dye[1]; p.beginPath(); p.ellipse(m + W * 0.24, b - H * 0.045, W * 0.055, H * 0.085, 0.6, 0, 7); p.fill(); } else { const n = c.rank === 13 ? 3 : 5, high = c.rank === 13 ? 0.105 : 0.07; p.beginPath(); p.moveTo(m - W * 0.28, b + H * 0.02); for (let k = 0; k <= n * 2; k++) p.lineTo(m + W * (-0.3 + k / (n * 2) * 0.6), b - H * (k % 2 ? 0.01 : high)); p.lineTo(m + W * 0.28, b + H * 0.02); p.fill(); p.fillStyle = dye[0]; for (let k = 0; k <= n; k++) disc(p, m + W * (-0.3 + k / n * 0.6), b - H * high, cw * 0.017); } p.restore(); });
      p.strokeStyle = colour; p.lineWidth = Math.max(0.7, cw * 0.011); plate(p, x, y, W, H, cw * 0.02); p.stroke(); p.fillStyle = colour; both(() => put(cw * 0.15, x + W * 0.19, y + H * 0.085));
    }); looks.set(key, made); return made;
  };
}

/** Deals cards and looks for a way to win by simple rules. Answers the deal and all the moves, or null. */
function attempt() {
  const cards = Array.from({ length: 52 }, (_, i) => ({ suit: i % 4, rank: 1 + Math.floor(i / 4) }));
  for (let i = 51; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [cards[i], cards[j]] = [cards[j], cards[i]]; }
  const piles = [], open = Array(7).fill(1), stock = [...cards], waste = [], done = [0, 0, 0, 0], moves = []; for (let i = 0; i < 7; i++) piles.push(stock.splice(0, i + 1)); const deal = { piles: piles.map((p) => [...p]), stock: [...stock] };
  const last = (list) => list[list.length - 1], fits = (c, i) => { const under = last(piles[i]); return under ? red(under) !== red(c) && under.rank === c.rank + 1 : c.rank === 13; }, safe = (c) => done[c.suit] === c.rank - 1 && c.rank <= Math.min(...[0, 1, 2, 3].filter((s) => s % 2 !== c.suit % 2).map((s) => done[s])) + 2;
  const turn = (i) => { if (piles[i].length && !open[i]) open[i] = 1; }, up = (from, c) => { done[c.suit]++; if (from === "waste") waste.pop(); else { piles[from].pop(); open[from]--; turn(from); } moves.push({ from, to: "up", n: 1 }); };
  let idle = 0;
  for (let k = 0; k < 900; k++) {
    if (done.every((d) => d === 13)) return { deal, moves };
    const ready = (c, all) => c && done[c.suit] === c.rank - 1 && (all || safe(c)); let found = false;
    for (let i = 0; i < 7 && !found; i++) if (ready(last(piles[i]))) { up(i, last(piles[i])); found = true; }
    if (!found && ready(last(waste))) { up("waste", last(waste)); found = true; }
    // a run that uncovers a card, the pile with the most hidden ones first
    if (!found) for (const i of [0, 1, 2, 3, 4, 5, 6].sort((a, b) => (piles[b].length - open[b]) - (piles[a].length - open[a]))) { const hidden = piles[i].length - open[i]; if (!piles[i].length || (!hidden && (piles[i][0].rank === 13 || !waste.concat(stock).some((c) => c.rank === 13)))) continue; const head = piles[i][hidden], j = piles.findIndex((_, x) => x !== i && fits(head, x) && (head.rank < 13 || hidden)); if (j < 0) continue; const n = open[i]; piles[j].push(...piles[i].splice(hidden)); open[j] += n; open[i] = 0; turn(i); moves.push({ from: i, to: j, n }); found = true; break; }
    if (!found && waste.length) { const c = last(waste), j = piles.findIndex((_, x) => fits(c, x)); if (j >= 0) { waste.pop(); piles[j].push(c); open[j]++; moves.push({ from: "waste", to: j, n: 1 }); found = true; } }
    if (found) { idle = 0; continue; }
    if (idle > stock.length + waste.length + 1) { let any = false; for (let i = 0; i < 7 && !any; i++) if (ready(last(piles[i]), true)) { up(i, last(piles[i])); any = true; } if (!any && ready(last(waste), true)) { up("waste", last(waste)); any = true; } if (!any) return null; idle = 0; continue; }
    if (stock.length) { waste.push(stock.pop()); moves.push({ from: "stock", to: "waste", n: 1 }); } else if (waste.length) { stock.push(...waste.reverse()); waste.length = 0; moves.push({ from: "waste", to: "stock", n: stock.length }); } else return null; idle++;
  }
  return null;
}
export function winnable() { for (;;) { const game = attempt(); if (game) return game; } }

/** Patience with a deal that can be won. It plays by itself until somebody clicks: then that person gets a new deal. Cards are pulled, or clicked to go where they fit. At the end the cards jump off their piles and leave their tracks, like in the old days. */
function patienceToy(w, tall) {
  const cw = Math.min(w / 9.2, tall / 5.6), ch = cw * 1.42, gap = Math.min(cw * 0.26, (w - cw * 7) / 8), left = -(cw * 7 + gap * 6) / 2, top = -tall / 2 + Math.max(tall * 0.035, 8), sharp = Math.min(2, Math.max(1, 1000 / tall));
  const spotX = (i) => left + i * (cw + gap), second = top + ch + Math.max(tall * 0.045, 9);
  const look = cardLooks(cw, ch, sharp);
  const cloth = sheet(w, tall, Math.min(1.5, sharp), (p) => { p.fillStyle = "#2f5a49"; p.fillRect(0, 0, w, tall); for (let k = 0; k < w * tall / 26; k++) { p.fillStyle = k % 2 ? "#ffffff0a" : "#0000000d"; p.fillRect(Math.random() * w, Math.random() * tall, 1.3, 1.3); } const g = p.createRadialGradient(w / 2, tall * 0.42, tall * 0.25, w / 2, tall / 2, Math.hypot(w, tall) * 0.58); g.addColorStop(0, "#ffffff12"); g.addColorStop(1, "#00000059"); p.fillStyle = g; p.fillRect(0, 0, w, tall); });
  const tracks = sheet(w, tall, Math.min(1.5, sharp), () => {}), brush = tracks.getContext("2d"), TS = tracks.width / w;
  let game, cards, step, wait, state, fly = [], order = [], due = 0, ended = 0, time = 0, count = 0, height = 0, mine = false, held = null, past = [], hint = null, note = null, row = 0, ending = false;
  const z = clamp(cw * 0.2, 11, 19), bar = z * 3, keys = buttons(z), record = scores("patience"), here = { x: 0, y: 0 };
  function begin() {
    held = hint = note = null; past = []; ending = false; game = winnable(); cards = []; step = 0; wait = 0.5; state = "deal"; fly = []; ended = 0; height = 0; brush.setTransform(1, 0, 0, 1, 0, 0); brush.clearRect(0, 0, tracks.width, tracks.height);
    const add = (c, place, up, late) => { const o = { ...c, up, flip: up ? 1 : 0, x: spotX(0), y: top, late, z: 0, place }; cards.push(o); return o; }, piles = game.deal.piles.map(() => []); let n = 0;
    for (let row = 0; row < 7; row++) for (let i = row; i < 7; i++) piles[i].push(add(game.deal.piles[i][row], i, i === row, 0.25 + n++ * 0.045));
    game.piles = piles; game.stock = game.deal.stock.map((c) => add(c, "stock", false, 0)); game.waste = []; game.done = [[], [], [], []]; wait = 0.25 + n * 0.045 + 0.7;
  }
  begin();
  const upNow = (c) => { if (c && !c.up) { c.up = true; sfx.tick(5, 0.14); } };
  function act(m) {
    count++; const list = m.from === "stock" ? game.stock : m.from === "waste" ? game.waste : typeof m.from === "string" ? game.done[+m.from[1]] : game.piles[m.from];
    if (m.from === "waste" && m.to === "stock") { game.stock.push(...game.waste.splice(0).reverse()); game.stock.forEach((c, k) => { c.up = false; c.z = ++height; c.late = Math.min(0.25, (game.stock.length - k) * 0.008); }); sfx.whoosh(0.2); return 0.5; }
    const moved = list.splice(-m.n); for (const c of moved) c.z = ++height; if (m.to === "waste") { moved[0].up = true; game.waste.push(...moved); sfx.tick(3, 0.16); return 0.2; }
    if (m.to === "up") { game.done[moved[0].suit].push(...moved); sfx.tock(2 + moved[0].rank % 12, 0.24); } else { game.piles[m.to].push(...moved); sfx.clack(0.22); } if (typeof m.from === "number") upNow(list[list.length - 1]); return m.to === "up" ? 0.27 : 0.4;
  }
  function aims() {
    game.stock.forEach((c, k) => { c.tx = spotX(0) - Math.min(3, k / 8) * cw * 0.012; c.ty = top - Math.min(3, k / 8) * cw * 0.012; }); game.waste.forEach((c, k) => { c.tx = spotX(1) + Math.max(0, k - Math.max(0, game.waste.length - 3)) * cw * 0.2; c.ty = top; }); game.done.forEach((pile, s) => pile.forEach((c) => { c.tx = spotX(3 + s); c.ty = top; }));
    const room = tall / 2 - (mine ? bar : tall * 0.03) - second - ch; for (const [i, pile] of game.piles.entries()) { const shut = pile.filter((c) => !c.up).length, need = shut * 0.15 + (pile.length - shut) * 0.3, squeeze = Math.min(1, room / (need * ch || 1)); let y = second; for (const c of pile) { c.tx = spotX(i); c.ty = y; y += ch * (c.up ? 0.3 : 0.15) * squeeze; } }
  }
  const draw = (pen, c, x, y, lift = 0) => { const face = Math.abs(c.flip * 2 - 1), W = cw * Math.max(0.03, face); if (lift > 0.01) { pen.fillStyle = `rgba(0,0,0,${0.22 * Math.min(1, lift)})`; plate(pen, x + cw * 0.05 * lift, y + cw * 0.08 * lift, cw, ch, cw * 0.08); pen.fill(); } pen.drawImage(look(c.flip > 0.5 ? c : null), x + (cw - W) / 2 - 1, y - 1 - lift * cw * 0.03, W + 2, ch + 2); };
  const launch = () => { const c = order.shift(); if (!c) return; c.gone = true; const far = between(0.28, 0.95) * cw * 3.4 * (Math.random() < 0.72 ? -1 : 1); fly.push({ c, x: c.x, y: c.y, vx: far, vy: between(-1.6, 0.4) * ch }); sfx.pop(0.8 + c.rank / 16); };
  // ---- played by hand. A place is a pile (0 to 6), "stock", "waste", or "d0" to "d3" for the four piles at the top
  const last = (list) => list[list.length - 1], listOf = (from) => (from === "waste" ? game.waste : typeof from === "string" ? game.done[+from[1]] : game.piles[from]);
  const onPile = (c, i) => { const under = last(game.piles[i]); return under ? under.up && red(under) !== red(c) && under.rank === c.rank + 1 : c.rank === 13; }, onDone = (c) => game.done[c.suit].length === c.rank - 1;
  const remember = () => { past.push({ piles: game.piles.map((p) => [...p]), stock: [...game.stock], waste: [...game.waste], done: game.done.map((d) => [...d]), up: new Set(cards.filter((c) => c.up)) }); if (past.length > 400) past.shift(); };
  function undo() { const b = past.pop(); if (!b) return; for (const c of cards) { if (c.up !== b.up.has(c)) c.z = ++height; c.up = b.up.has(c); } Object.assign(game, { piles: b.piles, stock: b.stock, waste: b.waste, done: b.done }); held = hint = note = null; sfx.whoosh(0.16); }
  function go(m) { remember(); hint = note = null; wait = act(m) * 0.5; }
  const deal = () => { if (game.stock.length) go({ from: "stock", to: "waste", n: 1 }); else if (game.waste.length) go({ from: "waste", to: "stock", n: game.waste.length }); };
  /** What lies under the mouse: a place, and how many cards from there on. */
  function under(x, y) {
    if (y >= top && y <= top + ch) { if (x >= spotX(0) && x <= spotX(0) + cw) return { from: "stock" }; const w0 = last(game.waste); if (w0 ? x >= w0.tx && x <= w0.tx + cw : false) return { from: "waste", n: 1 }; for (let s = 0; s < 4; s++) if (x >= spotX(3 + s) && x <= spotX(3 + s) + cw && game.done[s].length) return { from: `d${s}`, n: 1 }; }
    for (let i = 0; i < 7; i++) { const pile = game.piles[i]; if (x < spotX(i) || x > spotX(i) + cw) continue; for (let k = pile.length - 1; k >= 0; k--) if (y >= pile[k].ty && y <= pile[k].ty + ch) return pile[k].up ? { from: i, n: pile.length - k } : null; }
    return null;
  }
  /** Where a card goes by itself: to the top, else to the pile where it does most good. */
  function best(from, n) {
    const list = listOf(from), c = list[list.length - n]; if (n === 1 && typeof from !== "string" || from === "waste") if (onDone(c)) return "up"; if (typeof from === "string" && from[0] === "d") return -1;
    const fits = [0, 1, 2, 3, 4, 5, 6].filter((i) => i !== from && onPile(c, i) && !(c.rank === 13 && n === list.length && typeof from === "number")); return fits.length ? fits[0] : -1;
  }
  /** One move that helps, or null: to the top, a run that uncovers a card, one from the open cards, or the next from the stack. */
  function help() {
    for (let i = 0; i < 7; i++) { const c = last(game.piles[i]); if (c && onDone(c)) return { from: i, to: "up", n: 1 }; } const w0 = last(game.waste); if (w0 && onDone(w0)) return { from: "waste", to: "up", n: 1 };
    const kings = [...game.stock, ...game.waste, ...game.piles.flatMap((p) => p.filter((c, k) => k && c.up))].some((c) => c.rank === 13);
    for (let i = 0; i < 7; i++) { const pile = game.piles[i], k = pile.findIndex((c) => c.up); if (k < 0 || (!k && (pile[0].rank === 13 || !kings))) continue; const to = game.piles.findIndex((_, j) => j !== i && onPile(pile[k], j)); if (to >= 0) return { from: i, to, n: pile.length - k }; }
    if (w0) { const to = game.piles.findIndex((_, j) => onPile(w0, j)); if (to >= 0) return { from: "waste", to, n: 1 }; }
    for (let i = 0; i < 7; i++) { const pile = game.piles[i]; for (let k = 1; k < pile.length; k++) if (pile[k - 1].up && onDone(pile[k - 1])) { const to = game.piles.findIndex((_, j) => j !== i && onPile(pile[k], j)); if (to >= 0) return { from: i, to, n: pile.length - k }; } }
    return [...game.stock, ...game.waste].some((c) => onDone(c) || game.piles.some((_, j) => onPile(c, j))) ? { from: "stock" } : null;
  }
  function drop() {
    const { from, n, moved, list } = held, c = list[0]; held = null; if (!moved) { const to = best(from, n); if (to === -1) return sfx.tick(0, 0.12); return go({ from, to, n }); }
    const mx = c.x + cw / 2, my = c.y + ch / 2; if (my < top + ch * 1.25 && mx > spotX(3) - cw * 0.5 && n === 1 && onDone(c) && !(typeof from === "string" && from[0] === "d")) return go({ from, to: "up", n });
    const near = [0, 1, 2, 3, 4, 5, 6].filter((i) => i !== from && Math.abs(spotX(i) + cw / 2 - mx) < cw * 0.85 && my > second && onPile(c, i)).sort((a, b) => Math.abs(spotX(a) + cw / 2 - mx) - Math.abs(spotX(b) + cw / 2 - mx)); if (near.length) go({ from, to: near[0], n }); else sfx.tick(0, 0.12);
  }
  /** Every card is open: the rest goes up by itself. */
  function finish() { for (const from of [0, 1, 2, 3, 4, 5, 6, "waste"]) { const c = last(listOf(from)); if (c && onDone(c)) return act({ from, to: "up", n: 1 }) * 0.5; } return game.stock.length ? act({ from: "stock", to: "waste", n: 1 }) * 0.3 : act({ from: "waste", to: "stock", n: game.waste.length }) * 0.3; }
  const win = () => { state = "fly"; due = 0.6; order = []; held = hint = note = null; for (let r = 13; r > 0; r--) for (let s = 0; s < 4; s++) order.push(game.done[s][r - 1]); sfx.party(); if (mine) record.offer(++row); };
  return {
    /** How it stands, for the tests. */
    now: () => ({ mine, past: past.length, row, ending, note: note?.text || "", hint, help: state === "play" && mine ? help() : null, stock: game.stock.length, waste: game.waste.length, cards: cards.map((c) => [c.suit, c.rank, c.up, c.tx + cw / 2, c.ty + ch * 0.07]), spots: [0, 1, 2, 3, 4, 5, 6].map((i) => [spotX(i) + cw / 2, second + ch / 2]), top: top + ch / 2, buttons: keys.list().map((b) => [b.id, b.x, b.y, b.on]), state, moves: count, left: game.moves.length - step, up: game.done.reduce((n, d) => n + d.length, 0) }),
    frame(pen, dt, { mouse }) {
      const quick = 1; time += dt; if (mouse) { here.x = mouse.x; here.y = mouse.y; }
      if (held) { if (Math.hypot(here.x - held.x, here.y - held.y) > cw * 0.09) held.moved = true; if (held.moved) held.list.forEach((c, k) => { c.x = held.at[k][0] + here.x - held.x; c.y = held.at[k][1] + here.y - held.y; }); if (!mouse?.down) drop(); }
      if (state !== "fly") { wait -= dt * quick; if (wait <= 0) { state = "play"; if (game.done.every((d) => d.length === 13)) win(); else if (!mine) wait = act(game.moves[step++]); else { if (!ending && !held && game.piles.every((p) => p.every((c) => c.up))) { ending = true; past = []; hint = note = null; } if (ending) wait = finish(); } } aims(); }
      for (const c of cards) { if (held?.moved && held.list.includes(c)) continue; if (c.late > 0) { c.late -= dt * quick; if (c.late <= 0 && state === "deal") { c.z = ++height; sfx.tick(1, 0.07); } continue; } const go = Math.min(1, dt * 13 * Math.sqrt(quick)); c.x += (c.tx - c.x) * go; c.y += (c.ty - c.y) * go; c.flip = clamp(c.flip + (c.up ? 1 : -1) * dt * 6 * quick, 0, 1); }
      if (state === "fly") {
        due -= dt; if (due <= 0 && order.length) { launch(); due = 0.42; }
        for (let left2 = Math.min(dt, 0.1); left2 > 0; left2 -= 1 / 60) for (const f of fly) {      // a picture stays at every step: that is the whole joke
          const h = 1 / 60; f.vy += tall * 2.5 * h; f.x += f.vx * h; f.y += f.vy * h; if (f.y > tall / 2 - ch) { f.y = tall / 2 - ch; f.vy *= -0.84; if (Math.abs(f.vy) > tall * 0.12) sfx.tock(f.c.rank, 0.1); }
          brush.setTransform(TS, 0, 0, TS, tracks.width / 2, tracks.height / 2); brush.drawImage(look(f.c), f.x - 1, f.y - 1, cw + 2, ch + 2);
        }
        fly = fly.filter((f) => f.x > -w / 2 - cw && f.x < w / 2); if (!order.length && !fly.length && (ended += dt) > 2.2) begin();
      }
      pen.drawImage(cloth, -w / 2, -tall / 2, w, tall); pen.strokeStyle = "#ffffff2e"; pen.lineWidth = Math.max(1, cw * 0.016); for (const i of [0, 1, 3, 4, 5, 6]) { plate(pen, spotX(i), top, cw, ch, cw * 0.075); pen.stroke(); } pen.fillStyle = "#ffffff2e"; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `${cw * 0.5}px "Segoe UI Symbol"`; SIGNS.forEach((s, k) => pen.fillText(s + "\uFE0E", spotX(3 + k) + cw / 2, top + ch / 2));
      if (state === "fly") { for (const pile of game.done) { const rest = pile.filter((c) => !c.gone), c = rest[rest.length - 1]; if (c) draw(pen, c, c.x, c.y); } pen.drawImage(tracks, -w / 2, -tall / 2, w, tall); return; }
      const moving = (c) => Math.hypot(c.tx - c.x, c.ty - c.y) / cw, shown = [];
      for (const list of [game.stock, game.waste, ...game.done]) { const n = list.length; let from = n - 1; while (from > 0 && (list === game.waste ? from > n - 4 : false || moving(list[from]) > 0.02)) from--; for (let k = Math.max(0, from - (list === game.stock ? 2 : 0)); k < n; k++) shown.push(list[k]); } for (const pile of game.piles) shown.push(...pile);
      const still = shown.filter((c) => moving(c) <= 0.04), going = shown.filter((c) => moving(c) > 0.04).sort((a, b) => a.z - b.z); for (const c of still) draw(pen, c, c.x, c.y); for (const c of going) draw(pen, c, c.x, c.y, Math.min(1, moving(c)));
      if (!mine) return; if (!game.stock.length && game.waste.length) { pen.strokeStyle = "#ffffff66"; pen.lineWidth = cw * 0.05; pen.lineCap = "round"; pen.beginPath(); pen.arc(spotX(0) + cw / 2, top + ch / 2, cw * 0.2, -0.9, 4.3); pen.stroke(); }
      if (hint && state === "play") { const list = hint.from === "stock" ? null : listOf(hint.from), c = list?.[list.length - hint.n], glow = 0.45 + 0.35 * Math.sin(time * 6), ring = (x, y, high) => { pen.strokeStyle = `rgb(244 210 122 / ${glow})`; pen.lineWidth = Math.max(2.5, cw * 0.05); plate(pen, x, y, cw, high, cw * 0.08); pen.stroke(); }; if (!c) ring(spotX(0), top, ch); else { ring(c.x, c.y, last(list).y - c.y + ch); const to = hint.to === "up" ? [spotX(3 + c.suit), top] : [spotX(hint.to), last(game.piles[hint.to])?.y ?? second]; ring(...to, ch); } if ((hint.t -= dt) < 0) hint = null; }
      keys.set(pen, [["undo", "Undo", past.length > 0 && !ending], ["hint", "Hint", state === "play" && !ending], ["new", note?.sure ? "Press again to give up" : "New deal", true, Boolean(note?.sure)]], 0, tall / 2 - bar * 0.5, w * 0.94); keys.draw(pen, dt, mouse);
      if (note) { if (note.text) banner(pen, note.text, 0, tall / 2 - bar * 1.45, Math.min(z, w / note.text.length * 1.9)); if ((note.t -= dt) < 0) note = null; }
    },
    /** The first click deals anew, for you. Then: pull cards, or click one to send it where it fits. */
    poke(x, y) {
      if (!mine) { mine = true; begin(); return; } if (state === "fly") return this.next(); here.x = x; here.y = y; const key = keys.hit(x, y);
      if (key === "new") { if (note?.sure || !past.length && !ending) { if (past.length || ending) row = 0; begin(); } else note = { text: "", sure: true, t: 4 }; return; } if (ending || state !== "play" || held) return;
      if (key === "undo") return undo(); if (key === "hint") { const m = help(); hint = m && { ...m, t: 3 }; if (!m) note = { text: "No easy move is left. Undo a few, or deal again", t: 5 }; else sfx.tick(6, 0.14); return; } if (key) return;
      const on = under(x, y); if (!on) return; if (on.from === "stock") return deal(); const list = listOf(on.from).slice(-on.n); for (const c of list) c.z = ++height; held = { ...on, list, x, y, moved: false, at: list.map((c) => [c.x, c.y]) };
    },
    /** The right button sends everything up that can go. */
    second() { if (!mine || ending || state !== "play" || held) return; let first = true; for (let more = true; more;) { more = false; for (const from of [0, 1, 2, 3, 4, 5, 6, "waste"]) { const c = last(listOf(from)); if (c && onDone(c)) { if (first) remember(); first = false; act({ from, to: "up", n: 1 }); more = true; } } } },
    /** Does a move, for the tests. */
    move: (m) => go(m),
    next() { if (state === "fly" && order.length) { launch(); due = 0.42; } else if (state === "fly" && !order.length && ended > 0.3) begin(); },
  };
}

// ---------------------------------------------------------------- dice
const FACES = [[0, 1, 3], [0, -1, 4], [1, 1, 2], [1, -1, 5], [2, 1, 1], [2, -1, 6]], SPOTS = { 1: [[0, 0]], 2: [[-1, -1], [1, 1]], 3: [[-1, -1], [0, 0], [1, 1]], 4: [[-1, -1], [1, 1], [-1, 1], [1, -1]], 5: [[-1, -1], [1, 1], [-1, 1], [1, -1], [0, 0]], 6: [[-1, -1], [-1, 0], [-1, 1], [1, -1], [1, 0], [1, 1]] };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], plus = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const axesOf = ([a, b, c, d]) => [[1 - 2 * (c * c + d * d), 2 * (b * c + a * d), 2 * (b * d - a * c)], [2 * (b * c - a * d), 1 - 2 * (b * b + d * d), 2 * (c * d + a * b)], [2 * (b * d + a * c), 2 * (c * d - a * b), 1 - 2 * (b * b + c * c)]];
/** The number on top. */
const topOf = (d) => { let best = 0, value = 1; for (const [axis, sign, n] of FACES) { const up = d.m[axis][2] * sign; if (up > best) { best = up; value = n; } } return { value, flat: best }; };
const NAMES = (list) => { const n = [0, 0, 0, 0, 0, 0, 0]; for (const v of list) n[v]++; const most = Math.max(...n), sorted = n.filter(Boolean).sort((a, b) => b - a), row = n.slice(1).map((k) => (k ? 1 : 0)).join(""); if (list.length > 1 && most === list.length) return list.length === 2 ? "A pair" : "All the same!"; if (list.length < 5) return most === 3 ? "Three of a kind" : ""; return row.includes("11111") ? "A long straight" : sorted[0] === 3 && sorted[1] === 2 && list.length === 5 ? "Full house" : most >= 4 ? `${["Four", "Five"][most - 4]} of a kind` : row.includes("1111") ? "A short straight" : most === 3 ? "Three of a kind" : ""; };

/** Real cubes with weight that tumble in a tray. A half die is one unit. A click throws them; a click on a die that lies keeps it: it slides down to the shelf, where the kept ones stand from low to high. */
function diceToy(w, tall) {
  const bar = Math.max(34, tall * 0.13), SHELF = 2.9, room = (tall - bar) / (1 + SHELF / 16.94), field = room, tilt = 0.5, co = Math.cos(tilt), si = Math.sin(tilt), Y = 7.6, far = 34, focus = field / (Y * 2 * co + 3.6) * far, X = clamp((w * 0.445) * (far - Y * si - 1.7 * co) / focus - 0.4, 5, 14), deck = tall - bar - field, midY = -(bar + deck) / 2, shelfY = tall / 2 - bar - deck * 0.55, sharp = Math.min(2, Math.max(1, 1000 / tall));
  const flat = (p) => { const deep = far + p[1] * si - p[2] * co; return [p[0] * focus / deep, midY - (p[1] * co + p[2] * si) * focus / deep + focus * 0.012]; }, unit = focus / far;
  /** Where the kept dice stand: in the middle, from low to high, and smaller when they would not fit. */
  const line = () => { const list = dice.filter((d) => d.kept && d.p).sort((a, b) => topOf(a).value - topOf(b).value || dice.indexOf(a) - dice.indexOf(b)), size = Math.min(0.88, w * 0.9 / (Math.max(1, list.length) * 2.55 * unit)), step = 2.55 * unit * size; return list.map((d, k) => ({ d, x: (k - (list.length - 1) / 2) * step, y: shelfY, size })); };
  const spin = (d, turn) => { const c = Math.cos(turn / 2), s = Math.sin(turn / 2), [a, x, y, z] = d.q; d.q = [c * a - s * z, c * x - s * y, c * y + s * x, c * z + s * a]; d.m = axesOf(d.q); };
  function keep(d) {
    d.kept = true; const flatAxis = d.m.find((m) => Math.abs(m[2]) < 0.5); const off = Math.atan2(flatAxis[1], flatAxis[0]), quarter = PI / 2; d.turn = Math.round(off / quarter) * quarter - off; [d.x, d.y] = flat(d.p); d.size = 1; d.seen = [...d.p];      // it turns straight on its way
  }
  /** Back in the tray, where nothing else lies. */
  function putBack(d) {
    const others = dice.filter((o) => o !== d && o.p && !o.kept), free = (x, y) => others.every((o) => Math.hypot(o.p[0] - x, o.p[1] - y) > 3); d.kept = false; d.turn = 0; d.away = true; if (free(d.p[0], d.p[1])) return;
    for (let y = -Y + 1.8; y <= Y - 1.8; y += 1.5) for (let x = 0; x <= X - 1.8; x += 1.5) for (const s of [1, -1]) if (free(x * s, y)) { d.p = [x * s, y, 1]; return; }
  }
  /** The way to the shelf and back. Answers whether it is on the way or there. */
  function glide(dt) {
    const near = 1 - Math.exp(-dt * 13); for (const { d, x, y, size } of line()) { d.x += (x - d.x) * near; d.y += (y - d.y) * near; d.size += (size - d.size) * near; d.seen = d.seen.map((v, k) => v + ([0, 0, 1][k] - v) * near); if (d.turn) { const part = Math.abs(d.turn) < 0.002 ? d.turn : d.turn * near; spin(d, part); d.turn -= part; } }
    for (const d of dice) if (d.away) { const [x, y] = flat(d.p); d.x += (x - d.x) * near; d.y += (y - d.y) * near; d.size += (1 - d.size) * near; d.seen = d.seen.map((v, k) => v + (d.p[k] - v) * near); if (Math.hypot(x - d.x, y - d.y) < 0.6) d.away = false; }
  }
  let dice = [], many = 5, state = "rest", total = 0, note = "", clock = 0, wait = 0.6, mine = false, throws = 0, shown = 0;
  const lamp = (() => { const l = [-0.35, 0.45, 0.82], n = Math.hypot(...l); return l.map((v) => v / n); })();
  const turnRandom = () => { const q = [0, 0, 0, 0].map(() => between(-1, 1)), n = Math.hypot(...q) || 1; return q.map((v) => v / n); };
  function toss() {
    while (dice.length < many) dice.push({ kept: false }); dice.length = many; if (dice.every((d) => d.kept)) for (const d of dice) d.kept = false;
    const side = any([-1, 1]); let k = 0; for (const d of dice) { if (d.kept && d.p) continue; d.kept = d.away = false; d.p = [side * (X - 1.9 - (k % 2) * 2.1), -Y * 0.55 + (k % 3) * 2.4, 3 + k * 1.25]; d.v = [-side * between(15, 24), between(2, 13), between(-3, 3)]; d.q = turnRandom(); d.o = [between(-16, 16), side * -between(6, 18), between(-10, 10)]; d.m = axesOf(d.q); d.still = 0; d.asleep = false; d.age = 0; d.wake = 0; k++; }
    state = "roll"; note = ""; throws++; sfx.whoosh(0.3);
  }
  const push = (d, r, j) => { d.v = plus(d.v, j); d.o = plus(d.o, cross(r, j), 1 / 0.667); };
  /** One corner against something flat: it bounces, and it rubs. */
  function meet(d, r, n, deep, other, r2) {
    const speed = (b, a) => plus(b.v, cross(b.o, a)); let rel = speed(d, r); if (other) rel = plus(rel, speed(other, r2), -1); const vn = dot(rel, n), a = cross(r, n), mass = 1 + dot(a, a) / 0.667 + (other ? 1 + dot(cross(r2, n), cross(r2, n)) / 0.667 : 0);
    if (vn < 0) { const j = -(1 + (vn < -2.2 ? 0.42 : 0)) * vn / mass, slide = plus(rel, n, -vn), fast = Math.hypot(...slide); let hit = n.map((v) => v * j); if (fast > 1e-4) { const t = slide.map((v) => v / fast), b = cross(r, t), m2 = 1 + dot(b, b) / 0.667 + (other ? 1 + dot(cross(r2, t), cross(r2, t)) / 0.667 : 0); hit = plus(hit, t, -Math.min(0.42 * j, fast / m2)); } push(d, r, hit); if (other) { push(other, r2, hit.map((v) => -v)); if (vn < -1) other.asleep = false; } if (vn < -3) d.knock = Math.max(d.knock || 0, -vn); }
    const give = Math.max(0, deep - 0.01) * (other ? 0.25 : 0.35); d.p = plus(d.p, n, give); if (other && !other.kept) other.p = plus(other.p, n, -give);
  }
  const CORNERS = [-1, 1].flatMap((a) => [-1, 1].flatMap((b) => [-1, 1].map((c) => [a, b, c]))), corner = (d, c) => [0, 1, 2].map((k) => d.m[0][k] * c[0] + d.m[1][k] * c[1] + d.m[2][k] * c[2]);
  const PLANES = [[[0, 0, 1], 0], [[1, 0, 0], X], [[-1, 0, 0], X], [[0, 1, 0], Y], [[0, -1, 0], Y]];
  function move(h) {
    const live = dice.filter((d) => d.p && !d.kept);
    for (const d of live) {
      if (d.asleep) continue; d.v[2] -= 62 * h; d.p = plus(d.p, d.v, h); const [a, b, c, e] = d.q, [x, y, z] = d.o, q = [a - 0.5 * h * (x * b + y * c + z * e), b + 0.5 * h * (x * a + y * e - z * c), c + 0.5 * h * (y * a + z * b - x * e), e + 0.5 * h * (z * a + x * c - y * b)], n = Math.hypot(...q); d.q = q.map((v) => v / n); d.m = axesOf(d.q); const slow = Math.exp(-h * 0.7); d.o = d.o.map((v) => clamp(v * slow, -40, 40)); d.age += h;
      for (const c0 of CORNERS) { const r = corner(d, c0); for (const [n2, off] of PLANES) { const deep = -(dot(n2, plus(d.p, r)) + off); if (deep > 0) meet(d, r, n2, deep); } }
    }
    for (let i = 0; i < live.length; i++) for (let j = 0; j < live.length; j++) {
      const a = live[i], b = live[j]; if (i === j || (a.asleep && b.asleep)) continue; const gap = plus(a.p, b.p, -1), away = Math.hypot(...gap); if (away > 3.5) continue;
      for (const c0 of CORNERS) { const r = corner(a, c0), at = plus(gap, r), local = b.m.map((axis) => dot(at, axis)); if (local.some((v) => Math.abs(v) >= 1)) continue; let k = 0; for (let m = 1; m < 3; m++) if (Math.abs(local[m]) > Math.abs(local[k])) k = m; const s = Math.sign(local[k]) || 1; meet(a, r, b.m[k].map((v) => v * s), 1 - Math.abs(local[k]), b, at); if (a.asleep) a.asleep = false; }
      if (i < j && away < 2.02 && away > 0.01) { const n = gap.map((v) => v / away); meet(a, n.map((v) => -v), n, 2.02 - away, b, n); }
    }
    for (const d of live) { if (d.asleep && Math.abs(d.p[2] - 1) > 0.02) { d.asleep = false; d.still = 0; }      // another one has lifted it: it has to fall back
      if (d.asleep) continue; const lying = topOf(d).flat, calm = Math.hypot(...d.v) < 0.7 && Math.hypot(...d.o) < 0.8; d.still = calm ? d.still + h : 0; if (d.still > 0.16 && lying > 0.995 && d.p[2] < 1.12) { d.asleep = true; d.v = [0, 0, 0]; d.o = [0, 0, 0]; d.p[2] = 1; } else if (d.still > 0.45 || d.age > 7) { d.still = 0; d.age = 0; d.v = [between(-6, 6) - d.p[0] * 0.4, between(-6, 6) - d.p[1] * 0.4, 10]; d.o = [between(-9, 9), between(-9, 9), 3]; } }
  }
  const hull = (list) => { const p = [...list].sort((a, b) => a[0] - b[0] || a[1] - b[1]), half = (l) => { const o = []; for (const q of l) { while (o.length > 1 && (o[o.length - 1][0] - o[o.length - 2][0]) * (q[1] - o[o.length - 2][1]) - (o[o.length - 1][1] - o[o.length - 2][1]) * (q[0] - o[o.length - 2][0]) <= 0) o.pop(); o.push(q); } o.pop(); return o; }; return [...half(p), ...half(p.reverse())]; };
  const trace = (pen, list) => { pen.beginPath(); for (const p of list) pen.lineTo(p[0], p[1]); pen.closePath(); };
  // the tray: walnut around green baize
  const tray = sheet(w, tall, sharp, (p) => {
    p.translate(w / 2, tall / 2); const wood = p.createLinearGradient(0, -tall / 2, 0, tall / 2); wood.addColorStop(0, "#5b3a26"); wood.addColorStop(1, "#3f2718"); p.fillStyle = wood; p.fillRect(-w / 2, -tall / 2, w, tall); p.globalAlpha = 0.1; for (let k = 0; k < tall / 3; k++) { const y = -tall / 2 + k * 3 + Math.random() * 2; p.strokeStyle = k % 3 ? "#1d0f07" : "#c99b6c"; p.lineWidth = between(0.5, 1.6); p.beginPath(); p.moveTo(-w / 2, y); p.bezierCurveTo(-w / 6, y + between(-6, 6), w / 6, y + between(-6, 6), w / 2, y + between(-3, 3)); p.stroke(); } p.globalAlpha = 1;
    const floor = [[-X, -Y, 0], [X, -Y, 0], [X, Y, 0], [-X, Y, 0]].map(flat), rim = [[-X - 0.25, -Y - 0.2, 1.7], [X + 0.25, -Y - 0.2, 1.7], [X + 0.25, Y + 0.25, 1.7], [-X - 0.25, Y + 0.25, 1.7]].map(flat); p.lineJoin = "round"; p.fillStyle = "#2a170d"; trace(p, rim); p.fill();
    for (const [i, j, c] of [[2, 3, "#22463c"], [3, 0, "#1f4037"], [1, 2, "#2a5447"], [0, 1, "#2f5e4f"]]) { p.fillStyle = c; trace(p, [rim[i], rim[j], floor[j], floor[i]]); p.fill(); } p.fillStyle = "#336455"; trace(p, floor); p.fill(); p.save(); p.clip(); for (let k = 0; k < w * tall / 22; k++) { p.fillStyle = k % 2 ? "#ffffff0d" : "#00000014"; p.fillRect(between(-w / 2, w / 2), between(-tall / 2, tall / 2), 1.3, 1.3); } const g = p.createRadialGradient(-w * 0.1, midY - field * 0.1, field * 0.1, 0, midY, field * 0.95); g.addColorStop(0, "#fff1c92b"); g.addColorStop(1, "#00000057"); p.fillStyle = g; p.fillRect(-w / 2, -tall / 2, w, tall); p.restore(); { const wide = Math.min(w * 0.94, 8 * 2.55 * unit + unit), high = deck * 0.84, left = -wide / 2, top = shelfY - high / 2; p.fillStyle = "#2a170d"; p.beginPath(); p.roundRect(left, top, wide, high, high * 0.18); p.fill(); p.strokeStyle = "#7a5236"; p.lineWidth = Math.max(1, unit * 0.08); p.stroke(); const deepen = p.createLinearGradient(0, top, 0, top + high); deepen.addColorStop(0, "#0000006b"); deepen.addColorStop(0.35, "#00000000"); p.fillStyle = deepen; p.fill(); } p.strokeStyle = "#8a5f3e"; p.lineWidth = unit * 0.16; trace(p, rim); p.stroke();
  });
  function paint(pen, d) {
    const seen = [], eye = [0, -far * si, far * co];
    for (const [axis, sign, n] of FACES) { const normal = d.m[axis].map((v) => v * sign), centre = plus(d.p, normal); if (dot(normal, plus(eye, centre, -1)) > 0) seen.push({ normal, centre, n, u: d.m[(axis + 1) % 3], v: d.m[(axis + 2) % 3] }); }
    const corners = CORNERS.map((c) => plus(d.p, corner(d, c).map((v) => v * 0.93)).map((v) => v)); pen.lineJoin = "round"; pen.fillStyle = pen.strokeStyle = "#cdbf9f"; pen.lineWidth = unit * 0.3; trace(pen, hull(corners.map(flat))); pen.stroke(); pen.fill();
    for (const f of seen) {
      const light = clamp(0.5 + 0.55 * dot(f.normal, lamp), 0, 1), c = [[172, 156, 124], [255, 250, 236]], colour = `rgb(${[0, 1, 2].map((k) => Math.round(c[0][k] + (c[1][k] - c[0][k]) * light)).join(" ")})`, at = (a, b) => flat(plus(plus(f.centre, f.u, a), f.v, b)); pen.fillStyle = pen.strokeStyle = colour; pen.lineWidth = unit * 0.26; trace(pen, [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => at(a * 0.79, b * 0.79))); pen.stroke(); pen.fill();
      for (const [a, b] of SPOTS[f.n]) { const r = f.n === 1 ? 0.29 : 0.19, ring = (size, shift) => { pen.beginPath(); for (let k = 0; k < 14; k++) { const [x, y] = at(a * 0.5 + Math.cos(k * PI / 7) * size, b * 0.5 + Math.sin(k * PI / 7) * size); pen.lineTo(x, y + shift); } pen.closePath(); pen.fill(); }; pen.fillStyle = "#ffffff8c"; ring(r, unit * 0.035); pen.fillStyle = f.n === 1 ? "#a8332a" : "#2b2622"; ring(r, 0); }
    }
  }
  const shadow = (pen, d) => { const high = clamp((d.p[2] - 1) / 7, 0, 1); pen.fillStyle = `rgba(8,20,14,${0.42 * (1 - high * 0.75)})`; trace(pen, hull(CORNERS.map((c) => { const p = plus(d.p, corner(d, c)); return flat([p[0] + p[2] * 0.22, p[1] - p[2] * 0.26, 0]); }))); pen.fill(); };
  const buttons = () => { const y = tall / 2 - bar / 2, s = bar * 0.3, x = -w / 2 + Math.max(bar * 0.75, w * 0.07); return { less: [x, y, s], more: [x + s * 5, y, s], middle: x + s * 2.5 }; };
  return {
    /** How it stands, for the tests. */
    now: () => ({ state, total, throws, dice: dice.filter((d) => d.p).map((d) => ({ value: topOf(d).value, flat: topOf(d).flat, p: d.p, kept: d.kept, at: d.kept || d.away ? [d.x, d.y] : flat(d.p) })), shelf: line().map(({ d }) => topOf(d).value) }),
    frame(pen, dt) {
      clock += dt; if (!mine && (wait -= dt) < 0 && state === "rest") { toss(); wait = 4.4; }
      if (state === "roll") { const n = Math.max(1, Math.ceil(dt / 0.0042)); for (let k = 0; k < n; k++) move(dt / n); for (const d of dice) { if (d.knock) { sfx.clack(Math.min(0.55, d.knock / 34)); d.knock = 0; } } if (dice.every((d) => d.asleep || d.kept)) { state = "rest"; wait = Math.max(wait, 2.2); const list = dice.map((d) => topOf(d).value); total = list.reduce((a, b) => a + b, 0); note = NAMES(list); shown = clock; if (note.endsWith("!") || note === "Full house" || note.includes("long")) sfx.party(); else sfx.chime(4, 0.2); } }
      pen.drawImage(tray, -w / 2, -tall / 2, w, tall); glide(dt); const list = dice.filter((d) => d.p && !d.kept && !d.away).sort((a, b) => b.p[1] - b.p[2] * 0.5 - a.p[1] + a.p[2] * 0.5), moved = dice.filter((d) => d.p && (d.kept || d.away)); for (const d of list) shadow(pen, d);
      if (!moved.length && state === "rest" && total) { pen.fillStyle = "#e9d3b0"; pen.globalAlpha = 0.45; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `italic ${clamp(unit * 0.95, 11, 20)}px ${SERIF}`; pen.fillText("Click a die to keep it here", 0, shelfY); pen.globalAlpha = 1; }
      for (const d of list) paint(pen, d);
      for (const d of moved) { const lies = d.p; d.p = d.seen; const [x, y] = flat(d.p); pen.save(); pen.translate(d.x, d.y); pen.scale(d.size, d.size); pen.translate(-x, -y); shadow(pen, d); paint(pen, d); pen.restore(); d.p = lies; }
      const { less, more, middle } = buttons(), y = less[1], small = bar * 0.3; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.lineCap = "round"; for (const [[x, , s], plusSign, can] of [[less, false, many > 1], [more, true, many < 8]]) { pen.globalAlpha = can ? 1 : 0.35; pen.fillStyle = "#2a170d"; disc(pen, x, y, s); pen.strokeStyle = "#e9d3b0"; pen.lineWidth = s * 0.16; pen.beginPath(); pen.moveTo(x - s * 0.4, y); pen.lineTo(x + s * 0.4, y); if (plusSign) { pen.moveTo(x, y - s * 0.4); pen.lineTo(x, y + s * 0.4); } pen.stroke(); } pen.globalAlpha = 1; pen.fillStyle = "#e9d3b0"; pen.font = `600 ${small}px ${SERIF}`; pen.fillText(`${many} ${many === 1 ? "die" : "dice"}`, middle, y);
      if (state === "rest" && total) { const pop = Math.min(1, (clock - shown) * 5); pen.fillStyle = "#f6e7cb"; pen.font = `600 ${bar * 0.62 * (0.8 + 0.2 * pop)}px ${SERIF}`; pen.fillText(String(total), 0, y); if (note) { pen.textAlign = "right"; pen.font = `italic ${bar * 0.33}px ${SERIF}`; pen.fillStyle = "#e6b85c"; pen.fillText(note, w / 2 - Math.max(14, w * 0.035), y); } }
    },
    poke(x, y) {
      mine = true; const { less, more } = buttons(); for (const [[bx, by, s], step] of [[less, -1], [more, 1]]) if (Math.hypot(x - bx, y - by) < s * 1.5) { const next = clamp(many + step, 1, 8); if (next !== many) { many = next; sfx.tick(many, 0.25); toss(); } return; }
      if (state !== "rest") return; const d = dice.filter((k) => k.p).find((k) => { const [dx, dy] = k.kept || k.away ? [k.x, k.y] : flat(k.p); return Math.hypot(dx - x, dy - y) < unit * 1.4 * (k.kept ? k.size : 1); }); if (d) { if (d.kept) putBack(d); else keep(d); sfx.tock(d.kept ? 6 : 2, 0.3); return; } toss();
    },
  };
}

export const TABLES = {
  dice: { name: "Dice", hint: "Click to throw. Click a die to keep it: it waits on the shelf, from low to high. Click it there to put it back. Choose how many with − and +.", make: diceToy },
  patience: { name: "Solitaire", hint: "Click to play it yourself. Pull the cards, or click one to send it where it fits. A right click sends up all that can go. Every deal can be won.", make: patienceToy },
};
