// Places in Mandelbrot's set that repeat themselves for ever: go deeper by a certain step, turn a little, and the same picture is there again. So one strip of it is enough for a dive without an end.
// No page here, so that it can also be counted in the background (fractal_worker.js).
/** [x, y, steps until the orbit comes round again, natural logarithm of how much smaller the next copy is, how far it is turned] */
export const SPOTS = [[-0.7773944430437038, 0.13742194964464235, 1, 0.03974814301537232, 3.011218557248258],
  [0.39227114229600935, 0.19682833301097097, 2, 0.0717454392274623, 2.019593454391853],
  [0.43166570805815707, 0.21884097927433632, 1, 0.10392137778143663, 1.055590075241864],
  [-1.2613954444139779, 0.039802636776667615, 2, 0.05603414749403109, 2.9904835775352225],
  [0.39148243557033285, 0.26699239839278666, 1, 0.03610327780551777, 1.13982268499089],
  [-0.5622026215230372, 0.6428171490727752, 3, 0.39147746391570065, 1.2598454441616642],
  [-0.7488442167048387, 0.10704842434036448, 2, 0.08807522824023153, 0.4029062615240315]];
// MEASURED: here the two ends of a strip differ by one or two parts in a hundred. Higher up the copies are not alike enough, and lower down the numbers of a computer are too coarse.
const START = Math.log(1e-10), TURN = Math.PI * 2, round = (a) => a - TURN * Math.round(a / TURN);
/** How a strip is cut out around a place. tall: how far it goes down before it begins again. lean: how far it turns on the way, for each step down, so that its ends meet. */
export const cuts = SPOTS.map(([, , , deep, turn]) => {
  let best = null; for (let k = 1; k * deep < 1.9 || !best; k++) { const tall = k * deep, lean = round(k * turn) / tall, bad = Math.abs(lean) + Math.max(0, 0.9 - tall) * 3; if (!best || bad < best.bad) best = { tall, lean, bad }; }
  return best;
});
/**
 * The rows from..to of a strip. Across it goes once around the place, down it goes outwards, both without a seam.
 * Four bytes for each dot: how light it is, the colour as a point on a circle (two), and how the surface is turned to the light. Such numbers can be mixed without making a wrong colour.
 */
export function strip({ place, cols, rows, from, to, fine = 1 }) {
  const [x, y, steps, deep] = SPOTS[place], { tall, lean } = cuts[place], out = new Uint8Array((to - from) * cols * 4), part = 1 / (fine * fine); let at = 0;
  for (let r = from; r < to; r++) for (let c = 0; c < cols; c++) {
    let light = 0, u = 0, v = 0, slope = 0;
    for (let k = 0; k < fine * fine; k++) {
      const down = (r + (Math.floor(k / fine) + 0.5) / fine) / rows * tall, far = Math.exp(START + down), a = (c + (k % fine + 0.5) / fine) / cols * TURN + lean * down, ex = Math.cos(a), ey = Math.sin(a), cx = x + far * ex, cy = y + far * ey;
      let p = 0, q = 0, pp = 0, qq = 0, dx = 0, dy = 0, n = 0; while (pp + qq < 1e4 && n < 2500) { const t = 2 * (p * dx - q * dy) + 1; dy = 2 * (p * dy + q * dx); dx = t; q = 2 * p * q + cy; p = pp - qq + cx; pp = p * p; qq = q * q; n++; }
      if (n >= 2500) continue;                                   // as good as never here
      const z = Math.sqrt(pp + qq), dd = dx * dx + dy * dy, log = Math.log(z), edge = z * log / Math.sqrt(dd) / far, hue = ((n - Math.log2(log)) * deep / steps + START + down) * 2;      // the same after every round: a step deeper counts more rounds, and lies further in
      const nx = (p * dx + q * dy) / dd, ny = (q * dx - p * dy) / dd, side = (nx * ex + ny * ey) / (Math.hypot(nx, ny) || 1), away = (ny * ex - nx * ey) / (Math.hypot(nx, ny) || 1);
      light += Math.min(1, Math.pow(edge * 7, 0.38)) * part; u += Math.cos(hue) * part; v += Math.sin(hue) * part; slope += (side * 0.5 + away * 0.87) * part;
    }
    out[at++] = light * 255; out[at++] = 127.5 + u * 127; out[at++] = 127.5 + v * 127; out[at++] = 127.5 + slope * 127;
  }
  return out;
}
