// Ten toys that play by themselves: games, puzzles and music. How a toy works is told at the top of toys.js.
import { any, between, cells, COLOURS, disc, rgb, sparks, ball, ink, streak, scores, narrow, rushing } from "./toybox.js";
import { sfx } from "./sound.js";

const PIECES = [[[0, 0], [1, 0], [2, 0], [3, 0]], [[0, 0], [1, 0], [0, 1], [1, 1]], [[0, 0], [1, 0], [2, 0], [1, 1]], [[1, 0], [2, 0], [0, 1], [1, 1]], [[0, 0], [1, 0], [1, 1], [2, 1]], [[0, 0], [1, 0], [2, 0], [0, 1]], [[0, 0], [1, 0], [2, 0], [2, 1]]];
const turned = (piece) => { const all = [], seen = new Set(); let p = piece; for (let k = 0; k < 4; k++) { const mx = Math.min(...p.map((c) => c[0])), my = Math.min(...p.map((c) => c[1])); p = p.map(([x, y]) => [x - mx, y - my]); const key = p.map(String).sort().join(); if (!seen.has(key)) { seen.add(key); all.push(p); } p = p.map(([x, y]) => [-y, x]); } return all; };
const SHAPES = PIECES.map(turned), widthOf = (shape) => Math.max(...shape.map((c) => c[0])) + 1;
const shuffled = (list) => { const a = [...list]; for (let i = a.length - 1; i > 0; i--) { const k = Math.floor(Math.random() * (i + 1)); [a[i], a[k]] = [a[k], a[i]]; } return a; };
/** Several boards beside each other when there is room. The mouse belongs to the board that it is over. */
const boards = (w, wide, most) => { const n = Math.max(1, Math.min(most, Math.floor(w / wide))); return Array.from({ length: n }, (_, i) => (i - (n - 1) / 2) * wide); };

/** The hand on a board: the mouse says which column, a click turns the piece, the right button drops it. In the Toys section also A and D, W, S. A board that nobody touches plays by itself.
 * The first click on a board begins a new game there, and only such a game counts. It stays the person's until it is lost, also when the mouse goes away, and as long as it lasts the mouse belongs to that board alone. */
function hands(games, near) {
  let last = games[0], since = 9, before = null;
  const over = (x) => games.find((g) => g.mine()) || games.find((g) => Math.abs(x - g.cx) < near / 2);
  return {
    each(dt, mouse) { since += dt; const at = mouse && over(mouse.x); if (at) last = at; const moved = mouse && mouse.x !== before; before = mouse ? mouse.x : null; return (g) => (g === at || g.mine() || (g === last && since < 5) ? { x: g === at && g.mine() && (moved || since > 5) ? mouse.x : null } : null); },
    poke(x) { const g = over(x); if (g) { last = g; if (g.mine()) g.turn(); else g.begin(); } }, second(x) { const g = over(x); if (g) { last = g; if (g.mine()) g.drop(); else g.begin(); } },
    key(name, down) { const act = { a: () => last.shift(-1), d: () => last.shift(1), w: () => last.turn(), s: () => last.drop() }[name]; if (!act) return false; if (down) { since = 0; if (last.mine()) act(); else last.begin(); } return true; },
  };
}

/** Over a board that plays by itself. */
function startsHere(pen, x, size) { pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `600 ${size * 0.62}px "Segoe UI", sans-serif`; const text = "Click to play your own game", wide = Math.min(size * 9.6, pen.measureText(text).width + size); pen.globalAlpha = 0.85; pen.fillStyle = "#1c1f24"; pen.beginPath(); pen.roundRect(x - wide / 2, -size * 0.65, wide, size * 1.3, size * 0.3); pen.fill(); pen.globalAlpha = 1; pen.fillStyle = "#fff"; pen.fillText(text, x, 0, wide - size * 0.6); }

/** Tetris. It saves up for four lines at once. */
function tetrisToy(w, tall) {
  const C = 10, R = 20, size = tall * 0.94 / R, left = -C * size / 2, top = -R * size / 2, bits = sparks();
  const block = (pen, x, y, colour, alpha = 1) => { pen.globalAlpha = alpha; pen.fillStyle = colour; pen.beginPath(); pen.roundRect(x + size * 0.04, y + size * 0.04, size * 0.92, size * 0.92, size * 0.2); pen.fill(); pen.fillStyle = "#ffffff38"; pen.fillRect(x + size * 0.18, y + size * 0.13, size * 0.64, size * 0.13); pen.fillStyle = "#00000026"; pen.fillRect(x + size * 0.18, y + size * 0.76, size * 0.64, size * 0.11); };
  const best = scores("tetris");
  function game(cx) {
    let mine = false, grid, bag = [], now, clearing = null, lines = 0, over = 0, sink = Array(R).fill(0);
    const free = (shape, x, y) => shape.every(([a, b]) => x + a >= 0 && x + a < C && y + b < R && (y + b < 0 || !grid[y + b][x + a])), landing = (shape, x, y) => { while (free(shape, x, y + 1)) y++; return y; };
    function worth(shape, x) {
      const y = landing(shape, x, -2); if (!free(shape, x, y) || y < 0) return -1e6 + y; const g = grid.map((row) => row.map(Boolean)); shape.forEach(([a, b]) => { g[y + b][x + a] = true; });
      const full = g.filter((row) => row.every(Boolean)).length, rest = g.filter((row) => !row.every(Boolean)); while (rest.length < R) rest.unshift(Array(C).fill(false));
      let holes = 0, sum = 0, bump = 0, before = null, high = 0; for (let c = 0; c < C; c++) { let h = 0; for (let r = 0; r < R; r++) { if (rest[r][c]) h ||= R - r; else if (h) holes++; } sum += h; high = Math.max(high, h); if (before !== null && c < C - 1) bump += Math.abs(h - before); before = h; }
      return -0.5 * sum - 4.2 * holes - 0.32 * bump + [0, 0.5, 1.2, 2.5, 14][full] - (full < 4 && high < 12 && shape.some(([a]) => x + a === C - 1) ? 6 : 0) - (high > 13 ? high : 0);
    }
    const plans = (kind) => { let top = null; SHAPES[kind].forEach((shape) => { const wide = widthOf(shape); for (let x = 0; x <= C - wide; x++) { const value = worth(shape, x) + Math.random() * 0.01; if (!top || value > top.value) top = { value, shape, x }; } }); return top; };
    const draw1 = () => { if (!bag.length) bag = shuffled([0, 1, 2, 3, 4, 5, 6]); return bag.pop(); };
    let next = draw1(); const spawn = () => { const kind = next; next = draw1(); if (mine) { const shape = SHAPES[kind][0], x = Math.floor((C - widthOf(shape)) / 2); now = { kind, shape, x, px: x, y: -2.2, v: 0, at: 0, fast: false }; return; } const plan = plans(kind) || { shape: SHAPES[kind][0], x: 3 }; now = { kind, shape: plan.shape, x: plan.x, px: 3.5, y: -2.2, v: 0, at: Math.max(0, SHAPES[kind].indexOf(plan.shape)), fast: false }; if (plan.value < -9e5) { over = 0.01; now = null; sfx.boom(0.6); } };
    const reset = () => { grid = Array.from({ length: R }, () => Array(C).fill(null)); sink = Array(R).fill(0); over = 0; clearing = null; spawn(); }; reset();
    /** As far as the way is open. */
    const slide = (to) => { const x = Math.max(0, Math.min(C - widthOf(now.shape), to)), y = Math.ceil(now.y); let went = false; while (now.x !== x && free(now.shape, now.x + Math.sign(x - now.x), y)) { now.x += Math.sign(x - now.x); went = true; } if (went) sfx.tick(now.x % 5, 0.08); };
    return {
      mine: () => mine, begin() { mine = true; lines = 0; reset(); sfx.tock(5, 0.3); },
      cx, drop() { if (now) { now.fast = true; now.px = now.x; } }, shift(n) { if (now && !now.fast) slide(now.x + n); },
      turn() { if (!now || now.fast) return; const all = SHAPES[now.kind], n = (now.at + 1) % all.length, shape = all[n], x = Math.round(now.x + (widthOf(now.shape) - widthOf(shape)) / 2); for (const k of [0, -1, 1, -2, 2]) if (free(shape, x + k, Math.ceil(now.y))) { now.px += x + k - now.x; now.at = n; now.shape = shape; now.x = x + k; sfx.tock(3, 0.2); return; } sfx.tick(0, 0.1); },
      now: () => now && { x: now.x, y: now.y, at: now.at, fast: now.fast },
      frame(pen, dt, mouse) {
        const quick = Math.min(9, 3.4 + lines * 0.05);
        if (over) { over += dt; const r = Math.floor(over / 0.05); if (r < R) grid[R - 1 - r].forEach((c, x) => { if (c) bits.add(cx + left + (x + 0.5) * size, top + (R - r - 0.5) * size, c, 3, tall * 0.4); grid[R - 1 - r][x] = null; }); else { lines = 0; mine = false; reset(); } }
        else if (clearing) { clearing.time += dt; if (clearing.time > 0.26) { const gone = clearing.rows, kept = grid.filter((_, r) => !gone.includes(r)), fall = []; grid.forEach((_, r) => { if (!gone.includes(r)) fall.push(gone.filter((g) => g > r).length); }); grid = [...gone.map(() => Array(C).fill(null)), ...kept]; sink = [...gone.map(() => 0), ...fall]; lines += gone.length; if (mine) best.offer(lines); clearing = null; sfx.thud(0.4); spawn(); } }
        else if (now) {
          if (mouse && mouse.x !== null && !now.fast) slide(Math.round((mouse.x - cx - left) / size - widthOf(now.shape) / 2));
          now.px += (now.x - now.px) * Math.min(1, dt * 16); const ready = Math.abs(now.px - now.x) < 0.08, end = landing(now.shape, now.x, Math.max(-2, Math.floor(now.y))); now.v = now.fast || !mouse && ready && now.y > -0.6 ? Math.min(70, now.v + dt * 190) : quick; now.y = Math.min(end, now.y + now.v * dt);
          if (now.y >= end && ready) { const hard = now.v > 15; now.shape.forEach(([a, b]) => { if (end + b >= 0) grid[end + b][now.x + a] = COLOURS[now.kind]; if (hard) bits.add(cx + left + (now.x + a + 0.5) * size, top + (end + b + 1) * size, COLOURS[now.kind], 1, tall * 0.18, tall * 0.005); }); sfx.tock(now.kind - 4, 0.3); const rows = grid.map((row, r) => row.every(Boolean) ? r : -1).filter((r) => r >= 0), full = mine && now.shape.some(([, b]) => end + b < 0); now = null;
            if (full) { over = 0.01; sfx.boom(0.6); } else if (rows.length) { clearing = { rows, time: 0 }; rows.forEach((r, k) => { sfx.chime(5 + k * 2, 0.3, k * 0.05); grid[r].forEach((c, x) => bits.add(cx + left + (x + 0.5) * size, top + (r + 0.5) * size, c, rows.length === 4 ? 6 : 3, tall * 0.55, tall * 0.008)); }); if (rows.length === 4) sfx.party(); } else spawn(); }
        }
        pen.globalAlpha = 0.5; pen.fillStyle = "#0000002e"; pen.fillRect(cx + left, top, C * size, R * size); pen.strokeStyle = "#858b92"; pen.lineWidth = 2; pen.strokeRect(cx + left - 2, top - 2, C * size + 4, R * size + 4);
        grid.forEach((row, r) => { sink[r] = Math.max(0, sink[r] - dt * 22); const flash = clearing?.rows.includes(r); row.forEach((c, x) => { if (!c) return; if (flash) { const t = clearing.time / 0.26, s = size * (1 - Math.max(0, t * 1.6 - 0.6 * Math.abs(x - 4.5) / 4.5)); pen.globalAlpha = 1; pen.fillStyle = "#fff"; if (s > 0) pen.fillRect(cx + left + (x + 0.5) * size - s / 2, top + (r + 0.5) * size - s / 2, s, s); } else block(pen, cx + left + x * size, top + (r - sink[r]) * size, c); }); });
        if (now) { const end = landing(now.shape, now.x, Math.max(-2, Math.floor(now.y))); for (const [a, b] of now.shape) { if (end + b >= 0) { pen.globalAlpha = 0.16; pen.fillStyle = COLOURS[now.kind]; pen.fillRect(cx + left + (now.x + a) * size, top + (end + b) * size, size, size); } if (now.y + b > -0.9) block(pen, cx + left + (now.px + a) * size, top + (now.y + b) * size, COLOURS[now.kind], Math.min(1, now.y + b + 1)); } }
        if (mouse && !mine) startsHere(pen, cx, size); pen.globalAlpha = 0.6; pen.fillStyle = "#858b92"; pen.textAlign = "left"; pen.textBaseline = "top"; if (best.best) { pen.font = `600 ${size * 0.5}px "Segoe UI", sans-serif`; pen.fillText("Best", cx - left + size * 0.4, top + size * 3.4); pen.fillText(String(best.best), cx - left + size * 0.4, top + size * 4.1); } pen.font = `600 ${size * 0.85}px "Segoe UI", sans-serif`; pen.fillText(String(lines), cx - left + size * 0.35, top); for (const [a, b] of SHAPES[next][0]) { pen.fillStyle = COLOURS[next]; pen.fillRect(cx - left + size * (0.4 + a * 0.42), top + size * (1.6 + b * 0.42), size * 0.38, size * 0.38); } pen.globalAlpha = 1;
      },
    };
  }
  const wide = C * size * 1.42, games = boards(w, wide, 3).map(game), hand = hands(games, wide);
  return { ...hand, mine: () => games.map((g) => g.mine()), now: () => games.map((g) => g.now()), frame(pen, dt, { mouse }) { const by = hand.each(dt, mouse); for (const g of games) g.frame(pen, dt, by(g)); bits.draw(pen, dt); } };
}

/** Tetris made of sand: a colour that reaches from wall to wall disappears. */
function sandTetrisToy(w, tall) {
  const G = 6, C = 10, R = 17, cols = C * G, rows = R * G, high = tall * 0.94, px = high / rows, wide = cols * px, bits = sparks(), paints = ["#d8412f", "#eab021", "#4668d6", "#3f9b6c"], tones = paints.map(rgb), grain = new Uint8Array(cols * rows).map(() => between(0, 40));
  const BRIDGE = 9, RUN = 0.5;                                     // the colours come in runs, and a run is laid from wall to wall
  const best = scores("sandtetris");
  function game(cx) {
    const grid = new Uint8Array(cols * rows), look = cells(cols, rows); let mine = false, now = null, due = 0, tick = 0, flash = null, drain = 0, score = 0, last = -1;
    const tops = () => Array.from({ length: cols }, (_, x) => { let y = 0; while (y < rows && !grid[y * cols + x]) y++; return { y, c: y < rows ? grid[y * cols + x] : 0 }; });
    function plan(shape, colour, columns, t) { let top = null; for (const x of columns) { const wideIn = widthOf(shape); if (x < 0 || x > C - wideIn) continue; let land = rows, same = 0, beside = 0; for (let a = 0; a < wideIn; a++) { const deep = Math.max(...shape.filter((c) => c[0] === a).map((c) => c[1])) + 1; for (let g = 0; g < G; g++) land = Math.min(land, t[(x + a) * G + g].y - deep * G); } for (let k = x * G; k < (x + wideIn) * G; k++) if (t[k].c === colour) same++; if (x === 0 || t[x * G - 1].c === colour) beside++; if (x + wideIn === C || t[(x + wideIn) * G]?.c === colour) beside++; const value = land * 0.55 + (1 - same / wideIn / G) * wideIn * BRIDGE + beside * 5 + Math.random(); if (!top || value > top.value) top = { value, x, shape, land }; } return top; }
    function spawn() { const t = tops(), kind = Math.floor(Math.random() * 7); const c = last > 0 && Math.random() < RUN ? last : 1 + (Math.max(0, last) + Math.floor(Math.random() * (paints.length - 1))) % paints.length; last = c; if (mine) { const shape = SHAPES[kind][0], x = Math.floor((C - widthOf(shape)) / 2); now = { kind, c, shape, x, px: x, y: -2.5 * G, at: 0, fast: false }; return; } const all = SHAPES[kind].map((s) => plan(s, c, Array.from({ length: C }, (_, i) => i), t)).sort((a, b) => b.value - a.value)[0]; if (all.land < 2) { drain = 2.6; now = null; sfx.whoosh(0.7); return; } now = { kind, c, shape: all.shape, x: all.x, px: 3.5, y: -2.5 * G, at: Math.max(0, SHAPES[kind].indexOf(all.shape)), fast: false }; }
    function bridge() {                                          // is there a colour that connects both walls?
      const seen = new Uint8Array(cols * rows);
      for (let y = rows - 1; y >= 0; y--) { const first = y * cols, c = grid[first]; if (!c || seen[first]) continue; const list = [first]; seen[first] = 1; let across = false; for (let k = 0; k < list.length; k++) { const i = list[k], x = i % cols, r = (i / cols) | 0; if (x === cols - 1) across = true; for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const nx = x + dx, ny = r + dy, j = ny * cols + nx; if (nx >= 0 && nx < cols && ny >= 0 && ny < rows && !seen[j] && grid[j] === c) { seen[j] = 1; list.push(j); } } } if (across) return { list, time: 0, c }; }
      return null;
    }
    function settle() { for (let y = rows - 1; y >= 0; y--) { const back = Math.random() < 0.5; for (let k = 0; k < cols; k++) { const x = back ? cols - 1 - k : k, i = y * cols + x, c = grid[i]; if (!c) continue; if (y === rows - 1) { if (drain > 0) grid[i] = 0; continue; } const below = i + cols, side = Math.random() < 0.5 ? 1 : -1; if (!grid[below]) { grid[below] = c; grid[i] = 0; } else for (const s of [side, -side]) if (x + s >= 0 && x + s < cols && !grid[below + s] && !grid[i + s]) { grid[below + s] = c; grid[i] = 0; break; } } } }
    const hits = (y) => now.shape.some(([a, b]) => { const bottom = Math.floor(y) + (b + 1) * G - 1; if (bottom >= rows - 1) return true; if (bottom < 0) return false; for (let g = 0; g < G; g++) if (grid[(bottom + 1) * cols + (now.x + a) * G + g]) return true; return false; });
    const open = (shape, x) => shape.every(([a, b]) => { if (x + a < 0 || x + a >= C) return false; for (let y = Math.floor(now.y) + b * G; y < Math.floor(now.y) + (b + 1) * G; y++) { if (y >= rows) return false; if (y >= 0) for (let g = 0; g < G; g++) if (grid[y * cols + (x + a) * G + g]) return false; } return true; });
    const slide = (to) => { const x = Math.max(0, Math.min(C - widthOf(now.shape), to)); let went = false; while (now.x !== x && open(now.shape, now.x + Math.sign(x - now.x))) { now.x += Math.sign(x - now.x); went = true; } if (went) sfx.tick(now.x % 5, 0.08); };
    return {
      now: () => now && { x: now.x, y: now.y, at: now.at, fast: now.fast },
      mine: () => mine, begin() { mine = true; grid.fill(0); score = drain = 0; flash = now = null; sfx.tock(5, 0.3); },
      cx, drop() { if (now) { now.fast = true; now.px = now.x; } }, shift(n) { if (now && !now.fast) slide(now.x + n); },
      turn() { if (!now || now.fast) return; const all = SHAPES[now.kind], n = (now.at + 1) % all.length, shape = all[n], x = Math.round(now.x + (widthOf(now.shape) - widthOf(shape)) / 2); for (const k of [0, -1, 1, -2, 2]) if (open(shape, x + k)) { now.px += x + k - now.x; now.at = n; now.shape = shape; now.x = x + k; sfx.tock(3, 0.2); return; } sfx.tick(0, 0.1); },
      frame(pen, dt, mouse) {
        due += dt; if (drain > 0) { drain -= dt; sfx.hold("sand", 0.5, 3600, 0.6); }
        if (flash) { flash.time += dt; if (flash.time > 0.42) { flash.list.forEach((i, k) => { grid[i] = 0; if (k % 9 === 0) bits.add(cx - wide / 2 + (i % cols) * px, -high / 2 + ((i / cols) | 0) * px, paints[flash.c - 1], 1, tall * 0.5, tall * 0.008); }); score += flash.list.length; if (mine) best.offer(score); flash = null; sfx.party(); } }
        else {
          for (let n = 0; due > 1 / 80 && n < 4; n++) { due -= 1 / 80; settle(); if (++tick % 5 === 0 && drain <= 0 && (flash = bridge())) { for (let k = 0; k < 5; k++) sfx.chime(4 + k * 2, 0.22, k * 0.05); break; } }
          if (!now && drain <= 0 && !flash) spawn();
          if (now && !flash) {
            if (mouse && mouse.x !== null && !now.fast) slide(Math.round((mouse.x - cx + wide / 2) / (G * px) - widthOf(now.shape) / 2));
            now.px += (now.x - now.px) * Math.min(1, dt * 14); const ready = Math.abs(now.px - now.x) < 0.12, step = (now.fast ? 200 : mouse ? 32 : ready ? 95 : 40) * dt; let left = step; while (left > 0) { if (now.y + 1 >= 0 && hits(now.y)) break; now.y += Math.min(1, left); left -= 1; }
            if (now.y >= -G && hits(now.y) && ready) { const y0 = Math.floor(now.y); if (mine && y0 + Math.min(...now.shape.map((s) => s[1])) * G < 0) { drain = 2.6; sfx.whoosh(0.7); } for (const [a, b] of now.shape) for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) { const r = y0 + b * G + y, i = r * cols + (now.x + a) * G + x; if (r >= 0 && r < rows && !grid[i]) grid[i] = now.c; } now = null; sfx.thud(0.4); sfx.crackle(0.05); }
          }
        }
        if (drain > 0 && !grid.some(Boolean)) { drain = 0; score = 0; mine = false; }
        pen.globalAlpha = 0.5; pen.fillStyle = "#0000002e"; pen.fillRect(cx - wide / 2, -high / 2, wide, high); pen.strokeStyle = "#858b92"; pen.lineWidth = 2; pen.strokeRect(cx - wide / 2 - 2, -high / 2 - 2, wide + 4, high + 4); pen.globalAlpha = 1;
        const lit = flash && new Set(flash.list), t = flash ? Math.min(1, flash.time / 0.42) : 0, front = t * (cols + 14); for (let i = 0, d = 0; i < grid.length; i++, d += 4) { const c = grid[i]; if (!c) { look.data[d + 3] = 0; continue; } const p = tones[c - 1], s = grain[i] - 20, white = lit?.has(i) ? Math.max(0, 1 - Math.abs(front - i % cols) / 14) * 200 + 25 : 0; look.data[d] = p[0] + s + white; look.data[d + 1] = p[1] + s + white; look.data[d + 2] = p[2] + s + white; look.data[d + 3] = lit?.has(i) && front - i % cols > 14 ? 60 : 255; }
        pen.save(); pen.translate(cx, 0); look.draw(pen, wide, high, false); pen.restore();
        if (now) for (const [a, b] of now.shape) { const y = -high / 2 + (now.y + b * G) * px, u = G * px; if (now.y + b * G < -G * 0.9) continue; pen.fillStyle = paints[now.c - 1]; pen.fillRect(cx - wide / 2 + (now.px + a) * u, y, u + 0.5, u + 0.5); pen.fillStyle = "#ffffff30"; for (let k = 0; k < 7; k++) pen.fillRect(cx - wide / 2 + (now.px + a) * u + ((k * 37 + a * 11) % G) * px, y + ((k * 23 + b * 7) % G) * px, px, px); }
        if (mine) { pen.globalAlpha = 0.7; pen.fillStyle = "#858b92"; pen.textAlign = "center"; pen.textBaseline = "top"; pen.font = `600 ${G * px * 0.5}px "Segoe UI", sans-serif`; pen.fillText(`${score.toLocaleString("en")}${best.best > score ? ` · best ${best.best.toLocaleString("en")}` : ""}`, cx, -high / 2 + px * 2); } else if (mouse) startsHere(pen, cx, G * px); pen.globalAlpha = 1;
      },
    };
  }
  const room = wide * 1.12, games = boards(w, room, 3).map(game), hand = hands(games, room);
  return { ...hand, mine: () => games.map((g) => g.mine()), now: () => games.map((g) => g.now()), frame(pen, dt, { mouse }) { const by = hand.each(dt, mouse); for (const g of games) g.frame(pen, dt, by(g)); bits.draw(pen, dt); } };
}

/** A snake that never makes a mistake: it follows one long round trip over all squares and takes safe short cuts. */
function snakeToy(w, tall) {
  const R = 12, size = tall * 0.95 / R, C = Math.max(8, Math.floor(w * 0.97 / size)), order = new Int32Array(C * R), all = C * R, bits = sparks(); let at = 0; const mark = (x, y) => { order[y * C + x] = at++; };
  for (let x = 0; x < C; x++) mark(x, 0); for (let y = 1; y < R; y++) for (let k = 1; k < C; k++) mark(y % 2 ? C - k : k, y); for (let y = R - 1; y > 0; y--) mark(0, y);
  let body, grow, food, part = 0, won = 0, eaten = 0; const place = (x, y) => [(x - (C - 1) / 2) * size, (y - (R - 1) / 2) * size], on = (x, y) => body.some((b) => b[0] === x && b[1] === y);
  const feed = () => { if (body.length >= all - 1) { food = null; return; } do food = [Math.floor(Math.random() * C), Math.floor(Math.random() * R)]; while (on(...food)); };
  const start = () => { body = [[2, 1], [3, 1], [4, 1]]; grow = 5; eaten = 0; won = 0; part = 0; feed(); }; start();
  function step() {
    const [hx, hy] = body[0], tail = body.at(-1), here = order[hy * C + hx], ahead = (x, y) => (order[y * C + x] - here + all) % all, room = ahead(...tail) || all, goal = food ? ahead(...food) : all; let best = null, far = 0;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const x = hx + dx, y = hy + dy; if (x < 0 || y < 0 || x >= C || y >= R) continue; const f = ahead(x, y); if (f !== 1 && (f > goal || f >= room - grow - 4 || body.length > all * 0.55 || on(x, y))) continue; if (f > far) { far = f; best = [x, y]; } }
    if (!best || on(...best) && String(best) !== String(tail)) { won = 0.01; return; }
    body.unshift(best); if (grow > 0) { grow--; } else body.pop();
    if (food && best[0] === food[0] && best[1] === food[1]) { const [x, y] = place(...food); bits.add(x, y, "#f0584a", 22, tall * 0.5, tall * 0.009); sfx.bloop(Math.min(16, eaten++), 0.4); grow += 5; feed(); }
    if (body.length >= all - 1) won = 0.01;
  }
  return {
    frame(pen, dt) {
      if (won) { if (won === 0.01) sfx.party(); won += dt; for (let k = 0; k < Math.ceil(all / 70) && body.length; k++) { const p = place(...body.pop()); bits.add(...p, any(COLOURS), 3, tall * 0.4); } if (!body.length && won > 1.2) start(); }
      else { part += dt * (15 + body.length * 0.12); while (part >= 1 && !won) { part--; step(); } }
      pen.fillStyle = "#858b92"; pen.globalAlpha = 0.18; for (let y = 0; y < R; y++) for (let x = 0; x < C; x++) { const p = place(x, y); pen.fillRect(p[0] - 1, p[1] - 1, 2, 2); }
      pen.globalAlpha = 1; if (food && !won) { const [x, y] = place(...food), beat = 1 + 0.1 * Math.sin(performance.now() / 130); pen.fillStyle = "#f0584a"; disc(pen, x, y, size * 0.32 * beat); pen.fillStyle = "#3f9b6c"; pen.beginPath(); pen.ellipse(x + size * 0.1, y - size * 0.36, size * 0.15, size * 0.07, -0.6, 0, 6.2832); pen.fill(); }
      if (body.length > 1) {
        const points = body.map((b) => place(...b)), [hx, hy] = points[0], [nx, ny] = points[1], t = won ? 1 : part, head = [nx + (hx - nx) * t, ny + (hy - ny) * t]; points[0] = head; if (!won && grow <= 0 && points.length > 2) { const a = points.at(-1), b = points.at(-2); points[points.length - 1] = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; }
        pen.lineCap = "round"; pen.lineJoin = "round"; const run = 4; for (let i = points.length - 1; i > 0; i -= run) { const f = i / points.length; pen.strokeStyle = ink((i * 3 + 140) % 360, 60, 60); pen.lineWidth = size * (0.72 - 0.34 * f ** 3); pen.beginPath(); pen.moveTo(...points[i]); for (let k = i - 1; k >= Math.max(0, i - run); k--) pen.lineTo(...points[k]); pen.stroke(); }
        const a = Math.atan2(hy - ny, hx - nx); pen.save(); pen.translate(...head); pen.rotate(a); pen.fillStyle = "${ink(140, 60, 60)}"; disc(pen, 0, 0, size * 0.42); for (const s of [-1, 1]) { pen.fillStyle = "#fff"; disc(pen, size * 0.12, s * size * 0.2, size * 0.13); pen.fillStyle = "#17191d"; disc(pen, size * 0.17, s * size * 0.2, size * 0.065); } pen.restore();
      }
      bits.draw(pen, dt);
    },
    poke(x, y) { if (won) return; const cx = Math.round(x / size + (C - 1) / 2), cy = Math.round(y / size + (R - 1) / 2); if (cx >= 0 && cy >= 0 && cx < C && cy < R && !on(cx, cy)) { food = [cx, cy]; sfx.tock(6); } },
  };
}

/** Conway's Game of Life with glowing trails. */
function lifeToy(w, tall) {
  const size = tall / 62, cols = Math.floor(w / size), rows = 62, n = cols * rows, look = cells(cols, rows); let now = new Uint8Array(n), next = new Uint8Array(n), age = new Uint16Array(n), glow = new Float32Array(n), due = 0, dull = 0, before = null, hue = 0; const tint = COLOURS.map(rgb), hues = new Uint8Array(n);
  const set = (x, y) => { const i = ((y + rows) % rows) * cols + (x + cols) % cols; now[i] = 1; age[i] = 0; hues[i] = Math.floor(hue) % 7; };
  const flower = (cx, cy, r) => { hue++; for (let y = 0; y <= r; y++) for (let x = 0; x <= r; x++) if (Math.random() < 0.42) for (const [a, b] of [[x, y], [-x, y], [x, -y], [-x, -y], [y, x], [-y, x], [y, -x], [-y, -x]]) set(cx + a, cy + b); };
  for (let k = 0; k < Math.round(w / tall * 2.5) + 1; k++) flower(Math.floor(Math.random() * cols), Math.floor(Math.random() * rows), 7);
  return {
    frame(pen, dt, { mouse }) {
      due += dt; if (mouse) { const x = Math.floor((mouse.x + w / 2) / size), y = Math.floor((mouse.y + tall / 2) / size); if (before && (before[0] !== x || before[1] !== y)) for (let k = 0; k < (mouse.down ? 8 : 3); k++) set(x + Math.round(between(-2, 2)), y + Math.round(between(-2, 2))); before = [x, y]; } else before = null;
      if (due > 0.075) {
        due = Math.min(0.05, due - 0.075); let born = 0, sum = 0; for (let y = 0; y < rows; y++) { const up = ((y + rows - 1) % rows) * cols, mid = y * cols, low = ((y + 1) % rows) * cols; for (let x = 0; x < cols; x++) { const l = (x + cols - 1) % cols, r = (x + 1) % cols, c = now[up + l] + now[up + x] + now[up + r] + now[mid + l] + now[mid + r] + now[low + l] + now[low + x] + now[low + r], i = mid + x; next[i] = c === 3 || c === 2 && now[i] ? 1 : 0; if (next[i] && !now[i]) { born++; age[i] = 0; const near = [up + l, up + x, up + r, mid + l, mid + r, low + l, low + x, low + r].filter((k) => now[k]); hues[i] = hues[any(near)]; if (Math.random() < 0.004) sfx.chime(Math.floor((1 - y / rows) * 12), 0.09); } else if (next[i]) age[i]++; sum += next[i]; } }
        [now, next] = [next, now]; dull = born < n * 0.012 ? dull + 1 : 0; if (dull > 22 || sum < n * 0.012) { dull = 0; flower(Math.floor(Math.random() * cols), Math.floor(Math.random() * rows), 8); sfx.bloop(0, 0.15); }
      }
      const fade = Math.exp(-dt * 3.4); for (let i = 0, d = 0; i < n; i++, d += 4) { glow[i] = now[i] ? 1 : glow[i] * fade; const g = glow[i]; if (g < 0.02) { look.data[d + 3] = 0; continue; } const p = tint[hues[i]], young = now[i] ? Math.max(0, 1 - age[i] / 5) * 0.65 : 0; look.data[d] = p[0] + (255 - p[0]) * young; look.data[d + 1] = p[1] + (255 - p[1]) * young; look.data[d + 2] = p[2] + (255 - p[2]) * young; look.data[d + 3] = now[i] ? 255 : g * 120; }
      look.draw(pen, w, tall, false);
    },
    poke(x, y) { flower(Math.floor((x + w / 2) / size), Math.floor((y + tall / 2) / size), 9); sfx.bloop(6); },
  };
}

/** A maze that gets carved, flooded with colour and solved. */
function mazeToy(w, tall) {
  const rows = 2 * Math.round(Math.min(19, Math.max(11, tall / 26))) + 1, size = tall * 0.97 / rows, cols = 2 * Math.floor(w * 0.98 / size / 2) - 1, n = cols * rows, look = cells(cols, rows), bits = sparks(); let open, far, stack, front, path, state, clock, from, goal, longest, shown = 0, turn = 0, budget = 0;
  const reset = () => { open = new Uint8Array(n); far = new Int32Array(n).fill(-1); const s = cols + 1 + 2 * (Math.floor(Math.random() * ((rows - 1) / 2)) * cols + Math.floor(Math.random() * ((cols - 1) / 2))); stack = [s]; open[s] = 1; state = "carve"; clock = 0; path = []; shown = 0; longest = 1; budget = 0; turn = between(0, 300); }; reset();
  const flood = (s) => { far.fill(-1); far[s] = 0; from = s; front = [s]; state = "flood"; longest = 1; path = []; shown = 0; budget = 0; const seen = new Int32Array(n).fill(-1); seen[s] = 0; const q = [s]; for (let k = 0; k < q.length; k++) for (const d of [1, -1, cols, -cols]) if (open[q[k] + d] && seen[q[k] + d] < 0) { seen[q[k] + d] = seen[q[k]] + 1; q.push(q[k] + d); } goal = q.at(-1); longest = seen[goal]; };
  const place = (i) => [(i % cols - (cols - 1) / 2) * size, (((i / cols) | 0) - (rows - 1) / 2) * size];
  return {
    frame(pen, dt) {
      clock += dt; budget += dt;
      if (state === "carve") { const rate = n / 4 / 3.2; let steps = Math.floor(budget * rate); budget -= steps / rate; while (steps-- > 0 && stack.length) { const i = stack.at(-1), ways = [1, -1, cols, -cols].filter((d) => { const j = i + 2 * d, x = i % cols; return !(d === 1 && x + 2 >= cols) && !(d === -1 && x - 2 < 0) && j > 0 && j < n && !open[j]; }); if (!ways.length) { stack.pop(); steps += 0.7; continue; } const d = any(ways); open[i + d] = open[i + 2 * d] = 1; stack.push(i + 2 * d); } sfx.hold("rake", 0.1, 2600, 1.4); if (!stack.length) { flood(cols + 1); sfx.tock(4); } }
      else if (state === "flood") { const rate = longest / 3; let steps = Math.floor(budget * rate); budget -= steps / rate; while (steps-- > 0 && front.length) { const next = []; for (const i of front) for (const d of [1, -1, cols, -cols]) if (open[i + d] && far[i + d] < 0) { far[i + d] = far[i] + 1; next.push(i + d); } front = next; } sfx.hold("water", 0.22, 500 + 500 * clock % 700); if (!front.length) { let i = goal; path = [i]; while (i !== from) { i += [1, -1, cols, -cols].find((d) => far[i + d] === far[i] - 1 && open[i + d]); path.push(i); } path.reverse(); state = "path"; clock = 0; } }
      else if (state === "path") { const was = shown; shown = Math.min(path.length, clock / 1.8 * path.length); if (Math.floor(was / path.length * 15) !== Math.floor(shown / path.length * 15)) sfx.chime(Math.floor(shown / path.length * 15), 0.25); if (shown >= path.length) { state = "done"; clock = 0; sfx.party(); for (let k = 0; k < 4; k++) bits.add(...place(goal), any(COLOURS), 20, tall * 0.7); } }
      else if (clock > 2.4) reset();
      const top = state === "carve" ? stack.at(-1) : -1; for (let i = 0, d = 0; i < n; i++, d += 4) { if (!open[i]) { look.data[d] = 122; look.data[d + 1] = 118; look.data[d + 2] = 110; look.data[d + 3] = 120; continue; } if (far[i] < 0) { look.data[d] = look.data[d + 1] = look.data[d + 2] = i === top ? 255 : 0; look.data[d + 3] = i === top ? 255 : 50; continue; } const h = ((far[i] / longest * 280 + turn) % 360) / 60, x = 1 - Math.abs(h % 2 - 1), [r, g, b] = h < 1 ? [1, x, 0] : h < 2 ? [x, 1, 0] : h < 3 ? [0, 1, x] : h < 4 ? [0, x, 1] : h < 5 ? [x, 0, 1] : [1, 0, x], dim = state === "flood" ? 1 : 0.55; look.data[d] = (70 + r * 150) * dim; look.data[d + 1] = (70 + g * 150) * dim; look.data[d + 2] = (70 + b * 150) * dim; look.data[d + 3] = 255; }
      look.draw(pen, cols * size, rows * size, false);
      if (path.length && shown > 1) { pen.lineCap = pen.lineJoin = "round"; for (const [wide, colour] of [[0.62, "#ffffff40"], [0.32, "#fff"]]) { pen.strokeStyle = colour; pen.lineWidth = size * wide; pen.beginPath(); for (let k = 0; k < shown; k++) pen.lineTo(...place(path[k])); pen.stroke(); } pen.fillStyle = "#ffd166"; disc(pen, ...place(path[Math.min(path.length, Math.ceil(shown)) - 1]), size * 0.55); }
      if (state !== "carve") { pen.fillStyle = "#f0584a"; disc(pen, ...place(goal), size * (0.42 + 0.08 * Math.sin(clock * 6))); } bits.draw(pen, dt);
    },
    poke(x, y) { if (state === "carve") return; const cx = Math.max(1, Math.min(cols - 2, Math.round(x / size + (cols - 1) / 2))), cy = Math.max(1, Math.min(rows - 2, Math.round(y / size + (rows - 1) / 2))); let i = cy * cols + cx; if (!open[i]) i = [1, -1, cols, -cols].map((d) => i + d).find((k) => open[k]) ?? cols + 1; flood(i); sfx.bloop(5); },
  };
}

/** Balls that hop over a marimba, always on the beat. */
function marimbaToy(w, tall) {
  const n = Math.max(9, Math.min(19, Math.round(w / tall * 8))), wide = Math.min(w * 0.94, tall * 2.6), gap = wide / n, low = tall * 0.3, beat = 0.27, bars = Array.from({ length: n }, (_, i) => ({ hit: 0, colour: ink(i / n * 300 + 10, 60, 65) })), bits = sparks(), balls = [], rings = []; let clock = 0, over = -1;
  const X = (i) => (i - (n - 1) / 2) * gap, next = (b) => { b.from = b.to; b.at += b.long; const step = any([-4, -3, -2, -1, 1, 2, 3, 4]); b.to = b.from + step; if (b.to < 0 || b.to >= n) b.to = b.from - step; b.to = Math.max(0, Math.min(n - 1, b.to)); b.long = any(b.steps); };
  const add = (x, y, i) => { if (balls.length > 6) balls.shift(); const now = Math.ceil(clock), spot = Math.max(0, Math.min(n - 1, Math.round(x / gap + (n - 1) / 2))); balls.push({ from: spot, to: spot, at: now, long: 2, steps: [[2, 2, 4], [4, 4, 8], [1, 1, 2, 3], [2, 3, 3], [4, 6, 2]][i % 5], colour: COLOURS[i % 7], trail: [] }); };
  for (let i = 0; i < 4; i++) add(X(Math.floor(between(0, n))), 0, i); let made = 4;
  const strike = (i, loud) => { bars[i].hit = 1; sfx.chime(i - 2, loud); rings.push({ i, life: 1 }); };
  return {
    frame(pen, dt, { mouse }) {
      clock += dt / beat; if (mouse && Math.abs(mouse.y - low) < tall * 0.16) { const i = Math.round(mouse.x / gap + (n - 1) / 2); if (i !== over && i >= 0 && i < n) strike(i, 0.3); over = i; } else over = -1;
      bars.forEach((b, i) => { b.hit *= Math.exp(-dt * 5); const long = tall * (0.3 - 0.16 * i / n), dip = Math.sin(b.hit * 3) * tall * 0.012; pen.globalAlpha = 0.55 + 0.45 * b.hit; pen.fillStyle = b.colour; pen.beginPath(); pen.roundRect(X(i) - gap * 0.41, low - long * 0.18 + dip, gap * 0.82, long, gap * 0.14); pen.fill(); pen.globalAlpha = 0.35; pen.fillStyle = "#fff"; pen.fillRect(X(i) - gap * 0.3, low - long * 0.12 + dip, gap * 0.08, long * 0.85); if (b.hit > 0.02) { pen.globalAlpha = b.hit * 0.6; pen.beginPath(); pen.roundRect(X(i) - gap * 0.41, low - long * 0.18 + dip, gap * 0.82, long, gap * 0.14); pen.fill(); } });
      for (let k = rings.length - 1; k >= 0; k--) { const r = rings[k]; if ((r.life -= dt * 2.4) <= 0) { rings.splice(k, 1); continue; } pen.globalAlpha = r.life * 0.6; pen.strokeStyle = bars[r.i].colour; pen.lineWidth = tall * 0.008 * r.life; pen.beginPath(); pen.ellipse(X(r.i), low - tall * 0.03, gap * (1.7 - r.life), gap * (1.7 - r.life) * 0.4, 0, 0, 6.2832); pen.stroke(); }
      const r = Math.min(gap * 0.3, tall * 0.034); for (const b of balls) {
        while (clock >= b.at + b.long) { next(b); strike(b.from, 0.26); bits.add(X(b.from), low - tall * 0.05, bars[b.from].colour, 6, tall * 0.35, tall * 0.006); }
        const t = Math.max(0, (clock - b.at) / b.long), high = Math.min(tall * 0.68, tall * 0.075 * b.long ** 1.45), x = X(b.from) + (X(b.to) - X(b.from)) * t, y = low - tall * 0.055 - r - 4 * high * t * (1 - t), flat = Math.max(0, 1 - Math.min(t, 1 - t) * b.long * 6) * 0.3; b.trail.push(x, y); if (b.trail.length > 26) b.trail.splice(0, 2);
        pen.globalAlpha = 1; streak(pen, b.trail, r, b.colour, 0.4); pen.save(); pen.translate(x, y + r * flat); pen.scale(1 + flat, 1 - flat); ball(pen, 0, 0, r, b.colour); pen.restore();
      }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { add(x, y, made++); sfx.bloop(3); },
  };
}

/** A harp. Every string really swings. */
function harpToy(w, tall) {
  const n = Math.max(14, Math.min(30, Math.round(w / tall * 13))), wide = Math.min(w * 0.88, tall * 2.3), bits = sparks(), notes = [], strings = Array.from({ length: n }, (_, i) => { const t = i / (n - 1); return { x: (t - 0.5) * wide, top: -tall * (0.44 - 0.2 * t ** 1.4 - 0.05 * Math.sin(t * 6.28)), low: tall * (0.44 - 0.1 * t), swing: 0, at: 0.5, age: 9, pull: 0, colour: ink(t * 290 + 15, 66, 70) }; }); let before = null, age = 0, hand = { x: -wide / 2, y: 0 };
  const pluck = (i, y, much) => { const s = strings[i]; s.swing = Math.min(1, much) * tall * 0.032; s.at = Math.max(0.12, Math.min(0.88, (y - s.top) / (s.low - s.top))); s.age = 0; sfx.chime(i - 3, 0.12 + Math.min(1, much) * 0.18); notes.push({ x: s.x, y, life: 1, vx: between(-0.1, 0.1) * tall, colour: s.colour }); bits.add(s.x, y, s.colour, 4, tall * 0.25, tall * 0.005); };
  const sweep = (a, b) => { if (Math.abs(a.x - b.x) < 0.01) return; strings.forEach((s, i) => { if ((a.x - s.x) * (b.x - s.x) <= 0 && a.x !== s.x) { const y = a.y + (b.y - a.y) * (s.x - a.x) / (b.x - a.x); if (y > s.top && y < s.low) pluck(i, y, 0.35 + Math.abs(b.x - a.x) / tall * 6); } }); };
  return {
    frame(pen, dt, { mouse }) {
      age += dt; if (mouse) { if (before) sweep(before, mouse); before = { x: mouse.x, y: mouse.y }; }
      else { before = null; const p = age * 0.55, to = { x: (Math.sin(p) * 0.75 + Math.sin(p * 2.7) * 0.28) * wide * 0.5, y: Math.sin(p * 1.9) * tall * 0.2 }; sweep(hand, to); hand = to; pen.fillStyle = "#ffd166"; pen.globalAlpha = 0.25; disc(pen, hand.x, hand.y, tall * 0.035); pen.globalAlpha = 1; disc(pen, hand.x, hand.y, tall * 0.012); }
      pen.lineCap = "round"; pen.lineJoin = "round"; pen.strokeStyle = "#a2714b"; pen.lineWidth = tall * 0.026; pen.beginPath(); strings.forEach((s) => pen.lineTo(s.x, s.top)); pen.stroke(); pen.strokeStyle = "#80553a"; pen.lineWidth = tall * 0.034; pen.beginPath(); pen.moveTo(strings[0].x, strings[0].top); pen.lineTo(strings[0].x - tall * 0.03, strings[0].low); strings.forEach((s) => pen.lineTo(s.x, s.low)); pen.lineTo(strings.at(-1).x, strings.at(-1).top); pen.stroke();
      strings.forEach((s, i) => { s.age += dt; const much = s.swing * Math.exp(-s.age * 1.7), off = much * Math.cos(s.age * (62 + i * 2.2)), long = s.low - s.top, y = s.top + long * s.at; let pull = 0; if (mouse && Math.abs(mouse.x - s.x) < wide / n * 0.42 && mouse.y > s.top && mouse.y < s.low && s.age > 0.25) pull = (mouse.x - s.x) * 0.5;
        const line = (d, a, thick) => { pen.globalAlpha = a; pen.lineWidth = thick; pen.beginPath(); pen.moveTo(s.x, s.top); pen.quadraticCurveTo(s.x + d * 2, pull ? mouse.y : y, s.x, s.low); pen.stroke(); }; pen.strokeStyle = s.colour; const thick = Math.max(1.3, tall * (0.0062 - 0.0032 * i / n)); if (much > tall * 0.001) { line(much, 0.22, thick); line(-much, 0.22, thick); } line(off + pull, 0.55 + 0.45 * Math.min(1, much / tall * 60), thick); });
      for (let k = notes.length - 1; k >= 0; k--) { const o = notes[k]; if ((o.life -= dt * 0.8) <= 0) { notes.splice(k, 1); continue; } o.y -= tall * 0.17 * dt; o.x += o.vx * dt; pen.globalAlpha = o.life * 0.8; pen.fillStyle = pen.strokeStyle = o.colour; const s = tall * 0.013; pen.beginPath(); pen.ellipse(o.x, o.y, s * 1.2, s * 0.85, -0.4, 0, 6.2832); pen.fill(); pen.lineWidth = s * 0.28; pen.beginPath(); pen.moveTo(o.x + s * 1.05, o.y - s * 0.2); pen.lineTo(o.x + s * 1.05, o.y - s * 3.6); pen.lineTo(o.x + s * 2.1, o.y - s * 2.6); pen.stroke(); }
      pen.globalAlpha = 1; bits.draw(pen, dt);
    },
    poke(x, y) { const i = Math.round((x / wide + 0.5) * (n - 1)); for (const [k, o] of [0, 2, 4, 7].entries()) if (strings[i + o]) { pluck(i + o, y, 1 - k * 0.15); } },
  };
}

/** Magnetic liquid that grows spikes towards the magnet. */
function ferroToy(w, tall) {
  const n = 288, spikes = 24, r = new Float32Array(n), v = new Float32Array(n), base = tall * 0.17, bits = sparks(), drops = []; r.fill(base); let x = 0, y = 0, vx = 0, vy = 0, age = 0, pulse = 0, turn = 0;
  return {
    frame(pen, dt, { mouse }) {
      age += dt; pulse *= Math.exp(-dt * 2.4); const m = mouse ?? { x: Math.sin(age * 0.8) * Math.min(w * 0.36, tall * 0.7), y: Math.sin(age * 1.27) * tall * 0.33 }, dx = m.x - x, dy = m.y - y, far = Math.hypot(dx, dy) || 1, near = Math.max(0, 1 - Math.max(0, far - base * 0.6) / (tall * 0.75)), force = mouse?.down ? 1.5 : 1;
      const want = Math.max(0, far - base * 1.75); vx += (dx / far * want * 5 * force - vx * 2.6) * dt; vy += (dy / far * want * 5 * force - vy * 2.6) * dt; x += vx * dt; y += vy * dt; turn += (0.12 + near * 0.35) * dt; const aim = Math.atan2(dy, dx), inside = Math.max(0, 1 - far / (base * 1.1));
      sfx.hold("deep", 0.12 + near * near * 0.35 + pulse * 0.4, 80 + near * 90, 2.5);
      const steps = 2, h = dt / steps; for (let s = 0; s < steps; s++) for (let i = 0; i < n; i++) { const a = i / n * 6.2832, off = Math.atan2(Math.sin(a - aim), Math.cos(a - aim)), side = Math.max(inside, Math.exp(-((off / (0.55 + near * 0.6)) ** 2))), saw = 1 - Math.abs((((a + turn) / 6.2832 * spikes) % 1 + 1) % 1 * 2 - 1), tip = saw ** 2.4, goal = base * (0.93 + 0.03 * Math.sin(a * 3 + age * 2)) + tall * (0.022 * tip + (0.02 + 0.19 * tip) * side * near * near * force + 0.13 * tip * pulse), pull = r[(i + 1) % n] + r[(i + n - 1) % n] - 2 * r[i]; v[i] += ((goal - r[i]) * 210 + pull * 160 - v[i] * 13) * h; r[i] += v[i] * h; }
      if (near > 0.82 && Math.random() < dt * 5 && drops.length < 22) { const a = aim + between(-0.5, 0.5); drops.push({ x: x + Math.cos(a) * base * 1.6, y: y + Math.sin(a) * base * 1.6, vx: Math.cos(a) * tall * 0.4, vy: Math.sin(a) * tall * 0.4, s: tall * between(0.008, 0.018), life: 1 }); sfx.drip(0.07); }
      const path = new Path2D(); for (let i = 0; i < n; i++) { const a = i / n * 6.2832; path.lineTo(x + Math.cos(a) * r[i], y + Math.sin(a) * r[i]); } path.closePath();
      pen.fillStyle = "#eab021"; for (const [s, a] of [[0.1, 0.07], [0.065, 0.12]]) { pen.globalAlpha = a * (1 + pulse); disc(pen, m.x, m.y, tall * s * (1 + 0.06 * Math.sin(age * 5))); } pen.globalAlpha = 1;
      const shine = pen.createRadialGradient(x - base * 0.35, y - base * 0.45, base * 0.05, x, y, base * 2.1); shine.addColorStop(0, "#77718f"); shine.addColorStop(0.28, "#2b2838"); shine.addColorStop(0.62, "#0f0e15"); shine.addColorStop(1, "#3c3560"); pen.fillStyle = shine; pen.fill(path); pen.strokeStyle = "#a05cb8"; pen.lineWidth = Math.max(1.2, tall * 0.0045); pen.lineJoin = "round"; pen.stroke(path); pen.globalAlpha = 0.5; pen.fillStyle = "#fff"; pen.beginPath(); pen.ellipse(x - base * 0.36, y - base * 0.45, base * 0.26, base * 0.12, -0.7, 0, 6.2832); pen.fill();
      for (let k = drops.length - 1; k >= 0; k--) { const d = drops[k], ax = x - d.x, ay = y - d.y, f = Math.hypot(ax, ay) || 1; d.vx += ax / f * tall * 1.5 * dt; d.vy += ay / f * tall * 1.5 * dt; d.x += d.vx * dt; d.y += d.vy * dt; if ((d.life -= dt * 0.5) <= 0 || f < base && d.life < 0.85) { drops.splice(k, 1); continue; } pen.globalAlpha = 1; pen.fillStyle = "#15141c"; disc(pen, d.x, d.y, d.s); pen.lineWidth = 1.2; pen.beginPath(); pen.arc(d.x, d.y, d.s, 0, 6.2832); pen.stroke(); }
      pen.globalAlpha = 1; pen.save(); pen.translate(m.x, m.y); pen.rotate(aim + 1.57); const s = tall * 0.026; pen.lineWidth = s * 0.75; pen.lineCap = "butt"; pen.strokeStyle = "#f0584a"; pen.beginPath(); pen.arc(0, 0, s, 3.1416, 6.2832); pen.stroke(); pen.beginPath(); pen.moveTo(-s, 0); pen.lineTo(-s, s * 0.8); pen.moveTo(s, 0); pen.lineTo(s, s * 0.8); pen.stroke(); pen.strokeStyle = "#e6e9ec"; pen.beginPath(); pen.moveTo(-s, s * 0.8); pen.lineTo(-s, s * 1.3); pen.moveTo(s, s * 0.8); pen.lineTo(s, s * 1.3); pen.stroke(); pen.restore(); bits.draw(pen, dt);
    },
    poke() { pulse = 1.5; sfx.boom(0.6); for (let k = 0; k < 9 && drops.length < 26; k++) { const a = between(0, 6.2832); drops.push({ x: x + Math.cos(a) * base * 1.3, y: y + Math.sin(a) * base * 1.3, vx: Math.cos(a) * tall * between(0.6, 1), vy: Math.sin(a) * tall * between(0.6, 1), s: tall * between(0.007, 0.018), life: 1 }); } },
  };
}

export const CLEVER = {
  tetris: { name: "Tetris", hint: "It plays by itself. Click a board to play your own game: then a click turns the piece, a right click drops it.", make: narrow(tetrisToy, 1.46) },
  sandtetris: { name: "Sand Tetris", hint: "One colour from wall to wall disappears. Click a board to play your own game: then a click turns, a right click drops.", make: sandTetrisToy },
  snake: { name: "Snake", hint: "It never dies. Click to put the apple somewhere.", make: snakeToy },
  marimba: { name: "Marimba", hint: "Click for another ball. Run over the bars to play along.", make: marimbaToy },
  harp: { name: "Harp", hint: "Stroke the strings. Click for a chord.", make: harpToy },
  maze: { name: "Maze", hint: "Click to pour colour in from another spot.", make: mazeToy },
  ferro: { name: "Liquid magnet", hint: "The mouse is the magnet. Hold to pull harder, click for a shock.", make: ferroToy },
  life: { name: "Game of Life", hint: "Draw with the mouse. Click to plant a flower.", make: lifeToy },
  spiro: { name: "Spirograph", hint: "Hold the right button to draw faster. Click for a new pattern.", make: narrow(spiroToy, 1) },
};

/** Two wheels and a pen. */
function spiroToy(w, tall) {
  const sharp = 1.6, side = tall * 0.96, sheet = document.createElement("canvas"); sheet.width = sheet.height = side * sharp; const line = sheet.getContext("2d"); line.setTransform(sharp, 0, 0, sharp, side * sharp / 2, side * sharp / 2); line.lineCap = "round"; let R, r, d, end, a, hue, wait = 0, fade = 1, copies = [];
  const gcd = (x, y) => (y ? gcd(y, x % y) : x), spot = (t) => { const big = side * 0.485, k = R - r, scale = big / Math.max(k + d, R); return [(k * Math.cos(t) + d * Math.cos(k / r * t)) * scale, (k * Math.sin(t) - d * Math.sin(k / r * t)) * scale, k * Math.cos(t) * scale, k * Math.sin(t) * scale, scale]; };
  const fresh = () => { do { R = Math.floor(between(60, 110)); r = Math.floor(between(18, R * 0.72)); } while (r / gcd(R, r) < 5 || r / gcd(R, r) > 26); d = r * between(0.5, 1.25); end = 6.2832 * r / gcd(R, r); a = 0; hue = between(0, 360); wait = 0; fade = 1; line.clearRect(-side, -side, side * 2, side * 2); }; fresh();
  return {
    frame(pen, dt, { mouse }) {
      if (a < end) { const until = Math.min(end, a + dt * (rushing(mouse) ? 34 : 11)), lap = Math.floor(a / 6.2832); line.lineWidth = Math.max(1, tall * 0.0032); while (a < until) { const to = Math.min(until, a + 0.05); line.strokeStyle = ink(hue + a / end * 330, 65, 75); line.beginPath(); line.moveTo(...spot(a).slice(0, 2)); line.lineTo(...spot((a + to) / 2).slice(0, 2)); line.lineTo(...spot(to).slice(0, 2)); line.stroke(); a = to; } sfx.hold("rake", 0.07, 2300 + 500 * Math.sin(a * R / r)); if (Math.floor(a / 6.2832) !== lap) sfx.chime(lap % 12, 0.16); if (a >= end) { sfx.party(); copies = [1]; } }
      else if ((wait += dt) > 2.6) { fade -= dt * 1.4; if (fade <= 0) fresh(); }
      const n = Math.max(1, Math.min(3, Math.floor(w / side))), grow = a >= end ? 1 + Math.sin(Math.min(1, wait * 2.5) * 3.1416) * 0.03 : 1; for (let k = 0; k < 1; k++) { pen.save(); pen.globalAlpha = Math.max(0, fade); pen.rotate(a >= end ? wait * 0.25 : 0); pen.scale(grow, grow); pen.drawImage(sheet, -side / 2, -side / 2, side, side); pen.restore(); }
      if (a < end) { const [x, y, cx, cy, scale] = spot(a); pen.strokeStyle = "#858b92"; pen.globalAlpha = 0.45; pen.lineWidth = Math.max(1, tall * 0.004); pen.beginPath(); pen.arc(0, 0, R * scale, 0, 6.2832); pen.stroke(); pen.beginPath(); pen.arc(cx, cy, r * scale, 0, 6.2832); pen.stroke(); pen.globalAlpha = 0.12; pen.fillStyle = "#858b92"; pen.fill(); pen.globalAlpha = 0.6; pen.beginPath(); pen.moveTo(cx, cy); pen.lineTo(x, y); pen.stroke(); pen.globalAlpha = 1; pen.fillStyle = "#fff1c9"; disc(pen, x, y, tall * 0.011); }
      pen.globalAlpha = 1;
    },
    poke() { fresh(); sfx.whoosh(); },
  };
}
