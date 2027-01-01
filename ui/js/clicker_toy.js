// A clicker: one acorn to click, helpers that gather more by themselves, and a new forest when this one is rich enough. It goes on while the app is closed. The game is kept in this browser store only, and never sent anywhere.
import { between, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { state } from "./state.js";
import { plate, sheet } from "./table_toys.js";
import { banner, buttons } from "./card_toys.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc", GOLD = "#dcc79a", DIM = "rgb(243 236 220 / .62)";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };
/** id: [sign, name, what the first one costs, acorns a second]. Each one more costs 15% more. */
export const HELPERS = {
  squirrel: ["🐿️", "Squirrel", 15, 0.2], jay: ["🐦", "Jay", 120, 1.5], oak: ["🌳", "Oak tree", 1300, 10], barn: ["🏠", "Acorn barn", 14e3, 90], mill: ["⚙️", "Acorn mill", 160e3, 750],
  bakery: ["🥧", "Bakery", 1.9e6, 8000], train: ["🚂", "Acorn train", 24e6, 85e3], moon: ["🌕", "Oaks on the moon", 320e6, 1.1e6],
};
const IDS = Object.keys(HELPERS), STEPS = [10, 25, 50, 100, 150, 200, 300], GROWS = 1.15, AWAY = 8 * 3600, RICH = 1e6;
const WORDS = ["", "", "million", "billion", "trillion", "quadrillion", "quintillion", "sextillion"];
/** A number that can still be read when it is huge. */
export function many(n, fine = false) {
  if (n < 1e6) return n < 100 && fine && n % 1 ? n.toFixed(1) : Math.floor(n + 1e-6).toLocaleString("en");
  const k = Math.floor(Math.log10(n) / 3 + 1e-9); return k < WORDS.length ? `${(n / 1000 ** k).toFixed(2)} ${WORDS[k]}` : n.toExponential(2).replace("e+", " e");
}
export const fresh = () => ({ acorns: 0, total: 0, ever: 0, seeds: 0, paw: 0, own: Object.fromEntries(IDS.map((id) => [id, 0])), at: Date.now() });
export const cost = (g, id) => (id === "paw" ? Math.ceil(50 * 6 ** g.paw) : Math.ceil(HELPERS[id][2] * GROWS ** g.own[id]));
const times = (n) => 2 ** STEPS.filter((s) => n >= s).length, lucky = (g) => 1 + g.seeds * 0.1;
export const each = (g, id) => HELPERS[id][3] * times(g.own[id]) * lucky(g);
export const rate = (g) => IDS.reduce((sum, id) => sum + g.own[id] * each(g, id), 0);
/** What one click gives: a little of the helpers too, so that clicking is always worth it. */
export const click = (g) => 2 ** g.paw * lucky(g) + rate(g) * 0.03;
/** How many golden seeds a new forest would begin with, more than now. */
export const waiting = (g) => Math.floor(Math.cbrt(g.total / RICH));
const gain = (g, n) => { g.acorns += n; g.total += n; g.ever += n; };
/** A game from the store may be from another version, or broken. */
function load() {
  try { const g = JSON.parse(localStorage.getItem("toy-clicker-save")), base = fresh(); if (!g || typeof g !== "object") return null; const made = { ...base, ...g, own: { ...base.own, ...g.own } }; return [made.acorns, made.total, made.ever, made.seeds, made.paw, made.at, ...IDS.map((id) => made.own[id])].every((n) => Number.isFinite(n) && n >= 0) ? made : null; } catch { return null; }
}

/** The acorn, painted once: a cap with scales, and a shiny nut. */
const acorn = (S) => sheet(S, S, Math.min(2, Math.max(1, 360 / S)), (p) => {
  p.scale(S, S); const nut = () => { p.beginPath(); p.moveTo(0.16, 0.4); p.bezierCurveTo(0.14, 0.72, 0.36, 0.86, 0.5, 0.975); p.bezierCurveTo(0.64, 0.86, 0.86, 0.72, 0.84, 0.4); p.closePath(); };
  const wood = p.createRadialGradient(0.38, 0.5, 0.02, 0.5, 0.58, 0.48); wood.addColorStop(0, "#f2b765"); wood.addColorStop(0.45, "#cf8537"); wood.addColorStop(1, "#7c431b"); nut(); p.fillStyle = wood; p.fill(); p.save(); nut(); p.clip();
  p.strokeStyle = "rgb(90 44 14 / .16)"; p.lineWidth = 0.008; for (let k = -4; k <= 4; k++) { p.beginPath(); p.moveTo(0.5 + k * 0.085, 0.38); p.quadraticCurveTo(0.5 + k * 0.095, 0.72, 0.5, 0.98); p.stroke(); }
  const shade = p.createLinearGradient(0, 0.4, 0, 0.56); shade.addColorStop(0, "rgb(50 22 6 / .6)"); shade.addColorStop(1, "rgb(50 22 6 / 0)"); p.fillStyle = shade; p.fillRect(0, 0.38, 1, 0.2); p.fillStyle = "rgb(255 250 232 / .5)"; p.beginPath(); p.ellipse(0.31, 0.6, 0.035, 0.11, 0.16, 0, 7); p.fill(); p.fillStyle = "rgb(255 250 232 / .32)"; p.beginPath(); p.ellipse(0.35, 0.765, 0.018, 0.03, -0.35, 0, 7); p.fill(); p.restore();
  p.strokeStyle = "#5d3a20"; p.lineWidth = 0.055; p.lineCap = "round"; p.beginPath(); p.moveTo(0.5, 0.16); p.quadraticCurveTo(0.5, 0.08, 0.565, 0.045); p.stroke();
  const cap = () => { p.beginPath(); p.moveTo(0.09, 0.42); p.bezierCurveTo(0.07, 0.2, 0.3, 0.12, 0.5, 0.12); p.bezierCurveTo(0.7, 0.12, 0.93, 0.2, 0.91, 0.42); p.quadraticCurveTo(0.5, 0.53, 0.09, 0.42); p.closePath(); }; const bark = p.createRadialGradient(0.36, 0.2, 0.02, 0.5, 0.34, 0.5); bark.addColorStop(0, "#a5764a"); bark.addColorStop(0.5, "#7a4f2c"); bark.addColorStop(1, "#45280f"); cap(); p.fillStyle = bark; p.fill(); p.save(); cap(); p.clip();
  for (let r = 0; r < 7; r++) for (let k = -8; k <= 8; k++) { const t = r / 6, x = 0.5 + (k + (r % 2) * 0.5) * (0.035 + t * 0.032), y = 0.13 + t * 0.32 - Math.abs(x - 0.5) ** 2 * 0.28; p.fillStyle = "rgb(40 20 6 / .2)"; p.beginPath(); p.ellipse(x, y + 0.012, 0.031, 0.027, 0, 0, 7); p.fill(); p.fillStyle = "rgb(232 190 140 / .17)"; p.beginPath(); p.ellipse(x, y, 0.027, 0.021, 0, 0, 7); p.fill(); } p.restore();
});

function clickerToy(w, tall) {
  const wide = w > tall * 1.05, z = clamp(Math.min(w / 46, tall / 32), 10.5, 20), sideW = wide ? w * 0.53 : w, sideH = wide ? tall : tall * 0.5, shopX = wide ? w / 2 - w * 0.47 : -w / 2 + z * 0.6, shopY = wide ? -tall / 2 + z * 0.9 : -tall / 2 + sideH + z * 0.2, shopW = (wide ? w * 0.47 : w - z * 0.6) - z * 0.6, shopH = tall / 2 - z * 0.6 - shopY;
  const rows = IDS.length + 1, cols = !wide || shopH / rows < z * 2.9 ? 2 : 1, rowH = Math.min(z * 4.1, shopH / Math.ceil(rows / cols)), colW = shopW / cols, cx = wide ? -w / 2 + sideW / 2 : 0, top = -tall / 2 + z * 1.9;
  const S = Math.min(sideW * 0.62, sideH - z * (wide ? 13 : 10.5)), cy = -tall / 2 + z * 6.3 + S / 2 + (wide ? (sideH - z * 13 - S) / 2 : 0), nut = acorn(S), small = acorn(Math.max(14, z * 1.5)), record = scores("clicker"), bits = sparks(), keys = buttons(z * 0.92);
  const signs = {}, sign = (id) => (signs[id] ||= sheet(z * 2.6, z * 2.6, 2, (p) => { p.fillStyle = "rgb(243 236 220 / .16)"; p.beginPath(); p.arc(z * 1.3, z * 1.3, z * 1.25, 0, 7); p.fill(); p.font = `${z * 1.55}px "Segoe UI Emoji", "Apple Color Emoji", sans-serif`; p.textAlign = "center"; p.textBaseline = "middle"; p.fillStyle = "#fff"; p.fillText(id === "paw" ? "🐾" : HELPERS[id][0], z * 1.3, z * 1.38); }));
  const back = sheet(w, tall, Math.min(1.5, Math.max(1, 900 / tall)), (p) => {
    const g = p.createLinearGradient(0, 0, 0, tall); g.addColorStop(0, "#2c4a3c"); g.addColorStop(1, "#16271f"); p.fillStyle = g; p.fillRect(0, 0, w, tall); const gx = cx + w / 2, gy = cy + tall / 2, glow = p.createRadialGradient(gx, gy, 0, gx, gy, S * 1.15); glow.addColorStop(0, "rgb(244 205 130 / .34)"); glow.addColorStop(1, "rgb(244 205 130 / 0)"); p.fillStyle = glow; p.fillRect(0, 0, w, tall);
  });
  const saved = load(); let g = saved || fresh(), mine = Boolean(saved), notes = [], rain = [], squash = 0, shown = 0, gold = null, soon = between(25, 50), rush = 0, held = null, wait = 0.6, message = null, sure = 0, since = 0, dirty = false, clock = 0, drip = 0;
  const places = ["paw", ...IDS].map((id, i) => ({ id, x: shopX + (i % cols) * colW, y: shopY + Math.floor(i / cols) * rowH }));
  /** Only what can be reached soon is named. The rest waits as a shadow. */
  const known = (id) => id === "paw" || g.own[id] > 0 || g.total >= HELPERS[id][2] * 0.25 || IDS.indexOf(id) === 0;
  const on = (x, y) => Math.hypot((x - cx) / 0.44, (y - cy) / 0.5) < S, over = (x, y) => places.find((p) => x > p.x && x < p.x + colW - z * 0.4 && y > p.y && y < p.y + rowH - z * 0.3)?.id;
  function save() { since = 0; dirty = false; if (!mine || state.private) return; try { localStorage.setItem("toy-clicker-save", JSON.stringify(g)); } catch { /* then it lives only until the toy is left */ } record.offer(Math.floor(g.ever)); }
  /** The helpers work by the clock, so fast forward gives nothing, and what they gathered meanwhile is there when you come back. */
  function pass() { const now = Date.now(), gone = clamp((now - g.at) / 1000, 0, AWAY), got = rate(g) * gone; g.at = now; if (got) gain(g, got * (rush > 0 && gone < 5 ? 7 : 1)); return gone > 60 ? got : 0; }
  if (mine) { const got = pass(); if (got >= 1) { message = { text: `Your helpers gathered ${many(got)} meanwhile`, t: 5 }; save(); } } else { g.acorns = g.total = 400; g.own.squirrel = 4; }
  function hit(x, y) { const n = click(g) * (rush > 0 ? 7 : 1); gain(g, n); dirty = true; squash = 1; sfx.tock(Math.floor(between(0, 5)), 0.26); if (notes.length < 40) notes.push({ x: x + between(-0.05, 0.05) * S, y, t: 0, text: `+${many(n, true)}` }); bits.add(x, y, "#e9b25f", 5, S * 0.9, z * 0.16); }
  function buy(id) {
    const price = cost(g, id); if (!known(id) || g.acorns < price) return false; g.acorns -= price; if (id === "paw") g.paw++; else g.own[id]++; const p = places.find((q) => q.id === id), step = id !== "paw" && STEPS.includes(g.own[id]); bits.add(p.x + z * 1.6, p.y + rowH / 2, GOLD, 8, z * 9, z * 0.15);
    if (step) { message = { text: `${g.own[id]} × ${HELPERS[id][1]}: each gathers twice as much`, t: 3.5 }; for (const k of [4, 7, 11]) sfx.chime(k, 0.22, (k - 4) * 0.03); } else sfx.clack(0.35); if (mine) save(); return true;
  }
  function plant() { const n = waiting(g); if (n <= g.seeds) return; const ever = g.ever; g = { ...fresh(), ever, seeds: n }; sure = 0; gold = null; rush = 0; message = { text: `A new forest. Everything gathers ${n * 10}% more`, t: 5 }; sfx.party(); save(); }
  function shine() { rush = 15; gold = null; soon = between(50, 110); const n = Math.max(click(g) * 15, rate(g) * 45); gain(g, n); dirty = true; message = { text: `A golden acorn! +${many(n)}, and seven times as much for 15 seconds`, t: 4 }; for (const k of [0, 4, 7, 12]) sfx.chime(k, 0.25, k * 0.03); }
  return {
    now: () => ({ mine, game: g, rate: rate(g), click: click(g), gold: gold && [gold.x, gold.y], acorn: [cx, cy], rows: places.map((p) => [p.id, p.x + colW * 0.4, p.y + rowH * 0.45, rowH]), buttons: keys.list().map((b) => [b.id, b.x, b.y]), message: message?.text || "" }),
    frame(pen, dt, { mouse }) {
      clock += dt; squash *= Math.exp(-dt * 11); rush = Math.max(0, rush - dt); sure = Math.max(0, sure - dt);
      if (mine) { pass(); if ((since += dt) > (dirty ? 1 : 8)) save(); }
      else { gain(g, rate(g) * dt * 10); g.at = Date.now(); if ((wait -= dt) < 0) { wait = between(0.14, 0.3); hit(cx + between(-0.2, 0.2) * S, cy + between(-0.2, 0.2) * S); const best = ["paw", ...IDS].filter((id) => known(id) && cost(g, id) <= g.acorns).pop(); if (best && Math.random() < 0.3) buy(best); if (g.total > 5e9) { g = fresh(); g.acorns = g.total = 400; g.own.squirrel = 4; } } }
      if (gold) { gold.t -= dt; gold.x += gold.v * dt; if (gold.t < 0) { gold = null; soon = between(40, 90); } } else if (mine && (soon -= dt) < 0) gold = { x: cx - sideW * 0.38, y: cy + between(-0.3, 0.3) * S, v: sideW * 0.76 / 13, t: 13 };
      if (held) { if (!mouse?.down || over(mouse.x, mouse.y) !== held.id) held = null; else if ((held.t += dt) > 0.45) { held.t = 0.36; if (!buy(held.id)) held = null; } }
      shown += (g.acorns - shown) * (1 - Math.exp(-dt * 12)); if (Math.abs(shown - g.acorns) < Math.max(0.5, g.acorns * 1e-4)) shown = g.acorns;
      pen.drawImage(back, -w / 2, -tall / 2, w, tall); const speed = rate(g) * (rush > 0 ? 7 : 1);
      // acorns fall behind it, more of them the more there are to gather
      if (speed > 0 && (drip -= dt) < 0 && rain.length < 46) { drip = 1 / clamp(1 + Math.log10(speed + 1) * 3.2, 1, 24); rain.push({ x: cx + between(-0.48, 0.48) * sideW, y: -tall / 2 - z * 2, v: between(0.28, 0.5) * tall, a: between(0, 7), s: between(-2, 2), k: between(0.6, 1) }); }
      pen.save(); pen.beginPath(); pen.rect(cx - sideW / 2, -tall / 2, sideW, sideH); pen.clip(); rain = rain.filter((r) => { r.y += r.v * dt; r.a += r.s * dt; const s = Math.max(14, z * 1.5) * r.k; pen.save(); pen.globalAlpha = 0.42; pen.translate(r.x, r.y); pen.rotate(r.a); pen.drawImage(small, -s / 2, -s / 2, s, s); pen.restore(); return r.y < -tall / 2 + sideH + z * 2; }); pen.restore();
      say(pen, `${many(shown)} ${Math.floor(g.acorns) === 1 ? "acorn" : "acorns"}`, cx, top, Math.min(z * 2.1, sideW * 0.075), CREAM, "700"); say(pen, `${many(speed, true)} a second${g.seeds ? `  ·  ${g.seeds} golden ${g.seeds === 1 ? "seed" : "seeds"}, +${g.seeds * 10}%` : ""}`, cx, top + z * 2.1, z, rush > 0 ? "#ffd977" : DIM);
      const near = mouse && on(mouse.x, mouse.y), grow = 1 + Math.sin(clock * 1.7) * 0.008 + (near ? 0.025 : 0); pen.save(); pen.translate(cx, cy); if (rush > 0) { pen.rotate(clock * 0.5); pen.fillStyle = "rgb(255 217 119 / .16)"; for (let k = 0; k < 12; k++) { pen.beginPath(); pen.moveTo(0, 0); pen.arc(0, 0, S * 0.66, k * PI / 6, k * PI / 6 + 0.22); pen.fill(); } pen.rotate(-clock * 0.5); }
      pen.fillStyle = "rgb(0 0 0 / .26)"; pen.beginPath(); pen.ellipse(0, S * 0.51, S * 0.25 * (1 + squash * 0.1), S * 0.03, 0, 0, 7); pen.fill(); pen.scale(grow * (1 + squash * 0.05), grow * (1 - squash * 0.07)); pen.drawImage(nut, -S / 2, -S / 2, S, S); pen.restore();
      for (const p of places) {
        const { id } = p, paw = id === "paw", seen = known(id), price = cost(g, id), can = seen && g.acorns >= price, hot = can && mouse && over(mouse.x, mouse.y) === id, W = colW - z * 0.4, H = rowH - z * 0.35; pen.globalAlpha = seen ? 1 : 0.45; pen.fillStyle = hot ? "rgb(220 199 154 / .3)" : can ? "rgb(220 199 154 / .17)" : "rgb(0 0 0 / .24)"; plate(pen, p.x, p.y, W, H, z * 0.5); pen.fill(); if (can) { pen.strokeStyle = "rgb(220 199 154 / .55)"; pen.lineWidth = 1; pen.stroke(); }
        if (!seen) { say(pen, "?", p.x + z * 1.6, p.y + H / 2, z * 1.5, DIM, "700"); pen.globalAlpha = 1; continue; } pen.globalAlpha = can ? 1 : 0.62; pen.drawImage(sign(id), p.x + z * 0.3, p.y + H / 2 - z * 1.3, z * 2.6, z * 2.6); const tight = cols > 1 || W < z * 17, name = paw ? "Stronger paw" : HELPERS[id][1], size = z * (tight ? 0.92 : 1.05), left = p.x + z * 3.2;
        say(pen, name, left, p.y + H * 0.31, size, CREAM, "600", "left"); say(pen, `${many(price)}`, left, p.y + H * 0.71, size * 0.95, can ? GOLD : DIM, "600", "left"); const n = paw ? g.paw : g.own[id]; if (n) say(pen, `${n}`, p.x + W - z * 0.6, p.y + H * (tight ? 0.31 : 0.33), z * (tight ? 1.05 : 1.4), CREAM, "700", "right");
        if (!tight) say(pen, paw ? `a click gives ${many(click(g), true)}` : `${many(each(g, id), true)} a second each`, p.x + W - z * 0.6, p.y + H * 0.73, z * 0.82, DIM, "", "right"); pen.globalAlpha = 1;
      }
      if (gold) { const s = z * 3.6, t = Math.min(1, gold.t * 2, (13 - gold.t) * 2); pen.save(); pen.globalAlpha = t; pen.translate(gold.x, gold.y + Math.sin(clock * 3) * z * 0.6); pen.fillStyle = "rgb(255 217 119 / .3)"; pen.beginPath(); pen.arc(0, 0, s * (0.72 + Math.sin(clock * 6) * 0.06), 0, 7); pen.fill(); pen.rotate(Math.sin(clock * 2.4) * 0.3); pen.drawImage(nut, -s / 2, -s / 2, s, s); pen.restore(); pen.strokeStyle = `rgb(255 217 119 / ${t * 0.9})`; pen.lineWidth = z * 0.16; pen.beginPath(); pen.arc(gold.x, gold.y + Math.sin(clock * 3) * z * 0.6, s * 0.72, 0, 7); pen.stroke(); }
      bits.draw(pen, dt); notes = notes.filter((n) => (n.t += dt * 1.15) < 1); for (const n of notes) { pen.globalAlpha = 1 - n.t * n.t; say(pen, n.text, n.x, n.y - n.t * S * 0.42, z * 1.35, "#ffe9b8", "700"); } pen.globalAlpha = 1;
      const low = -tall / 2 + sideH - z * 1.7, more = mine ? waiting(g) : 0; if (more > g.seeds) keys.set(pen, [["plant", sure > 0 ? "Press again: acorns and helpers start at nothing" : `Plant a new forest: ${more} golden ${more === 1 ? "seed" : "seeds"}, +${more * 10}%`, true, sure > 0]], cx, low, sideW * 0.92); else keys.clear(); keys.draw(pen, dt, mouse);
      if (!mine) say(pen, "Click the acorn to start your own", cx, low, z * 1.05, GOLD, "600"); if (message && (message.t -= dt) > 0) { pen.globalAlpha = Math.min(1, message.t * 2); const size = Math.min(z * 1.1, sideW / message.text.length * 1.95); banner(pen, message.text, cx, top + z * 4.1, size, GOLD); pen.globalAlpha = 1; } else message = null;
    },
    poke(x, y) {
      if (!mine) { mine = true; g = fresh(); shown = 0; notes = []; rain = []; message = null; if (on(x, y)) hit(x, y); save(); return; }
      if (gold && Math.hypot(x - gold.x, y - gold.y) < z * 3.4) return shine(); if (keys.hit(x, y)) { if (sure > 0) plant(); else { sure = 4; sfx.tick(4, 0.2); } return; }
      const id = over(x, y); if (id) { if (buy(id)) held = { id, t: 0 }; else sfx.tick(0, 0.12); } else if (on(x, y)) hit(x, y);
    },
    /** The space bar clicks too, once each time that it goes down. */
    key(name, down, again) { if (name !== " ") return false; if (down && !again) this.poke(cx, cy); return true; },
  };
}

export const CLICKERS = { clicker: { name: "Acorn clicker", since: "1.45", hint: "Click the acorn, and spend what you gather on helpers. They go on while Curlicue is closed, for up to 8 hours. Hold a helper to buy more, and catch the golden acorn.", make: clickerToy } };
