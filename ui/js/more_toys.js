// More toys. How a toy works is told at the top of toys.js.
import { any, between, cells, COLOURS, disc, rgb, sparks, inked, ink, narrow } from "./toybox.js";
import { sfx } from "./sound.js";

/** Coloured sand that piles up, slides over ramps and drains away when there is too much. */
function sandToy(w, tall) {
  const size = Math.max(2.5, tall / 120), cols = Math.floor(w / size), rows = Math.floor(tall / size), grid = new Uint8Array(cols * rows), shade = new Uint8Array(cols * rows).map(() => between(0, 46)), look = cells(cols, rows), bits = sparks(), paints = COLOURS.map(rgb), WALL = 99;
  let age = 0, count = 0, drain = 0, due = 0;
  for (const [cx, cy, slope] of [[0.3, 0.42, 0.35], [0.7, 0.42, -0.35], [0.5, 0.66, 0]]) for (let k = -0.09 * cols; k < 0.09 * cols; k++) { const x = Math.round(cx * cols + k), y = Math.round(cy * rows + (slope ? k * slope : Math.abs(k) * 0.45)); for (let t = 0; t < 2; t++) grid[(y + t) * cols + x] = WALL; }
  const put = (x, y, wide, colour, chance) => { for (let dy = -wide; dy <= wide; dy++) for (let dx = -wide; dx <= wide; dx++) { const at = (y + dy) * cols + x + dx; if (dx * dx + dy * dy <= wide * wide && x + dx >= 0 && x + dx < cols && y + dy >= 0 && y + dy < rows && !grid[at] && Math.random() < chance) grid[at] = colour; } };
  function fall() {
    count = 0;
    for (let y = rows - 1; y >= 0; y--) {
      const back = Math.random() < 0.5;
      for (let k = 0; k < cols; k++) {
        const x = back ? cols - 1 - k : k, at = y * cols + x, c = grid[at];
        if (!c || c === WALL) continue;
        count++;
        if (y === rows - 1) { if (drain > 0 && Math.abs(x - cols / 2) < cols * 0.09) grid[at] = 0; continue; }
        const below = at + cols, side = Math.random() < 0.5 ? 1 : -1;
        if (!grid[below]) { grid[below] = c; grid[at] = 0; } else for (const s of [side, -side]) if (x + s >= 0 && x + s < cols && !grid[below + s] && !grid[at + s]) { grid[below + s] = c; grid[at] = 0; break; }
      }
    }
  }
  return {
    frame(pen, dt, { mouse }) {
      age += dt; drain -= dt; due += dt;
      for (let n = 0; due > 1 / 90 && n < 4; n++) {
        due -= 1 / 90;
        if (drain <= 0) for (const s of [0, 1]) put(Math.round(cols * (0.5 + 0.38 * Math.sin(age * 0.5 + s * 3.14))), 2, 1, 1 + Math.floor(age / 3 + s * 3) % COLOURS.length, 0.5);
        if (mouse?.down) put(Math.round((mouse.x + w / 2) / size), Math.round((mouse.y + tall / 2) / size), 4, 1 + Math.floor(age * 1.5) % COLOURS.length, 0.35);
        fall();
      }
      sfx.hold("sand", mouse?.down ? 0.5 : drain > 0 ? 0.35 : 0.12, mouse?.down ? 4200 : 3400, 0.6);
      if (count > cols * rows * 0.42) drain = 7;
      for (let i = 0, d = 0; i < grid.length; i++, d += 4) { const c = grid[i]; if (!c) { look.data[d + 3] = 0; continue; } const p = c === WALL ? [138, 135, 128] : paints[c - 1], t = c === WALL ? 0 : shade[i] - 23; look.data[d] = p[0] + t; look.data[d + 1] = p[1] + t; look.data[d + 2] = p[2] + t; look.data[d + 3] = 255; }
      look.draw(pen, w, tall, false); bits.draw(pen, dt);
    },
    poke(x, y) {
      sfx.thud(0.7);
      const cx = (x + w / 2) / size, cy = (y + tall / 2) / size, reach = rows * 0.09;
      for (let gy = Math.max(0, Math.floor(cy - reach)); gy < Math.min(rows, cy + reach); gy++) for (let gx = Math.max(0, Math.floor(cx - reach)); gx < Math.min(cols, cx + reach); gx++) { const at = gy * cols + gx, c = grid[at]; if (c && c !== WALL && Math.hypot(gx - cx, gy - cy) < reach) { grid[at] = 0; if (Math.random() < 0.2) bits.add(gx * size - w / 2, gy * size - tall / 2, COLOURS[c - 1], 1, tall * 0.9, size); } }
    },
  };
}

/** Fireworks: spheres, rings, hearts and willows. */
function fireworkToy(w, tall) {
  const pull = tall * 0.55, rockets = []; let stars = [], wait = 0.2;
  const launch = (x, y) => { const up = Math.max(tall * 0.1, tall / 2 - y), vy = Math.sqrt(2 * pull * up), from = x + between(-0.1, 0.1) * w; rockets.push({ x: from, y: tall / 2, vx: (x - from) / (vy / pull), vy: -vy, colour: any(COLOURS), tail: [] }); sfx.whistle(); };
  function burst(r) {
    sfx.boom(0.55); sfx.crackle();
    const kind = any(["sphere", "sphere", "ring", "heart", "willow"]), n = kind === "sphere" ? 90 : 70, push = tall * between(0.38, 0.6), second = any(COLOURS), tilt = between(0, 3);
    for (let i = 0; i < n && stars.length < 1100; i++) {
      const a = i / n * 6.2832; let vx, vy;
      if (kind === "ring") { const u = Math.cos(a), v = Math.sin(a) * 0.4; vx = u * Math.cos(tilt) - v * Math.sin(tilt); vy = u * Math.sin(tilt) + v * Math.cos(tilt); }
      else if (kind === "heart") { vx = Math.sin(a) ** 3; vy = -(13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a)) / 16; }
      else { const far = Math.sqrt(Math.random()), b = between(0, 6.2832); vx = Math.cos(b) * far; vy = Math.sin(b) * far; }
      stars.push({ x: r.x, y: r.y, px: r.x, py: r.y, vx: vx * push + r.vx * 0.2, vy: vy * push, life: 1, fade: kind === "willow" ? between(0.35, 0.5) : between(0.55, 0.9), colour: kind === "willow" ? "#eab021" : i % 3 ? r.colour : second, twinkle: Math.random() < 0.25 });
    }
    r.flash = 1;
  }
  const flashes = [];
  return {
    frame(pen, dt, { shape }) {
      if ((wait -= dt) < 0) { wait = between(0.5, 1.5) * (1.3 - 0.6 * shape); launch(between(-0.38, 0.38) * w, between(-0.38, -0.05) * tall); }
      for (let i = rockets.length - 1; i >= 0; i--) {
        const r = rockets[i]; r.vy += pull * dt; r.x += r.vx * dt; r.y += r.vy * dt; r.tail.push([r.x, r.y]); if (r.tail.length > 12) r.tail.shift();
        pen.strokeStyle = "#eab021"; pen.lineCap = "round"; r.tail.forEach((p, k) => { if (!k) return; pen.globalAlpha = k / 14; pen.lineWidth = tall * 0.008 * k / 12; pen.beginPath(); pen.moveTo(...r.tail[k - 1]); pen.lineTo(...p); pen.stroke(); });
        if (r.vy > -tall * 0.04) { burst(r); flashes.push(r); rockets.splice(i, 1); }
      }
      for (let i = flashes.length - 1; i >= 0; i--) { const f = flashes[i]; if ((f.flash -= dt * 3.5) <= 0) { flashes.splice(i, 1); continue; } pen.globalAlpha = f.flash * 0.3; pen.fillStyle = f.colour; disc(pen, f.x, f.y, tall * 0.35 * (1.2 - f.flash)); }
      stars = stars.filter((s) => (s.life -= dt * s.fade) > 0);
      const drag = Math.exp(-dt * 1.5); pen.lineWidth = Math.max(1.4, tall * 0.006); pen.lineCap = "round";
      for (const s of stars) { s.vx *= drag; s.vy = s.vy * drag + pull * 0.35 * dt; s.x += s.vx * dt; s.y += s.vy * dt; s.px += (s.x - s.px) * Math.min(1, dt * 9); s.py += (s.y - s.py) * Math.min(1, dt * 9); pen.globalAlpha = Math.min(1, s.life * 1.6) * (s.twinkle && Math.random() < 0.5 ? 0.3 : 1); pen.strokeStyle = s.colour; pen.beginPath(); pen.moveTo(s.px, s.py); pen.lineTo(s.x, s.y); pen.stroke(); }
      pen.globalAlpha = 1;
    },
    poke(x, y) { launch(x, y); },
  };
}

/** Balls on a stretchy sheet. */
function trampolineToy(w, tall) {
  const r0 = tall * 0.055, wide = Math.min(w * 0.86, tall * 2.4), n = Math.min(64, Math.max(20, Math.round(wide / (r0 * 0.65)))), gap = wide / (n - 1), rest = tall * 0.22, tight = 8000 * (n / 40) ** 2, pull = tall * 1.7, sheet = Array.from({ length: n }, () => ({ y: 0, v: 0 })), balls = [], bits = sparks();
  let drag = false;
  const add = (x, y) => { if (balls.length > 9) balls.shift(); const r = r0 * between(0.75, 1.3); balls.push({ x, y, vx: between(-0.2, 0.2) * tall, vy: 0, r, colour: any(COLOURS), on: false, turn: 0 }); };
  for (let i = 0; i < 4; i++) add((i - 1.5) * wide * 0.2, -tall * between(0.1, 0.45));
  return {
    frame(pen, dt, { mouse }) {
      if (!mouse?.down) drag = false;
      const steps = 9, h = dt / steps;
      for (let s = 0; s < steps; s++) {
        const push = new Float32Array(n);
        for (const b of balls) {
          let up = 0, side = 0, touch = false; const first = Math.max(0, Math.ceil((b.x - b.r + wide / 2) / gap)), last = Math.min(n - 1, Math.floor((b.x + b.r + wide / 2) / gap));
          for (let i = first; i <= last; i++) { const dx = i * gap - wide / 2 - b.x, deep = b.y + Math.sqrt(Math.max(0, b.r * b.r - dx * dx)) - (rest + sheet[i].y); if (deep > 0 && b.y < rest + sheet[i].y + b.r) { const f = deep * 1500; up += f; side -= f * dx / b.r * 0.35; push[i] += f * 4; touch = true; } }
          b.vy += (pull - up) * h; b.vx += side * h;
          if (b.on && !touch && b.vy < 0) { const least = tall * between(0.75, 1.35); if (-b.vy < least) b.vy = -least; bits.add(b.x, b.y + b.r, b.colour, 7, tall * 0.35); sfx.boing(Math.round(12 - b.r / r0 * 7), 0.35); }
          b.on = touch; b.vy = Math.max(-tall * 1.7, b.vy); b.x += b.vx * h; b.y += b.vy * h; b.turn += b.vx / b.r * h;
          const edge = wide / 2 - b.r; if (Math.abs(b.x) > edge) { b.x = Math.sign(b.x) * edge; b.vx = -Math.sign(b.x) * Math.abs(b.vx) * 0.9; }
          if (b.y > tall * 0.7) { b.y = -tall * 0.5; b.vy = 0; b.x *= 0.5; }
        }
        for (let i = 1; i < n - 1; i++) { const p = sheet[i]; p.v += (tight * (sheet[i - 1].y + sheet[i + 1].y - 2 * p.y) - 70 * p.y - 2.2 * p.v + push[i]) * h; if (drag) { const near = Math.exp(-(((i * gap - wide / 2 - mouse.x) / (wide * 0.07)) ** 2)); p.v += ((mouse.y - rest - p.y) * 900 - p.v * 25) * near * h; } }
        for (let i = 1; i < n - 1; i++) sheet[i].y = Math.max(-tall * 0.4, Math.min(tall * 0.27, sheet[i].y + sheet[i].v * h));
        for (let i = 0; i < balls.length; i++) for (let k = i + 1; k < balls.length; k++) { const a = balls[i], b = balls[k], dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy) || 1, into = a.r + b.r - far; if (into > 0) { const nx = dx / far, ny = dy / far, hit = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny; a.x -= nx * into / 2; a.y -= ny * into / 2; b.x += nx * into / 2; b.y += ny * into / 2; if (hit > 0) { sfx.tock(5, 0.25); a.vx -= nx * hit; a.vy -= ny * hit; b.vx += nx * hit; b.vy += ny * hit; } } }
      }
      pen.strokeStyle = "#858b92"; pen.lineWidth = 5; pen.lineCap = "round"; for (const side of [-1, 1]) { pen.beginPath(); pen.moveTo(side * wide / 2, rest); pen.lineTo(side * (wide / 2 + tall * 0.02), tall * 0.47); pen.stroke(); }
      const paint = pen.createLinearGradient(-wide / 2, 0, wide / 2, 0); COLOURS.forEach((c, i) => paint.addColorStop(i / (COLOURS.length - 1), c)); pen.strokeStyle = paint; pen.lineWidth = Math.max(3, tall * 0.014); pen.lineJoin = "round"; pen.beginPath(); sheet.forEach((p, i) => pen.lineTo(i * gap - wide / 2, rest + p.y)); pen.stroke();
      for (const b of balls) { const flat = Math.max(-0.16, Math.min(0.16, b.vy / tall * 0.1)); pen.save(); pen.translate(b.x, b.y); pen.scale(1 - Math.abs(flat) * 0.7, 1 + Math.abs(flat)); pen.rotate(b.turn); pen.fillStyle = b.colour; disc(pen, 0, 0, b.r); pen.strokeStyle = "#fff"; pen.globalAlpha = 0.5; pen.lineWidth = b.r * 0.16; pen.beginPath(); pen.arc(0, 0, b.r * 0.62, -0.6, 0.9); pen.stroke(); pen.restore(); }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { if (y > rest - tall * 0.1) drag = true; else add(Math.max(-wide * 0.45, Math.min(wide * 0.45, x)), y); },
  };
}

/** Three shelves of dominoes. The last one of a shelf sends a ball down to the next. */
function dominoToy(w, tall) {
  const high = tall * 0.17, gap = high * 0.44, thick = high * 0.13, wide = Math.min(w * 0.84, tall * 2.6), n = Math.floor(wide / gap), most = 1.24, bits = sparks(), shelf = (r) => -tall * 0.17 + r * tall * 0.29, rows = [0, 1, 2].map((r) => ({ dir: r % 2 ? -1 : 1, all: Array.from({ length: n }, (_, i) => ({ a: 0, v: 0, hot: 0, colour: COLOURS[Math.floor(i / n * COLOURS.length + r * 2) % COLOURS.length] })), sent: false }));
  let ball = null, quiet = 0, rising = -1, start = 0.8;
  const place = (row, i) => (i - (n - 1) / 2) * gap * rows[row].dir;
  return {
    frame(pen, dt) {
      let moving = !!ball; const h = dt / 5;
      if (start > 0 && (start -= dt) <= 0) rows[0].all[0].v = 4;
      if (rising >= 0) { rising += dt; let up = true; rows.forEach((row, r) => row.all.forEach((d, i) => { if (rising > (i / n + r) * 0.45) d.a *= Math.exp(-dt * 11); if (d.a > 0.004) up = false; })); if (up) { rising = -1; quiet = 0; start = 0.7; rows.forEach((row) => { row.sent = false; row.all.forEach((d) => { d.a = d.v = 0; }); }); } }
      else for (let s = 0; s < 5; s++) rows.forEach((row, r) => {
        for (let i = 0; i < n; i++) {
          const d = row.all[i]; if (!d.a && !d.v) continue;
          const end = i === n - 1 ? 1.5 : most; d.v += 85 * Math.sin(d.a - 0.09) * h; d.a += d.v * h;
          if (d.a <= 0) { d.a = 0; d.v = d.v < -0.4 ? -d.v * 0.3 : 0; } if (d.a >= end) { d.a = end; d.v = d.v > 1.5 ? -d.v * 0.12 : 0; }
          if (Math.abs(d.v) > 0.05) moving = true;
          const next = row.all[i + 1], over = high * Math.sin(d.a) - (gap - thick);
          if (next && over > 0) { const least = Math.min(most, Math.atan(over / (high * Math.cos(d.a)))); if (next.a < least) { if (next.a < 0.03) { next.hot = 1; sfx.tick(Math.floor((i + r * n) / n * 5) - 2, 0.4); bits.add((place(r, i) + gap * row.dir * 0.8), shelf(r) - high * 0.85, next.colour, 4, tall * 0.25, 1.8); } next.a = least; if (d.v > next.v) { const v = d.v; next.v = v * 0.99; d.v = v * 0.8; } } }
        }
        if (!row.sent && row.all[n - 1].a > 0.6) { row.sent = true; if (r < 2) ball = { row: r, x: place(r, n - 1) + row.dir * high * 0.6, y: shelf(r) - high * 0.35, vx: row.dir * tall * 0.12, vy: -tall * 0.25 }; else sfx.party(); if (r === 2) for (let k = 0; k < 5; k++) bits.add(place(r, n - 1), shelf(r) - high * between(0.2, 1), any(COLOURS), 18, tall * 0.9); }
      });
      if (ball) { ball.vy += tall * 3 * dt; ball.x += ball.vx * dt; ball.y += ball.vy * dt; const wall = w / 2 - high * 0.14; if (Math.abs(ball.x) > wall) { ball.x = Math.sign(ball.x) * wall; ball.vx *= -1; } if (ball.y > shelf(ball.row + 1) - high * 0.85) { const first = rows[ball.row + 1].all[0]; if (!first.a) first.v = 4.8; first.hot = 1; bits.add(ball.x, ball.y, "#eab021", 16, tall * 0.5); sfx.thud(0.5); ball = null; } }
      quiet = moving || start > 0 || rising >= 0 ? 0 : quiet + dt; if (quiet > 0.9) { quiet = 0; if (rows.some((row) => row.all.some((d) => d.a > 0.1))) rising = 0; else start = 0.2; }
      rows.forEach((row, r) => {
        pen.strokeStyle = "#858b92"; pen.globalAlpha = 0.6; pen.lineWidth = Math.max(2, tall * 0.008); pen.beginPath(); pen.moveTo(-wide / 2 - gap, shelf(r) + 2); pen.lineTo(wide / 2 + gap, shelf(r) + 2); pen.stroke(); pen.globalAlpha = 1;
        row.all.forEach((d, i) => { d.hot *= Math.exp(-dt * 4); pen.save(); pen.translate(place(r, i) + row.dir * thick / 2, shelf(r)); pen.rotate(d.a * row.dir); pen.fillStyle = d.colour; pen.beginPath(); pen.roundRect(row.dir > 0 ? -thick : 0, -high, thick, high, thick * 0.3); pen.fill(); if (d.hot > 0.02) { pen.fillStyle = "#fff"; pen.globalAlpha = d.hot * 0.7; pen.fill(); } pen.restore(); });
      });
      if (ball) { pen.fillStyle = "#eab021"; disc(pen, ball.x, ball.y, high * 0.14); }
      bits.draw(pen, dt);
    },
    poke(x, y) {
      if (rising >= 0) return;
      let best = null, near = high; rows.forEach((row, r) => row.all.forEach((d, i) => { const far = Math.hypot(place(r, i) - x, shelf(r) - high / 2 - y); if (d.a < 0.05 && far < near) { near = far; best = d; } }));
      if (best) { best.v = 6; start = 0; }
    },
  };
}

/** An octopus that catches fish. It swims after the mouse. */
function octopusToy(w, tall) {
  const size = tall * 0.085, joints = 13, seg = tall * 0.029, bits = sparks(), me = { x: 0, y: 0, vx: 0, vy: 0, squash: 0, blink: 2 }, arms = Array.from({ length: 8 }, (_, i) => ({ a: 0.25 + i / 7 * 2.64, food: null, points: Array.from({ length: joints }, (_, k) => ({ x: (i - 3.5) * size * 0.2, y: k * seg, ox: 0, oy: 0 })) }));
  arms.forEach((arm) => arm.points.forEach((p) => { p.ox = p.x; p.oy = p.y; }));
  const fish = Array.from({ length: 9 }, () => ({ x: between(-0.5, 0.5) * w, y: between(-0.4, 0.4) * tall, a: between(0, 6), colour: any(COLOURS), size: between(0.8, 1.3) })); let age = 0, eaten = 0;
  return {
    frame(pen, dt, { mouse }) {
      age += dt; me.squash *= Math.exp(-dt * 4);
      const goal = mouse ?? { x: Math.sin(age * 0.35) * w * 0.3, y: Math.sin(age * 0.6) * tall * 0.2 }, dx = goal.x - me.x, dy = goal.y - tall * 0.08 - me.y, far = Math.hypot(dx, dy) || 1, hurry = Math.min(1, far / (tall * 0.3)), beat = 0.55 + 0.45 * Math.sin(age * 4);
      me.vx += dx / far * tall * 1.1 * hurry * beat * dt; me.vy += dy / far * tall * 1.1 * hurry * beat * dt; me.vx *= Math.exp(-dt * 1.7); me.vy *= Math.exp(-dt * 1.7); me.x += me.vx * dt; me.y += me.vy * dt;
      if (Math.abs(me.x) > w * 0.46) { me.x = Math.sign(me.x) * w * 0.46; me.vx *= -0.5; } if (me.y < -tall * 0.34 || me.y > tall * 0.3) { me.y = Math.max(-tall * 0.34, Math.min(tall * 0.3, me.y)); me.vy *= -0.5; }
      for (const f of fish) {
        const ax = f.x - me.x, ay = f.y - me.y, close = Math.hypot(ax, ay); let turn = Math.sin(age * 1.3 + f.size * 40) * 1.6; if (close < tall * 0.24) turn += 5 * Math.sin(Math.atan2(ay, ax) - f.a);
        f.a += turn * dt; const quick = tall * (close < tall * 0.24 ? 0.3 : 0.13); f.x += Math.cos(f.a) * quick * dt; f.y += Math.sin(f.a) * quick * dt; if (f.x > w / 2 + 12) f.x = -w / 2 - 10; if (f.x < -w / 2 - 12) f.x = w / 2 + 10; if (Math.abs(f.y) > tall * 0.45) { f.y = Math.sign(f.y) * tall * 0.45; f.a = -f.a; }
        const wag = Math.sin(age * 14 + f.size * 50) * 0.5, s = tall * 0.019 * f.size; pen.save(); pen.translate(f.x, f.y); pen.rotate(f.a); pen.fillStyle = f.colour; pen.beginPath(); pen.ellipse(0, 0, s * 1.5, s * 0.8, 0, 0, 6.2832); pen.fill(); pen.beginPath(); pen.moveTo(-s, 0); pen.lineTo(-s * 2.3, -s * 0.8 + wag * s); pen.lineTo(-s * 2.3, s * 0.8 + wag * s); pen.fill(); pen.restore();
      }
      const reach = joints * seg * 1.12; fish.forEach((f) => { f.free = true; });
      arms.forEach((arm, n) => {
        const root = { x: me.x + Math.cos(arm.a) * size * 0.75, y: me.y + size * 0.35 + Math.sin(arm.a) * size * 0.3 }, tip = arm.points[joints - 1];
        let food = null, least = reach; for (const f of fish) { const d = Math.hypot(f.x - root.x, f.y - root.y); if (f.free && d < least) { least = d; food = f; } } if (food) food.free = false;
        arm.points.forEach((p, k) => { const vx = (p.x - p.ox) * 0.95, vy = (p.y - p.oy) * 0.95; p.ox = p.x; p.oy = p.y; const sway = Math.sin(age * 2.4 - k * 0.45 + n * 1.3) * tall * 0.9 * k / joints; p.x += vx + (Math.cos(arm.a) * tall * 0.5 + sway) * dt * dt; p.y += vy + tall * 0.55 * dt * dt; });
        if (food) { const ax = food.x - tip.x, ay = food.y - tip.y, d = Math.hypot(ax, ay) || 1; tip.x += ax / d * Math.min(d, tall * 0.75 * dt); tip.y += ay / d * Math.min(d, tall * 0.75 * dt); if (d < tall * 0.028) { bits.add(food.x, food.y, food.colour, 14, tall * 0.4); food.x = (Math.random() < 0.5 ? -1 : 1) * (w / 2 + 10); food.y = between(-0.4, 0.4) * tall; me.squash = 0.6; eaten++; sfx.bloop(Math.floor(between(3, 9))); } }
        for (let k = 0; k < 7; k++) { arm.points[0].x = root.x; arm.points[0].y = root.y; for (let i = 0; i < joints - 1; i++) { const a = arm.points[i], b = arm.points[i + 1], ax = b.x - a.x, ay = b.y - a.y, d = Math.hypot(ax, ay) || 1, off = (d - seg) / d / 2; a.x += ax * off; a.y += ay * off; b.x -= ax * off; b.y -= ay * off; } } arm.points[0].x = root.x; arm.points[0].y = root.y;
        pen.strokeStyle = n % 2 ? "#c95f8d" : "#f09aa6"; pen.lineCap = "round"; for (let i = 0; i < joints - 1; i++) { pen.lineWidth = size * 0.36 * (1 - i / joints * 0.8); pen.beginPath(); pen.moveTo(arm.points[i].x, arm.points[i].y); pen.lineTo(arm.points[i + 1].x, arm.points[i + 1].y); pen.stroke(); }
        pen.fillStyle = "#f3b3cd"; for (let i = 2; i < joints; i += 2) disc(pen, arm.points[i].x, arm.points[i].y, size * 0.075 * (1.3 - i / joints));
      });
      if ((me.blink -= dt) < -0.13) me.blink = between(1.5, 4.5);
      const grow = 1 + Math.min(0.35, eaten * 0.006), tilt = Math.max(-0.35, Math.min(0.35, me.vx / tall * 0.5)); pen.save(); pen.translate(me.x, me.y); pen.rotate(tilt); pen.scale(grow * (1 + me.squash * 0.2), grow * (1 + 0.05 * Math.sin(age * 4) - me.squash * 0.2));
      pen.fillStyle = "#f09aa6"; pen.beginPath(); pen.ellipse(0, -size * 0.35, size * 1.02, size * 1.2, 0, 0, 6.2832); pen.fill(); pen.beginPath(); pen.ellipse(0, size * 0.35, size * 0.9, size * 0.5, 0, 0, 6.2832); pen.fill(); pen.fillStyle = "#fff"; pen.globalAlpha = 0.3; pen.beginPath(); pen.ellipse(-size * 0.4, -size, size * 0.24, size * 0.13, -0.6, 0, 6.2832); pen.fill(); pen.globalAlpha = 1;
      const look = Math.atan2(goal.y - me.y, goal.x - me.x); for (const side of [-1, 1]) { pen.fillStyle = "#fff"; pen.beginPath(); pen.ellipse(side * size * 0.4, 0, size * 0.27, me.blink < 0 ? size * 0.03 : size * 0.31, 0, 0, 6.2832); pen.fill(); if (me.blink >= 0) { pen.fillStyle = "#1c1f24"; disc(pen, side * size * 0.4 + Math.cos(look) * size * 0.1, Math.sin(look) * size * 0.12, size * 0.14); } }
      pen.strokeStyle = "#7c2f52"; pen.lineWidth = size * 0.07; pen.beginPath(); pen.arc(0, size * 0.33, size * (0.14 + me.squash * 0.12), 0.25, 2.9); pen.stroke(); pen.restore(); bits.draw(pen, dt);
    },
    poke(x, y) { sfx.splash(0.6); const dx = me.x - x, dy = me.y - y, far = Math.hypot(dx, dy) || 1; me.vx += dx / far * tall * 1.3; me.vy += dy / far * tall * 1.3; me.squash = -0.9; for (let i = 0; i < 3; i++) bits.add(me.x, me.y + size, "#5b5470", 18, tall * 0.35, tall * 0.014); },
  };
}

/** Birds that fly as one flock without a leader. */
function flockToy(w, tall) {
  const n = 130, near = tall * 0.13, birds = Array.from({ length: n }, (_, i) => ({ x: between(-0.5, 0.5) * w, y: between(-0.5, 0.5) * tall, vx: between(-1, 1) * tall * 0.4, vy: between(-1, 1) * tall * 0.4, colour: COLOURS[i % COLOURS.length], scare: 0 }));
  let age = 0;
  return {
    frame(pen, dt, { mouse }) {
      age += dt; const gx = Math.sin(age * 0.41) * w * 0.3, gy = Math.sin(age * 0.67) * tall * 0.24;
      for (const b of birds) {
        let cx = 0, cy = 0, vx = 0, vy = 0, ax = 0, ay = 0, many = 0;
        for (const o of birds) { if (o === b) continue; const dx = o.x - b.x, dy = o.y - b.y, d2 = dx * dx + dy * dy; if (d2 > near * near) continue; many++; cx += dx; cy += dy; vx += o.vx; vy += o.vy; if (d2 < near * near * 0.16) { const f = 1 / (d2 + 4); ax -= dx * f * tall * 5; ay -= dy * f * tall * 5; } }
        if (many) { ax += cx / many * 2.4 + (vx / many - b.vx) * 3.2; ay += cy / many * 2.4 + (vy / many - b.vy) * 3.2; }
        ax += (gx - b.x) * 0.9; ay += (gy - b.y) * 1.4; const ox = Math.abs(b.x) - w / 2 + tall * 0.16, oy = Math.abs(b.y) - tall / 2 + tall * 0.14; if (ox > 0) ax -= Math.sign(b.x) * ox * 26; if (oy > 0) ay -= Math.sign(b.y) * oy * 26;      // they turn before the edge
        if (mouse) { const dx = b.x - mouse.x, dy = b.y - mouse.y, far = Math.hypot(dx, dy) || 1; if (mouse.down) { ax -= dx / far * tall * 3.5; ay -= dy / far * tall * 3.5; } else if (far < tall * 0.24) { ax += dx / far * tall * 7; ay += dy / far * tall * 7; b.scare = 1; } }
        b.scare *= Math.exp(-dt * 2); b.vx += ax * dt; b.vy += ay * dt; const speed = Math.hypot(b.vx, b.vy) || 1, want = Math.max(tall * 0.33, Math.min(tall * (0.62 + b.scare * 0.5), speed)); b.vx *= want / speed; b.vy *= want / speed;
      }
      const s = tall * 0.021; let scared = 0; for (const b of birds) scared += b.scare / n; sfx.hold("wings", 0.06 + scared * 0.6, 900 + 300 * Math.sin(age * 17), 1.2);
      for (const b of birds) { b.x += b.vx * dt; b.y += b.vy * dt; const speed = Math.hypot(b.vx, b.vy), c = b.vx / speed, q = b.vy / speed, flap = 0.62 + 0.38 * Math.sin(age * 17 + b.x * 0.05); pen.fillStyle = b.colour; pen.beginPath(); pen.moveTo(b.x + c * s * 1.5, b.y + q * s * 1.5); pen.lineTo(b.x - c * s - q * s * flap, b.y - q * s + c * s * flap); pen.lineTo(b.x - c * s * 0.45, b.y - q * s * 0.45); pen.lineTo(b.x - c * s + q * s * flap, b.y - q * s - c * s * flap); pen.fill(); }
    },
    poke(x, y) { sfx.whoosh(0.5); for (const b of birds) { const dx = b.x - x, dy = b.y - y, far = Math.hypot(dx, dy) || 1; if (far < tall * 0.45) { b.vx = dx / far * tall * 1.3; b.vy = dy / far * tall * 1.3; b.scare = 1.6; } } },
  };
}

/** Thirty double pendulums that start almost the same, until they do not. */
function chaosToy(w, tall) {
  const n = 30, long = tall * 0.215, top = -tall * 0.06, pull = 22; let all, age, held = false;
  const begin = (a, b) => { age = 0; all = Array.from({ length: n }, (_, i) => ({ s: [a + i * 1e-8, b + i * 1e-8, 0, 0], tail: [], colour: ink(12 + i / n * 300, 62, 72) })); };
  const slope = ([a, b, va, vb]) => { const d = a - b, low = 3 - Math.cos(2 * d); return [va, vb, (-3 * pull * Math.sin(a) - pull * Math.sin(a - 2 * b) - 2 * Math.sin(d) * (vb * vb + va * va * Math.cos(d))) / low, (2 * Math.sin(d) * (2 * va * va + 2 * pull * Math.cos(a) + vb * vb * Math.cos(d))) / low]; };
  const go = (s, h) => { const add = (k, f) => s.map((v, i) => v + k[i] * f), k1 = slope(s), k2 = slope(add(k1, h / 2)), k3 = slope(add(k2, h / 2)), k4 = slope(add(k3, h)); return s.map((v, i) => v + h / 6 * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i])); };
  begin(2.2, 2.7);
  return {
    frame(pen, dt, { mouse }) {
      if (held && mouse?.down) { const a = Math.atan2(mouse.x, mouse.y - top); begin(a, a + 0.15); } else { held = false; age += dt; all.forEach((p, i) => { const was = Math.sin(p.s[0]); for (let k = 0; k < 4; k++) p.s = go(p.s, dt / 4); if (i % 6 === 0 && Math.cos(p.s[0]) > 0 && was * Math.sin(p.s[0]) < 0) sfx.chime(i / 3, 0.2); }); if (age > 45) begin(between(1.7, 3), between(1.5, 3.1)); }
      pen.lineCap = "round"; pen.lineJoin = "round";
      for (const p of all) {
        const [a, b] = p.s, mx = Math.sin(a) * long, my = top + Math.cos(a) * long, x = mx + Math.sin(b) * long, y = my + Math.cos(b) * long; p.tail.push([x, y]); if (p.tail.length > 22) p.tail.shift();
        pen.strokeStyle = p.colour; pen.lineWidth = Math.max(1.4, tall * 0.005); for (const [from, alpha] of [[0, 0.25], [11, 0.55]]) { pen.globalAlpha = alpha; pen.beginPath(); p.tail.slice(from).forEach((q) => pen.lineTo(...q)); pen.stroke(); }
        pen.globalAlpha = 0.4; pen.beginPath(); pen.moveTo(0, top); pen.lineTo(mx, my); pen.lineTo(x, y); pen.stroke(); pen.globalAlpha = 1; pen.fillStyle = p.colour; disc(pen, mx, my, tall * 0.009); disc(pen, x, y, tall * 0.015);
      }
      pen.fillStyle = "#858b92"; disc(pen, 0, top, tall * 0.013);
    },
    poke() { held = true; sfx.bloop(2); },
  };
}

/** Two galaxies that dance around each other and steal each other's stars. */
function galaxyToy(w, tall) {
  const n = 1500, mass = 0.015 * tall ** 3, soft = (tall * 0.035) ** 2, wide = Math.min(w * 0.24, tall * 0.42), stars = []; let age = 0, hole = 0, rings = [];
  const core = (i) => { const s = i ? -1 : 1, t = age * 0.42; return { x: s * Math.cos(t) * wide, y: s * Math.sin(t) * tall * 0.17, vx: -s * Math.sin(t) * wide * 0.42, vy: s * Math.cos(t) * tall * 0.17 * 0.42 }; };
  const born = (star, i) => { const c = core(i), r = tall * (0.03 + 0.2 * Math.random() ** 0.8), a = between(0, 6.2832), v = Math.sqrt(mass * r * r / (r * r + soft) ** 1.5) * (i ? 1 : -1); return Object.assign(star, { x: c.x + Math.cos(a) * r, y: c.y + Math.sin(a) * r, vx: c.vx - Math.sin(a) * v, vy: c.vy + Math.cos(a) * v, i, age: 0 }); };
  for (let k = 0; k < n; k++) stars.push(born({}, k % 2));
  const warm = ["#eab021", "#d8412f", "#ea9a7c"], cold = ["#4668d6", "#7dbcf5", "#a05cb8"];
  return {
    frame(pen, dt, { mouse }) {
      sfx.hold("deep", 0.05 + hole * 0.7, 90 + hole * 60); hole += ((mouse?.down ? 1 : 0) - hole) * Math.min(1, dt * 5); const steps = 2, h = dt / steps, pulls = [];
      for (let s = 0; s < steps; s++) {
        age += h; pulls[0] = { ...core(0), m: mass }; pulls[1] = { ...core(1), m: mass }; if (mouse && hole > 0.03) pulls[2] = { x: mouse.x, y: mouse.y, m: mass * 2 * hole };
        for (const p of stars) { for (const c of pulls) { const dx = c.x - p.x, dy = c.y - p.y, d2 = dx * dx + dy * dy + soft, f = c.m / (d2 * Math.sqrt(d2)) * h; p.vx += dx * f; p.vy += dy * f; } p.x += p.vx * h; p.y += p.vy * h; }
      }
      const step = Math.max(1.3, tall * 0.0042); stars.forEach((p, k) => { p.age += dt; if (Math.abs(p.x) > w * 0.7 || Math.abs(p.y) > tall * 0.8) born(p, k % 2); pen.globalAlpha = Math.min(1, p.age) * (k % 5 ? 0.6 : 1); pen.fillStyle = (p.i ? cold : warm)[k % 3]; const s = k % 9 ? step : step * 1.7; pen.fillRect(p.x, p.y, s, s); });
      for (const [i, colour] of [[0, "#ffd166"], [1, "#a9d4ff"]]) { const c = pulls[i]; for (const [r, alpha] of [[0.06, 0.12], [0.035, 0.25], [0.015, 1]]) { pen.globalAlpha = alpha; pen.fillStyle = colour; disc(pen, c.x, c.y, tall * r); } }
      if (mouse && hole > 0.03) { pen.globalAlpha = hole; pen.fillStyle = "#000"; disc(pen, mouse.x, mouse.y, tall * 0.03); pen.strokeStyle = "#eab021"; pen.lineWidth = tall * 0.006; pen.beginPath(); pen.arc(mouse.x, mouse.y, tall * 0.034, 0, 6.2832); pen.stroke(); }
      rings = rings.filter((r) => (r.life -= dt * 1.4) > 0); for (const r of rings) { pen.globalAlpha = r.life * 0.6; pen.strokeStyle = "#a05cb8"; pen.lineWidth = tall * 0.008 * r.life; pen.beginPath(); pen.arc(r.x, r.y, tall * 0.5 * (1 - r.life), 0, 6.2832); pen.stroke(); } pen.globalAlpha = 1;
    },
    poke(x, y) { sfx.boom(0.8); rings.push({ x, y, life: 1 }); for (const p of stars) { const dx = p.x - x, dy = p.y - y, far = Math.hypot(dx, dy) + 4, kick = Math.max(0, 1 - far / (tall * 0.3)) * tall * 0.6; p.vx += dx / far * kick; p.vy += dy / far * kick; } },
  };
}

export const MORE = {
  sand: { name: "Sand", hint: "Hold to pour. Click to blast a hole.", make: sandToy },
  fireworks: { name: "Fireworks", hint: "Click where a rocket should burst.", make: fireworkToy },
  trampoline: { name: "Trampoline", hint: "Click in the air for a ball. Pull the sheet down and let go.", make: trampolineToy },
  dominoes: { name: "Dominoes", hint: "Click one to push it over.", make: dominoToy },
  octopus: { name: "Octopus", hint: "It swims after your mouse and eats fish. Click to scare it.", make: octopusToy },
  flock: { name: "Flock", hint: "The birds avoid your mouse. Hold to call them.", make: narrow(flockToy, 1.1) },
  chaos: { name: "Chaos", hint: "Thirty pendulums, almost the same start. Drag them and let go.", make: inked(narrow(chaosToy, 1.02)) },
  galaxy: { name: "Galaxies", hint: "Hold for a black hole. Click for a shock wave.", make: galaxyToy },
};
