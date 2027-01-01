// Mini golf: nine small holes. Pull back anywhere and let go. Untouched, it plays by itself: it tries shots in its head, and takes one that ends near the cup.
import { between, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

// space: outside. dot: green. T tee, C cup, s sand, w water, # a block, o a bumper, a b c d: a tile with one corner filled (top left, top right, bottom left, bottom right), g: the lane of a gate that slides
const HOLES = [
  { par: 2, map: ["", "  ............", "  ............", "  .T..........", "  ..........C.", "  ............", "  ............"] },
  { par: 2, map: [" ............b", " .T...........", " .............", "          ....", "          ....", "          ....", "          ....", "          ..C.", "          ...."] },
  { par: 3, map: ["", " a...........b", " .....##......", " .T...##...C..", " .....##......", " .............", " c...........d"] },
  { par: 3, map: [" .....    .....", " .....    .....", " ..T..    ..C..", " .....    .....", " .....    .....", " .....ssss.....", " ..............", " ..............", " c............d"] },
  { par: 3, map: ["", " a............b", " .......g......", " .T.....g...C..", " .......g......", " .......g......", " c............d"] },
  { par: 2, map: [" a...........b", " .............", " .....o.......", " .T.......o.C.", " .....o.......", " .............", " c...........d"] },
  { par: 3, map: [" ...............", " ...............", " .T...wwwww.....", " .....wwwww..C..", " .....wwwww.....", " ...............", " ..............."] },
  { par: 4, map: [" ...........b", " .T..........", " ............", "       ......", " a...........", " ...........d", " ......", " ..........C.", " c..........."] },
  { par: 3, map: [" a...........b", " ..T...g......", " ......g.sss..", " ......g.sCs..", " ......g.sss..", " ....#####....", " c...........d"] },
];
export const COUNT = HOLES.length;
const R = 0.2, CUP = 0.34, TOP = 13, STEP = 1 / 120, SQ = Math.SQRT1_2;
// The way out of a filled corner, and where its slope lies
const SLOPES = { a: [SQ, SQ, 1], b: [-SQ, SQ, 0], c: [SQ, -SQ, 0], d: [-SQ, -SQ, -1] };
const SOLID = new Set([" ", "#"]);

/** One hole, as tiles. Standing up when there is more height than width. */
export function course(n, upright = false) {
  const rows = HOLES[n].map, high = 9, wide = 16, at = (x, y) => rows[y]?.[x] || " ", cols = upright ? high : wide, lines = upright ? wide : high;
  const tiles = Array.from({ length: lines }, (_, y) => Array.from({ length: cols }, (_, x) => { const t = upright ? at(y, x) : at(x, y); return upright && t === "b" ? "c" : upright && t === "c" ? "b" : t; }));
  const find = (sign) => tiles.flatMap((row, y) => row.map((t, x) => (t === sign ? { x: x + 0.5, y: y + 0.5 } : null))).filter(Boolean);
  const lane = find("g"), used = tiles.flatMap((row, y) => row.map((t, x) => (t === " " ? null : [x, y]))).filter(Boolean), xs = used.map((u) => u[0]), ys = used.map((u) => u[1]);
  const gate = lane.length ? { from: lane[0], to: lane.at(-1), upright } : null;
  return { tiles, cols, lines, tee: find("T")[0], cup: find("C")[0], bumps: find("o"), gate, par: HOLES[n].par, box: [Math.min(...xs), Math.min(...ys), Math.max(...xs) + 1, Math.max(...ys) + 1] };
}
/** Where the gate stands at this time. It goes to and fro. */
export const gateAt = (gate, time) => { const k = (1 - Math.cos(time * 1.5)) / 2; return { x: gate.from.x + (gate.to.x - gate.from.x) * k, y: gate.from.y + (gate.to.y - gate.from.y) * k, w: gate.upright ? 0.8 : 0.17, h: gate.upright ? 0.17 : 0.8 }; };

/** One small step of the ball. Answers what happened: "wall", "bump", "in", "wet" or nothing. */
export function roll(c, ball, time, dt = STEP) {
  let said = "";
  ball.x += ball.vx * dt; ball.y += ball.vy * dt;
  const off = (nx, ny, deep, bounce) => { ball.x += nx * deep; ball.y += ny * deep; const into = ball.vx * nx + ball.vy * ny; if (into < 0) { ball.vx -= (1 + bounce) * into * nx; ball.vy -= (1 + bounce) * into * ny; if (into < -0.6) said = bounce > 1 ? "bump" : "wall"; } };
  const box = (x, y, w, h) => { const nx = Math.max(x - w, Math.min(ball.x, x + w)), ny = Math.max(y - h, Math.min(ball.y, y + h)), dx = ball.x - nx, dy = ball.y - ny, far = Math.hypot(dx, dy); if (far < R && far > 1e-6) off(dx / far, dy / far, R - far, 0.78); };
  const tx = Math.floor(ball.x), ty = Math.floor(ball.y);
  for (const [i, j] of NEAR) { if (SOLID.has(c.tiles[ty + j]?.[tx + i] ?? " ")) box(tx + i + 0.5, ty + j + 0.5, 0.5, 0.5); }
  for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) {
    const slope = SLOPES[c.tiles[ty + j]?.[tx + i]]; if (!slope) continue;
    const [nx, ny, k] = slope, lx = ball.x - tx - i, ly = ball.y - ty - j, far = lx * nx + ly * ny - k * SQ, along = lx * -ny + ly * nx, mid = 0.5 * (-ny + nx);
    if (far < R && far > -0.6 && Math.abs(along - mid) < SQ + R * 0.4) off(nx, ny, R - far, 0.78);
  }
  for (const b of c.bumps) { const dx = ball.x - b.x, dy = ball.y - b.y, far = Math.hypot(dx, dy); if (far < R + 0.4 && far > 1e-6) { off(dx / far, dy / far, R + 0.4 - far, 1.15); if (said === "bump") ball.hit = b; } }
  if (c.gate) { const g = gateAt(c.gate, time); box(g.x, g.y, g.w, g.h); }
  const under = c.tiles[Math.floor(ball.y)]?.[Math.floor(ball.x)], fast = Math.hypot(ball.vx, ball.vy), slow = Math.max(0, fast - dt * ((under === "s" ? 13 : 2.3) + fast * 0.35));
  if (fast > TOP * 1.1) { ball.vx *= TOP / fast; ball.vy *= TOP / fast; } else if (fast) { ball.vx *= slow / fast; ball.vy *= slow / fast; }
  if (slow < 0.03) ball.vx = ball.vy = 0;
  if (under === "w") return "wet";
  const dx = c.cup.x - ball.x, dy = c.cup.y - ball.y, far = Math.hypot(dx, dy);
  if (far < CUP) { if (fast < 6.2) { if (far < CUP * 0.75) return "in"; ball.vx += dx * 14 * dt; ball.vy += dy * 14 * dt; } }
  return said;
}
const NEAR = [[0, -1], [0, 1], [-1, 0], [1, 0], [-1, -1], [1, -1], [-1, 1], [1, 1], [0, 0]];

/** How far it still is to the cup from each tile, around the walls. */
export function ways(c) {
  const far = c.tiles.map((row) => row.map(() => Infinity)), open = [[Math.floor(c.cup.x), Math.floor(c.cup.y), 0]], free = (x, y) => { const t = c.tiles[y]?.[x]; return t && !SOLID.has(t) && t !== "w"; };
  while (open.length) {
    open.sort((a, b) => b[2] - a[2]); const [x, y, d] = open.pop(); if (d >= far[y][x]) continue; far[y][x] = d;
    for (const [i, j] of NEAR) if ((i || j) && free(x + i, y + j) && (!i || !j || (free(x + i, y) && free(x, y + j)))) open.push([x + i, y + j, d + Math.hypot(i, j)]);
  }
  return (x, y) => { const d = far[Math.floor(y)]?.[Math.floor(x)] ?? Infinity; return d < 1.6 ? Math.hypot(x - c.cup.x, y - c.cup.y) : d; };
}
/** What becomes of a shot: how far from the cup it ends, and how long it rolls. */
export function shot(c, left, from, angle, hard, time) {
  const ball = { x: from.x, y: from.y, vx: Math.cos(angle) * hard, vy: Math.sin(angle) * hard };
  for (let n = 0; n < 1100; n++) { const said = roll(c, ball, time + n * STEP); if (said === "in") return -1 + n / 4000; if (said === "wet") return 99; if (!ball.vx && !ball.vy) break; }
  return left(ball.x, ball.y) + (c.tiles[Math.floor(ball.y)]?.[Math.floor(ball.x)] === "s" ? 1.5 : 0);
}

export function golfToy(w, tall) {
  const upright = tall > w * 1.15, bits = sparks(), flat = "Segoe UI, sans-serif", head = Math.max(26, tall * 0.085);
  let n = 0, c, left, size, ox, oy, ball, last, strokes, total = 0, pars = 0, time = 0, spare = 0, state, wait, mine = false, idle = 0, pull = null, best, plan, trail, flash = new Map(), words = "", drop = 0;
  function begin(which) {
    n = which; if (!n) total = pars = 0;
    c = course(n, upright); left = ways(c);
    const [x0, y0, x1, y1] = c.box; size = Math.min(w * 0.96 / (x1 - x0), (tall - head) * 0.95 / (y1 - y0)); ox = -size * (x0 + x1) / 2; oy = head / 2 - size * (y0 + y1) / 2;
    ball = { ...c.tee, vx: 0, vy: 0 }; last = { ...c.tee }; strokes = 0; trail = []; drop = 0; words = ""; rest();
  }
  function rest() { state = "aim"; best = null; plan = { tries: 0 }; idle = 0; wait = between(0.5, 0.9); }
  function hit(angle, hard) { last = { x: ball.x, y: ball.y }; ball.vx = Math.cos(angle) * hard; ball.vy = Math.sin(angle) * hard; strokes++; state = "roll"; trail = []; sfx.tock(1.4, 0.25 + hard / TOP * 0.4); }
  /** A few tries in each picture, so that nothing stutters. The gate moves on, so the moment is part of the plan. */
  function think() {
    plan.at ??= time + 1.1;
    const until = performance.now() + 5, straight = Math.atan2(c.cup.y - ball.y, c.cup.x - ball.x);
    for (let k = 0; k < 7 && plan.tries < 260 && performance.now() < until; k++, plan.tries++) {
      const near = best && best.end < 90 && plan.tries > 130, angle = near ? best.angle + between(-0.12, 0.12) : plan.tries % 4 === 0 ? straight + between(-0.06, 0.06) : between(0, 6.2832), hard = near ? Math.min(TOP, Math.max(1.2, best.hard * between(0.85, 1.15))) : between(1.8, TOP);
      const end = shot(c, left, ball, angle, hard, plan.at); if (!best || end < best.end) best = { angle, hard, end };
      if (best.end < -0.7 && plan.tries > 60) plan.tries = 260;
    }
    if (plan.tries >= 260 && !plan.sure) { plan.sure = true; best = { ...best, angle: best.angle + between(-0.035, 0.035), hard: Math.min(TOP, best.hard * between(0.95, 1.05)) }; }      // nobody has a hand that steady
  }
  const aimed = (m) => { const dx = pull.x - m.x, dy = pull.y - m.y, far = Math.hypot(dx, dy); return { angle: Math.atan2(dy, dx), hard: Math.min(TOP, far / size * 3.4), ok: far > size * 0.25 }; };
  function step() {
    time += STEP;
    if (state === "roll") {
      const said = roll(c, ball, time);
      if (said === "wall") sfx.tick(1, Math.min(0.35, Math.hypot(ball.vx, ball.vy) / 20)); else if (said === "bump") { sfx.chime(4 + Math.floor(Math.random() * 4), 0.25); flash.set(ball.hit, 1); }
      else if (said === "wet") { sfx.splash(0.6); strokes++; bits.add(ox + ball.x * size, oy + ball.y * size, "#9fd4f0", 14, size * 2.4); Object.assign(ball, last, { vx: 0, vy: 0 }); rest(); wait = 0.8; }
      else if (said === "in") { state = "in"; drop = 0; wait = 2.1; total += strokes; pars += c.par; const d = strokes - c.par; words = strokes === 1 ? "Hole in one!" : d < -1 ? "Two under par!" : d < 0 ? "One under par" : d === 0 ? "Par" : `${d} over par`; sfx.thud(0.3); sfx.chime(d <= 0 ? 8 : 3, 0.35); if (d <= 0) bits.add(ox + c.cup.x * size, oy + c.cup.y * size, "#eab021", 26, size * 3.4); }
      if (state === "roll" && !ball.vx && !ball.vy) rest();
    } else if (state === "in") { drop = Math.min(1, drop + STEP * 5); if ((wait -= STEP) < 0) { if (n + 1 < COUNT) begin(n + 1); else { state = "card"; wait = 4.5; } } }
    else if (state === "card") { if ((wait -= STEP) < 0) begin(0); }
  }
  begin(0);
  const X = (x) => ox + x * size, Y = (y) => oy + y * size;
  function tile(pen, t, x, y) {
    const slope = SLOPES[t];
    pen.fillStyle = t === "w" ? "#3f86b8" : t === "s" ? "#d9bf85" : (x + y) % 2 ? "#4b9a5c" : "#458f55";
    if (slope) { const q = { a: [[1, 0], [1, 1], [0, 1]], b: [[0, 0], [1, 1], [0, 1]], c: [[0, 0], [1, 0], [1, 1]], d: [[0, 0], [1, 0], [0, 1]] }[t]; pen.beginPath(); q.forEach(([i, j]) => pen.lineTo(X(x + i), Y(y + j))); pen.closePath(); pen.fill(); }
    else pen.fillRect(X(x), Y(y), size + 0.6, size + 0.6);
    if (t === "w") { pen.strokeStyle = "rgba(255,255,255,.28)"; pen.lineWidth = size * 0.045; pen.beginPath(); for (let i = 0; i <= 8; i++) pen.lineTo(X(x + i / 8), Y(y + 0.5 + Math.sin(time * 1.6 + (x + i / 8) * 3.1 + y * 2) * 0.1)); pen.stroke(); }
  }
  function ground(pen) {
    c.tiles.forEach((row, y) => row.forEach((t, x) => { if (!SOLID.has(t)) tile(pen, t, x, y); }));
    pen.strokeStyle = "#a9794a"; pen.lineWidth = size * 0.16; pen.lineCap = "round"; pen.beginPath();       // the wooden edge
    const solid = (x, y) => SOLID.has(c.tiles[y]?.[x] ?? " "), line = (a, b, d, e) => { pen.moveTo(X(a), Y(b)); pen.lineTo(X(d), Y(e)); };
    c.tiles.forEach((row, y) => row.forEach((t, x) => {
      if (SOLID.has(t)) return;
      if (t === "a" || t === "d") line(x + 1, y, x, y + 1); else if (t === "b" || t === "c") line(x, y, x + 1, y + 1);
      if (solid(x, y - 1) && t !== "a" && t !== "b") line(x, y, x + 1, y); if (solid(x, y + 1) && t !== "c" && t !== "d") line(x, y + 1, x + 1, y + 1);
      if (solid(x - 1, y) && t !== "a" && t !== "c") line(x, y, x, y + 1); if (solid(x + 1, y) && t !== "b" && t !== "d") line(x + 1, y, x + 1, y + 1);
    }));
    pen.stroke();
  }
  const dot = (pen, x, y, r, colour) => { pen.fillStyle = colour; pen.beginPath(); pen.arc(X(x), Y(y), r * size, 0, 6.2832); pen.fill(); };
  return {
    frame(pen, dt, { mouse }) {
      spare = Math.min(0.25, spare + dt * (mouse?.right ? 4 : 1)); while (spare >= STEP) { step(); spare -= STEP; }
      if (state === "aim") {
        if (pull && !mouse?.down) { const a = aimed(pull.to); if (a.ok) hit(a.angle, a.hard); pull = null; }
        else if (pull) pull.to = { x: mouse.x, y: mouse.y };
        if (mine && !pull && (idle += dt) > 40) mine = false;
        if (!mine && !pull) { think(); if (plan.tries >= 260 && time >= plan.at) { if (time - plan.at > 0.06 && c.gate) { plan = { tries: 0 }; best = null; } else hit(best.angle, best.hard); } }
      } else pull = null;
      ground(pen);
      dot(pen, c.tee.x, c.tee.y, 0.1, "rgba(255,255,255,.35)");
      dot(pen, c.cup.x, c.cup.y, CUP, "#16241a"); pen.strokeStyle = "rgba(255,255,255,.5)"; pen.lineWidth = size * 0.04; pen.stroke();
      for (const b of c.bumps) { const f = flash.get(b) || 0; flash.set(b, Math.max(0, f - dt * 4)); dot(pen, b.x, b.y, 0.4 + f * 0.07, "#8d3b30"); dot(pen, b.x, b.y, 0.29 + f * 0.05, f ? "#ffd9a0" : "#e0634f"); }
      if (c.gate) {
        const g = gateAt(c.gate, time); pen.strokeStyle = "rgba(0,0,0,.18)"; pen.lineWidth = size * 0.1; pen.beginPath(); pen.moveTo(X(c.gate.from.x), Y(c.gate.from.y)); pen.lineTo(X(c.gate.to.x), Y(c.gate.to.y)); pen.stroke();
        pen.fillStyle = "#e9d8b4"; pen.beginPath(); pen.roundRect(X(g.x - g.w), Y(g.y - g.h), g.w * 2 * size, g.h * 2 * size, size * 0.1); pen.fill();
      }
      if (state === "roll") { trail.push([ball.x, ball.y]); if (trail.length > 26) trail.shift(); } else if (trail.length) trail.shift();
      trail.forEach(([x, y], i) => { pen.globalAlpha = i / trail.length * 0.28; dot(pen, x, y, R * (0.3 + 0.6 * i / trail.length), "#fff"); }); pen.globalAlpha = 1;
      const showing = pull ? aimed(pull.to) : !mine && state === "aim" && plan.tries >= 260 && best ? { ...best, ok: true } : null;
      if (showing?.ok) {
        const ghost = { x: ball.x, y: ball.y, vx: Math.cos(showing.angle) * showing.hard, vy: Math.sin(showing.angle) * showing.hard };      // the first part of the way, not all of it
        for (let i = 1; i < 46; i++) { if (["in", "wet"].includes(roll(c, ghost, time + i * STEP))) break; if (i % 5 === 0) { pen.globalAlpha = 0.85 * (1 - i / 50); dot(pen, ghost.x, ghost.y, 0.075, "#fff"); } }
        pen.globalAlpha = 1; pen.strokeStyle = showing.hard > TOP * 0.75 ? "#eab021" : "#fff"; pen.lineWidth = size * 0.07; pen.beginPath(); pen.arc(X(ball.x), Y(ball.y), size * 0.42, showing.angle + Math.PI - showing.hard / TOP * 2.6, showing.angle + Math.PI + showing.hard / TOP * 2.6); pen.stroke();
      }
      if (state !== "card") { const k = state === "in" ? 1 - drop * 0.55 : 1, bx = state === "in" ? ball.x + (c.cup.x - ball.x) * drop : ball.x, by = state === "in" ? ball.y + (c.cup.y - ball.y) * drop : ball.y; if (state !== "in") dot(pen, bx + 0.05, by + 0.07, R, "rgba(0,0,0,.25)"); dot(pen, bx, by, R * k, state === "in" ? "#c9cfca" : "#fff"); }
      const fx = X(c.cup.x), fy = Y(c.cup.y), up = state === "aim" || Math.hypot(ball.x - c.cup.x, ball.y - c.cup.y) > 1.3 ? 0 : 0.5;      // the flag goes up when the ball comes close
      pen.globalAlpha = up ? 0.35 : 1; pen.strokeStyle = "#f3efe4"; pen.lineWidth = Math.max(1.2, size * 0.055); pen.beginPath(); pen.moveTo(fx, fy - up * size); pen.lineTo(fx, fy - size * (1.5 + up)); pen.stroke();
      pen.fillStyle = "#d8412f"; pen.beginPath(); pen.moveTo(fx, fy - size * (1.5 + up)); pen.quadraticCurveTo(fx + size * 0.4, fy - size * (1.45 + up) + Math.sin(time * 3) * size * 0.07, fx + size * 0.72, fy - size * (1.27 + up)); pen.lineTo(fx, fy - size * (1.02 + up)); pen.fill(); pen.globalAlpha = 1;
      bits.draw(pen, dt);
      const say = (text, x, y, big, side = "center", faint = 1) => { pen.globalAlpha = faint; pen.textAlign = side; pen.textBaseline = "middle"; pen.font = `600 ${big}px "${flat}`.replace('"Segoe UI,', '"Segoe UI",'); pen.fillStyle = "#fff"; pen.fillText(text, x, y); pen.globalAlpha = 1; };
      const line = -tall / 2 + head * 0.5, big = Math.max(11, Math.min(head * 0.42, w * 0.034)), sum = total - pars, under = sum === 0 ? "level with par" : sum < 0 ? `${-sum} under par` : `${sum} over par`;
      say(`Hole ${n + 1} of ${COUNT}`, -w * 0.47, line, big, "left"); say(`Par ${c.par} · ${strokes} ${strokes === 1 ? "stroke" : "strokes"}`, 0, line, big, "center", 0.8); if (pars) say(under, w * 0.47, line, big, "right", 0.8);
      if (state === "in" || state === "card") {
        const card = state === "card", text = card ? `${total} strokes, ${under}` : words, size2 = Math.min(tall * 0.085, w * 0.055); pen.font = `600 ${size2}px "Segoe UI", sans-serif`;
        const wide = pen.measureText(text).width + size2 * 1.8; pen.fillStyle = "rgba(20,28,22,.82)"; pen.beginPath(); pen.roundRect(-wide / 2, head / 2 - size2, wide, size2 * 2, size2); pen.fill(); say(text, 0, head / 2, size2);
      }
    },
    poke(x, y) { mine = true; idle = 0; if (state === "aim") pull = { x, y, to: { x, y } }; else if (state === "card") begin(0); },
    now: () => ({ hole: n, state, strokes, mine, total, x: ball.x, y: ball.y, size }),
  };
}
export const GOLF = { golf: { name: "Mini golf", since: "1.51", hint: "Hold the mouse down, pull back and let go. The further you pull, the harder you hit. Nine holes, and it plays by itself until you take over.", make: golfToy } };
