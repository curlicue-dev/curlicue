// Boxes and balls that fall, stack, lean and tumble. Contacts are solved together, many times each step, and remember their force from the step before, so that towers stand still. y goes up.
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

/** A box has hw and hh (half of its size), a ball has r. heavy: 0 is a thing that never moves. */
export function thing(x, y, size, heavy = 1, more = {}) {
  const [hw, hh] = size.length > 1 ? size.map((s) => s / 2) : [0, 0], r = size.length > 1 ? 0 : size[0], area = r ? Math.PI * r * r : hw * hh * 4, m = area * heavy;
  return { x, y, a: 0, vx: 0, vy: 0, w: 0, hw, hh, r, m, im: m ? 1 / m : 0, ii: m ? 1 / (r ? m * r * r / 2 : m * (hw * hw + hh * hh) / 3) : 0, rough: 0.55, reach: r || Math.hypot(hw, hh), ...more };
}
const corners = (b) => { const c = Math.cos(b.a), s = Math.sin(b.a), out = []; for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) out.push([b.x + u * b.hw * c - v * b.hh * s, b.y + u * b.hw * s + v * b.hh * c]); return out; };
/** The side of A that is furthest from B: [how far, which side]. Above 0 they do not touch. */
function gap(A, B) { let best = -1e9, side = 0; for (let i = 0; i < 4; i++) { const p = A[i], q = A[(i + 1) % 4], nx = q[1] - p[1], ny = p[0] - q[0], l = Math.hypot(nx, ny); let low = 1e9; for (const c of B) low = Math.min(low, ((c[0] - p[0]) * nx + (c[1] - p[1]) * ny) / l); if (low > best) { best = low; side = i; } } return [best, side]; }
/** Where two things touch: [x, y, nx, ny, how deep, a name for the spot]. The direction points from a to b. */
export function touch(a, b) {
  if (a.r && b.r) { const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); if (far >= a.r + b.r || !far) return []; const nx = dx / far, ny = dy / far; return [[a.x + nx * a.r, a.y + ny * a.r, nx, ny, a.r + b.r - far, 0]]; }
  if (a.r) return touch(b, a).map(([x, y, nx, ny, deep, id]) => [x, y, -nx, -ny, deep, id]);
  if (b.r) {
    const c = Math.cos(a.a), s = Math.sin(a.a), dx = b.x - a.x, dy = b.y - a.y, u = dx * c + dy * s, v = -dx * s + dy * c, px = clamp(u, -a.hw, a.hw), py = clamp(v, -a.hh, a.hh); let nx = u - px, ny = v - py, far = Math.hypot(nx, ny), deep = b.r - far;
    if (far > b.r) return []; if (far > 1e-9) { nx /= far; ny /= far; } else if (a.hw - Math.abs(u) < a.hh - Math.abs(v)) { nx = Math.sign(u) || 1; ny = 0; deep = b.r + a.hw - Math.abs(u); } else { nx = 0; ny = Math.sign(v) || 1; deep = b.r + a.hh - Math.abs(v); }
    return [[a.x + px * c - py * s, a.y + px * s + py * c, nx * c - ny * s, nx * s + ny * c, deep, 0]];
  }
  const A = corners(a), B = corners(b), [ga, sa] = gap(A, B); if (ga > 0) return []; const [gb, sb] = gap(B, A); if (gb > 0) return [];
  const turned = gb > ga * 0.95 + 0.002, R = turned ? B : A, I = turned ? A : B, side = turned ? sb : sa, p = R[side], q = R[(side + 1) % 4], l = Math.hypot(q[0] - p[0], q[1] - p[1]), tx = (q[0] - p[0]) / l, ty = (q[1] - p[1]) / l, nx = ty, ny = -tx;
  let far = 1e9, k = 0; for (let i = 0; i < 4; i++) { const c = I[i], d = I[(i + 1) % 4], m = Math.hypot(d[0] - c[0], d[1] - c[1]), dot = ((d[1] - c[1]) * nx - (d[0] - c[0]) * ny) / m; if (dot < far) { far = dot; k = i; } }
  let ends = [[...I[k], 0], [...I[(k + 1) % 4], 1]];
  for (const [ox, oy, sx, sy, n] of [[p[0], p[1], -tx, -ty, 2], [q[0], q[1], tx, ty, 4]]) { const [e, f] = ends, de = (e[0] - ox) * sx + (e[1] - oy) * sy, df = (f[0] - ox) * sx + (f[1] - oy) * sy, kept = []; if (de <= 0) kept.push(e); if (df <= 0) kept.push(f); if (de * df < 0) { const t = de / (de - df); kept.push([e[0] + (f[0] - e[0]) * t, e[1] + (f[1] - e[1]) * t, (de > 0 ? e[2] : f[2]) + n]); } if (kept.length < 2) return []; ends = kept; }
  const out = []; for (const [x, y, id] of ends) { const deep = -((x - p[0]) * nx + (y - p[1]) * ny); if (deep >= 0) out.push([x, y, turned ? -nx : nx, turned ? -ny : ny, deep, (turned ? 100 : 0) + side * 10 + id]); } return out;
}

export class Blocks {
  constructor(list = [], pull = 9.8) { this.list = list; this.pull = pull; this.known = new Map(); this.next = 1; for (const b of list) b.id = this.next++; }
  add(b) { b.id = this.next++; this.list.push(b); return b; }
  drop(b) { this.list = this.list.filter((o) => o !== b); }
  /** A copy that can go its own way. */
  copy() { const twin = new Blocks([], this.pull); twin.list = this.list.map((b) => ({ ...b })); twin.known = new Map(this.known); twin.next = this.next; return twin; }
  /** One small step. hits: called with two things that just met, and how hard. */
  step(dt, hits = null) {
    const { list } = this, now = new Map(), all = []; for (const b of list) if (b.im) { b.vy -= this.pull * dt; b.vx *= 1 - 0.02 * dt; b.w *= 1 - 0.25 * dt; }
    for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
      const a = list[i], b = list[j]; if (!(a.im + b.im)) continue; const dx = a.x - b.x, dy = a.y - b.y, far = a.reach + b.reach; if (dx * dx + dy * dy > far * far) continue;
      for (const [x, y, nx, ny, deep, id] of touch(a, b)) {
        const c = { a, b, nx, ny, ax: x - a.x, ay: y - a.y, bx: x - b.x, by: y - b.y, n: 0, t: 0 }, key = `${a.id}.${b.id}.${id}`, was = this.known.get(key), an = c.ax * ny - c.ay * nx, bn = c.bx * ny - c.by * nx, at = -c.ax * nx - c.ay * ny, bt = -c.bx * nx - c.by * ny; c.mn = 1 / (a.im + b.im + a.ii * an * an + b.ii * bn * bn); c.mt = 1 / (a.im + b.im + a.ii * at * at + b.ii * bt * bt); c.mu = Math.sqrt(a.rough * b.rough);
        const vn = (b.vx - b.w * c.by - a.vx + a.w * c.ay) * nx + (b.vy + b.w * c.bx - a.vy - a.w * c.ax) * ny; c.bias = 0.18 / dt * Math.max(0, deep - 0.008); if (vn < -1.2) c.bias = Math.max(c.bias, -vn * Math.max(a.spring || 0.08, b.spring || 0.08)); if (!was && hits && vn < -1) hits(a, b, -vn * c.mn, x, y);
        if (was) { c.n = was[0]; c.t = was[1]; const px = c.n * nx - c.t * ny, py = c.n * ny + c.t * nx; a.vx -= px * a.im; a.vy -= py * a.im; a.w -= (c.ax * py - c.ay * px) * a.ii; b.vx += px * b.im; b.vy += py * b.im; b.w += (c.bx * py - c.by * px) * b.ii; } c.key = key; all.push(c);
      }
    }
    for (let k = 0; k < 12; k++) for (const c of all) {
      const { a, b, nx, ny } = c; let dx = b.vx - b.w * c.by - a.vx + a.w * c.ay, dy = b.vy + b.w * c.bx - a.vy - a.w * c.ax; const n = Math.max(0, c.n + c.mn * (c.bias - dx * nx - dy * ny)); let push = n - c.n; c.n = n; let px = push * nx, py = push * ny; a.vx -= px * a.im; a.vy -= py * a.im; a.w -= (c.ax * py - c.ay * px) * a.ii; b.vx += px * b.im; b.vy += py * b.im; b.w += (c.bx * py - c.by * px) * b.ii;
      dx = b.vx - b.w * c.by - a.vx + a.w * c.ay; dy = b.vy + b.w * c.bx - a.vy - a.w * c.ax; const t = clamp(c.t - c.mt * (dy * nx - dx * ny), -c.mu * c.n, c.mu * c.n); push = t - c.t; c.t = t; px = -push * ny; py = push * nx; a.vx -= px * a.im; a.vy -= py * a.im; a.w -= (c.ax * py - c.ay * px) * a.ii; b.vx += px * b.im; b.vy += py * b.im; b.w += (c.bx * py - c.by * px) * b.ii;
    }
    for (const c of all) now.set(c.key, [c.n, c.t]); this.known = now; for (const b of list) if (b.im) { b.x += b.vx * dt; b.y += b.vy * dt; b.a += b.w * dt; }
  }
}
