// The rooms of the portal game and how things move in them. No page here, so that a test can play them too.
// # dark wall, W light wall (takes a portal), o where the ball comes out, r the ring, c the cube, b a button, g a gate that the button opens, ~ a pool that swallows things. way: one way through, two portals at a time
export const ROOMS = [
  { name: "In here, out there", way: [[3, 8], [15, 4]], map: ["################", "#..o...##......#", "#......##......#", "#......##......W", "#......##....r.W", "#......##......W", "#......##......#", "#......##......#", "##WWW#########W#"] },
  { name: "From above", way: [[3, 8], [11, 1]], map: ["#########WWWW###", "#..o...#.......#", "#......#.......#", "#......#.......#", "#......#.......#", "#......#.......#", "#......#...r...#", "#......#.......#", "##WWWW##########"] },
  { name: "Up the chimney", way: [[2, 8], [12, 8]], map: ["################", "#o....####..r..#", "#.....####.....#", "#.....####.....#", "#.....####.....#", "#.....####.....#", "#.....####.....#", "#.....####.....#", "#WWWW#####WWWW##"] },
  { name: "Over the pool", way: [[2, 4], [15, 4]], map: ["######WWW#######", "#.o............#", "#..............#", "#..............W", "#WWW...........W", "####........r..W", "####......###..#", "####~~~~~~###..#", "################"] },
  { name: "A long fall", way: [[3, 8], [1, 2]], map: ["################", "W..o...........#", "W..............#", "W..............#", "#..............#", "#.........r....#", "#.......########", "#....~~~########", "##WWW###########"] },
  { name: "The cube and the button", way: [[2, 8], [10, 1], [5, 8], [8, 2]], map: ["#########WWW####", "#...o..W....g..#", "#......W....g..#", "#......W....g.r#", "#......W..b.g..#", "#......#########", "#......#########", "#.c....#########", "#WWWWW##########"] },
  { name: "The shaft", way: [[5, 8], [15, 5.5], [2, 8], [12, 8]], map: ["################", "#.o......#.r.###", "#........#...###", "#........#ggg###", "#........#.....W", "#........#.....W", "#........#.....W", "#....c...#...b.#", "#WWWWWW###WWW###"] },
  { name: "Everything at once", way: [[5, 8], [12.5, 6], [2, 8], [1, 3]], map: ["################", "#.o.......#....#", "W.........g....#", "W.........g..r.#", "W.........g....#", "#......####WWW##", "#......#.......#", "#....c.#~~..b..#", "#WWWWWW#########"] },
];
export const WIDE = 16, HIGH = 9, HALF = 1;                      // HALF: half the length of a portal
const PULL = 20, MOST = 23, DT = 1 / 240;
/** One room with its things. */
export class Room {
  constructor(number) {
    const room = ROOMS[number]; this.number = number; this.name = room.name; this.map = room.map.map((r) => [...r]); this.portals = [null, null]; this.news = []; this.time = 0; this.open = false; this.won = false; this.things = []; this.gates = []; this.pools = [];
    this.map.forEach((row, y) => row.forEach((c, x) => { if (c === "o") this.from = [x + 0.5, y + 0.5]; if (c === "r") this.ring = [x + 0.5, y + 0.5]; if (c === "c") this.cubeFrom = [x + 0.5, y + 0.5]; if (c === "b") this.button = [x + 0.5, y + 1]; if (c === "g") this.gates.push([x, y]); if (c === "~") this.pools.push([x, y]); }));
    this.ball = this.thing("ball", this.from, 0.36, 0.93); if (this.cubeFrom) this.cube = this.thing("cube", this.cubeFrom, 0.44, 0.12);
  }
  thing(kind, [x, y], r, bounce) { const t = { kind, x, y, r, bounce, vx: 0, vy: 0, turn: 0, spin: 0, calm: 0, born: 0, stuck: 0 }; this.things.push(t); return t; }
  /** Out of the pipe again, or back to its place. */
  again(t) { const [x, y] = t.kind === "ball" ? this.from : this.cubeFrom; Object.assign(t, { x, y, vx: 0, vy: 0, turn: 0, spin: 0, calm: 0, born: 0, stuck: 0 }); this.news.push(["again", x, y, t.kind]); }
  solid(x, y) { const c = this.map[y]?.[x]; return c === undefined || c === "#" || c === "W" || (c === "g" && !this.open); }
  /** The light wall nearest to a place: where the middle of a portal would be and which way it looks, or null. */
  spot(x, y, reach = 2.2) {
    let best = null;
    for (const [nx, ny] of [[0, -1], [0, 1], [-1, 0], [1, 0]]) for (let j = 0; j < HIGH; j++) for (let i = 0; i < WIDE; i++) {
      const light = (a, b) => this.map[b]?.[a] === "W" && !this.solid(a + nx, b + ny) && this.map[b + ny]?.[a + nx] !== undefined; const [sx, sy] = nx ? [0, 1] : [1, 0]; if (!light(i, j) || light(i - sx, j - sy)) continue;
      let long = 1; while (light(i + sx * long, j + sy * long)) long++; if (long < HALF * 2) continue;
      const level = nx ? i + (nx > 0 ? 1 : 0) : j + (ny > 0 ? 1 : 0), from = (nx ? j : i) + HALF, to = (nx ? j : i) + long - HALF, along = Math.max(from, Math.min(to, nx ? y : x)), px = nx ? level : along, py = nx ? along : level, far = Math.hypot(px - x, py - y);
      if (far < reach && (!best || far < best.far)) best = { x: px, y: py, nx, ny, far };
    }
    return best;
  }
  /** Places a portal. Not on top of the other one: then it moves aside, or stays away. */
  place(which, spot) {
    const other = this.portals[1 - which]; if (!spot) return false; const p = { x: spot.x, y: spot.y, nx: spot.nx, ny: spot.ny, born: this.time };
    if (other && other.nx === p.nx && other.ny === p.ny && Math.hypot(other.x - p.x, other.y - p.y) < HALF * 2) { const s = p.nx ? "y" : "x", side = Math.sign(p[s] - other[s]) || 1, tried = [side, -side].map((d) => this.spot(p.nx ? p.x : other.x + d * HALF * 2, p.nx ? other.y + d * HALF * 2 : p.y, 0.3)).find((q) => q && q.nx === p.nx && q.ny === p.ny && Math.hypot(q.x - other.x, q.y - other.y) > HALF * 2 - 0.01); if (!tried) return false; p.x = tried.x; p.y = tried.y; }
    this.portals[which] = p; this.news.push(["portal", p.x, p.y, which]); return true;
  }
  /** Is this box in a wall? Through an open portal it may go in. */
  blocked(x, y, r) {
    const both = this.portals[0] && this.portals[1];
    for (let j = Math.floor(y - r); j <= Math.floor(y + r - 1e-9); j++) for (let i = Math.floor(x - r); i <= Math.floor(x + r - 1e-9); i++) {
      if (!this.solid(i, j)) continue; const a = Math.max(i, x - r), b = Math.min(i + 1, x + r), c = Math.max(j, y - r), d = Math.min(j + 1, y + r); if (b - a < 1e-7 || d - c < 1e-7) continue;
      if (both && this.portals.some((p) => { const e = 1e-6; return p.nx ? c >= p.y - HALF - e && d <= p.y + HALF + e && (p.nx > 0 ? b <= p.x + e && a > p.x - 1.3 : a >= p.x - e && b < p.x + 1.3) : a >= p.x - HALF - e && b <= p.x + HALF + e && (p.ny > 0 ? d <= p.y + e && c > p.y - 1.3 : c >= p.y - e && d < p.y + 1.3); })) continue;
      return true;
    }
    return false;
  }
  /** Where something that goes in at one portal comes out at the other. */
  static through(p, q, x, y, vx, vy) {
    const deep = (x - p.x) * p.nx + (y - p.y) * p.ny, along = (x - p.x) * -p.ny + (y - p.y) * p.nx, vn = vx * p.nx + vy * p.ny, vt = vx * -p.ny + vy * p.nx;      // in goes out, left stays left as if one walked through a door
    return { x: q.x - q.nx * deep - q.ny * -along, y: q.y - q.ny * deep - q.nx * along, vx: -q.nx * vn + q.ny * vt, vy: -q.ny * vn - q.nx * vt };
  }
  move(t) {
    t.born += DT; t.vy += PULL * DT; const v = Math.hypot(t.vx, t.vy); if (v > MOST) { t.vx *= MOST / v; t.vy *= MOST / v; }
    const hit = (speed) => { if (speed > 1.2) this.news.push(["hit", t.x, t.y, speed, t.kind]); };
    const nx = t.x + t.vx * DT; if (this.blocked(nx, t.y, t.r)) { hit(Math.abs(t.vx)); t.vx *= -t.bounce; } else t.x = nx;
    const ny = t.y + t.vy * DT; if (this.blocked(t.x, ny, t.r)) { const fast = Math.abs(t.vy); hit(fast); t.vy = fast < 0.9 ? 0 : -t.vy * t.bounce; const rub = t.kind === "cube" ? 45 : 0.5; t.vx -= Math.sign(t.vx) * Math.min(Math.abs(t.vx), rub * DT * (1 + fast)); t.spin = t.kind === "cube" ? 0 : t.vx / t.r; } else t.y = ny;
    if (this.blocked(t.x, t.y, t.r)) { t.stuck += DT; const p = [...this.portals.filter(Boolean)].sort((a, b) => Math.hypot(a.x - t.x, a.y - t.y) - Math.hypot(b.x - t.x, b.y - t.y))[0]; if (p) { t.x += p.nx * DT * 6; t.y += p.ny * DT * 6; } if (t.stuck > 0.5) this.again(t); } else t.stuck = 0;
    t.turn += t.spin * DT; if (t.kind === "cube") { const goal = Math.round(t.turn / (Math.PI / 2)) * Math.PI / 2; t.turn += (goal - t.turn) * DT * 9; }
    const [p, q] = this.portals; if (p && q) for (const [a, b] of [[p, q], [q, p]]) {
      const deep = (t.x - a.x) * a.nx + (t.y - a.y) * a.ny, along = Math.abs(a.nx ? t.y - a.y : t.x - a.x); if (deep >= 0 || deep < -1 || along > HALF) continue;
      const out = Room.through(a, b, t.x, t.y, t.vx, t.vy), least = b.ny < 0 ? 4.5 : 1.5, now = out.vx * b.nx + out.vy * b.ny; Object.assign(t, out); if (now < least) { t.vx += b.nx * (least - now); t.vy += b.ny * (least - now); }
      const room = HALF - t.r - 0.01, s = b.nx ? "y" : "x"; t[s] = Math.max(b[s] - room, Math.min(b[s] + room, t[s])); t.turn += Math.atan2(b.ny, b.nx) - Math.atan2(-a.ny, -a.nx); this.news.push(["through", a.x, a.y, b.x, b.y, t.kind]); break;
    }
    if (this.pools.some(([x, y]) => t.x > x && t.x < x + 1 && t.y + t.r > y + 0.45 && t.y < y + 1)) { this.news.push(["splash", t.x, t.y]); this.again(t); }
    if (t.kind === "ball") { t.calm = Math.hypot(t.vx, t.vy) < 1.4 ? t.calm + DT : 0; if (t.calm > 1.2 || t.born > 11 || t.x < -1 || t.y < -1 || t.x > WIDE + 1 || t.y > HIGH + 1) this.again(t); }
  }
  step() {
    this.time += DT; for (const t of this.things) this.move(t); const { ball: b, cube: c } = this;
    if (c) {
      const dx = b.x - c.x, dy = b.y - c.y, near = Math.max(Math.abs(dx), Math.abs(dy)), gap = b.r + c.r; if (near < gap) { const side = Math.abs(dx) > Math.abs(dy), s = side ? "x" : "y", v = side ? "vx" : "vy", way = Math.sign(side ? dx : dy) || 1, rel = (b[v] - c[v]) * way; if (rel < 0) { b[v] -= way * rel * 1.55; c[v] += way * rel * 0.25; if (-rel > 1.5) this.news.push(["hit", b.x, b.y, -rel, "ball"]); } const push = way * (gap - near) * 0.5, old = b[s]; b[s] += push; if (this.blocked(b.x, b.y, b.r)) b[s] = old; }
      const on = Boolean(this.button) && Math.abs(c.x - this.button[0]) < 0.95 && Math.abs(c.y + c.r - this.button[1]) < 0.12; if (on !== this.open) { if (on || !this.things.some((t) => this.gates.some(([x, y]) => t.x + t.r > x && t.x - t.r < x + 1 && t.y + t.r > y && t.y - t.r < y + 1))) { this.open = on; this.news.push([on ? "open" : "shut", ...this.button]); } }
    }
    if (!this.won && b.born > 0.2 && Math.hypot(b.x - this.ring[0], b.y - this.ring[1]) < 1.05) { this.won = true; this.news.push(["won", ...this.ring]); }
  }
  run(seconds) { for (this.rest = (this.rest || 0) + seconds; this.rest > 0; this.rest -= DT) this.step(); }
}
