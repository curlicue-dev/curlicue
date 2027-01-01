// Mandelbrot's set as numbers. No page here, so that it can also be counted in the background (fractal_worker.js).
export const INSIDE = 65535, WIDE = 3.4;
/** How long a dot may be followed. Deeper down it takes longer to see what becomes of it. */
export const patience = (s) => Math.min(1500, 110 + 36 * Math.log2(WIDE / s + 1));

function count(cx, cy, most) {
  const q = (cx - 0.25) ** 2 + cy * cy; if (q * (q + cx - 0.25) <= 0.25 * cy * cy || (cx + 1) ** 2 + cy * cy <= 0.0625) return -1;
  let x = 0, y = 0, xx = 0, yy = 0, n = 0, ox = 0, oy = 0, stop = 8;
  while (xx + yy < 64 && n < most) { y = 2 * x * y + cy; x = xx - yy + cx; xx = x * x; yy = y * y; n++; if (x === ox && y === oy) return -1; if (n === stop) { ox = x; oy = y; stop *= 2; } }
  return n >= most ? -1 : n + 1 - Math.log2(Math.log2(xx + yy) / 2);
}
/** The rows from..to of a picture around x, y that is s wide. For each dot its place among 1024 colours, or INSIDE. */
export function rows({ x, y, s, cols, high, from, to }) {
  const px = s / cols, most = patience(s), out = new Uint16Array((to - from) * cols); let at = 0;
  for (let r = from; r < to; r++) { const cy = y + (r + 0.5 - high / 2) * px; for (let c = 0; c < cols; c++) { const n = count(x + (c + 0.5 - cols / 2) * px, cy, most); out[at++] = n < 0 ? INSIDE : Math.floor(Math.sqrt(Math.max(0, n)) * 118) & 1023; } }
  return out;
}
