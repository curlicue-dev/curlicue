// Toys that were made again after the user tried them, and two new ones. How a toy works is told at the top of toys.js.
import { any, between, cells, COLOURS, disc, rgb, sparks, scores } from "./toybox.js";
import { sfx } from "./sound.js";

/** A lava lamp with sharp edges. Blobs melt together, split, and can be dragged. */
function lavaToy(w, tall) {
  const size = tall / 46, cols = Math.ceil(w / size) + 5, rows = 51, field = new Float32Array(cols * rows), x0 = -w / 2 - 2 * size, y0 = -tall / 2 - 2 * size; let age = between(0, 100), held = null;
  const born = (x, y, r) => ({ x, y, vx: 0, vy: 0, r, heat: Math.random(), age: 0 }), blobs = Array.from({ length: Math.round(8 + Math.min(6, w / tall * 2.5)) }, () => born(between(-0.42, 0.42) * w, between(-0.3, 0.45) * tall, tall * between(0.06, 0.12)));
  const split = (b, n, push) => { blobs.splice(blobs.indexOf(b), 1); for (let i = 0; i < n; i++) { const a = i / n * 6.2832 + age, s = born(b.x + Math.cos(a) * b.r * 0.6, b.y + Math.sin(a) * b.r * 0.6, b.r / Math.sqrt(n)); s.vx = b.vx + Math.cos(a) * push; s.vy = b.vy + Math.sin(a) * push; s.heat = b.heat; blobs.push(s); } };
  /** The outline where the field is above a level: closed lines with round bends, so it is sharp at any size. The edge of the field is always 0. */
  function shape(level) {
    const paths = [], after = new Map(), spot = (key) => { const i = key >> 1, k = key & 1 ? i + cols : i + 1, t = (level - field[i]) / (field[k] - field[i]), x = i % cols, y = (i / cols) | 0; return key & 1 ? [x0 + x * size, y0 + (y + t) * size] : [x0 + (x + t) * size, y0 + y * size]; };
    for (let y = 0; y < rows - 1; y++) for (let x = 0; x < cols - 1; x++) {
      const i = y * cols + x, a = field[i] > level, b = field[i + 1] > level, c = field[i + cols + 1] > level, d = field[i + cols] > level; if (a === b && b === c && c === d) continue;
      const top = i * 2, right = (i + 1) * 2 + 1, low = (i + cols) * 2, left = i * 2 + 1, out = [], into = [];          // walking around the cell: where the shape is left and where it is entered
      if (a !== b) (a ? out : into).push(top); if (b !== c) (b ? out : into).push(right); if (c !== d) (c ? out : into).push(low); if (d !== a) (d ? out : into).push(left);
      if (out.length === 1) after.set(out[0], into[0]); else { after.set(top, a ? left : right); after.set(low, a ? right : left); if (!a) { after.delete(top); after.delete(low); after.set(right, top); after.set(left, low); } }
    }
    while (after.size) {
      const first = after.keys().next().value, line = []; let key = first; while (after.has(key)) { const next = after.get(key); after.delete(key); line.push(spot(key)); key = next; }
      if (line.length < 3) continue; const n = line.length, mid = (k) => [(line[k % n][0] + line[(k + 1) % n][0]) / 2, (line[k % n][1] + line[(k + 1) % n][1]) / 2]; const path = new Path2D(); path.moveTo(...mid(0)); for (let k = 1; k <= n; k++) path.quadraticCurveTo(...line[k % n], ...mid(k)); path.closePath(); paths.push(path);
    }
    return paths;
  }
  return {
    slow: true,                                                  // 30 pictures a second are enough for lava
    frame(pen, dt, { mouse }) {
      age += dt; if (!mouse?.down) held = null;
      for (const b of blobs) {
        b.age += dt; b.heat += ((b.y > tall * 0.34 ? 1.2 : b.y < -tall * 0.32 ? -0.2 : 0.5) - b.heat) * dt * (Math.abs(b.y) > tall * 0.31 ? 0.7 : 0.06);
        b.vy += (0.5 - b.heat) * tall * 0.75 * dt; b.vx += (between(-1, 1) * tall * 0.3 - b.x / w * tall * 0.08) * dt;
        if (b === held) { b.vx += ((mouse.x - b.x) * 60 - b.vx * 11) * dt; b.vy += ((mouse.y - b.y) * 60 - b.vy * 11) * dt; }
        else if (mouse) { const dx = b.x - mouse.x, dy = b.y - mouse.y, far = Math.hypot(dx, dy) || 1, f = Math.max(0, 1 - far / (tall * 0.22)) * tall * 1.6 * dt; b.vx += dx / far * f; b.vy += dy / far * f; }
        const slow = Math.exp(-dt * 1.3); b.vx *= slow; b.vy *= slow; b.x += b.vx * dt; b.y += b.vy * dt;
        const ex = w / 2 - b.r * 0.8, ey = tall / 2 - b.r * 0.5; if (Math.abs(b.x) > ex) { b.x = Math.sign(b.x) * ex; b.vx *= -0.5; } if (Math.abs(b.y) > ey) { b.y = Math.sign(b.y) * ey; b.vy *= -0.3; }
      }
      for (let i = 0; i < blobs.length; i++) for (let k = i + 1; k < blobs.length; k++) { const a = blobs[i], b = blobs[k]; if (blobs.length < 8 || a.age < 3 || b.age < 3 || Math.hypot(a.x - b.x, a.y - b.y) > Math.max(a.r, b.r) * 0.5) continue; const ma = a.r * a.r, mb = b.r * b.r; a.x = (a.x * ma + b.x * mb) / (ma + mb); a.y = (a.y * ma + b.y * mb) / (ma + mb); a.r = Math.sqrt(ma + mb); a.age = 1; if (held === b) held = a; blobs.splice(k, 1); sfx.bloop(-3, 0.35); break; }
      const big = blobs.find((b) => b.r > tall * 0.17 && b.age > 3 && b !== held); if (big) { split(big, 3, tall * 0.25); sfx.bloop(1, 0.35); }
      field.fill(0); for (const b of blobs) { const reach = b.r * 3.3, m = b.r * b.r, l = Math.max(1, Math.floor((b.x - reach - x0) / size)), r = Math.min(cols - 2, Math.ceil((b.x + reach - x0) / size)), t = Math.max(1, Math.floor((b.y - reach - y0) / size)), u = Math.min(rows - 2, Math.ceil((b.y + reach - y0) / size)); for (let y = t; y <= u; y++) for (let x = l; x <= r; x++) { const dx = x0 + x * size - b.x, dy = y0 + y * size - b.y, q = 1 - (dx * dx + dy * dy) / (reach * reach); if (q > 0) field[y * cols + x] += m / (dx * dx + dy * dy + m * 0.08) * q * q * 1.25; } }
      const hue = (age * 5) % 360, warm = pen.createLinearGradient(0, tall / 2, 0, -tall / 2); warm.addColorStop(0, `hsl(${hue + 38} 92% 58%)`); warm.addColorStop(0.5, `hsl(${hue + 8} 86% 58%)`); warm.addColorStop(1, `hsl(${hue - 32} 78% 58%)`);
      const back = pen.createRadialGradient(0, tall * 0.6, tall * 0.1, 0, tall * 0.6, tall * 1.25); back.addColorStop(0, `hsl(${hue + 25} 80% 45% / .38)`); back.addColorStop(1, `hsl(${hue - 20} 70% 30% / .08)`); pen.fillStyle = back; pen.fillRect(-w / 2, -tall / 2, w, tall);
      for (const [level, alpha] of [[1, 1], ...[1.14, 1.34, 1.62, 2.05, 2.65, 3.5, 4.8, 7].map((l, i) => [l, 0.045 + i * 0.006])]) { pen.fillStyle = alpha === 1 ? warm : "#fff"; pen.globalAlpha = alpha; for (const path of shape(level)) pen.fill(path); } pen.globalAlpha = 1;      // one by one: a path as wide as the screen is costly
    },
    poke(x, y) { held = null; let best = null, near = 1.15; for (const b of blobs) { const far = Math.hypot(b.x - x, b.y - y) / b.r; if (far < near) { near = far; best = b; } } if (!best) { for (const b of blobs) { const dx = b.x - x, dy = b.y - y, far = Math.hypot(dx, dy) || 1, kick = Math.max(0, 1 - far / (tall * 0.5)) * tall * 1.4; b.vx += dx / far * kick; b.vy += dy / far * kick; } sfx.bloop(-5, 0.4); } else if (best.r > tall * 0.075) { split(best, 4, tall * 0.7); sfx.bloop(5, 0.5); held = blobs.at(-1); } else { held = best; sfx.bloop(8, 0.35); } },
  };
}

/** A sand garden where every stroke is made six times, so that anything you draw becomes a pattern. */
function zenToy(w, tall) {
  const sharp = 1.5, make = () => { const c = document.createElement("canvas"); c.width = w * sharp; c.height = tall * sharp; const p = c.getContext("2d"); p.setTransform(sharp, 0, 0, sharp, w / 2 * sharp, tall / 2 * sharp); p.lineCap = "round"; return p; }, blank = make(), sand = make(), many = 6, tines = 5, step = tall * 0.0145, ground = "#dcc8a0", dark = "#a58a5b", light = "#f5e7c6", bits = sparks(), rings = [], big = tall * 0.47;
  blank.fillStyle = ground; blank.fillRect(-w / 2, -tall / 2, w, tall); blank.fillStyle = "#bfa677"; for (let i = 0; i < w * tall / 180; i++) blank.fillRect(between(-0.5, 0.5) * w, between(-0.5, 0.5) * tall, 1, 1);
  let hand = null, press = null, smooth = -1, idle = 99, t = 0, pause = 0, plan, last = null, speed = 0;
  const lay = (clip) => { sand.save(); if (clip) { sand.beginPath(); sand.arc(0, 0, clip, 0, 6.2832); sand.clip(); } sand.drawImage(blank.canvas, -w / 2, -tall / 2, w, tall); sand.restore(); };
  const newPlan = () => { const waves = any([1, 1.5, 2, 2.5, 3, 4]), low = between(0.12, 0.3), way = any([-1, 1]), turn = any([0.5, 1, 1.5]); t = 0; last = null; plan = (s) => { const r = big * (low + (0.93 - low) * (0.5 - 0.5 * Math.cos(s * waves))), a = way * s * turn / 3; return { x: Math.cos(a) * r, y: Math.sin(a) * r }; }; };
  function rake(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); if (far < 1.2) return false; const nx = -dy / far, ny = dx / far, ex = dx / far * 0.7, ey = dy / far * 0.7;
    for (let m = 0; m < many; m++) {
      const c = Math.cos(m / many * 6.2832), s = Math.sin(m / many * 6.2832), go = (kind, o) => { const x1 = a.x + nx * o - ex, y1 = a.y + ny * o - ey, x2 = b.x + nx * o + ex, y2 = b.y + ny * o + ey; sand.moveTo(x1 * c - y1 * s, x1 * s + y1 * c); sand.lineTo(x2 * c - y2 * s, x2 * s + y2 * c); };
      sand.lineCap = "butt"; sand.strokeStyle = ground; sand.lineWidth = tines * step * 1.08; sand.beginPath(); go("", 0); sand.stroke(); sand.lineCap = "round";
      for (const [off, colour] of [[0, dark], [step * 0.45, light]]) { sand.strokeStyle = colour; sand.lineWidth = step * 0.45; sand.beginPath(); for (let k = 0; k < tines; k++) go("", (k - (tines - 1) / 2) * step + off - step * 0.2); sand.stroke(); }
    }
    return true;
  }
  lay(); newPlan();
  return {
    frame(pen, dt, { mouse }) {
      speed *= Math.exp(-dt * 9); idle += dt;
      if (press && mouse?.down && Math.hypot(mouse.x - press.x, mouse.y - press.y) > tall * 0.012) press = null;      // it moves, so this is a stroke and no click
      if (press && !mouse?.down) { sfx.thud(0.3); rings.push({ ...press, k: 0, wait: 0, many: Math.hypot(press.x, press.y) < step * 5 ? 1 : many }); press = null; }
      if (smooth >= 0) { smooth += dt * 0.95; lay(smooth * smooth * Math.hypot(w, tall) * 0.52); if (smooth >= 1) { smooth = -1; lay(); newPlan(); } }
      if (mouse?.down && !press) {                               // the rake has some weight: it follows the hand in a smooth curve
        if (!hand) hand = { x: mouse.x, y: mouse.y }; const before = { ...hand }, pull = Math.min(1, dt * 13), far = Math.hypot(mouse.x - hand.x, mouse.y - hand.y); hand.x += (mouse.x - hand.x) * pull; hand.y += (mouse.y - hand.y) * pull; idle = 0;
        if (rake(before, hand)) { speed = Math.max(speed, Math.min(1, far / tall * 5)); if (Math.random() < 0.5) bits.add(hand.x, hand.y, "#e9d9b3", 2, tall * 0.18, tall * 0.004); } else hand = before;
      } else { hand = null; if (idle > 14 && smooth < 0) { if (idle < 90) { idle = 99; smooth = 0; sfx.whoosh(0.2); } else if (pause > 0) { if ((pause -= dt) <= 0) smooth = 0; } else { for (let k = 0; k < 2; k++) { t += dt * 0.75; const at = plan(t); if (!last || rake(last, at)) last = at; } speed = 0.35; if (t > 19) pause = 3; } } }
      sfx.hold("rake", speed * 0.55, 1500 + speed * 1300, 0.9);
      for (let i = rings.length - 1; i >= 0; i--) { const g = rings[i]; g.wait -= dt; if (g.wait > 0) continue; g.wait = 0.06; g.k++; for (let m = 0; m < g.many; m++) { const a = m / g.many * 6.2832, c = Math.cos(a), s = Math.sin(a), x = g.x * c - g.y * s, y = g.x * s + g.y * c; if (g.k === 1) { sand.fillStyle = ground; disc(sand, x, y, step * 7.6); } for (const [off, colour] of [[0, dark], [step * 0.45, light]]) { sand.strokeStyle = colour; sand.lineWidth = step * 0.45; sand.beginPath(); sand.arc(x, y, g.k * step + off, 0, 6.2832); sand.stroke(); } } sfx.chime(g.k + 2, 0.16); if (g.k >= 7) rings.splice(i, 1); }
      pen.drawImage(sand.canvas, -w / 2, -tall / 2, w, tall);
      const r = tall * 0.042; pen.fillStyle = "#0003"; pen.beginPath(); pen.ellipse(r * 0.2, r * 0.3, r * 1.2, r, 0, 0, 6.2832); pen.fill(); pen.fillStyle = "#6d6a64"; pen.beginPath(); pen.ellipse(0, 0, r * 1.15, r * 0.95, 0.2, 0, 6.2832); pen.fill(); pen.fillStyle = "#95928b"; pen.beginPath(); pen.ellipse(-r * 0.22, -r * 0.26, r * 0.62, r * 0.42, 0.1, 0, 6.2832); pen.fill();
      const tool = hand ?? mouse ?? (idle > 90 && smooth < 0 && pause <= 0 ? last : null); if (tool) for (let m = 0; m < many; m++) { const c = Math.cos(m / many * 6.2832), s = Math.sin(m / many * 6.2832); pen.globalAlpha = m ? 0.35 : 1; pen.fillStyle = "#7a4e33"; disc(pen, tool.x * c - tool.y * s, tool.x * s + tool.y * c, tall * (m ? 0.009 : 0.014)); }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { idle = 0; last = null; pause = 0; press = { x, y }; },
  };
}

/** Balls that smash a wall of bricks. They wait on the bat until the wall stands. */
function brickToy(w, tall) {
  const rows = 7, high = tall * 0.052, cols = Math.max(8, Math.round(w * 0.94 / (tall * 0.13))), wide = w * 0.94 / cols, r = tall * 0.019, low = tall * 0.43, half = tall * 0.13, fast = tall * 1.05, bits = sparks(), bricks = [], chips = []; let balls = [], bat = 0, batSpeed = 0, shake = 0, fresh = 0, streak = 0, run = 0, mine = false; const best = scores("bricks");
  const waiting = (wait) => ({ x: 0, y: 0, vx: 0, vy: 0, wait, spot: between(-0.6, 0.6), tail: [] });
  const build = () => { fresh = 0; bricks.length = 0; for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) bricks.push({ x: (x - (cols - 1) / 2) * wide, y: -tall * 0.4 + y * high, colour: COLOURS[y % COLOURS.length], late: x / cols * 0.35 + (rows - y) * 0.05 }); balls = [0, 1, 2].map((i) => waiting(1.2 + i * 0.35)); };
  const aim = (b, a) => { b.vx = Math.cos(a) * fast; b.vy = Math.sin(a) * fast; if (Math.abs(b.vy) < fast * 0.3) { b.vy = Math.sign(b.vy || -1) * fast * 0.3; b.vx = Math.sign(b.vx || 1) * fast * 0.95; } };
  const smash = (b, ball) => { if (ball.mine) best.offer(++run); bricks.splice(bricks.indexOf(b), 1); shake = 1; sfx.tock(3 + Math.min(14, streak), 0.3); streak++; bits.add(b.x, b.y, b.colour, 9, tall * 0.5, tall * 0.009); for (let i = 0; i < 5 && chips.length < 150; i++) chips.push({ x: b.x + between(-0.4, 0.4) * wide, y: b.y, vx: between(-0.3, 0.3) * tall + ball.vx * 0.2, vy: between(-0.4, 0.1) * tall, a: 0, spin: between(-9, 9), s: high * between(0.25, 0.55), colour: b.colour, life: 1 }); };
  const touching = (ball) => bricks.find((b) => Math.abs(ball.x - b.x) < wide / 2 + r * 0.9 && Math.abs(ball.y - b.y) < high / 2 + r * 0.9);
  build();
  return {
    frame(pen, dt, { mouse }) {
      const yours = Boolean(mouse || mine); if (!yours) run = 0;     // only what a ball hits that the person has sent up counts. After a click the bat stays theirs until a ball is lost
      fresh += dt; shake *= Math.exp(-dt * 12); let next = null, soon = 1e9; for (const b of balls) if (b.wait <= 0 && b.vy > 0) { const time = (low - b.y) / b.vy; if (time < soon) { soon = time; next = b; } }
      let goal = mouse ? mouse.x : mine ? bat : 0; if (!yours && next) { const span = w - 2 * r; let x = next.x + next.vx * soon + span / 2; x = ((x % (2 * span)) + 2 * span) % (2 * span); goal = (x > span ? 2 * span - x : x) - span / 2 + Math.sin(streak * 1.7) * half * 0.5; }      // where it will come down, walls included
      const was = bat; bat += (goal - bat) * Math.min(1, dt * (mouse ? 28 : 9)); bat = Math.max(-w / 2 + half, Math.min(w / 2 - half, bat)); batSpeed = (bat - was) / dt;
      const steps = 4, h = dt / steps;
      for (const ball of balls) {
        if (ball.wait > 0) { ball.x = bat + ball.spot * half; ball.y = low - r; if ((ball.wait -= dt) <= 0) { ball.mine = yours; aim(ball, -1.5708 + ball.spot * 0.7); sfx.tock(1); } continue; }
        for (let s = 0; s < steps; s++) {
          ball.x += ball.vx * h; if (Math.abs(ball.x) > w / 2 - r) { ball.x = Math.sign(ball.x) * (w / 2 - r); ball.vx = -Math.sign(ball.x) * Math.abs(ball.vx); }
          let hit = touching(ball); if (hit) { ball.x -= ball.vx * h; ball.vx *= -1; smash(hit, ball); }
          ball.y += ball.vy * h; if (ball.y < -tall / 2 + r) { ball.y = -tall / 2 + r; ball.vy = Math.abs(ball.vy); }
          hit = touching(ball); if (hit) { ball.y -= ball.vy * h; ball.vy *= -1; smash(hit, ball); }
          if (ball.vy > 0 && ball.y > low - r && ball.y < low + r * 2 && Math.abs(ball.x - bat) < half + r) { ball.y = low - r; ball.mine = yours; aim(ball, -1.5708 + (ball.x - bat) / half * 0.95 + Math.max(-0.25, Math.min(0.25, batSpeed / tall * 0.08))); streak = 0; sfx.tock(0, 0.35); bits.add(ball.x, low, "#eab021", 4, tall * 0.3); }
        }
        if (ball.y > tall * 0.56) { Object.assign(ball, waiting(0.7)); run = 0; mine = false; sfx.bloop(-4, 0.25); }
      }
      if (!bricks.length) { sfx.party(); for (let i = 0; i < 6; i++) bits.add(between(-0.4, 0.4) * w, between(-0.3, 0) * tall, any(COLOURS), 25, tall * 0.9); build(); }
      pen.save(); pen.translate(between(-1, 1) * shake * tall * 0.003, between(-1, 1) * shake * tall * 0.003);
      for (const b of bricks) { const t = Math.max(0, Math.min(1, (fresh - b.late) * 2.4)), y = b.y - (1 - t) ** 2 * tall * 0.6; pen.fillStyle = b.colour; pen.beginPath(); pen.roundRect(b.x - wide * 0.47, y - high * 0.43, wide * 0.94, high * 0.86, high * 0.2); pen.fill(); pen.fillStyle = "#ffffff30"; pen.fillRect(b.x - wide * 0.43, y - high * 0.36, wide * 0.86, high * 0.17); }
      for (let i = chips.length - 1; i >= 0; i--) { const c = chips[i]; if ((c.life -= dt * 0.8) <= 0) { chips.splice(i, 1); continue; } c.vy += tall * 1.7 * dt; c.x += c.vx * dt; c.y += c.vy * dt; c.a += c.spin * dt; pen.save(); pen.translate(c.x, c.y); pen.rotate(c.a); pen.globalAlpha = Math.min(1, c.life * 2); pen.fillStyle = c.colour; pen.fillRect(-c.s / 2, -c.s / 2, c.s, c.s * 0.7); pen.restore(); }
      pen.fillStyle = "#eab021"; for (const b of balls) { b.tail.push([b.x, b.y]); if (b.tail.length > 9) b.tail.shift(); b.tail.forEach(([x, y], i) => { pen.globalAlpha = i / 28; disc(pen, x, y, r * (0.4 + i / 16)); }); pen.globalAlpha = 1; disc(pen, b.x, b.y, r); }
      pen.fillStyle = "#d8412f"; pen.beginPath(); pen.roundRect(bat - half, low, half * 2, tall * 0.026, tall * 0.013); pen.fill(); if (run > 0) { pen.globalAlpha = 0.5; pen.fillStyle = "#858b92"; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `600 ${tall * 0.034}px "Segoe UI", sans-serif`; pen.fillText(`${run} in a row${best.best > run ? ` · your best ${best.best}` : ""}`, 0, tall * 0.48); pen.globalAlpha = 1; } pen.restore(); bits.draw(pen, dt);
    },
    now: () => ({ run, mine, bat }),
    poke() { mine = true; for (let i = 0; i < 2 && balls.length < 14; i++) balls.push(waiting(Math.max(0.05, 1.2 - fresh) + i * 0.12)); },
  };
}

/** Thousands of glowing grains in a real little fluid. The processor paints them into one picture, because the graphics chip is busy with the model. */
function swirlToy(w, tall) {
  const rows = 44, cols = Math.min(116, Math.round(rows * w / tall)), n = cols * rows, F = (k = n) => new Float32Array(k), many = tall < 260 ? 3200 : 5600, gx = F(many), gy = F(many), ox = F(many), oy = F(many), life = F(many), hue = new Uint8Array(many), cell = tall / rows, fine = Math.min(1, Math.sqrt(420000 / (w * tall))), pw = Math.round(w * fine), ph = Math.round(tall * fine), look = cells(pw, ph), ink = new Uint32Array(look.data.buffer), INKS = COLOURS.map((c) => { const [r, g, b] = rgb(c); return (255 << 24 | b << 16 | g << 8 | r) >>> 0; }); let u = F(), v = F(), a = F(), b = F(), p = F(), q = F(), div = F(), age = between(0, 50), before = null, drift = 0;
  const jets = [0, 1, 2].map((s) => () => ({ x: Math.sin(age * 0.55 + s * 2.1) * 0.36 + 0.5, y: Math.sin(age * 0.83 + s * 1.4) * 0.34 + 0.5, colour: (Math.floor(age / 5) + s * 2) % COLOURS.length }));
  const flow = (from, to, dt) => { for (let y = 1; y < rows - 1; y++) for (let x = 1, i = y * cols + 1; x < cols - 1; x++, i++) { const fx = Math.max(0.5, Math.min(cols - 1.5, x - u[i] * dt)), fy = Math.max(0.5, Math.min(rows - 1.5, y - v[i] * dt)), x1 = fx | 0, y1 = fy | 0, s = fx - x1, t = fy - y1, k = y1 * cols + x1; to[i] = 0.9985 * ((from[k] * (1 - s) + from[k + 1] * s) * (1 - t) + (from[k + cols] * (1 - s) + from[k + cols + 1] * s) * t); } };
  const push = (cx, cy, wide, how) => { for (let y = Math.max(1, Math.floor(cy - wide * 2)); y < Math.min(rows - 1, cy + wide * 2); y++) for (let x = Math.max(1, Math.floor(cx - wide * 2)); x < Math.min(cols - 1, cx + wide * 2); x++) { const dx = x - cx, dy = y - cy; how(y * cols + x, Math.exp(-(dx * dx + dy * dy) / (wide * wide)), dx, dy); } };
  const start = (i, from, spread) => { gx[i] = ox[i] = from.x * cols + between(-1, 1) * spread; gy[i] = oy[i] = from.y * rows + between(-1, 1) * spread; hue[i] = from.colour; life[i] = between(3, 9); };
  for (let i = 0; i < many; i++) { gx[i] = ox[i] = between(1, cols - 2); gy[i] = oy[i] = between(1, rows - 2); hue[i] = Math.floor(gx[i] / cols * COLOURS.length); life[i] = between(1, 9); }
  return {
    frame(pen, dt, { mouse }) {
      age += dt; const spots = jets.map((j) => j()); age += 0.03; jets.forEach((j, s) => { const to = j(), one = spots[s], vx = (to.x - one.x) * cols * 70, vy = (to.y - one.y) * rows * 70; push(one.x * cols, one.y * rows, 2.6, (i, f) => { u[i] += (vx - u[i]) * f * 0.35; v[i] += (vy - v[i]) * f * 0.35; }); }); age -= 0.03;
      let stir = 0; if (mouse && before) { const vx = (mouse.x - before.x) / dt / cell * 1.4, vy = (mouse.y - before.y) / dt / cell * 1.4; stir = Math.min(1, Math.hypot(vx, vy) / 160); push((mouse.x / w + 0.5) * cols, (mouse.y / tall + 0.5) * rows, 4, (i, f, dx, dy) => { u[i] += (vx - u[i]) * f * 0.5; v[i] += (vy - v[i]) * f * 0.5; if (mouse.down) { u[i] += (-dy * 9 - dx * 2) * f; v[i] += (dx * 9 - dy * 2) * f; } }); if (mouse.down) stir = Math.max(stir, 0.35); } before = mouse; drift += (stir - drift) * Math.min(1, dt * 8); sfx.hold("water", 0.05 + drift * 0.6, 380 + drift * 700);
      flow(u, a, dt); flow(v, b, dt); [u, a] = [a, u]; [v, b] = [b, v];
      for (let y = 1; y < rows - 1; y++) for (let x = 1, i = y * cols + 1; x < cols - 1; x++, i++) a[i] = v[i + 1] - v[i - 1] - u[i + cols] + u[i - cols];          // keeps the small swirls alive
      for (let y = 2; y < rows - 2; y++) for (let x = 2, i = y * cols + 2; x < cols - 2; x++, i++) { const sx = Math.abs(a[i + 1]) - Math.abs(a[i - 1]), sy = Math.abs(a[i + cols]) - Math.abs(a[i - cols]), g = Math.sqrt(sx * sx + sy * sy) + 0.01, f = Math.max(-60, Math.min(60, a[i])) * 3.2 * dt; u[i] += sy / g * f; v[i] -= sx / g * f; }
      for (let y = 1; y < rows - 1; y++) for (let x = 1, i = y * cols + 1; x < cols - 1; x++, i++) div[i] = 0.5 * (u[i + 1] - u[i - 1] + v[i + cols] - v[i - cols]);
      for (let k = 0; k < 10; k++) { for (let y = 1; y < rows - 1; y++) for (let x = 1, i = y * cols + 1; x < cols - 1; x++, i++) q[i] = (p[i - 1] + p[i + 1] + p[i - cols] + p[i + cols] - div[i]) * 0.25; for (let x = 0; x < cols; x++) { q[x] = q[x + cols]; q[n - cols + x] = q[n - 2 * cols + x]; } for (let y = 0; y < rows; y++) { q[y * cols] = q[y * cols + 1]; q[y * cols + cols - 1] = q[y * cols + cols - 2]; } [p, q] = [q, p]; }
      for (let y = 1; y < rows - 1; y++) for (let x = 1, i = y * cols + 1; x < cols - 1; x++, i++) { u[i] -= 0.5 * (p[i + 1] - p[i - 1]); v[i] -= 0.5 * (p[i + cols] - p[i - cols]); }
      const left = Math.exp(-dt * 7.5), sx = pw / cols, sy = ph / rows; for (let d = 3; d < look.data.length; d += 4) if (look.data[d]) look.data[d] = look.data[d] * left - 1;
      const own = mouse && { x: mouse.x / w + 0.5, y: mouse.y / tall + 0.5, colour: Math.floor(age * 1.5) % COLOURS.length };
      for (let i = 0; i < many; i++) {
        if ((life[i] -= dt) < 0) start(i, own && i % 3 ? own : spots[i % 3], own && i % 3 ? 1.6 : 1.3);
        const x = Math.max(0, Math.min(cols - 1.01, gx[i])), y = Math.max(0, Math.min(rows - 1.01, gy[i])), x1 = x | 0, y1 = y | 0, s = x - x1, t = y - y1, k = y1 * cols + x1, vx = (u[k] * (1 - s) + u[k + 1] * s) * (1 - t) + (u[k + cols] * (1 - s) + u[k + cols + 1] * s) * t, vy = (v[k] * (1 - s) + v[k + 1] * s) * (1 - t) + (v[k + cols] * (1 - s) + v[k + cols + 1] * s) * t;
        gx[i] = Math.max(0.6, Math.min(cols - 1.6, gx[i] + vx * dt)); gy[i] = Math.max(0.6, Math.min(rows - 1.6, gy[i] + vy * dt));
        const ax = (ox[i] + 0.5) * sx, ay = (oy[i] + 0.5) * sy, bx = (gx[i] + 0.5) * sx - ax, by = (gy[i] + 0.5) * sy - ay, steps = Math.min(12, 1 + Math.max(Math.abs(bx), Math.abs(by)) | 0), colour = INKS[hue[i]]; ox[i] = gx[i]; oy[i] = gy[i];
        for (let q = 1; q <= steps; q++) { const at = ((ay + by * q / steps) | 0) * pw + ((ax + bx * q / steps) | 0); ink[at] = colour; ink[at + 1] = colour; ink[at + pw] = colour; }
      }
      look.draw(pen, w, tall, true);
    },
    poke(x, y) { sfx.splash(0.5); const from = { x: x / w + 0.5, y: y / tall + 0.5, colour: Math.floor(Math.random() * COLOURS.length) }; for (let i = 0; i < many; i += 5) start(i, from, 2.5); push(from.x * cols, from.y * rows, 7, (i, f, dx, dy) => { const far = Math.hypot(dx, dy) + 0.5; u[i] += (dx / far * 110 - dy / far * 60) * f; v[i] += (dy / far * 110 + dx / far * 60) * f; }); },
  };
}

/** A popcorn machine. */
function popcornToy(w, tall) {
  const half = Math.min(w * 0.44, tall * 0.62), floor = tall * 0.42, top = -tall * 0.36, R = tall * 0.047, bits = sparks(), many = 62; let all = [], heat = 0, open = 0, wait = 0, done = 0;
  const fill = () => { heat = 0; done = 0; for (let i = 0; i < many; i++) all.push({ x: between(-0.8, 0.8) * half, y: top + between(0, 0.35) * tall, vx: 0, vy: 0, r: R * 0.3, full: 0, turn: between(0, 6), spin: 0, lumps: Array.from({ length: 5 }, (_, k) => [Math.cos(k * 1.257 + i) * 0.48, Math.sin(k * 1.257 + i) * 0.48, between(0.42, 0.62)]) }); };
  const pop = (c) => { if (c.full) return; c.full = 0.01; c.vy = -tall * between(0.9, 1.6); c.vx = between(-0.4, 0.4) * tall; c.spin = between(-9, 9); sfx.pop(between(0.6, 1.1)); bits.add(c.x, c.y, "#f7e3ae", 5, tall * 0.4, tall * 0.006); };
  fill();
  return {
    frame(pen, dt, { mouse }) {
      const kernels = all.filter((c) => !c.full); heat += dt; if (open > 0) { open -= dt; if (open <= 0) { all = []; fill(); } }
      if (heat > 1.6 && kernels.length && (wait -= dt) < 0) { const left = kernels.length / many; wait = between(0.03, 0.55) * (0.22 + 1.1 * (2 * left - 1) ** 2); pop(any(kernels)); }
      if (!kernels.length && open <= 0 && (done += dt) > 3) { open = 1.7; sfx.party(); }
      const steps = 4, h = dt / steps;
      for (let s = 0; s < steps; s++) {
        for (const c of all) { c.vy += tall * 2.4 * h; if (mouse) { const dx = c.x - mouse.x, dy = c.y - mouse.y, far = Math.hypot(dx, dy) || 1, near = tall * 0.13; if (far < near) { const f = (1 - far / near) * tall * (mouse.down ? 26 : 11) * h; c.vx += dx / far * f; c.vy += dy / far * f; } } c.px = c.x; c.py = c.y; c.x += c.vx * h; c.y += c.vy * h; }
        all.sort((a, b) => a.x - b.x);
        for (let it = 0; it < 2; it++) { for (let i = 0; i < all.length; i++) for (let k = i + 1; k < all.length && all[k].x - all[i].x < R * 2; k++) { const a = all[i], b = all[k], dx = b.x - a.x, dy = b.y - a.y, near = a.r + b.r, d2 = dx * dx + dy * dy; if (d2 >= near * near || !d2) continue; const far = Math.sqrt(d2), ma = a.r * a.r, mb = b.r * b.r, f = (near - far) / far * 0.75 / (ma + mb); a.x -= dx * f * mb; a.y -= dy * f * mb; b.x += dx * f * ma; b.y += dy * f * ma; } for (const c of all) { c.x = Math.max(-half + c.r, Math.min(half - c.r, c.x)); if (open <= 0) c.y = Math.min(floor - c.r, c.y); c.y = Math.max(top + c.r, c.y); } }
        for (const c of all) { c.vx = (c.x - c.px) / h * 0.994; c.vy = (c.y - c.py) / h * 0.998; const v = Math.hypot(c.vx, c.vy), most = tall * 2.4; if (v > most) { c.vx *= most / v; c.vy *= most / v; } }
      }
      pen.globalAlpha = 0.16; pen.fillStyle = "#eab021"; pen.fillRect(-half, top, half * 2, floor - top); pen.globalAlpha = 1;
      for (const c of all) {
        if (c.full) { c.full = Math.min(1, c.full + dt * 9); c.r = R * (0.3 + 0.7 * c.full); } c.turn += (c.spin + c.vx / c.r * 0.4) * dt; c.spin *= Math.exp(-dt * 2.5);
        if (!c.full) { const jitter = Math.min(1, heat / 2) * tall * 0.0014; pen.fillStyle = "#eab021"; pen.beginPath(); pen.ellipse(c.x + between(-1, 1) * jitter, c.y + between(-1, 1) * jitter, c.r * 1.05, c.r * 0.8, c.turn, 0, 6.2832); pen.fill(); continue; }
        const co = Math.cos(c.turn) * c.r, si = Math.sin(c.turn) * c.r; pen.fillStyle = "#e3bd6d"; for (const [x, y, r] of c.lumps) disc(pen, c.x + x * co - y * si, c.y + x * si + y * co + c.r * 0.09, r * c.r); pen.fillStyle = "#fff3d2"; for (const [x, y, r] of c.lumps) disc(pen, c.x + (x * co - y * si) * 0.94, c.y + (x * si + y * co) * 0.94 - c.r * 0.05, r * c.r * 0.92); pen.fillStyle = "#d59a3a"; disc(pen, c.x, c.y, c.r * 0.16);
      }
      const post = tall * 0.018; pen.fillStyle = "#c94f38"; pen.fillRect(-half - post, top, post, floor - top); pen.fillRect(half, top, post, floor - top); const swing = open > 0 ? Math.min(1, (1.7 - open) * 5, open * 4) * 1.4 : 0; for (const side of [-1, 1]) { pen.save(); pen.translate(side * half, floor); pen.rotate(-side * swing * -1 * -1); pen.fillRect(side > 0 ? -half : 0, 0, half, post); pen.restore(); }
      const n = 10, part = (half * 2 + post * 4) / n; for (let i = 0; i < n; i++) { pen.fillStyle = i % 2 ? "#f6efe2" : "#c94f38"; const x = -half - post * 2 + i * part; pen.beginPath(); pen.moveTo(x, top - tall * 0.075); pen.lineTo(x + part, top - tall * 0.075); pen.lineTo(x + part, top); pen.arc(x + part / 2, top, part / 2, 0, 3.1416); pen.fill(); }
      bits.draw(pen, dt);
    },
    poke(x, y) { heat = Math.max(heat, 1.7); for (const c of all) if (!c.full && Math.hypot(c.x - x, c.y - y) < tall * 0.13) pop(c); sfx.thud(0.3); },
  };
}

/** One click, and see how far it goes. */
function chainToy(w, tall) {
  const many = Math.round(Math.min(110, 46 * Math.max(1, w / tall))), reach = tall * 0.105, bits = sparks(), blasts = []; let dots = [], hits = 0, idle = 0, over = 0, mine = false, asked = false; const best = scores("chain");
  const fill = () => { hits = 0; idle = 0; over = 0; dots = Array.from({ length: many }, (_, i) => { const a = between(0, 6.2832), v = tall * between(0.08, 0.24); return { x: between(-0.47, 0.47) * w, y: between(-0.46, 0.46) * tall, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: tall * between(0.011, 0.018), colour: COLOURS[i % 7], grow: 0 }; }); };
  const blast = (x, y, colour, wide) => { blasts.push({ x, y, colour, wide, age: 0, r: 0 }); };
  fill();
  return {
    frame(pen, dt) {
      idle += dt; if (!blasts.length && !hits && !asked && idle > (mine ? 10 : 3.5)) { const d = any(dots); blast(d.x, d.y, "#fff1c9", reach * 1.3); hits = 0; idle = -9; mine = false; sfx.thud(0.4); }
      for (const d of dots) { d.grow = Math.min(1, d.grow + dt * 2.5); d.x += d.vx * dt; d.y += d.vy * dt; if (Math.abs(d.x) > w / 2 - d.r) { d.x = Math.sign(d.x) * (w / 2 - d.r); d.vx *= -1; } if (Math.abs(d.y) > tall / 2 - d.r) { d.y = Math.sign(d.y) * (tall / 2 - d.r); d.vy *= -1; } }
      for (let i = blasts.length - 1; i >= 0; i--) { const b = blasts[i]; b.age += dt; b.r = b.wide * (b.age < 0.28 ? 1 - (1 - b.age / 0.28) ** 3 : b.age < 1.15 ? 1 : Math.max(0, 1 - (b.age - 1.15) / 0.3)); if (b.age > 1.45) blasts.splice(i, 1); }
      for (let i = dots.length - 1; i >= 0; i--) { const d = dots[i]; if (blasts.some((b) => (d.x - b.x) ** 2 + (d.y - b.y) ** 2 < (b.r + d.r) ** 2)) { dots.splice(i, 1); hits++; blast(d.x, d.y, d.colour, reach * between(0.85, 1.2)); bits.add(d.x, d.y, d.colour, 10, tall * 0.5, tall * 0.007); sfx.chime(Math.min(24, Math.floor(hits / 3)), 0.32); } }
      if (hits && !blasts.length) { if (!over) { if (mine) best.offer(Math.round(hits / many * 100)); if (hits > many * 0.7) { sfx.party(); for (let i = 0; i < 6; i++) bits.add(between(-0.3, 0.3) * w, between(-0.3, 0.1) * tall, any(COLOURS), 22, tall * 0.9); } } if ((over += dt) > 2.4) fill(); }
      if (idle < 0 && !blasts.length && !hits) idle = 0;
      for (const b of blasts) { pen.fillStyle = b.colour; pen.globalAlpha = 0.42; disc(pen, b.x, b.y, b.r); pen.globalAlpha = 0.9; pen.strokeStyle = b.colour; pen.lineWidth = Math.max(1.5, tall * 0.005); pen.beginPath(); pen.arc(b.x, b.y, b.r, 0, 6.2832); pen.stroke(); }
      pen.globalAlpha = 1; for (const d of dots) { pen.fillStyle = d.colour; disc(pen, d.x, d.y, d.r * d.grow); }
      if (hits) { const jump = blasts.length ? 1 : Math.min(1.35, 1 + over * 1.4); pen.fillStyle = pen.strokeStyle = "#858b92"; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.globalAlpha = blasts.length ? 0.35 : Math.max(0, Math.min(1, (2.4 - over) * 2)); pen.font = `700 ${tall * 0.2 * jump}px "Segoe UI", sans-serif`; pen.fillText(String(hits), 0, 0); if (over) { pen.font = `${tall * 0.05}px "Segoe UI", sans-serif`; pen.fillText(`of ${many}, ${Math.round(hits / many * 100)}%${best.best ? `  ·  your best ${best.best}%` : ""}`, 0, tall * 0.19); } }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { if (over) { fill(); asked = true; return; } if (hits || blasts.length) return; asked = false;      // who asks for a new round gets it: it waits for their click
      blast(x, y, "#fff1c9", reach * 1.3); idle = -9; mine = true; sfx.thud(0.5); },
    now: () => ({ mine, hits, many }),
  };
}

/** A pond seen from above, with real waves, a mother duck and her ducklings. */
function pondToy(w, tall) {
  const size = Math.max(3, tall / 110), cols = Math.floor(w / size), rows = Math.floor(tall / size), look = cells(cols, rows); let now = new Float32Array(cols * rows), old = new Float32Array(cols * rows), wait = 0, before = null, due = 0, age = 0, goal = { x: 0, y: 0 };
  const duck = (x, s, young) => ({ x, y: 0, vx: 1, vy: 0, a: 0, s: tall * s, young, hop: 0, wag: 0 }), ducks = [duck(0, 0.052, false), ...Array.from({ length: 5 }, (_, i) => duck(-(i + 1) * tall * 0.09, 0.027, true))];
  const pads = Array.from({ length: Math.round(4 + w / tall * 2) }, (_, i) => { const side = i % 4, x = side < 2 ? between(-0.47, 0.47) * w : (side === 2 ? -1 : 1) * between(0.42, 0.48) * w, y = side < 2 ? (side ? -1 : 1) * between(0.38, 0.46) * tall : between(-0.4, 0.4) * tall; return { x, y, hx: x, hy: y, vx: 0, vy: 0, r: tall * between(0.035, 0.065), a: between(0, 6), flower: Math.random() < 0.4 }; });
  const at = (x, y) => Math.max(1, Math.min(rows - 2, Math.round((y + tall / 2) / size))) * cols + Math.max(1, Math.min(cols - 2, Math.round((x + w / 2) / size)));
  const drop = (x, y, wide, deep) => { const cx = (x + w / 2) / size, cy = (y + tall / 2) / size; for (let gy = Math.max(1, Math.floor(cy - wide)); gy < Math.min(rows - 1, cy + wide); gy++) for (let gx = Math.max(1, Math.floor(cx - wide)); gx < Math.min(cols - 1, cx + wide); gx++) { const far = Math.hypot(gx - cx, gy - cy) / wide; if (far < 1) now[gy * cols + gx] -= deep * (1 + Math.cos(far * 3.1416)) / 2; } };
  const slope = (x, y) => { const i = at(x, y); return [now[i + 1] - now[i - 1], now[i + cols] - now[i - cols]]; };
  function paint(pen, d) {
    const s = d.s * (1 + d.hop * 0.25), body = d.young ? "#f4d35e" : "#9a7650", wing = d.young ? "#e2b93b" : "#7b5b3b", head = d.young ? "#f8dd7a" : "#b08c62"; pen.save(); pen.translate(d.x, d.y);
    pen.fillStyle = "#04203a"; pen.globalAlpha = 0.28; pen.beginPath(); pen.ellipse(s * 0.18, s * (0.26 + d.hop * 0.8), s * 1.12, s * 0.8, d.a, 0, 6.2832); pen.fill(); pen.globalAlpha = 1; pen.rotate(d.a);
    pen.fillStyle = wing; pen.beginPath(); pen.moveTo(-s * 0.8, -s * 0.3); pen.lineTo(-s * 1.38, d.wag * s * 0.35); pen.lineTo(-s * 0.8, s * 0.3); pen.fill(); pen.fillStyle = body; pen.beginPath(); pen.ellipse(0, 0, s, s * 0.68, 0, 0, 6.2832); pen.fill();
    pen.fillStyle = wing; const spread = d.hop * 0.5; for (const side of [-1, 1]) { pen.beginPath(); pen.ellipse(-s * 0.2, side * s * (0.4 + spread), s * 0.62, s * 0.24, side * (0.12 + spread), 0, 6.2832); pen.fill(); }
    pen.fillStyle = "#e8843c"; pen.beginPath(); pen.ellipse(s * 1.28, 0, s * 0.3, s * 0.17, 0, 0, 6.2832); pen.fill(); pen.fillStyle = head; disc(pen, s * 0.84, 0, s * 0.43); pen.fillStyle = "#231c14"; for (const side of [-1, 1]) disc(pen, s * 0.98, side * s * 0.24, s * 0.075); pen.restore();
  }
  return {
    frame(pen, dt, { mouse }) {
      age += dt; if ((wait -= dt) < 0) { wait = between(1, 3); drop(between(-0.48, 0.48) * w, between(-0.48, 0.48) * tall, between(2.5, 4), between(1, 2.2)); sfx.drip(0.1); }
      if (mouse && before) { const moved = Math.hypot(mouse.x - before.x, mouse.y - before.y); if (moved > 1) { drop(mouse.x, mouse.y, 3.4, Math.min(1.3, moved * 0.05)); sfx.hold("water", Math.min(0.5, moved / tall * 6), 600); } }
      if (mouse?.down) drop(mouse.x, mouse.y, 4, 0.5); before = mouse; due += dt;
      for (let n = 0; due > 1 / 85 && n < 3; n++) {
        due -= 1 / 85;
        for (let y = 1; y < rows - 1; y++) for (let x = 1, i = y * cols + 1; x < cols - 1; x++, i++) old[i] = (now[i] * 2 - old[i] + 0.22 * (now[i - 1] + now[i + 1] + now[i - cols] + now[i + cols] - 4 * now[i])) * 0.993;
        for (let x = 0; x < cols; x++) { old[x] = old[x + cols]; old[(rows - 1) * cols + x] = old[(rows - 2) * cols + x]; } for (let y = 0; y < rows; y++) { old[y * cols] = old[y * cols + 1]; old[y * cols + cols - 1] = old[y * cols + cols - 2]; }
        [now, old] = [old, now];
      }
      for (let y = 0, d = 0, i = 0; y < rows; y++) for (let x = 0; x < cols; x++, i++, d += 4) { const s = (now[i] - (x ? now[i - 1] : now[i])) + (now[i] - (y ? now[i - cols] : now[i])), light = s * 105 + now[i] * 12, shine = s > 0.4 ? (s - 0.4) * 230 : 0; look.data[d] = 34 + light * 0.45 + shine; look.data[d + 1] = 118 + light * 0.8 + shine; look.data[d + 2] = 150 + light + shine; look.data[d + 3] = 255; }
      look.draw(pen, w, tall, true);
      for (const p of pads) { const [sx, sy] = slope(p.x, p.y); p.vx += ((p.hx - p.x) * 1.5 - sx * tall * 1.2) * dt; p.vy += ((p.hy - p.y) * 1.5 - sy * tall * 1.2) * dt; p.vx *= Math.exp(-dt * 1.4); p.vy *= Math.exp(-dt * 1.4); p.x += p.vx * dt; p.y += p.vy * dt; const a = p.a + sx * 0.12; pen.fillStyle = "#04203a"; pen.globalAlpha = 0.25; disc(pen, p.x + p.r * 0.1, p.y + p.r * 0.16, p.r); pen.globalAlpha = 1; pen.fillStyle = "#4d8f4a"; pen.beginPath(); pen.moveTo(p.x, p.y); pen.arc(p.x, p.y, p.r, a + 0.25, a + 6.03); pen.fill(); pen.strokeStyle = "#6fb167"; pen.lineWidth = p.r * 0.05; pen.beginPath(); for (let k = 1; k < 7; k++) { pen.moveTo(p.x, p.y); pen.lineTo(p.x + Math.cos(a + k * 0.9) * p.r * 0.8, p.y + Math.sin(a + k * 0.9) * p.r * 0.8); } pen.stroke(); if (p.flower) { pen.fillStyle = "#f3b3cd"; for (let k = 0; k < 6; k++) disc(pen, p.x + Math.cos(k * 1.047) * p.r * 0.24, p.y + Math.sin(k * 1.047) * p.r * 0.24, p.r * 0.2); pen.fillStyle = "#eab021"; disc(pen, p.x, p.y, p.r * 0.15); } }
      if (Math.hypot(goal.x - ducks[0].x, goal.y - ducks[0].y) < tall * 0.12) goal = { x: between(-0.38, 0.38) * w, y: between(-0.32, 0.32) * tall };
      ducks.forEach((d, i) => {
        const front = ducks[i - 1], aim = front ? { x: front.x - Math.cos(front.a) * (front.s + d.s) * 1.45, y: front.y - Math.sin(front.a) * (front.s + d.s) * 1.45 } : goal, dx = aim.x - d.x, dy = aim.y - d.y, far = Math.hypot(dx, dy) || 1, want = i ? Math.min(tall * 0.42, far * 2.6) : tall * 0.13, [sx, sy] = slope(d.x, d.y);
        d.vx += (dx / far * want - d.vx) * dt * 2.6 - sx * tall * 0.9 * dt; d.vy += (dy / far * want - d.vy) * dt * 2.6 - sy * tall * 0.9 * dt;
        d.x = Math.max(-w * 0.48, Math.min(w * 0.48, d.x + d.vx * dt)); d.y = Math.max(-tall * 0.46, Math.min(tall * 0.46, d.y + d.vy * dt)); d.hop *= Math.exp(-dt * 5);
        const speed = Math.hypot(d.vx, d.vy); if (speed > tall * 0.02) { const off = Math.atan2(d.vy, d.vx) - d.a; d.a += Math.atan2(Math.sin(off), Math.cos(off)) * Math.min(1, dt * 5); } d.wag = Math.sin(age * 9 + i); drop(d.x + Math.cos(d.a) * d.s, d.y + Math.sin(d.a) * d.s, d.young ? 1.8 : 3, Math.min(0.16, speed / tall * (d.young ? 0.35 : 0.9)));
      });
      for (let i = ducks.length - 1; i >= 0; i--) paint(pen, ducks[i]);
    },
    poke(x, y) { const near = ducks.find((d) => Math.hypot(d.x - x, d.y - y) < d.s * 2.2); if (near) { near.hop = 1; sfx.quack(); drop(near.x, near.y, 5, 3); } else { drop(x, y, 7, 6.5); sfx.splash(0.55); } },
  };
}

/** A tree that grows, blossoms and lets its petals go. Flowers and petals are small ready-made pictures: drawing hundreds of shapes one by one was slow. */
function treeToy(w, tall) {
  const looks = [["#f09aa6", "#f3b3cd", "#fbe3ec"], ["#d8412f", "#eab021", "#c94f38"], ["#3f9b6c", "#62b5e0", "#b9dd8a"], ["#a05cb8", "#c4b8fa", "#f09aa6"]]; let root, age, tips, petals = [], wind = 0, before = null, paint = looks[0], shed = 0, dots = [], leaves = [];
  const stamp = (size, draw) => { const c = document.createElement("canvas"); c.width = c.height = size; const q = c.getContext("2d"); q.translate(size / 2, size / 2); draw(q, size / 2); return c; };
  const branch = (depth, long, start) => { const node = { long: long * between(0.85, 1.12), start, depth, bend: 0, kids: [] }; if (depth < 8 && long > tall * 0.012) for (let i = 0, n = depth < 1 ? 3 : Math.random() < 0.22 ? 3 : 2; i < n; i++) { const kid = branch(depth + 1, long * between(0.68, 0.84), start + between(0.4, 0.7)); kid.turn = (n === 3 ? i - 1 : i - 0.5) * between(0.55, 0.95) + between(-0.12, 0.12); node.kids.push(kid); } if (depth > 5) { node.bloom = { size: between(0.6, 1.35), colour: Math.floor(Math.random() * 3), open: 0 }; tips.push(node); } return node; };
  const plant = () => { age = 0; shed = 0; tips = []; paint = any(looks); dots = paint.map((c) => stamp(Math.ceil(tall * 0.06), (q, r) => { q.fillStyle = c; disc(q, 0, 0, r - 1); })); leaves = paint.map((c) => stamp(Math.ceil(tall * 0.05), (q, r) => { q.fillStyle = c; q.beginPath(); q.ellipse(0, 0, r - 1, r * 0.62, 0, 0, 6.2832); q.fill(); })); root = branch(0, tall * 0.225, 0); root.turn = 0; };
  const let_go = (node, push) => { if (node.x === undefined || node.bloom.open < 0.6 || petals.length > 300) return; petals.push({ x: node.x, y: node.y, vx: wind * tall * 0.25 + between(-1, 1) * push, vy: between(-1, 0.4) * push, a: between(0, 6), s: tall * 0.011 * node.bloom.size, leaf: leaves[node.bloom.colour], life: 1, seed: between(0, 9) }); node.bloom.open = 0; };
  plant();
  return {
    frame(pen, dt, { mouse }) {
      age += dt; if (mouse && before) wind += (mouse.x - before.x) / w * 5; before = mouse; wind *= Math.exp(-dt * 1.2); wind = Math.max(-1.6, Math.min(1.6, wind)); const breeze = wind + Math.sin(age * 0.9) * 0.13 + Math.sin(age * 2.3) * 0.05; sfx.hold("wind", 0.05 + Math.abs(wind) * 0.4, 380 + Math.abs(breeze) * 420);
      if (age > 24) { shed += dt; for (const t of tips) if (Math.random() < dt * 0.9) { let_go(t, tall * 0.12); t.bloom.fell = true; } } else if (age > 8 && Math.random() < dt * (3 + Math.abs(wind) * 60)) let_go(any(tips), tall * 0.08);
      if (shed > 7) plant();
      const fade = Math.max(0, Math.min(1, 7 - shed)); pen.lineCap = "round"; pen.globalAlpha = fade; const flowers = [];
      const draw = (node, x, y, a) => { const g = Math.min(1, Math.max(0, (age - node.start) / 0.9)); if (!g) return; const turn = a + node.turn + breeze * 0.028 * (node.depth + 0.4), long = node.long * (1 - (1 - g) ** 2), ex = x + Math.sin(turn) * long, ey = y - Math.cos(turn) * long, thick = tall * 0.036 * 0.66 ** node.depth * Math.min(1, 0.3 + (age - node.start) * 0.18); pen.strokeStyle = node.depth < 3 ? "#80553a" : "#95694a"; pen.lineWidth = Math.max(0.8, thick); pen.beginPath(); pen.moveTo(x, y); pen.lineTo(ex, ey); pen.stroke(); if (node.bloom && g === 1) { node.x = ex; node.y = ey; flowers.push(node); } for (const kid of node.kids) draw(kid, ex, ey, turn); };
      draw(root, 0, tall * 0.46, 0);
      for (const f of flowers) { const b = f.bloom; if (!b.fell) b.open += (1 - b.open) * Math.min(1, dt * 1.4); pen.globalAlpha = 0.85 * fade; if (b.open > 0.03) { const s = tall * 0.027 * b.size * b.open; pen.drawImage(dots[b.colour], f.x - s / 2, f.y - s / 2, s, s); } }
      pen.globalAlpha = 0.5; pen.strokeStyle = "#858b92"; pen.lineWidth = 2; pen.beginPath(); pen.moveTo(-w * 0.4, tall * 0.465); pen.lineTo(w * 0.4, tall * 0.465); pen.stroke();
      petals = petals.filter((p) => p.life > 0); const base = pen.getTransform(); for (const p of petals) { if (p.y < tall * 0.46) { p.vx += ((breeze + Math.sin(age * 2.2 + p.seed) * 0.35) * tall * 0.45 - p.vx * 1.1) * dt; p.vy += (tall * 0.12 - p.vy) * dt * 1.6; p.x += p.vx * dt; p.y += p.vy * dt; p.a += dt * (1.5 + Math.sin(p.seed)); } else p.life -= dt * 0.22; pen.globalAlpha = Math.min(1, p.life * 2); const c = Math.cos(p.a), q = Math.sin(p.a), l = p.s * 2.5, h = l * (0.45 + 0.5 * Math.abs(q)); pen.setTransform(base.a * c, base.a * q, -base.a * q, base.a * c, base.e + p.x * base.a, base.f + p.y * base.a); pen.drawImage(p.leaf, -l / 2, -h / 2, l, h); } pen.setTransform(base);
      pen.globalAlpha = 1;
    },
    poke(x) { wind += x > 0 ? -0.8 : 0.8; sfx.whoosh(0.3); for (let k = 0; k < 5; k++) sfx.chime(9 - k * 2, 0.14, k * 0.06); for (const t of tips) if (Math.random() < 0.4) let_go(t, tall * 0.3); },
  };
}

export const LIVELY = {
  zen: { name: "Zen garden", hint: "Hold and draw: every stroke is made six times. Click for rings.", make: zenToy },
  chain: { name: "Chain reaction", hint: "One click. How many dots can you set off?", make: chainToy },
  popcorn: { name: "Popcorn", hint: "Click the corn to pop it. Hold to toss it around.", make: popcornToy },
  bricks: { name: "Brick smash", hint: "The bat follows your mouse. How many bricks before you miss a ball? Click for two more balls.", make: brickToy },
  swirl: { name: "Swirl", hint: "Stir the grains. Hold for a whirlpool, click for a burst.", make: swirlToy },
  lava: { name: "Lava lamp", hint: "Click a big blob to split it, drag a small one around.", make: lavaToy },
  pond: { name: "Duck pond", hint: "Move over the water. Click for a splash, or on a duck.", make: pondToy },
  tree: { name: "Blossom tree", hint: "Wave the mouse to make wind. Click to shake the tree.", make: treeToy },
};
