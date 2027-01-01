// The page falls to dust and forms again. The words wear away grain by grain, the dots of the line behind them blow all over the window (dust in line.js), and when nothing is left
// the other page is put in place, and everything gathers again. It can turn round at any moment: what counts is only how much is gone just now.
const GONE = 0.42, BACK = 0.75, STEPS = 14, TILE = 192;              // seconds, pictures of the wear, and how wide they are
let grains = null, at = 0, change = null, running = false, last = 0, light = null; const worn = new Set();

/** Pictures that let less and less through. Fine grain on a few soft patches, so that it does not wear away evenly. */
function grain() {
  const many = TILE * TILE, when = new Float32Array(many), turn = Math.PI * 2 / TILE;
  for (let i = 0; i < many; i++) { const x = i % TILE * turn, y = Math.floor(i / TILE) * turn; when[i] = Math.random() * 0.62 + 0.19 * (1 + (Math.sin(x * 2 + Math.cos(y) * 2) + Math.cos(y * 3 + Math.sin(x * 2))) / 2); }
  const order = Float32Array.from(when).sort(), paper = Object.assign(document.createElement("canvas"), { width: TILE, height: TILE }), pen = paper.getContext("2d");
  return Promise.all(Array.from({ length: STEPS }, (_, k) => {
    const limit = order[Math.floor((k + 1) / (STEPS + 1) * many)], picture = pen.createImageData(TILE, TILE); for (let i = 0; i < many; i++) picture.data[i * 4 + 3] = when[i] > limit ? 255 : 0;
    pen.putImageData(picture, 0, 0); const image = new Image(); image.src = paper.toDataURL(); return image.decode().then(() => image, () => image);      // kept, or the first wear would blink while they load
  }));
}
const clean = (node) => { node.style.maskImage = node.style.maskSize = node.style.opacity = ""; worn.delete(node); };

function wear() {
  const seen = at > 0 ? [...document.querySelectorAll("#main > section, footer.bottom")].filter((n) => { const b = n.getBoundingClientRect(); return b.height > 0 && b.bottom > 0 && b.top < innerHeight; }) : [];
  for (const node of [...worn]) if (!seen.includes(node)) clean(node);
  const k = Math.min(STEPS - 1, Math.floor(at * STEPS));
  for (const node of seen) { worn.add(node); node.style.maskImage = `url(${grains[k].src})`; node.style.maskSize = `${TILE * 0.75}px`; node.style.opacity = at >= 1 ? 0 : 1 - at ** 4; }
}
function step(time) {
  const dt = Math.min(0.05, (time - last) / 1000); last = time; at = Math.max(0, Math.min(1, at + (change ? dt / GONE : -dt / BACK)));
  if (at === 1 && change) { const now = change; change = null; now(); light?.dust(false); }
  wear(); if (at > 0 || change) requestAnimationFrame(step); else running = false;
}

/** put: brings the other page. Called again before that, only the last one counts. */
export async function rebuild(put, behind) {
  change = put; light = behind; if (running) { light?.dust(true); return; }
  running = true; grains ??= await grain(); light?.dust(true); last = performance.now(); requestAnimationFrame(step);
}
/** Makes the pictures before they are needed, when there is nothing else to do. */
export const ready = () => (window.requestIdleCallback || setTimeout)(async () => { grains ??= await grain(); });
