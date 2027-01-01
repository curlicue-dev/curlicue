// A room in the shape of an ellipse. How a toy works is told at the top of toys.js.
import { COLOURS, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

/** Moves a ball in the oval by `way`, and throws it back from the wall. The wall is met exactly, so nothing drifts. */
export function roll(b, way, A, B) {
  for (let k = 0; k < 9 && way > 0; k++) {
    const p = b.ux * b.ux / (A * A) + b.uy * b.uy / (B * B), q = b.x * b.ux / (A * A) + b.y * b.uy / (B * B), r = b.x * b.x / (A * A) + b.y * b.y / (B * B) - 1, far = (-q + Math.sqrt(Math.max(0, q * q - p * r))) / p;
    if (far > way) { b.x += b.ux * way; b.y += b.uy * way; return; }
    b.x += b.ux * far; b.y += b.uy * far; way -= far;
    let nx = b.x / (A * A), ny = b.y / (B * B); const long = Math.hypot(nx, ny), turn = 2 * (b.ux * nx + b.uy * ny) / (long * long); b.ux -= turn * nx; b.uy -= turn * ny; b.hit = 1;
  }
}

/** Balls from one marked point meet in the other after one bounce, whichever way they went, and all at the same moment: every way is as long as the room. From any other place they get lost. */
function ovalToy(w, tall) {
  const up = tall > w, L = Math.max(w, tall) * 0.46, S = Math.min(w, tall) * 0.45, bits = sparks(), TIME = 3.2, MANY = 60, size = Math.min(w, tall) * 0.0085;
  const long = (e) => Math.min(L, S / Math.sqrt(1 - e * e)), here = (m) => (up ? { x: m.y, y: m.x } : { x: m.x, y: m.y });
  let e = 0.72, A, B, c, waves = [], flash = [0, 0], next = 0.3, turn = 0, colour = 0, quiet = 99, held = 0, drag = 0, from = null, fast;
  const shape = (ratio) => { e = Math.max(0.12, Math.min(0.93, ratio)); A = long(e); B = A * Math.sqrt(1 - e * e); c = e * A; fast = 2 * A / TIME; };
  shape(e);
  const near = (p) => (Math.hypot(Math.abs(p.x) - c, p.y) < Math.max(A * 0.1, Math.min(w, tall) * 0.08) ? Math.sign(p.x) || 1 : 0), inside = (p) => p.x * p.x / (A * A) + p.y * p.y / (B * B) < 0.97;
  /** side: -1 or 1 for a marked point, 0 for another place. */
  function wave(side, p) {
    const x = side ? side * c : p.x, y = side ? 0 : p.y; if (waves.length > 13) waves.shift();
    waves.push({ side, far: 0, met: 0, colour: COLOURS[colour++ % COLOURS.length], balls: Array.from({ length: MANY }, (_, i) => { const a = (i + 0.5) / MANY * 6.2832; return { x, y, ux: Math.cos(a), uy: Math.sin(a), hit: 0 }; }) });
    if (side) flash[side > 0 ? 1 : 0] = 0.6; sfx.bloop(side ? 4 : 1, 0.25);
  }
  return {
    frame(pen, dt, { mouse }) {
      quiet += dt; const p = mouse && here(mouse);
      if (!mouse?.down) { if (drag && from?.moved) wave(drag); held = 0; drag = 0; from = null; }
      else if (from) {
        quiet = 0;
        if (drag && (from.moved || Math.abs(p.x - from.x) > A * 0.03)) {
          from.moved = true; let low = 0.12, high = 0.93; const want = Math.max(0, p.x * drag); for (let k = 0; k < 24; k++) { const m = (low + high) / 2; if (m * long(m) < want) low = m; else high = m; }
          if (Math.abs(low - e) > 0.002) { shape(low); waves = []; }
        } else if ((held += dt) > 0.5) { held -= 0.32; if (drag || inside(p)) wave(drag || near(p), p); }
      }
      if (quiet > 9 && (next -= dt) < 0) { next = TIME / 3; wave(turn++ % 12 < 6 ? -1 : 1); }
      pen.save(); if (up) pen.transform(0, 1, 1, 0, 0, 0);
      pen.fillStyle = "rgba(140,130,110,.09)"; pen.strokeStyle = "#cdbf9f"; pen.lineWidth = size * 0.9; pen.beginPath(); pen.ellipse(0, 0, A + size * 1.6, B + size * 1.6, 0, 0, 6.2832); pen.fill(); pen.stroke();
      for (const o of waves) {
        const end = o.side ? 4 : 2.5, way = fast * dt; o.far += way / (2 * A);
        for (const b of o.balls) { b.hit *= Math.exp(-dt * 6); roll(b, way, A, B); }
        if (o.side && Math.floor(o.far) > o.met) { o.met++; const at = o.met % 2 ? -o.side : o.side; flash[at > 0 ? 1 : 0] = 1; sfx.chime(o.met * 2 + (at > 0 ? 1 : 0), 0.3 / o.met + 0.05); const [x, y] = [at * c, 0]; bits.add(x, y, o.colour, 9, A * 0.35, size * 1.1); }
        const seen = Math.min(1, (end - o.far) * 1.6); o.over = seen <= 0; if (o.over) continue;
        pen.strokeStyle = pen.fillStyle = o.colour; pen.globalAlpha = seen * 0.22; pen.lineWidth = size * 0.5; pen.beginPath(); o.balls.forEach((b, i) => { const a = o.balls[i && i - 1]; if (i && Math.hypot(a.x - b.x, a.y - b.y) < A * 0.25) pen.lineTo(b.x, b.y); else pen.moveTo(b.x, b.y); }); pen.stroke();
        pen.globalAlpha = seen; pen.beginPath(); for (const b of o.balls) { const r = size * (1 + b.hit * 0.7); pen.moveTo(b.x + r, b.y); pen.arc(b.x, b.y, r, 0, 6.2832); } pen.fill();
      }
      waves = waves.filter((o) => !o.over); pen.globalAlpha = 1; bits.draw(pen, dt);
      for (const k of [0, 1]) {
        const x = (k ? 1 : -1) * c, on = flash[k], r = size * 1.9; flash[k] *= Math.exp(-dt * 3.2);
        pen.strokeStyle = "#f3e3bd"; pen.lineWidth = size * 0.6; pen.globalAlpha = 0.9; pen.beginPath(); pen.arc(x, 0, r * 1.7, 0, 6.2832); pen.stroke(); pen.fillStyle = "#f3e3bd"; pen.beginPath(); pen.arc(x, 0, r * (0.7 + on * 0.7), 0, 6.2832); pen.fill();
        if (on > 0.03) { pen.globalAlpha = on * 0.6; pen.beginPath(); pen.arc(x, 0, r * (2 + (1 - on) * 6), 0, 6.2832); pen.stroke(); }
      }
      pen.globalAlpha = 1; pen.restore();
    },
    poke(x, y) { const p = here({ x, y }); if (!inside(p)) return; if (quiet > 9) waves = []; quiet = 0; held = 0; drag = near(p); from = { ...p, moved: false }; wave(drag, p); },
  };
}

export const OVALS = { oval: { name: "Oval room", hint: "Click a marked point: the whole wave meets in the other one. Drag a point to change the room. From any other place the wave gets lost.", since: "1.31", make: ovalToy } };
