// A square code for the camera of a phone (QR, ISO 18004): bytes, up to 106 of them, with the middle amount of repair (M).
import { svg } from "./util.js";

// For each size: repair bytes of a block, how many blocks, data bytes of a block, and where the small square stands
const SIZES = [null, [10, 1, 16, 0], [16, 1, 28, 18], [26, 1, 44, 22], [18, 2, 32, 26], [24, 2, 43, 30], [16, 4, 27, 34]];
const EXP = [], LOG = []; for (let i = 0, x = 1; i < 255; i++) { EXP[i] = x; LOG[x] = i; x = x << 1 ^ (x & 128 ? 0x11d : 0); }
const times = (a, b) => (a && b ? EXP[(LOG[a] + LOG[b]) % 255] : 0);

/** The repair bytes for a block (Reed-Solomon). */
function repair(data, n) {
  let g = [1]; for (let i = 0; i < n; i++) { const next = Array(g.length + 1).fill(0); g.forEach((v, k) => { next[k] ^= v; next[k + 1] ^= times(v, EXP[i]); }); g = next; }
  const rest = [...data, ...Array(n).fill(0)]; for (let i = 0; i < data.length; i++) { const lead = rest[i]; if (lead) g.forEach((v, k) => { rest[i + k] ^= times(v, lead); }); }
  return rest.slice(data.length);
}
const MASKS = [(x, y) => (x + y) % 2, (x, y) => y % 2, (x) => x % 3, (x, y) => (x + y) % 3, (x, y) => (Math.floor(y / 2) + Math.floor(x / 3)) % 2, (x, y) => x * y % 2 + x * y % 3, (x, y) => (x * y % 2 + x * y % 3) % 2, (x, y) => ((x + y) % 2 + x * y % 3) % 2];

/** Rows of true and false. */
export function squares(text) {
  const bytes = [...new TextEncoder().encode(text)], size = SIZES.findIndex((s) => s && s[1] * s[2] >= bytes.length + 2); if (size < 0) throw new Error("Too long for a code");
  const [fix, blocks, each, mark] = SIZES[size], room = blocks * each, bits = [0, 1, 0, 0]; const put = (v, n) => { for (let i = n - 1; i >= 0; i--) bits.push(v >> i & 1); };
  put(bytes.length, 8); bytes.forEach((b) => put(b, 8)); for (let i = 0; i < 4 && bits.length < room * 8; i++) bits.push(0); while (bits.length % 8) bits.push(0);
  const data = []; for (let i = 0; i < bits.length; i += 8) data.push(parseInt(bits.slice(i, i + 8).join(""), 2)); for (let i = 0; data.length < room; i++) data.push(i % 2 ? 17 : 236);
  const parts = Array.from({ length: blocks }, (_, i) => data.slice(i * each, (i + 1) * each)), fixes = parts.map((p) => repair(p, fix)), all = [];
  for (let i = 0; i < each; i++) for (const p of parts) all.push(p[i]); for (let i = 0; i < fix; i++) for (const p of fixes) all.push(p[i]);
  const N = 17 + size * 4, grid = Array.from({ length: N }, () => Array(N).fill(null)), set = (x, y, v) => { if (x >= 0 && y >= 0 && x < N && y < N) grid[y][x] = Boolean(v); };
  for (const [cx, cy] of [[3, 3], [N - 4, 3], [3, N - 4]]) for (let y = -4; y < 5; y++) for (let x = -4; x < 5; x++) { const far = Math.max(Math.abs(x), Math.abs(y)); set(cx + x, cy + y, far !== 2 && far !== 4); }
  if (mark) for (let y = -2; y < 3; y++) for (let x = -2; x < 3; x++) set(mark + x, mark + y, Math.max(Math.abs(x), Math.abs(y)) !== 1);
  for (let i = 8; i < N - 8; i++) { set(i, 6, i % 2 === 0); set(6, i, i % 2 === 0); }
  const form = (g, mask) => { const v = mask; let r = v; for (let i = 0; i < 10; i++) r = r << 1 ^ (r >> 9) * 0x537; const code = (v << 10 | r) ^ 0x5412, bit = (i) => Boolean(code >> i & 1); for (let i = 0; i < 6; i++) g[i][8] = bit(i); g[7][8] = bit(6); g[8][8] = bit(7); g[8][7] = bit(8); for (let i = 9; i < 15; i++) g[8][14 - i] = bit(i); for (let i = 0; i < 8; i++) g[8][N - 1 - i] = bit(i); for (let i = 8; i < 15; i++) g[N - 15 + i][8] = bit(i); g[N - 8][8] = true; };
  form(grid, 0); const free = grid.map((row) => row.map((v) => v === null)); let at = 0;
  for (let right = N - 1; right > 0; right -= 2) { if (right === 6) right = 5; for (let k = 0; k < N; k++) for (const x of [right, right - 1]) { const y = (right + 1 & 2) === 0 ? N - 1 - k : k; if (free[y][x]) { grid[y][x] = at < all.length * 8 && Boolean(all[at >> 3] >> 7 - (at & 7) & 1); at++; } } }
  let best = null, least = Infinity;
  MASKS.forEach((mask, m) => { const g = grid.map((row, y) => row.map((v, x) => (free[y][x] && !mask(x, y) ? !v : v))); form(g, m); const cost = ugly(g); if (cost < least) { least = cost; best = g; } });
  return best;
}
/** How hard it is for a camera: long runs, blocks of one colour, patterns that look like a corner, and too much of one colour. */
function ugly(g) {
  const N = g.length; let sum = 0, dark = 0;
  for (const at of [(a, b) => g[a][b], (a, b) => g[b][a]]) for (let a = 0; a < N; a++) { let run = 1, line = ""; for (let b = 0; b < N; b++) { line += at(a, b) ? 1 : 0; if (b && at(a, b) === at(a, b - 1)) { run++; if (run === 5) sum += 3; else if (run > 5) sum++; } else run = 1; } for (const sign of ["10111010000", "00001011101"]) for (let k = line.indexOf(sign); k >= 0; k = line.indexOf(sign, k + 1)) sum += 40; }
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { dark += g[y][x]; if (x && y && g[y][x] === g[y - 1][x] && g[y][x] === g[y][x - 1] && g[y][x] === g[y - 1][x - 1]) sum += 3; }
  return sum + Math.floor(Math.abs(dark * 20 - N * N * 10) / (N * N)) * 10;
}
/** The code as a picture: always dark on white, also at night, because cameras want it so. */
export function qr(text, size = 220) {
  const g = squares(text), N = g.length; let d = ""; g.forEach((row, y) => row.forEach((v, x) => { if (v) d += `M${x} ${y}h1v1h-1z`; }));
  return svg("svg", { viewBox: `-4 -4 ${N + 8} ${N + 8}`, width: size, height: size, class: "qr", role: "img", "aria-label": "The code for your phone", "shape-rendering": "crispEdges" }, svg("rect", { x: -4, y: -4, width: N + 8, height: N + 8, fill: "#fff" }), svg("path", { d, fill: "#16150f" }));
}
