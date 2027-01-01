// Two toys that run like clockwork: a slime mould that builds a railway, and an airport. How a toy works is told at the top of toys.js.
import { any, between, COLOURS, disc, sparks, rushing } from "./toybox.js";
import { sfx } from "./sound.js";

const clamp = (v, low, high) => Math.max(low, Math.min(high, v)), mix = (a, b, t) => a + (b - a) * t, soft = (t) => t * t * (3 - 2 * t);
const say = (pen, text, x, y, size, align = "left", alpha = 0.8, colour = "#a9a498") => { pen.globalAlpha = alpha; pen.fillStyle = colour; pen.font = `600 ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillText(text, x, y); pen.globalAlpha = 1; };
const sheet = (w, h, sharp = 1, often = false) => { const canvas = document.createElement("canvas"); canvas.width = Math.ceil(w * sharp); canvas.height = Math.ceil(h * sharp); const q = canvas.getContext("2d", { willReadFrequently: often }); q.scale(sharp, sharp); return [canvas, q]; };

// Where the food lay in the well-known experiment of 2010: at the places of the towns around Tokyo (degrees east and north).
const KANTO = [["Tokyo", 139.77, 35.68], ["Yokohama", 139.6, 35.45], ["Chiba", 140.13, 35.58], ["Omiya", 139.6, 35.93], ["Hachioji", 139.3, 35.66], ["Odawara", 139.13, 35.24], ["Mito", 140.48, 36.37], ["Utsunomiya", 139.9, 36.56], ["Takasaki", 139.01, 36.36], ["Narita", 140.36, 35.82], ["Tsukuba", 140.08, 36.1], ["Kumagaya", 139.36, 36.13], ["Kisarazu", 139.95, 35.3], ["Choshi", 140.83, 35.7], ["Kofu", 138.6, 35.68], ["Tateyama", 139.87, 34.99], ["Kashima", 140.66, 36.0], ["Oyama", 139.81, 36.3]];

/** The shortest track that joins all these places: [[x, y, x, y], ...] and its length. It may have junctions between them (a Steiner tree). Found by adding the junction that saves most, again and again: not proven to be the very shortest, but close. */
export function shortest(places) {
  const span = (pts) => { const n = pts.length, far = new Array(n).fill(1e9), by = new Array(n).fill(0), done = new Array(n).fill(false), out = []; let sum = 0, at = 0; done[0] = true; for (let k = 1; k < n; k++) { let best = -1; for (let i = 0; i < n; i++) { if (done[i]) continue; const d = Math.hypot(pts[i][0] - pts[at][0], pts[i][1] - pts[at][1]); if (d < far[i]) { far[i] = d; by[i] = at; } if (best < 0 || far[i] < far[best]) best = i; } done[best] = true; sum += far[best]; out.push([by[best], best]); at = best; } return [sum, out]; };
  const middle = (list) => { let x = 0, y = 0; for (const p of list) { x += p[0] / list.length; y += p[1] / list.length; } for (let k = 0; k < 40; k++) { let sx = 0, sy = 0, m = 0; for (const p of list) { const d = 1 / Math.max(1e-6, Math.hypot(p[0] - x, p[1] - y)); sx += p[0] * d; sy += p[1] * d; m += d; } x = sx / m; y = sy / m; } return [x, y]; };   // the point with the least way to all of them
  const fixed = places.length; let pts = places.map((p) => [...p]), [sum, net] = span(pts);
  for (let round = 0; round < fixed && fixed > 2; round++) {
    const near = pts.map(() => []); for (const [a, b] of net) { near[a].push(b); near[b].push(a); } let best = null, less = sum - 0.01;
    for (let i = 0; i < pts.length; i++) for (let j = 0; j < near[i].length; j++) for (let k = j + 1; k < near[i].length; k++) { const more = [...pts, middle([pts[i], pts[near[i][j]], pts[near[i][k]]])], [len] = span(more); if (len < less) { less = len; best = more; } }
    if (!best) break; pts = best;
    for (let pass = 0; pass < 12; pass++) { [sum, net] = span(pts); const by = pts.map(() => []); for (const [a, b] of net) { by[a].push(b); by[b].push(a); } const keep = pts.map((_, i) => i < fixed || by[i].length > 2); if (keep.includes(false)) { pts = pts.filter((_, i) => keep[i]); continue; } for (let i = fixed; i < pts.length; i++) pts[i] = middle(by[i].map((n) => pts[n])); }
    [sum, net] = span(pts);
  }
  return { lines: net.map(([a, b]) => [...pts[a], ...pts[b]]), long: sum };
}
/** A slime mould. It creeps out as a branching sheet; then food presses liquid through the veins: one with much flow grows, one with little withers (after Tero and others, 2010). The knots and links underneath are never shown as they are. */
function slimeToy(w, tall) {
  const U = Math.min(w, tall * 1.6) / 1000, gap = Math.max(8.5, Math.sqrt((w * tall) / 2500)), cols = Math.floor((w * 0.97) / gap), rows = Math.floor((tall * 0.95) / (gap * 0.87)), N = cols * rows;
  const X = new Float32Array(N), Y = new Float32Array(N), born = new Float32Array(N), parent = new Int32Array(N), below = new Float32Array(N), links = Array.from({ length: N }, () => []), A = [], B = [], flakes = sparks();
  let L, D, taste, trunk, flow, foods, fields, order, age, settled, film, lamp = null, round = 0, verdict = "", gone = 0, drop = null, rest = 0, beat = false, spread = 0, turnOf = 0, veil = null, glow, web, thread, sharp = 0, ideal = null, joined = 0;
  const nearest = (x, y) => { let best = 0, d = 1e9; for (let i = 0; i < N; i++) { const e = (X[i] - x) ** 2 + (Y[i] - y) ** 2; if (e < d) { d = e; best = i; } } return best; };
  function feed(x, y, name = "") { const n = nearest(x, y); if (foods.some((f) => f.n === n)) return; foods.push({ n, name, got: 0, turn: between(0, 6), size: between(0.85, 1.15) }); fields.push(new Float32Array(N)); }
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const i = r * cols + c, o = r % 2, join = (b) => { const e = A.length; A.push(i); B.push(b); links[i].push(b, e); links[b].push(i, e); }; if (c + 1 < cols) join(i + 1); if (r + 1 < rows) { if (c + o < cols) join(i + cols + o); if (c + o - 1 >= 0) join(i + cols + o - 1); } }
  function start() {
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const i = r * cols + c; X[i] = (c + (r % 2) * 0.5 - cols / 2 + 0.25 + between(-0.42, 0.42)) * gap; Y[i] = ((r - rows / 2 + 0.5) * 0.87 + between(-0.4, 0.4)) * gap; }
    L = new Float32Array(A.length); D = new Float32Array(A.length); trunk = new Int32Array(N).fill(-1); flow = new Float32Array(A.length); taste = Float32Array.from(A, () => between(0.72, 1.28)); foods = []; fields = []; age = 0; settled = 0; film = 1; verdict = ""; gone = 0; spread = 0; if (glow) glow.clearRect(-w / 2, -tall / 2, w, tall);
    if (round++ % 2 === 0) for (const [name, east, north] of KANTO) feed(((east - 139.72) / 2.5) * w * 0.94, ((35.8 - north) / 1.75) * tall * 0.88, name);
    else for (let tries = 0; foods.length < 15 && tries < 500; tries++) { const x = between(-0.44, 0.44) * w, y = between(-0.4, 0.4) * tall; if (!foods.some((f) => Math.hypot(X[f.n] - x, Y[f.n] - y) < Math.sqrt(w * tall) * 0.16)) feed(x, y); }
    // how fast the front creeps: in broad lobes, and quicker where it smells food
    const waves = Array.from({ length: 7 }, () => [between(-1, 1), between(-1, 1), between(0, 6.28), between(0.012, 0.045) / (U + 0.15)]), reach = Math.sqrt(w * tall) * 0.1;
    const quick = Float32Array.from({ length: N }, (_, i) => { let v = 0; for (const [a, b, c, f] of waves) v += Math.sin((X[i] * a + Y[i] * b) * f + c); let smell = 0; for (const f of foods) smell = Math.max(smell, Math.exp(-((X[f.n] - X[i]) ** 2 + (Y[f.n] - Y[i]) ** 2) / (2 * reach * reach))); return Math.exp(v * 0.3) * (0.75 + 0.7 * smell) * between(0.55, 1.6); });
    for (let e = 0; e < A.length; e++) L[e] = Math.hypot(X[A[e]] - X[B[e]], Y[A[e]] - Y[B[e]]) / gap;
    born.fill(1e9); parent.fill(-1); const seed = foods[0].n, done = new Uint8Array(N), heap = [[0, seed]]; born[seed] = 0; order = [];
    const up = (x) => { let i = heap.push(x) - 1; while (i) { const p = (i - 1) >> 1; if (heap[p][0] <= heap[i][0]) break; [heap[p], heap[i]] = [heap[i], heap[p]]; i = p; } }, take = () => { const top = heap[0], x = heap.pop(); if (heap.length) { heap[0] = x; let i = 0; for (;;) { let k = i * 2 + 1; if (k >= heap.length) break; if (k + 1 < heap.length && heap[k + 1][0] < heap[k][0]) k++; if (heap[i][0] <= heap[k][0]) break; [heap[k], heap[i]] = [heap[i], heap[k]]; i = k; } } return top; };
    while (heap.length) { const [t, i] = take(); if (done[i]) continue; done[i] = 1; order.push(i); for (let j = 0; j < links[i].length; j += 2) { const n = links[i][j], s = t + L[links[i][j + 1]] / quick[n]; if (s < born[n]) { born[n] = s; parent[n] = i; trunk[n] = links[i][j + 1]; up([s, n]); } } }
    const whole = 11 / born[order[N - 1]]; for (let i = 0; i < N; i++) born[i] *= whole;
    for (let e = 0; e < A.length; e++) D[e] = 0.03 * taste[e]; for (let i = 0; i < N; i++) if (trunk[i] >= 0) D[trunk[i]] = 0.22;
  }
  function press(alive, reached) {                                // the pressure in every knot, for each food as the source in turn
    const k = reached.length, C = new Float32Array(A.length); for (let e = 0; e < A.length; e++) if (born[A[e]] <= age && born[B[e]] <= age) C[e] = D[e] / L[e];
    const inflow = new Float32Array(N);
    for (const f of reached) {
      const p = fields[foods.indexOf(f)]; for (const g of reached) inflow[g.n] = g === f ? 1 : -1 / (k - 1);
      for (let sweep = 0; sweep < 2; sweep++) for (let m = 0; m < alive; m++) { const i = order[sweep ? alive - 1 - m : m], l = links[i]; let up = inflow[i], down = 0; for (let j = 0; j < l.length; j += 2) { const c = C[l[j + 1]]; up += c * p[l[j]]; down += c; } if (down) p[i] += (up / down - p[i]) * 1.75; }
      for (let e = 0; e < A.length; e++) if (C[e]) { const q = C[e] * (p[A[e]] - p[B[e]]); flow[e] += q * q; }
    }
  }
  function judge() {                                              // how much longer than the shortest net?
    let tubes = 0; for (let e = 0; e < A.length; e++) if (D[e] > 0.1) tubes += L[e] * gap;
    verdict = `All ${foods.length} joined, with ${(tubes / (ideal?.long || 1)).toFixed(1)} × as much track as the shortest net`;
  }
  /** Veins as smooth curves: at every knot the two thickest flow into each other, the others join them. pick chooses which widths are wanted. */
  function veins(pen, wide, pick, passes) {
    const heaps = Array.from({ length: 14 }, () => []), put = (v, ...p) => heaps[Math.min(13, Math.floor(v * 1.6))].push(p);
    for (let i = 0; i < N; i++) {
      if (born[i] > age) continue; const l = links[i]; let a = -1, b = -1; for (let j = 1; j < l.length; j += 2) { const v = wide[l[j]]; if (!v) continue; if (a < 0 || v > wide[l[a]]) { b = a; a = j; } else if (b < 0 || v > wide[l[b]]) b = j; }
      if (a < 0) continue; const mid = (j) => [(X[i] + X[l[j - 1]]) / 2, (Y[i] + Y[l[j - 1]]) / 2], [ax, ay] = mid(a);
      if (b < 0) { if (pick(wide[l[a]])) put(wide[l[a]], ax, ay, (ax + X[i]) / 2, (ay + Y[i]) / 2, X[i], Y[i]); continue; }
      const [bx, by] = mid(b), v = (wide[l[a]] + wide[l[b]]) / 2; if (pick(v)) put(v, ax, ay, X[i], Y[i], bx, by); const jx = (ax + bx + 2 * X[i]) / 4, jy = (ay + by + 2 * Y[i]) / 4;
      if (l.length > 4) for (let j = 1; j < l.length; j += 2) if (j !== a && j !== b && wide[l[j]] && pick(wide[l[j]])) { const [cx, cy] = mid(j); put(wide[l[j]], cx, cy, (cx + X[i]) / 2, (cy + Y[i]) / 2, jx, jy); }
    }
    pen.lineCap = pen.lineJoin = "round"; for (const [grow, more, colour, from] of passes) heaps.forEach((heap, k) => { if (!heap.length || k < from) return; pen.beginPath(); for (const p of heap) { pen.moveTo(p[0], p[1]); pen.quadraticCurveTo(p[2], p[3], p[4], p[5]); } pen.strokeStyle = colour; pen.lineWidth = ((k + 0.6) / 1.6) * grow + more; pen.stroke(); });
  }
  const wide = new Float32Array(A.length), TINTS = ["#ddb022", "#d8aa1f", "#e2b526", "#d3a41c"], S = 0.42 + U * 0.62, thin = 2.1 * S;
  const [soft1, puff] = sheet(48, 48); { const g = puff.createRadialGradient(24, 24, 0, 24, 24, 24); g.addColorStop(0, "rgba(255,222,84,1)"); g.addColorStop(0.45, "rgba(255,214,64,.55)"); g.addColorStop(1, "rgba(255,205,50,0)"); puff.fillStyle = g; puff.fillRect(0, 0, 48, 48); }
  start();
  return {
    slow: true, dots: 2.2e6,
    poke(x, y) { drop = { x, y, held: 0 }; },
    drop(x, y) { if (gone) return; feed(clamp(x, -w * 0.46, w * 0.46), clamp(y, -tall * 0.44, tall * 0.44)); settled = Math.min(settled, 2); verdict = ""; flakes.add(x, y, "#e9d9a8", 10, 90 * U + 30, 2); sfx.tock(4); },
    frame(pen, dt, { time, mouse }) {
      age += dt; if (drop) { if (!mouse?.down) { this.drop(drop.x, drop.y); drop = null; } else if ((drop.held += dt) > 0.25) drop = null; }          // a short click is food, a long one is the lamp
      lamp = mouse?.down && !drop ? mouse : null; const bright = 95 * U + 14;
      if (pen.canvas instanceof HTMLCanvasElement && Math.abs(pen.getTransform().a - sharp) > 0.01) { sharp = pen.getTransform().a; [veil, glow] = sheet(w, tall, sharp); [web, thread] = sheet(w, tall, sharp, true); for (const q of [glow, thread]) q.translate(w / 2, tall / 2); spread = 0; turnOf = 0; }
      let alive = 0, high = N; while (alive < high) { const m = (alive + high) >> 1; if (born[order[m]] <= age) alive = m + 1; else high = m; }
      const reached = foods.filter((f) => born[f.n] <= age), all = alive === N; for (const f of reached) { if (!f.got) { sfx.chime(foods.indexOf(f) % 10, 0.22); flakes.add(X[f.n], Y[f.n], "#f6d547", 12, 110 * U + 30, 2.2); } f.got = Math.min(1, f.got + dt * 1.6); }
      rest += dt; beat = !beat;                                    // the sums are done for every second picture: that is plenty
      if (beat && reached.length > 1) {
        flow.fill(0); press(alive, reached); const pace = Math.min(0.12, rest) * (all ? 1.25 : 0.45);
        for (let e = 0; e < A.length; e++) {
          if (!flow[e] && !D[e]) continue; const q = Math.sqrt(flow[e]) ** 1.45 * taste[e]; let goal = (1.9 * q) / (0.55 + q), quick = pace;
          if (lamp && Math.hypot((X[A[e]] + X[B[e]]) / 2 - lamp.x, (Y[A[e]] + Y[B[e]]) / 2 - lamp.y) < bright) { goal = 0; quick = rest * 5; }
          D[e] = Math.max(0.004, D[e] + (goal - D[e]) * Math.min(0.5, quick));
        }
        if (all) {
          film = Math.max(0, film - rest * 0.3); settled += rest; if (settled > 14 && !verdict) { judge(); sfx.party(); } if (settled > 25 && !lamp) gone += rest * 0.8;
          const fixed = new Set(foods.map((f) => f.n)), pull = Math.min(0.4, rest * 1.5) * clamp(1.6 - settled * 0.3, 0, 1);              // tubes pull themselves smooth, but not straight
          for (let i = 0; i < N; i++) { if (fixed.has(i)) continue; const l = links[i]; let sx = 0, sy = 0, m = 0; for (let j = 0; j < l.length; j += 2) { const d = D[l[j + 1]]; if (d > 0.03) { const v = d * d; sx += X[l[j]] * v; sy += Y[l[j]] * v; m += v; } } if (m > 0.002) { X[i] += (sx / m - X[i]) * pull; Y[i] += (sy / m - Y[i]) * pull; } }
          for (let e = 0; e < A.length; e++) L[e] = Math.max(0.25, Math.hypot(X[A[e]] - X[B[e]], Y[A[e]] - Y[B[e]]) / gap);
        }
      }
      if (beat) rest = 0;
      if (!veil) return;                                           // fast forward draws nothing
      const show = 1 - clamp(gone, 0, 1); pen.fillStyle = "#13120d"; pen.fillRect(-w / 2, -tall / 2, w, tall);
      if (lamp) { const g = pen.createRadialGradient(lamp.x, lamp.y, 0, lamp.x, lamp.y, bright * 1.25); g.addColorStop(0, "rgba(200,225,255,.55)"); g.addColorStop(1, "rgba(200,225,255,0)"); pen.fillStyle = g; disc(pen, lamp.x, lamp.y, bright * 1.25); }
      for (; spread < alive; spread++) { const i = order[spread]; glow.fillStyle = TINTS[i % 4]; disc(glow, X[i], Y[i], gap * (0.85 + (i % 7) * 0.07)); }
      if (film > 0) { pen.globalAlpha = 0.34 * film * show; pen.drawImage(veil, -w / 2, -tall / 2, w, tall); }
      if (joined !== foods.length) { joined = foods.length; ideal = shortest(foods.map((f) => [X[f.n], Y[f.n]])); }
      for (let m = alive - 1; m >= 0 && born[order[m]] > age - 1.1; m--) { const i = order[m], young = 1 - (age - born[i]) / 1.1; pen.globalAlpha = 0.62 * young * young; const r = gap * (1.1 + 1.1 * Math.min(1, (1 - young) * 5)); pen.drawImage(soft1, X[i] - r, Y[i] - r, r * 2, r * 2); }
      pen.globalAlpha = show;
      if (film > 0) { below.fill(0); for (let m = alive - 1; m > 0; m--) { const i = order[m]; below[i] += 1; below[parent[i]] += below[i]; } }
      wide.fill(0); if (film > 0) for (let m = 1; m < alive; m++) { const i = order[m]; wide[trunk[i]] = Math.min(6.2, 0.35 + 0.3 * below[i] ** 0.52) * S * Math.min(1, film * 1.4) * Math.min(1, (age - born[i]) * 1.5 + 0.2); }
      const tube = clamp((settled - 0.2) * 0.5, 0, 1); for (let e = 0; e < A.length; e++) if (D[e] > 0.035) { const v = Math.sqrt(D[e]) * 6.6 * S * (trunk[A[e]] === e || trunk[B[e]] === e ? Math.max(tube, 0.55) : tube) * (1 + 0.11 * Math.sin(time * 0.0035 - born[A[e]] * 2.2)); if (v > wide[e] && v > 0.45 && born[A[e]] <= age && born[B[e]] <= age) wide[e] = v; }
      if (!(turnOf++ % 2)) { thread.clearRect(-w / 2, -tall / 2, w, tall);
        thread.globalAlpha = (0.45 + 0.5 * (1 - film)); thread.strokeStyle = "#6db7ff"; thread.lineWidth = 1.6 + U; thread.lineCap = "round"; thread.setLineDash([7 + 3 * U, 6 + 3 * U]); thread.beginPath(); for (const [x0, y0, x1, y1] of ideal.lines) { thread.moveTo(x0, y0); thread.lineTo(x1, y1); } thread.stroke(); thread.setLineDash([]); thread.globalAlpha = 1;          // the shortest net, behind the veins
        veins(thread, wide, () => true, [[1.25, 1.6, "#7d5b10", Math.floor(thin * 1.6)], [1, 0, "#f3c62c", 0], [0.34, 0, "#fff0a6", 5]]); }        // the processor paints the veins, 15 times a second. MEASURED at full size: painted by the graphics chip they took 11 to 14% of it and up to 530 MB
      pen.drawImage(web, -w / 2, -tall / 2, w, tall);
      for (const f of foods) {
        const x = X[f.n], y = Y[f.n], r = (6 + 6 * U) * f.size; if (f.got) { pen.fillStyle = "#7d5b10"; const R = r * (1 + 0.35 * f.got + 0.07 * Math.sin(time * 0.004 + f.turn)); disc(pen, x, y, R + 1.2); pen.fillStyle = "#f3c62c"; disc(pen, x, y, R); }
        pen.fillStyle = f.got ? "#c08a3c" : "#e6d3a3"; pen.beginPath(); pen.ellipse(x, y, r * 0.95, r * 0.68, f.turn, 0, 6.2832); pen.fill(); pen.strokeStyle = "rgba(90,60,20,.6)"; pen.lineWidth = 1.2; pen.beginPath(); pen.moveTo(x - Math.cos(f.turn) * r * 0.6, y - Math.sin(f.turn) * r * 0.6); pen.lineTo(x + Math.cos(f.turn) * r * 0.6, y + Math.sin(f.turn) * r * 0.6); pen.stroke();
        if (f.name && w > 520) { pen.font = `600 ${11 + U * 2}px "Segoe UI", sans-serif`; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillStyle = "rgba(19,18,13,.8)"; for (const [ox, oy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) pen.fillText(f.name, x + ox, y + r * 1.5 + 10 + oy); say(pen, f.name, x, y + r * 1.5 + 10, 11 + U * 2, "center", 0.95 * show, "#f4eedc"); pen.globalAlpha = show; }
      }
      flakes.draw(pen, dt); pen.globalAlpha = 1;
      say(pen, verdict || (alive < N ? "Slime mould looking for food" : "Tubes that carry little wither away"), -w / 2 + 14, tall / 2 - 15, Math.max(11, 14 * U + 2), "left", 0.9 * show, "#d9cfae");
      { const size = Math.max(11, 14 * U + 2), y = tall / 2 - 15, x = w / 2 - 14; say(pen, "Shortest net", x, y, size, "right", 0.9 * show, "#8fc7ff"); pen.globalAlpha = show; pen.fillStyle = "#6db7ff"; for (let k = 0; k < 3; k++) pen.fillRect(x - size * (8.7 - k * 0.8), y - 1, size * 0.5, 2.4); pen.globalAlpha = 1; }
      if (gone > 1.3) { start(); joined = 0; }
    },
  };
}

const LINES = [["Curlicue", "#d8412f"], ["Koala", "#3f9b6c"], ["Comet", "#4668d6"], ["Biscuit", "#eab021"], ["Lagoon", "#62b5e0"], ["Violet", "#a05cb8"], ["Flamingo", "#f09aa6"]];
/** An airport from above: landing at the top, taking off at the bottom, and a tower that gives everybody their turn. */
function airportToy(w, tall) {
  const U = Math.min(w / 1000, tall / 620), P = 62 * U, land = -0.25 * tall, back = -0.43 * tall, lane = -0.085 * tall, stand = 0.035 * tall, house = 0.1 * tall, leave = 0.355 * tall, left = -0.45 * w, right = 0.44 * w;
  const many = Math.max(3, Math.min(8, Math.floor((w * 0.62) / (P * 1.35)))), gates = Array.from({ length: many }, (_, i) => ({ x: mix(-0.33 * w, 0.27 * w, i / (many - 1)), plane: null })), bits = sparks();
  /** Points with rounded corners become a track: at(s) tells the place and the direction after s pixels. */
  function track(points, r) {
    const xs = [points[0][0]], ys = [points[0][1]], add = (x, y) => { const px = xs[xs.length - 1], py = ys[ys.length - 1], n = Math.ceil(Math.hypot(x - px, y - py) / 6); for (let k = 1; k <= n; k++) { xs.push(mix(px, x, k / n)); ys.push(mix(py, y, k / n)); } };
    for (let i = 1; i < points.length - 1; i++) { const [a, b, c] = [points[i - 1], points[i], points[i + 1]], da = Math.hypot(a[0] - b[0], a[1] - b[1]), dc = Math.hypot(c[0] - b[0], c[1] - b[1]), q = Math.min(r, da / 2, dc / 2), s = [mix(b[0], a[0], q / da), mix(b[1], a[1], q / da)], e = [mix(b[0], c[0], q / dc), mix(b[1], c[1], q / dc)]; add(...s); for (let k = 1; k <= 8; k++) { const t = k / 8, u = 1 - t; add(u * u * s[0] + 2 * u * t * b[0] + t * t * e[0], u * u * s[1] + 2 * u * t * b[1] + t * t * e[1]); } }
    add(...points[points.length - 1]); const far = [0]; for (let i = 1; i < xs.length; i++) far.push(far[i - 1] + Math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]));
    const long = far[far.length - 1], find = (s) => { let a = 0, b = far.length - 1; while (a < b - 1) { const m = (a + b) >> 1; if (far[m] <= s) a = m; else b = m; } return a; };
    return { long, at(s) { s = clamp(s, 0, long); const i = find(s), t = (s - far[i]) / (far[i + 1] - far[i] || 1), i0 = Math.max(0, i - 1), i1 = Math.min(xs.length - 1, i + 2); return [mix(xs[i], xs[i + 1], t), mix(ys[i], ys[i + 1], t), Math.atan2(ys[i1] - ys[i0], xs[i1] - xs[i0])]; }, where(test) { for (let i = 0; i < xs.length; i++) if (test(xs[i], ys[i])) return far[i]; return long; } };
  }
  const bend = (land - back) / 2, circle = track([[w / 2 + 70, back], [left + bend, back], [left - bend * 0.35, back], [left - bend * 0.35, land], [left + bend, land], [w / 2 + 70, land], [w / 2 + 70 + bend, land], [w / 2 + 70 + bend, back], [w / 2 + 70, back]], bend), choice = circle.where((x, y) => y > land - 1 && x > left + bend * 0.4), touch = -0.3 * w, touchS = circle.where((x, y) => y > land - 1 && x > touch);
  const planes = [], radio = []; let next = 2, wanted = 0, day = between(0.1, 0.4), sweep = 0, handled = 0;
  const tell = (text) => { radio.unshift({ text, age: 0 }); radio.length = Math.min(radio.length, 2); sfx.tick(6, 0.1); };
  function plane(stage) { const line = Math.floor(Math.random() * LINES.length), p = { stage, line, call: `${LINES[line][0]} ${Math.floor(between(10, 990))}`, s: 0, v: 0, alt: 0, x: 0, y: 0, a: 0, wait: 0, stuck: 0, round: 0 }; planes.push(p); return p; }
  gates.forEach((g, i) => { if (i % 2 === 0) { const p = plane("gate"); Object.assign(p, { gate: g, x: g.x, y: stand, a: Math.PI / 2, wait: 3 + i * 3.2, whole: 14 }); g.plane = p; } });
  { const p = plane("air"); p.s = circle.long * 0.12; p.alt = 1; p.v = 170 * U; }

  // what never changes is painted once: grass, runways, terminal; and a second sheet with the lights for the night
  const [ground, g] = sheet(w, tall), [lights, l] = sheet(w, tall);
  for (const q of [g, l]) q.translate(w / 2, tall / 2);
  g.fillStyle = "#5f8f57"; g.fillRect(-w / 2, -tall / 2, w, tall); for (let i = 0; i < 260; i++) { g.fillStyle = any(["rgba(255,255,255,.035)", "rgba(0,40,0,.06)"]); g.beginPath(); g.ellipse(between(-0.5, 0.5) * w, between(-0.5, 0.5) * tall, between(10, 60) * U, between(5, 18) * U, 0, 0, 6.3); g.fill(); }
  const strip = (points, wide, colour, dash) => { g.strokeStyle = colour; g.lineWidth = wide; g.lineJoin = "round"; g.lineCap = "butt"; g.setLineDash(dash || []); g.beginPath(); points.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); g.setLineDash([]); };
  const way = [[right, land], [right, lane], [left, lane], [left, leave]];
  strip(way, 40 * U, "#8d9196"); g.fillStyle = "#9a9ea3"; g.fillRect(-0.39 * w, lane, 0.72 * w, house - lane + 8 * U); strip(way, 1.6 * U, "#e7c84a"); for (const { x } of gates) strip([[x, lane], [x, stand + P * 0.45]], 1.4 * U, "#e7c84a");
  for (const y of [land, leave]) {
    const x0 = -0.48 * w, x1 = 0.48 * w, h = 50 * U; g.fillStyle = "#3f4347"; g.fillRect(x0, y - h / 2, x1 - x0, h); g.fillStyle = "#f3f3ee"; g.fillRect(x0, y - h / 2 + 2 * U, x1 - x0, 1.3 * U); g.fillRect(x0, y + h / 2 - 3.3 * U, x1 - x0, 1.3 * U); strip([[x0 + 100 * U, y], [x1 - 60 * U, y]], 2 * U, "#f3f3ee", [22 * U, 16 * U]); for (let k = 0; k < 6; k++) g.fillRect(x0 + 12 * U, y - h / 2 + (6 + k * 7) * U, 34 * U, 3.4 * U);
    g.save(); g.translate(x0 + 72 * U, y); g.rotate(Math.PI / 2); g.font = `700 ${19 * U}px "Segoe UI", sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(y === land ? "09L" : "09R", 0, 0); g.restore();
    for (let x = x0; x <= x1; x += 26 * U) { l.fillStyle = "#fff6cf"; disc(l, x, y - h / 2 - 3 * U, 1.7 * U); disc(l, x, y + h / 2 + 3 * U, 1.7 * U); } l.fillStyle = "#58e08a"; for (let k = -3; k <= 3; k++) disc(l, x0, y + k * 7 * U, 2 * U);
  }
  for (let i = 0; i < 40; i++) { l.fillStyle = "#5fa8ff"; const x = mix(left, right, i / 39); disc(l, x, lane - 22 * U, 1.5 * U); }
  g.fillStyle = "rgba(0,0,0,.2)"; g.fillRect(-0.38 * w + 6 * U, house + 7 * U, 0.7 * w, 52 * U); g.fillStyle = "#dfe3e6"; g.beginPath(); g.roundRect(-0.38 * w, house, 0.7 * w, 50 * U, 10 * U); g.fill(); g.fillStyle = "#c3cad0"; g.beginPath(); g.roundRect(-0.37 * w, house + 9 * U, 0.68 * w, 32 * U, 8 * U); g.fill();
  for (let x = -0.36 * w; x < 0.29 * w; x += 30 * U) { g.fillStyle = "#8fb9d3"; g.fillRect(x, house + 14 * U, 18 * U, 22 * U); l.fillStyle = "rgba(255,226,140,.9)"; l.fillRect(x, house + 14 * U, 18 * U, 22 * U); }
  gates.forEach(({ x }, i) => { g.fillStyle = "#b9c0c6"; g.fillRect(x + P * 0.2, stand + P * 0.12, 9 * U, house - stand - P * 0.12 + 3 * U); g.fillRect(x + P * 0.06, stand + P * 0.12, P * 0.2, 8 * U); g.fillStyle = "#5a6168"; g.font = `700 ${11 * U}px "Segoe UI", sans-serif`; g.textAlign = "center"; g.fillText(String(i + 1), x - P * 0.36, house - 5 * U); });
  const road = house + 74 * U, park = road + 17 * U; strip([[-w / 2, road], [w / 2, road]], 17 * U, "#565b60"); strip([[-w / 2, road], [w / 2, road]], 1.2 * U, "#e8e8e0", [9 * U, 9 * U]);
  if (leave - 34 * U - park > 14 * U) { g.fillStyle = "#6f757a"; g.fillRect(-0.34 * w, park, 0.6 * w, 22 * U); for (let x = -0.335 * w; x < 0.25 * w; x += 13 * U) if (Math.random() < 0.75) { g.fillStyle = any([...COLOURS, "#f0f0ec", "#30343a", "#c5cad0"]); g.fillRect(x, park + 3 * U, 8 * U, 16 * U); g.fillStyle = "rgba(20,30,40,.55)"; g.fillRect(x + 1 * U, park + 7 * U, 6 * U, 3.4 * U); } }
  for (let i = 0; i < 46; i++) { const x = between(-0.49, 0.49) * w, y = any([between(-0.5, -0.33), between(-0.18, -0.145), between(0.42, 0.5)]) * tall, r = between(4, 8) * U; if (y > lane - 60 * U && Math.abs(y - lane) < 30 * U) continue; if (Math.abs(Math.abs(x) - Math.abs(left)) < 34 * U) continue; g.fillStyle = "rgba(0,0,0,.18)"; disc(g, x + 2 * U, y + 3 * U, r); g.fillStyle = any(["#3f7443", "#4b8549", "#386a40"]); disc(g, x, y, r); }
  const tx = 0.375 * w, ty = house + 24 * U; g.fillStyle = "rgba(0,0,0,.22)"; disc(g, tx + 8 * U, ty + 10 * U, 20 * U); g.fillStyle = "#cfd5da"; disc(g, tx, ty, 20 * U); g.fillStyle = "#5d8ba8"; disc(g, tx, ty, 14.5 * U); g.fillStyle = "#e8ecef"; disc(g, tx, ty, 9 * U); l.fillStyle = "rgba(255,240,180,.8)"; disc(l, tx, ty, 14 * U);

  const models = LINES.map(([, colour]) => {                      // the planes, seen from above, nose to the right
    const [canvas, q] = sheet(P * 1.1, P * 1.1, 2); q.translate(P * 0.55, P * 0.55); q.scale(P / 100, P / 100);
    const shape = (fill, ...points) => { q.fillStyle = fill; q.beginPath(); points.forEach(([x, y], i) => (i ? q.lineTo(x, y) : q.moveTo(x, y))); q.closePath(); q.fill(); };
    for (const s of [1, -1]) { shape("#d4dade", [14, 5 * s], [-8, 48 * s], [-17, 48 * s], [-8, 5 * s]); shape(colour, [-6, 44 * s], [-8, 48 * s], [-17, 48 * s], [-16, 44 * s]); shape("#cbd2d7", [-34, 3 * s], [-44, 18 * s], [-50, 18 * s], [-46, 3 * s]); q.fillStyle = "#7d858c"; q.beginPath(); q.roundRect(-3, 18 * s - 3, 14, 6, 3); q.fill(); }
    q.fillStyle = "#f8f9f7"; q.beginPath(); q.moveTo(50, 0); q.bezierCurveTo(46, -6.5, 38, -6.5, 30, -6.5); q.lineTo(-34, -6); q.lineTo(-50, -1.5); q.lineTo(-50, 1.5); q.lineTo(-34, 6); q.lineTo(30, 6.5); q.bezierCurveTo(38, 6.5, 46, 6.5, 50, 0); q.fill();
    shape("#33414d", [44, -3.4], [40, -4.6], [40, 4.6], [44, 3.4]); shape(colour, [-30, 0], [-50, -2.6], [-53, 0], [-50, 2.6]); q.fillStyle = colour; q.fillRect(-26, -1.4, 58, 2.8); return canvas;
  });
  const [shade, sh] = sheet(P * 1.1, P * 1.1); sh.drawImage(models[0], 0, 0, P * 1.1, P * 1.1); sh.globalCompositeOperation = "source-in"; sh.fillStyle = "#000"; sh.fillRect(0, 0, P * 2, P * 2);
  const cars = Array.from({ length: 6 }, (_, i) => ({ x: between(-0.5, 0.5) * w, way: i % 2 ? 1 : -1, v: between(38, 62) * U, colour: any(COLOURS) }));

  const rolling = (p) => p.stage === "roll" && p.s < p.off, departing = (p) => p.stage === "off";
  const blocked = (p) => planes.some((o) => { if (o === p || o.stage === "air" || o.stage === "gate" || o.alt > 0.05) return false; const dx = o.x - p.x, dy = o.y - p.y, d = Math.hypot(dx, dy); return d < P * 1.3 && dx * Math.cos(p.a) + dy * Math.sin(p.a) > d * 0.55; });
  const glide = (p, goal, dt, up = 60, down = 130) => { p.v += clamp(goal - p.v, -down * U * dt, up * U * dt); };
  function move(p, dt) {
    if (p.stage === "air") {
      let space = 1e9; for (const o of planes) if (o !== p && o.stage === "air") { const d = (o.s - p.s + circle.long) % circle.long; if (d < space) space = d; }
      glide(p, (space < P * 2.6 ? 95 : p.s > choice * 0.8 && p.s < touchS ? 165 : 190) * U, dt, 120, 120); const was = p.s; p.s += p.v * dt;
      if (was < choice && p.s >= choice) {
        const gate = gates.filter((x) => !x.plane).sort(() => Math.random() - 0.5)[0];
        if (gate && !p.wave && !planes.some(rolling)) { p.gate = gate; gate.plane = p; p.cleared = true; tell(`${p.call}, cleared to land. Gate ${gates.indexOf(gate) + 1}.`); }
        else { tell(`${p.call}, go around${gate ? "." : ", no gate is free."}`); p.wave = false; p.round++; sfx.whoosh(0.2); }
      }
      p.alt += clamp((p.cleared ? clamp((touchS - p.s) / (touchS - choice), 0, 1) * 0.5 : p.s > choice * 0.82 && p.s < choice ? 0.5 : 1) - p.alt, -dt * 1.3, dt * 0.5);
      if (p.cleared && p.s >= touchS) {
        p.stage = "roll"; p.cleared = false; p.track = track([[touch, land], [right, land], [right, lane], [p.gate.x, lane], [p.gate.x, stand]], 34 * U); p.s = 0; p.off = p.track.where((x, y) => y > land + P * 0.75); p.v = 260 * U; p.alt = 0; sfx.thud(0.2); bits.add(touch - P * 0.1, land, "#d9d9d4", 14, 55 * U, 5 * U);
      }
      if (p.s > circle.long) p.s -= circle.long; [p.x, p.y, p.a] = circle.at(p.s); return;
    }
    if (p.stage === "gate") {
      p.wait -= dt; if (p.wait > 0) return;
      if (planes.some((o) => o !== p && ["roll", "taxi", "push"].includes(o.stage) && Math.abs(o.y - lane) < P && o.x > p.x - P * 1.2 && o.x < p.x + P * 3)) return;
      p.stage = "push"; p.s = 0; p.v = 0; p.track = track([[p.x, stand], [p.x, lane], [p.x + P * 0.9, lane]], 34 * U); tell(`${p.call}, push back approved.`); return;
    }
    if (p.stage === "push") { glide(p, 30 * U, dt); p.s += p.v * dt; const [x, y, a] = p.track.at(p.s); p.x = x; p.y = y; p.a = a + Math.PI; if (p.s >= p.track.long) { p.stage = "taxi"; p.gate.plane = null; p.v = 0; p.s = 0; p.track = track([[p.x, lane], [left, lane], [left, leave], [w / 2 + 260 * U, leave]], 34 * U); p.hold = p.track.where((x2, y2) => y2 > leave - P * 1.15); p.line2 = p.track.where((x2, y2) => y2 > leave - 1); } return; }
    // on the ground: taxi in, taxi out, take off
    const jam = blocked(p); p.stuck = jam && p.v < 1 ? p.stuck + dt : 0; let goal = jam && p.stuck < 30 ? 0 : 74 * U;
    if (p.stage === "roll") {
      const rest = p.track.where((x) => x > right - 60 * U) - p.s; if (rest > 0) goal = Math.max(74 * U, Math.min(260 * U, Math.sqrt(2 * 95 * U * rest)));
      const end = p.track.long - p.s; if (end < 60 * U) goal = Math.min(goal, 12 * U + end * 0.9);
      glide(p, goal, dt, 60, 170); p.s += p.v * dt;
      if (p.s >= p.track.long - 0.5) { p.stage = "gate"; p.whole = p.wait = between(11, 19); handled++; tell(`${p.call} is at the gate.`); sfx.chime(4, 0.2); sfx.chime(2, 0.2, 0.25); }
    } else if (p.stage === "taxi") {
      if (p.s < p.hold && p.s + P * 0.5 > p.hold) { if (planes.some(departing) || planes.some((o) => o !== p && o.stage === "taxi" && o.s > o.hold && o.s < o.hold + P * 4)) goal = 0; else if (!p.told) { p.told = true; p.s = p.hold; tell(`${p.call}, runway 09R, line up.`); } }
      glide(p, goal, dt, 60, 150); p.s += p.v * dt;
      if (p.s > p.line2 + P * 0.35) { p.stage = "off"; p.pause = 1.3; p.v = 0; tell(`${p.call}, cleared for take-off.`); }
    } else {
      if ((p.pause -= dt) > 0) return; if (!p.loud) { p.loud = true; sfx.whoosh(0.45); }
      p.v += 128 * U * dt; p.s += p.v * dt; if (p.x > 0.1 * w) p.alt = Math.min(1, p.alt + dt * 0.55); if (Math.random() < 0.3 && p.alt < 0.1) bits.add(p.x - P * 0.4, p.y, "rgba(230,230,230,.5)", 1, 20 * U, 4 * U);
      if (p.s >= p.track.long) { planes.splice(planes.indexOf(p), 1); handled++; }
    }
    [p.x, p.y, p.a] = p.track.at(p.s);
  }
  return {
    poke(x, y) {
      const near = planes.find((p) => p.stage === "air" && Math.hypot(p.x - x, p.y - y) < P);
      if (near && near.cleared) { near.cleared = false; near.gate.plane = null; near.gate = null; near.round++; tell(`${near.call}, go around!`); sfx.whoosh(0.3); return; }
      if (near) { near.wave = true; tell(`${near.call}, expect one more round.`); return; }
      if (wanted < 3) { wanted++; tell("Tower, one more plane is coming in."); }
    },
    frame(pen, dt, { mouse }) {
      day = (day + dt / 150) % 1; const dark = soft(clamp((Math.sin(day * 6.2832 - 1.9) - 0.1) * 1.8, 0, 1)), quick = rushing(mouse) ? 2 : 1; sweep += dt * 1.6;
      next -= dt; const clear = !planes.some((p) => p.stage === "air" && (p.s < P * 3 || p.s > circle.long - P * 4));
      if ((next < 0 || wanted) && clear && planes.length < gates.length + (wanted ? 4 : 1)) { const p = plane("air"); p.alt = 1; p.v = 180 * U; next = between(4, 8); if (wanted) wanted--; tell(`${p.call} with you, inbound.`); }
      for (let k = 0; k < quick; k++) for (const p of [...planes]) move(p, dt);
      pen.drawImage(ground, -w / 2, -tall / 2, w, tall);
      for (const c of cars) { c.x += c.v * c.way * dt; if (Math.abs(c.x) > w / 2 + 20) c.x = -c.way * (w / 2 + 18); pen.fillStyle = c.colour; pen.fillRect(c.x - 7 * U, road + c.way * 4.3 * U - 2.8 * U, 14 * U, 5.6 * U); }
      if (dark > 0.01) { pen.fillStyle = `rgba(12,16,48,${0.58 * dark})`; pen.fillRect(-w / 2, -tall / 2, w, tall); pen.globalAlpha = dark; pen.drawImage(lights, -w / 2, -tall / 2, w, tall); pen.globalAlpha = 1; }
      const low = [...planes].sort((a, b) => a.alt - b.alt);
      for (const p of planes) if (p.stage === "gate") {              // luggage, and how far the boarding is
        const done = clamp(1 - p.wait / p.whole, 0, 1), come = soft(clamp(done * 6, 0, 1)) * soft(clamp((1 - done) * 6, 0, 1)), x = p.x - P * 0.24, y = mix(house, stand - P * 0.1, come);
        pen.fillStyle = "#eab021"; pen.fillRect(x - 3.5 * U, y - 5 * U, 7 * U, 10 * U); pen.fillStyle = "#4b5057"; for (let k = 1; k < 3; k++) pen.fillRect(x - 3 * U, y - 5 * U + k * 12 * U, 6 * U, 9 * U);
        pen.fillStyle = "rgba(20,24,28,.45)"; pen.fillRect(p.x - P * 0.3, house + 3 * U, P * 0.6, 4 * U); pen.fillStyle = "#7fdc8c"; pen.fillRect(p.x - P * 0.3, house + 3 * U, P * 0.6 * done, 4 * U);
      }
      const S = P * 1.1;
      for (const p of low) { pen.save(); pen.globalAlpha = 0.26 * (1 - p.alt * 0.35); pen.translate(p.x + (3 + p.alt * 34) * U, p.y + (4 + p.alt * 44) * U); pen.rotate(p.a); pen.drawImage(shade, -S / 2, -S / 2, S, S); pen.restore(); }
      for (const p of low) {
        const big = 1 + p.alt * 0.28; pen.save(); pen.translate(p.x, p.y); pen.rotate(p.a); pen.scale(big, big);
        if (dark > 0.2 && p.stage !== "gate" && Math.abs(p.a) < 0.5) { const beam = pen.createLinearGradient(P * 0.45, 0, P * 2, 0); beam.addColorStop(0, `rgba(255,248,210,${0.38 * dark})`); beam.addColorStop(1, "rgba(255,248,210,0)"); pen.fillStyle = beam; pen.beginPath(); pen.moveTo(P * 0.45, 0); pen.lineTo(P * 2, -P * 0.35); pen.lineTo(P * 2, P * 0.35); pen.fill(); }
        pen.drawImage(models[p.line], -S / 2, -S / 2, S, S);
        pen.fillStyle = "#ff5146"; disc(pen, -P * 0.12, -P * 0.48, 1.9 * U); pen.fillStyle = "#4be07a"; disc(pen, -P * 0.12, P * 0.48, 1.9 * U); if ((sweep * 1.4 + p.line * 0.3) % 1 < 0.14 && p.stage !== "gate") { pen.fillStyle = "#fff"; disc(pen, -P * 0.5, 0, 3 * U); } pen.restore();
        if (p.stage === "air" && w > 500) say(pen, p.call, p.x, p.y + (p.y < -0.4 * tall ? 1 : -1) * P * 0.72, 11 * U + 1, "center", 0.9, "#fff");
      }
      bits.draw(pen, dt);
      pen.save(); pen.translate(tx, ty); pen.rotate(sweep); pen.fillStyle = "#e4574c"; pen.fillRect(-9 * U, -1.6 * U, 18 * U, 3.2 * U); pen.restore();
      for (const r of radio) r.age += dt; const size = Math.max(10, 13 * U + 1), y = tall / 2 - size * 1.15; pen.fillStyle = "rgba(18,22,26,.72)"; pen.fillRect(-w / 2, tall / 2 - size * 2.3, w, size * 2.3);
      if (radio[0]) say(pen, `Tower: ${radio[0].text}`.slice(0, Math.floor(radio[0].age * 45) + 7), -w / 2 + 12, y, size, "left", 0.95, "#bff0c4"); if (w > 620 && radio[1]) say(pen, radio[1].text, 0.12 * w, y, size, "left", 0.4, "#bff0c4"); say(pen, `${handled} flights`, w / 2 - 12, y, size, "right", 0.7, "#e6e6e0");
    },
  };
}

export const TOWNS = {
  foodweb: { name: "Slime railway", hint: "It joins its food like a railway. Click to drop food, hold to shine a light: it hates light and finds a way around.", make: slimeToy },
  airport: { name: "Airport", hint: "Click for one more plane. Click a plane in the air to send it round again. Hold the right button for double speed.", make: airportToy },
};
