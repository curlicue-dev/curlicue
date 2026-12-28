// Wonders: real things that hardly anybody has seen up close. How a toy works is told at the top of toys.js.
import { any, between, cells, disc, inked, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

const clamp = (v, low, high) => Math.max(low, Math.min(high, v)), PI = Math.PI;

/** Chladni's plate: sand leaves the places that shake and gathers where the plate is still. The waves are those of a square plate, [n, m, sign]. */
function plateToy(w, tall) {
  const side = Math.min(w, tall) * 0.86, N = 9000, MESH = 64, x = new Float32Array(N), y = new Float32Array(N), rest = new Float32Array(N), glow = cells(MESH, MESH);
  const SHADES = ["#f3dfb2", "#e8c988", "#d9b066", "#fff4d6"];
  const MODES = []; for (let n = 0; n < 9; n++) for (let m = n + 1; m < 10; m++) for (const s of [1, -1]) { const high = n * n + m * m; if (high > 16 && high < 150) MODES.push([n, m, s, high]); } MODES.sort((a, b) => a[3] - b[3]);
  const NOTES = [0, 2, 4, 7, 9];
  const tx = new Float32Array(N), ty = new Float32Array(N);             // the throw that a new note gives each grain
  let mode = MODES[9], since = 0, wave = 0;
  for (let i = 0; i < N; i++) { x[i] = Math.random(); y[i] = Math.random(); rest[i] = (Math.random() + Math.random() + Math.random() - 1.5) * 0.017; }       // rest: how far from the still line this grain lies, so that the sand forms a bank
  const at = ([n, m, s], u, v) => Math.cos(n * PI * u) * Math.cos(m * PI * v) + s * Math.cos(m * PI * u) * Math.cos(n * PI * v);
  function play(next) {
    mode = next; since = 0; for (let i = 0; i < N; i++) { const a = Math.random() * 6.2832, far = Math.random() ** 2 * 0.16; tx[i] = Math.cos(a) * far; ty[i] = Math.sin(a) * far; } const place = MODES.indexOf(next) / MODES.length, k = Math.floor(place * 15);
    sfx.note(52 + 12 * Math.floor(k / 5) + NOTES[k % 5], 0.35);
  }
  const another = () => { let next = mode; while (next === mode) next = MODES[Math.floor(Math.random() * MODES.length)]; return next; };
  return {
    slow: true, dots: 1.7e6,
    frame(pen, dt, { mouse }) {
      since += dt; wave += dt; if (since > 11) play(another());
      const [n, m, s] = mode, loud = clamp(1.25 - since * 0.13, 0.35, 1), pull = 1 - Math.exp(-dt * 1.9 * loud), shake = 0.34 * Math.sqrt(dt) * loud * (since < 0.5 ? 1.5 : 0.62);
      const mx = mouse ? mouse.x / side + 0.5 : -9, my = mouse ? mouse.y / side + 0.5 : -9; let moved = 0;
      for (let i = 0; i < N; i++) {
        let u = x[i], v = y[i];
        const nu = n * PI * u, mu = m * PI * u, nv = n * PI * v, mv = m * PI * v, cnu = Math.cos(nu), cmu = Math.cos(mu), cnv = Math.cos(nv), cmv = Math.cos(mv);
        const f = cnu * cmv + s * cmu * cnv, fu = -n * PI * Math.sin(nu) * cmv - s * m * PI * Math.sin(mu) * cnv, fv = -m * PI * cnu * Math.sin(mv) - s * n * PI * cmu * Math.sin(nv);
        const steep = fu * fu + fv * fv + 6, power = Math.abs(f), hop = shake * Math.min(power, 1) * 0.42 + 0.0004;
        const g = f - rest[i] * Math.sqrt(steep); let du = -g * fu / steep, dv = -g * fv / steep; const far = Math.hypot(du, dv); if (far > 0.07) { du *= 0.07 / far; dv *= 0.07 / far; }
        if (since < 0.45) { const t = dt / 0.45; u += tx[i] * t; v += ty[i] * t; }
        u += du * pull + (Math.random() - 0.5) * hop; v += dv * pull + (Math.random() - 0.5) * hop; moved += far;
        const ax = u - mx, ay = v - my, d2 = ax * ax + ay * ay; if (d2 < 0.0036 && d2 > 0) { const d = Math.sqrt(d2), p = (0.06 - d) / d * 0.5; u += ax * p; v += ay * p; }
        x[i] = clamp(u < 0 ? -u : u > 1 ? 2 - u : u, 0, 1); y[i] = clamp(v < 0 ? -v : v > 1 ? 2 - v : v, 0, 1);
      }
      sfx.hold("sand", clamp(moved / N * 9, 0, 0.35), 3200);
      const swing = Math.sin(wave * 9) * Math.exp(-since * 0.35) * 0.9 + 0.1;                 // the plate itself: light runs over it where it bends
      for (let r = 0, k = 0; r < MESH; r++) for (let c = 0; c < MESH; c++, k += 4) { const f = at(mode, (c + 0.5) / MESH, (r + 0.5) / MESH), a = f * swing; glow.data[k] = 46 + a * 20; glow.data[k + 1] = 56 + a * 26; glow.data[k + 2] = 70 + a * 34; glow.data[k + 3] = 255; }
      const h = side / 2;
      pen.save(); pen.beginPath(); pen.roundRect(-h - 5, -h - 5, side + 10, side + 10, 12); pen.fillStyle = "#6d7683"; pen.fill(); pen.beginPath(); pen.roundRect(-h - 3, -h - 3, side + 6, side + 6, 10); pen.clip(); glow.draw(pen, side + 6, side + 6, true); pen.restore();
      const size = Math.max(1.5, side / 330);
      for (let k = 0; k < 4; k++) { pen.fillStyle = SHADES[k]; for (let i = k; i < N; i += 4) pen.fillRect(x[i] * side - h - size / 2, y[i] * side - h - size / 2, size, size); }
    },
    /** A finger on the plate: from now on it is still there, so only a note fits that has no movement in that spot. */
    poke(px, py) {
      const u = px / side + 0.5, v = py / side + 0.5; if (u < 0 || u > 1 || v < 0 || v > 1) return play(another());
      const fits = MODES.filter((q) => q !== mode).map((q) => [Math.abs(at(q, u, v)), q]).sort((a, b) => a[0] - b[0]).slice(0, 5); play(fits[Math.floor(Math.random() * fits.length)][1]);
    },
  };
}

const POTS = [                                                              // [height from the top, half the width], both as part of the height of the pot
  [[0, 0.17], [0.1, 0.13], [0.2, 0.16], [0.42, 0.36], [0.6, 0.39], [0.82, 0.26], [1, 0.17]],
  [[0, 0.13], [0.16, 0.085], [0.38, 0.1], [0.62, 0.3], [0.8, 0.35], [0.94, 0.26], [1, 0.2]],
  [[0, 0.3], [0.08, 0.27], [0.28, 0.36], [0.52, 0.4], [0.76, 0.31], [0.93, 0.19], [1, 0.21]],
  [[0, 0.24], [0.12, 0.16], [0.3, 0.24], [0.5, 0.27], [0.68, 0.2], [0.86, 0.23], [1, 0.27]],
];
const GLAZES = [["#2f6f8f", "#e9e2d0"], ["#3f7d6b", "#dfe8cf"], ["#8e3b36", "#f0d9b8"], ["#39406e", "#c9d3ee"], ["#d8cfbd", "#4c6d8a"], ["#26272d", "#c9674a"]];
/** Kintsugi: a pot breaks, its pieces come back, and gold holds them together. */
function goldToy(w, tall) {
  const H = Math.min(tall * 0.56, w * 0.6), floor = tall * 0.3, top = floor - H, S = 2, fly = sparks(), shelf = [];
  let pot = null, pieces = [], seams = [], phase = "come", clock = 0, breaks = 0, hits = 0;
  const wide = (shape, v) => { let k = 0; while (k < shape.length - 2 && v > shape[k + 1][0]) k++; const [a, b] = [shape[k], shape[k + 1]], t = clamp((v - a[0]) / (b[0] - a[0]), 0, 1), slope = (i) => { const l = shape[Math.max(0, i - 1)], n = shape[Math.min(shape.length - 1, i + 1)]; return (n[1] - l[1]) / (n[0] - l[0]); }, d = b[0] - a[0], t2 = t * t, t3 = t2 * t; return ((2 * t3 - 3 * t2 + 1) * a[1] + (t3 - 2 * t2 + t) * d * slope(k) + (3 * t2 - 2 * t3) * b[1] + (t3 - t2) * d * slope(k + 1)) * H; };
  function newPot() {
    const shape = any(POTS), [main, second] = any(GLAZES), canvas = document.createElement("canvas"), W = H * 0.88; canvas.width = Math.ceil(W * S); canvas.height = Math.ceil(H * 1.08 * S);
    const pen = canvas.getContext("2d"), out = new Path2D(), lip = wide(shape, 0), flat = lip * 0.2, foot = wide(shape, 1);
    pen.setTransform(S, 0, 0, S, W / 2 * S, H * 0.05 * S);                       // from here on: x from the middle, y from the top of the pot
    out.moveTo(-lip, 0); out.ellipse(0, 0, lip, flat, 0, PI, 2 * PI); for (let k = 1; k <= 40; k++) out.lineTo(wide(shape, k / 40), k / 40 * H); out.ellipse(0, H, foot, foot * 0.12, 0, 0, PI); for (let k = 40; k >= 0; k--) out.lineTo(-wide(shape, k / 40), k / 40 * H); out.closePath();
    pen.save(); pen.clip(out); pen.fillStyle = main; pen.fillRect(-W, -H, 2 * W, 3 * H);
    pen.fillStyle = pen.strokeStyle = second; const style = Math.floor(Math.random() * 4), ring = (v) => { const x = wide(shape, v), y = v * H; pen.beginPath(); pen.moveTo(-x, y); pen.quadraticCurveTo(0, y + x * 0.3, x, y); pen.stroke(); };
    if (style === 0) for (const v of [0.3, 0.34, 0.72, 0.76, 0.8]) { pen.lineWidth = v === 0.34 || v === 0.76 ? H * 0.022 : H * 0.007; ring(v); }
    if (style === 1) { pen.beginPath(); pen.moveTo(-W, -H); let x = -W / 2; pen.lineTo(x, H * 0.3); while (x < W / 2) { const step = between(0.05, 0.09) * H, deep = between(0.24, 0.6) * H; pen.bezierCurveTo(x + step * 0.1, deep, x + step * 0.9, deep, x + step, H * between(0.24, 0.3)); x += step; } pen.lineTo(W, -H); pen.fill(); }
    if (style === 2) for (let v = 0.26; v < 0.9; v += 0.085) { const x = wide(shape, v); for (let a = -1.35; a < 1.4; a += 0.27) { const c = Math.cos(a); pen.beginPath(); pen.ellipse(Math.sin(a) * x, v * H + c * x * 0.15, H * 0.014 * c + 0.3, H * 0.014, 0, 0, 6.2832); pen.fill(); } }
    if (style === 3) { pen.lineWidth = H * 0.009; for (let v = 0.34; v < 0.86; v += 0.06) { const x = wide(shape, v); pen.beginPath(); for (let a = -1.57; a <= 1.58; a += 0.06) pen.lineTo(Math.sin(a) * x, v * H + Math.cos(a) * x * 0.15 + Math.sin(a * 9 + v * 50) * H * 0.016); pen.stroke(); } }
    const light = pen.createLinearGradient(-H * 0.4, 0, H * 0.4, 0); light.addColorStop(0, "#0000008c"); light.addColorStop(0.24, "#00000018"); light.addColorStop(0.36, "#ffffff3a"); light.addColorStop(0.5, "#ffffff08"); light.addColorStop(1, "#000000a6"); pen.fillStyle = light; pen.fillRect(-W, -H, 2 * W, 3 * H);
    const shine = pen.createRadialGradient(-H * 0.13, H * 0.46, 0, -H * 0.13, H * 0.46, H * 0.16); shine.addColorStop(0, "#ffffff70"); shine.addColorStop(1, "#ffffff00"); pen.fillStyle = shine; pen.fillRect(-W, 0, 2 * W, H);
    pen.restore(); pen.fillStyle = "#17120f"; pen.beginPath(); pen.ellipse(0, 0, lip * 0.9, flat * 0.8, 0, 0, 6.2832); pen.fill(); pen.strokeStyle = second; pen.lineWidth = H * 0.012; pen.beginPath(); pen.ellipse(0, 0, lip * 0.95, flat * 0.9, 0, 0, 6.2832); pen.stroke();
    pot = { shape, canvas, pen, out, W, lip, flat, in: (x, y) => (y >= 0 && y <= H && Math.abs(x) < wide(shape, y / H)) || (y < 0 && (x / lip) ** 2 + (y / flat) ** 2 < 1) };
    phase = "come"; clock = 0; breaks = 0;
  }
  /** Breaks it at x, y. The pieces are the parts of the pot that are nearest to one of many points, most of them close to the blow. */
  function shatter(x, y) {
    const points = [], crack = new Map(), box = [[-H, -H * 0.3], [H, -H * 0.3], [H, H * 1.2], [-H, H * 1.2]];
    for (let tries = 0; points.length < 21 && tries < 900; tries++) { const near = points.length < 9, a = between(0, 6.28), far = H * between(0.03, 0.24), q = near ? [x + Math.cos(a) * far, y + Math.sin(a) * far] : [between(-0.42, 0.42) * H, between(-0.03, 1) * H]; if (pot.in(...q) && points.every((o) => Math.hypot(o[0] - q[0], o[1] - q[1]) > H * (near ? 0.055 : 0.12))) points.push(q); }
    pieces = []; seams = [];
    const name = (p) => `${Math.round(p[0] * 4)},${Math.round(p[1] * 4)}`;
    points.forEach(([px, py], i) => {
      let shape = box.map((p) => ({ p, other: -1 }));                             // other: who is on the far side of the edge that begins here
      points.forEach(([qx, qy], j) => {
        if (i === j) return; const nx = qx - px, ny = qy - py, c = (qx * qx + qy * qy - px * px - py * py) / 2, side = ([a, b]) => a * nx + b * ny - c, next = [];
        shape.forEach((e, k) => { const f = shape[(k + 1) % shape.length], u = side(e.p), v = side(f.p), cut = () => { const t = u / (u - v); return [e.p[0] + (f.p[0] - e.p[0]) * t, e.p[1] + (f.p[1] - e.p[1]) * t]; }; if (u <= 0) { next.push(e); if (v > 0) next.push({ p: cut(), other: j }); } else if (v <= 0) next.push({ p: cut(), other: e.other }); });
        shape = next;
      });
      const path = [];
      shape.forEach((e, k) => {
        const f = shape[(k + 1) % shape.length]; path.push(e.p); if (e.other < 0) return;
        const pair = i < e.other ? `${i}-${e.other}` : `${e.other}-${i}`; let c = crack.get(pair);
        if (!c) { const n = Math.max(1, Math.round(Math.hypot(f.p[0] - e.p[0], f.p[1] - e.p[1]) / (H * 0.035))), dx = (f.p[0] - e.p[0]) / n, dy = (f.p[1] - e.p[1]) / n, line = [e.p]; for (let q = 1; q < n; q++) { const off = between(-0.2, 0.2); line.push([e.p[0] + dx * q - dy * off, e.p[1] + dy * q + dx * off]); } line.push(f.p); c = { line, a: i, b: e.other, t: -1 }; crack.set(pair, c); if (line.some((q) => pot.in(...q))) seams.push(c); }
        const line = name(c.line[0]) === name(e.p) ? c.line : [...c.line].reverse(); path.push(...line.slice(1, -1));
      });
      const inside = path.filter((p) => pot.in(...p)), xs = path.map((p) => p[0]), ys = path.map((p) => p[1]), step = H / 60; let sx = 0, sy = 0, n = 0;
      const cell = new Path2D(); path.forEach((p) => cell.lineTo(...p)); cell.closePath();
      for (let a = Math.max(-H / 2, Math.min(...xs)); a < Math.min(H / 2, Math.max(...xs)); a += step) for (let b = Math.max(-H * 0.1, Math.min(...ys)); b < Math.min(H, Math.max(...ys)); b += step) if (pot.in(a, b) && points.every(([c, d]) => (c - a) ** 2 + (d - b) ** 2 >= (px - a) ** 2 + (py - b) ** 2 - 0.01)) { inside.push([a, b]); sx += a; sy += b; n++; }
      if (n < 2) return; const cx = sx / n, cy = sy / n;
      const hull = []; for (let a = 0; a < 6.28; a += 0.39) { let best = null, far = -1e9; for (const p of inside) { const d = (p[0] - cx) * Math.cos(a) + (p[1] - cy) * Math.sin(a); if (d > far) { far = d; best = [p[0] - cx, p[1] - cy]; } } if (!hull.includes(best)) hull.push(best); }
      const left = Math.min(...hull.map((p) => p[0])) - 4, up = Math.min(...hull.map((p) => p[1])) - 6, canvas = document.createElement("canvas"); canvas.width = Math.ceil((Math.max(...hull.map((p) => p[0])) - left + 4) * S); canvas.height = Math.ceil((Math.max(...hull.map((p) => p[1])) - up + 8) * S);
      const pen = canvas.getContext("2d"); pen.setTransform(S, 0, 0, S, -(cx + left) * S, -(cy + up) * S); pen.save(); pen.clip(cell); pen.drawImage(pot.canvas, -pot.W / 2, -H * 0.05, pot.canvas.width / S, pot.canvas.height / S); pen.clip(pot.out); pen.strokeStyle = "#efe4d2b0"; pen.lineWidth = 1.6; pen.stroke(cell); pen.restore();
      const from = Math.atan2(cy - y, cx - x), hard = 300 * Math.exp(-Math.hypot(cx - x, cy - y) / (H * 0.35));
      pieces.push({ i, cx, cy, left, up, canvas, hull, heavy: n, round: hull.reduce((q, p) => q + p[0] ** 2 + p[1] ** 2, 0) / hull.length * 0.6, x: cx, y: top + cy, a: 0, vx: Math.cos(from) * hard + cx * 0.9 + between(-20, 20), vy: Math.sin(from) * hard * 0.6 - between(20, 90), spin: between(-2.4, 2.4), floor: floor + between(0, tall * 0.13), home: 0, wait: 0 });
    });
    for (let k = 0; k < 3; k++) fly.add(x, top + y, ["#efe4d2", "#ffffff", "#bba"][k], 9, 260, 2);
    phase = "fall"; clock = 0; breaks++; sfx.smash(0.5);
  }
  function tumble(p, dt) {
    p.vy += 1150 * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.a += p.spin * dt;
    const c = Math.cos(p.a), s = Math.sin(p.a); let low = -1e9, rx = 0, n = 0;
    for (const [hx, hy] of p.hull) { const y = hx * s + hy * c; if (y > low) low = y; } for (const [hx, hy] of p.hull) if (hx * s + hy * c > low - 0.8) { rx += hx * c - hy * s; n++; } rx /= n;
    const deep = p.y + low - p.floor; if (deep < 0) return; p.y -= deep;
    const v = p.vy + p.spin * rx, turn = p.round; if (v > 0) { const j = v * (v > 60 ? 1.32 : 1) / (1 + rx * rx / turn); p.vy -= j; p.spin -= j * rx / turn; if (v > 130) sfx.clack(clamp(v / 1400, 0.05, 0.4)); }
    const slide = p.vx - p.spin * low, rub = clamp(slide / (1 + low * low / turn), -26, 26) * 0.5; p.vx -= rub; p.spin += rub * low / turn; p.vx *= 1 - 2 * dt; p.spin *= 1 - 3 * dt;
    const edge = Math.abs(p.x) - w * 0.47; if (edge > 0) { p.x -= Math.sign(p.x) * edge; p.vx *= -0.4; }
  }
  /** Gold along the first part of a crack. */
  function pour(pen, line, part) {
    const end = part * (line.length - 1), draw = (colour, thick, dx) => { pen.strokeStyle = colour; pen.lineWidth = thick * H / 380; pen.beginPath(); line.forEach(([x, y], k) => { if (k <= end) pen.lineTo(x + dx, y + dx); else if (k - 1 < end) { const [a, b] = line[k - 1], t = end - k + 1; pen.lineTo(a + (x - a) * t + dx, b + (y - b) * t + dx); } }); pen.stroke(); };
    pen.lineCap = pen.lineJoin = "round"; draw("#6b430f", 5.4, 0.6); draw("#dca032", 3.9, 0); draw("#ffe7a1", 1.2, -0.7);
    const k = Math.min(line.length - 2, Math.floor(end)), t = end - k; return [line[k][0] + (line[k + 1][0] - line[k][0]) * t, line[k][1] + (line[k + 1][1] - line[k][1]) * t];
  }
  function whole(pen, x, y, scale) { pen.drawImage(pot.canvas, x - pot.W / 2 * scale, y - H * 0.05 * scale, pot.canvas.width / S * scale, pot.canvas.height / S * scale); }
  newPot();
  return {
    slow: true, dots: 1.7e6,
    frame(pen, dt) {
      clock += dt;
      const wood = pen.createLinearGradient(0, floor - tall * 0.06, 0, tall / 2); wood.addColorStop(0, "#4a3a2c"); wood.addColorStop(1, "#2b221b"); pen.fillStyle = wood; pen.fillRect(-w / 2, floor - tall * 0.06, w, tall);
      const board = -tall * 0.3; if (shelf.length) { pen.fillStyle = "#3a2e24"; pen.fillRect(-w * 0.47, board, w * 0.94, tall * 0.014); shelf.forEach((q) => { q.x += (q.to - q.x) * (1 - Math.exp(-dt * 3)); pen.drawImage(q.canvas, q.x - q.w / 2, board - q.h * 0.955, q.w, q.h); }); }
      const shade = (x, y, r, dark) => { pen.fillStyle = `rgba(0,0,0,${dark})`; pen.beginPath(); pen.ellipse(x, y, r, r * 0.16, 0, 0, 6.2832); pen.fill(); };
      if (phase === "come") { const t = clamp(clock / 0.8, 0, 1), e = 1 - (1 - t) ** 3; shade(0, floor, H * 0.26 * e, 0.4); pen.globalAlpha = e; whole(pen, 0, top - (1 - e) * H * 0.35, 1); pen.globalAlpha = 1; if (t === 1) { phase = "whole"; clock = 0; sfx.tock(3, 0.25); } }
      else if (phase === "whole") {
        shade(0, floor, H * 0.26, 0.4); whole(pen, 0, top, 1);
        if (breaks && clock < 1.3) { pen.save(); pen.translate(0, top); pen.clip(pot.out); const x = (clock / 1.3 * 2.6 - 1.3) * H * 0.6, g = pen.createLinearGradient(x - H * 0.12, 0, x + H * 0.12, H * 0.05); g.addColorStop(0, "#fff3c800"); g.addColorStop(0.5, "#fff3c890"); g.addColorStop(1, "#fff3c800"); pen.fillStyle = g; pen.fillRect(-H, -H, 2 * H, 3 * H); pen.restore(); }
        if (breaks >= 3 && clock > 2.6) { phase = "leave"; clock = 0; sfx.whoosh(0.25); }
        else if (clock > (breaks ? 3.2 : 1.8)) { const v = between(0.25, 0.8); shatter(wide(pot.shape, v) * between(-0.6, 0.6), v * H); }
      } else if (phase === "leave") {
        const t = clamp(clock / 1.1, 0, 1), e = t * t * (3 - 2 * t), scale = 1 + (0.3 - 1) * e, to = w * 0.4; shade(0, floor, H * 0.26, 0.4 * (1 - e)); whole(pen, to * e, top + (board - H * 0.3 - top) * e - Math.sin(e * PI) * H * 0.1, scale);
        if (t === 1) { const small = document.createElement("canvas"), k = 0.6; small.width = pot.canvas.width * k; small.height = pot.canvas.height * k; const q = small.getContext("2d"); q.imageSmoothingQuality = "high"; q.drawImage(pot.canvas, 0, 0, small.width, small.height); shelf.push({ canvas: small, w: pot.canvas.width / S * 0.3, h: pot.canvas.height / S * 0.3, x: to, to }); if (shelf.length > 6) shelf.shift(); shelf.forEach((z, i) => { z.to = w * 0.4 - (shelf.length - 1 - i) * w * 0.155; }); sfx.tock(5, 0.2); newPot(); }
      } else {
        if (phase === "fall") { for (const p of pieces) for (let k = 0; k < 3; k++) tumble(p, dt / 3); if (clock > 2.7) { phase = "mend"; clock = 0; hits = 0; [...pieces].sort((a, b) => b.cy - a.cy).forEach((p, k) => { p.wait = 0.25 + k * 0.24; p.from = [p.x, p.y, Math.atan2(Math.sin(p.a), Math.cos(p.a))]; }); } }
        else for (const p of pieces) {
          const t = clamp((clock - p.wait) / 1.15, 0, 1), e = t * t * t * (t * (6 * t - 15) + 10); p.x = p.from[0] + (p.cx - p.from[0]) * e; p.y = p.from[1] + (top + p.cy - p.from[1]) * e - Math.sin(e * PI) * H * 0.16; p.a = p.from[2] * (1 - e);
          if (t === 1 && !p.home) { p.home = 1; sfx.tick(hits++, 0.3); for (const c of seams) if (c.t < 0 && pieces.every((q) => (q.i !== c.a && q.i !== c.b) || q.home)) { c.t = 0; } }
        }
        for (const p of pieces) if (!p.home) shade(p.x, Math.max(p.floor, floor), Math.sqrt(p.round) * 1.25, 0.3 * clamp(1 - (p.floor - p.y) / H, 0.1, 1));
        const order = phase === "fall" ? [...pieces].sort((a, b) => a.floor - b.floor) : [...pieces].sort((a, b) => b.home - a.home);
        for (const p of order) { pen.save(); pen.translate(p.x, p.y); pen.rotate(p.a); pen.drawImage(p.canvas, p.left, p.up, p.canvas.width / S, p.canvas.height / S); pen.restore(); }
        let open = 0; const tips = []; pen.save(); pen.translate(0, top); pen.clip(pot.out);
        for (const c of seams) { if (c.t < 1) open++; if (c.t < 0) continue; if (c.t === 0) sfx.chime(hits % 12, 0.12); c.t = Math.min(1, c.t + dt * 1.7); const tip = pour(pen, c.line, c.t); if (c.t < 1 && pot.in(...tip)) tips.push(tip); } pen.restore();
        for (const [x, y] of tips) { const g = pen.createRadialGradient(x, top + y, 0, x, top + y, H * 0.05); g.addColorStop(0, "#fff6d8"); g.addColorStop(0.3, "#ffc95899"); g.addColorStop(1, "#ffb03000"); pen.fillStyle = g; pen.fillRect(x - H * 0.05, top + y - H * 0.05, H * 0.1, H * 0.1); if (Math.random() < dt * 9) fly.add(x, top + y, "#ffd36b", 2, 90, 1.6); }
        if (phase === "mend" && !open && pieces.every((p) => p.home)) { pot.pen.save(); pot.pen.clip(pot.out); for (const c of seams) pour(pot.pen, c.line, 1); pot.pen.restore(); pieces = []; seams = []; phase = "whole"; clock = 0; [0, 2, 4, 7].forEach((n, k) => sfx.chime(n + 5, 0.2, k * 0.08)); }
      }
      fly.draw(pen, dt);
    },
    poke(x, y) {
      if (phase === "whole") { const v = clamp((y - top) / H, 0.05, 0.95), half = wide(pot.shape, v) * 0.9; shatter(clamp(x, -half, half), v * H); }
      else if (phase === "fall") { clock = Math.min(clock, 1.2); for (const p of pieces) { const dx = p.x - x, dy = p.y - y, far = Math.hypot(dx, dy) + 30, push = 26000 / far; p.vx += clamp(dx / far * push, -300, 300); p.vy -= Math.min(420, push); p.spin += between(-4, 4); } sfx.whoosh(0.3); }
    },
  };
}

// Each sign is one little clock, and says where its two hands point.
const DIGITS = ["┌──┐│┌┐││││││││││└┘│└──┘", "┌─┐ └┐│  ││  ││ ┌┘└┐└──┘", "┌──┐└─┐│┌─┘││┌─┘│└─┐└──┘", "┌──┐└─┐│ ┌┘│ └┐│┌─┘│└──┘", "┌┐┌┐│││││└┘│└─┐│  ││  └┘", "┌──┐│┌─┘│└─┐└─┐│┌─┘│└──┘", "┌──┐│┌─┘│└─┐│┌┐││└┘│└──┘", "┌──┐└─┐│  ││  ││  ││  └┘", "┌──┐│┌┐││└┘││┌┐││└┘│└──┘", "┌──┐│┌┐││└┘│└─┐│┌─┘│└──┘"];
const HANDS_AT = { "┌": [0, PI / 2], "┐": [PI, PI / 2], "└": [0, -PI / 2], "┘": [PI, -PI / 2], "─": [0, PI], "│": [PI / 2, -PI / 2], " ": [PI * 0.75, PI * 0.75] };
/** Hundreds of clocks whose hands draw patterns together, and now and then the real time. */
function clockToy(w, tall) {
  const size = Math.max(Math.min(w / 23, tall / 8.4), Math.min(34, w / 23)), cols = Math.floor(w / size), rows = Math.floor(tall / size), n = cols * rows;
  const px = (i) => (i % cols - (cols - 1) / 2) * size, py = (i) => (Math.floor(i / cols) - (rows - 1) / 2) * size, wrap = (a) => a - 2 * PI * Math.floor(a / (2 * PI));
  const now = new Float32Array(2 * n), from = new Float32Array(2 * n), turn = new Float32Array(n), lit = new Uint8Array(n), faces = document.createElement("canvas"), S = 1.5;
  faces.width = Math.ceil(w * S); faces.height = Math.ceil(tall * S); const f = faces.getContext("2d"); f.setTransform(S, 0, 0, S, faces.width / 2, faces.height / 2);
  for (let i = 0; i < n; i++) { const x = px(i), y = py(i), g = f.createRadialGradient(x - size * 0.12, y - size * 0.16, 0, x, y, size * 0.47); g.addColorStop(0, "#3a3835"); g.addColorStop(1, "#2a2826"); f.fillStyle = g; f.beginPath(); f.arc(x, y, size * 0.465, 0, 6.2832); f.fill(); f.strokeStyle = "#4b4742"; f.lineWidth = 1; f.stroke(); now[2 * i] = now[2 * i + 1] = PI * 0.75; }
  const far = Math.hypot(cols, rows) / 2, middle = (i) => [i % cols - (cols - 1) / 2, Math.floor(i / cols) - (rows - 1) / 2];
  const PATTERNS = {
    wave: (i, t) => { const [x, y] = middle(i), a = Math.sin(x * 0.35 + t * 1.1) * 0.9 + Math.sin(y * 0.5 - t * 0.7) * 0.6; return [a, a + PI]; },
    sun: (i, t) => { const [x, y] = middle(i), a = Math.atan2(y, x), d = Math.hypot(x, y); return [a + Math.sin(d * 0.6 - t * 2) * 0.8, a + PI - Math.sin(d * 0.6 - t * 2) * 0.8]; },
    whirl: (i, t) => { const [x, y] = middle(i), a = Math.atan2(y, x) + PI / 2 + Math.hypot(x, y) * 0.16 * Math.sin(t * 0.5); return [a, a + PI]; },
    boxes: (i, t) => { const x = i % cols, y = Math.floor(i / cols), a = t * 0.8; return [(x % 2 ? PI - a : a), (y % 2 ? -PI / 2 : PI / 2) + (x % 2 === y % 2 ? a : -a)]; },
    scissors: (i, t) => { const [x, y] = middle(i), a = (Math.sin(t * 1.3 + (x + y) * 0.32) + 1) * PI / 2; return [-PI / 2 + a, -PI / 2 - a]; },
    flowers: (i, t) => { const x = i % cols % 4 - 1.5, y = Math.floor(i / cols) % 4 - 1.5, a = Math.atan2(y, x), b = Math.sin(t * 1.1) * 0.8; return [a + PI / 2 + b, a - PI / 2 - b]; },
  };
  const names = Object.keys(PATTERNS); let kind = "time", clock = 0, life = 0, sweep = 0, shown = "", rings = [];
  function time() {                                                        // which way every hand points to spell the time
    const d = new Date(), text = `${String(d.getHours()).padStart(2, "0")}${String(d.getMinutes()).padStart(2, "0")}`, left = Math.floor((cols - 20) / 2), top = Math.floor((rows - 6) / 2), at = new Float32Array(2 * n).fill(PI * 0.75); lit.fill(0);
    const put = (c, r, sign) => { const i = (r + top) * cols + c + left; if (c + left < 0 || c + left >= cols || r + top < 0 || r + top >= rows) return; [at[2 * i], at[2 * i + 1]] = HANDS_AT[sign]; lit[i] = sign === " " ? 0 : 1; };
    [...text].forEach((digit, k) => [...DIGITS[digit]].forEach((sign, j) => put(k * 4 + (k > 1 ? 3 : 0) + j % 4 + (k > 1 ? 1 : 0), Math.floor(j / 4), sign)));
    [..."┌┐└┘"].forEach((sign, j) => { put(9 + j % 2, 1 + Math.floor(j / 2), sign); put(9 + j % 2, 3 + Math.floor(j / 2), sign); });
    shown = text; return at;
  }
  let spelled = time();
  function change(next) { kind = next; clock = 0; sweep = Math.floor(Math.random() * 4); from.set(now); if (next === "time") spelled = time(); else lit.fill(0); for (let i = 0; i < n; i++) turn[i] = 2 * PI; }
  change("time");
  return {
    slow: true, dots: 1.7e6,
    frame(pen, dt, { mouse }) {
      clock += dt; life += dt;
      if (clock > (kind === "time" ? 8 : 9.5)) change(kind === "time" ? any(names.filter((k) => k !== kind)) : Math.random() < 0.55 ? "time" : any(names.filter((k) => k !== kind)));
      const minute = new Date(); if (kind === "time" && shown !== `${String(minute.getHours()).padStart(2, "0")}${String(minute.getMinutes()).padStart(2, "0")}`) change("time");
      rings = rings.filter((q) => (q.r += dt * size * 11) < Math.hypot(w, tall)); let moving = 0;
      for (let i = 0; i < n; i++) {
        const c = i % cols, r = Math.floor(i / cols), wait = (sweep === 0 ? c / cols : sweep === 1 ? (c + r) / (cols + rows) : sweep === 2 ? Math.hypot(...middle(i)) / far : 1 - r / rows) * 1.1, t = clamp((clock - wait) / 1.9, 0, 1), e = t * t * t * (t * (6 * t - 15) + 10);
        const goal = kind === "time" ? [spelled[2 * i], spelled[2 * i + 1]] : PATTERNS[kind](i, life); if (t > 0 && t < 1) moving++;
        let spin = 0; const x = px(i), y = py(i); for (const q of rings) { const u = (q.r - Math.hypot(x - q.x, y - q.y)) / (size * 6); if (u > 0 && u < 1) spin += 2 * PI * u * u * (3 - 2 * u); }
        const pull = mouse && kind !== "time" ? clamp(1.25 - Math.hypot(mouse.x - x, mouse.y - y) / (size * 4.5), 0, 1) : 0, to = pull ? Math.atan2(mouse.y - y, mouse.x - x) : 0;
        for (let h = 0; h < 2; h++) {                                    // both hands turn: one goes round once more on its way
          const k = 2 * i + h, start = wrap(from[k]), way = wrap(goal[h] - start) + (h ? 0 : 2 * PI); let a = start + (h ? way - 2 * PI * (way > PI ? 1 : 0) : way) * e + (h ? -spin : spin);
          if (pull) { const d = wrap(to - a + PI) - PI; a += d * pull * pull * (3 - 2 * pull); } now[k] = a;
        }
      }
      if (moving > n * 0.1 && Math.random() < dt * 16) sfx.tick(Math.floor(Math.random() * 5), 0.07);
      pen.drawImage(faces, -faces.width / S / 2, -faces.height / S / 2, faces.width / S, faces.height / S);
      const plain = clamp(kind === "time" ? clock - 1.4 : 0, 0, 1);
      for (const strong of [0, 1]) {
        pen.beginPath(); for (let i = 0; i < n; i++) if (lit[i] === strong) { const x = px(i), y = py(i), a = now[2 * i], b = now[2 * i + 1], l = size * 0.47; pen.moveTo(x + Math.cos(a) * l, y + Math.sin(a) * l); pen.lineTo(x, y); pen.lineTo(x + Math.cos(b) * l, y + Math.sin(b) * l); }
        pen.lineCap = pen.lineJoin = "round"; pen.lineWidth = size * (strong ? 0.15 : 0.11); pen.globalAlpha = strong ? 1 : 1 - plain * 0.72; pen.strokeStyle = strong ? "#f0a37f" : "#e9e1d4"; pen.stroke();
      }
      pen.globalAlpha = 1;
    },
    poke(x, y) { rings.push({ x, y, r: 0 }); if (rings.length > 4) rings.shift(); sfx.chime(Math.floor((x / w + 0.5) * 9), 0.2); },
  };
}

/** Snow crystals. Each cell of a six-sided grid holds some damp air; a cell beside the ice keeps what it gets and freezes when it is full (Reiter, 2005).
    How damp the air is changes while a crystal grows, as it does in a cloud, and that is why no two are the same. */
function snowToy(w, tall) {
  const R = 112, W = 2 * R + 3, full = new Float32Array(W * W), air = new Float32Array(W * W), near = new Uint8Array(W * W), inside = [], S = 1.5;
  const size = Math.min(w, tall) * 0.45, c = size / (R * Math.sqrt(3)), sides = [1, -1, W, -W, 1 - W, W - 1], canvas = document.createElement("canvas"), ice = canvas.getContext("2d", { willReadFrequently: true });
  for (let r = -R; r <= R; r++) for (let q = -R; q <= R; q++) if (Math.max(Math.abs(q), Math.abs(r), Math.abs(q + r)) < R) inside.push((r + R + 1) * W + q + R + 1);
  const cellsIn = Int32Array.from(inside), NOTES = [0, 2, 4, 7, 9, 12, 14, 16], old = [], glints = [], six = [0, 1, 2, 3, 4, 5].map((k) => [Math.sin(k * PI / 3) * c * 1.08, Math.cos(k * PI / 3) * c * 1.08]);
  canvas.width = canvas.height = Math.ceil(size * 2.06 * S); ice.setTransform(S, 0, 0, S, canvas.width / 2, canvas.height / 2);
  let damp = 0.4, feed = 0.001, spread = 1, far = 0, step = 0, weather = 0, rest = 0, turn = 0, chime = 0, puff = 0, clock = 0;
  const change = () => { feed = 10 ** between(-4, -2.35); spread = between(0.9, 1.25); weather = between(60, 190); };
  function freeze(i) {
    const r = Math.floor(i / W) - R - 1, q = i % W - R - 1, x = c * Math.sqrt(3) * (q + r / 2), y = c * 1.5 * r, d = Math.max(Math.abs(q), Math.abs(r), Math.abs(q + r));
    const spine = !q || !r || q + r === 0, band = 0.5 + 0.5 * Math.sin(step * 0.045), light = spine ? 97 : 72 + band * 20 + Math.random() * 3;
    ice.fillStyle = `hsl(${206 - band * 10} ${spine ? 60 : 78}% ${light}%)`; ice.beginPath(); for (const [a, b] of six) ice.lineTo(x + a, y + b); ice.fill();
    if (d > far) { far = d; if (far - chime >= 9) { chime = far; sfx.note(76 + any(NOTES), 0.09); } }
    if (Math.random() < 0.012) glints.push([x, y, Math.random() * 6.28]); if (glints.length > 90) glints.shift();
  }
  function seed() {
    ice.clearRect(-size * 1.1, -size * 1.1, size * 2.2, size * 2.2); damp = between(0.32, 0.62); full.fill(damp); far = step = rest = chime = 0; glints.length = 0; change(); const i = (R + 1) * W + R + 1; full[i] = 1; freeze(i);
  }
  function grow() {
    step++; if (--weather < 0) change();
    near.fill(0); for (const i of cellsIn) if (full[i] >= 1) { near[i] = 1; for (const s of sides) near[i + s] = 1; }
    for (let i = 0; i < full.length; i++) air[i] = near[i] ? 0 : full[i];
    for (const i of cellsIn) {
      const was = full[i], mean = (air[i + 1] + air[i - 1] + air[i + W] + air[i - W] + air[i + 1 - W] + air[i + W - 1]) / 6;
      full[i] = air[i] + spread * 0.5 * (mean - air[i]) + (near[i] ? was + feed + puff : 0); if (was < 1 && full[i] >= 1) freeze(i);
    }
    puff *= 0.9; if (puff < 1e-5) puff = 0;
  }
  function let_go() {
    const small = document.createElement("canvas"), n = 150; small.width = small.height = n; const pen = small.getContext("2d"); pen.imageSmoothingQuality = "high"; pen.drawImage(canvas, 0, 0, n, n);
    old.push({ picture: small, x: between(-0.46, 0.46) * w, y: -tall * 0.62, big: between(0.09, 0.17) * Math.min(w, tall), turn: Math.random() * 6, spin: between(-0.3, 0.3), fall: between(9, 20), sway: Math.random() * 6 });
    if (old.length > 9) old.shift(); seed();
  }
  const flakes = Array.from({ length: 70 }, () => ({ x: Math.random(), y: Math.random(), r: between(0.6, 2.2), sway: Math.random() * 6 }));
  seed();
  return {
    slow: true, dots: 1.7e6,
    frame(pen, dt) {
      clock += dt; turn += dt * 0.035;
      if (far < R - 2) { const until = far < 12 ? 2 : 4; for (let k = 0; k < until && far < R - 2; k++) grow(); } else if ((rest += dt) > 5) let_go();
      const sky = pen.createLinearGradient(0, -tall / 2, 0, tall / 2); sky.addColorStop(0, "#0c1730"); sky.addColorStop(1, "#25406b"); pen.fillStyle = sky; pen.beginPath(); pen.rect(-w / 2, -tall / 2, w, tall); pen.fill();
      pen.fillStyle = "#cfe3f7"; for (const f of flakes) { f.y += dt * f.r * 0.016; if (f.y > 1) { f.y = 0; f.x = Math.random(); } pen.globalAlpha = 0.12 + f.r * 0.13; disc(pen, (f.x - 0.5 + Math.sin(clock * 0.4 + f.sway) * 0.012) * w, (f.y - 0.5) * tall, f.r); }
      for (const o of old) { o.y += o.fall * dt; o.turn += o.spin * dt; if (o.y > tall * 0.62) { o.y = -tall * 0.62; o.x = between(-0.46, 0.46) * w; } pen.save(); pen.globalAlpha = 0.5; pen.translate(o.x + Math.sin(clock * 0.5 + o.sway) * 16, o.y); pen.rotate(o.turn); pen.drawImage(o.picture, -o.big / 2, -o.big / 2, o.big, o.big); pen.restore(); }
      const out = rest > 4 ? rest - 4 : 0, side = canvas.width / S; pen.save(); pen.globalAlpha = 1 - out; pen.rotate(turn); pen.scale(1 - out * 0.25, 1 - out * 0.25); pen.drawImage(canvas, -side / 2, -side / 2, side, side);
      pen.fillStyle = "#ffffff"; for (const [x, y, k] of glints) { const a = Math.sin(clock * 1.6 + k * 5 + turn * 9); if (a > 0.86) { const l = (a - 0.86) * 7 * 7; pen.globalAlpha = (a - 0.86) * 7 * (1 - out); pen.fillRect(x - l, y - 0.6, 2 * l, 1.2); pen.fillRect(x - 0.6, y - l, 1.2, 2 * l); } }
      pen.restore(); pen.globalAlpha = 1;
    },
    /** A breath of damp air: the crystal changes its way of growing. A finished one flies off. */
    poke() { if (far >= R - 2) { rest = Math.max(rest, 4); return; } change(); puff = 0.012; sfx.note(64 + any(NOTES), 0.3); },
  };
}

/** Rain on a window at night. The glass is fogged: a drop that runs wipes a line, and so does a finger. Slowly the fog comes back. */
function rainToy(w, tall) {
  const S = 1.25, held = { willReadFrequently: true };                 // these pictures stay out of graphics memory
  const sheet = (sharp = S) => { const c = document.createElement("canvas"); c.width = Math.ceil(w * sharp); c.height = Math.ceil(tall * sharp); return c; };
  const view = sheet(), v = view.getContext("2d", held), D = 0.4, dull = sheet(D), d = dull.getContext("2d", held), glass = sheet(1), g = glass.getContext("2d", held);
  v.setTransform(S, 0, 0, S, 0, 0); d.setTransform(D, 0, 0, D, 0, 0);
  // the street outside
  const sky = v.createLinearGradient(0, 0, 0, tall); sky.addColorStop(0, "#2b3f7a"); sky.addColorStop(0.3, "#7a5a9c"); sky.addColorStop(0.55, "#f08d6a"); sky.addColorStop(0.7, "#ffc27a"); sky.addColorStop(1, "#3a3050"); v.fillStyle = sky; v.fillRect(0, 0, w, tall);
  for (const [base, dark] of [[0.42, "#5d4a7c"], [0.55, "#3a315c"]]) for (let x = -20; x < w;) {
    const wide = between(0.05, 0.12) * w, top = (base + between(-0.16, 0.08)) * tall; v.fillStyle = dark; v.fillRect(x, top, wide, tall);
    for (let y = top + 10; y < tall * 0.86; y += 13) for (let k = x + 7; k < x + wide - 9; k += 12) if (Math.random() < 0.42) { v.fillStyle = any(["#ffd98a", "#ffc46b", "#ffe9bd", "#9fd0ff"]); v.globalAlpha = between(0.55, 1); v.fillRect(k, y, 5, 7); }
    v.globalAlpha = 1; x += wide + between(-4, 8);
  }
  v.globalCompositeOperation = "lighter"; for (let k = 0; k < 64; k++) { const x = Math.random() * w, y = between(0.6, 0.97) * tall, r = between(6, 26), shine = v.createRadialGradient(x, y, 0, x, y, r), hue = any([12, 28, 40, 350, 200, 150]); shine.addColorStop(0, `hsla(${hue} 95% 70% / 0.85)`); shine.addColorStop(0.6, `hsla(${hue} 95% 55% / 0.35)`); shine.addColorStop(1, "transparent"); v.fillStyle = shine; disc(v, x, y, r); } v.globalCompositeOperation = "source-over";
  d.filter = `blur(${11 * D}px)`; d.drawImage(view, -14, -14, w + 28, tall + 28); d.filter = "none"; d.fillStyle = "rgba(150, 165, 205, 0.34)"; d.fillRect(0, 0, w, tall); g.drawImage(dull, 0, 0, w, tall);
  const most = Math.round(clamp(w * tall / 1900, 60, 420)); let drops = [], clock = 0, foggy = 0, runs = 0, last = null;
  const wipe = (x, y, r, strong = 1) => { g.globalCompositeOperation = "destination-out"; g.globalAlpha = strong; disc(g, x, y, r); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; };
  const land = (x, y, r) => { if (drops.length < most) drops.push({ x, y, r, v: 0, wait: Math.random() * 3, side: 0, left: y, long: 1 }); };
  for (let k = 0; k < most * 0.7; k++) land(Math.random() * w, Math.random() * tall, 1 + Math.random() ** 3 * 9);
  function show(pen, o) {
    const { x, y, r } = o, high = r * o.long;
    if (r < 3) { pen.fillStyle = "rgba(205, 220, 245, 0.5)"; disc(pen, x, y, r); pen.fillStyle = "rgba(255, 255, 255, 0.75)"; pen.fillRect(x - r * 0.4, y - r * 0.5, r * 0.5, r * 0.5); return; }
    pen.save(); pen.beginPath(); pen.moveTo(x, y - high * 1.25); pen.bezierCurveTo(x + r * 0.75, y - high * 0.75, x + r, y - r * 0.15, x + r, y + r * 0.1); pen.arc(x, y + r * 0.1, r, 0, PI); pen.bezierCurveTo(x - r, y - r * 0.15, x - r * 0.75, y - high * 0.75, x, y - high * 1.25); pen.clip();
    const ax = clamp(x - r * 13, 0, Math.max(0, w - r * 26)), ay = clamp(y - r * 8, tall * 0.18, Math.max(0, tall - r * 26)); pen.translate(x, y); pen.scale(-1, -1); pen.drawImage(view, ax * S, ay * S, r * 26 * S, r * 26 * S, -r * 1.1, -r * 1.1, r * 2.2, r * 1.1 + high * 1.3); pen.scale(-1, -1); pen.globalCompositeOperation = "lighter"; pen.fillStyle = "rgba(190, 205, 255, 0.24)"; pen.beginPath(); pen.ellipse(0, r * 0.5, r * 0.8, r * 0.55, 0, 0, 6.2832); pen.fill(); pen.restore();      // a drop turns the street upside down
    pen.strokeStyle = "rgba(20, 18, 50, 0.32)"; pen.lineWidth = Math.max(1, r * 0.16); pen.beginPath(); pen.arc(x, y + r * 0.1, r * 0.93, PI * 1.05, PI * 1.95); pen.stroke();
    pen.fillStyle = "rgba(255, 255, 255, 0.85)"; pen.beginPath(); pen.ellipse(x - r * 0.36, y - r * 0.3, r * 0.2, r * 0.13, -0.7, 0, 6.2832); pen.fill();
  }
  return {
    slow: true, dots: 1.4e6,
    frame(pen, dt, { mouse }) {
      clock += dt; const heavy = 0.65 + 0.35 * Math.sin(clock * 0.13); sfx.hold("rain", 0.05 + heavy * 0.06, 2600);
      for (let k = 0; k < 3; k++) if (Math.random() < heavy * dt * 16 * w / 900) land(Math.random() * w, Math.random() * tall, between(1, 2.6) + (Math.random() < 0.12 ? between(1, 5.5) : 0));
      if ((foggy += dt) > 1.5) { foggy = 0; g.globalAlpha = 0.09; g.drawImage(dull, 0, 0, w, tall); g.globalAlpha = 1; }
      const mx = mouse ? mouse.x + w / 2 : 0, my = mouse ? mouse.y + tall / 2 : 0;
      if (mouse && last && Math.hypot(mx - last[0], my - last[1]) > 1.5) {            // the finger
        const far = Math.hypot(mx - last[0], my - last[1]), n = Math.min(60, Math.ceil(far / 5)); for (let k = 1; k <= n; k++) wipe(last[0] + (mx - last[0]) * k / n, last[1] + (my - last[1]) * k / n, 15, 0.5);
        for (const o of drops) if (Math.hypot(o.x - mx, o.y - my) < 17 + o.r) { o.gone = true; } if (Math.random() < far * 0.006) land(mx + between(-9, 9), my + 15, between(5, 8));
      }
      last = mouse ? [mx, my] : null;
      for (const o of drops) {
        if (o.gone) continue; o.r += dt * 0.05 * heavy; o.wait -= dt;
        if (o.r > 6.6 && o.wait < 0) { o.wait = between(0.25, 1.5); o.goal = Math.random() < 0.22 ? 0 : between(40, 130) * o.r / 7; o.side = between(-9, 9); if (!o.v && o.goal) runs++; }
        o.v += ((o.goal || 0) - o.v) * Math.min(1, dt * 5); if (o.v < 0.5) { o.long = 1 + (o.long - 1) * 0.9; continue; }
        const from = o.y; o.y += o.v * dt; o.x += o.side * dt * Math.min(1, o.v / 60); o.long = 1 + Math.min(1.1, o.v / 110);
        const n = Math.ceil((o.y - from) / 2); for (let k = 0; k < n; k++) { const at = from + (o.y - from) * k / n; wipe(o.x, at, o.r * 0.95, 0.1); wipe(o.x, at, o.r * 0.6, 0.16); }
        if (o.y - o.left > between(16, 60)) { o.left = o.y; const bit = between(0.9, 2.1); if (o.r > 4.6) o.r = Math.sqrt(o.r * o.r - bit * bit * 0.45); land(o.x + between(-1.5, 1.5), o.y - o.r * 2.6, bit); }
        if (o.y > tall + 20) o.gone = true;
      }
      for (const o of drops) if (o.v > 5 && !o.gone) for (const q of drops) if (q !== o && !q.gone && Math.abs(q.x - o.x) < o.r + q.r * 0.7 && q.y > o.y - o.r && q.y < o.y + o.r + q.r) { q.gone = true; o.x += (q.x - o.x) * 0.25 * q.r / o.r; o.r = Math.min(15, Math.sqrt(o.r * o.r + q.r * q.r * 0.8)); if (q.r > 2.6) sfx.note(88 + any([0, 2, 4, 7, 9]), 0.05); }
      drops = drops.filter((o) => !o.gone);
      pen.save(); pen.translate(-w / 2, -tall / 2); pen.beginPath(); pen.rect(0, 0, w, tall); pen.clip(); pen.drawImage(view, 0, 0, w, tall); pen.drawImage(glass, 0, 0, w, tall); for (const o of drops) show(pen, o); pen.restore();
    },
    /** A tap on the glass: the drops around it let go. */
    poke(x, y) { x += w / 2; y += tall / 2; sfx.note(50, 0.3); let hit = 0; for (const o of drops) if (Math.hypot(o.x - x, o.y - y) < 120) { o.r = Math.max(o.r, between(6.8, 9.5)); o.wait = 0; if (++hit > 14) break; } if (hit < 3) for (let k = 0; k < 5; k++) land(x + between(-50, 50), y + between(-20, 20), between(6.8, 9.5)); },
  };
}

/** A coin pusher. The upper shelf slides to and fro under a fixed wall, which scrapes its coins over the edge, and its front pushes those on the floor over the lip. Coins lie on each other, up to four high. */
function coinsToy(w, tall) {
  const W = Math.min(w * 0.78, tall * 1.2), R = W / 27, side = W / 2, SPAN = tall * 0.53, TILT = 0.62, FAR = 0.3, D = SPAN * (1 + FAR) / TILT, LIP = tall * 0.27, HOR = LIP - D * TILT / FAR, THICK = R * 0.3, H = THICK * 4.6, fly = sparks();
  const near = (d) => 1 / (1 + FAR * (1 - d / D)), down = (d) => HOR + (LIP - HOR) * near(d), at = (x, d, z = 0) => { const p = near(d); return [x * p, HOR + (LIP - HOR) * p - z * 0.8 * p]; };      // from the machine to the screen
  const KINDS = [{ main: "#e6b13c", dark: "#8a5a12", light: "#ffeeb0", worth: 1 }, { main: "#c98052", dark: "#6e3a1c", light: "#ffd3b0", worth: 1 }, { main: "#c6cdd4", dark: "#667079", light: "#ffffff", worth: 2 }, { main: "#3fa58c", dark: "#14564a", light: "#c9fff0", worth: 10 }];
  const S = 2, TURNS = 5, wide = R * 2.5;
  let coins = [], clock = 0, won = 0, shown = 0, next = 0.6, glow = 0, run = 0, since = 9, queue = [], notes = [], rest = 0;
  const reach = (t) => D * (0.4 + 0.115 * Math.sin(t * 0.9)), kind = () => { const k = Math.random(); return k < 0.68 ? 0 : k < 0.86 ? 1 : k < 0.965 ? 2 : 3; };
  const make = (x, d, up, z, level = 0) => { const c = { x, d, z, up, level, k: kind(), face: Math.floor(Math.random() * TURNS), vz: 0, a: 0, spin: 0, mx: 0, md: 0, air: false, gone: false }; coins.push(c); return c; };
  for (let row = 0, d = D - R * 0.6; d > reach(0) + R * 1.1; d -= R * 1.76, row++) for (let x = -side + R + (row % 2 ? R : 0); x <= side - R; x += R * 2.02) if (Math.random() < 0.93) make(x + between(-0.5, 0.5), d, false, 0);
  for (let k = 0; k < 26; k++) make(between(-side + R, side - R), between(D * 0.6, D * 0.9), false, THICK, 1);
  for (let row = 0, d = R * 1.1; d < reach(0) - R * 0.7; d += R * 1.8, row++) for (let x = -side + R + (row % 2 ? R : 0); x <= side - R; x += R * 2.05) if (Math.random() < 0.8) make(x, d, true, 0);
  function drop(x) { if (coins.length > 260) return; const c = make(clamp(x, -side + R, side - R), between(D * 0.09, D * 0.2), true, tall * 0.3); c.air = true; c.a = Math.random() * PI; c.spin = between(7, 12) * any([-1, 1]); }

  /** Coins of one layer never overlap. They only move when something pushes them, so that a pile at rest lies still. */
  function spread(list, low) {
    const box = R * 2.3, map = new Map(), key = (x, d) => Math.floor((x + side) / box) * 512 + Math.floor((d + box) / box), pairs = [];
    for (const c of list) { const k = key(c.x, c.d); (map.get(k) || map.set(k, []).get(k)).push(c); }
    list.sort((a, b) => a.d - b.d); list.forEach((c, i) => { c.i = i; });
    for (const c of list) for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (const o of map.get(key(c.x + a * box, c.d + b * box)) || []) if (o.i > c.i) pairs.push(c, o);
    for (let turn = 0; turn < 7; turn++) {
      for (let k = 0; k < pairs.length; k += 2) {
        const c = pairs[k], o = pairs[k + 1], dx = o.x - c.x, dd = o.d - c.d, far = Math.hypot(dx, dd) || 0.01, over = R * 1.98 - far; if (over < 0.05) continue;
        const p = Math.min(over * 0.9, R * 0.05) / far; c.x -= dx * p * 0.36; c.d -= dd * p * 0.36; o.x += dx * p * 0.64; o.d += dd * p * 0.64;
      }
      for (const c of list) { c.x = clamp(c.x, -side + R, side - R); if (c.d < low) c.d += Math.min(low - c.d, R * 0.12); }
    }
  }
  const onTop = (c, list, level, far) => list.filter((o) => o !== c && o.level === level && !o.air && Math.abs(o.x - c.x) < far && Math.hypot(o.x - c.x, o.d - c.d) < far);
  function settle(list, low, dt) {
    for (const c of list) { c.px = c.x; c.pd = c.d; }
    for (let level = 0; level < 4; level++) {
      const layer = list.filter((c) => c.level === level && !c.air); if (!layer.length) continue;
      if (level) for (const c of layer) {                                              // it lies on others and goes where they go
        const under = onTop(c, list, level - 1, R * 1.55);
        if (!under.length) { c.level--; c.vz = 0; continue; }
        c.x += under.reduce((s, o) => s + o.mx, 0) / under.length; c.d += under.reduce((s, o) => s + o.md, 0) / under.length;
        if (under.length === 1) { const o = under[0], far = Math.hypot(c.x - o.x, c.d - o.d) || 1; if (far > R * 0.75) { c.x += (c.x - o.x) / far * R * dt; c.d += (c.d - o.d) / far * R * dt; } }      // on the edge of one alone it slips off
      }
      spread(layer, low + (level ? R * 0.15 * level : 0));
      for (const c of layer) { c.mx = c.x - c.px; c.md = c.d - c.pd; }
    }
  }
  function land(c, list) {
    let level = 0; while (level < 3 && onTop(c, list, level, R * 1.2).length) level++;
    const hard = Math.min(1, -c.vz / 700); c.level = level; c.air = false; c.a = 0; c.vz = 0; c.z = Math.max(c.z, level * THICK); if (hard > 0.12) sfx.note(88 + any([0, 3, 5, 7, 10]), 0.03 + hard * 0.05);
  }
  function step(dt) {
    const was = reach(clock); clock += dt; const edge = reach(clock), upper = coins.filter((c) => c.up && !c.gone), lower = coins.filter((c) => !c.up && !c.gone);
    for (const c of upper) if (!c.air) c.d += edge - was;
    settle(upper, R, dt); settle(lower, edge + R, dt);
    for (const c of coins) {
      if (c.gone) { c.vz -= 1500 * dt; c.z += c.vz * dt; c.d += 70 * dt; c.a += c.spin * dt; continue; }
      const list = c.up ? upper : lower;
      if (c.air) { c.vz -= 1700 * dt; c.z += c.vz * dt; c.a += c.spin * dt; if (!c.up && c.d < edge + R) c.d += 130 * dt; if (c.z <= THICK * 0.5 || (c.vz < 0 && c.z < THICK * 3.2 && c.z <= THICK * (1 + Math.max(-1, ...onTop(c, list, 0, R * 1.2).map(() => 0))))) land(c, list); continue; }
      const lie = c.level * THICK; if (c.z > lie) { c.vz -= 1500 * dt; c.z = Math.max(lie, c.z + c.vz * dt); if (c.z === lie) c.vz = 0; } else c.z += (lie - c.z) * Math.min(1, dt * 18);
      if (c.up && c.d > edge + R * 0.1) { c.up = false; c.air = true; c.z += H; c.vz = 0; c.spin = between(2, 4); c.a = 0; c.level = 0; }      // over the edge of the shelf
      else if (!c.up && c.d > D + (c.level ? R * 0.25 : 0)) fall(c);
    }
    coins = coins.filter((c) => !c.gone || c.z > -tall * 0.4);
  }
  function fall(c) {
    const { worth, light } = KINDS[c.k], [x, y] = at(c.x, D); c.gone = true; c.vz = 40; c.spin = between(5, 9); run = since < 0.7 ? Math.min(run + 1, 14) : 0; since = 0; won += worth; glow = 1;
    sfx.note(67 + [0, 2, 4, 7, 9][run % 5] + 12 * Math.floor(run / 5), worth > 5 ? 0.3 : 0.12); fly.add(x, y, light, worth > 5 ? 34 : 6, worth > 5 ? 300 : 130); if (worth > 1) notes.push({ x, y: y - R, t: 0, text: `+${worth}` });
    if (worth > 5) for (let k = 0; k < 14; k++) queue.push({ wait: 0.25 + k * 0.07, x: between(-side, side) });      // a green one brings a shower
  }

  // ---- painted once
  const sheet = (wd, hg, paint) => { const c = document.createElement("canvas"), p = c.getContext("2d", { willReadFrequently: true }); c.width = Math.ceil(wd * S); c.height = Math.ceil(hg * S); p.setTransform(S, 0, 0, S, 0, 0); paint(p); return c; };
  const oval = (p, x, y, r, by = TILT) => { p.beginPath(); p.ellipse(x, y, r, r * by, 0, 0, 2 * PI); };
  const stamps = KINDS.map(({ main, dark, light, worth }) => Array.from({ length: TURNS }, (_, turn) => sheet(wide, wide, (p) => {
    const x = wide / 2, y = wide / 2 - THICK * 0.4, t = THICK * 0.8, across = (list) => { const g = p.createLinearGradient(x - R, y - R * TILT, x + R, y + R * TILT); for (const [k, c] of list) g.addColorStop(k, c); return g; };
    p.fillStyle = "rgba(8, 5, 16, 0.1)"; for (const by of [1.2, 1.13, 1.06]) { oval(p, x + R * 0.05, y + t + R * 0.06, R * by); p.fill(); }
    const rim = p.createLinearGradient(x - R, 0, x + R, 0); for (const [k, c] of [[0, dark], [0.25, main], [0.36, light], [0.5, main], [1, dark]]) rim.addColorStop(k, c);
    p.fillStyle = rim; p.beginPath(); p.ellipse(x, y + t, R, R * TILT, 0, 0, PI); p.ellipse(x, y, R, R * TILT, 0, PI, 2 * PI); p.fill();
    p.strokeStyle = dark; p.globalAlpha = 0.4; p.lineWidth = 0.7; for (let k = 1; k < 18; k++) { const a = k * PI / 18, ex = x + Math.cos(a) * R, ey = y + Math.sin(a) * R * TILT; p.beginPath(); p.moveTo(ex, ey); p.lineTo(ex, ey + t); p.stroke(); } p.globalAlpha = 1;
    p.fillStyle = across([[0, light], [0.35, main], [0.75, main], [1, dark]]); oval(p, x, y, R); p.fill();
    p.fillStyle = across([[0, dark], [0.3, main], [0.7, main], [1, light]]); oval(p, x, y, R * 0.8); p.fill(); p.fillStyle = main; oval(p, x, y, R * 0.75); p.fill();
    p.save(); p.translate(x, y); p.scale(1, TILT); p.rotate(turn * 2 * PI / 5 / TURNS + turn * 0.9);      // the mark in the middle: a star, or a cut stone on the green one
    const mark = (off, colour) => { p.fillStyle = colour; p.beginPath(); const many = worth > 5 ? 6 : 10; for (let k = 0; k < many; k++) { const a = k * 2 * PI / many, r = R * (worth > 5 ? 0.46 : k % 2 ? 0.2 : 0.46); p.lineTo(Math.cos(a) * r + off, Math.sin(a) * r + off); } p.fill(); };
    mark(-R * 0.045, light); mark(R * 0.045, dark); mark(0, main); p.restore();
    p.save(); oval(p, x, y, R); p.clip(); p.fillStyle = "rgba(255, 255, 255, 0.2)"; p.beginPath(); p.moveTo(x - R * 0.75, y - R); p.lineTo(x - R * 0.2, y - R); p.lineTo(x - R * 0.7, y + R); p.lineTo(x - R * 1.25, y + R); p.fill(); p.restore();
  })));
  const quad = (p, points) => { p.beginPath(); for (const [x, y] of points) p.lineTo(x, y); p.closePath(); }, out = R * 0.9, topY = Math.max(-tall * 0.485, down(0) - tall * 0.15), foot = Math.min(tall * 0.485, LIP + tall * 0.2);
  const shades = (p, x0, y0, x1, y1, list) => { const g = p.createLinearGradient(x0, y0, x1, y1); list.forEach((c, i) => g.addColorStop(i / (list.length - 1), c)); return g; };
  const cabinet = sheet(w, tall, (p) => {
    p.translate(w / 2, tall / 2); p.fillStyle = "rgba(0, 0, 0, 0.3)"; p.beginPath(); p.roundRect(-side - out - 5, topY + 8, W + 2 * out + 10, foot - topY, 20); p.fill();
    p.fillStyle = shades(p, 0, topY, 0, foot, ["#4a3427", "#33231b", "#241813"]); p.beginPath(); p.roundRect(-side - out, topY, W + 2 * out, foot - topY, 16); p.fill(); p.strokeStyle = "#c59a52"; p.lineWidth = 1.6; p.beginPath(); p.roundRect(-side - out + 5, topY + 5, W + 2 * out - 10, foot - topY - 10, 12); p.stroke();
    const [bx, by] = at(side, 0), roof = topY + tall * 0.05;
    p.fillStyle = shades(p, 0, roof, 0, by, ["#131c26", "#24323f"]); quad(p, [[-side, roof], [side, roof], [side, LIP], [-side, LIP]]); p.fill();
    p.fillStyle = shades(p, 0, by, 0, LIP, ["#2b3d4b", "#4d6577", "#6d8797"]); quad(p, [[-bx, by], [bx, by], [side, LIP], [-side, LIP]]); p.fill();
    p.save(); p.clip(); p.globalAlpha = 0.05; p.strokeStyle = "#fff"; p.lineWidth = 1; for (let k = -30; k <= 30; k++) { p.beginPath(); p.moveTo(...at(k * side / 30, 0)); p.lineTo(...at(k * side / 30, D)); p.stroke(); } p.restore();
    for (const s of [-1, 1]) { p.fillStyle = shades(p, s * side, 0, s * bx, 0, ["#3c5060", "#1a2530"]); quad(p, [[s * side, roof], [s * bx, roof], [s * bx, by], [s * side, LIP]]); p.fill(); }
  });
  const front = sheet(w, tall, (p) => {                                                // what stands before the falling coins: the lip is behind them, the tray before them
    p.translate(w / 2, tall / 2); const y = LIP + (foot - LIP) * 0.52; p.fillStyle = shades(p, 0, y, 0, foot, ["#54392a", "#2a1c15"]); p.beginPath(); p.roundRect(-side - out + 9, y, W + 2 * out - 18, foot - y - 9, [4, 4, 9, 9]); p.fill();
    p.fillStyle = shades(p, -side, 0, side, 0, ["#8c6429", "#f0cf85", "#a97a35", "#f0cf85", "#8c6429"]); p.fillRect(-side - out + 9, y, W + 2 * out - 18, 3);
    p.fillStyle = "#15100d"; p.beginPath(); p.roundRect(-W * 0.14, y + (foot - y) * 0.17, W * 0.28, (foot - y) * 0.6, 7); p.fill(); p.strokeStyle = "#c59a52"; p.lineWidth = 1.2; p.stroke();
  });
  const pit = LIP + (foot - LIP) * 0.55;
  function coin(pen, c) {
    const [x, y] = at(c.x, c.d, c.z + (c.up ? H : 0)), p = near(c.d), lean = c.air || c.gone ? Math.max(0.2, Math.abs(Math.cos(c.a))) : 1;
    if (c.air) { const [sx, sy] = at(c.x, c.d, c.up ? H : 0), high = Math.min(1, c.z / (tall * 0.3)); pen.fillStyle = `rgba(8, 5, 16, ${0.34 - high * 0.22})`; pen.beginPath(); pen.ellipse(sx, sy, R * p * (0.9 + high * 0.3), R * p * p * TILT * (0.9 + high * 0.3), 0, 0, 2 * PI); pen.fill(); }
    const wd = wide * p, hg = wide * p * (c.gone ? 1 : p + (1 - p) * 0.4) * lean; pen.drawImage(stamps[c.k][c.face], x - wd / 2, y - hg / 2 - THICK * p * 0.4, wd, hg);
  }
  const layers = (list) => list.sort((a, b) => a.level - b.level || a.d - b.d);
  return {
    slow: true, dots: 1.6e6,
    frame(pen, dt, { mouse }) {
      since += dt; glow = Math.max(0, glow - dt * 1.6); shown += (won - shown) * Math.min(1, dt * 6); if (won - shown < 0.05) shown = won;
      if ((next -= dt) < 0) { next = mouse?.down ? 0.11 : between(0.5, 0.85); drop(mouse ? mouse.x + between(-6, 6) : Math.sin(clock * 0.43) * W * 0.4 + between(-20, 20)); } else if (mouse?.down) next = Math.min(next, 0.11);
      for (const q of queue) if ((q.wait -= dt) <= 0) drop(q.x); queue = queue.filter((q) => q.wait > 0);
      rest = Math.min(rest + dt, 0.05); while (rest >= 1 / 61) { step(1 / 60); rest = Math.max(0, rest - 1 / 60); }                      // always the same small steps: the pile behaves alike on every screen
      const edge = reach(clock), lower = coins.filter((c) => !c.up && !c.gone && !c.air), upper = coins.filter((c) => c.up && !c.air), air = coins.filter((c) => c.air), gone = coins.filter((c) => c.gone);
      pen.drawImage(cabinet, -w / 2, -tall / 2, w, tall);
      // the shelf: its shadow on the floor, the front and the top
      const [ex, ey] = at(side, edge), [tx, ty] = at(side, edge, H), [bx, by] = at(side, 0, H), [sx, sy] = at(side, edge + R * 1.5);
      pen.fillStyle = shades(pen, 0, ey, 0, sy, ["rgba(6, 8, 14, 0.55)", "rgba(6, 8, 14, 0)"]); quad(pen, [[-ex, ey], [ex, ey], [sx, sy], [-sx, sy]]); pen.fill();
      pen.fillStyle = shades(pen, 0, ty, 0, ey, ["#8d3f37", "#4c1d1b"]); quad(pen, [[-tx, ty], [tx, ty], [ex, ey], [-ex, ey]]); pen.fill();
      pen.fillStyle = shades(pen, 0, by, 0, ty, ["#6d2d29", "#a8544a", "#bd6a5c"]); quad(pen, [[-bx, by], [bx, by], [tx, ty], [-tx, ty]]); pen.fill();
      for (const c of layers(lower)) coin(pen, c);
      pen.strokeStyle = "#f0cf85"; pen.lineWidth = 2; if (!lower.some((c) => c.level > 2)) { pen.beginPath(); pen.moveTo(-tx, ty); pen.lineTo(tx, ty); pen.stroke(); }
      for (const c of layers(upper)) coin(pen, c);
      pen.fillStyle = shades(pen, 0, by - R * 0.9, 0, by + R * 0.5, ["rgba(10, 12, 18, 0.9)", "rgba(10, 12, 18, 0)"]); pen.fillRect(-bx, by - R * 0.9, bx * 2, R * 1.4);      // the fixed wall throws a shadow
      pen.save(); pen.beginPath(); pen.rect(-side, topY + tall * 0.05, W, tall); pen.clip(); for (const c of air.sort((a, b) => b.z - a.z)) coin(pen, c); pen.restore();      // they come out of the roof
      pen.fillStyle = shades(pen, 0, LIP + R * 0.4, 0, pit, ["#17100d", "#0b0706"]); pen.fillRect(-side, LIP + R * 0.5, W, foot - LIP - R * 0.5 - 14);
      const bright = Math.round(glow * 40); pen.fillStyle = shades(pen, -side, 0, side, 0, ["#8c6429", `rgb(${215 + bright} ${180 + bright} ${110 + bright})`, "#a97a35", `rgb(${215 + bright} ${180 + bright} ${110 + bright})`, "#8c6429"]); pen.fillRect(-side, LIP + R * 0.36, W, 5);
      for (const c of gone) coin(pen, c);
      pen.drawImage(front, -w / 2, -tall / 2, w, tall);
      for (let k = 0; k < 25; k++) { const on = (Math.sin(k * 0.52 - clock * 2.2) + 1) / 2, y = topY + tall * 0.026; pen.fillStyle = `rgba(255, 214, 130, ${0.22 + on * 0.5 + glow * 0.28})`; disc(pen, (k - 12) * W / 25, y, Math.max(1.6, tall * 0.0055)); }
      const size = tall * 0.052 * (1 + glow * 0.1); pen.fillStyle = "#ffdf98"; pen.font = `600 ${size}px Georgia, serif`; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillText(Math.round(shown).toLocaleString("en"), 0, LIP + (foot - LIP) * 0.52 + (foot - LIP) * 0.48 * 0.48);
      notes = notes.filter((n) => (n.t += dt) < 1.1); for (const n of notes) { pen.globalAlpha = 1 - n.t / 1.1; pen.fillText(n.text, n.x, n.y - n.t * 40); } pen.globalAlpha = 1; pen.textBaseline = "alphabetic"; fly.draw(pen, dt);
    },
    /** Three coins, one after the other, where you click. */
    poke(x) { for (let k = 0; k < 3; k++) queue.push({ wait: 0.001 + k * 0.08, x: x + (k - 1) * R * 1.3 }); },
  };
}

/** A kaleidoscope: pieces of glass tumble in a turning drum, and mirrors show one slice of it twelve times. */
function mirrorToy(w, tall) {
  const Q = Math.min(w, tall) * 0.485, SLICES = 12, WEDGE = 2 * PI / SLICES, S = 1.5, slice = document.createElement("canvas"), g = slice.getContext("2d", { willReadFrequently: true });
  const drum = Q * 0.56, middle = [Q * 0.5, Q * 0.13], SETS = [[350, 24, 45, 200], [190, 165, 48, 280], [265, 300, 330, 40], [12, 35, 95, 180], [215, 232, 180, 52]];
  slice.width = Math.ceil((Q + 4) * S); slice.height = Math.ceil((Q * Math.sin(WEDGE) + 8) * S);
  let bits = [], hues = any(SETS), turn = Math.random() * 6, speed = 0.32, push = 0, clock = 0, last = null, chime = 0;
  function fill() {
    bits = Array.from({ length: 40 }, (_, k) => {
      const r = Q * between(0.045, 0.13) * (k < 6 ? 1.35 : 1), a = Math.random() * 6.28, d = Math.random() * drum * 0.8, corners = any([0, 3, 4, 5, 6, 6]);
      return { x: Math.cos(a) * d, y: Math.sin(a) * d, px: 0, py: 0, r, a: Math.random() * 6, spin: 0, corners, long: corners === 4 ? between(0.45, 1) : 1, hue: any(hues) + between(-10, 10), light: between(48, 68) };
    }); for (const b of bits) { b.px = b.x; b.py = b.y; }
  }
  function move(dt) {
    const gx = Math.sin(turn) * 620, gy = Math.cos(turn) * 620;                       // seen from inside the drum, it is "down" that goes round
    for (const b of bits) { const vx = (b.x - b.px) * 0.985, vy = (b.y - b.py) * 0.985; b.px = b.x; b.py = b.y; b.x += vx + gx * dt * dt; b.y += vy + gy * dt * dt; b.a += b.spin * dt; b.spin *= 0.985; }
    for (let k = 0; k < 3; k++) {
      for (let i = 0; i < bits.length; i++) for (let j = i + 1; j < bits.length; j++) { const a = bits[i], b = bits[j], dx = b.x - a.x, dy = b.y - a.y, reach = (a.r + b.r) * 0.66, d2 = dx * dx + dy * dy; if (d2 >= reach * reach || !d2) continue; const d = Math.sqrt(d2), p = (reach - d) / d * 0.5; a.x -= dx * p; a.y -= dy * p; b.x += dx * p; b.y += dy * p; const rub = ((b.x - b.px) - (a.x - a.px)) * dy - ((b.y - b.py) - (a.y - a.py)) * dx; a.spin += rub * 0.02 / a.r; b.spin += rub * 0.02 / b.r; }
      for (const b of bits) { const d = Math.hypot(b.x, b.y), most = drum - b.r * 0.5; if (d > most) { b.x *= most / d; b.y *= most / d; b.spin += (speed + push) * 0.05; } }
    }
  }
  function piece(b) {
    g.save(); g.translate(middle[0] + b.x, middle[1] + b.y); g.rotate(b.a); g.scale(1, b.long); const n = b.corners || 28, path = new Path2D(); for (let k = 0; k < n; k++) path.lineTo(Math.cos(k * 2 * PI / n) * b.r, Math.sin(k * 2 * PI / n) * b.r); path.closePath();
    g.globalAlpha = 0.72; g.fillStyle = `hsl(${b.hue} 88% ${b.light}%)`; g.fill(path); g.globalAlpha = 0.5;
    if (b.corners) for (let k = 0; k < n; k++) { g.fillStyle = `hsl(${b.hue + 8} 95% ${b.light + 26 * Math.sin(k * 2.4 + b.a * 2)}%)`; g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(k * 2 * PI / n) * b.r, Math.sin(k * 2 * PI / n) * b.r); g.lineTo(Math.cos((k + 1) * 2 * PI / n) * b.r, Math.sin((k + 1) * 2 * PI / n) * b.r); g.fill(); }
    else { g.fillStyle = `hsl(${b.hue} 100% 86%)`; disc(g, 0, 0, b.r * 0.5); g.fillStyle = `hsl(${b.hue} 90% 40%)`; disc(g, 0, 0, b.r * 0.24); }
    g.globalAlpha = 0.9; g.strokeStyle = `hsl(${b.hue} 100% 88%)`; g.lineWidth = 1.3; g.stroke(path); g.restore();
  }
  fill(); for (let k = 0; k < 90; k++) { turn += 0.01; move(1 / 60); }
  return {
    slow: true, dots: 1.3e6,
    frame(pen, dt, { mouse }) {
      clock += dt; const a = mouse ? Math.atan2(mouse.y, mouse.x) : null; if (mouse && last !== null && Math.hypot(mouse.x, mouse.y) > 20) { const d = Math.atan2(Math.sin(a - last), Math.cos(a - last)); push = clamp(push + d * 1.6, -5, 5); } last = a;
      push *= Math.exp(-dt * 1.5); const go = speed * (0.75 + 0.25 * Math.sin(clock * 0.4)) + push; turn += go * dt; const steps = 2; for (let k = 0; k < steps; k++) move(dt / steps);
      if ((chime -= dt * (0.4 + Math.abs(go))) < 0) { chime = between(0.35, 0.9); sfx.note(79 + any([0, 2, 4, 7, 9, 12]), 0.05 + Math.min(0.08, Math.abs(push) * 0.03)); }
      g.setTransform(S, 0, 0, S, 0, 3 * S); g.fillStyle = `hsl(${hues[3]} 60% 13%)`; g.fillRect(0, -4, Q + 8, Q); const glow = g.createRadialGradient(0, 0, 0, 0, 0, Q); glow.addColorStop(0, `hsl(${hues[1]} 90% 62%)`); glow.addColorStop(0.35, `hsl(${hues[0]} 70% 30%)`); glow.addColorStop(1, "transparent"); g.fillStyle = glow; g.fillRect(0, -4, Q + 8, Q);
      for (const b of bits) piece(b);
      for (let k = 0; k < SLICES; k++) {                                              // every second slice is a mirror picture
        pen.save(); pen.rotate(k * WEDGE + clock * 0.03); if (k % 2) { pen.rotate(WEDGE); pen.scale(1, -1); }
        pen.beginPath(); pen.moveTo(0, -0.6); pen.lineTo(Q * 1.02, -0.6); pen.arc(0, 0, Q, 0, WEDGE); pen.lineTo(0, 0.6); pen.clip(); pen.drawImage(slice, 0, -3, slice.width / S, slice.height / S); pen.restore();
      }
      pen.strokeStyle = "#c9a15a"; pen.lineWidth = 5; pen.beginPath(); pen.arc(0, 0, Q, 0, 6.2832); pen.stroke(); pen.strokeStyle = "rgba(255, 240, 205, 0.7)"; pen.lineWidth = 1.2; pen.beginPath(); pen.arc(0, 0, Q + 1.5, 0, 6.2832); pen.stroke();
    },
    /** Other glass in the drum. */
    poke() { const old = hues; while (hues === old) hues = any(SETS); fill(); push = between(1.5, 2.5) * (Math.random() < 0.5 ? -1 : 1); for (const k of [0, 4, 7, 12]) sfx.note(67 + k, 0.12); },
  };
}

export const WONDERS = {
  clocks: { name: "Wall of clocks", hint: "They dance, then tell the real time. The hands follow your mouse, a click sends a wave.", make: inked(clockToy) },
  gold: { name: "Golden repair", hint: "Click the pot where it should break. Gold makes it whole again, and better than before.", make: goldToy },
  snow: { name: "Snow crystals", hint: "Each one grows in its own weather and is never seen again. Click for a breath of damp air.", make: snowToy },
  rain: { name: "Rainy window", hint: "Wipe the fogged glass with your mouse. Tap it, and the drops let go.", make: inked(rainToy) },
  coins: { name: "Coin pusher", hint: "Coins fall where your mouse is. Click for three, hold to pour. A green one counts for ten and brings a shower.", make: inked(coinsToy) },
  mirror: { name: "Kaleidoscope", hint: "Turn it by moving your mouse in circles. Click for other glass.", make: inked(mirrorToy) },
  plate: { name: "Singing plate", hint: "Sand on a ringing plate finds the still places. Touch the plate for a note that fits there.", make: plateToy },
};
