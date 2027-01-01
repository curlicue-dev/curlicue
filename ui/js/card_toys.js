// Three card games at small tables: blackjack, poker and Last leaf. Only play chips, and nothing to buy. Each one plays by itself until somebody clicks.
import { between, disc, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { cardLooks, plate, sheet } from "./table_toys.js";
import { FOUR, LastLeaf, Poker, SKIP, TURN, TWO, WILD, called, careful, chance, decide, deck, natural, paid, total, worth } from "./card_rules.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc", GOLD = "#dcc79a", DARK = "#1c1a17";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };
const money = (n) => Math.round(n).toLocaleString("en"), more = (n, one, many = `${one}s`) => `${money(n)} ${n === 1 ? one : many}`;

// ---------------------------------------------------------------- what is on every table
/** A table with a wooden rim, seen from above. */
function table(w, tall, felt, x0 = 0, y0 = 0, W = w * 0.94, H = tall * 0.8) {
  const sharp = Math.min(2, Math.max(1, 900 / tall)), rim = Math.max(8, H * 0.035), R = Math.min(H / 2, W * 0.24);
  const made = sheet(w, tall, sharp, (p) => {
    p.translate(w / 2 + x0, tall / 2 + y0); p.save(); p.shadowColor = "rgb(0 0 0 / .45)"; p.shadowBlur = 26 * sharp; p.shadowOffsetY = 9 * sharp; plate(p, -W / 2, -H / 2, W, H, R);
    const wood = p.createLinearGradient(0, -H / 2, 0, H / 2); wood.addColorStop(0, "#8b6242"); wood.addColorStop(0.5, "#6a462c"); wood.addColorStop(1, "#4a2f1c"); p.fillStyle = wood; p.fill(); p.restore();
    p.save(); plate(p, -W / 2, -H / 2, W, H, R); p.clip(); p.strokeStyle = "rgb(30 16 8 / .16)"; for (let k = 0; k < 46; k++) { p.lineWidth = between(0.5, 1.8); p.beginPath(); const y = between(-H / 2, H / 2); p.moveTo(-W / 2, y); p.bezierCurveTo(-W / 6, y + between(-9, 9), W / 6, y + between(-9, 9), W / 2, y + between(-6, 6)); p.stroke(); } p.restore();
    plate(p, -W / 2 + rim, -H / 2 + rim, W - rim * 2, H - rim * 2, R - rim); const cloth = p.createRadialGradient(0, -H * 0.12, 0, 0, 0, W * 0.58); cloth.addColorStop(0, felt[0]); cloth.addColorStop(1, felt[1]); p.fillStyle = cloth; p.fill(); p.save(); p.clip();
    for (let k = 0; k < 2600; k++) { p.fillStyle = k % 2 ? "rgb(255 255 255 / .035)" : "rgb(0 0 0 / .05)"; p.fillRect(between(-W / 2, W / 2), between(-H / 2, H / 2), 1.1, 1.1); }
    p.lineWidth = rim * 1.3; p.strokeStyle = "rgb(0 0 0 / .22)"; plate(p, -W / 2 + rim, -H / 2 + rim, W - rim * 2, H - rim * 2, R - rim); p.stroke(); p.restore();
    const line = rim * 2.3; p.strokeStyle = "rgb(243 236 220 / .13)"; p.lineWidth = 1.4; plate(p, -W / 2 + line, -H / 2 + line, W - line * 2, H - line * 2, Math.max(4, R - line)); p.stroke();
  });
  return (pen) => pen.drawImage(made, -w / 2, -tall / 2, w, tall);
}
/** Cards that fly to their place and turn over on the way. */
function flights(look, cw, ch) {
  const all = new Set();
  return {
    all,
    add(c, x, y, wait = 0) { const f = { c, x, y, tx: x, ty: y, a: 0, ta: 0, face: 0, up: false, wait, big: 1, lift: 0, up2: 0 }; all.add(f); return f; },
    drop(f) { all.delete(f); },
    move(dt) { for (const f of all) { if (f.wait > 0) { f.wait -= dt; if (f.wait <= 0) sfx.tick(between(0, 3), 0.13); continue; } const k = 1 - Math.exp(-dt * 9); f.x += (f.tx - f.x) * k; f.y += (f.ty - f.y) * k; f.a += (f.ta - f.a) * k; f.lift += (f.up2 - f.lift) * (1 - Math.exp(-dt * 16)); f.face = clamp(f.face + (f.up ? dt : -dt) * 4.5, 0, 1); } },
    still: () => { for (const f of all) if (f.wait > 0 || Math.hypot(f.tx - f.x, f.ty - f.y) > 2 || f.face !== (f.up ? 1 : 0)) return false; return true; },
    draw(pen, f, dim = 1) {
      if (f.wait > 0) return; const flat = Math.abs(Math.cos(f.face * PI)); pen.save(); pen.translate(f.x, f.y - f.lift * ch * 0.16); pen.rotate(f.a); pen.scale(Math.max(0.02, flat) * f.big, f.big);
      pen.fillStyle = "rgb(0 0 0 / .22)"; plate(pen, -cw / 2 + 1, -ch / 2 + 2 + f.lift * 5, cw, ch, cw * 0.075); pen.fill();
      pen.drawImage(look(f.face > 0.5 ? f.c : null), -cw / 2 - 1, -ch / 2 - 1, cw + 2, ch + 2); if (dim < 1) { pen.fillStyle = `rgb(20 24 20 / ${1 - dim})`; plate(pen, -cw / 2, -ch / 2, cw, ch, cw * 0.075); pen.fill(); } pen.restore();
    },
  };
}
/** The buttons of a table. set() takes [id, text, on], from left to right. */
export function buttons(size) {
  let list = [], glow = {};
  const inside = (b, x, y) => Math.abs(x - b.x) < b.w / 2 && Math.abs(y - b.y) < b.h / 2;
  return {
    set(pen, items, x, y, room) {
      pen.font = `600 ${size}px ${SERIF}`; list = items.map(([id, text, on = true, strong = false]) => ({ id, text, on, strong, w: Math.max(size * 2.3, (pen.measureText(text).width || size * 3) + size * 1.5), h: size * 2.05 }));
      const gap = size * 0.5; let wide = list.reduce((n, b) => n + b.w + gap, -gap); const by = Math.min(1, room / wide); wide *= by; let at = x - wide / 2; for (const b of list) { b.w *= by; b.x = at + b.w / 2; b.y = y; at += b.w + gap * by; b.by = by; }
    },
    clear() { list = []; },
    draw(pen, dt, mouse) {
      for (const b of list) {
        const over = b.on && mouse && inside(b, mouse.x, mouse.y); glow[b.id] = clamp((glow[b.id] || 0) + (over ? dt : -dt) * 7, 0, 1); const g = glow[b.id], down = over && mouse.down ? 1.5 : 0;
        pen.globalAlpha = b.on ? 1 : 0.35; pen.fillStyle = "rgb(0 0 0 / .3)"; plate(pen, b.x - b.w / 2, b.y - b.h / 2 + 3, b.w, b.h, b.h * 0.34); pen.fill();
        pen.fillStyle = b.strong ? (g > 0.5 ? "#ead8b0" : GOLD) : `rgb(${38 + g * 22} ${35 + g * 20} ${30 + g * 17})`; plate(pen, b.x - b.w / 2, b.y - b.h / 2 + down, b.w, b.h, b.h * 0.34); pen.fill(); if (!b.strong) { pen.strokeStyle = "rgb(243 236 220 / .2)"; pen.lineWidth = 1; pen.stroke(); }
        say(pen, b.text, b.x, b.y + down + size * 0.04, size * b.by, b.strong ? DARK : CREAM, "600"); pen.globalAlpha = 1;
      }
    },
    hit: (x, y) => list.find((b) => b.on && inside(b, x, y))?.id, list: () => list,
  };
}
const WORTH = [[500, "#3b3632"], [100, "#4d6a86"], [50, "#4b7d5c"], [10, "#a8483a"]];
/** A small heap of chips, seen a little from the side, and what it is worth. */
function heap(pen, n, x, y, r, text = true) {
  if (n <= 0) return; let left = n; const all = []; for (const [v, c] of WORTH) while (left >= v && all.length < 14) { all.push(c); left -= v; } if (!all.length || left > 0) all.push("#cfc4ad");
  const heaps = Math.ceil(all.length / 5);
  all.forEach((c, i) => {
    const px = x + (Math.floor(i / 5) - (heaps - 1) / 2) * r * 2.15, py = y - (i % 5) * r * 0.3; pen.fillStyle = "rgb(0 0 0 / .3)"; pen.beginPath(); pen.ellipse(px, py + r * 0.24, r, r * 0.62, 0, 0, 7); pen.fill();
    pen.fillStyle = c; pen.beginPath(); pen.ellipse(px, py, r, r * 0.62, 0, 0, 7); pen.fill(); pen.strokeStyle = "rgb(250 244 230 / .85)"; pen.lineWidth = r * 0.17; for (let k = 0; k < 6; k++) { pen.beginPath(); pen.ellipse(px, py, r * 0.88, r * 0.53, 0, k * PI / 3 - 0.16, k * PI / 3 + 0.16); pen.stroke(); }
    pen.lineWidth = r * 0.06; pen.beginPath(); pen.ellipse(px, py, r * 0.55, r * 0.33, 0, 0, 7); pen.stroke();
  });
  if (text) say(pen, money(n), x, y + r * 1.35, Math.max(11, r * 0.95), CREAM, "600");
}

// Who sits at the tables: a fox, an owl and a hedgehog, in a circle from -1 to 1
const HEADS = {
  Fox(p) {
    p.fillStyle = "#c8683a"; p.beginPath(); p.moveTo(-0.62, -0.72); p.lineTo(-0.16, -0.36); p.lineTo(0.16, -0.36); p.lineTo(0.62, -0.72); p.quadraticCurveTo(0.8, 0.05, 0, 0.66); p.quadraticCurveTo(-0.8, 0.05, -0.62, -0.72); p.fill();
    p.fillStyle = "#f2e6d2"; p.beginPath(); p.moveTo(-0.6, 0.02); p.quadraticCurveTo(-0.2, 0, 0, 0.36); p.quadraticCurveTo(0.2, 0, 0.6, 0.02); p.quadraticCurveTo(0.4, 0.42, 0, 0.66); p.quadraticCurveTo(-0.4, 0.42, -0.6, 0.02); p.fill();
    p.fillStyle = "#2b201a"; for (const s of [-1, 1]) { p.beginPath(); p.ellipse(s * 0.27, -0.03, 0.075, 0.1, 0, 0, 7); p.fill(); p.beginPath(); p.moveTo(s * 0.55, -0.55); p.lineTo(s * 0.32, -0.34); p.lineTo(s * 0.55, -0.24); p.fill(); } p.beginPath(); p.ellipse(0, 0.56, 0.12, 0.09, 0, 0, 7); p.fill();
  },
  Owl(p) {
    p.fillStyle = "#7c6248"; p.beginPath(); p.moveTo(-0.56, -0.68); p.quadraticCurveTo(0, -0.42, 0.56, -0.68); p.quadraticCurveTo(0.78, 0.2, 0.4, 0.6); p.quadraticCurveTo(0, 0.82, -0.4, 0.6); p.quadraticCurveTo(-0.78, 0.2, -0.56, -0.68); p.fill();
    p.fillStyle = "#e9dcc2"; for (const s of [-1, 1]) disc(p, s * 0.27, -0.06, 0.3); p.fillStyle = "#d79a35"; for (const s of [-1, 1]) disc(p, s * 0.26, -0.06, 0.19); p.fillStyle = "#231b15"; for (const s of [-1, 1]) disc(p, s * 0.25, -0.06, 0.11);
    p.fillStyle = "#c98a34"; p.beginPath(); p.moveTo(-0.1, 0.12); p.lineTo(0.1, 0.12); p.lineTo(0, 0.38); p.fill(); p.strokeStyle = "#5e4936"; p.lineWidth = 0.05; for (let k = -1; k < 2; k++) { p.beginPath(); p.arc(k * 0.2, 0.46, 0.09, 0, PI); p.stroke(); }
  },
  Hedgehog(p) {
    p.fillStyle = "#5d4a3b"; p.beginPath(); for (let k = 0; k <= 26; k++) { const a = PI * 0.86 + (k / 26) * PI * 1.28, r = k % 2 ? 0.6 : 0.78; p.lineTo(Math.cos(a) * r, Math.sin(a) * r + 0.05); } p.fill();
    p.fillStyle = "#dcbf98"; p.beginPath(); p.moveTo(-0.52, 0.14); p.quadraticCurveTo(-0.36, -0.36, 0, -0.18); p.quadraticCurveTo(0.36, -0.36, 0.52, 0.14); p.quadraticCurveTo(0.42, 0.6, 0, 0.66); p.quadraticCurveTo(-0.42, 0.6, -0.52, 0.14); p.fill();
    p.fillStyle = "#2b201a"; for (const s of [-1, 1]) disc(p, s * 0.21, 0.13, 0.075); p.beginPath(); p.ellipse(0, 0.36, 0.13, 0.1, 0, 0, 7); p.fill();
  },
};
/** A round picture of somebody at the table. on: it is their turn. */
export function face(pen, name, x, y, r, on = 0, gone = false) {
  pen.save(); pen.translate(x, y); if (on) { pen.fillStyle = `rgb(220 199 154 / ${0.16 + on * 0.12})`; disc(pen, 0, 0, r * (1.2 + on * 0.1)); } pen.globalAlpha = gone ? 0.4 : 1; pen.fillStyle = "#2a2621"; disc(pen, 0, 0, r); pen.strokeStyle = on ? GOLD : "rgb(243 236 220 / .28)"; pen.lineWidth = on ? 2.4 : 1.2; pen.stroke();
  pen.scale(r * 0.86, r * 0.86); HEADS[name](pen); pen.restore();
}
/** A few words on a dark band, so that they can be read on everything. */
export function banner(pen, text, x, y, size, colour = CREAM) { pen.font = `600 ${size}px ${SERIF}`; const wide = (pen.measureText(text).width || 100) + size * 1.6; pen.fillStyle = "rgb(20 18 15 / .8)"; plate(pen, x - wide / 2, y - size * 0.95, wide, size * 1.9, size * 0.95); pen.fill(); say(pen, text, x, y + size * 0.04, size, colour, "600"); }

// ---------------------------------------------------------------- blackjack
function blackjackToy(w, tall) {
  const u = Math.min(w / 760, tall / 540), cw = Math.min(w / 8, tall * 0.165), ch = cw * 1.42, look = cardLooks(cw, ch, Math.min(2, Math.max(1, 1000 / tall))), fly = flights(look, cw, ch), z = clamp(17 * u, 12, 24), keys = buttons(z), felt = table(w, tall, ["#3a6350", "#25443a"], 0, -tall * 0.045, w * 0.95, tall * 0.84), record = scores("blackjack"), bits = sparks();
  const deckAt = [w * 0.36, -tall * 0.27], rowY = [-tall * 0.29, tall * 0.075], under = tall / 2 - z * 1.45;
  let mine = false, chips = 500, bet = 50, on = 0, cards = [], hands = [[], []], state = "bet", clock = 0, words = "", good = false, best = false;
  const plain = (k) => hands[k].map((f) => f.c), place = () => hands.forEach((h, k) => h.forEach((f, i) => { const step = Math.min(cw * 1.08, (w * 0.52) / Math.max(1, h.length)); f.tx = (i - (h.length - 1) / 2) * step; f.ty = rowY[k]; }));
  function give(k, up = true, wait = 0) { if (!cards.length) cards = deck(); const f = fly.add(cards.pop(), ...deckAt, wait); f.up = up; hands[k].push(f); place(); return f; }
  function start() {
    if (chips < 10) { chips = 500; best = false; } bet = clamp(bet, 10, Math.floor(chips / 10) * 10); if (cards.length < 18) cards = deck();
    for (const h of hands) for (const f of h) fly.drop(f); hands = [[], []]; chips -= bet; on = bet; words = ""; best = false; state = "play"; clock = 0; sfx.clack(0.3);
    give(1, true, 0.01); give(0, true, 0.16); give(1, true, 0.32); give(0, false, 0.48); if (natural(plain(1))) { state = "dealer"; clock = -0.7; }
  }
  function finish() {
    const times = paid(plain(1), plain(0)), back = Math.floor(on * times), win = back - on; chips += back; state = "bet"; clock = 0; good = win > 0;
    words = total(plain(1)).n > 21 ? "Too many" : natural(plain(1)) && win > 0 ? `Blackjack! ${money(win)} chips for you` : win > 0 ? (total(plain(0)).n > 21 ? `The dealer has too many. ${money(win)} for you` : `You win ${money(win)}`) : win === 0 ? "A draw. Your chips come back" : "The dealer wins"; on = 0;
    if (win > 0) { bits.add(0, rowY[1] - ch * 0.4, GOLD, 26, 260 * u, 3 * u); for (const k of [4, 7, 9]) sfx.chime(k, 0.26, (k - 4) * 0.04); if (mine) best = chips > 500 && record.offer(chips); }      // less than at the start is no record
    else if (win < 0) sfx.thud(0.3); else sfx.tock(3, 0.2);
    if (chips < 10) words += ". That was the last chip";
  }
  function act(what) {
    if (state === "bet") { if (what === "deal") start(); else if (what === "less" || what === "more") { const steps = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000], top = Math.floor(chips / 10) * 10; bet = what === "more" ? Math.min(top, steps.find((s) => s > bet) || top) : [...steps].reverse().find((s) => s < bet) || 10; sfx.clack(0.25); } return; }
    if (state !== "play" || !fly.still()) return;
    if (what === "double" && chips >= on && hands[1].length === 2) { chips -= on; on *= 2; sfx.clack(0.4); give(1); state = "dealer"; clock = -0.5; }
    else if (what === "hit") { give(1); if (total(plain(1)).n >= 21) { state = "dealer"; clock = -0.4; } }
    else if (what === "stand") { state = "dealer"; clock = -0.1; sfx.tock(2, 0.2); }
  }
  start();
  return {
    now: () => ({ state, chips, bet, on, mine, words, still: fly.still(), mine_n: total(plain(1)).n, dealer: plain(0), hand: plain(1), buttons: keys.list().map((b) => [b.id, b.x, b.y, b.on]) }),
    frame(pen, dt, { mouse }) {
      fly.move(dt); clock += dt;
      if (state === "dealer" && clock > 0 && fly.still()) { const hidden = hands[0].find((f) => !f.up), lost = total(plain(1)).n > 21; if (hidden) { hidden.up = true; clock = -0.25; sfx.tick(2, 0.2); } else if (!lost && !natural(plain(1)) && total(plain(0)).n < 17) { give(0); clock = -0.35; } else finish(); }
      if (!mine) { if (state === "play" && fly.still() && clock > 1.1) { act(careful(plain(1), hands[0][0].c, chips >= on)); clock = 0; } else if (state === "bet" && clock > 2.4) { bet = 50; start(); } }
      felt(pen); const hot = mouse && mine ? mouse : null;
      pen.save(); pen.globalAlpha = 0.34; say(pen, "Blackjack pays 3 to 2. The dealer stops at 17.", 0, -tall * 0.105, z * 0.8, CREAM, "italic"); pen.restore();
      for (let k = 0; k < 4; k++) pen.drawImage(look(null), deckAt[0] - cw / 2 - k * 0.8, deckAt[1] - ch / 2 - k * 1.1, cw + 2, ch + 2);
      heap(pen, on, -Math.max(cw * 1.7, w * 0.2), rowY[1] + ch * 0.1, 13 * u + 3);
      for (const h of hands) for (const f of h) fly.draw(pen, f);
      if (hands[1].every((f) => f.wait <= 0) && hands[1].length) { const t = total(plain(1)); say(pen, t.soft && t.n < 21 && state === "play" ? `${t.n - 10} or ${t.n}` : `${t.n}`, 0, rowY[1] + ch / 2 + z * 0.95, z * 1.15, CREAM, "600"); }
      const open = hands[0].filter((f) => f.up && f.wait <= 0 && f.face > 0.5).map((f) => f.c); if (open.length) say(pen, `${total(open).n}`, -cw * 0.5 - Math.max(cw, (hands[0].length - 1) * cw * 0.54) - z, rowY[0], z * 1.15, CREAM, "600");
      if (words) banner(pen, words, 0, -tall * 0.105, z * 1.05, good ? GOLD : CREAM); bits.draw(pen, dt);
      say(pen, more(chips, "chip"), -w / 2 + z * 1.2, under, z * 1.1, GOLD, "600", "left"); say(pen, best ? "Your best so far" : record.best ? `Best ${money(record.best)}` : "", w / 2 - z * 1.2, under, z * 0.85, "rgb(243 236 220 / .65)", "", "right");
      const ready = fly.still();
      if (mine) keys.set(pen, state === "bet" ? (chips < 10 ? [["deal", "Start again with 500", true, true]] : [["less", "−", bet > 10], ["deal", `Bet ${money(Math.min(bet, chips))}`, true, true], ["more", "+", bet < Math.floor(chips / 10) * 10]]) : [["hit", "Another card", ready && state === "play", true], ["stand", "Stop", ready && state === "play"], ["double", "Double", ready && state === "play" && hands[1].length === 2 && chips >= on]], 0, under, w * 0.56);
      else keys.set(pen, [["join", "Sit down and play", true, true]], 0, under, w * 0.5); keys.draw(pen, dt, mouse || hot);
    },
    poke(x, y) { if (!mine) { mine = true; chips = 500; bet = 50; on = 0; words = ""; state = "bet"; for (const h of hands) for (const f of h) fly.drop(f); hands = [[], []]; sfx.clack(0.4); return; } const id = keys.hit(x, y); if (id) act(id); },
  };
}

// ---------------------------------------------------------------- poker
function pokerToy(w, tall) {
  const u = Math.min(w / 860, tall / 560), cw = Math.min(w / 13, tall * 0.125), ch = cw * 1.42, look = cardLooks(cw, ch, Math.min(2.5, Math.max(1.2, 1200 / tall))), fly = flights(look, cw, ch), z = clamp(16 * u, 11.5, 23), keys = buttons(z), felt = table(w, tall, ["#3d5a6c", "#253a48"], 0, -tall * 0.05, w * 0.8, tall * 0.7), record = scores("poker"), bits = sparks(), r = clamp(Math.min(tall * 0.062, w * 0.08), 17, 40), side = Math.min(w * 0.435, w / 2 - r * 1.3);
  const seats = [{ x: 0, y: tall * 0.225, cx: 0, cy: tall * 0.225 }, { x: -side, y: -tall * 0.06, cx: -w * 0.29, cy: -tall * 0.05 }, { x: -w * 0.13, y: -tall * 0.415, cx: 0, cy: -tall * 0.315 }, { x: side, y: -tall * 0.06, cx: w * 0.29, cy: -tall * 0.05 }], who = ["You", "Fox", "Owl", "Hedgehog"], bold = [0.5, 0.95, 0.15, 0.5], under = tall / 2 - z * 1.4, middle = -tall * 0.075;
  let mine = false, game, hold = [], board = [], clock = 0, notes = [], shown = false, words = "", best = false, lost = false;
  const note = (i, text) => { notes[i] = { text, life: 1.7 }; };
  function start() {
    game.players.forEach((p, i) => { if (i && p.chips < 20) { p.chips = 1000; note(i, "New chips"); } }); if (!mine && game.players[0].chips < 20) game.players[0].chips = 1000;
    fly.all.clear(); board = []; hold = []; game.start(); shown = false; words = ""; best = false; clock = -1;
    for (let k = 0; k < 2; k++) game.players.forEach((p, i) => { if (p.out) return; const f = fly.add(p.cards[k], 0, middle, 0.05 + (k * 4 + i) * 0.09), s = seats[i]; f.tx = s.cx + (k - 0.5) * cw * (i ? 0.62 : 1.06); f.ty = s.cy; f.ta = i ? (k - 0.5) * 0.12 : 0; f.up = !i; f.big = i ? 0.82 : 1.12; f.who = i; hold.push(f); });
  }
  const fresh = () => { game = new Poker([1000, 1000, 1000, 1000]); lost = false; start(); };
  function act(what, to) {
    const i = game.turn, p = game.players[i], may = game.may(), was = p.chips; game.act(what, to); const gave = was - p.chips;
    if (what === "fold") { note(i, "Out"); sfx.tick(0, 0.2); for (const f of hold) if (f.who === i && i) { f.tx = 0; f.ty = middle; f.gone = true; } } else { note(i, what === "raise" ? (p.chips || !gave ? (i ? "Raises" : "You raise") : "Everything!") : may.call ? (p.chips || game.over ? (i ? "Goes along" : "You go along") : "Everything!") : i ? "Waits" : "You wait"); if (gave > 0) sfx.clack(0.35); else sfx.tock(1, 0.18); } clock = 0;
  }
  function lay() { while (board.length < game.board.length) { const i = board.length, f = fly.add(game.board[i], 0, -tall * 0.34, 0.12 + (i < 3 ? i * 0.12 : 0)); f.tx = (i - 2) * cw * 1.1; f.ty = middle; f.up = true; board.push(f); clock = Math.min(clock, -0.5); } }
  function end() {
    shown = true; const won = game.won.map((n, i) => [n, i]).filter(([n]) => n > 0).sort((a, b) => b[0] - a[0]), [n, i] = won[0], name = i ? `The ${who[i].toLowerCase()}` : "You", value = game.shown ? called(worth([...game.players[i].cards, ...game.board])).toLowerCase() : "";
    if (game.shown) for (const f of hold) if (!game.players[f.who].out) f.up = true;
    words = won.length > 1 && won[1][0] === n ? "They share the pot" : `${name} ${i ? "wins" : "win"} ${money(n)}${value ? ` with ${value}` : ""}`; clock = 0;
    if (game.won[0] > 0) { bits.add(0, seats[0].y - ch * 0.5, GOLD, 24, 260 * u, 3 * u); for (const k of [2, 5, 9]) sfx.chime(k, 0.25, (k - 2) * 0.04); } else sfx.tock(2, 0.22);
    if (mine) { best = game.won[0] > 0 && game.players[0].chips > 1000 && record.offer(game.players[0].chips); lost = game.players[0].chips < 20; }
  }
  fresh();
  const yours = () => mine && !game.over && game.turn === 0 && fly.still() && board.length === game.board.length;
  let odds = { key: "", n: 0 };
  return {
    now: () => ({ mine, over: game.over, turn: game.turn, chips: game.players.map((p) => p.chips), pot: game.pot, board: game.board.length, lost, words, yours: yours(), up: hold.map((f) => [f.who, f.up]), buttons: keys.list().map((b) => [b.id, b.x, b.y, b.on]) }),
    frame(pen, dt, { mouse }) {
      fly.move(dt); lay(); clock += dt; for (const n of notes) if (n) n.life -= dt; const ready = fly.still();
      if (ready && game.over && !shown && clock > 0.35) end(); else if (ready && shown && !lost && clock > (mine ? 60 : 3.2)) start();
      else if (ready && !game.over && !(mine && game.turn === 0) && clock > 0.95) act(...decide(game, bold[game.turn]));
      felt(pen); const p0 = game.players[0], beat = 0.5 + 0.5 * Math.sin(performance.now() / 260);
      for (let i = 1; i < 4; i++) { const s = seats[i], p = game.players[i], on = !game.over && game.turn === i; face(pen, who[i], s.x, s.y, r, on ? 0.4 + beat * 0.6 : 0, p.out && !game.over); const side = i === 2; say(pen, money(p.chips), side ? s.x - r - z * 0.5 : s.x, side ? s.y : s.y + r + z * 0.8, z * 0.95, GOLD, "600", side ? "right" : "center"); if (game.dealer === i) { pen.fillStyle = CREAM; disc(pen, s.x + r * 0.8, s.y + r * 0.75, r * 0.3); say(pen, "D", s.x + r * 0.8, s.y + r * 0.77, r * 0.38, DARK, "600"); } }
      for (const f of hold) { if (f.gone && Math.hypot(f.tx - f.x, f.ty - f.y) < 4) continue; fly.draw(pen, f, f.who === 0 && p0.out ? 0.55 : 1); } for (const f of board) fly.draw(pen, f);
      const pot = game.over ? 0 : game.pot - game.players.reduce((n, p) => n + p.bet, 0); if (pot) heap(pen, pot, 0, middle + ch * 0.5 + r * 0.75, 8.5 * u + 3);
      game.players.forEach((p, i) => { if (p.bet && !game.over) { const s = seats[i], x = i === 0 ? cw * 2 : i === 2 ? cw * 1.9 : s.cx * 0.94, y = i === 0 ? s.y - ch * 0.2 : i === 2 ? s.cy : s.cy + ch * 0.75; heap(pen, p.bet, x, y, 7 * u + 3); } });
      notes.forEach((n, i) => { if (n && n.life > 0) { pen.globalAlpha = Math.min(1, n.life * 3); const s = seats[i]; banner(pen, n.text, i ? clamp(s.x, -w / 2 + z * 3.4, w / 2 - z * 3.4) : -cw * 2.6, i === 2 ? s.y + r + z * 0.2 : i ? s.y - r - z * 0.9 : s.y, z * 0.85); pen.globalAlpha = 1; } });
      if (game.board.length > 2 && !p0.out && hold.length && !words) say(pen, called(worth([...p0.cards, ...game.board])), 0, seats[0].y + ch * 0.56 + z * 0.75, z * 0.95, "rgb(243 236 220 / .85)", "italic");
      if (game.dealer === 0) { pen.fillStyle = CREAM; disc(pen, cw * 1.55, seats[0].y + ch * 0.4, r * 0.3); say(pen, "D", cw * 1.55, seats[0].y + ch * 0.4 + 1, r * 0.38, DARK, "600"); }
      if (words) banner(pen, words, 0, middle - ch * 0.5 - z * 1.3, z * 1.05, game.won?.[0] > 0 ? GOLD : CREAM); bits.draw(pen, dt);
      say(pen, more(p0.chips, "chip"), -w / 2 + z * 1.1, under, z * 1.1, GOLD, "600", "left"); say(pen, best ? "Your best so far" : record.best ? `Best ${money(record.best)}` : "", w / 2 - z * 1.1, under, z * 0.85, "rgb(243 236 220 / .65)", "", "right");
      if (!mine) keys.set(pen, [["join", "Sit down and play", true, true]], 0, under, w * 0.5);
      else if (lost && shown) keys.set(pen, [["fresh", "Start again with 1,000", true, true]], 0, under, w * 0.5);
      else if (shown) keys.set(pen, [["next", "Next hand", true, true]], 0, under, w * 0.5);
      else { const on = yours(), may = on ? game.may() : { call: 0, to: 0 }, pot2 = game.pot + may.call, half = on && may.to ? clamp(Math.round((game.high + pot2 / 2) / 10) * 10, may.from, may.to) : 0, full = on && may.to ? clamp(Math.round((game.high + pot2) / 10) * 10, may.from, may.to) : 0;
        if (!p0.out && p0.chips > 0) keys.set(pen, [["fold", "Fold", on], ["call", may.call ? `Call ${money(may.call)}` : "Check", on, true], ...(half && half < may.to ? [["half", `Raise to ${money(half)}`, on]] : []), ...(full > half && full < may.to ? [["full", `Raise to ${money(full)}`, on]] : []), ...(may.to ? [["all", "All in", on]] : [])], 0, under, w * 0.62); else keys.clear();
        this.sizes = { half, full, all: may.to }; }
      keys.draw(pen, dt, mouse);
      if (yours() && mouse && Math.hypot(mouse.x - seats[0].x, mouse.y - seats[0].y) < ch * 0.7) { const key = `${game.board.length}${game.dealer}${p0.cards[0].suit}${p0.cards[0].rank}${p0.cards[1].rank}${game.players.map((p) => p.out)}`; if (odds.key !== key) odds = { key, n: chance(p0.cards, game.board, game.players.filter((p, i) => i && !p.out).length, 400) }; banner(pen, `${game.board.length > 2 ? `${called(worth([...p0.cards, ...game.board]))}: wins` : "Wins"} about ${Math.round(odds.n * 100)} times in 100`, 0, seats[0].y + ch * 0.56 + z * 0.75, z * 0.9); }
    },
    poke(x, y) {
      if (!mine) { mine = true; fresh(); sfx.clack(0.4); return; } const id = keys.hit(x, y);
      if (id === "fresh") fresh(); else if (id === "next" || (!id && shown && !lost && clock > 0.6)) start(); else if (id && yours()) act(id === "fold" || id === "call" ? id : "raise", this.sizes?.[id]);
    },
  };
}

// ---------------------------------------------------------------- Last leaf
const LEAF = [["#b8452f", "#f5ddc9"], ["#cf9b2f", "#fbf0cf"], ["#4c7d4f", "#dcead3"], ["#42678c", "#d6e4ef"]], SAID = ["red", "gold", "green", "blue"];
const LEAVES = [
  (p) => { p.beginPath(); [[0, -1], [0.2, -0.55], [0.46, -0.72], [0.42, -0.26], [0.95, -0.3], [0.72, 0.02], [0.86, 0.28], [0.3, 0.36], [0.07, 0.5], [0.07, 1], [-0.07, 1], [-0.07, 0.5], [-0.3, 0.36], [-0.86, 0.28], [-0.72, 0.02], [-0.95, -0.3], [-0.42, -0.26], [-0.46, -0.72], [-0.2, -0.55]].forEach(([x, y]) => p.lineTo(x, y)); p.closePath(); p.fill(); },        // maple
  (p) => { p.beginPath(); p.moveTo(-0.06, 1); p.lineTo(-0.06, 0.72); for (const [x, y, r] of [[-0.3, 0.45, 0.25], [-0.4, 0, 0.27], [-0.3, -0.46, 0.25]]) p.arc(x, y, r, PI * 0.6, PI * 1.55); p.arc(0, -0.72, 0.27, PI, 0); for (const [x, y, r] of [[0.3, -0.46, 0.25], [0.4, 0, 0.27], [0.3, 0.45, 0.25]]) p.arc(x, y, r, PI * 1.45, PI * 2.4); p.lineTo(0.06, 0.72); p.lineTo(0.06, 1); p.closePath(); p.fill(); },        // oak
  (p) => { for (let k = 0; k < 3; k++) { p.save(); p.rotate(k * PI * 2 / 3); p.beginPath(); p.moveTo(0, 0.04); p.bezierCurveTo(-0.72, -0.3, -0.5, -1.05, 0, -0.76); p.bezierCurveTo(0.5, -1.05, 0.72, -0.3, 0, 0.04); p.fill(); p.restore(); } p.beginPath(); p.moveTo(-0.05, 0); p.quadraticCurveTo(0.02, 0.6, 0.24, 0.98); p.lineTo(0.36, 0.92); p.quadraticCurveTo(0.12, 0.5, 0.06, 0); p.fill(); },      // clover
  (p) => { p.beginPath(); p.moveTo(0.02, -1); p.bezierCurveTo(0.62, -0.5, 0.58, 0.3, 0.05, 0.7); p.lineTo(0.05, 1); p.lineTo(-0.05, 1); p.lineTo(-0.05, 0.7); p.bezierCurveTo(-0.58, 0.3, -0.62, -0.5, 0.02, -1); p.fill(); },        // a long one
];
const leafAt = (p, k, x, y, r, a = 0, colour = LEAF[k][0]) => { p.save(); p.translate(x, y); p.rotate(a); p.scale(r, r); p.fillStyle = colour; LEAVES[k](p); p.restore(); };
/** The cards of Last leaf: paper with one big leaf, and the number in it. */
function leafLooks(cw, ch, sharp) {
  const made = new Map();
  const sign = (p, n, x, y, s, colour) => {                      // the four that do something are drawn, the others are numbers
    p.save(); p.translate(x, y); p.strokeStyle = p.fillStyle = colour; p.lineWidth = s * 0.15; p.lineCap = "round"; p.lineJoin = "round";
    if (n < 10) say(p, String(n), 0, s * 0.03, s * 1.25, colour, "700"); else if (n === TWO) say(p, "+2", 0, s * 0.03, s * 1.05, colour, "700"); else if (n === FOUR) say(p, "+4", 0, s * 0.03, s * 1.05, colour, "700");
    else if (n === SKIP) { p.beginPath(); p.arc(0, 0, s * 0.42, 0, 7); p.moveTo(-s * 0.29, s * 0.29); p.lineTo(s * 0.29, -s * 0.29); p.stroke(); }
    else if (n === TURN) for (const k of [0, PI]) { p.save(); p.rotate(k); p.beginPath(); p.arc(0, 0, s * 0.4, PI * 1.12, PI * 1.86); p.stroke(); p.translate(Math.cos(PI * 1.9) * s * 0.4, Math.sin(PI * 1.9) * s * 0.4); p.beginPath(); p.moveTo(-s * 0.2, -s * 0.04); p.lineTo(s * 0.02, s * 0.12); p.lineTo(s * 0.12, -s * 0.16); p.stroke(); p.restore(); }
    p.restore();
  };
  return (c) => {
    const key = c ? `${c.leaf},${c.n}` : "back"; if (made.has(key)) return made.get(key);
    const s = sheet(cw + 2, ch + 2, sharp, (p) => {
      p.translate(1, 1); const R = cw * 0.12, m = cw / 2, y = ch / 2; plate(p, 0, 0, cw, ch, R); p.fillStyle = c ? "#faf6ea" : "#2f2a23"; p.fill(); p.save(); p.clip();
      if (!c) { for (let k = 0; k < 11; k++) leafAt(p, k % 4, cw * (0.12 + 0.38 * (k % 3)), ch * (0.1 + 0.27 * Math.floor(k / 3)), cw * 0.15, k * 1.3, "rgb(220 199 154 / .34)"); }
      else if (c.leaf < 0) { [0, 1, 2, 3].forEach((k) => { const a = k * PI / 2 - PI * 0.75; leafAt(p, k, m + Math.cos(a) * cw * 0.25, y + Math.sin(a) * cw * 0.25, cw * 0.23, a + PI / 2); }); p.fillStyle = "#faf6ea"; disc(p, m, y, cw * (c.n === FOUR ? 0.2 : 0.1)); if (c.n === FOUR) sign(p, FOUR, m, y, cw * 0.28, "#2f2a23"); }
      else { p.fillStyle = LEAF[c.leaf][1]; p.fillRect(0, 0, cw, ch); leafAt(p, c.leaf, m, y, cw * 0.46, -0.12); sign(p, c.n, m, y - ch * (c.leaf === 2 ? 0.03 : 0.01), cw * 0.36, "#fffaf0"); }
      p.restore(); if (c) { const colour = c.leaf < 0 ? "#2f2a23" : LEAF[c.leaf][0]; for (const k of [0, 1]) { p.save(); if (k) { p.translate(cw, ch); p.rotate(PI); } if (c.n !== WILD) sign(p, c.n, cw * 0.17, ch * 0.105, cw * 0.19, colour); p.restore(); } }
      plate(p, 0.4, 0.4, cw - 0.8, ch - 0.8, R); p.strokeStyle = "rgb(0 0 0 / .35)"; p.lineWidth = Math.max(0.7, cw * 0.012); p.stroke();
    }); made.set(key, s); return s;
  };
}
function lastleafToy(w, tall) {
  const u = Math.min(w / 860, tall / 560), cw = Math.min(w / 9.5, tall * 0.168), ch = cw * 1.45, look = leafLooks(cw, ch, Math.min(2.2, Math.max(1.1, 1100 / tall))), fly = flights(look, cw, ch), z = clamp(16 * u, 11.5, 23), keys = buttons(z), felt = table(w, tall, ["#6a5442", "#46372c"], 0, -tall * 0.075, w * 0.82, tall * 0.62), record = scores("lastleaf"), bits = sparks(), r = clamp(Math.min(tall * 0.06, w * 0.08), 17, 40), side = Math.min(w * 0.44, w / 2 - r * 1.3);
  const seats = [{ x: 0, y: tall / 2 - ch * 0.62 }, { x: -side, y: -tall * 0.08 }, { x: 0, y: -tall * 0.425 }, { x: side, y: -tall * 0.08 }], who = ["You", "Fox", "Owl", "Hedgehog"], stock = [-cw * 0.72, -tall * 0.085], pile = [cw * 0.72, -tall * 0.085];
  let mine = false, game, look2 = new Map(), clock = 0, asks = null, notes = [], ended = false, wins = 0, best = false, spin = 0, under = [], words = "";
  const note = (i, text) => { notes[i] = { text, life: 1.6 }; }, of = (c) => look2.get(c), order = (c) => (c.leaf < 0 ? 9 : c.leaf) * 20 + c.n;
  function place() {
    game.hands.forEach((hand, i) => {
      const s = seats[i], n = hand.length;
      if (!i) { hand.sort((a, b) => order(a) - order(b)); const step = Math.min(cw * 0.86, (w * 0.9 - cw) / Math.max(1, n - 1)); hand.forEach((c, k) => { const f = of(c), t = k - (n - 1) / 2; f.tx = t * step; f.ty = s.y + Math.abs(t / Math.max(6, n)) * ch * 0.12; f.ta = t * Math.min(0.03, 0.2 / n); f.big = 1; f.up = true; f.at = k; }); return; }
      const step = Math.min(cw * 0.2, cw * 1.7 / Math.max(1, n)); hand.forEach((c, k) => { const f = of(c), t = k - (n - 1) / 2, side = i === 2 ? 0 : i === 1 ? 1 : -1; f.tx = side ? s.x + side * (r + cw * 0.62) : s.x + r + cw * 0.55 + k * step; f.ty = side ? s.y + t * step : s.y + ch * 0.06; f.ta = side ? side * PI / 2 : t * 0.02; f.big = 0.56; f.up = false; f.at = k; });
    });
  }
  function start() {
    game = new LastLeaf(4); fly.all.clear(); look2 = new Map(); under = [game.top]; asks = null; ended = false; words = ""; best = false; clock = -1.6;
    game.hands.forEach((hand, i) => hand.forEach((c, k) => look2.set(c, fly.add(c, ...stock, 0.03 + (k * 4 + i) * 0.035)))); const f = fly.add(game.top, ...stock, 1.05); [f.tx, f.ty] = pile; f.up = true; look2.set(game.top, f); game.turn = Math.floor(Math.random() * 4); place();
  }
  function onPile(c) { const f = of(c); f.tx = pile[0] + between(-4, 4) * u; f.ty = pile[1] + between(-4, 4) * u; f.ta = between(-0.22, 0.22); f.big = 1; f.up = true; f.up2 = 0; under.push(c); while (under.length > 5) { const old = under.shift(); fly.drop(of(old)); look2.delete(old); } }
  const arrive = (cards) => cards.forEach((c, k) => { const old = look2.get(c); if (old) { fly.drop(old); under = under.filter((x) => x !== c); } look2.set(c, fly.add(c, ...stock, 0.05 + k * 0.1)); });
  function lay(c, leaf) {
    const said = game.lay(c, leaf); if (!said) return; onPile(c); asks = null; clock = 0; sfx.tock(c.leaf < 0 ? 7 : c.leaf * 2, 0.28);
    if (c.leaf < 0) { note(said.who, `Asks for ${SAID[leaf]}`); bits.add(...pile, LEAF[leaf][0], 16, 190 * u, 3 * u); sfx.chime(leaf * 2 + 2, 0.2); } if (c.n === TURN) { spin = 1; sfx.whoosh(0.25); }
    if (said.got.length) { arrive(said.got); note(said.hit, `Takes ${said.got.length}`); sfx.thud(0.25); } else if (game.owed) { note(said.who, `+${game.owed} so far`); sfx.thud(0.18); } else if (c.n === SKIP) note(said.hit, "Has to wait");
    if (game.hands[said.who].length === 1) { note(said.who, "Last leaf!"); sfx.chime(8, 0.26); } place();
    if (game.winner >= 0) { ended = true; const won = game.winner === 0; if (mine) { wins = won ? wins + 1 : 0; best = won && record.offer(wins); } words = won ? "You win" : `The ${who[game.winner].toLowerCase()} wins`; if (won) { for (let k = 0; k < 4; k++) bits.add(between(-60, 60) * u, 0, LEAF[k][0], 16, 380 * u, 4 * u); for (const k of [4, 7, 9, 12]) sfx.chime(k, 0.26, (k - 4) * 0.035); } else sfx.tock(0, 0.25); }
  }
  function draw() { const i = game.turn, got = game.draw(); clock = 0; arrive(got); place(); sfx.tick(2, 0.2); if (game.turn !== i) note(i, got.length > 1 ? `Takes ${got.length}` : "Takes one"); }
  start(); const yours = () => mine && !ended && game.turn === 0 && clock > 0 && fly.still();
  const under2 = (mouse) => { if (!mouse || !yours() || asks) return null; let found = null; for (const c of game.hands[0]) { const f = of(c); if (Math.abs(mouse.x - f.x) < cw / 2 && mouse.y > f.y - ch / 2 && mouse.y < f.y + ch) found = !found || Math.abs(mouse.x - f.x) <= Math.abs(mouse.x - of(found).x) - cw * 0.1 || f.at > of(found).at ? c : found; } return found; };
  const petal = (k) => [(k - 1.5) * cw * 0.95, pile[1] + ch * 0.02];
  return {
    now: () => ({ mine, turn: game.turn, ended, winner: game.winner, wins, asks: Boolean(asks), leaf: game.leaf, owed: game.owed, yours: yours(), drawn: Boolean(game.drawn), counts: game.hands.map((h) => h.length), hand: game.hands[0].map((c) => ({ ...c, fits: game.fits(c) && (!game.drawn || game.drawn === c), x: of(c).x, y: of(c).y })), stock, petals: [0, 1, 2, 3].map(petal) }),
    frame(pen, dt, { mouse }) {
      fly.move(dt); clock += dt; spin = Math.max(0, spin - dt * 1.2); for (const n of notes) if (n) n.life -= dt; const ready = fly.still(), over = under2(mouse);
      if (ended && clock > (mine ? 90 : 3)) start();
      if (!ended && ready && !(mine && game.turn === 0) && clock > (game.drawn ? 0.35 : 0.85)) { const pick = game.choose(); if (pick) lay(...pick); else if (game.drawn) { game.pass(); clock = 0; } else draw(); }
      felt(pen); const beat = 0.5 + 0.5 * Math.sin(performance.now() / 260);
      // which way it goes round, and which colour counts
      const a = performance.now() / 5200 * game.way, big = Math.min(w * 0.3, tall * 0.26); pen.save(); pen.translate(0, pile[1]); pen.scale(1.35, 0.86); pen.strokeStyle = `rgb(243 236 220 / ${0.13 + spin * 0.4})`; pen.lineWidth = 2; pen.lineCap = "round"; for (let k = 0; k < 4; k++) { const from = a + k * PI / 2, to = from + 1.05 * game.way; pen.beginPath(); pen.arc(0, 0, big, Math.min(from, to), Math.max(from, to)); pen.stroke(); pen.save(); pen.translate(Math.cos(to) * big, Math.sin(to) * big); pen.rotate(to + (game.way > 0 ? PI / 2 : -PI / 2)); pen.beginPath(); pen.moveTo(-8 * u, -6 * u); pen.lineTo(2 * u, 0); pen.lineTo(-8 * u, 6 * u); pen.stroke(); pen.restore(); } pen.restore();
      for (let i = 1; i < 4; i++) { const s = seats[i], on = !ended && game.turn === i; face(pen, who[i], s.x, s.y, r, on ? 0.4 + beat * 0.6 : 0); }
      const must = yours() && !game.drawn && !game.hands[0].some((c) => game.fits(c)); for (let k = 0; k < 4; k++) pen.drawImage(look(null), stock[0] - cw / 2 - k, stock[1] - ch / 2 - k * 1.3, cw + 2, ch + 2); if (must || (yours() && mouse && Math.abs(mouse.x - stock[0]) < cw / 2 && Math.abs(mouse.y - stock[1]) < ch / 2 && !game.drawn)) { pen.strokeStyle = GOLD; pen.globalAlpha = must ? 0.4 + beat * 0.6 : 1; pen.lineWidth = 2.5; plate(pen, stock[0] - cw / 2 - 6, stock[1] - ch / 2 - 8, cw + 10, ch + 12, cw * 0.16); pen.stroke(); pen.globalAlpha = 1; }
      for (const c of under) fly.draw(pen, of(c)); if (game.top.leaf < 0 && !asks && of(game.top).face === 1) { pen.fillStyle = "#faf6ea"; disc(pen, pile[0] + cw * 0.62, pile[1] - ch * 0.42, cw * 0.27); leafAt(pen, game.leaf, pile[0] + cw * 0.62, pile[1] - ch * 0.42, cw * 0.19); }
      if (game.owed && !ended) { const x = pile[0] + cw * 0.62, y = pile[1] + ch * 0.42; pen.fillStyle = GOLD; disc(pen, x, y, cw * 0.29 * (1 + beat * 0.06)); say(pen, `+${game.owed}`, x, y + 1, cw * 0.3, DARK, "700"); }
      for (let i = 3; i > 0; i--) for (const c of game.hands[i]) fly.draw(pen, of(c));
      for (let i = 1; i < 4; i++) { const s = seats[i], n = game.hands[i].length; pen.fillStyle = n === 1 ? GOLD : CREAM; disc(pen, s.x + r * 0.8, s.y + r * 0.75, r * 0.36); say(pen, String(n), s.x + r * 0.8, s.y + r * 0.77, r * 0.46, DARK, "700"); }
      const turn = yours() && !asks; for (const c of game.hands[0]) { const f = of(c), can = game.fits(c) && (!game.drawn || game.drawn === c); f.up2 = turn && can ? (c === over ? 1.6 : 0.55) : 0; fly.draw(pen, f, turn && !can ? 0.62 : 1); }
      notes.forEach((n, i) => { if (n && n.life > 0) { pen.globalAlpha = Math.min(1, n.life * 3); const s = seats[i]; banner(pen, n.text, i ? clamp(s.x, -w / 2 + z * 4, w / 2 - z * 4) : 0, i === 2 ? s.y + r + z * 0.7 : i ? s.y - r - z * 0.9 : s.y - ch * 0.82, z * 0.9); pen.globalAlpha = 1; } });
      bits.draw(pen, dt);
      if (asks) { pen.fillStyle = "rgb(20 18 15 / .84)"; plate(pen, -cw * 2.15, pile[1] - ch * 0.72, cw * 4.3, ch * 1.24, cw * 0.3); pen.fill(); say(pen, "Which colour?", 0, pile[1] - ch * 0.5, z * 1.05); for (let k = 0; k < 4; k++) { const [x, y] = petal(k), on = mouse && Math.hypot(mouse.x - x, mouse.y - y) < cw * 0.46; pen.fillStyle = LEAF[k][1]; disc(pen, x, y, cw * (on ? 0.45 : 0.4)); leafAt(pen, k, x, y, cw * (on ? 0.33 : 0.29)); } }
      if (turn && game.drawn) keys.set(pen, [["keep", "Keep it", true]], cw * 2.6, pile[1], w * 0.3); else if (turn && game.owed) keys.set(pen, [["take", `Take ${game.owed}`, true]], cw * 2.6, pile[1], w * 0.3); else if (ended && mine) keys.set(pen, [["again", "Deal again", true, true]], 0, pile[1] + ch * 0.95, w * 0.5); else if (!mine) keys.set(pen, [["join", "Play along", true, true]], 0, pile[1] + ch * 0.95, w * 0.5); else keys.clear();
      if (words) banner(pen, best ? `${words}. ${more(wins, "win")} in a row, your best` : wins > 1 && game.winner === 0 ? `${words}. ${wins} in a row` : words, 0, pile[1] - ch * 0.8, z * 1.2, game.winner === 0 ? GOLD : CREAM); keys.draw(pen, dt, mouse);
      if (mine && record.best) say(pen, `Best ${record.best} in a row`, w / 2 - z, -tall / 2 + z * 1.1, z * 0.8, "rgb(243 236 220 / .6)", "", "right");
    },
    poke(x, y) {
      if (!mine) { mine = true; start(); sfx.clack(0.3); return; } if (ended) { if (clock > 0.6) start(); return; } if (!yours()) return;
      if (asks) { const k = [0, 1, 2, 3].find((n) => Math.hypot(x - petal(n)[0], y - petal(n)[1]) < cw * 0.5); if (k === undefined) asks = null; else lay(asks, k); return; }
      const key = keys.hit(x, y); if (key === "keep") { game.pass(); clock = 0; sfx.tick(1, 0.2); return; } if (key === "take") { draw(); return; }
      const c = under2({ x, y }); if (c) { if (!game.fits(c) || (game.drawn && game.drawn !== c)) { sfx.thud(0.15); return; } if (c.leaf < 0 && game.hands[0].length > 1) { asks = c; sfx.tick(5, 0.2); } else lay(c, 0); return; }
      if (!game.drawn && Math.abs(x - stock[0]) < cw * 0.6 && Math.abs(y - stock[1]) < ch * 0.6) draw();
    },
  };
}

export const CARDS = {
  blackjack: { name: "Blackjack", since: "1.17", hint: "Get closer to 21 than the dealer, but not over it. Play chips only. How many can you make out of 500?", make: blackjackToy },
  poker: { name: "Poker", since: "1.17", hint: "Texas hold'em against a bold fox, a careful owl and a hedgehog. Point at your cards to see how good they are. Play chips only.", make: pokerToy },
  lastleaf: { name: "Last leaf", since: "1.17", hint: "Lay a leaf of the same colour or number. The first one without cards wins. If nothing fits, take one from the pile. Pass a +2 on with another +2.", make: lastleafToy },
};
