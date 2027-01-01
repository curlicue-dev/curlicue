// Two portals, a ball that bounces and a cube. What goes in at one comes out at the other, just as fast.
import { ball, disc, scores, sparks } from "./toybox.js";
import { banner } from "./card_toys.js";
import { HALF, HIGH, ROOMS, Room, WIDE } from "./portal_rooms.js";
import { sfx } from "./sound.js";

const PI = Math.PI, clamp = (v, low, high) => Math.max(low, Math.min(high, v)), SERIF = '"Sitka Text", Constantia, Georgia, serif', COLOURS = ["#4aa8ff", "#ff9a3c"], PALE = ["#cfe8ff", "#ffe2bd"], CREAM = "#f3ecdc", GOLD = "#dcc79a";

export function portalToy(w, tall) {
  const U = Math.min(w / (WIDE + 0.3), tall / (HIGH + 0.3)), X = -WIDE * U / 2, Y = -HIGH * U / 2, z = clamp(U * 0.42, 12, 24), bits = sparks(), record = scores("portal");
  let room, number = 0, mine = false, next = 0, both = false, clock = 0, done = 0, solved = 0, best = false, told = 0, last = null, idle = 0, plan = 0, wait = 0, tries = 0, glow = [0, 0], beams = [], again = null, trail = [], walls = null;
  const enter = (n) => { number = n % ROOMS.length; room = new Room(number); next = 0; done = 0; told = 0; plan = 0; wait = 0; tries = 0; beams = []; trail = []; walls = null; best = false; };
  enter(0);
  const at = (x, y) => [X + x * U, Y + y * U], toRoom = (x, y) => [(x - X) / U, (y - Y) / U];
  function shoot(which, x, y) {
    const spot = room.spot(x, y); if (!spot || !room.place(which, spot)) { sfx.tock(-4, 0.25); const near = at(x, y); bits.add(...near, "#8d8a84", 6, U * 2, U * 0.05); return false; }
    return true;
  }
  const calm = () => !room.cube || Math.hypot(room.cube.vx, room.cube.vy) < 0.3;
  /** Nobody there: it shows one way through. */
  function show(dt) {
    wait += dt; const way = ROOMS[number].way, half = plan < 2; if (plan < way.length && wait > (plan % 2 ? 0.7 : 1.3) && (half || (room.open && calm()))) { shoot(plan % 2, ...way[plan]); plan++; wait = 0; }
    if (wait > 14) { if (++tries > 1) enter(number + 1); else { const t = tries; enter(number); tries = t; } }
  }
  function hear() {
    for (const [what, x, y, a, b, kind] of room.news) {
      const [px, py] = at(x, y);
      if (what === "hit") { const loud = clamp(a / 26, 0.05, 0.6); if (b === "ball") sfx.boing(Math.round(a / 4), loud); else sfx.thud(loud); if (a > 7) bits.add(px, py, "#cfc6b4", 4, U * 2.5, U * 0.04); }
      else if (what === "portal") { glow[a] = 1; sfx.whoosh(0.35); sfx.chime(a ? 7 : 4, 0.2, 0.05); bits.add(px, py, COLOURS[a], 22, U * 5, U * 0.07); beams.push({ x: px, y: py, c: COLOURS[a], life: 1 }); }
      else if (what === "through") { const [qx, qy] = at(a, b), from = room.portals[0] && Math.hypot(room.portals[0].x - x, room.portals[0].y - y) < 0.1 ? 0 : 1; glow = [1, 1]; sfx.bloop(kind === "ball" ? 6 : 1, 0.35); bits.add(px, py, COLOURS[from], 7, U * 3, U * 0.06); bits.add(qx, qy, COLOURS[1 - from], 12, U * 4.5, U * 0.06); if (kind === "ball") trail = []; }
      else if (what === "splash") { sfx.splash(0.45); bits.add(px, py, "#9fd06a", 22, U * 5, U * 0.09); }
      else if (what === "again") { sfx.pop(0.7); if (a === "ball") trail = []; }
      else if (what === "open") { sfx.chime(9, 0.3); sfx.thud(0.4); } else if (what === "shut") sfx.thud(0.35);
      else if (what === "won") { done = 0.01; sfx.party(); for (const c of [GOLD, ...COLOURS, CREAM]) bits.add(px, py, c, 16, U * 8, U * 0.09); if (mine) { solved++; best = record.offer(solved); } }
    }
    room.news = [];
  }
  // ------------------------------------------------ the picture
  const plate = (pen, x, y, wide, high, r, colour) => { pen.fillStyle = colour; pen.beginPath(); pen.roundRect(x, y, wide, high, r); pen.fill(); };
  function drawBack(pen) {
    const g = pen.createLinearGradient(0, Y, 0, -Y); g.addColorStop(0, "#39434c"); g.addColorStop(1, "#222a31"); pen.fillStyle = g; pen.fillRect(X, Y, WIDE * U, HIGH * U);
    pen.strokeStyle = "rgb(255 255 255 / .035)"; pen.lineWidth = Math.max(1, U * 0.03); pen.beginPath(); for (let x = 2; x < WIDE; x += 2) { pen.moveTo(X + x * U, Y); pen.lineTo(X + x * U, -Y); } for (let y = 1; y < HIGH; y += 2) { pen.moveTo(X, Y + y * U); pen.lineTo(-X, Y + y * U); } pen.stroke();
    const [ox, oy] = at(...room.from); pen.fillStyle = "#151a1f"; pen.beginPath(); pen.ellipse(ox, oy, U * 0.56, U * 0.56, 0, 0, 7); pen.fill(); pen.strokeStyle = "#70808c"; pen.lineWidth = U * 0.1; pen.stroke();      // where the ball comes out
  }
  function drawWalls(pen) {
    for (let y = 0; y < HIGH; y++) for (let x = 0; x < WIDE; x++) {
      const c = room.map[y][x]; if (c !== "#" && c !== "W") continue; const [px, py] = at(x, y), e = 0.5;
      pen.fillStyle = c === "W" ? "#d9d0bd" : "#4b4741"; pen.fillRect(px - e, py - e, U + e * 2, U + e * 2); const s = U * 0.05;
      if (c === "W") { plate(pen, px + s, py + s, U - s * 2, U - s * 2, U * 0.08, "#f0e8d6"); pen.fillStyle = "rgb(120 100 70 / .1)"; pen.fillRect(px + s, py + U * 0.72, U - s * 2, U * 0.23); } else { plate(pen, px + s, py + s, U - s * 2, U - s * 2, U * 0.06, (x * 7 + y * 3) % 5 ? "#55504a" : "#5d5851"); pen.fillStyle = "rgb(0 0 0 / .14)"; pen.fillRect(px + s, py + U * 0.72, U - s * 2, U * 0.23); }
    }
    pen.lineCap = "butt"; for (let y = 0; y < HIGH; y++) for (let x = 0; x < WIDE; x++) { const c = room.map[y][x]; if (c !== "#" && c !== "W") continue; const [px, py] = at(x, y); for (const [dx, dy] of [[0, -1], [0, 1], [-1, 0], [1, 0]]) { const n = room.map[y + dy]?.[x + dx]; if (n === undefined || n === "#" || n === "W") continue; pen.strokeStyle = c === "W" ? "#fffdf4" : "#2e2b27"; pen.lineWidth = U * 0.09; const ax = px + (dx > 0 ? U : 0), ay = py + (dy > 0 ? U : 0); pen.beginPath(); pen.moveTo(ax, ay); pen.lineTo(dx ? ax : ax + U, dy ? ay : ay + U); pen.stroke(); } }
  }
  function drawThing(pen, t, x, y, turn) {
    const [px, py] = at(x, y), r = t.r * U; if (t.kind === "ball") { ball(pen, px, py, r, "#e4574a"); pen.save(); pen.beginPath(); pen.arc(px, py, r, 0, 7); pen.clip(); pen.translate(px, py); pen.rotate(turn); pen.fillStyle = "rgb(255 240 220 / .75)"; pen.fillRect(-r, -r * 0.14, r * 2, r * 0.28); pen.restore(); return; }
    pen.save(); pen.translate(px, py); pen.rotate(turn); plate(pen, -r, -r, r * 2, r * 2, r * 0.28, "#6f6a63"); plate(pen, -r * 0.86, -r * 0.86, r * 1.72, r * 1.72, r * 0.2, "#c9c2b4"); for (const [a, b] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) plate(pen, a * r * 0.68 - r * 0.3, b * r * 0.68 - r * 0.3, r * 0.6, r * 0.6, r * 0.14, "#8b857b");
    pen.fillStyle = "#3d3a36"; disc(pen, 0, 0, r * 0.52); pen.fillStyle = "#b5743a"; pen.beginPath(); pen.ellipse(0, r * 0.08, r * 0.24, r * 0.3, 0, 0, 7); pen.fill(); pen.fillStyle = "#6d4526"; pen.beginPath(); pen.ellipse(0, -r * 0.1, r * 0.3, r * 0.16, 0, 0, 7); pen.fill(); pen.fillRect(-r * 0.04, -r * 0.36, r * 0.08, r * 0.14); pen.restore();      // an acorn on its side
  }
  /** In both places at once while it is on its way through. The walls are painted over it. */
  function drawThings(pen) {
    trail.forEach(([x, y], k) => { pen.globalAlpha = k / trail.length * 0.22; pen.fillStyle = "#ff8d78"; disc(pen, ...at(x, y), room.ball.r * U * (0.35 + 0.6 * k / trail.length)); }); pen.globalAlpha = 1;
    for (const t of [...room.things].reverse()) { drawThing(pen, t, t.x, t.y, t.turn); const [p, q] = room.portals; if (p && q) for (const [a, b] of [[p, q], [q, p]]) { const deep = (t.x - a.x) * a.nx + (t.y - a.y) * a.ny, along = Math.abs(a.nx ? t.y - a.y : t.x - a.x); if (Math.abs(deep) < t.r + 0.05 && along < HALF) { const o = Room.through(a, b, t.x, t.y, 0, 0); drawThing(pen, t, o.x, o.y, t.turn + Math.atan2(b.ny, b.nx) - Math.atan2(-a.ny, -a.nx)); } } }
  }
  function oval(pen, p, k, strong) {
    const [px, py] = at(p.x, p.y), pulse = 1 + Math.sin(clock * 4 + k * 2) * 0.03, grow = Math.min(1, (room.time - p.born) * 6 + 0.2), long = HALF * U * grow * pulse, thin = U * 0.2; pen.save(); pen.translate(px, py); pen.rotate(Math.atan2(p.ny, p.nx));
    const halo = pen.createRadialGradient(0, 0, 0, 0, 0, U * (1.25 + strong * 0.5)); halo.addColorStop(0, `${COLOURS[k]}88`); halo.addColorStop(1, `${COLOURS[k]}00`); pen.fillStyle = halo; pen.beginPath(); pen.arc(0, 0, U * (1.25 + strong * 0.5), -PI / 2, PI / 2); pen.fill();
    pen.fillStyle = room.portals[1 - k] ? "#10151b" : COLOURS[k]; pen.beginPath(); pen.ellipse(0, 0, thin, long, 0, 0, 7); pen.fill(); pen.strokeStyle = COLOURS[k]; pen.lineWidth = U * 0.13; pen.stroke(); pen.strokeStyle = PALE[k]; pen.lineWidth = U * 0.045; pen.stroke();
    pen.fillStyle = PALE[k]; for (let i = 0; i < 5; i++) { const a = clock * (k ? -1.7 : 1.7) + i * PI * 0.4; pen.globalAlpha = 0.8; disc(pen, Math.cos(a) * thin * 1.05, Math.sin(a) * long * 0.98, U * 0.045); } pen.restore();
  }
  function drawRest(pen) {
    for (const [x, y] of room.pools) { const [px, py] = at(x, y), top = py + U * 0.45, wave = (i) => Math.sin(clock * 2 + (x + i) * 1.9) * U * 0.05; pen.fillStyle = "#6f9a3f"; pen.beginPath(); pen.moveTo(px - 0.5, py + U + 1); pen.lineTo(px - 0.5, top + wave(0)); pen.quadraticCurveTo(px + U / 2, top + wave(0.5) * 1.5, px + U + 0.5, top + wave(1)); pen.lineTo(px + U + 0.5, py + U + 1); pen.fill(); pen.strokeStyle = "#c6ea8c"; pen.lineWidth = U * 0.06; pen.beginPath(); pen.moveTo(px, top + wave(0)); pen.quadraticCurveTo(px + U / 2, top + wave(0.5) * 1.5, px + U, top + wave(1)); pen.stroke(); const b = (clock * 0.5 + x * 0.37) % 1; pen.globalAlpha = 1 - b; pen.fillStyle = "#c6ea8c"; disc(pen, px + U * (0.3 + (x * 0.61) % 0.5), py + U * (1 - b * 0.45), U * 0.06); pen.globalAlpha = 1; }
    for (const [x, y] of room.gates) { const [px, py] = at(x, y), flat = room.gates.some(([a, b]) => b === y && Math.abs(a - x) === 1); pen.globalAlpha = room.open ? 0.1 : 0.65 + Math.sin(clock * 5 + x + y) * 0.1; pen.strokeStyle = "#7fe0e6"; pen.lineWidth = U * 0.07; for (const k of [0.3, 0.5, 0.7]) { pen.beginPath(); if (flat) { pen.moveTo(px, py + k * U); pen.lineTo(px + U, py + k * U); } else { pen.moveTo(px + k * U, py); pen.lineTo(px + k * U, py + U); } pen.stroke(); } pen.globalAlpha = 1; }
    if (room.button) { const [px, py] = at(...room.button), down = room.open ? 0.05 : 0.14; plate(pen, px - U * 0.72, py - U * 0.09, U * 1.44, U * 0.12, U * 0.05, "#2e2b27"); plate(pen, px - U * 0.56, py - U * down, U * 1.12, U * 0.12, U * 0.05, room.open ? "#7fd08a" : "#e06a52"); }
    const [rx, ry] = at(...room.ring), lit = done ? Math.min(1, done * 3) : 0, swing = Math.cos(clock * 1.6), halo = pen.createRadialGradient(rx, ry, U * 0.2, rx, ry, U * (1.3 + lit)); halo.addColorStop(0, `rgb(255 214 120 / ${0.28 + lit * 0.5})`); halo.addColorStop(1, "rgb(255 214 120 / 0)"); pen.fillStyle = halo; disc(pen, rx, ry, U * (1.3 + lit));
    for (const [wide, colour] of [[0.2, "#8a6526"], [0.14, "#e9c261"], [0.05, "#fff3cd"]]) { pen.strokeStyle = colour; pen.lineWidth = U * wide; pen.beginPath(); pen.ellipse(rx, ry, U * (0.3 + 0.4 * Math.abs(swing)), U * 0.7, 0, 0, 7); pen.stroke(); }
  }
  return {
    now: () => ({ mine, number, rooms: ROOMS.length, solved, done, open: room.open, portals: room.portals.map((p) => p && [p.x, p.y]), ball: [room.ball.x, room.ball.y], next, spots: ROOMS[number].way.map((s) => at(...s)), best: record.best }),
    frame(pen, dt, { mouse }) {
      clock += dt; if (mouse) { last = mouse; } else last = null; glow = glow.map((g) => Math.max(0, g - dt * 2.5)); told += dt;
      if (!mine && !done) show(dt); else if (mine && (idle += dt) > 150) { mine = false; solved = 0; enter(number); }
      if (!done) { room.run(Math.min(dt, 0.05)); trail.push([room.ball.x, room.ball.y]); if (trail.length > 16) trail.shift(); hear(); } else { done += dt; if (done > (mine ? 2.1 : 1.6)) { enter(number + 1); return this.frame(pen, 0, { mouse }); } }
      drawBack(pen); drawThings(pen); drawWalls(pen); drawRest(pen); room.portals.forEach((p, k) => p && oval(pen, p, k, glow[k]));
      if (mine && !done) {                                       // where a click would put it, and after a long while a tip
        const spot = last && room.spot(...toRoom(last.x, last.y)); const mark = (s, k, alpha) => { const [px, py] = at(s.x, s.y); pen.save(); pen.globalAlpha = alpha; pen.translate(px, py); pen.rotate(Math.atan2(s.ny, s.nx)); pen.strokeStyle = COLOURS[k]; pen.lineWidth = U * 0.08; pen.setLineDash([U * 0.16, U * 0.12]); pen.beginPath(); pen.ellipse(0, 0, U * 0.2, HALF * U, 0, 0, 7); pen.stroke(); pen.restore(); };
        if (spot) mark(spot, next, 0.85); if (told > 45) { const way = ROOMS[number].way, from = way.length > 2 && room.open ? 2 : 0; for (const k of [0, 1]) { const s = room.spot(...way[from + k]); if (s) mark(s, k, 0.3 + 0.3 * Math.sin(clock * 3)); } }
      }
      beams = beams.filter((b) => (b.life -= dt * 4) > 0); for (const b of beams) { pen.globalAlpha = b.life * 0.7; pen.strokeStyle = b.c; pen.lineWidth = U * 0.1; pen.beginPath(); pen.arc(b.x, b.y, U * (1.6 - b.life), 0, 7); pen.stroke(); } pen.globalAlpha = 1; bits.draw(pen, dt);
      pen.textBaseline = "middle"; pen.font = `600 ${z * 0.82}px ${SERIF}`; pen.fillStyle = "rgb(243 236 220 / .8)"; pen.textAlign = "left"; pen.fillText(mine ? `Room ${number + 1} of ${ROOMS.length}` : "Click to play", X + U * 0.25, Y + U * 0.5);
      if (mine) { pen.textAlign = "right"; const text = "Start again", wide = pen.measureText(text).width; pen.fillText(text, -X - U * 0.25, Y + U * 0.5); again = [-X - U * 0.4 - wide, Y + U]; } else again = null;
      if (done) banner(pen, !mine ? "Through the ring" : number === ROOMS.length - 1 ? "All rooms solved!" : best ? `Solved. ${solved} in one go, your best` : "Solved", 0, Y + U * 2.1, z * 1.15, GOLD); else if (told < 3.2) { pen.globalAlpha = Math.min(1, (3.2 - told) * 2); banner(pen, mine && number === 0 ? "Bring the ball into the ring" : room.name, 0, Y + U * 2.1, z, CREAM); pen.globalAlpha = 1; }
    },
    /** The portals take turns, unless somebody uses the right button: then the left one is always blue. */
    poke(x, y) {
      idle = 0; if (!mine) { mine = true; solved = 0; both = false; enter(0); return; } if (done) return;
      if (again && x > again[0] && y < again[1]) { const n = told; enter(number); told = Math.min(n, 44); sfx.tick(2, 0.3); return; }
      if (shoot(next, ...toRoom(x, y)) && !both) next = 1 - next;
    },
    second(x, y) { if (!mine || done) return; idle = 0; both = true; next = 0; shoot(1, ...toRoom(x, y)); },
  };
}
