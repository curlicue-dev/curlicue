// What all toys use: colours, chance, sparks and cell pictures.
export const COLOURS = ["#d97757", "#e0a83e", "#7fbf7a", "#4fb8b2", "#338ced", "#9887ef", "#d96a9b"];
export const between = (a, b) => a + Math.random() * (b - a), any = (list) => list[Math.floor(Math.random() * list.length)];
export const disc = (pen, x, y, r) => { pen.beginPath(); pen.arc(x, y, r, 0, 6.2832); pen.fill(); };

/** Sparks and pieces that fly off. Every toy has some. */
export function sparks() {
  let all = [];
  return {
    add(x, y, colour, n, speed, size = 2.4) { for (let i = 0; i < n && all.length < 260; i++) { const a = between(0, 6.28), v = speed * between(0.25, 1); all.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 1, fade: between(0.8, 1.9), size: size * between(0.6, 1.3), colour }); } },
    draw(pen, dt) {
      all = all.filter((s) => (s.life -= dt * s.fade) > 0);
      for (const s of all) { s.vy += 420 * dt; s.x += s.vx * dt; s.y += s.vy * dt; pen.globalAlpha = s.life; pen.fillStyle = s.colour; disc(pen, s.x, s.y, s.size * s.life); }
      pen.globalAlpha = 1;
    },
  };
}

/** A small picture made of cells, shown big. paint(i) gives [red, green, blue, alpha] for each cell. */
export function cells(cols, rows) {
  const canvas = document.createElement("canvas"); canvas.width = cols; canvas.height = rows;
  const small = canvas.getContext("2d"), image = small.createImageData(cols, rows);
  return { data: image.data, draw(pen, w, tall, smooth) { small.putImageData(image, 0, 0); pen.imageSmoothingEnabled = smooth; pen.drawImage(canvas, -w / 2, -tall / 2, w, tall); pen.imageSmoothingEnabled = true; } };
}
export const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

/** The model needs the graphics chip too. When the pictures come too slowly, the next ones are drawn a bit less finely. Give it the time of each frame and the size, it answers with the sharpness. A big picture never gets more than 1.1 million dots: MEASURED with tests/toys_gpu.py, dots times pictures per second is what costs the graphics chip, and no toy may use more than 5% of it. A toy with slow: true gets 30 pictures a second on purpose, and may ask for more dots. */
export function pace() {
  const levels = [1.5, 1.2, 1, 0.8]; let level = 0, last = 0, slow = 0;
  return (time, w, tall, toy) => { const took = time - last; last = time; if (took > 0 && took < 200) slow += (took - slow) * 0.03; if (slow > (toy?.slow ? 48 : 25) && level < levels.length - 1) { level++; slow = toy?.slow ? 33 : 16; } return Math.min(levels[level], devicePixelRatio || 1, Math.sqrt((toy?.dots || 1.1e6) / (w * tall || 1))); };
}

/** For toys with many long lines: the processor paints them, and only the finished picture goes to the graphics chip. MEASURED: such lines took 300 to 380 MB of graphics memory, this way it is 70 to 90 MB, and faster too. fine below 1 paints fewer dots. */
export const inked = (make, fine = 1) => (w, tall) => {
  const toy = make(w, tall), canvas = document.createElement("canvas"), ink = canvas.getContext("2d", { willReadFrequently: true }), draw = toy.frame.bind(toy);
  toy.frame = (pen, dt, seen) => {
    if (!(pen.canvas instanceof HTMLCanvasElement)) return draw(pen, dt, seen);          // fast forward draws nothing
    const sharp = pen.getTransform().a * fine, wide = Math.round(w * sharp), high = Math.round(tall * sharp);
    if (canvas.width !== wide || canvas.height !== high) { canvas.width = wide; canvas.height = high; }
    ink.setTransform(sharp, 0, 0, sharp, wide / 2, high / 2); ink.clearRect(-w / 2, -tall / 2, w, tall); draw(ink, dt, seen); pen.drawImage(canvas, -w / 2, -tall / 2, w, tall);
  };
  return toy;
};

const nothing = () => {}, shine = { addColorStop: nothing }, blank = new Proxy({}, { get: (own, name) => (name in own ? own[name] : name === "getTransform" ? () => ({ a: 1, b: 0, c: 0, d: 1, e: 0, f: 0 }) : name === "measureText" ? () => ({ width: 0 }) : /^create/.test(String(name)) ? () => shine : nothing), set: (own, name, value) => { own[name] = value; return true; } });
/** Lets a toy live a few extra steps without drawing them, for fast forward. Stops after 9 ms, so that it never gets slow instead. */
export function hurry(toy, times, dt, seen) { const until = performance.now() + 9; for (let k = 1; k < times && performance.now() < until; k++) toy.frame(blank, dt, seen); }
export const SPEEDS = [1, 2, 4, 8];
