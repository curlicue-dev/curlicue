// Toys made to feel good. More of them in lively_toys.js. How a toy works is told at the top of toys.js.
import { any, ball, between, COLOURS, disc, light, sparks, scores } from "./toybox.js";
import { sfx } from "./sound.js";

/** Bubble wrap. Every bubble pops when the mouse goes over it. */
function wrapToy(w, tall) {
  const r = tall * 0.058, gap = r * 2.12, rows = Math.floor(tall * 0.95 / (gap * 0.87)), cols = Math.floor(w * 0.97 / gap), all = [], bits = sparks(); let wait = 0.5, fresh = 0, colour = any(COLOURS), before = null;
  for (let y = 0; y < rows; y++) for (let x = 0; x < cols - (y % 2); x++) all.push({ x: (x - (cols - 1 - (y % 2)) / 2) * gap, y: (y - (rows - 1) / 2) * gap * 0.87, full: 0, popped: false, hit: 0, late: (x / cols + y / rows) * 0.7 });
  const pop = (b) => { if (b.popped || b.full < 0.9) return; b.popped = true; b.hit = 1; sfx.pop(1 - b.y / tall * 0.5); bits.add(b.x, b.y, colour, 7, tall * 0.45, tall * 0.009); };
  return {
    frame(pen, dt, { mouse }) {
      fresh += dt;
      if (mouse) { const from = before ?? mouse, steps = Math.min(30, Math.ceil(Math.hypot(mouse.x - from.x, mouse.y - from.y) / r) + 1); for (let k = 1; k <= steps; k++) { const x = from.x + (mouse.x - from.x) * k / steps, y = from.y + (mouse.y - from.y) * k / steps; for (const b of all) if (Math.hypot(b.x - x, b.y - y) < r) pop(b); } }
      else if ((wait -= dt) < 0) { wait = between(0.05, 0.4); const left = all.filter((b) => !b.popped); if (left.length) pop(any(left)); }
      before = mouse;
      if (fresh > 2 && all.every((b) => b.popped && b.hit < 0.01)) { fresh = 0; sfx.party(); colour = any(COLOURS); for (const b of all) { b.popped = false; b.full = 0; } }
      for (const b of all) {
        b.hit *= Math.exp(-dt * 7); if (!b.popped && fresh > b.late) b.full += (1 - b.full) * Math.min(1, dt * 9);
        pen.fillStyle = colour;
        if (b.popped) { pen.globalAlpha = 0.13; disc(pen, b.x, b.y, r * 0.94); pen.globalAlpha = 0.4; pen.strokeStyle = colour; pen.lineWidth = r * 0.07; pen.beginPath(); pen.arc(b.x + r * 0.1, b.y, r * 0.55, 0.5, 2.4); pen.moveTo(b.x - r * 0.5, b.y - r * 0.2); pen.lineTo(b.x + r * 0.2, b.y - r * 0.35); pen.stroke(); if (b.hit > 0.02) { pen.globalAlpha = b.hit * 0.8; pen.lineWidth = r * 0.2 * b.hit; pen.beginPath(); pen.arc(b.x, b.y, r * (1.7 - b.hit * 0.8), 0, 6.2832); pen.stroke(); } }
        else { const s = r * 0.97 * b.full; pen.globalAlpha = 0.32; disc(pen, b.x, b.y, s); pen.globalAlpha = 0.5; disc(pen, b.x - s * 0.06, b.y - s * 0.08, s * 0.78); pen.fillStyle = "#fff"; pen.globalAlpha = 0.6; pen.beginPath(); pen.ellipse(b.x - s * 0.33, b.y - s * 0.4, s * 0.26, s * 0.15, -0.7, 0, 6.2832); pen.fill(); }
      }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { for (const b of all) if (Math.hypot(b.x - x, b.y - y) < r * 3.2) pop(b); },
  };
}

/** A thing with flat sides and light on it from the top left, however it turns: its edges are cut off at an angle, and each of them is as bright as it faces the lamp. */
function solid(pen, s, tall) {
  if (s.whole && s.points.length === 24) { ball(pen, s.x, s.y, s.r, s.colour); return; }
  const c = Math.cos(s.turn), q = Math.sin(s.turn), rim = s.points.map(([x, y]) => [x * c - y * q, x * q + y * c]), face = rim.map(([x, y]) => [x * 0.76, y * 0.76]), n = rim.length, trace = (list) => { pen.beginPath(); for (const p of list) pen.lineTo(p[0], p[1]); pen.closePath(); };
  pen.save(); pen.translate(s.x, s.y); pen.globalAlpha = 1; pen.lineJoin = "round"; pen.fillStyle = pen.strokeStyle = s.colour; pen.lineWidth = tall * 0.008; trace(rim); pen.fill(); pen.stroke();
  for (let i = 0; i < n; i++) {
    const a = rim[i], b = rim[(i + 1) % n], long = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; let nx = (b[1] - a[1]) / long, ny = (a[0] - b[0]) / long; if (nx * (a[0] + b[0]) + ny * (a[1] + b[1]) < 0) { nx = -nx; ny = -ny; }
    const lit = -0.55 * nx - 0.83 * ny; pen.fillStyle = lit > 0 ? `rgb(255 255 255 / ${(lit * 0.42).toFixed(2)})` : `rgb(10 8 24 / ${(-lit * 0.5).toFixed(2)})`; trace([a, b, face[(i + 1) % n], face[i]]); pen.fill();
  }
  let reach = 0; for (const [x, y] of rim) reach = Math.max(reach, Math.hypot(x, y));
  trace(face); pen.clip(); pen.drawImage(light(), -reach, -reach, reach * 2, reach * 2); if (s.hot > 0.02) { pen.globalAlpha = s.hot * 0.5; pen.fillStyle = "#fff"; pen.fillRect(-reach, -reach, reach * 2, reach * 2); }
  pen.restore();
}

/** Slice what is thrown up. The pieces can be sliced again. It plays by itself until somebody slices a whole shape: then the game begins, with three lives, bombs, and now and then a whole bunch at once. */
function sliceToy(w, tall) {
  const pull = tall * 0.75, bits = sparks(), cuts = [], best = scores("slice"), GRACE = 4; let all = [], wait = 0.2, before = null, idle = 0.8, mine = false, score = 0, lives = 3, over = 0, clock = 0, away = 0, finger = false, row = 0, rowAge = 9, notes = [], shake = 0, why = "";
  const area = (p) => { let a = 0, x = 0, y = 0; p.forEach(([x1, y1], i) => { const [x2, y2] = p[(i + 1) % p.length], c = x1 * y2 - x2 * y1; a += c; x += (x1 + x2) * c; y += (y1 + y2) * c; }); return { a: Math.abs(a / 2), x: x / (3 * a), y: y / (3 * a) }; };
  const world = (s) => { const c = Math.cos(s.turn), q = Math.sin(s.turn); return s.points.map(([x, y]) => [s.x + x * c - y * q, s.y + x * q + y * c]); };
  const say = (x, y, text, colour = "#f3c969", big = false) => notes.push({ big, x: Math.max(-w * 0.4, Math.min(w * 0.4, x)), y: Math.max(-tall * 0.36, Math.min(tall * 0.42, y)), text, colour, age: 0 });
  function toss(bomb = false) { const r = tall * (bomb ? 0.075 : between(0.09, 0.14)), n = bomb ? 24 : any([4, 5, 6, 8, 24, 24]), up = Math.sqrt(2 * pull * tall * between(0.65, 0.9)), x = between(-0.36, 0.36) * w; all.push({ points: Array.from({ length: n }, (_, i) => { const a = i / n * 6.2832; return [Math.cos(a) * r, Math.sin(a) * r * (n === 24 ? 1 : 1.05)]; }), r, bomb, game: mine, x, y: tall / 2 + r, vx: -x * 0.22, vy: -up, turn: between(0, 6), spin: between(-2.4, 2.4), colour: any(COLOURS), whole: true, hot: 0 }); }
  /** The next throw of a game: faster with time, bombs in between, and sometimes many at once. */
  function serve() {
    const bombs = () => all.filter((s) => s.bomb).length, risk = clock < 5 ? 0 : Math.min(0.4, 0.14 + clock / 250);
    if (clock > 7 && Math.random() < 0.17) { for (let k = Math.floor(between(4, Math.min(8.9, 5.5 + clock / 25))); k > 0; k--) toss(); if (Math.random() < risk * 1.6) toss(true); sfx.whoosh(0.7); wait = 2.3; return; }
    toss(); if (Math.random() < Math.min(0.45, clock / 120)) toss(); if (bombs() < 2 && Math.random() < risk) toss(true); wait = between(0.6, 1.3) * Math.max(0.5, 1 - clock / 120);
  }
  function begin() { mine = true; score = row = clock = 0; lives = 3; wait = 0.7; sfx.tock(5, 0.3); }
  function end(text) { mine = false; over = 0.01; why = text; row = 0; }
  /** Cuts everything between two points. Says how many whole shapes that hit. */
  function cut(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); let hit = 0; if (far < 1) return hit; const nx = -dy / far, ny = dx / far, out = [];
    for (const s of all) {
      if (s.bomb) { out.push(s); continue; }
      const shape = world(s), side = shape.map(([x, y]) => (x - a.x) * nx + (y - a.y) * ny), along = (s.x - a.x) * dx / far + (s.y - a.y) * dy / far, reach = Math.max(...s.points.map(([x, y]) => Math.hypot(x, y)));
      if (s.hot > 0.75 || along < -reach * 0.3 || along > far + reach * 0.3 || Math.min(...side) > -reach * 0.12 || Math.max(...side) < reach * 0.12) { out.push(s); continue; }
      if (s.whole) hit++;
      const halves = [[], []], mark = []; shape.forEach((p, i) => { const k = (i + 1) % shape.length, q = shape[k]; halves[side[i] > 0 ? 0 : 1].push(p); if (side[i] > 0 !== side[k] > 0) { const t = side[i] / (side[i] - side[k]), m = [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]; halves[0].push(m); halves[1].push(m); mark.push(m); } });
      halves.forEach((half, k) => { if (half.length < 3) return; const c = area(half), sign = k ? -1 : 1; if (c.a < (tall * 0.018) ** 2) return; out.push({ ...s, points: half.map(([x, y]) => [x - c.x, y - c.y]), x: c.x, y: c.y, turn: 0, vx: s.vx + nx * sign * tall * 0.13, vy: s.vy + ny * sign * tall * 0.13 - tall * 0.05, spin: s.spin * 0.5 + sign * between(0.4, 2), whole: false, hot: 1 }); });
      if (mark.length > 1) sfx.slash(0.4); if (mark.length > 1) for (let k = 0; k < 5; k++) bits.add(mark[0][0] + (mark[1][0] - mark[0][0]) * k / 4, mark[0][1] + (mark[1][1] - mark[0][1]) * k / 4, s.colour, 4, tall * 0.4, tall * 0.011);
    }
    all = [...out.filter((s) => s.whole), ...out.filter((s) => !s.whole).slice(-70)];
    return hit;
  }
  /** The person's own cut: this one counts. */
  function swipe(a, b) {
    const dx = b.x - a.x, dy = b.y - a.y, long = dx * dx + dy * dy || 1, near = (s) => { const t = Math.max(0, Math.min(1, ((s.x - a.x) * dx + (s.y - a.y) * dy) / long)); return Math.hypot(a.x + dx * t - s.x, a.y + dy * t - s.y); };
    const hit = cut(a, b); if (hit) { if (!mine) begin(); score += hit; row += hit; rowAge = 0; best.offer(score); }
    const bomb = mine && all.find((s) => s.bomb && near(s) < s.r * 0.85); if (!bomb) return;
    all = all.filter((s) => s !== bomb); lives--;
    sfx.boom(1); shake = 1; for (const c of ["#ffd166", "#f0a37f", "#d8412f", "#fff"]) bits.add(bomb.x, bomb.y, c, 26, tall * 1.1, tall * 0.014); row = 0; if (lives <= 0) { all = all.filter((s) => !s.bomb); end("That was a bomb"); } else say(bomb.x, bomb.y, "Boom!", "#ff7a5c", true);
  }
  const heart = (pen, x, y, r) => { pen.beginPath(); pen.moveTo(x, y + r); pen.bezierCurveTo(x - r * 2, y - r * 0.4, x - r * 0.85, y - r * 1.6, x, y - r * 0.5); pen.bezierCurveTo(x + r * 0.85, y - r * 1.6, x + r * 2, y - r * 0.4, x, y + r); pen.fill(); };
  const write = (pen, text, x, y, size, align = "center", weight = 600) => { pen.font = `${weight} ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillText(text, x, y); };
  /** The words of the game: a broad pen, leaning the way a cut goes, with a dark edge so that they read on every colour. */
  const shout = (pen, text, x, y, size, colour, align = "center", lean = -0.07) => { pen.save(); pen.translate(x, y); pen.rotate(lean); pen.font = `italic 700 ${size}px "Sitka Display", ui-serif, "New York", Constantia, Georgia, serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.lineJoin = "round"; pen.strokeStyle = "#17161b"; pen.lineWidth = size * 0.16; pen.strokeText(text, 0, 0); pen.fillStyle = colour; pen.fillText(text, 0, 0); pen.restore(); };
  /** The last score, cut in two: both halves slide apart along the cut. */
  function cutScore(pen, text, size, apart) {
    for (const side of [-1, 1]) { pen.save(); pen.translate(side * apart * 0.9, side * apart * 0.35); pen.beginPath(); pen.moveTo(-w, w * 0.09); pen.lineTo(w, -w * 0.09); pen.lineTo(w, side * tall); pen.lineTo(-w, side * tall); pen.closePath(); pen.clip(); shout(pen, text, 0, 0, size, "#f3c969", "center", -0.05); pen.restore(); }
  }
  return {
    now: () => ({ mine, score, lives, over, shapes: all.filter((s) => s.whole).map((s) => ({ x: s.x, y: s.y, r: s.r, bomb: s.bomb })) }),
    frame(pen, dt, { mouse }) {
      if (mouse) { away = 0; finger = Boolean(mouse.touch); } else away += dt;
      const pause = mine && !mouse && !finger && away < GRACE;      // the mouse is gone for a moment: nothing new comes, and nothing is lost
      if (mine) clock += dt; if (over && (over += dt) > 3) over = 0; shake *= Math.exp(-dt * 5);
      if (!pause && !over && (wait -= dt) < 0) { if (mine) serve(); else { wait = between(0.35, 1.1); toss(); } }
      if (mouse) { if (before && !over && Math.hypot(mouse.x - before.x, mouse.y - before.y) > tall * 0.012) { swipe(before, mouse); cuts.push({ a: before, b: mouse, life: 1 }); } before = mouse; }
      else { before = null; if (!mine && !over && (idle -= dt) < 0) { const target = any(all.filter((s) => s.y < tall * 0.12)); if (target) { const a = between(0, 6.28), l = tall * 0.24, from = { x: target.x - Math.cos(a) * l, y: target.y - Math.sin(a) * l }, to = { x: target.x + Math.cos(a) * l, y: target.y + Math.sin(a) * l }; cut(from, to); cuts.push({ a: from, b: to, life: 1 }); idle = between(0.12, 0.5); } } }
      if ((rowAge += dt) > 0.32 && row) { if (row > 2 && mine) { score += row; best.offer(score); say(before?.x ?? 0, (before?.y ?? 0) - tall * 0.08, `${row} in one cut! +${row}`, "#f3c969", true); for (let k = 0; k < 3; k++) sfx.chime(5 + k * 2, 0.26, k * 0.05); } row = 0; }
      all = all.filter((s) => {
        if (mine && s.whole && s.game && !s.bomb && s.vy > 0 && s.y > tall / 2 + s.r) { if (!pause) { lives--; say(s.x, tall * 0.42, "Missed", "#ff7a5c"); sfx.thud(0.5); if (lives <= 0) { sfx.boom(0.5); end("No lives left"); } } return false; }
        return s.y < tall * 0.8;
      });
      pen.save(); if (shake > 0.02) pen.translate(between(-1, 1) * shake * tall * 0.02, between(-1, 1) * shake * tall * 0.02);
      for (const s of all) {
        s.vy += pull * dt; s.x += s.vx * dt; s.y += s.vy * dt; s.turn += s.spin * dt; s.hot *= Math.exp(-dt * 6);
        if (s.bomb) { const r = s.r; pen.save(); pen.translate(s.x, s.y); pen.rotate(s.turn * 0.4); pen.globalAlpha = 1; pen.strokeStyle = "#b08a5a"; pen.lineCap = "round"; pen.lineWidth = r * 0.14; pen.beginPath(); pen.moveTo(0, -r); pen.quadraticCurveTo(r * 0.1, -r * 1.5, r * 0.55, -r * 1.5); pen.stroke(); ball(pen, 0, 0, r, "#3a3d48"); pen.strokeStyle = "#e8584a"; pen.lineWidth = r * 0.12; pen.beginPath(); pen.arc(0, 0, r, 0, 6.2832); pen.stroke(); pen.lineWidth = r * 0.2; pen.beginPath(); for (const k of [-1, 1]) { pen.moveTo(-r * 0.36 * k, -r * 0.36); pen.lineTo(r * 0.36 * k, r * 0.36); } pen.stroke(); pen.fillStyle = "#ffd166"; disc(pen, r * 0.55, -r * 1.5, r * between(0.14, 0.27)); pen.restore(); continue; }
        solid(pen, s, tall);
      }
      for (let i = cuts.length - 1; i >= 0; i--) { const c = cuts[i]; if ((c.life -= dt * 5) <= 0) { cuts.splice(i, 1); continue; } pen.globalAlpha = c.life; pen.strokeStyle = "#f0a37f"; pen.lineCap = "round"; pen.lineWidth = tall * 0.022 * c.life; pen.beginPath(); pen.moveTo(c.a.x, c.a.y); pen.lineTo(c.b.x, c.b.y); pen.stroke(); pen.strokeStyle = "#fff"; pen.lineWidth *= 0.4; pen.stroke(); }
      pen.globalAlpha = 1; bits.draw(pen, dt); pen.restore();
      notes = notes.filter((n) => (n.age += dt) < 1.1); for (const n of notes) { pen.globalAlpha = Math.min(1, (1.1 - n.age) * 3); const pop = 1 + 0.5 * Math.exp(-n.age * 16); shout(pen, n.text, n.x, n.y - n.age * tall * 0.05, tall * (n.big ? 0.085 : 0.06) * pop, n.colour); }
      const left = -w / 2 + tall * 0.05, top = -tall / 2 + tall * 0.075;
      if (mine) { pen.globalAlpha = 0.9; shout(pen, String(score), left, top, tall * 0.11, "#f6efdf", "left", 0); if (best.best > score) { pen.globalAlpha = 0.75; shout(pen, `best ${best.best}`, left, top + tall * 0.08, tall * 0.045, "#c9bfa8", "left", 0); } pen.fillStyle = "#e8584a"; for (let k = 0; k < 3; k++) { pen.globalAlpha = k < lives ? 1 : 0.22; heart(pen, w / 2 - tall * (0.06 + k * 0.062), top, tall * 0.021); } }
      else if (over) { pen.globalAlpha = Math.min(1, (3 - over) * 3, over * 5); cutScore(pen, `${score} ${score === 1 ? "point" : "points"}`, tall * 0.19, tall * 0.011 * Math.min(1, over * 5)); shout(pen, why, 0, -tall * 0.17, tall * 0.055, "#ff7a5c"); shout(pen, score >= best.best ? "Your best so far" : `Your best is ${best.best}`, 0, tall * 0.17, tall * 0.055, "#f6efdf"); }
      else if (mouse) { pen.globalAlpha = 0.6; pen.fillStyle = "#858b92"; write(pen, "Slice one to start your own game", 0, top, tall * 0.036); }
      pen.globalAlpha = 1;
    },
    poke() { if (mine || over) return; sfx.whoosh(); for (let i = 0; i < 3; i++) toss(); },
  };
}

/** Gears that turn each other. */
function gearToy(w, tall) {
  const m = Math.min(tall * 0.0125, w * 0.016), gears = [], bits = sparks(); let angle = 0, speed = 0.8, before = null;
  const make = (teeth, x, y, parent, way) => { const r = m * teeth, shape = new Path2D(); for (let i = 0; i < teeth; i++) { const a = i / teeth * 6.2832, half = 1.5708 / teeth; for (const [off, out] of [[-1.35, -1.15], [-0.62, 0.95], [0.62, 0.95], [1.35, -1.15]]) shape.lineTo(Math.cos(a + off * half) * (r + out * m), Math.sin(a + off * half) * (r + out * m)); } shape.closePath(); const holes = Math.max(3, Math.round(teeth / 5)); if (teeth > 11) for (let i = 0; i < holes; i++) { const a = i / holes * 6.2832, hx = Math.cos(a) * r * 0.58, hy = Math.sin(a) * r * 0.58, hr = Math.min(r * 0.2, r * 1.3 / holes); shape.moveTo(hx + hr, hy); shape.arc(hx, hy, hr, 0, 6.2832, true); } 
    const side = Math.ceil(2 * (r + m * 1.5)), sheet = document.createElement("canvas"), q = sheet.getContext("2d"); sheet.width = sheet.height = side * 1.25; q.scale(1.25, 1.25); q.translate(side / 2, side / 2); q.fillStyle = COLOURS[gears.length % COLOURS.length]; q.fill(shape); q.strokeStyle = "#0004"; q.lineWidth = m * 0.25; q.stroke(shape); q.fillStyle = "#0003"; disc(q, 0, 0, r * 0.26); q.fillStyle = "#fff9"; disc(q, 0, 0, m * 0.9);      // drawn once and then only turned: 26 of these shapes at every picture cost 7% of the graphics chip
    gears.push({ teeth, x, y, r, parent, way, a: 0, sheet, side }); };
  make(20, between(-0.1, 0.1) * w, between(-0.1, 0.1) * tall, null, 0);
  for (let tries = 0; tries < 900 && gears.length < 26; tries++) { const p = any(gears), teeth = any([9, 11, 12, 14, 16, 18, 22, 26]), way = between(0, 6.2832), d = m * (p.teeth + teeth), x = p.x + Math.cos(way) * d, y = p.y + Math.sin(way) * d, r = m * teeth; if (Math.abs(x) + r + m * 1.3 > w * 0.49 || Math.abs(y) + r + m * 1.3 > tall * 0.49 || gears.some((g) => g !== p && Math.hypot(g.x - x, g.y - y) < g.r + r + m * 2.6)) continue; make(teeth, x, y, p, way); }
  return {
    frame(pen, dt, { mouse }) {
      if (mouse?.down && before) { const g = gears.find((q) => Math.hypot(q.x - mouse.x, q.y - mouse.y) < q.r + m); if (g) { const ax = mouse.x - g.x, ay = mouse.y - g.y, turn = (ax * (mouse.y - before.y) - ay * (mouse.x - before.x)) / Math.max(g.r * g.r * 0.1, ax * ax + ay * ay) / dt; speed += (turn / g.rate - speed) * Math.min(1, dt * 10); } }
      else speed += (Math.sign(speed || 1) * 0.8 - speed) * dt * 0.22;
      speed = Math.max(-14, Math.min(14, speed)); before = mouse; const tooth = Math.floor(angle * 20 / 6.2832); angle += speed * dt; if (tooth !== Math.floor(angle * 20 / 6.2832)) sfx.tick(tooth % 4 ? 0 : 2, 0.12 + Math.min(0.2, Math.abs(speed) * 0.02));
      for (const g of gears) { if (!g.parent) { g.a = angle; g.rate = 1; } else { g.a = g.way + Math.PI + (g.parent.teeth * (g.way - g.parent.a) - Math.PI) / g.teeth; g.rate = -g.parent.rate * g.parent.teeth / g.teeth; if (Math.random() < (Math.abs(speed) - 4) * dt * 0.5) bits.add(g.x - Math.cos(g.way) * g.r, g.y - Math.sin(g.way) * g.r, "#ffd166", 3, tall * 0.4, tall * 0.006); }
        pen.save(); pen.translate(g.x, g.y); pen.rotate(g.a); pen.drawImage(g.sheet, -g.side / 2, -g.side / 2, g.side, g.side); pen.restore(); }
      bits.draw(pen, dt);
    },
    poke() { sfx.clack(0.5); speed += Math.sign(speed || 1) * 2.5; },
  };
}

/** Balls of the same size melt together into a bigger one. */
function mergeToy(w, tall) {
  const box = Math.min(w * 0.92, tall * 1.25), floor = tall * 0.47, sizes = Array.from({ length: 9 }, (_, i) => tall * (0.026 + 0.0125 * i + 0.0009 * i * i)), bits = sparks(), rings = [], pull = tall * 2.2; let all = [], wait = 0, age = 0, next = 1, party = 0, mine = false, score = 0; const best = scores("merge");
  const drop = (x) => { all.push({ x: Math.max(-box / 2 + sizes[next], Math.min(box / 2 - sizes[next], x)), y: -tall * 0.42, px: 0, py: 0, vx: 0, vy: 0, k: next, grow: 0.3, new: 0 }); next = Math.floor(Math.random() ** 1.4 * 4); wait = between(0.35, 0.65); };
  const boom = (b) => { sfx.bloop(12 - b.k, 0.45); rings.push({ x: b.x, y: b.y, r: sizes[b.k], life: 1, colour: COLOURS[b.k % 7] }); bits.add(b.x, b.y, COLOURS[b.k % 7], 6 + b.k * 3, tall * (0.3 + b.k * 0.05), tall * 0.01); };
  return {
    frame(pen, dt, { mouse }) {
      age += dt; wait -= dt; const aim = mouse ? mouse.x : mine ? 0 : Math.sin(age * 1.1) * box * 0.42 * Math.sin(age * 0.37 + 1); if (wait < 0 && party <= 0 && !mine) drop(aim);
      const steps = 4, h = dt / steps;
      for (let s = 0; s < steps; s++) {
        for (const b of all) { b.vy += pull * h; b.px = b.x; b.py = b.y; b.x += b.vx * h; b.y += b.vy * h; }
        for (let it = 0; it < 3; it++) {
          for (let i = 0; i < all.length; i++) for (let k = i + 1; k < all.length; k++) { const a = all[i], b = all[k]; if (a.gone || b.gone) continue; const ra = sizes[a.k] * a.grow, rb = sizes[b.k] * b.grow, dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy, near = ra + rb; if (d2 >= near * near) continue; if (a.k === b.k && a.grow > 0.75 && b.grow > 0.75) { b.gone = true; score += a.k === 8 ? 100 : a.k + 1; if (mine) best.offer(score); a.x = a.px = (a.x + b.x) / 2; a.y = a.py = (a.y + b.y) / 2; a.vx = a.vy = 0; if (a.k === 8) { a.gone = true; sfx.party(); for (let c = 0; c < 6; c++) bits.add(a.x, a.y, any(COLOURS), 24, tall); rings.push({ x: a.x, y: a.y, r: sizes[8], life: 1, colour: "#ffd166" }); } else { a.k++; a.grow = 0.72; boom(a); } continue; } const far = Math.sqrt(d2) || 1, ma = ra * ra, mb = rb * rb, push = (near - far) / far * 0.8 / (ma + mb); a.x -= dx * push * mb; a.y -= dy * push * mb; b.x += dx * push * ma; b.y += dy * push * ma; }
          all = all.filter((b) => !b.gone); for (const b of all) { const r = sizes[b.k] * b.grow; b.x = Math.max(-box / 2 + r, Math.min(box / 2 - r, b.x)); b.y = Math.min(floor - r, b.y); }
        }
        for (const b of all) { b.vx = (b.x - b.px) / h * 0.995; b.vy = (b.y - b.py) / h * 0.998; const most = tall * 2, v = Math.hypot(b.vx, b.vy); if (v > most) { b.vx *= most / v; b.vy *= most / v; } }
      }
      for (const b of all) { b.grow += (1 - b.grow) * Math.min(1, dt * 9); b.new = b.y < -tall * 0.27 && Math.abs(b.vy) < tall * 0.3 ? b.new + dt : 0; }
      if (party <= 0 && all.some((b) => b.new > 1)) party = 0.05;
      if (party > 0) { party += dt; if (party > 0.09) { party = 0.05; const b = all.pop(); if (b) boom(b); else { party = score = 0; mine = false; } } }
      pen.strokeStyle = "#858b92"; pen.globalAlpha = 0.5; pen.lineWidth = Math.max(2, tall * 0.008); pen.lineJoin = "round"; pen.beginPath(); pen.moveTo(-box / 2 - 2, -tall * 0.28); pen.lineTo(-box / 2 - 2, floor + 2); pen.lineTo(box / 2 + 2, floor + 2); pen.lineTo(box / 2 + 2, -tall * 0.28); pen.stroke();
      if (party <= 0) { pen.fillStyle = COLOURS[next % 7]; pen.globalAlpha = 0.6; disc(pen, Math.max(-box / 2 + sizes[next], Math.min(box / 2 - sizes[next], aim)), -tall * 0.44, sizes[next]); }
      for (const b of all) { const r = sizes[b.k] * b.grow; pen.globalAlpha = 1; pen.fillStyle = COLOURS[b.k % 7]; disc(pen, b.x, b.y, r); pen.fillStyle = "#1c1f24"; for (const s of [-1, 1]) disc(pen, b.x + s * r * 0.3, b.y - r * 0.05, r * 0.09); pen.strokeStyle = "#1c1f24"; pen.lineWidth = r * 0.07; pen.lineCap = "round"; pen.beginPath(); pen.arc(b.x, b.y + r * 0.08, r * (b.grow < 0.93 ? 0.24 : 0.16), 0.3, 2.84); pen.stroke(); pen.fillStyle = "#fff"; pen.globalAlpha = 0.35; disc(pen, b.x - r * 0.42, b.y - r * 0.48, r * 0.16); }
      for (let i = rings.length - 1; i >= 0; i--) { const g = rings[i]; if ((g.life -= dt * 2.6) <= 0) { rings.splice(i, 1); continue; } pen.globalAlpha = g.life * 0.7; pen.strokeStyle = g.colour; pen.lineWidth = tall * 0.02 * g.life; pen.beginPath(); pen.arc(g.x, g.y, g.r * (2 - g.life), 0, 6.2832); pen.stroke(); }
      if (mine || mouse) { pen.globalAlpha = 0.6; pen.fillStyle = "#858b92"; pen.textAlign = "left"; pen.textBaseline = "top"; pen.font = `600 ${tall * 0.036}px "Segoe UI", sans-serif`; pen.fillText(mine ? `${score} ${score === 1 ? "point" : "points"}${best.best > score ? ` · your best ${best.best}` : ""}` : "Click to play your own game", -box / 2, -tall * 0.49); }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    now: () => ({ mine, score, balls: all.length }),
    poke(x) { if (!mine) { mine = true; all = []; score = party = 0; wait = 0.3; return; } if (party <= 0 && wait <= 0) { drop(x); wait = 0.3; sfx.tock(6); } },
  };
}

export const SOOTHING = {
  wrap: { name: "Bubble wrap", hint: "Move over the bubbles to pop them. Click to pop a bunch.", make: wrapToy },
  slice: { name: "Slice", hint: "Slice a shape and your game begins. A shape that gets away costs a life, and so does a bomb. You have three.", make: sliceToy },
  merge: { name: "Merge", hint: "Two of the same melt together. Click to play yourself: aim with the mouse, click to drop.", make: mergeToy },
  gears: { name: "Gears", hint: "Drag a gear to spin them all. Click for a push.", make: gearToy },
};
