// Two toys about getting bigger: a hole that eats a city, and a sticky ball that picks up the world. How a toy works is told at the top of toys.js.
import { any, between, COLOURS, disc, sparks, scores } from "./toybox.js";
import { sfx } from "./sound.js";

const clamp = (v, low, high) => Math.max(low, Math.min(high, v)), mix = (a, b, t) => a + (b - a) * t, soft = (t) => t * t * (3 - 2 * t);
const say = (pen, text, x, y, size, align = "left", alpha = 0.8, colour = "#fff") => { pen.globalAlpha = alpha; pen.fillStyle = colour; pen.font = `600 ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillText(text, x, y); pen.globalAlpha = 1; };
const sheet = (w, h, sharp = 1) => { const canvas = document.createElement("canvas"); canvas.width = Math.ceil(w * sharp); canvas.height = Math.ceil(h * sharp); const q = canvas.getContext("2d"); q.scale(sharp, sharp); return [canvas, q]; };

const LOW = 0.7;                                                 // the city is seen from above at a slant: depth is drawn 0.7 as long, height goes straight up
const shade = (c, f) => `rgb(${[1, 3, 5].map((i) => Math.round(clamp(parseInt(c.slice(i, i + 2), 16) * f, 0, 255))).join()})`;
/** A picture of a block: what it is, how wide, deep and high. The middle of its foot is the middle of the picture's bottom part. */
function holeToy(w, tall) {
  const kinds = {};
  function kind(name, wide, deep, high, points, draw) { const pad = 6, W = wide + pad * 2, H = high + deep * LOW + pad * 2, [canvas, q] = sheet(W, H, 2); q.translate(W / 2, H - pad - (deep * LOW) / 2); draw(q, wide, deep * LOW, high); kinds[name] = { canvas, W, H, foot: pad + (deep * LOW) / 2, wide, deep, high, points, need: Math.hypot(wide, deep) / 2 * 0.86 }; }
  const block = (q, wide, d, high, side, top, x = 0, up = 0) => { q.fillStyle = side; q.fillRect(x - wide / 2, d / 2 - high - up, wide, high); q.fillStyle = top; q.fillRect(x - wide / 2, -d / 2 - high - up, wide, d); };
  COLOURS.forEach((c, i) => {
    kind(`person${i}`, 9, 9, 17, 1, (q) => { q.fillStyle = "#3a4048"; q.fillRect(-3, -5, 6, 7); q.fillStyle = c; q.beginPath(); q.roundRect(-4.5, -13, 9, 10, 3); q.fill(); q.fillStyle = ["#f0c9a0", "#8d5a3a", "#d9a273"][i % 3]; disc(q, 0, -16, 3.8); });
    for (const way of ["h", "v"]) kind(`car${way}${i}`, way === "h" ? 42 : 21, way === "h" ? 21 : 42, 15, 5, (q, W, d) => { q.fillStyle = "#22262b"; if (way === "h") { disc(q, -12, d / 2 - 1, 4.4); disc(q, 12, d / 2 - 1, 4.4); } else { q.fillRect(-W / 2 - 1, -d / 4, 3, 7); q.fillRect(W / 2 - 2, -d / 4, 3, 7); q.fillRect(-W / 2 - 1, d / 4, 3, 7); q.fillRect(W / 2 - 2, d / 4, 3, 7); } block(q, W, d, 8, shade(c, 0.78), c, 0, 2); if (way === "h") { block(q, 23, d * 0.8, 6, "#9cc6dc", shade(c, 1.12), -2, 9); } else { block(q, W * 0.82, d * 0.5, 6, "#9cc6dc", shade(c, 1.12), 0, 10); } });
    kind(`house${i}`, 74, 62, 58, 14, (q, W, d) => { block(q, W, d, 34, "#efe4d0", "#efe4d0"); q.fillStyle = shade(c, 0.82); q.beginPath(); q.moveTo(-W / 2 - 4, d / 2 - 32); q.lineTo(W / 2 + 4, d / 2 - 32); q.lineTo(W / 2 - 8, -34 - d * 0.12); q.lineTo(-W / 2 + 8, -34 - d * 0.12); q.fill(); q.fillStyle = c; q.beginPath(); q.moveTo(-W / 2 - 4, -d / 2 - 33); q.lineTo(W / 2 + 4, -d / 2 - 33); q.lineTo(W / 2 - 8, -34 - d * 0.12); q.lineTo(-W / 2 + 8, -34 - d * 0.12); q.fill(); q.fillStyle = "#7a5236"; q.fillRect(-7, d / 2 - 20, 14, 20); q.fillStyle = "#8fc3de"; q.fillRect(-29, d / 2 - 23, 14, 12); q.fillRect(15, d / 2 - 23, 14, 12); q.fillStyle = "#8b5a48"; q.fillRect(18, -64, 9, 16); });
    kind(`shop${i}`, 84, 60, 38, 16, (q, W, d, H) => { block(q, W, d, H, "#e6ded2", "#b7b1a6"); q.fillStyle = "#6fa9c6"; q.fillRect(-W / 2 + 6, d / 2 - 22, W - 12, 18); for (let k = 0; k < 7; k++) { q.fillStyle = k % 2 ? "#fff" : c; q.fillRect(-W / 2 + (k * W) / 7, d / 2 - 30, W / 7 + 0.5, 10); } q.fillStyle = "#8d887f"; q.fillRect(-24, -H - 10, 16, 12); });
    const high = [120, 170, 140, 210, 260, 150, 190][i]; kind(`tower${i}`, 88, 78, high, 36 + Math.round(high / 7), (q, W, d, H) => { const wall = ["#8fa3b5", "#c2a489", "#7f95a8", "#a9b4bd", "#6f8aa3", "#b58d7d", "#9aa58c"][i]; block(q, W, d, H, wall, shade(wall, 1.18)); q.fillStyle = "rgba(255,255,255,.16)"; q.fillRect(-W / 2 + 5, -d / 2 - H + 4, W - 10, d - 8); for (let y = d / 2 - H + 9; y < d / 2 - 18; y += 15) for (let x = -W / 2 + 7; x < W / 2 - 10; x += 13) { q.fillStyle = Math.random() < 0.25 ? "#ffe49a" : "#4d6579"; q.fillRect(x, y, 8, 9); } q.fillStyle = "#3e4a55"; q.fillRect(-9, d / 2 - 14, 18, 14); q.fillStyle = shade(wall, 0.8); q.fillRect(8, -H - d * 0.1 - 9, 22, 13); });
  });
  kind("cone", 9, 9, 13, 1, (q) => { q.fillStyle = "#c95f22"; q.fillRect(-5, 0, 10, 3); q.fillStyle = "#f0803c"; q.beginPath(); q.moveTo(-3.6, 1); q.lineTo(3.6, 1); q.lineTo(0, -13); q.fill(); q.fillStyle = "#fff"; q.fillRect(-2.4, -6, 4.8, 2.6); });
  kind("bench", 26, 9, 11, 2, (q) => { q.fillStyle = "#4a4f55"; q.fillRect(-11, -4, 2, 7); q.fillRect(9, -4, 2, 7); q.fillStyle = "#a9713f"; q.fillRect(-13, -5, 26, 4); q.fillRect(-13, -11, 26, 4); });
  kind("bush", 20, 17, 15, 1, (q) => { q.fillStyle = "#3f7d45"; disc(q, -5, -4, 7.5); disc(q, 6, -4, 7); q.fillStyle = "#57a05a"; disc(q, 0, -8, 7.5); });
  ["#4f9a53", "#3f8a4b", "#e29ab5", "#d98b3f"].forEach((c, i) => kind(`tree${i}`, 30, 26, 58, 3, (q) => { q.fillStyle = "#7a5636"; q.fillRect(-3.5, -20, 7, 24); q.fillStyle = shade(c, 0.8); disc(q, -8, -28, 13); disc(q, 9, -28, 13); q.fillStyle = c; disc(q, 0, -39, 16); q.fillStyle = shade(c, 1.15); disc(q, -4, -44, 8); }));
  kind("fountain", 62, 62, 34, 10, (q, W, d) => { q.fillStyle = "#a5adb4"; q.beginPath(); q.ellipse(0, 2, 31, 21, 0, 0, 6.3); q.fill(); q.fillStyle = "#c9d0d5"; q.beginPath(); q.ellipse(0, -5, 31, 21, 0, 0, 6.3); q.fill(); q.fillStyle = "#68b7dc"; q.beginPath(); q.ellipse(0, -5, 26, 17, 0, 0, 6.3); q.fill(); q.fillStyle = "#c9d0d5"; q.fillRect(-4, -26, 8, 22); q.fillStyle = "#dff2fb"; q.beginPath(); q.ellipse(0, -28, 13, 6, 0, 0, 6.3); q.fill(); });

  const BX = 400, BY = 360, ROAD = 92, NX = 6, NY = 5, WX = NX * BX + ROAD, WY = NY * BY + ROAD, bits = sparks(), NAMES = [["Gulp", "#eab021"], ["Pit Stop", "#3f9b6c"], ["Nibbles", "#a05cb8"], ["Vacuum Bob", "#f09aa6"]];
  const best = scores("hole"); let things, holes, ground, clock, over, pops, me, cam = null, city = 0, seen = false, mine = false, away = 0, whole = 1, left = 1;
  function put(k, x, y, more) { things.push({ k: kinds[k], x, y, shake: 0, ...more }); }
  function start() {
    things = []; ground = []; pops = []; clock = 100; over = 0; cam = null; city++;
    for (let r = 0; r < NY; r++) for (let c = 0; c < NX; c++) {
      const x0 = ROAD + c * BX, y0 = ROAD + r * BY, W = BX - ROAD, H = BY - ROAD, mid = c > 0 && c < NX - 1 && r > 0 && r < NY - 1, sort = Math.random() < 0.2 ? "park" : mid && Math.random() < 0.7 ? "towers" : any(["houses", "houses", "shops", "parking"]), at = (u, v) => [x0 + W * u, y0 + H * v];
      ground.push({ x: x0, y: y0, w: W, h: H, colour: sort === "park" ? "#7dbb6a" : sort === "houses" ? "#93c67c" : "#c9c5bb" });
      if (sort === "towers") for (const [u, v] of [[0.24, 0.27], [0.76, 0.27], [0.24, 0.78], [0.76, 0.78]]) put(`tower${Math.floor(Math.random() * 7)}`, ...at(u, v));
      if (sort === "houses") for (const u of [0.18, 0.5, 0.82]) for (const v of [0.24, 0.8]) put(`house${Math.floor(Math.random() * 7)}`, ...at(u, v));
      if (sort === "shops") for (const u of [0.2, 0.53, 0.86]) for (const v of [0.22, 0.82]) put(`shop${Math.floor(Math.random() * 7)}`, ...at(u - 0.02, v));
      if (sort === "parking") for (let k = 0; k < 7; k++) for (const v of [0.2, 0.78]) if (Math.random() < 0.8) put(`carv${Math.floor(Math.random() * 7)}`, ...at(0.1 + k * 0.135, v));
      if (sort === "park") { put("fountain", ...at(0.5, 0.5)); for (let k = 0; k < 13; k++) { const [u, v] = [between(0.06, 0.94), between(0.08, 0.95)]; if (Math.hypot(u - 0.5, v - 0.5) > 0.2) put(`tree${Math.floor(Math.random() * 4)}`, ...at(u, v)); } }
      for (let k = 0; k < 4; k++) put(any(["bench", "bush", "bush", "cone"]), ...at(between(0.1, 0.9), any([0.03, 0.52, 0.97]))); for (const u of [0.02, 0.98]) for (const v of [0.05, 0.5, 0.95]) if (sort !== "park" && Math.random() < 0.6) put("tree0", ...at(u, v));
      for (let k = 0; k < 7; k++) { const [x, y] = at(between(0.03, 0.97), any([0.01, 0.99, 0.5])); put(`person${Math.floor(Math.random() * 7)}`, x, y, { vx: between(-16, 16), vy: 0, home: [x0 + 6, x0 + W - 6] }); }
    }
    for (let r = 0; r <= NY; r++) for (let k = 0; k < 4; k++) { const way = k % 2 ? 1 : -1; put(`carh${Math.floor(Math.random() * 7)}`, between(0, WX), r * BY + ROAD / 2 + way * 20, { vx: way * between(55, 90), vy: 0 }); }
    for (let c = 0; c <= NX; c++) for (let k = 0; k < 3; k++) { const way = k % 2 ? 1 : -1; put(`carv${Math.floor(Math.random() * 7)}`, c * BX + ROAD / 2 - way * 20, between(0, WY), { vx: 0, vy: way * between(50, 80) }); }
    whole = left = things.reduce((a, t) => a + t.k.points, 0);
    holes = [["You", "#4aa8ff"], ...NAMES].map(([name, colour], i) => ({ name, colour, x: i ? between(0.1, 0.9) * WX : (Math.floor(NX / 2)) * BX + ROAD / 2, y: Math.round(between(0, NY)) * BY + ROAD / 2, vx: 0, vy: 0, score: 0, R: 24, wait: 0, think: 0, goal: null, dash: 0, eaten: 0 })); me = holes[0];
  }
  start();
  function steer(h, dt) {
    if ((h.think -= dt) > 0 && h.goal && !h.goal.fall && !h.goal.gone) return; h.think = between(0.5, 1.1); let best = 0; h.goal = null;
    for (const t of things) { if (t.fall || t.k.need > h.R) continue; const far = Math.hypot(t.x - h.x, t.y - h.y), v = (t.k.points ** 0.8 * between(0.8, 1.2)) / (far + 70); if (v > best) { best = v; h.goal = t; } }
    for (const o of holes) if (o !== h && !o.wait && h.R > o.R * 1.15) { const far = Math.hypot(o.x - h.x, o.y - h.y); if (far < 260) { h.goal = o; break; } }
  }
  return {
    slow: true, dots: 1.7e6,                                     // MEASURED with the whole city in view: 5.9% of the graphics chip at 60 pictures a second
    now: () => ({ mine, score: me.score, clock }),
    poke() { if (!mine) { mine = seen = true; away = 0; start(); return; } if (!me.wait) { me.dash = 0.7; sfx.whoosh(0.2); } },
    frame(pen, dt, { mouse, time }) {
      if (mouse) seen = true; away = mouse ? 0 : away + dt; if (away > 5) mine = false; if (mine) best.offer(me.score); clock = Math.max(0, clock - dt); if ((clock <= 0 || left < whole * 0.13) && !over) { over = 0.001; sfx.party(); } if (over) { over += dt; if (over > 6) { start(); } }
      for (const h of holes) {
        if (h.wait) { h.wait -= dt; if (h.wait <= 0) { h.wait = 0; h.x = between(0.05, 0.95) * WX; h.y = Math.round(between(0, NY)) * BY + ROAD / 2; h.vx = h.vy = 0; } continue; }
        let dx = 0, dy = 0; const fast = (118 + h.R * 0.62) * (h.dash > 0 ? 1.9 : 1) * (h === me ? 1.12 : 0.92); h.dash -= dt;
        if (h === me && mouse && cam) { dx = mouse.x / cam.s + cam.x - h.x; dy = mouse.y / cam.s / LOW + cam.y - h.y; } else if (h !== me || !mine) { steer(h, dt); if (h.goal) { dx = h.goal.x - h.x; dy = h.goal.y - h.y; } }
        const far = Math.hypot(dx, dy) || 1, go = over ? 0 : Math.min(1, far / (h.R * 0.5)) * fast; h.vx += ((dx / far) * go - h.vx) * Math.min(1, dt * 5); h.vy += ((dy / far) * go - h.vy) * Math.min(1, dt * 5);
        h.x = clamp(h.x + h.vx * dt, 0, WX); h.y = clamp(h.y + h.vy * dt, 0, WY); const goal = 24 + 2.35 * Math.sqrt(h.score); if (h === me && Math.floor(goal / 14) > Math.floor(h.R / 14) && h.R > 24.5 && goal - h.R < 0.5) { sfx.bloop(Math.floor(goal / 14) % 10, 0.35); bits.add((h.x - (cam?.x || 0)) * (cam?.s || 1), (h.y - (cam?.y || 0)) * LOW * (cam?.s || 1), h.colour, 16, 260, 3); } h.R += (goal - h.R) * Math.min(1, dt * 4);
      }
      for (const h of holes) for (const o of holes) if (h !== o && !h.wait && !o.wait && h.R > o.R * 1.12 && Math.hypot(h.x - o.x, h.y - o.y) < h.R * 0.8) { const points = 10 + Math.round(o.score * 0.3); h.score += points; o.score = Math.round(o.score * 0.6); o.wait = 3; o.R = 24; pops.push({ x: h.x, y: h.y, text: `${h.name} ate ${o.name}!`, age: 0, colour: h.colour, big: true }); sfx.bloop(0, 0.5); }
      let gone = false;
      for (const t of things) {
        if (t.fall) { const f = t.fall; f.v += 620 * dt; f.z += f.v * dt; f.a += f.spin * dt; t.x += (f.hole.x - t.x) * Math.min(1, dt * 7); t.y += (f.hole.y - t.y) * Math.min(1, dt * 7); if (f.z > t.k.high + 30) { t.gone = gone = true; f.hole.score += t.k.points; f.hole.eaten++; if (f.hole === me) { sfx.pop(clamp(1.35 - t.k.need / 70, 0.45, 1.35)); if (t.k.points > 8) sfx.thud(0.3); if (pops.length < 14) pops.push({ x: me.x + between(-0.5, 0.5) * me.R, y: me.y, text: `+${t.k.points}`, age: 0, colour: "#fff" }); } } continue; }
        if (t.vx || t.vy) { t.x += t.vx * dt; t.y += t.vy * dt; if (t.home) { if (t.x < t.home[0] || t.x > t.home[1]) { t.x = clamp(t.x, ...t.home); t.vx *= -1; } } else { if (t.x < -40) t.x = WX + 40; if (t.x > WX + 40) t.x = -40; if (t.y < -40) t.y = WY + 40; if (t.y > WY + 40) t.y = -40; } }
        t.shake = Math.max(0, t.shake - dt * 4);
        for (const h of holes) { if (h.wait) continue; const dx = h.x - t.x, dy = h.y - t.y; if (Math.abs(dx) > h.R + 60 || Math.abs(dy) > h.R + 60) continue; const far = Math.hypot(dx, dy); if (far < h.R * 0.86 && t.k.need <= h.R) { t.fall = { hole: h, z: 0, v: 20, a: 0, spin: clamp(-dx / 40, -1.4, 1.4) + between(-0.3, 0.3) }; break; } if (far < h.R + t.k.wide * 0.4) { t.shake = 1; if (t.k.need <= h.R) { t.x += (dx / far) * 30 * dt; t.y += (dy / far) * 30 * dt; } } }
      }
      if (gone) { things = things.filter((t) => !t.gone); left = things.reduce((a, t) => a + t.k.points, 0); }
      // the camera follows, and goes up when the hole grows
      const want = Math.max(tall / (330 + me.R * 7.2), w / (560 + me.R * 11), tall / (WY * LOW), w / WX); if (!cam) cam = { x: me.x, y: me.y, s: want }; cam.s += (want - cam.s) * Math.min(1, dt * 1.5); cam.x += (me.x - cam.x) * Math.min(1, dt * 4); cam.y += (me.y - cam.y) * Math.min(1, dt * 4); const vx = w / 2 / cam.s, vy = tall / 2 / cam.s / LOW, edge = 30; cam.x = vx * 2 > WX ? WX / 2 : clamp(cam.x, vx - edge, WX - vx + edge); cam.y = vy * 2 > WY ? WY / 2 : clamp(cam.y, vy - edge - 60, WY - vy + edge);
      pen.save(); pen.beginPath(); pen.rect(-w / 2, -tall / 2, w, tall); pen.clip(); pen.fillStyle = "#8fc3d6"; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.scale(cam.s, cam.s); pen.translate(-cam.x, -cam.y * LOW);
      const L = cam.x - vx, T = cam.y - vy, Rr = cam.x + vx, B = cam.y + vy;
      pen.fillStyle = "#5d6469"; pen.fillRect(0, 0, WX, WY * LOW); pen.fillStyle = "#e8e4d4"; for (let r = 0; r <= NY; r++) { const y = r * BY + ROAD / 2; if (y > T && y < B) for (let x = Math.max(0, Math.floor(L / 60) * 60); x < Math.min(WX, Rr); x += 60) if ((x + 20) % BX > ROAD) pen.fillRect(x, (y - 1.5) * LOW, 28, 2.4); } for (let c = 0; c <= NX; c++) { const x = c * BX + ROAD / 2; if (x > L && x < Rr) for (let y = Math.max(0, Math.floor(T / 60) * 60); y < Math.min(WY, B); y += 60) if ((y + 20) % BY > ROAD) pen.fillRect(x - 1.3, y * LOW, 2.6, 26 * LOW); }
      for (const g of ground) { if (g.x > Rr || g.x + g.w < L || g.y > B || g.y + g.h < T) continue; pen.fillStyle = "#d8d4ca"; pen.beginPath(); pen.roundRect(g.x - 9, (g.y - 9) * LOW, g.w + 18, (g.h + 18) * LOW, 12); pen.fill(); pen.fillStyle = g.colour; pen.beginPath(); pen.roundRect(g.x + 6, (g.y + 6) * LOW, g.w - 12, (g.h - 12) * LOW, 8); pen.fill(); }
      const draw = (t, x, y, a) => { const k = t.k; if (a) { pen.save(); pen.translate(x, y - k.high * 0.4); pen.rotate(a); pen.drawImage(k.canvas, -k.W / 2, k.high * 0.4 + k.foot - k.H, k.W, k.H); pen.restore(); } else pen.drawImage(k.canvas, x - k.W / 2, y + k.foot - k.H, k.W, k.H); };
      for (const h of [...holes].sort((a, b) => a.R - b.R)) {
        if (h.wait) continue; const x = h.x, y = h.y * LOW, R = h.R; pen.fillStyle = "#050507"; pen.beginPath(); pen.ellipse(x, y, R, R * LOW, 0, 0, 6.2832); pen.fill(); pen.fillStyle = "#3a332c"; pen.beginPath(); pen.ellipse(x, y, R, R * LOW, 0, 3.1416, 6.2832); pen.ellipse(x, y, R, R * 0.4, 0, 6.2832, 3.1416, true); pen.fill();
        const mine = things.filter((t) => t.fall?.hole === h); if (mine.length) { pen.save(); pen.beginPath(); pen.moveTo(x - R, y - 600); pen.lineTo(x + R, y - 600); pen.lineTo(x + R, y); pen.ellipse(x, y, R, R * LOW, 0, 0, 3.1416); pen.closePath(); pen.clip(); for (const t of mine) draw(t, t.x, t.y * LOW + t.fall.z, t.fall.a); pen.restore(); }
        pen.strokeStyle = h.colour; pen.lineWidth = 3.2; pen.beginPath(); pen.ellipse(x, y, R, R * LOW, 0, 0, 6.2832); pen.stroke();
      }
      const up = things.filter((t) => !t.fall && t.x > L - 60 && t.x < Rr + 60 && t.y > T - 60 && t.y < B + 260 / LOW).sort((a, b) => a.y - b.y);
      for (const t of up) { const hides = t.k.high > 40 && !me.wait && t.y > me.y && (t.y - me.y) * LOW < t.k.high + me.R && Math.abs(t.x - me.x) < t.k.wide / 2 + me.R * 0.8; t.thin = (t.thin ?? 1) + ((hides ? 0.38 : 1) - (t.thin ?? 1)) * Math.min(1, dt * 8); pen.globalAlpha = t.thin; draw(t, t.x + (t.shake ? Math.sin(time * 0.05 + t.x) * t.shake * 1.3 : 0), t.y * LOW, t.shake && t.k.need > 20 ? Math.sin(time * 0.03 + t.y) * 0.02 * t.shake : 0); } pen.globalAlpha = 1;
      const size = 13 / cam.s; for (const h of holes) if (!h.wait) say(pen, h === me && !seen ? "Curlicue" : h.name, h.x, h.y * LOW + h.R * LOW + size * 0.95, size, "center", 0.95, h.colour);
      pops = pops.filter((p) => (p.age += dt) < (p.big ? 1.8 : 0.9)); for (const p of pops) { const s = (p.big ? 20 : 15) / cam.s; say(pen, p.text, p.x, p.y * LOW - (24 + p.age * 60) / cam.s, s, "center", clamp(2 - p.age * (p.big ? 1.1 : 2.2), 0, 1), p.colour); }
      pen.restore(); bits.draw(pen, dt);
      const f = Math.max(11, Math.min(15, w / 60)), order = [...holes].sort((a, b) => b.score - a.score), show = w > 420 ? 5 : 3; pen.fillStyle = "rgba(20,24,30,.62)"; pen.beginPath(); pen.roundRect(w / 2 - f * 12.5, -tall / 2 + 10, f * 11.8, f * 1.65 * show + f * 0.7, 8); pen.fill(); order.slice(0, show).forEach((h, i) => { const y = -tall / 2 + 10 + f * (1.15 + i * 1.65); say(pen, `${i + 1}  ${h === me && !seen ? "Curlicue" : h.name}`, w / 2 - f * 12, y, f, "left", 0.95, h.colour); say(pen, String(h.score), w / 2 - f * 1.3, y, f, "right", 0.95); });
      pen.fillStyle = "rgba(20,24,30,.62)"; pen.beginPath(); pen.roundRect(-f * 2.7, -tall / 2 + 10, f * 5.4, f * 1.9, 8); pen.fill(); say(pen, `${Math.floor(Math.ceil(clock) / 60)}:${String(Math.ceil(clock) % 60).padStart(2, "0")}`, 0, -tall / 2 + 10 + f, f * 1.15, "center", 0.95);
      if (over) { const u = soft(clamp(over * 2, 0, 1)), first = order[0]; pen.fillStyle = `rgba(16,18,24,${0.6 * u})`; pen.fillRect(-w / 2, -tall / 2, w, tall); say(pen, `${first === me && !seen ? "Curlicue" : first.name} ${first === me && seen ? "win" : "wins"}!`, 0, -f * 1.4, f * 3 * u, "center", u, first.colour); say(pen, `${first.score} points, ${first.eaten} things swallowed. The next city is coming.`, 0, f * 1.8, f * 1.15, "center", u * 0.9); }
    },
  };
}

// What the ball can pick up, with how big it is in centimetres.
const STUFF = [["🐜", 0.8], ["🐞", 0.9], ["💊", 1.6], ["🎲", 1.7], ["🍬", 2], ["🪙", 2.3], ["📎", 3], ["🍓", 3.4], ["🌰", 3], ["🍒", 4], ["🔑", 5.5], ["🥚", 5.5], ["🍪", 7], ["🍎", 8], ["🐭", 9], ["🧁", 8], ["☕", 11], ["📱", 15], ["✏️", 17], ["🥕", 18], ["🍌", 19], ["📕", 24], ["🍕", 29], ["👟", 29], ["🦆", 40], ["🧸", 36], ["⚽", 22], ["🐈", 46], ["🐕", 75], ["🎸", 100], ["🪑", 92], ["🧹", 135], ["🐑", 120], ["🚲", 170], ["🛋️", 200], ["🏍️", 215], ["🐄", 230], ["🚗", 430], ["🐘", 520], ["🚐", 550], ["🌳", 800], ["🚚", 900], ["🌴", 1000], ["🏠", 1100], ["🚌", 1200], ["🏡", 1400], ["⛪", 2600], ["🐋", 2500], ["✈️", 4200], ["🏢", 5200], ["🎡", 6500], ["🏰", 8500], ["🗽", 9300], ["🏟️", 25000], ["🚢", 31000], ["🗼", 33000], ["🌉", 9e4], ["🏝️", 15e4], ["🌋", 32e4], ["🗻", 38e4], ["🏔️", 65e4], ["🏙️", 14e5], ["☄️", 2e6], ["⛰️", 3e6], ["☁️", 7e6], ["🏜️", 12e6], ["🌊", 25e6], ["🌀", 6e7], ["🗾", 15e7], ["🌕", 35e7], ["🌑", 48e7], ["🌍", 127e7], ["🌎", 15e8], ["🔵", 5e9], ["🪐", 12e9], ["🟠", 14e9], ["🔴", 6e10], ["☀️", 14e10], ["⭐", 3e11]];
const PLACES = [[0, "On the desk", "#e9c79b", "#f7e7cd", "#a8713f", "books"], [1, "On the floor", "#cfe0e6", "#f3efe4", "#b98d5e", "books"], [2, "In the garden", "#8ed0ef", "#e2f4f6", "#6aa84f", "hills"], [3, "In the street", "#86c3ea", "#e8f1f2", "#70777d", "city"], [4, "In the city", "#7fb2e0", "#f6dcc0", "#5f7f58", "city"], [5.2, "Across the land", "#6fa8dc", "#dff0ee", "#5d9150", "hills"], [7, "Across the sea", "#355f9c", "#a9d7ea", "#2f6f9f", "hills"], [8.4, "In space", "#0b1030", "#2a2a5e", "#45407a", "stars"], [10.4, "Among the stars", "#07060f", "#3a1f4a", "#2a1c40", "stars"]];
/** A sticky ball that picks up whatever is smaller than itself: from ants on a desk to the stars. */
function katamariToy(w, tall) {
  const pictures = new Map(), bits = sparks(), D2 = 176, floor = tall * 0.3, big = Math.min(tall * 0.155, w * 0.12);
  const picture = (e) => { let p = pictures.get(e); if (!p) { const [canvas, q] = sheet(D2, D2); q.font = `${D2 * 0.76}px "Segoe UI Emoji", sans-serif`; q.textAlign = "center"; q.textBaseline = "middle"; q.fillStyle = "#000"; q.fillText(e, D2 / 2, D2 * 0.54); pictures.set(e, (p = canvas)); } return p; };
  let R, X, Z, vz, turn, stuck, ahead, spawnAt, wall, v, last, count, ending, stars = 0, jump = 0, lost, shown, name = "", nameAge = 9, scroll = 0, slow = 0, auto = 0;
  function start() { R = 3; X = 0; Z = 0; vz = 0; turn = 0; stuck = []; ahead = []; spawnAt = 6; wall = 60; v = 1; last = ""; count = 0; ending = 0; lost = []; shown = R; }
  start();
  const sky = Array.from({ length: 90 }, () => [between(-0.5, 0.5) * w, between(-0.5, 0.3) * tall, between(0.6, 1.8)]), rand = Array.from({ length: 64 }, () => Math.random());
  const blend = (a, b, t) => `rgb(${[1, 3, 5].map((i) => Math.round(mix(parseInt(a.slice(i, i + 2), 16), parseInt(b.slice(i, i + 2), 16), t))).join()})`;
  const length = (cm) => { const d = cm * 2; const [n, u] = d < 100 ? [d, "cm"] : d < 1e5 ? [d / 100, "m"] : d < 1e11 ? [d / 1e5, "km"] : [d / 1e11, "million km"]; return `${n < 10 ? n.toFixed(1) : Math.round(n).toLocaleString("en")} ${u}`; };
  const LEAP = 8.4;                                                // it rises 2.7 times its radius, and the biggest thing in the way needs 1.5
  const LAND = 0.12;                                               // things sink a little into the ground, so that they look planted
  return {
    poke() { if (!ending) jump = 0.28; },
    frame(pen, dt, { time, mouse }) {
      const push = mouse ? clamp(1 + (mouse.x / w) * 1.7, 0.25, 1.9) : 1.05; v += ((slow > 0 ? 0.25 : push) - v) * Math.min(1, dt * 3.5); slow -= dt; const go = ending ? 1.2 : (Z > 0 && slow <= 0 ? Math.max(v, 1.05) : v) * 3.1;
      X += go * R * dt; turn += go * dt; scroll += go * dt; jump -= dt; if (jump > 0 && Z <= 0.02 * R) { vz = LEAP * R; jump = 0; sfx.boing(3, 0.25); }
      vz -= 13 * R * dt; Z += vz * dt; if (Z < 0) { if (vz < -3 * R) sfx.thud(0.18); Z = 0; vz = 0; }
      const s = big / shown, right = (w * 0.62) / s + X; shown += (R - shown) * Math.min(1, dt * 1.8);
      while (spawnAt < right && !ending) {                         // new things come up on the right
        if (spawnAt > wall) { const list = STUFF.filter(([, c]) => c > R * 1.7 && c < R * 4.4); wall = spawnAt + R * between(13, 24); if (list.length) { const [e, c] = any(list); ahead.push({ e, c: Math.min(c, R * 2.7), x: spawnAt + R * 1.6, block: true }); spawnAt += R * 3.6; continue; } }
        const list = STUFF.filter(([, c]) => c > R * 0.2 && c < R * 1.25), [e, c] = any(list.length ? list : [STUFF[STUFF.length - 1]]); ahead.push({ e, c: Math.max(R * 0.3, Math.min(c, R * 1.1)) * between(0.88, 1.12), x: spawnAt, flip: Math.random() < 0.5 }); spawnAt += R * between(0.35, 1.05);
      }
      auto -= dt;
      for (const t of ahead) {
        const dx = t.x - X, h = t.c * 0.42, dy = h - (R + Z), far = Math.hypot(dx, dy);
        if (t.block) {
          if (t.hit) continue;
          if (R > t.c * 0.8) { t.block = false; continue; }
          if (!mouse && dx > 0 && dx < R * 2.2 && Z === 0 && auto <= 0) { auto = 1; if (Math.random() < 0.86) { vz = LEAP * R; sfx.boing(3, 0.18); } }
          if (Math.abs(dx) < t.c * 0.3 + R * 0.3 && Z < t.c * 0.56) { t.hit = true; slow = 0.55; v = -0.9; sfx.thud(0.5); for (const x of stuck.splice(-4)) lost.push({ e: x.e, c: x.c, x: X + between(-0.5, 0.5) * R, y: R * 1.4, vx: between(-3, 1) * R, vy: between(3, 6) * R, a: 0, spin: between(-6, 6), age: 0 }); }
          continue;
        }
        if (far < R + t.c * 0.3 && dx < R) {
          t.got = true; count++; const z = between(-0.85, 0.85), a = Math.atan2(dy, dx) - turn; stuck.push({ e: t.e, c: t.c, a, z, d: R * Math.sqrt(1 - z * z) * 0.99, tilt: between(-0.5, 0.5), age: 0, least: between(0.2, 0.36) }); R += t.c * 0.082; if (t.e !== name) { name = t.e; nameAge = 0; }
          sfx.pop(clamp(1.5 - (t.c / R) * 0.7, 0.6, 1.5)); if (count % 12 === 0) sfx.chime(Math.floor(count / 12) % 10, 0.22); bits.add(clamp((t.x - X) * s, -big, big), floor - t.c * 0.4 * s, "#fff2c0", 3, 120, 2);
        }
      }
      const left = X - (w * 0.62) / s; ahead = ahead.filter((t) => !t.got && t.x > left - t.c); if (stuck.length > 85) stuck.shift();          // older things stay a bit too big on purpose: otherwise the ball would look bare nameAge += dt;
      if (R > 3.2e11 && !ending) { ending = 0.001; sfx.party(); } if (ending) { ending += dt; if (ending > 4) { stars++; start(); } }
      // the sky and the ground slowly change with the size
      const level = Math.log10(R / 3), at = Math.max(0, PLACES.findLastIndex((p) => level >= p[0])), p = PLACES[at], n = PLACES[at + 1] || p, t = n === p ? 0 : soft(clamp((level - n[0] + 0.35) / 0.35, 0, 1)), ground = blend(p[4], n[4], t), lift = ending ? soft(clamp((ending - 0.6) / 2.6, 0, 1)) : 0;
      const g = pen.createLinearGradient(0, -tall / 2, 0, floor); g.addColorStop(0, blend(p[2], n[2], t)); g.addColorStop(1, blend(p[3], n[3], t)); pen.fillStyle = g; pen.fillRect(-w / 2, -tall / 2, w, tall);
      const dark = clamp((level - 7.9) / 0.6, 0, 1); if (dark) { pen.fillStyle = "#fff"; pen.globalAlpha = dark * 0.85; for (const [x, y, r] of sky) pen.fillRect(x, y, r, r); pen.globalAlpha = 1; }
      for (const [kind, much] of [[p[5], 1 - t], [n[5], t]]) for (const [far, high, tint] of [[0.10, 0.34, 0.2], [0.22, 0.2, 0.36]]) {
        if (much < 0.02 || kind === "stars") continue; pen.globalAlpha = tint * much; pen.fillStyle = blend(p[4], n[4], t); const step = w * (kind === "hills" ? 0.09 : 0.055), off = scroll * far * big, first = Math.floor(off / step); pen.beginPath(); pen.moveTo(-w / 2 - step, floor);
        for (let k = -1; k * step < w + step * 3; k++) { const x = -w / 2 + k * step - (off % step), i = first + k, u = rand[(((i % 64) + 64) % 64)]; if (kind === "hills") pen.lineTo(x, floor - tall * high * (0.45 + 0.35 * Math.sin(i * 0.55 * (far > 0.15 ? 1.4 : 1)) + 0.16 * u)); else { const y = floor - tall * high * (kind === "books" ? 0.55 + 0.45 * u : 0.3 + 0.95 * u); pen.lineTo(x, y); pen.lineTo(x + step * (kind === "books" ? 1 : 0.86), y); if (kind === "city") { pen.lineTo(x + step * 0.86, floor); pen.lineTo(x + step, floor); } } }
        pen.lineTo(w / 2 + step * 3, floor); pen.fill();
      }
      pen.globalAlpha = 1; pen.fillStyle = ground; pen.fillRect(-w / 2, floor, w, tall / 2 - floor); pen.fillStyle = "rgba(255,255,255,.13)"; pen.fillRect(-w / 2, floor, w, 3); pen.fillStyle = "rgba(0,0,0,.09)"; const gap = big * 1.5; for (let x = -w / 2 - ((scroll * big) % gap) - gap; x < w / 2; x += gap) { pen.beginPath(); pen.moveTo(x + gap * 0.5, floor + 3); pen.lineTo(x + gap * 0.62, floor + 3); pen.lineTo(x + gap * 0.42, tall / 2); pen.lineTo(x + gap * 0.12, tall / 2); pen.fill(); }
      const show = (e, x, y, c, a = 0, flip = false) => { const d = (c / 0.8) * s; pen.save(); pen.translate(x, y); if (a) pen.rotate(a); if (flip) pen.scale(-1, 1); pen.drawImage(picture(e), -d / 2, -d / 2, d, d); pen.restore(); };
      for (const o of ahead) { const x = (o.x - X) * s; if (x < w / 2 + o.c * s && x > -w / 2 - o.c * s) { pen.fillStyle = "rgba(0,0,0,.16)"; pen.beginPath(); pen.ellipse(x, floor + 2, o.c * s * 0.42, o.c * s * 0.07, 0, 0, 6.3); pen.fill(); show(o.e, x, floor - o.c * s * (0.5 - LAND * 0.4) + 1, o.c, o.block ? Math.sin(time * 0.02) * (o.hit ? 0.03 : 0) : 0, o.flip); } }
      const r = R * s, y = floor - r - Z * s - lift * (tall * 0.4), k = 1 - lift * 0.55; pen.fillStyle = `rgba(0,0,0,${0.22 * (1 - lift)})`; pen.beginPath(); pen.ellipse(0, floor + 3, r * 0.85, r * 0.12, 0, 0, 6.3); pen.fill();
      pen.save(); pen.translate(0, y); pen.scale(k, k); if (lift) { const glow = pen.createRadialGradient(0, 0, r * 0.4, 0, 0, r * 3); glow.addColorStop(0, `rgba(255,236,150,${lift})`); glow.addColorStop(1, "rgba(255,236,150,0)"); pen.fillStyle = glow; disc(pen, 0, 0, r * 3); }
      const layer = [...stuck].sort((a, b) => a.z - b.z), one = (o) => { const a = o.a + turn; show(o.e, Math.cos(a) * o.d * s, Math.sin(a) * o.d * s, Math.max(o.c, R * o.least) * (1 + 0.45 * Math.max(0, 1 - o.age * 4)), a + Math.PI / 2 + o.tilt); };
      for (const o of stuck) { o.age += dt; o.d += (R * Math.sqrt(1 - o.z * o.z) * 0.99 - o.d) * Math.min(1, dt * (o.age < 1 ? 3 : 0.5)); } for (const o of layer) if (o.z < 0) one(o);
      pen.fillStyle = "#e4574c"; disc(pen, 0, 0, r * 0.96); pen.save(); pen.rotate(turn); pen.fillStyle = "#f7c948"; for (let i = 0; i < 7; i++) { const q = i * 0.8976; disc(pen, Math.cos(q) * r * 0.62, Math.sin(q) * r * 0.62, r * 0.13); } disc(pen, 0, 0, r * 0.17); pen.restore(); pen.fillStyle = "rgba(255,255,255,.14)"; disc(pen, -r * 0.25, -r * 0.3, r * 0.5);
      for (const o of layer) if (o.z >= 0) one(o); pen.restore();
      lost = lost.filter((o) => (o.age += dt) < 1.6); for (const o of lost) { o.vy -= 13 * R * dt; o.x += o.vx * dt; o.y += o.vy * dt; o.a += o.spin * dt; pen.globalAlpha = clamp(3.2 - o.age * 2, 0, 1); show(o.e, (o.x - X) * s, floor - o.y * s, o.c, o.a); } pen.globalAlpha = 1; bits.draw(pen, dt);
      const f = Math.max(11, Math.min(17, w / 55)), txt = (a, x, y2, z, al, c = "#fff") => { say(pen, a, x + 1, y2 + 1.4, z, al, 0.7, "#000"); say(pen, a, x, y2, z, al, 1, c); };
      txt(length(R), -w / 2 + 14, -tall / 2 + f * 1.4, f * 1.7, "left"); txt(`${t > 0.5 ? n[1] : p[1]} · ${count} things`, -w / 2 + 14, -tall / 2 + f * 3.1, f, "left"); if (stars) txt("★".repeat(Math.min(stars, 12)), w / 2 - 14, -tall / 2 + f * 1.4, f * 1.4, "right", "#ffe27a");
      if (ending > 0.5) txt("It has become a star!", 0, tall * 0.12, f * 2.2, "center", "#ffe27a");
    },
  };
}

export const ROLLS = {
  hole: { name: "Hungry hole", hint: "Click to play your own round. The hole follows your mouse and swallows what fits, a click is a burst of speed. Bigger holes eat smaller ones.", make: holeToy },
  katamari: { name: "Sticky ball", hint: "It picks up everything smaller than itself, from ants to stars. Click to jump over big things, move the mouse right to go faster.", make: katamariToy },
};
