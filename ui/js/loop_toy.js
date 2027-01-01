// A loop: sixteen steps that go round and round. Light a square and it sounds each time the line comes by. Untouched, it makes up its own tune and changes it a little every round.
import { any, between, ink, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

const STEPS = 16, NOTES = 7, ROWS = 10, TEMPOS = [["Slow", 5.2], ["Medium", 7], ["Fast", 9.4]];
// Any of the notes fit together. The three rows below them are wood, twig and drum
const SOUND = (row) => (row < NOTES ? () => sfx.chime(8 - row, 0.26) : row === 7 ? () => sfx.tick(6, 0.32) : row === 8 ? () => sfx.tock(1, 0.4) : () => sfx.thud(0.55));

/** A tune that hangs together: a bass drum on the beat, something light between, and a melody that walks in small steps and comes back after half a round. */
export function composed() {
  const on = Array.from({ length: ROWS }, () => new Array(STEPS).fill(false)); let row = 1 + Math.floor(Math.random() * 5);
  for (let s = 0; s < STEPS / 2; s++) if (s === 0 || Math.random() < 0.58) { on[row][s] = true; if (Math.random() < 0.85) on[row][s + 8] = true; const to = row + any([-2, -1, -1, 1, 1, 2]); row = to < 0 || to >= NOTES ? NOTES - 1 - row : to; }
  on[NOTES - 1][any([8, 12])] = true;
  for (let s = 0; s < STEPS; s += 4) on[9][s] = true;
  if (Math.random() < 0.6) on[9][any([6, 10, 14])] = true;
  on[8][4] = on[8][12] = true;
  const light = any([2, 4]); for (let s = 2; s < STEPS; s += light) on[7][s] = true;
  return on;
}

export function loopToy(w, tall) {
  const size = Math.min((w * 0.94) / STEPS, (tall * 0.84) / ROWS), left = -size * STEPS / 2, top = -tall / 2 + tall * 0.03, low = top + size * ROWS, bits = sparks(), rings = [], colours = Array.from({ length: ROWS }, (_, r) => ink(r * 31 + 12, 64, 72));
  let on = composed(), heat = on.map((row) => row.map(() => 0)), at = -1, part = 0.99, mine = false, tempo = 1, rounds = 0, brush = null, seen = null;
  const pads = ["Clear", "Surprise me", ""], padW = Math.min(w * 0.28, size * 4.4), padH = Math.min(tall * 0.075, 34), padY = (low + tall / 2) / 2, padX = (i) => (i - 1) * padW * 1.1;
  const cell = (x, y) => { const s = Math.floor((x - left) / size), r = Math.floor((y - top) / size); return s >= 0 && s < STEPS && r >= 0 && r < ROWS ? [r, s] : null; };
  const pad = (x, y) => (Math.abs(y - padY) < padH * 0.65 ? [0, 1, 2].find((i) => Math.abs(x - padX(i)) < padW / 2) ?? -1 : -1);
  function set(r, s, value) { if (on[r][s] === value) return; on[r][s] = value; if (value) { heat[r][s] = 0.7; SOUND(r)(); } }
  function play() {
    for (let r = 0; r < ROWS; r++) if (on[r][at]) { SOUND(r)(); heat[r][at] = 1; const x = left + (at + 0.5) * size, y = top + (r + 0.5) * size; rings.push({ x, y, age: 0, colour: colours[r] }); if (r < NOTES) bits.add(x, y, colours[r], 3, tall * 0.16, tall * 0.004); }
  }
  /** One note moves, as a player would change a tune that goes on for long. */
  function vary() {
    if (rounds % 12 === 0) { on = composed(); return; }
    const lit = []; for (let r = 0; r < NOTES; r++) for (let s = 0; s < STEPS; s++) if (on[r][s]) lit.push([r, s]);
    if (lit.length > 4) { const [r, s] = any(lit); on[r][s] = false; on[Math.max(0, Math.min(NOTES - 1, r + any([-1, 1])))][Math.random() < 0.6 ? s : Math.floor(between(0, STEPS))] = true; }
  }
  return {
    frame(pen, dt, { mouse }) {
      part += dt * TEMPOS[tempo][1] * (mouse?.right ? 2 : 1);
      if (part >= 1) { part = Math.min(part - 1, 0.5); at = (at + 1) % STEPS; if (at === 0 && rounds++ && !mine) vary(); play(); }
      const here = mouse && cell(mouse.x, mouse.y);
      if (brush !== null) { if (!mouse?.down || mouse.right) brush = null; else if (here && String(here) !== seen) { seen = String(here); set(...here, brush); } }      // held down, it paints
      const gap = size * 0.08, r0 = size * 0.2;
      pen.globalAlpha = 0.1; pen.fillStyle = "#fff"; pen.fillRect(left + at * size, top, size, size * ROWS); pen.globalAlpha = 1;
      for (let r = 0; r < ROWS; r++) for (let s = 0; s < STEPS; s++) {
        const h = heat[r][s] = Math.max(0, heat[r][s] - dt * 2.6), grow = h * size * 0.09, x = left + s * size + gap - grow, y = top + r * size + gap - grow, wide = size - gap * 2 + grow * 2, hover = here && here[0] === r && here[1] === s;
        pen.fillStyle = on[r][s] ? colours[r] : "#ffffff"; pen.globalAlpha = on[r][s] ? 0.72 + h * 0.28 : hover ? 0.24 : s % 4 === 0 ? 0.11 : 0.065;
        pen.beginPath(); pen.roundRect(x, y, wide, wide, r >= NOTES ? wide / 2 : r0); pen.fill();
        if (h > 0.01 && on[r][s]) { pen.globalAlpha = h * 0.55; pen.fillStyle = "#fff"; pen.beginPath(); pen.roundRect(x, y, wide, wide, r >= NOTES ? wide / 2 : r0); pen.fill(); }
      }
      pen.lineWidth = Math.max(1, size * 0.05);
      for (let k = rings.length - 1; k >= 0; k--) { const o = rings[k]; if ((o.age += dt * 2.2) >= 1) { rings.splice(k, 1); continue; } pen.globalAlpha = (1 - o.age) * 0.5; pen.strokeStyle = o.colour; pen.beginPath(); pen.arc(o.x, o.y, size * (0.5 + o.age * 0.9), 0, 6.2832); pen.stroke(); }
      pen.globalAlpha = 1; bits.draw(pen, dt);
      const over = mouse ? pad(mouse.x, mouse.y) : -1; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.font = `600 ${Math.max(10, padH * 0.44)}px "Segoe UI", sans-serif`;
      pads.forEach((name, i) => { pen.globalAlpha = over === i ? 0.22 : 0.1; pen.fillStyle = "#fff"; pen.beginPath(); pen.roundRect(padX(i) - padW / 2, padY - padH / 2, padW, padH, padH / 2); pen.fill(); pen.globalAlpha = 0.85; pen.fillText(name || TEMPOS[tempo][0], padX(i), padY, padW * 0.9); });
      pen.globalAlpha = 1;
    },
    poke(x, y) {
      const spot = cell(x, y), which = pad(x, y);
      if (spot) { mine = true; brush = !on[spot[0]][spot[1]]; seen = String(spot); set(...spot, brush); }
      else if (which === 0) { mine = true; on = on.map((row) => row.map(() => false)); }
      else if (which === 1) { on = composed(); }
      else if (which === 2) tempo = (tempo + 1) % TEMPOS.length;
    },
  };
}
export const LOOPS = { loop: { name: "Loop", since: "1.50", hint: "Light a square, and it sounds each time the line comes by. Hold the mouse down to paint. The seven upper rows are notes that always fit together, the three below are the beat.", make: loopToy } };
