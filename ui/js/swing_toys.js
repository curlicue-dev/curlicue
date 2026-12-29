// A stick figure that swings from hook to hook. How a toy works is told at the top of toys.js.
import { any, between, COLOURS, disc, sparks, scores } from "./toybox.js";
import { sfx } from "./sound.js";

const clamp = (v, low, high) => Math.max(low, Math.min(high, v)), mix = (a, b, t) => a + (b - a) * t;
// The world is about 10 high; y goes down, and below DEEP is the end. A level: hooks [x, y], pads [x, y, half width], and where it ends.
const REACH = 6.4, PULL = 17, DEEP = 11.4, FAST = 16.5;
function aim(level, x, y) { let best = -1, least = REACH; level.hooks.forEach(([hx, hy], i) => { if (hx < x - 7 || hx > x + 7) return; const far = Math.hypot(hx - x, hy - y); if (far > REACH || hy > y + 1) return; const cost = far + (hx < x - 0.5 ? 2.2 : 0) - (hx > x + 1.5 ? 0.9 : 0); if (cost < least) { least = cost; best = i; } }); return best; }
/** One small step of the flight. s = { x, y, vx, vy, hook, len, t }. Says what happened: "", "hook", "free", "pad", "dead" or "home". */
function step(level, s, hold, dt) {
  let news = ""; s.t += dt;
  if (hold && s.hook < 0) { s.hook = aim(level, s.x, s.y); if (s.hook >= 0) { const [hx, hy] = level.hooks[s.hook]; s.len = Math.hypot(hx - s.x, hy - s.y); s.goal = Math.max(1.7, s.len * 0.76); news = "hook"; } } else if (!hold && s.hook >= 0) { s.hook = -1; s.vx *= 1.05; s.vy = s.vy * 1.05 - 0.9; news = "free"; }
  s.vy += PULL * dt;
  if (s.hook >= 0) { const push = 3.6 * dt * (s.vx >= 0 ? 1 : -0.4), v = Math.hypot(s.vx, s.vy) || 1; s.vx += (s.vx / v) * Math.abs(push); s.vy += (s.vy / v) * Math.abs(push); s.len = Math.max(s.goal, s.len - 3.4 * dt); }
  const v = Math.hypot(s.vx, s.vy); if (v > FAST) { s.vx *= FAST / v; s.vy *= FAST / v; } s.x += s.vx * dt; s.y += s.vy * dt;
  if (s.hook >= 0) { const [hx, hy] = level.hooks[s.hook], dx = s.x - hx, dy = s.y - hy, far = Math.hypot(dx, dy); if (far > s.len) { const nx = dx / far, ny = dy / far, out = s.vx * nx + s.vy * ny; s.x = hx + nx * s.len; s.y = hy + ny * s.len; if (out > 0) { s.vx -= out * nx; s.vy -= out * ny; } } }
  for (const [x, y, half] of level.pads) if (s.vy > 0 && Math.abs(s.x - x) < half + 0.25 && s.y > y - 0.75 && s.y - s.vy * dt <= y - 0.7) { s.y = y - 0.76; s.vy = -Math.max(11.5, s.vy * 0.9); s.vx = Math.max(s.vx, 3) + 0.8; news = "pad"; }
  if (s.x > level.end) return "home"; return s.y > DEEP || s.x < -14 ? "dead" : news;
}
/** Would a player hold the rope now? Tries both, and looks how far each comes in the next seconds. */
function clever(level, s) {
  const usual = (z) => { if (z.hook < 0) return z.vy > -1.5; const [hx] = level.hooks[z.hook]; return !((z.x - hx) / z.len > 0.55 && z.vx > 0 && z.vy < 0); };
  const worth = (hold) => { const z = { ...s }; for (let k = 0; k < 170; k++) { const news = step(level, z, k < 7 ? hold : usual(z), 1 / 60); if (news === "dead") return -200 + k; if (news === "home") return 400 - k; } return z.x + z.vx * 0.25 - Math.max(0, z.y - 6) * 0.8; };
  return worth(true) >= worth(false);
}
const fresh = (level) => ({ x: level.hooks[0][0] - 2.6, y: level.hooks[0][1] + 2.4, vx: 0, vy: 0, hook: 0, len: 3.6, goal: 3.4, t: 0 });
function build(n) {
  for (let tries = 0; ; tries++) {
    const count = Math.min(7 + n, 17), hooks = [[0, 2.6]], pads = []; let x = 0;
    for (let k = 1; k < count; k++) { const wide = between(4.6, 6 + Math.min(n * 0.12, 1.3)); x += wide; const pad = k > 2 && Math.random() < 0.24; hooks.push([x, clamp(hooks[k - 1][1] + between(-1.6, 1.6), 1.1, 5)]); if (pad) { pads.push([x + wide * 0.75, between(8.3, 9.6), between(0.9, 1.4)]); x += 2.6; } }
    const level = { hooks, pads, end: x + 7.5 }, s = fresh(level); let hold = true; if (tries > 25) return level;
    for (let k = 0; k < 60 * 40; k++) { if (k % 6 === 0) hold = clever(level, s); const news = step(level, s, hold, 1 / 60); if (news === "dead") break; if (news === "home") return level; }       // only levels that can be done
  }
}

const SKIES = [["#7fd0f0", "#e6f7f2", "#7cc6b4", "#4f9f93"], ["#ffb37a", "#ffe7c2", "#e58f73", "#b8605f"], ["#8f9bf0", "#f1d9f4", "#8f7fc9", "#5f559c"], ["#7bd3b0", "#f2f6d0", "#69b27d", "#3f8562"], ["#2b3365", "#7f6fae", "#3d3f78", "#262a55"], ["#f59bb4", "#fdebd8", "#d97796", "#a64f77"]];
function swingToy(w, tall) {
  const S = tall / 10.4, wide = w / S, bits = sparks(), sharp = Math.min(1.5, Math.max(1, 900 / tall));
  let n = 0, level, s, sky, strips, hold = true, think = 0, touched = false, quiet = 1e9, cam = 0, camY = 0, home = 0, gone = 0, body, trail, falls = 0, rest = 0, clock = 0, ring = -1, pulse = 0, squash = [], colour, row = 0, own = false; const best = scores("swing");
  /** The far hills, painted once and moved past. */
  function hills(tint, high, seed) { const c = document.createElement("canvas"), W = Math.ceil(w * 1.2), H = Math.ceil(tall * 0.62 * high); c.width = Math.ceil(W * sharp); c.height = Math.ceil(H * sharp); const q = c.getContext("2d"); q.scale(sharp, sharp); q.fillStyle = tint; q.beginPath(); q.moveTo(0, H); for (let x = 0; x <= W; x += 6) { const a = (x / W) * 6.28318; q.lineTo(x, H * (1 - (0.62 + 0.2 * Math.sin(a * 2 + seed) + 0.12 * Math.sin(a * 5 + seed * 2) + 0.06 * Math.sin(a * 11 + seed * 3)))); } q.lineTo(W, H); q.fill(); return { c, W, H }; }
  function limbs() { const make = (dx, dy) => ({ x: s.x + dx, y: s.y + dy, px: s.x + dx, py: s.y + dy }); body = { hip: make(0, 0.55), kneeA: make(0.1, 0.9), footA: make(0.1, 1.3), kneeB: make(-0.1, 0.9), footB: make(-0.1, 1.3), elbowA: make(0.2, 0.2), handA: make(0.2, 0.5), elbowB: make(-0.2, 0.2), handB: make(-0.2, 0.5) }; trail = []; }
  function back() { s = fresh(level); hold = true; rest = 1; gone = 0; limbs(); }
  function open() { n++; level = build(n); sky = SKIES[(n - 1) % SKIES.length]; strips = [hills(sky[2], 0.85, n), hills(sky[3], 0.52, n * 2.7)]; colour = any(COLOURS); squash = level.pads.map(() => 0); falls = home = 0; back(); cam = s.x + wide * 0.22; camY = 0; }
  open();
  const JOIN = [["", "hip", 0.56], ["hip", "kneeA", 0.42], ["kneeA", "footA", 0.42], ["hip", "kneeB", 0.42], ["kneeB", "footB", 0.42], ["", "elbowA", 0.34], ["elbowA", "handA", 0.34], ["", "elbowB", 0.34], ["elbowB", "handB", 0.34]];
  function dangle(dt) {
    for (const k in body) { const p = body[k], vx = (p.x - p.px) * 0.985, vy = (p.y - p.py) * 0.985; p.px = p.x; p.py = p.y; p.x += vx; p.y += vy + PULL * dt * dt; }
    const kick = Math.sin(clock * 9) * 0.0012, legs = s.hook >= 0 ? clamp(s.vx * 0.0004, -0.004, 0.004) : 0; body.footA.x += legs + kick; body.footB.x += legs * 0.4 - kick;
    for (let round = 0; round < 5; round++) { if (s.hook >= 0) { const [hx, hy] = level.hooks[s.hook], far = Math.hypot(hx - s.x, hy - s.y) || 1; body.handA.x = s.x + ((hx - s.x) / far) * 0.66; body.handA.y = s.y + ((hy - s.y) / far) * 0.66; } for (const [a, b, long] of JOIN) { const p = a ? body[a] : s, o = body[b], dx = o.x - p.x, dy = o.y - p.y, far = Math.hypot(dx, dy) || 1, off = (far - long) / far; if (a) { p.x += dx * off * 0.5; p.y += dy * off * 0.5; o.x -= dx * off * 0.5; o.y -= dy * off * 0.5; } else { o.x -= dx * off; o.y -= dy * off; } } }
  }
  /** A run that has begun stays the person's until the fall, and a row of levels until it breaks. */
  const yours = () => touched && (Boolean(s.started) || row > 0 || quiet < 9);
  const px = (x) => (x - cam) * S, py = (y) => (y - 5.2 - camY) * S;
  return {
    poke() { if (!yours()) { row = 0; own = true; if (!home) back(); } touched = true; quiet = 0; },
    peek: () => ({ n, s, x: s.x, y: s.y, end: level.end, home, falls, row, own }),
    frame(pen, dt, { mouse, time }) {
      clock += dt; quiet += dt; if (mouse?.down && touched) quiet = 0; const mine = yours(); if (!mine) { own = false; row = 0; } const slow = home ? 0.35 : 1; rest = Math.max(0, rest - dt);
      const steps = Math.max(1, Math.ceil((dt * slow) / 0.0084)), h = (dt * slow) / steps;
      for (let k = 0; k < steps; k++) {
        if (gone) break;
        if (home) { s.vy += PULL * h * 0.8; s.x += s.vx * h; s.y += s.vy * h; if (s.y > 8.4) { s.y = 8.4; s.vy *= -0.62; s.vx *= 0.8; } dangle(h); continue; }
        if (mine) { if (mouse?.down) s.started = true; hold = !!mouse?.down || !s.started; }
        else if ((think -= h) <= 0) { think = 0.1; hold = rest > 0 || clever(level, s); }
        const news = step(level, s, hold, h); dangle(h);
        if (news === "hook") { ring = s.hook; pulse = 1; sfx.tick(6, 0.3); sfx.tock(5 + (s.hook % 5), 0.22); } else if (news === "free") sfx.whoosh(0.22); else if (news === "pad") { sfx.boing(4, 0.4); const i = level.pads.findIndex(([x]) => Math.abs(x - s.x) < 2); if (i >= 0) squash[i] = 1; bits.add(px(s.x), py(s.y + 0.7), "#fff", 9, 170, 3); }
        else if (news === "home") { home = 0.001; if (own) best.offer(++row); sfx.party(); for (const c of COLOURS) bits.add(px(level.end), py(4), c, 9, 420, 5); } else if (news === "dead") { gone = 0.001; falls++; row = 0; if (mine) quiet = 0; sfx.splash(0.35); bits.add(px(s.x), tall / 2 - 6, sky[1], 24, 420, 5); }
      }
      if (home) { home += dt; if (home > 2.5) { open(); if (mine) rest = 0; } } if (gone) { gone += dt; if (gone > 0.8) back(); }
      sfx.hold("wind", clamp((Math.hypot(s.vx, s.vy) - 6) / 34, 0, 0.3), 500 + Math.hypot(s.vx, s.vy) * 45, 0.6);
      cam += (s.x + clamp(s.vx * 0.12, -1, 1.6) + wide * 0.13 - cam) * Math.min(1, dt * 5); camY += (clamp((s.y - 4.5) * 0.35, -1.4, 0.6) - camY) * Math.min(1, dt * 4);
      const g = pen.createLinearGradient(0, -tall / 2, 0, tall / 2); g.addColorStop(0, sky[0]); g.addColorStop(1, sky[1]); pen.fillStyle = g; pen.fillRect(-w / 2, -tall / 2, w, tall * 0.92);          // the hills cover the rest pen.fillStyle = "rgba(255,255,255,.35)"; disc(pen, w * 0.27, -tall * 0.24 - camY * S * 0.1, tall * 0.1);
      [[0.07, 0.1], [0.2, 0.2]].forEach(([much, up], i) => { const { c, W, H } = strips[i], off = (((cam * S * much) % W) + W) % W, y = tall / 2 - H + 1 - camY * S * up + (i ? 0 : 0) + S * 0.3; for (let x = -w / 2 - off; x < w / 2; x += W) pen.drawImage(c, 0, 0, c.width - 1, c.height, x, y, W + 1.5, H); });
      pen.fillStyle = sky[3]; pen.fillRect(-w / 2, tall / 2 - S * 0.32, w, S * 0.33);
      // the end: a chequered gate
      const ex = px(level.end); if (ex < w / 2 + S * 2) { pen.fillStyle = "rgba(255,255,255,.22)"; pen.fillRect(ex, -tall / 2, w, tall); for (let k = 0; k < 24; k++) for (let j = 0; j < 2; j++) { pen.fillStyle = (k + j) % 2 ? "#fff" : "#23262d"; pen.fillRect(ex + (j - 1) * S * 0.3, -tall / 2 + k * S * 0.45, S * 0.3 + 0.5, S * 0.45 + 0.5); } }
      squash = squash.map((q) => Math.max(0, q - dt * 3)); level.pads.forEach(([x, y, half], i) => { const X = px(x), Y = py(y); if (Math.abs(X) > w / 2 + S * 3) return; const dip = Math.sin(squash[i] * 9) * squash[i] * S * 0.3; pen.strokeStyle = "#2c3038"; pen.lineWidth = S * 0.09; pen.lineCap = "round"; pen.beginPath(); for (const q of [-1, 1]) { pen.moveTo(X + q * half * S * 0.85, Y); pen.lineTo(X + q * half * S * 0.62, Y + S * 0.75); } pen.stroke(); pen.strokeStyle = "#ff6b57"; pen.lineWidth = S * 0.2; pen.beginPath(); pen.moveTo(X - half * S, Y); pen.quadraticCurveTo(X, Y + dip * 2, X + half * S, Y); pen.stroke(); });
      const target = s.hook < 0 && !home && !gone ? aim(level, s.x, s.y) : -1; pulse = Math.max(0, pulse - dt * 2.6);
      level.hooks.forEach(([x, y], i) => { const X = px(x), Y = py(y); if (Math.abs(X) > w / 2 + S) return; if (i === target) { pen.strokeStyle = "rgba(255,255,255,.75)"; pen.lineWidth = S * 0.05; pen.beginPath(); pen.arc(X, Y, S * (0.42 + 0.05 * Math.sin(clock * 9)), 0, 6.2832); pen.stroke(); } if (i === ring && pulse) { pen.strokeStyle = `rgba(255,255,255,${pulse * 0.8})`; pen.lineWidth = S * 0.07; pen.beginPath(); pen.arc(X, Y, S * (0.3 + (1 - pulse) * 0.8), 0, 6.2832); pen.stroke(); } pen.fillStyle = "#2c3038"; disc(pen, X, Y, S * 0.25); pen.fillStyle = i === s.hook || i === target ? "#ffd84f" : "#f4f1e8"; disc(pen, X, Y, S * 0.15); });
      if (!gone) {
        trail.push([s.x, s.y]); if (trail.length > 22) trail.shift();
        pen.lineCap = pen.lineJoin = "round"; const v = Math.hypot(s.vx, s.vy); if (v > 7 && trail.length > 3) for (let k = (pen.lineCap = "butt", 1); k < trail.length; k++) { pen.globalAlpha = (k / trail.length) * clamp((v - 7) / 9, 0, 0.55); pen.strokeStyle = colour; pen.lineWidth = S * 0.42 * (k / trail.length); pen.beginPath(); pen.moveTo(px(trail[k - 1][0]), py(trail[k - 1][1])); pen.lineTo(px(trail[k][0]), py(trail[k][1])); pen.stroke(); } pen.globalAlpha = 1; pen.lineCap = "round";
        if (s.hook >= 0) { const [hx, hy] = level.hooks[s.hook]; pen.strokeStyle = "#2c3038"; pen.lineWidth = S * 0.065; pen.beginPath(); pen.moveTo(px(hx), py(hy)); pen.lineTo(px(body.handA.x), py(body.handA.y)); pen.stroke(); }
        const P = (p) => [px(p.x), py(p.y)], chain = (width, tint, ...points) => { pen.strokeStyle = tint; pen.lineWidth = S * width; pen.beginPath(); points.forEach((p, i) => (i ? pen.lineTo(...P(p)) : pen.moveTo(...P(p)))); pen.stroke(); }, ink = "#1d2027"; const up = Math.hypot(s.x - body.hip.x, s.y - body.hip.y) || 1, head = { x: s.x + ((s.x - body.hip.x) / up) * 0.36, y: s.y + ((s.y - body.hip.y) / up) * 0.36 };
        chain(0.15, ink, s, body.elbowB, body.handB); chain(0.17, ink, body.hip, body.kneeB, body.footB); chain(0.17, ink, body.hip, body.kneeA, body.footA); chain(0.23, ink, s, body.hip); chain(0.15, ink, s, body.elbowA, body.handA); pen.fillStyle = ink; disc(pen, ...P(head), S * 0.27); chain(0.1, colour, { x: s.x, y: s.y - 0.02 }, { x: mix(s.x, body.hip.x, 0.25), y: mix(s.y, body.hip.y, 0.25) });
        pen.strokeStyle = colour; pen.lineWidth = S * 0.11; const [hx, hy] = P(head), tilt = Math.atan2(s.y - body.hip.y, s.x - body.hip.x) + Math.PI / 2; pen.save(); pen.translate(hx, hy); pen.rotate(tilt); pen.beginPath(); pen.moveTo(-S * 0.24, -S * 0.06); pen.lineTo(S * 0.24, -S * 0.06); pen.stroke(); pen.beginPath(); pen.moveTo(-S * 0.24, -S * 0.06); pen.quadraticCurveTo(-S * 0.5, S * 0.05 * Math.sin(time * 0.02), -S * clamp(0.45 + s.vx * 0.04, 0.4, 0.95), S * (0.1 + 0.1 * Math.sin(time * 0.023))); pen.stroke(); pen.restore();
      }
      bits.draw(pen, dt);
      const f = clamp(tall * 0.032, 10, 17), say = (text, x, y, size, align, tint = "#fff") => { pen.font = `650 ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillStyle = "rgba(20,24,34,.5)"; pen.fillText(text, x + 1, y + 1.5); pen.fillStyle = tint; pen.fillText(text, x, y); };
      const line = -tall / 2 + f * 1.5, bar = Math.min(w * 0.4, 380), part = clamp(s.x / level.end, 0, 1); say(`Level ${n}`, -w / 2 + 14, line, f * 1.1, "left"); if (falls || row) say(row ? `${row} in a row` : `${falls} ${falls === 1 ? "fall" : "falls"}`, w / 2 - 14, line, f, "right"); pen.lineCap = "round"; pen.lineWidth = f * 0.5; pen.strokeStyle = "rgba(20,24,34,.28)"; pen.beginPath(); pen.moveTo(-bar / 2, line); pen.lineTo(bar / 2, line); pen.stroke(); pen.strokeStyle = "#fff"; pen.beginPath(); pen.moveTo(-bar / 2, line); pen.lineTo(-bar / 2 + bar * part, line); pen.stroke();
      if (home > 0.1) say(`Level ${n} done!`, 0, -tall * 0.12, tall * 0.1 * Math.min(1, home * 4), "center"); else if (mine && s.started !== true && !gone) say("Hold to swing, let go to fly", 0, tall * 0.36, f * 1.3, "center");
    },
  };
}

export const SWINGS = {
  swing: { name: "Rope swinger", hint: "Hold the mouse to hook a rope, let go to fly. Get to the chequered line without falling. It plays by itself when you do nothing.", make: swingToy },
};
