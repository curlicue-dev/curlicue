// Two games with things that fall: squirrels against crows with a slingshot, and pins to pull in the right order.
import { any, between, disc, scores, sparks } from "./toybox.js";
import { sfx } from "./sound.js";
import { plate, sheet } from "./table_toys.js";
import { banner } from "./card_toys.js";
import { Blocks, thing } from "./blocks.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI, SERIF = 'Cambria, "Times New Roman", serif', CREAM = "#f3ecdc", GOLD = "#dcc79a", DIM = "rgb(243 236 220 / .62)";
const say = (pen, text, x, y, size, colour = CREAM, look = "", side = "center") => { pen.fillStyle = colour; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `${look} ${size}px ${SERIF}`; pen.fillText(text, x, y); };

// ---------------------------------------------------------------- the slingshot, in a world 19 wide with the ground at 0
const MADE = { wood: { heavy: 0.6, hp: 7, rough: 0.6 }, stone: { heavy: 1.5, hp: 26, rough: 0.7 }, ice: { heavy: 0.5, hp: 2.6, rough: 0.12 } };
const house = (x, y, wide, high, made = "wood", roof = made) => [[made, x - wide / 2, y + high / 2, 0.3, high], [made, x + wide / 2, y + high / 2, 0.3, high], [roof, x, y + high + 0.15, wide + 0.75, 0.3]];
export const LEVELS = [
  { many: 3, blocks: [...house(11.5, 0, 1.9, 1.7)], crows: [[11.5, 0]] },
  { many: 3, blocks: [...house(11.5, 0, 2.1, 1.6), ...house(11.5, 1.9, 1.5, 1.4, "ice", "wood")], crows: [[11.5, 0], [11.5, 1.9]] },
  { many: 3, blocks: [["stone", 9.2, 0.9, 0.6, 1.8], ...house(12, 0, 1.8, 2.2), ["wood", 14.8, 0.6, 1.2, 1.2]], crows: [[12, 2.5], [14.8, 1.2]] },
  { many: 3, blocks: [["ice", 11, 1.3, 0.35, 2.6], ["ice", 12.2, 1.3, 0.35, 2.6], ["wood", 11.6, 2.75, 2, 0.3], ["ice", 14.4, 1, 0.35, 2], ["ice", 15.6, 1, 0.35, 2], ["wood", 15, 2.15, 2, 0.3]], crows: [[11.6, 2.9], [15, 2.3], [13.3, 0]] },
  { many: 5, blocks: [...house(10.4, 0, 1.7, 1.5), ...house(14.4, 0, 1.7, 1.5), ["wood", 12.4, 1.95, 5.4, 0.3], ...house(12.4, 2.1, 1.7, 1.5, "ice", "wood")], crows: [[10.4, 0], [14.4, 0], [12.4, 2.1]] },
  { many: 4, blocks: [0, 1, 2, 3].flatMap((k) => Array.from({ length: 4 - k }, (_, i) => [(i + k) % 3 ? "wood" : "ice", 12.5 + (i - (3 - k) / 2) * 1.05, 0.5 + k, 1, 1])), crows: [[12.5, 4], [9.8, 0], [15.4, 0]] },
  { many: 5, blocks: [["wood", 10.6, 0.75, 0.4, 1.5], ["stone", 13.6, 0.75, 0.5, 1.5], ["wood", 12.1, 1.68, 3.9, 0.35], ...house(12.1, 1.86, 1.7, 1.4, "wood"), ["ice", 16, 1.1, 0.4, 2.2]], crows: [[12.1, 0], [12.1, 1.86], [16, 2.2]] },
  { many: 5, blocks: [...house(10, 0, 1.6, 2, "wood"), ...house(12.7, 0, 1.6, 2, "stone", "wood"), ...house(15.4, 0, 1.6, 2, "wood"), ...house(11.35, 2.3, 1.5, 1.4, "ice", "wood"), ...house(14.05, 2.3, 1.5, 1.4, "ice", "wood"), ["wood", 12.7, 4.6, 1, 1]], crows: [[10, 0], [15.4, 0], [11.35, 2.3], [14.05, 2.3]] },
];
export const SLING = [2.7, 2.1]; const REACH = 1.9, FULL = 15.5, STEP = 1 / 120;
/** One level as a world of blocks. */
export function build(level) {
  const world = new Blocks([thing(9.5, -2, [60, 4], 0, { ground: true, rough: 0.8 })]);
  for (const [made, x, y, w, h] of level.blocks) world.add(thing(x, y, [w, h], MADE[made].heavy, { made, hp: MADE[made].hp * (0.6 + Math.min(1.4, w * h)), full: MADE[made].hp * (0.6 + Math.min(1.4, w * h)), rough: MADE[made].rough }));
  for (const [x, y] of level.crows) world.add(thing(x, y + 0.38, [0.38], 0.7, { crow: true, hp: 1.1, full: 1.1, rough: 0.8 })); return world;
}
/** One step of a flight, with what breaks in it. gone gets the things that broke. */
export function fly(world, gone = null, hits = null) {
  world.step(STEP, (a, b, hard, x, y) => { hits?.(a, b, hard, x, y); for (const [me, other] of [[a, b], [b, a]]) if (me.hp) me.hp -= Math.max(0, hard - 0.35) * (other.squirrel ? 1.5 : 1); });
  for (const b of world.list) { if (b.crow && b.im) b.w *= 0.985; if ((b.hp !== undefined && b.hp <= 0) || b.y < -3 || b.x > 30 || b.x < -8) { world.drop(b); gone?.push(b); } }
}
export const launch = (world, vx, vy) => world.add(thing(...SLING, [0.36], 1.9, { vx, vy, squirrel: true, spring: 0.3, rough: 0.6 }));
/** Plays a shot in a copy of the world until all is quiet. */
export function test(world, vx, vy, seconds = 5) { const twin = world.copy(), me = launch(twin, vx, vy); for (let k = 0; k < seconds / STEP; k++) { fly(twin); if (k > 240 && k % 60 === 0 && twin.list.every((b) => Math.hypot(b.vx, b.vy) < 0.12)) break; } twin.drop(twin.list.find((b) => b.id === me.id)); return twin; }

/** A round squirrel with its tail curled up behind it. */
function squirrel(p, r, t = 0) {
  p.lineCap = "round"; p.strokeStyle = "#8d4f2a"; p.lineWidth = r * 0.52; p.beginPath(); for (let k = 0; k <= 26; k++) { const v = k / 26, a = -2.5 + v * 5.4, q = r * (0.95 - v * 0.72); p.lineTo(-r * 1.2 + Math.cos(a) * q + r * 0.1, r * 0.55 + Math.sin(a + t * 0.1) * q); } p.stroke(); p.strokeStyle = "#c07a48"; p.lineWidth = r * 0.2; p.stroke();
  p.fillStyle = "#a9602f"; for (const s of [-0.25, 0.45]) { p.beginPath(); p.moveTo(s * r - r * 0.2, r * 0.75); p.lineTo(s * r + r * 0.02, r * 1.42); p.lineTo(s * r + r * 0.28, r * 0.72); p.fill(); } p.fillStyle = "#b86c38"; disc(p, 0, 0, r); p.fillStyle = "#f0d9b8"; p.beginPath(); p.ellipse(r * 0.35, -r * 0.35, r * 0.52, r * 0.45, -0.4, 0, 7); p.fill();
  p.fillStyle = "#fff"; disc(p, r * 0.34, r * 0.28, r * 0.24); p.fillStyle = "#1f1712"; disc(p, r * 0.42, r * 0.28, r * 0.14); disc(p, r * 0.88, -r * 0.02, r * 0.12);
}
function crow(p, b, time) {
  const r = b.r, hurt = b.hp < b.full * 0.6; p.scale(-1, 1); p.fillStyle = "#23262f"; p.beginPath(); p.moveTo(-r * 0.7, r * 0.1); p.lineTo(-r * 1.55, -r * 0.2); p.lineTo(-r * 0.6, -r * 0.55); p.fill(); disc(p, 0, 0, r); p.fillStyle = "#343946"; p.beginPath(); p.ellipse(-r * 0.25, -r * 0.15, r * 0.5, r * 0.36, 0.3, 0, 7); p.fill(); p.strokeStyle = "#23262f"; p.lineWidth = r * 0.14; for (const s of [-0.2, 0.05, 0.3]) { p.beginPath(); p.moveTo(s * r, r * 0.85); p.lineTo(s * r - r * 0.12, r * 1.25); p.stroke(); }
  p.fillStyle = "#d99a34"; p.beginPath(); p.moveTo(r * 0.75, r * 0.28); p.lineTo(r * 1.5, r * 0.02); p.lineTo(r * 0.78, -r * 0.22); p.fill(); const blink = Math.sin(time / 700 + b.id * 2) > 0.97; for (const x of [0.12, 0.6]) { p.fillStyle = "#f3ecdc"; if (!blink) disc(p, x * r, r * 0.25, r * 0.21); p.fillStyle = "#1b1b1f"; if (!blink) disc(p, x * r + r * 0.06, r * 0.22, r * (hurt ? 0.06 : 0.1)); } p.strokeStyle = "#14151a"; p.lineWidth = r * 0.13; p.beginPath(); p.moveTo(-r * 0.12, r * 0.6); p.lineTo(r * 0.32, r * 0.4); p.lineTo(r * 0.85, r * 0.62); p.stroke();
}
function slingToy(w, tall) {
  const z = clamp(Math.min(w / 860, tall / 540) * 17, 11, 23), wide = 19, U = Math.min(w / 18.6, tall / 9.6), X = -w / 2 + (w - 18.6 * U) / 2, low = 1.15 * U, Y = tall / 2 - low, record = scores("slingshot"), bits = sparks(), px = (x) => X + x * U, py = (y) => Y - y * U, back = paint();
  let level = 0, world, left, me = null, pull = null, mine = false, clock = 0, state = "aim", streak = 0, best = false, trail = [], old = [], spare = 0, wait = 1.4, quiet = 0, puffs = [];
  const begin = () => { world = build(LEVELS[level % LEVELS.length]); left = LEVELS[level % LEVELS.length].many; me = null; pull = null; state = "aim"; clock = 0; trail = []; old = []; wait = 1.4; best = false; puffs = []; }; begin();
  function paint() {
    const sharp = Math.min(2, Math.max(1, 900 / tall)); return sheet(w, tall, sharp, (p) => {
      p.translate(w / 2, tall / 2); const sky = p.createLinearGradient(0, -tall / 2, 0, Y); sky.addColorStop(0, "#2b3a4c"); sky.addColorStop(0.62, "#7d7c86"); sky.addColorStop(1, "#d8a87c"); p.fillStyle = sky; plate(p, -w / 2, -tall / 2, w, tall, 14); p.fill(); p.save(); p.clip(); const sun = p.createRadialGradient(w * 0.2, Y - U * 1.6, 0, w * 0.2, Y - U * 1.6, U * 5); sun.addColorStop(0, "rgb(255 236 196 / .85)"); sun.addColorStop(0.12, "rgb(255 226 170 / .5)"); sun.addColorStop(1, "rgb(255 210 150 / 0)"); p.fillStyle = sun; p.fillRect(-w / 2, -tall / 2, w, tall);
      for (const [high, dye, far, seed] of [[2.7, "#6a6b73", 3.1, 1], [1.8, "#4c5a58", 2.2, 4], [1, "#34483f", 1.5, 8]]) { p.fillStyle = dye; p.beginPath(); p.moveTo(-w / 2, Y + low); for (let x = -w / 2; x <= w / 2 + 6; x += 6) p.lineTo(x, Y - U * (high + Math.sin(x / U / far + seed) * 0.5 + Math.sin(x / U / far * 2.3 + seed * 2) * 0.22)); p.lineTo(w / 2, Y + low); p.fill(); if (high < 2) for (let k = 0; k < 26; k++) { const x = -w / 2 + ((k * 0.7548 + seed * 0.13) % 1) * w, h = U * (0.5 + ((k * 0.37) % 1) * 0.55) * (high < 1.5 ? 1.25 : 0.8), y = Y - U * (high + Math.sin(x / U / far + seed) * 0.5 + Math.sin(x / U / far * 2.3 + seed * 2) * 0.22) + 3; for (let q = 0; q < 3; q++) { p.beginPath(); p.moveTo(x, y - h * (1 - q * 0.2)); p.lineTo(x + h * (0.17 + q * 0.07), y - h * (0.5 - q * 0.22)); p.lineTo(x - h * (0.17 + q * 0.07), y - h * (0.5 - q * 0.22)); p.fill(); } } }
      const g = p.createLinearGradient(0, Y, 0, Y + low); g.addColorStop(0, "#5c7a45"); g.addColorStop(0.16, "#48613a"); g.addColorStop(0.2, "#5a4431"); g.addColorStop(1, "#3c2c20"); p.fillStyle = g; p.fillRect(-w / 2, Y, w, low); p.strokeStyle = "#6f9052"; p.lineWidth = 1.6; for (let x = -w / 2; x < w / 2; x += 7) { p.beginPath(); p.moveTo(x, Y + 1); p.lineTo(x + between(-3, 3), Y - between(2, U * 0.13)); p.stroke(); } p.restore();
    });
  }
  function shoot(vx, vy) { me = launch(world, vx, vy); state = "fly"; clock = 0; quiet = 0; left--; old = trail; trail = []; sfx.whoosh(0.4); sfx.boing(3, 0.25); }
  const crows = () => world.list.filter((b) => b.crow), power = (m) => { const dx = SLING[0] - (m.x - X) / U, dy = SLING[1] - (Y - m.y) / U, far = Math.hypot(dx, dy) || 1, k = Math.min(1, far / REACH); return [dx / far * k * FULL, dy / far * k * FULL, k, SLING[0] - dx / far * k * REACH, SLING[1] - dy / far * k * REACH]; };
  function guess() { const t = any(crows()), dx = t.x - SLING[0], dy = t.y - SLING[1], v = between(13.2, 15.4), g = 9.8, in_ = v ** 4 - g * (g * dx * dx + 2 * dy * v * v); if (in_ < 0) return [11, 10]; const a = Math.atan((v * v + (Math.random() < 0.25 ? 1 : -1) * Math.sqrt(in_)) / (g * dx)) + between(-0.03, 0.03); return [Math.cos(a) * v, Math.sin(a) * v]; }
  function broke(b) {
    const x = px(b.x), y = py(b.y); if (b.crow) { puffs.push({ x: b.x, y: b.y, t: 0 }); bits.add(x, y, "#2b2f3a", 14, U * 4, U * 0.07); sfx.pop(0.7); sfx.quack(); } else if (b.made) { bits.add(x, y, { wood: "#c79a62", stone: "#9a9c9e", ice: "#cfe6ef" }[b.made], 14, U * 4.5, U * 0.07); b.made === "ice" ? sfx.smash(0.28) : b.made === "wood" ? sfx.clack(0.6) : sfx.thud(0.5); }
  }
  return {
    now: () => ({ level, left, state, mine, streak, crows: crows().length, blocks: world.list.length, sling: [px(SLING[0]), py(SLING[1])], unit: U, world }),
    frame(pen, dt, { mouse, time }) {
      clock += dt; const gone = [];
      if (state !== "aim") { spare = Math.min(0.05, spare + dt); while (spare >= STEP) { spare -= STEP; fly(world, gone, (a, b, hard) => { if (hard > 0.8) { const s = Math.min(0.5, hard * 0.05); (a.made === "stone" || b.made === "stone") ? sfx.thud(s) : sfx.tock(any([0, 1, 2]), s); } }); } if (me && clock < 3 && world.list.includes(me)) { if (!trail.length || Math.hypot(trail.at(-1)[0] - me.x, trail.at(-1)[1] - me.y) > 0.42) trail.push([me.x, me.y]); } }
      gone.forEach(broke); const still = world.list.every((b) => !b.im || Math.hypot(b.vx, b.vy) < 0.15); quiet = still ? quiet + dt : 0;
      if (state === "fly" && (clock > 6.5 || (clock > 1.2 && quiet > 0.4) || !crows().length)) { state = !crows().length ? "won" : left ? "next" : "lost"; clock = 0; if (state === "won") { for (const k of [2, 5, 9, 12]) sfx.chime(k, 0.26, 0.2 + (k - 2) * 0.03); if (mine) { streak++; best = record.offer(streak); } } else if (state === "lost") { if (mine) streak = 0; sfx.tock(0, 0.3); } }
      if (state === "next" && clock > 0.35) { if (me && world.list.includes(me)) { bits.add(px(me.x), py(me.y), "#e6d3ab", 8, U * 2, U * 0.05); world.drop(me); } me = null; state = "aim"; clock = 0; wait = 1.1; }
      if (!mine) { if (state === "aim") { wait -= dt; if (wait < 0) shoot(...guess()); } else if (state === "won" && clock > 2.2) { level++; begin(); } else if (state === "lost" && clock > 2.2) begin(); }
      if (pull) { if (!mouse?.down) { const [vx, vy, k] = power(pull); pull = null; if (k > 0.16 && state === "aim") shoot(vx, vy); } else { const before = power(pull)[2]; pull = mouse; if (Math.floor(power(pull)[2] * 9) !== Math.floor(before * 9)) sfx.tick(Math.floor(power(pull)[2] * 7), 0.09); } }
      pen.drawImage(back, -w / 2, -tall / 2, w, tall); pen.save(); pen.translate(X, Y); pen.scale(U, -U); for (const [x, y] of old) { pen.fillStyle = "rgb(255 250 235 / .25)"; disc(pen, x, y, 0.05); } for (const [x, y] of trail) { pen.fillStyle = "rgb(255 250 235 / .7)"; disc(pen, x, y, 0.065); }
      // the fork, its band, and who sits in it
      const [sx, sy] = SLING, aim = pull ? power(pull) : null, hold = aim ? [aim[3], aim[4]] : [sx, sy], ready = state === "aim" && left > 0, demo = !mine && state === "aim" && wait < 0.7 ? 1 - wait / 0.7 : 0; if (demo) { hold[0] -= demo * 1.3; hold[1] -= demo * 0.55; }
      pen.lineCap = "round"; const band = (x, y) => { pen.strokeStyle = "#4b2b1c"; pen.lineWidth = 0.11; pen.beginPath(); pen.moveTo(x, y); pen.lineTo(ready ? hold[0] - 0.25 : sx, ready ? hold[1] : sy - 0.05); pen.stroke(); }; band(sx + 0.3, sy + 0.1); pen.strokeStyle = "#5d3f28"; pen.lineWidth = 0.24; pen.beginPath(); pen.moveTo(sx, 0); pen.lineTo(sx, sy - 0.75); pen.quadraticCurveTo(sx + 0.05, sy - 0.4, sx + 0.32, sy + 0.18); pen.stroke();
      const sitting = (x, y, r, a = 0) => { pen.save(); pen.translate(x, y); pen.rotate(a); squirrel(pen, r, time / 300); pen.restore(); }; if (ready) sitting(...hold, 0.36, aim ? Math.atan2(sy - hold[1], sx - hold[0]) * 0.6 : 0); band(sx - 0.28, sy + 0.1); pen.strokeStyle = "#7a5537"; pen.lineWidth = 0.22; pen.beginPath(); pen.moveTo(sx, sy - 0.75); pen.quadraticCurveTo(sx - 0.05, sy - 0.4, sx - 0.3, sy + 0.18); pen.stroke(); for (let k = 0; k < left - (ready ? 1 : 0); k++) sitting(sx - 1 - k * 0.52, 0.3 + Math.abs(Math.sin(time / 420 + k * 1.7)) * 0.07, 0.28);
      if (aim && aim[2] > 0.16) { let [vx, vy] = aim, x = sx, y = sy; for (let k = 0; k < 15; k++) { for (let j = 0; j < 7; j++) { vy -= 9.8 * STEP; x += vx * STEP; y += vy * STEP; } pen.fillStyle = `rgb(255 250 235 / ${0.85 - k * 0.05})`; disc(pen, x, y, 0.07 - k * 0.002); } }
      for (const b of world.list) {
        if (b.ground) continue; pen.save(); pen.translate(b.x, b.y); pen.rotate(b.a); if (b.squirrel) squirrel(pen, b.r, time / 80); else if (b.crow) crow(pen, b, time); else {
          const { hw, hh } = b, dyes = { wood: ["#b98650", "#8a5d33"], stone: ["#8d9092", "#63676b"], ice: ["rgb(196 226 238 / .82)", "rgb(120 168 190 / .9)"] }[b.made]; pen.fillStyle = dyes[1]; pen.fillRect(-hw, -hh, hw * 2, hh * 2); const e = 0.035; pen.fillStyle = dyes[0]; pen.fillRect(-hw + e, -hh + e, hw * 2 - e * 2, hh * 2 - e * 2); pen.strokeStyle = dyes[1]; pen.lineWidth = 0.022; const long = hw > hh, n = Math.max(1, Math.round(Math.min(hw, hh) * 2 / 0.16));
          pen.beginPath(); if (b.made === "wood") for (let k = 1; k <= n; k++) { const q = (k / (n + 1) * 2 - 1); if (long) { pen.moveTo(-hw * 0.88, q * hh); pen.lineTo(hw * (0.6 + (k * 0.37) % 0.3), q * hh); } else { pen.moveTo(q * hw, -hh * 0.88); pen.lineTo(q * hw, hh * (0.6 + (k * 0.37) % 0.3)); } } else if (b.made === "stone") { pen.moveTo(-hw * 0.5, hh * 0.4); pen.lineTo(-hw * 0.2, hh * 0.55); pen.moveTo(hw * 0.2, -hh * 0.3); pen.lineTo(hw * 0.6, -hh * 0.45); } else { pen.moveTo(-hw * 0.6, hh * 0.8); pen.lineTo(-hw * 0.6 + Math.min(hw, hh), hh * 0.8 - Math.min(hw, hh) * 1.2); } pen.stroke();
          if (b.hp < b.full * 0.62) { pen.strokeStyle = "rgb(20 14 8 / .55)"; pen.lineWidth = 0.028; pen.beginPath(); pen.moveTo(-hw * 0.1, -hh); pen.lineTo(hw * 0.25, -hh * 0.3); pen.lineTo(-hw * 0.2, hh * 0.15); pen.lineTo(hw * 0.12, hh); if (b.hp < b.full * 0.3) { pen.moveTo(-hw, hh * 0.3); pen.lineTo(-hw * 0.2, hh * 0.15); pen.moveTo(hw * 0.25, -hh * 0.3); pen.lineTo(hw, -hh * 0.55); } pen.stroke(); }
        } pen.restore();
      }
      puffs = puffs.filter((p) => (p.t += dt * 1.1) < 1); for (const p of puffs) for (let k = 0; k < 6; k++) { const a = k * 1.05 + p.x, d = p.t ** 0.5 * 0.9; pen.save(); pen.globalAlpha = 1 - p.t; pen.translate(p.x + Math.cos(a) * d, p.y + Math.sin(a) * d - p.t * p.t * 1.2); pen.rotate(a + p.t * 5); pen.fillStyle = "#2b2f3a"; pen.beginPath(); pen.ellipse(0, 0, 0.17, 0.05, 0, 0, 7); pen.fill(); pen.restore(); } pen.globalAlpha = 1; pen.restore(); bits.draw(pen, dt);
      const y = -tall / 2 + z * 1.3; say(pen, `Level ${level + 1}`, -w / 2 + z, y, z * 1.05, CREAM, "600", "left"); say(pen, mine && streak ? `${streak} in a row${record.best > streak ? `, best ${record.best}` : ""}` : record.best ? `Best ${record.best} in a row` : "", w / 2 - z, y, z * 0.9, DIM, "", "right");
      if (state === "won") banner(pen, mine ? (best && streak > 1 ? `The nuts are safe. ${streak} in a row, your best` : "The nuts are safe. Click for the next level") : "The nuts are safe", 0, -tall * 0.2, z * 1.4, GOLD); else if (state === "lost") banner(pen, mine ? "The crows laugh. Click to try again" : "The crows laugh", 0, -tall * 0.2, z * 1.4); else if (!mine) banner(pen, "Click to play", 0, tall / 2 - z * 1.3, z); else if (!level && left === LEVELS[0].many && state === "aim" && !pull) banner(pen, "Pull the squirrel back, and let go", 0, tall / 2 - z * 1.3, z);
    },
    poke(x, y) { if (!mine) { mine = true; level = 0; streak = 0; begin(); return; } if (state === "won") { if (clock > 0.6) { level++; begin(); } return; } if (state === "lost") { if (clock > 0.6) begin(); return; } if (state === "aim" && Math.hypot(x - px(SLING[0]), y - py(SLING[1])) < U * 1.5) pull = { x, y, down: true }; },
  };
}

// ---------------------------------------------------------------- pull the pins, on a field 10 wide and 12.6 high, y down
const NUT = 0, EMBER = 1, WATER = 2, SMOKE = 3, SIZE = 0.17;
const SHAFT = [[[3.4, 5.4], [3.4, 12.4]], [[6.6, 5.4], [6.6, 12.4]], [[3.4, 12.4], [6.6, 12.4]]];
const LEFT = [[[1, 0.6], [1, 4.6], [3.4, 5.4]], [[3.4, 0.6], [3.4, 3.7]]], RIGHT = [[[9, 0.6], [9, 4.6], [6.6, 5.4]], [[6.6, 0.6], [6.6, 3.7]]], PIT = [[[9, 0.6], [9, 12.4], [6.6, 12.4]], [[6.6, 0.6], [6.6, 3.7]]];
/** Each pin: the end with the ring first. fill: what lies where, [kind, x0, y0, x1, y1]. */
export const PINS = [
  { answer: [0, 1], walls: [...SHAFT, [[3.4, 0.6], [3.4, 5.4]], [[6.6, 0.6], [6.6, 5.4]]], pins: [[7.4, 4.4, 3.4, 4.4], [2.6, 7.6, 6.6, 7.6]], fill: [[NUT, 3.6, 1.6, 6.4, 4.2]] },
  { answer: [0], walls: [...SHAFT, ...LEFT, ...PIT], pins: [[3.4, 2.9, 3.4, 5.4], [6.6, 2.9, 6.6, 5.4], [9.8, 5.4, 6.6, 5.4]], fill: [[NUT, 1.2, 1.4, 3.2, 4.4], [EMBER, 6.8, 2.2, 8.8, 5.2]] },
  { answer: [1, 2, 0], walls: [...SHAFT, [[3.4, 0.4], [3.4, 5.4]], [[6.6, 0.4], [6.6, 5.4]]], pins: [[7.4, 2.9, 3.4, 2.9], [2.6, 5.7, 6.6, 5.7], [7.4, 8.3, 3.4, 8.3]], fill: [[NUT, 3.6, 0.7, 6.4, 2.7], [WATER, 3.6, 3.4, 6.4, 5.5], [EMBER, 3.6, 6.8, 6.4, 8.1]] },
  { answer: [1, 0, 2], walls: [...SHAFT, ...LEFT, ...RIGHT], pins: [[3.4, 2.9, 3.4, 5.4], [6.6, 2.9, 6.6, 5.4], [7.4, 8.3, 3.4, 8.3]], fill: [[NUT, 1.2, 1.4, 3.2, 4.4], [WATER, 6.8, 1.6, 8.8, 4.4], [EMBER, 3.6, 6.8, 6.4, 8.1]] },
  { answer: [0, 3, 4], walls: [...SHAFT, ...LEFT, ...PIT], pins: [[3.4, 2.9, 3.4, 5.4], [6.6, 2.9, 6.6, 5.4], [9.8, 5.4, 6.6, 5.4], [7.4, 3.2, 3.4, 3.2], [2.6, 8.3, 6.6, 8.3]], fill: [[WATER, 1.2, 1.4, 3.2, 4.4], [EMBER, 6.8, 3, 8.8, 5.2], [NUT, 3.6, 0.8, 6.4, 3], [EMBER, 3.6, 7.2, 6.4, 8.1]] },
  { answer: [1, 0, 3, 4], walls: [...SHAFT, ...LEFT, ...PIT], pins: [[3.4, 2.9, 3.4, 5.4], [6.6, 2.9, 6.6, 5.4], [9.8, 5.4, 6.6, 5.4], [2.6, 7, 6.6, 7], [7.4, 9, 3.4, 9]], fill: [[NUT, 1.2, 2.4, 3.2, 4.4], [WATER, 6.8, 2, 8.8, 5.2], [EMBER, 3.6, 5.9, 6.4, 6.8], [NUT, 3.6, 7.8, 6.4, 8.8]] },
  { answer: [0, 1, 2, 3], walls: [...SHAFT, ...LEFT, ...RIGHT], pins: [[3.4, 2.9, 3.4, 5.4], [6.6, 2.9, 6.6, 5.4], [9.8, 2.5, 6.6, 2.5], [2.6, 8.3, 6.6, 8.3]], fill: [[WATER, 1.2, 1, 3.2, 4.4], [NUT, 6.8, 0.7, 8.8, 2.4], [EMBER, 6.8, 3.5, 8.8, 4.4]] },
];
/** The balls of one level. It has no chance in it, so the same order of pins always ends the same way. */
export class Pins {
  constructor(level) {
    this.level = level; this.pins = level.pins.map((p) => ({ p, out: 0 })); this.balls = []; this.lost = 0; this.bad = 0; this.clock = 0; this.news = [];
    for (const [kind, x0, y0, x1, y1] of level.fill) { let row = 0; for (let y = y1 - SIZE; y > y0 + SIZE; y -= SIZE * 1.78, row++) for (let x = x0 + SIZE + (row % 2) * SIZE; x < x1 - SIZE * 0.6; x += SIZE * 2.06) this.balls.push({ kind, x, y, vx: 0, vy: 0, hot: 0 }); }
    this.nuts = this.balls.filter((b) => b.kind === NUT).length; this.lines = level.walls.flatMap((l) => l.slice(1).map((q, i) => [...l[i], ...q])); for (let k = 0; k < 70; k++) this.step(1 / 60); this.news = [];
  }
  pull(i) { if (this.pins[i].out) return false; this.pins[i].out = 0.001; this.calm = false; this.seen = 0; return true; }
  get inside() { return this.balls.filter((b) => b.kind === NUT && b.y > 10 && b.x > 3.4 && b.x < 6.6).length; }
  get ember() { return this.balls.some((b) => b.kind === EMBER && b.y > 10.4 && b.x > 3.4 && b.x < 6.6); }
  /** Nothing has moved more than a hair for a third of a second. */
  get still() { return this.calm && this.pins.every((p) => !p.out || p.out >= 1); }
  copy() { const twin = Object.create(Pins.prototype); Object.assign(twin, this, { pins: this.pins.map((p) => ({ ...p })), balls: this.balls.map((b) => ({ ...b })), news: [] }); return twin; }
  step(dt) {
    this.clock += dt; const lines = [...this.lines]; for (const pin of this.pins) { if (pin.out) pin.out = Math.min(1, pin.out + dt * 4.5); if (pin.out < 1) { const [ax, ay, bx, by] = pin.p, e = pin.out; lines.push([ax, ay, bx + (ax - bx) * e, by + (ay - by) * e]); } }
    const { balls } = this, h = dt / 3; for (let q = 0; q < 3; q++) {
      for (const b of balls) { b.vy += 15 * h; b.ox = b.x; b.oy = b.y; b.x += b.vx * h; b.y += b.vy * h; }
      const grid = new Map(); balls.forEach((b, i) => { const key = Math.floor(b.x / 0.36) * 100 + Math.floor(b.y / 0.36); b.key = key; const c = grid.get(key); if (c) c.push(i); else grid.set(key, [i]); });
      for (let r = 0; r < 2; r++) {
        for (let i = 0; i < balls.length; i++) { const a = balls[i]; for (const o of [0, 1, 100, 101, 99]) for (const j of grid.get(a.key + o) || []) { if (o === 0 && j <= i) continue; const b = balls[j], dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); if (far >= SIZE * 2 || !far) continue; if (a.kind !== b.kind) this.meet(a, b); const k = (SIZE * 2 - far) / far * 0.5; a.x -= dx * k; a.y -= dy * k; b.x += dx * k; b.y += dy * k; } }
        for (const b of balls) for (const [ax, ay, bx, by] of lines) { const dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy; if (l < 1e-6) continue; const t = clamp(((b.x - ax) * dx + (b.y - ay) * dy) / l, 0, 1), ex = b.x - ax - dx * t, ey = b.y - ay - dy * t, far = Math.hypot(ex, ey); if (far < SIZE + 0.07 && far > 1e-6) { const k = (SIZE + 0.07 - far) / far; b.x += ex * k; b.y += ey * k; } }
      }
      for (const b of balls) { const f = 0.996; b.vx = clamp((b.x - b.ox) / h, -9, 9) * f; b.vy = clamp((b.y - b.oy) / h, -11, 11) * f; }
    }
    this.balls = balls.filter((b) => b.kind !== SMOKE && !(b.kind === WATER && b.y > 11.6 && b.x > 3.4 && b.x < 6.6)); this.seen = (this.seen || 0) + dt;
    if (this.seen > 0.33) { this.seen = 0; this.calm = this.balls.every((b) => Math.hypot(b.x - b.px, b.y - b.py) < 0.07); for (const b of this.balls) { b.px = b.x; b.py = b.y; } }
  }
  meet(a, b) {
    const [low, high] = a.kind < b.kind ? [a, b] : [b, a]; if (low.kind === NUT && high.kind === EMBER) { low.kind = SMOKE; this.lost++; this.news.push(["burnt", low.x, low.y]); } else if (low.kind === EMBER && high.kind === WATER) { low.kind = high.kind = SMOKE; this.news.push(["steam", low.x, low.y]); }
  }
  settle() { for (let k = 0; k < 360 && !this.end; k++) { this.step(1 / 60); if (k > 45 && this.still) break; } }
  /** "won", "lost", or nothing while it is open. */
  get end() { if (this.ember || this.nuts - this.lost < this.nuts * 0.7) return "lost"; if (this.inside >= Math.ceil(this.nuts * 0.7)) return "won"; return this.pins.every((p) => p.out >= 1) && this.still ? "lost" : ""; }
}
/** Pulls the pins in this order, each one when all is quiet, and says how it ends. */
export function tryPins(level, order) { const g = new Pins(level); for (const i of order) { g.pull(i); g.settle(); if (g.end) return g.end; } return g.end || "open"; }
/** All orders that win, found by trying everything. */
export function ways(level) { const out = [], go = (g, had) => level.pins.forEach((_, i) => { if (had.includes(i)) return; const twin = g.copy(); twin.pull(i); twin.settle(); const all = [...had, i]; if (twin.end === "won") out.push(all); else if (!twin.end) go(twin, all); }); go(new Pins(level), []); return out.sort((a, b) => a.length - b.length); }
function pinsToy(w, tall) {
  const z = clamp(tall / 560 * 17, 11, 22), U = Math.min(w / 11, (tall - 8) / 13), X = -5 * U, Y = -tall / 2 + (tall - 12.9 * U) / 2, record = scores("pins"), bits = sparks(), px = (x) => X + x * U, py = (y) => Y + y * U;
  let level = 0, game, back, state = "", clock = 0, mine = false, streak = 0, best = false, wait = 1.2, plan = null, spare = 0, puffs = [];
  const begin = () => { game = new Pins(PINS[level % PINS.length]); state = ""; clock = 0; wait = 1.2; plan = null; best = false; puffs = []; paint(); };
  function paint() {
    const sharp = Math.min(2, Math.max(1, 950 / tall)); back = sheet(w, tall, sharp, (p) => {
      p.translate(w / 2 + X, tall / 2 + Y); p.scale(U, U); p.lineCap = p.lineJoin = "round"; p.save(); p.shadowColor = "rgb(0 0 0 / .4)"; p.shadowBlur = 0.4 * U * sharp; p.fillStyle = "#6b4d35"; plate(p, 0.35, 0.1, 9.3, 12.75, 0.6); p.fill(); p.restore(); p.save(); plate(p, 0.35, 0.1, 9.3, 12.75, 0.6); p.clip(); p.strokeStyle = "rgb(40 22 10 / .2)"; for (let k = 0; k < 60; k++) { const y = between(0, 13); p.lineWidth = between(0.01, 0.04); p.beginPath(); p.moveTo(0, y); p.bezierCurveTo(3, y + between(-0.3, 0.3), 6, y + between(-0.3, 0.3), 10, y); p.stroke(); } p.restore();
      // the hollow: everything inside the walls is dark
      const has = (list) => game.level.walls.includes(list[0]), dark = (points) => { p.beginPath(); for (const q of points) p.lineTo(...q); p.closePath(); p.fill(); }; p.fillStyle = "#241b14"; dark([[3.4, 0.6], [6.6, 0.6], [6.6, 12.4], [3.4, 12.4]]); if (has(LEFT)) dark([[1, 0.6], [3.4, 0.6], [3.4, 5.4], [1, 4.6]]); if (has(RIGHT)) dark([[9, 0.6], [6.6, 0.6], [6.6, 5.4], [9, 4.6]]); if (has(PIT)) dark([[9, 0.6], [6.6, 0.6], [6.6, 12.4], [9, 12.4]]);
      for (const [wide, dye] of [[0.26, "#3a2817"], [0.17, "#a57a50"]]) { p.strokeStyle = dye; p.lineWidth = wide; for (const l of game.level.walls) { p.beginPath(); for (const q of l) p.lineTo(...q); p.stroke(); } }
      p.fillStyle = "#b58a52"; plate(p, 3.4, 10.5, 3.2, 1.9, 0.1); p.globalAlpha = 0.22; p.fill(); p.globalAlpha = 1;
    });
  }
  begin();
  const DYE = [["#d9a24a", "#8f5c22"], ["#ff8a3c", "#b32d12"], ["#7fb8da", "#3a759c"]], stamps = DYE.map((d, k) => sheet(SIZE * 2.3 * U, SIZE * 2.3 * U, 2, (p) => { const m = SIZE * 1.15 * U, r = SIZE * 1.05 * U, g = p.createRadialGradient(m - r * 0.3, m - r * 0.35, r * 0.1, m, m, r); g.addColorStop(0, d[0]); g.addColorStop(1, d[1]); p.fillStyle = g; disc(p, m, m, r); if (k === NUT) { p.fillStyle = "#6b4523"; p.beginPath(); p.arc(m, m, r, PI * 1.08, PI * 1.92); p.fill(); } if (k === EMBER) { p.fillStyle = "rgb(255 236 150 / .85)"; disc(p, m, m + r * 0.1, r * 0.35); } if (k === WATER) { p.fillStyle = "rgb(255 255 255 / .5)"; disc(p, m - r * 0.35, m - r * 0.35, r * 0.2); } }));
  const near = (m) => { let at = -1, far = U * 0.55; game.pins.forEach((pin, i) => { if (pin.out) return; const [ax, ay, bx, by] = pin.p, dx = bx - ax, dy = by - ay, x = (m.x - X) / U, y = (m.y - Y) / U, t = clamp(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1), d = Math.hypot(x - ax - dx * t, y - ay - dy * t) * U; if (d < far) { far = d; at = i; } }); return at; };
  const out = (i) => { if (game.pull(i)) { sfx.whoosh(0.2); sfx.tick(4, 0.25); } };
  return {
    now: () => ({ level, state, mine, streak, still: game.still, pins: game.pins.map((p) => [px((p.p[0] + p.p[2]) / 2), py((p.p[1] + p.p[3]) / 2), p.out]), inside: game.inside, nuts: game.nuts, lost: game.lost }),
    frame(pen, dt, { mouse, time }) {
      clock += dt; spare = Math.min(0.05, spare + dt); while (spare >= 1 / 60) { spare -= 1 / 60; game.step(1 / 60); }
      let burnt = 0, steam = 0; for (const [what, x, y] of game.news) { if (what === "burnt") burnt++; else steam++; if (puffs.length < 60) puffs.push({ x, y, t: 0, dark: what === "burnt" }); } game.news = []; if (burnt) sfx.crackle(0.12); if (steam) { sfx.drip(0.2); sfx.hold("steam", 0.25, 3200, 0.6); }
      if (!state && game.end) { state = game.end; clock = 0; if (state === "won") { for (const k of [4, 7, 9, 12]) sfx.chime(k, 0.26, 0.15 + (k - 4) * 0.035); bits.add(px(5), py(11), GOLD, 26, U * 7, U * 0.07); if (mine) { streak++; best = record.offer(streak); } } else { if (mine) streak = 0; sfx.tock(0, 0.3); } }
      if (!mine) { wait -= dt; if (state) { if (clock > 2.6) { level++; begin(); } } else if (wait < 0 && game.still) { plan = plan || [...PINS[level % PINS.length].answer]; if (plan.length) out(plan.shift()); wait = 1.3; } }
      pen.drawImage(back, -w / 2, -tall / 2, w, tall); const s = SIZE * 2.3 * U; for (const b of game.balls) if (b.kind < SMOKE) { if (b.kind === EMBER) { pen.globalAlpha = 0.2 + 0.1 * Math.sin(time / 130 + b.x * 9); pen.fillStyle = "#ff7a2c"; disc(pen, px(b.x), py(b.y), s * 0.72); pen.globalAlpha = 1; } pen.drawImage(stamps[b.kind], px(b.x) - s / 2, py(b.y) - s / 2, s, s); }
      const over = mouse && mine && !state ? near(mouse) : -1; pen.lineCap = "round"; game.pins.forEach((pin, i) => { if (pin.out >= 1) return; const [ax, ay, bx, by] = pin.p, l = Math.hypot(ax - bx, ay - by), ux = (ax - bx) / l, uy = (ay - by) / l, go = pin.out * l * 1.1, wob = i === over ? Math.sin(time / 45) * 0.02 : 0; pen.globalAlpha = 1 - pin.out; const x0 = px(ax + ux * go), y0 = py(ay + uy * go + wob), x1 = px(bx + ux * go), y1 = py(by + uy * go + wob); for (const [q, dye] of [[0.24, "#4e432d"], [0.17, i === over ? "#fff0c4" : "#dcc79a"]]) { pen.strokeStyle = dye; pen.lineWidth = q * U; pen.beginPath(); pen.moveTo(x0, y0); pen.lineTo(x1, y1); pen.stroke(); } pen.lineWidth = 0.13 * U; pen.beginPath(); pen.arc(x0 + ux * 0.32 * U, y0 + uy * 0.32 * U, 0.26 * U, 0, 7); pen.stroke(); pen.globalAlpha = 1; });
      pen.strokeStyle = "#8a6536"; pen.lineWidth = 0.05 * U; pen.beginPath(); for (let k = 0; k < 6; k++) { pen.moveTo(px(3.4), py(10.8 + k * 0.32)); pen.lineTo(px(6.6), py(10.8 + k * 0.32)); } for (let k = 0; k < 11; k++) { pen.moveTo(px(3.6 + k * 0.28), py(10.5)); pen.lineTo(px(3.6 + k * 0.28), py(12.4)); } pen.globalAlpha = 0.55; pen.stroke(); pen.globalAlpha = 1; pen.lineWidth = 0.2 * U; pen.strokeStyle = "#b58a52"; pen.beginPath(); pen.moveTo(px(3.3), py(10.5)); pen.lineTo(px(6.7), py(10.5)); pen.stroke();
      puffs = puffs.filter((p) => (p.t += dt * 1.4) < 1); for (const p of puffs) { pen.fillStyle = p.dark ? `rgb(40 34 30 / ${0.5 * (1 - p.t)})` : `rgb(235 240 242 / ${0.42 * (1 - p.t)})`; disc(pen, px(p.x + Math.sin(p.x * 9 + p.t * 3) * 0.1), py(p.y - p.t * 1.1), U * (0.12 + p.t * 0.3)); } bits.draw(pen, dt);
      const side = w > U * 15, y = -tall / 2 + z * 1.4; say(pen, `Level ${level + 1}`, side ? -w / 2 + z : -w / 2 + 6, y, z * 1.05, CREAM, "600", "left"); say(pen, streak ? `${streak} in a row` : record.best ? `Best ${record.best}` : "", w / 2 - (side ? z : 6), y, z * 0.9, DIM, "", "right"); say(pen, `${game.inside} of ${Math.ceil(game.nuts * 0.7)} nuts`, w / 2 - (side ? z : 6), y + z * 1.5, z * 0.95, GOLD, "600", "right");
      if (state === "won") banner(pen, mine ? (best && streak > 1 ? `${streak} in a row, your best. Click to go on` : "The basket is full. Click to go on") : "The basket is full", 0, py(6.4), z * 1.3, GOLD); else if (state === "lost") banner(pen, `${game.ember ? "An ember fell into the basket" : "Not enough nuts are left"}${mine ? ". Click to try again" : ""}`, 0, py(6.4), z * 1.2); else if (!mine) banner(pen, "Click to play", 0, tall / 2 - z * 1.1, z); else if (!level && game.pins.every((p) => !p.out)) banner(pen, "Click a pin to pull it out", 0, tall / 2 - z * 1.1, z);
    },
    poke(x, y) { if (!mine) { mine = true; level = 0; streak = 0; begin(); return; } if (state) { if (clock > 0.6) { if (state === "won") level++; begin(); } return; } const i = near({ x, y }); if (i >= 0) out(i); },
  };
}

export const FOREST = {
  slingshot: { name: "Squirrel slingshot", since: "1.17", hint: "The crows took the nuts. Pull a squirrel back in the slingshot, and let go. Ice breaks easily, stone hardly.", make: slingToy },
  pins: { name: "Pull the pins", since: "1.17", hint: "Get the nuts into the basket. Embers burn them, water puts embers out. Which pin goes first?", make: pinsToy },
};
