// Two toys with our own squirrel: an old film in which it steers a steamboat, and a run through the woods.
import { any, between, COLOURS, disc, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), PI = Math.PI;
const read = (key, usual) => { try { return Number(localStorage.getItem(`toy-${key}`) ?? usual); } catch { return usual; } }, keep = (key, value) => { try { localStorage.setItem(`toy-${key}`, value); } catch { /* it is only a score */ } };
const plate = (pen, x, y, w, h, r) => { pen.beginPath(); pen.roundRect(x, y, w, h, r); };
const oval = (pen, x, y, a, b, turn = 0) => { pen.beginPath(); pen.ellipse(x, y, a, b, turn, 0, 7); };

// ---------------------------------------------------------------- the steamboat
// "Turkey in the Straw", an American folk tune from the 1820s: [note, beats]
const TUNE = "76 .5 74 .5 72 .5 74 .5 72 .5 67 .5 64 .5 65 .5 67 .5 69 .5 67 .5 64 .5 67 1 72 .5 74 .5 76 1 76 1 76 .5 74 .5 72 .5 74 .5 76 1 74 1 74 1 76 .5 74 .5 72 .5 74 .5 72 .5 67 .5 64 .5 65 .5 67 .5 69 .5 67 .5 64 .5 67 1 72 .5 74 .5 76 .5 79 .5 79 .5 76 .5 72 .5 74 .5 76 .5 72 .5 74 1 72 1 72 1".split(" ").map(Number);

/** An old film in black and white. A click spins the wheel, the way that you click it; pulling the cord blows the whistle. */
function boatToy(w, tall) {
  const u = tall / 100, half = w / 2 / u, wheel = { x: 30, y: 12, r: 19, turn: 0, speed: 0, way: 1 }, puffs = [], dust = [], cord = { x: 1, y: -31 };
  let clock = 0, beat = 0, at = 0, wait = 1.2, whistle = 0, hop = 0, notch = 0, way = 0, steam = 0, sings = 0, blink = 2, wave = 0, heard = [];
  const grey = (v, a = 1) => `rgba(${v},${v},${Math.round(v * 0.965)},${a})`;
  const grain = document.createElement("canvas"); grain.width = grain.height = 160; { const g = grain.getContext("2d"), d = g.createImageData(160, 160); for (let i = 0; i < d.data.length; i += 4) { const v = Math.random() * 255; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 26; } g.putImageData(d, 0, 0); }
  // The captain is the squirrel of the logo, with the same curves. Its drawing is 100 high: this puts it on the deck, before the wheel.
  const K = 0.8, HOME = wheel.x - 95, DECK = 43 - 89 * K, ink = "#141412", fur = grey(196), pale = grey(238);
  const tailLine = (pen, sway) => { pen.beginPath(); for (let k = 0; k <= 60; k++) { const v = k / 60, a = PI + (1 - v) * 1.45 * 2 * PI, r = 4 + 17 * v; const x = 27 + Math.cos(a) * r + sway * (1 - v * 0.55), y = 34 + Math.sin(a) * r; if (k) pen.lineTo(x, y); else pen.moveTo(x, y); } pen.bezierCurveTo(8, 60, 14, 84, 44, 84); };
  const bodyLine = (pen) => { pen.beginPath(); pen.moveTo(38, 70); pen.bezierCurveTo(39, 55, 48, 45, 60, 41); pen.bezierCurveTo(59, 35, 59, 30, 61, 23); pen.bezierCurveTo(65, 27, 68, 31, 70, 35); pen.bezierCurveTo(78, 37, 86, 43, 89, 49); pen.bezierCurveTo(88, 55, 81, 57, 73, 56); pen.bezierCurveTo(71, 64, 74, 78, 66, 88); pen.bezierCurveTo(56, 90, 46, 90, 40, 86); pen.bezierCurveTo(37, 81, 37, 76, 38, 70); pen.closePath(); };
  /** An arm like a rubber hose: from the shoulder to the hand, with an elbow that hangs when there is arm to spare. */
  function arm(pen, x0, y0, x1, y1, sag) {
    const far = Math.hypot(x1 - x0, y1 - y0), spare = Math.sqrt(Math.max(9, 27 * 27 - far * far)) * 0.55, ex = (x0 + x1) / 2 - (y1 - y0) / (far || 1) * spare * sag, ey = (y0 + y1) / 2 + (x1 - x0) / (far || 1) * spare * sag;
    for (const [colour, thick] of [[ink, 6], [fur, 3.7]]) { pen.strokeStyle = colour; pen.lineWidth = thick * u; pen.beginPath(); pen.moveTo(x0 * u, y0 * u); pen.quadraticCurveTo(ex * u, ey * u, x1 * u, y1 * u); pen.stroke(); }
    const a = Math.atan2(y1 - ey, x1 - ex); pen.save(); pen.translate(x1 * u, y1 * u); pen.rotate(a); pen.fillStyle = "#fff"; pen.strokeStyle = ink; pen.lineWidth = u * 0.8; plate(pen, -3.6 * u, -2.7 * u, 2.6 * u, 5.4 * u, u); pen.fill(); pen.stroke(); oval(pen, 1.2 * u, 0, 3.5 * u, 3.1 * u); pen.fill(); pen.stroke(); pen.lineWidth = u * 0.6; for (const k of [-1, 0.6]) { pen.beginPath(); pen.moveTo(1.4 * u, k * u); pen.lineTo(4.2 * u, k * 1.1 * u); pen.stroke(); } pen.restore();
  }
  /** The fingers of the far hand, closed over the rim. */
  const grasp = (pen, x, y) => { pen.fillStyle = "#fff"; pen.strokeStyle = ink; pen.lineWidth = u * 0.7; for (const k of [-1.6, 0, 1.6]) { oval(pen, (x + 0.8) * u, (y + k) * u, 2.1 * u, 0.95 * u); pen.fill(); pen.stroke(); } };
  /** Where a hand is: it holds a spoke for a quarter turn, lets go, and reaches back for the next one. The hands take turns, whichever way the wheel goes. */
  function hand(k) {
    const v = (((wheel.turn / (PI / 2) + k) % 2) + 2) % 2, hold = v < 1, back = v - 1, a = hold ? PI * 0.75 + v * PI / 2 : PI * 1.25 - (back * back * (3 - 2 * back)) * PI / 2, r = hold ? wheel.r * 0.97 : wheel.r * 0.97 + Math.sin(back * PI) * 7;
    return [wheel.x + Math.cos(a) * r, wheel.y + Math.sin(a) * r];
  }
  /** part 0 is the far arm, 1 the body, 2 the near arm, 3 the head once more, so that no arm hides the face. */
  function captain(pen, part) {
    const swing = Math.sin(beat * PI), dip = Math.abs(swing) * 0.035 + hop * 0.05, lean = swing * 0.025 + clamp(wheel.speed * 0.006, -0.06, 0.06), pulls = whistle > 0.35, up = [cord.x, cord.y + 9], turnOf = (x, y) => { const px = (x - 55) * K, py = (y - 89) * K * (1 - dip), c = Math.cos(lean), s = Math.sin(lean); return [HOME + 55 * K + px * c - py * s, 43 + px * s + py * c]; }, shoulder = turnOf(66, 62);
    pen.lineCap = pen.lineJoin = "round";
    if (part === 0) { if (pulls) arm(pen, shoulder[0] + 1, shoulder[1] - 1, ...up, -0.6); else arm(pen, shoulder[0] + 2, shoulder[1], ...hand(1), 1); return; }      // the arm behind him
    if (part === 2) { arm(pen, shoulder[0] - 3, shoulder[1] + 2, ...hand(0), 1); return; }
    pen.save(); pen.translate((HOME + 55 * K) * u, 43 * u); pen.rotate(lean); pen.scale(K * u, K * u * (1 - dip)); pen.translate(-55, -89); if (part === 3) { pen.beginPath(); pen.moveTo(54, 10); pen.lineTo(100, 10); pen.lineTo(100, 60); pen.lineTo(74, 57.4); pen.lineTo(54, 52); pen.clip(); }
    const sway = Math.sin(beat * PI - 0.7) * 1.8; pen.strokeStyle = ink; pen.lineWidth = 11.5; tailLine(pen, sway); pen.stroke(); pen.strokeStyle = fur; pen.lineWidth = 8.2; pen.stroke(); pen.strokeStyle = grey(226); pen.lineWidth = 2; pen.stroke();
    bodyLine(pen); pen.fillStyle = fur; pen.fill(); pen.save(); pen.clip(); pen.fillStyle = pale; oval(pen, 71, 74, 9, 18, 0.12); pen.fill(); oval(pen, 82, 53, 9, 5.4, 0.2); pen.fill(); pen.fillStyle = grey(40); pen.beginPath(); pen.moveTo(52, 53); pen.lineTo(75, 57); pen.lineTo(76, 62); pen.lineTo(50, 59); pen.fill(); pen.restore(); pen.strokeStyle = ink; pen.lineWidth = 2.4; bodyLine(pen); pen.stroke();
    pen.fillStyle = grey(40); pen.beginPath(); pen.moveTo(71, 58); pen.lineTo(79, 62 + sway * 0.4); pen.lineTo(75, 69 + sway * 0.4); pen.closePath(); pen.fill(); pen.stroke();      // the ends of the scarf
    pen.strokeStyle = ink; pen.lineWidth = 2; pen.beginPath(); pen.arc(52, 78, 10, PI * 1.05, PI * 1.85); pen.stroke();                    // the haunch
    const tap = Math.max(0, Math.sin(beat * PI * 2)) * 0.3; for (const [x, a] of [[52, 0], [69, -tap]]) { pen.save(); pen.translate(x - 6, 88); pen.rotate(a); pen.fillStyle = grey(228); pen.lineWidth = 2; oval(pen, 7, 0, 8.6, 3.8); pen.fill(); pen.stroke(); pen.restore(); }
    pen.fillStyle = ink; if (blink < 0.12) { pen.lineWidth = 1.8; pen.beginPath(); pen.moveTo(70, 45); pen.lineTo(76, 45.6); pen.stroke(); } else { oval(pen, 73, 44.6, 3.3, 4.2); pen.fill(); pen.fillStyle = "#fff"; disc(pen, 74.2, 43, 1.25); }
    pen.fillStyle = ink; oval(pen, 88.6, 48.6, 2.9, 2.3); pen.fill(); if (sings > 0 || pulls) { oval(pen, 83, 55, 2.5, pulls ? 3.4 : 2.6); pen.fill(); } else { pen.lineWidth = 1.7; pen.beginPath(); pen.arc(80, 50.5, 5, 0.35, 1.9); pen.stroke(); pen.fillStyle = "#fff"; pen.lineWidth = 1; plate(pen, 82.4, 55, 2.8, 3.6, 0.7); pen.fill(); pen.stroke(); }
    // the captain's cap, before the ear
    pen.save(); pen.translate(74.5, 34); pen.rotate(0.3 + (pulls ? -0.12 : 0)); pen.translate(0, -hop * 3); pen.strokeStyle = ink; pen.lineWidth = 1.9; pen.fillStyle = "#fff"; pen.beginPath(); pen.moveTo(-8.5, 0); pen.bezierCurveTo(-13, -9, -6, -12.5, 1, -12); pen.bezierCurveTo(9, -11.5, 13, -8, 8.5, 0); pen.closePath(); pen.fill(); pen.stroke(); pen.fillStyle = ink; plate(pen, -9, -3, 18, 4.6, 1.2); pen.fill(); pen.beginPath(); pen.moveTo(5, 1); pen.quadraticCurveTo(15, 0.6, 16, 4.4); pen.quadraticCurveTo(10, 4.6, 5, 1.4); pen.fill(); pen.stroke(); pen.fillStyle = "#fff"; disc(pen, 4, -5.4, 1.7); pen.restore();
    pen.restore();
  }
  return {
    slow: true,                                                  // an old film has 24 pictures a second anyway
    frame(pen, dt, { mouse }) {
      clock += dt; blink -= dt; if (blink < 0) blink = between(1.6, 4.5); hop *= Math.exp(-dt * 5); whistle = Math.max(0, whistle - dt); sings = Math.max(0, sings - dt); wave = Math.max(0, wave - dt);
      const quick = 1 + Math.min(1.2, Math.abs(wheel.speed) * 0.12), tempo = 2.05 * quick; beat += dt * tempo; way += dt * (6 + Math.abs(wheel.speed) * 2.2);
      wait -= dt * tempo; if (wait <= 0 && whistle <= 0) { const note = TUNE[at], long = TUNE[at + 1]; sfx.note(note + 12, 0.13); if (at % 8 === 0) sfx.note(note - 24, 0.1); sings = long / tempo * 0.75; wait += long; heard.push({ x: -4, y: -4, t: 0, k: at }); at = (at + 2) % TUNE.length; if (!at) wait += 2; }
      if (mouse?.down && whistle <= 0) wheel.speed += wheel.way * dt * 9;
      wheel.speed = clamp(wheel.speed, -13, 13); wheel.speed += ((whistle > 0.35 ? 0.6 : 2.3 + Math.sin(beat * PI * 2) * 0.7) * wheel.way - wheel.speed) * Math.min(1, dt * 0.75);      // he always steers; a click makes him spin it
      wheel.turn += wheel.speed * dt; const now = Math.floor(wheel.turn / (PI / 4)); if (now !== notch) { notch = now; sfx.tock(1, Math.min(0.26, 0.05 + Math.abs(wheel.speed) * 0.015)); }
      const jump = Math.random() < 0.02 ? between(-0.5, 0.5) * u : 0; pen.save(); pen.translate(0, jump + Math.sin(clock * 1.3) * u * 0.5); pen.lineJoin = pen.lineCap = "round";
      pen.fillStyle = grey(214); pen.fillRect(-w / 2 - 9, -tall / 2 - 9, w + 18, tall + 18); pen.fillStyle = grey(236); disc(pen, half * 0.55 * u, -26 * u, u * 9);
      const hills = (speed, high, base, tone, step) => { pen.fillStyle = grey(tone); pen.beginPath(); pen.moveTo(-w / 2, 40 * u); for (let x = -half - 2; x <= half + 2; x += 2) { const p = (x + way * speed) / step; pen.lineTo(x * u, (base - (Math.sin(p) * 0.6 + Math.sin(p * 2.3 + 1) * 0.4) * high) * u); } pen.lineTo(w / 2, 40 * u); pen.fill(); };
      hills(0.25, 9, 0, 186, 17); hills(0.7, 6, 9, 158, 11);
      for (let k = -1; k < half / 9 + 2; k++) { const x = -half + ((k * 18 - way * 1.1) % (half * 2 + 36) + half * 2 + 36) % (half * 2 + 36) - 18, h = 9 + (k * 7919 % 5); pen.fillStyle = grey(96); pen.fillRect((x - 0.7) * u, (19 - h) * u, 1.4 * u, h * u); pen.fillStyle = grey(118); disc(pen, x * u, (18 - h) * u, u * 4.6); disc(pen, (x + 3) * u, (21 - h) * u, u * 3.4); }
      pen.fillStyle = grey(140); pen.fillRect(-w / 2 - 9, 19 * u, w + 18, 40 * u); pen.strokeStyle = grey(205); pen.lineWidth = u * 0.6; for (let r = 0; r < 5; r++) for (let k = 0; k < half / 6; k++) { const x = ((k * 12 + r * 5 - way * (1.4 + r * 0.5)) % (half * 2 + 12) + half * 2 + 12) % (half * 2 + 12) - half - 6, y = 22 + r * 5; pen.beginPath(); pen.arc(x * u, y * u, u * 2.4, PI * 1.15, PI * 1.85); pen.stroke(); }
      steam -= dt * quick; if (steam < 0) { steam = 0.34; for (const x of [44, 55]) if (x < half - 4) puffs.push({ x, y: -38, r: 2.4, t: 0 }); }
      if (whistle > 0.3 && Math.random() < dt * 40) puffs.push({ x: cord.x + 4 + between(-1, 1), y: -44, r: 1.4, t: 0.2, quick: 1 });
      for (let k = puffs.length - 1; k >= 0; k--) { const p = puffs[k]; p.t += dt * 0.55; p.y -= dt * (p.quick ? 22 : 11); p.x -= dt * (5 + p.t * 9); p.r += dt * 4; if (p.t > 1) { puffs.splice(k, 1); continue; } pen.globalAlpha = 1 - p.t; pen.fillStyle = grey(p.quick ? 245 : 78); disc(pen, p.x * u, p.y * u, p.r * u); pen.fillStyle = grey(p.quick ? 255 : 104); disc(pen, (p.x - p.r * 0.25) * u, (p.y - p.r * 0.3) * u, p.r * 0.6 * u); } pen.globalAlpha = 1;
      const press = Math.abs(Math.sin(beat * PI)) * 1.6; for (const x of [44, 55]) { if (x > half - 4) continue; pen.fillStyle = "#1c1c1a"; pen.fillRect((x - 2.6 - press * 0.3) * u, (-34 + press) * u, (5.2 + press * 0.6) * u, 80 * u); plate(pen, (x - 4.2) * u, (-37 + press) * u, 8.4 * u, 4 * u, u); pen.fill(); pen.fillStyle = grey(190); pen.fillRect((x - 2.8) * u, (-24 + press) * u, 5.6 * u, 3 * u); }
      pen.fillStyle = grey(232); pen.fillRect(-w / 2 - 9, 43 * u, w + 18, 12 * u); pen.strokeStyle = "#1c1c1a"; pen.lineWidth = u; pen.beginPath(); pen.moveTo(-w / 2 - 9, 43 * u); pen.lineTo(w / 2 + 9, 43 * u); pen.stroke(); pen.lineWidth = u * 0.5; for (let x = -Math.ceil(half / 9) * 9; x < half + 9; x += 9) { pen.beginPath(); pen.moveTo(x * u, 43 * u); pen.lineTo((x - 3) * u, 55 * u); pen.stroke(); }
      for (const x of [-half + 5, half - 5]) { pen.fillStyle = grey(240); pen.fillRect((x - 1.7) * u, -60 * u, 3.4 * u, 103 * u); pen.strokeStyle = "#1c1c1a"; pen.lineWidth = u * 0.7; pen.strokeRect((x - 1.7) * u, -60 * u, 3.4 * u, 103 * u); } pen.fillStyle = grey(240); pen.fillRect(-w / 2 - 9, -56 * u, w + 18, 9 * u); pen.beginPath(); for (let x = -half - 6; x < half + 6; x += 6) pen.arc((x + 3) * u, -47 * u, 3 * u, PI, 0, true); pen.fill(); pen.stroke();
      const pulled = whistle > 0.35 ? 4 : 0; pen.strokeStyle = "#1c1c1a"; pen.lineWidth = u * 0.7; pen.beginPath(); pen.moveTo(cord.x * u, -47 * u); pen.lineTo(cord.x * u, (cord.y + pulled) * u); pen.stroke(); pen.lineWidth = u * 1.3; pen.beginPath(); pen.arc(cord.x * u, (cord.y + 3 + pulled) * u, 2.6 * u, 0, 7); pen.stroke();
      captain(pen, 1); captain(pen, 0); captain(pen, 3); pen.save(); pen.translate(wheel.x * u, wheel.y * u); pen.fillStyle = "#1c1c1a"; pen.beginPath(); pen.moveTo(-4 * u, 31 * u); pen.lineTo(-2.4 * u, 0); pen.lineTo(2.4 * u, 0); pen.lineTo(4 * u, 31 * u); pen.fill(); pen.rotate(wheel.turn);
      const blur = clamp((Math.abs(wheel.speed) - 7) / 10, 0, 0.75); for (let k = 0; k < 8; k++) { pen.save(); pen.rotate(k * PI / 4); pen.fillStyle = grey(210); pen.strokeStyle = "#1c1c1a"; pen.lineWidth = u * 0.7; pen.globalAlpha = 1 - blur; plate(pen, 2 * u, -1.05 * u, (wheel.r + 1) * u, 2.1 * u, u * 0.6); pen.fill(); pen.stroke(); oval(pen, (wheel.r + 3.6) * u, 0, 3.4 * u, 1.7 * u); pen.fill(); pen.stroke(); pen.restore(); } if (blur) { pen.globalAlpha = blur * 0.5; pen.fillStyle = grey(200); disc(pen, 0, 0, (wheel.r + 6) * u); pen.globalAlpha = 1; }
      pen.strokeStyle = "#1c1c1a"; pen.lineWidth = u * 4.6; pen.beginPath(); pen.arc(0, 0, wheel.r * 0.78 * u, 0, 7); pen.stroke(); pen.strokeStyle = grey(222); pen.lineWidth = u * 3; pen.beginPath(); pen.arc(0, 0, wheel.r * 0.78 * u, 0, 7); pen.stroke(); pen.fillStyle = "#1c1c1a"; disc(pen, 0, 0, 4 * u); pen.fillStyle = grey(205); disc(pen, 0, 0, 2.5 * u); pen.restore();
      captain(pen, 2); if (whistle <= 0.35) { const [hx, hy] = hand(1); grasp(pen, hx, hy); } captain(pen, 3); heard = heard.filter((n) => (n.t += dt * 0.7) < 1); pen.fillStyle = "#1c1c1a"; pen.textAlign = "center"; for (const n of heard) { pen.globalAlpha = 1 - n.t; pen.font = `${7 * u}px "Segoe UI Symbol", sans-serif`; pen.fillText(n.k % 4 ? "♪" : "♫", (n.x + n.t * 14 + Math.sin(n.t * 9) * 2) * u, (n.y - 6 - n.t * 26) * u); } pen.globalAlpha = 1; pen.restore();
      // the film itself: grain, flicker, dust, scratches, and dark corners
      const gx = Math.random() * 160, gy = Math.random() * 160, size = Math.max(1, u * 0.26); pen.save(); pen.scale(size, size); const pat = pen.createPattern(grain, "repeat"); if (pat) { pen.translate(-gx, -gy); pen.fillStyle = pat; pen.fillRect(-w / 2 / size, -tall / 2 / size, w / size + 170, tall / size + 170); } pen.restore();
      pen.fillStyle = `rgba(0,0,0,${0.02 + Math.random() * 0.045})`; pen.fillRect(-w / 2, -tall / 2, w, tall); if (Math.random() < dt * 4) dust.push({ x: between(-w / 2, w / 2), y: between(-tall / 2, tall / 2), n: 3, r: between(0.3, 1) * u }); for (let k = dust.length - 1; k >= 0; k--) { const d = dust[k]; pen.fillStyle = "#1a1a18aa"; oval(pen, d.x, d.y, d.r, d.r * 0.6, d.x); pen.fill(); if (--d.n < 1) dust.splice(k, 1); } if (Math.sin(clock * 0.9) > 0.8) { pen.fillStyle = "#ffffff55"; pen.fillRect(Math.sin(Math.floor(clock * 11)) * u * 0.4 + w * 0.21, -tall / 2, Math.max(1, u * 0.2), tall); }
      const dark = pen.createRadialGradient(0, 0, tall * 0.42, 0, 0, Math.hypot(w, tall) * 0.56); dark.addColorStop(0, "#0000"); dark.addColorStop(1, "#000000b0"); pen.fillStyle = dark; pen.fillRect(-w / 2, -tall / 2, w, tall);
    },
    poke(x, y) {
      const px = x / u, py = y / u; hop = 1;
      if (Math.abs(px - cord.x) < 9 && py < cord.y + 16) { if (whistle <= 0) { whistle = 1.9; sfx.steam(); } return; }
      wheel.way = px < wheel.x ? -1 : 1; wheel.speed = wheel.way * between(10, 13); sfx.whoosh(0.3);
    },
  };
}

// ---------------------------------------------------------------- a run through the woods
const WOODS = [{ sky: ["#8fd0ec", "#e4f4ec"], far: "#a9cfc0", near: "#7fb591", soil: "#8a5a3c", top: "#5fa355", leaf: "#4c8f52" }, { sky: ["#f3a86b", "#fbe3b8"], far: "#d99a74", near: "#b9724f", soil: "#6e4432", top: "#c9822f", leaf: "#c8622c" }, { sky: ["#3a4a86", "#9a8fc4"], far: "#56609c", near: "#3f4a7c", soil: "#46405e", top: "#5c7fa8", leaf: "#4a668f" }, { sky: ["#bfe0f2", "#ffffff"], far: "#c3d8e6", near: "#9fbfd3", soil: "#7c6a68", top: "#f4f8fb", leaf: "#6f9c93" }];
/** Run, jump, collect acorns, and land on beetles. The way ends at a hollow tree. */
function runToy(w, tall) {
  const T = tall / 12.5, view = w / T, bits = sparks(), WAY = 150, RUN = 8.2, G = 52, JUMP = 18.6;
  let solid, acorns, foes, springs, me, eye = 0, level = 0, got = 0, best = read("acornrun", 0), hearts = 3, clock = 0, mine = false, typed = {}, notes = [], done = 0, lost = 0, jumpAsked = -9, robot = 0;
  const block = (x, y) => solid.get(x * 64 + y), put = (x, y, kind) => solid.set(x * 64 + y, { x, y, kind, hit: 0 });
  function build() {
    solid = new Map(); acorns = []; foes = []; springs = []; done = lost = 0; let x = 0, g = 3; const column = (n, high) => { for (let k = 0; k < n; k++, x++) for (let y = 0; y < high; y++) put(x, y, y === high - 1 ? "top" : "soil"); }, nut = (ax, ay) => acorns.push({ x: ax, y: ay, t: Math.random() * 6 }), foe = (ax, ay) => foes.push({ x: ax, y: ay, v: -1.6, dead: 0 });
    column(9, g); let before = "";
    while (x < WAY) {
      const kind = any(["gap", "step", "boxes", "bridge", "foes", "stairs", "spring", "flat"].filter((k) => k !== before)), hard = Math.min(1, level / 5); before = kind;
      if (kind === "gap") { const n = 2 + Math.floor(Math.random() * (1.5 + hard)); for (let k = 0; k < n; k++) nut(x + k + 0.5, g + 2.3 + Math.sin((k + 0.5) / n * PI)); x += n; column(4, g); }
      if (kind === "step") { g = clamp(g + any([-2, -1, 1, 2]), 2, 5); column(5, g); nut(x - 2.5, g + 0.7); nut(x - 1.5, g + 0.7); }
      if (kind === "boxes") { const n = any([3, 4, 5]), from = x + 2; column(n + 4, g); for (let k = 0; k < n; k++) put(from + k, g + 3, k % 2 ? "gold" : "crate"); if (Math.random() < 0.5 + hard * 0.4) foe(from + 1, g); }
      if (kind === "bridge") { const n = any([5, 6, 7]), up = g + any([1, 2]); for (let k = 0; k < n; k++) if (k > 0 && k < n - 1) { put(x + k, up, "plank"); if (k % 2) nut(x + k + 0.5, up + 1.7); } x += n; column(5, g); }
      if (kind === "foes") { column(9, g); foe(x - 3, g); if (Math.random() < 0.4 + hard * 0.5) foe(x - 5.5, g); for (let k = 0; k < 3; k++) nut(x - 6 + k, g + 0.7); }
      if (kind === "stairs") { for (let k = 1; k <= 3; k++) column(1, g + k); nut(x - 0.5, g + 4); column(1, g + 3); x += 2; column(5, g); }
      if (kind === "spring") { column(7, g); springs.push({ x: x - 5, y: g, t: 0 }); for (let k = 0; k < 4; k++) nut(x - 4.5 + (k % 2), g + 4.6 + Math.floor(k / 2)); for (let k = 0; k < 3; k++) put(x - 3 + k, g + 4, "plank"); nut(x - 1.5, g + 5.7); }
      if (kind === "flat") { column(5, g); nut(x - 3, g + 0.7); }
    }
    column(16, g); me = { x: 3, y: 3, vx: 0, vy: 0, on: true, face: 1, step: 0, safe: 3, hurt: 0, late: 0, jumps: 0, end: x - 9, g, still: 0 }; eye = 0;
  }
  build();
  const say = (x, y, text) => notes.push({ x, y, text, t: 0 }), full = (x, y) => { const b = block(Math.floor(x), Math.floor(y)); return b && b.kind !== "plank" ? b : null; };
  const pain = () => { if (me.hurt > 0 || done) return; hearts--; me.hurt = 1.6; sfx.thud(0.6); bits.add(sx(me.x), sy(me.y + 0.5), "#fff", 14, T * 8, T * 0.07); if (hearts <= 0) { lost = 0.01; me.vy = 14; if (got > best && mine) keep("acornrun", best = got); } }, take = (n = 1) => { got += n; sfx.chime(7 + got % 5, 0.2); if (got % 50 === 0 && hearts < 5) { hearts++; say(me.x, me.y + 2, "One more heart"); sfx.party(); } };
  const sx = (x) => (x - eye) * T - w / 2, sy = (y) => tall / 2 - y * T;
  function step(h, go, hold) {
    const want = go * RUN; me.vx += clamp(want - me.vx, -h * (me.on ? 60 : 36), h * (me.on ? 60 : 36)); if (go) me.face = go;
    me.late = me.on ? 0.09 : me.late - h; if (clock - jumpAsked < 0.13 && me.late > 0) { me.vy = JUMP; me.on = false; me.late = 0; jumpAsked = -9; me.held = true; sfx.boing(3, 0.22); }
    if (me.held && !hold && me.vy > 7) me.vy = 7; if (me.vy <= 0) me.held = false; me.vy = Math.max(-24, me.vy - G * h);
    const R = 0.33, H = 1.05; me.x += me.vx * h; for (const y of [me.y + 0.08, me.y + 0.6, me.y + H - 0.05]) { if (me.vx > 0 && full(me.x + R, y)) { me.x = Math.floor(me.x + R) - R - 0.001; me.vx = 0; } else if (me.vx < 0 && (full(me.x - R, y) || me.x < R)) { me.x = Math.floor(me.x - R) + 1 + R + 0.001; me.vx = 0; } }
    const was = me.y; me.y += me.vy * h; me.on = false;
    if (me.vy <= 0) { for (const x of [me.x - R * 0.8, me.x + R * 0.8]) { const b = block(Math.floor(x), Math.floor(me.y)); if (b && was >= b.y + 1 - 0.02) { if (me.vy < -13) for (const s of [-1, 1]) bits.add(sx(me.x + s * 0.3), sy(b.y + 1), "#d8c8a8", 2, T * 2.5, T * 0.05); me.y = b.y + 1; me.vy = 0; me.on = true; } } } else for (const x of [me.x - R * 0.7, me.x + R * 0.7]) { const b = full(x, me.y + H); if (b) { me.y = b.y - H; me.vy = -1; if (b.kind === "gold") { b.kind = "used"; b.hit = 1; take(3); say(b.x + 0.5, b.y + 1.4, "+3"); for (let k = 0; k < 3; k++) bits.add(sx(b.x + 0.5), sy(b.y + 1.2), "#c98a3c", 3, T * 5, T * 0.09); } else if (b.kind === "crate") { solid.delete(b.x * 64 + b.y); sfx.smash(0.3); bits.add(sx(b.x + 0.5), sy(b.y + 0.5), "#b07a4c", 14, T * 7, T * 0.1); } else sfx.tock(0, 0.2); break; } }
  }
  return {
    now: () => ({ x: me.x, y: me.y, end: me.end, level, hearts, got, lost }),
    frame(pen, dt, { mouse }) {
      clock += dt; const wood = WOODS[level % WOODS.length]; let go = 0, hold = false;
      if (mine) { go = (mouse?.down || typed.d ? 1 : 0) - (typed.a ? 1 : 0); hold = Boolean(mouse?.right || typed.jump); }
      else { go = 1; hold = true; robot -= dt; const f = Math.floor(me.x), ground = (x) => { for (let y = Math.floor(me.y + 0.1) - 1; y >= 0; y--) if (block(x, y)) return y + 1; return -9; }, wall = full(me.x + 1.1, me.y + 0.3) || full(me.x + 0.6, me.y + 0.3), hole = ground(f + 1) < me.y - 2.5, foe = foes.some((e) => !e.dead && e.x - me.x > 0.5 && e.x - me.x < 2.3 && Math.abs(e.y - me.y) < 1); if (me.on && robot <= 0 && (wall || hole || foe)) { jumpAsked = clock; robot = 0.1; } me.still = Math.abs(me.vx) < 0.5 && !done ? me.still + dt : 0; if (me.still > 1.2) { me.still = 0; me.x += 1.2; me.y += 3; } }
      if (done) { go = me.x < me.end + 1.6 ? 1 : 0; hold = false; done += dt; if (done > 3) { level++; build(); return; } }
      if (lost) { lost += dt; me.vy -= G * dt; me.y += me.vy * dt; if (lost > 2.2 && !mine) { hearts = 3; got = 0; level = 0; build(); return; } }
      else for (let s = 0; s < 4; s++) step(dt / 4, go, hold);
      me.step += Math.abs(me.vx) * dt; me.hurt = Math.max(0, me.hurt - dt);
      if (me.on && [-1, 0, 1].every((k) => block(Math.floor(me.x) + k, Math.round(me.y) - 1)?.kind === "top") && !foes.some((e) => !e.dead && Math.abs(e.x - me.x) < 4)) me.safe = [me.x, me.y];
      if (me.y < -2 && !lost) { me.hurt = 0; pain(); if (!lost) { [me.x, me.y] = Array.isArray(me.safe) ? me.safe : [3, 3]; me.vx = me.vy = 0; } }
      if (!lost) {
        for (const a of acorns) if (Math.abs(a.x - me.x) < 0.75 && Math.abs(a.y - me.y - 0.5) < 0.9) { a.gone = true; take(); bits.add(sx(a.x), sy(a.y), "#eab021", 5, T * 4, T * 0.06); } acorns = acorns.filter((a) => !a.gone);
        for (const s of springs) if (Math.abs(s.x + 0.5 - me.x) < 0.75 && me.y < s.y + 0.75 && me.y >= s.y - 0.1 && me.vy <= 0) { me.vy = 25; me.held = false; me.on = false; s.t = 1; sfx.boing(6, 0.5); }
        for (const e of foes) { if (e.dead) continue; if (Math.abs(e.x - me.x) < 0.75 && me.y < e.y + 0.8 && me.y > e.y - 0.6) { if (me.vy < -1 || me.y > e.y + 0.45) { e.dead = 0.01; me.vy = hold ? 17 : 11; me.held = hold; take(2); say(e.x, e.y + 1.3, "+2"); sfx.bloop(2); bits.add(sx(e.x), sy(e.y + 0.3), "#5a4bb0", 8, T * 5, T * 0.07); } else pain(); } }
        if (!done && me.x > me.end) { done = 0.01; sfx.party(); for (const c of COLOURS) bits.add(sx(me.end + 2), sy(me.g + 4), c, 12, T * 9, T * 0.09); if (got > best && mine) keep("acornrun", best = got); }
      }
      for (const e of foes) { if (e.dead) { e.dead += dt * 2.4; continue; } if (Math.abs(e.x - me.x) > view) continue; const next = e.x + e.v * dt, front = next + Math.sign(e.v) * 0.4; if (full(front, e.y + 0.3) || !block(Math.floor(front), Math.round(e.y) - 1)) e.v = -e.v; else e.x = next; } foes = foes.filter((e) => e.dead < 1);
      eye += (clamp(me.x + me.vx * 0.14 - view * 0.4, 0, me.end + 9 - view) - eye) * Math.min(1, dt * 7);
      // ------------------------------------------------ the picture
      pen.save(); pen.beginPath(); pen.rect(-w / 2, -tall / 2, w, tall); pen.clip(); const sky = pen.createLinearGradient(0, -tall / 2, 0, tall / 2); sky.addColorStop(0, wood.sky[0]); sky.addColorStop(1, wood.sky[1]); pen.fillStyle = sky; pen.fillRect(-w / 2, -tall / 2, w, tall);
      pen.fillStyle = "#ffffff99"; for (let k = 0; k < 6; k++) { const x = ((k * 7.3 - eye * 0.12 - clock * 0.12) % (view + 6) + view + 6) % (view + 6) - 3, y = 9.2 + (k * 37 % 5) * 0.55; heap(pen, x * T - w / 2, tall / 2 - y * T, [[0, 0, 0.62], [0.7, -0.16, 0.5], [-0.7, -0.05, 0.42]]); }
      const far = (speed, step, base, high, colour) => { pen.fillStyle = colour; for (let k = Math.floor(eye * speed / step) - 1; k < (eye * speed + view) / step + 1; k++) { const x = (k * step - eye * speed) * T - w / 2, r = (high + (Math.abs(k * 7919) % 5) * 0.35) * T; oval(pen, x, tall / 2 - base * T, step * 0.72 * T, r); pen.fill(); } }; far(0.2, 5, 2, 3, wood.far); far(0.42, 3.4, 1, 3, wood.near);
      for (let k = Math.floor(eye * 0.65 / 4) - 1; k < (eye * 0.65 + view) / 4 + 1; k++) { const x = (k * 4 + (Math.abs(k * 31) % 3) - eye * 0.65) * T - w / 2, y = tall / 2 - 2 * T, h = (2.6 + Math.abs(k * 17) % 3 * 0.7) * T; pen.fillStyle = wood.soil; pen.globalAlpha = 0.55; pen.fillRect(x - T * 0.13, y - h, T * 0.26, h + T * 2); pen.fillStyle = wood.leaf; heap(pen, x, y - h, [[0, 0, 1], [-0.7, 0.5, 0.72], [0.7, 0.45, 0.76]]); pen.globalAlpha = 1; }
      const hx = sx(me.end + 3), hy = sy(me.g); pen.fillStyle = "#6b472f"; pen.beginPath(); pen.moveTo(hx - T * 1.9, hy); pen.quadraticCurveTo(hx - T * 1.1, hy - T * 2, hx - T * 1.2, hy - T * 6); pen.lineTo(hx + T * 1.2, hy - T * 6); pen.quadraticCurveTo(hx + T * 1.1, hy - T * 2, hx + T * 1.9, hy); pen.fill(); pen.fillStyle = wood.leaf; for (const [a, b, r] of [[0, 7.4, 2.3], [-2, 6.4, 1.8], [2, 6.5, 1.8], [-0.9, 5.7, 1.4], [1, 5.6, 1.5]]) disc(pen, hx + a * T, hy - b * T, r * T); pen.fillStyle = "#2c1a12"; oval(pen, hx - T * 0.3, hy - T * 0.95, T * 0.72, T * 1.05); pen.fill();
      for (const b of solid.values()) {
        if (b.x < eye - 1 || b.x > eye + view) continue; const x = sx(b.x), y = sy(b.y + 1) - Math.sin(b.hit * PI) * T * 0.25; b.hit = Math.max(0, b.hit - dt * 5);
        if (b.kind === "soil" || b.kind === "top") { pen.fillStyle = wood.soil; pen.fillRect(x, y, T + 0.7, T + 0.7); if ((b.x * 7 + b.y * 13) % 5 === 0) { pen.fillStyle = "#0000001c"; oval(pen, x + T * 0.5, y + T * 0.62, T * 0.16, T * 0.1); pen.fill(); } if (b.kind === "top") { pen.fillStyle = wood.top; pen.fillRect(x, y, T + 0.7, T * 0.3); for (let k = 0; k < 3; k++) disc(pen, x + (k + 0.5) * T / 3, y + T * 0.29, T * 0.165); pen.fillStyle = "#ffffff33"; pen.fillRect(x, y, T + 0.7, T * 0.07); } }
        else if (b.kind === "plank") { pen.fillStyle = "#a8744a"; plate(pen, x, y, T + 0.7, T * 0.36, T * 0.07); pen.fill(); pen.fillStyle = "#0002"; pen.fillRect(x, y + T * 0.28, T, T * 0.08); pen.fillRect(x + T * 0.95, y, T * 0.05, T * 0.36); }
        else { pen.fillStyle = b.kind === "gold" ? "#eab021" : b.kind === "used" ? "#8d7a66" : "#b57f4f"; plate(pen, x + T * 0.03, y + T * 0.03, T * 0.94, T * 0.94, T * 0.12); pen.fill(); pen.strokeStyle = "#0003"; pen.lineWidth = T * 0.07; pen.stroke(); if (b.kind === "crate") { pen.beginPath(); pen.moveTo(x + T * 0.2, y + T * 0.2); pen.lineTo(x + T * 0.8, y + T * 0.8); pen.moveTo(x + T * 0.8, y + T * 0.2); pen.lineTo(x + T * 0.2, y + T * 0.8); pen.stroke(); } if (b.kind === "gold") nutAt(pen, x + T * 0.5, y + T * 0.52, T * 0.27, "#7a4a22"); }
      }
      for (const s of springs) { s.t *= Math.exp(-dt * 6); const x = sx(s.x + 0.5), y = sy(s.y), high = T * (0.62 + Math.sin(s.t * 9) * s.t * 0.3); pen.fillStyle = "#f3ead9"; plate(pen, x - T * 0.17, y - high, T * 0.34, high, T * 0.08); pen.fill(); pen.fillStyle = "#d8412f"; pen.beginPath(); pen.ellipse(x, y - high, T * 0.62, T * 0.42, 0, PI, 0); pen.fill(); pen.fillStyle = "#fff"; for (const [a, b, r] of [[-0.28, 0.14, 0.09], [0.05, 0.27, 0.1], [0.34, 0.12, 0.08]]) disc(pen, x + a * T, y - high - b * T, r * T); }
      for (const a of acorns) if (a.x > eye - 1 && a.x < eye + view + 1) nutAt(pen, sx(a.x), sy(a.y + Math.sin(clock * 4 + a.t) * 0.07), T * 0.24, "#c98a3c");
      for (const e of foes) { if (e.x < eye - 1 || e.x > eye + view + 1) continue; const x = sx(e.x), y = sy(e.y), flat = e.dead ? 0.35 : 1; pen.globalAlpha = 1 - (e.dead || 0); pen.save(); pen.translate(x, y); pen.scale(Math.sign(e.v), flat); pen.strokeStyle = "#231d33"; pen.lineWidth = T * 0.07; pen.lineCap = "round"; for (let k = -1; k < 2; k++) { pen.beginPath(); pen.moveTo(k * T * 0.2, -T * 0.2); pen.lineTo(k * T * 0.24 + Math.sin(clock * 16 + k * 2) * T * 0.08, 0); pen.stroke(); } pen.fillStyle = "#2c2540"; disc(pen, T * 0.33, -T * 0.32, T * 0.21); pen.fillStyle = "#5a4bb0"; pen.beginPath(); pen.ellipse(0, -T * 0.18, T * 0.44, T * 0.46, 0, PI, 0); pen.fill(); pen.fillStyle = "#ffffff40"; oval(pen, -T * 0.05, -T * 0.48, T * 0.16, T * 0.07, -0.2); pen.fill(); pen.fillStyle = "#fff"; disc(pen, T * 0.4, -T * 0.37, T * 0.075); pen.fillStyle = "#111"; disc(pen, T * 0.425, -T * 0.36, T * 0.035); pen.restore(); pen.globalAlpha = 1; }
      if (!(me.hurt > 0 && !lost && Math.floor(clock * 14) % 2) && !(done && me.x > me.end + 1.5)) hero(pen, sx(me.x), sy(me.y));
      bits.draw(pen, dt); notes = notes.filter((n) => (n.t += dt) < 1); pen.textAlign = "center"; pen.textBaseline = "middle"; for (const n of notes) { pen.globalAlpha = 1 - n.t; pen.fillStyle = "#fff"; pen.font = `700 ${T * 0.42}px "Segoe UI", sans-serif`; pen.fillText(n.text, sx(n.x), sy(n.y + n.t)); } pen.globalAlpha = 1;
      pen.fillStyle = "#0004"; plate(pen, -w / 2 + T * 0.3, -tall / 2 + T * 0.3, T * 6.4, T * 0.9, T * 0.45); pen.fill(); for (let k = 0; k < Math.max(3, hearts); k++) { pen.globalAlpha = k < hearts ? 1 : 0.25; pen.fillStyle = "#e8584a"; const x = -w / 2 + T * (0.85 + k * 0.55), y = -tall / 2 + T * 0.72; pen.beginPath(); pen.moveTo(x, y + T * 0.2); pen.bezierCurveTo(x - T * 0.4, y - T * 0.08, x - T * 0.17, y - T * 0.32, x, y - T * 0.1); pen.bezierCurveTo(x + T * 0.17, y - T * 0.32, x + T * 0.4, y - T * 0.08, x, y + T * 0.2); pen.fill(); } pen.globalAlpha = 1; nutAt(pen, -w / 2 + T * 4, -tall / 2 + T * 0.75, T * 0.22, "#c98a3c"); pen.textAlign = "left"; pen.fillStyle = "#fff"; pen.font = `700 ${T * 0.46}px "Segoe UI", sans-serif`; pen.fillText(String(got), -w / 2 + T * 4.4, -tall / 2 + T * 0.78); pen.textAlign = "right"; pen.font = `600 ${T * 0.38}px "Segoe UI", sans-serif`; pen.fillText(`${mine ? `Wood ${level + 1}` : "Click to play"} · best ${best}`, w / 2 - T * 0.4, -tall / 2 + T * 0.75);
      if (lost > 0.8 && mine) { pen.fillStyle = "#0b0c14bb"; plate(pen, -T * 4.4, -T * 1.4, T * 8.8, T * 2.8, T * 0.4); pen.fill(); pen.textAlign = "center"; pen.fillStyle = "#f3c969"; pen.font = `700 ${T * 0.75}px "Segoe UI", sans-serif`; pen.fillText(`${got} acorns`, 0, -T * 0.35); pen.fillStyle = "#e3e8f0"; pen.font = `600 ${T * 0.4}px "Segoe UI", sans-serif`; pen.fillText("Click to run again", 0, T * 0.6); } pen.restore();
    },
    poke() { if (!mine || (lost > 0.8 && mine)) { mine = true; hearts = 3; got = 0; level = 0; build(); } },
    /** In the Toys section: A and D run, W or the space bar jumps. */
    key(name, down, again) { if (name === "s") return false; const what = name === "a" || name === "d" ? name : "jump"; typed[what] = down; if (down && what === "jump" && !again) this.second(); else if (down && !mine) this.poke(); return true; },
    /** The right button jumps, higher when it is held. */
    second() { if (!mine || lost > 0.8) return this.poke(); jumpAsked = clock; },
  };
  /** Round shapes as one, so that a see-through colour has no seams. */
  function heap(pen, x, y, list) { pen.beginPath(); for (const [a, b, r] of list) { pen.moveTo(x + (a + r) * T, y + b * T); pen.arc(x + a * T, y + b * T, r * T, 0, 7); } pen.fill(); }
  function nutAt(pen, x, y, r, colour) { pen.fillStyle = colour; pen.beginPath(); pen.ellipse(x, y + r * 0.1, r * 0.78, r, 0, 0, PI); pen.quadraticCurveTo(x - r * 0.4, y - r * 0.4, x, y - r * 0.4); pen.quadraticCurveTo(x + r * 0.4, y - r * 0.4, x + r * 0.78, y + r * 0.1); pen.fill(); pen.fillStyle = "#6e4426"; pen.beginPath(); pen.ellipse(x, y - r * 0.12, r * 0.95, r * 0.62, 0, PI, 0); pen.fill(); pen.fillRect(x - r * 0.1, y - r * 1.05, r * 0.2, r * 0.4); pen.fillStyle = "#fff6"; oval(pen, x - r * 0.3, y + r * 0.3, r * 0.13, r * 0.26, 0.2); pen.fill(); }
  function hero(pen, x, y) {
    const air = !me.on, run = air ? 0 : Math.sin(me.step * 5.2) * Math.min(1, Math.abs(me.vx) / 4), up = air ? 0 : Math.abs(Math.cos(me.step * 5.2)) * Math.min(1, Math.abs(me.vx) / 4) * 0.06, fur = "#c4703a", pale = "#f6e3c6", tail = clamp(-me.vy * 0.025, -0.4, 0.4); pen.save(); pen.translate(x, y - up * T); pen.scale(me.face * T, T); if (lost) pen.rotate(lost * 5); pen.lineCap = pen.lineJoin = "round";
    pen.strokeStyle = "#a95a2c"; pen.lineWidth = 0.3; pen.beginPath(); pen.moveTo(-0.16, -0.24); pen.bezierCurveTo(-0.75, -0.12, -0.92, -0.72 + tail, -0.62, -0.98 + tail); for (let k = 0; k <= 12; k++) { const a = -1.2 + k / 12 * 4.2, r = 0.17 - k * 0.008; pen.lineTo(-0.68 + Math.cos(a) * r, -0.86 + tail + Math.sin(a) * r); } pen.stroke();
    pen.strokeStyle = "#8f4a24"; pen.lineWidth = 0.13; for (const s of [1, -1]) { pen.beginPath(); pen.moveTo(s * 0.06, -0.2); pen.lineTo(s * 0.06 + (air ? s * 0.16 : run * s * 0.24), air ? -0.08 : -0.05 - Math.max(0, run * s) * 0.09); pen.stroke(); }
    pen.fillStyle = fur; oval(pen, 0, -0.42, 0.25, 0.31, 0.12); pen.fill(); pen.fillStyle = pale; oval(pen, 0.1, -0.38, 0.14, 0.22, 0.1); pen.fill(); pen.fillStyle = "#4668d6"; pen.beginPath(); pen.moveTo(-0.2, -0.66); pen.lineTo(0.24, -0.62); pen.lineTo(0.2, -0.53); pen.lineTo(-0.2, -0.57); pen.fill(); pen.beginPath(); pen.moveTo(-0.17, -0.62); pen.lineTo(-0.42, -0.6 + tail * 0.5 + Math.sin(clock * 18) * 0.03); pen.lineTo(-0.38, -0.48 + tail * 0.5); pen.fill();
    pen.strokeStyle = fur; pen.lineWidth = 0.1; pen.beginPath(); pen.moveTo(0.08, -0.5); pen.lineTo(0.28 - run * 0.12, air ? -0.68 : -0.36); pen.stroke();
    pen.fillStyle = "#a95a2c"; for (const a of [-0.1, 0.1]) { pen.beginPath(); pen.moveTo(a - 0.07, -0.98); pen.lineTo(a - 0.08, -1.22); pen.lineTo(a + 0.08, -1.02); pen.fill(); } pen.fillStyle = fur; oval(pen, 0.06, -0.84, 0.27, 0.23); pen.fill(); pen.fillStyle = pale; oval(pen, 0.2, -0.77, 0.15, 0.12); pen.fill(); pen.fillStyle = "#fff"; oval(pen, 0.13, -0.89, 0.07, 0.085); pen.fill(); pen.fillStyle = "#1d1410"; oval(pen, 0.15, -0.88, 0.035, 0.05); pen.fill(); disc(pen, 0.33, -0.82, 0.04); pen.restore();
  }
}

export const SQUIRRELS = {
  boat: { name: "Steamboat", hint: "An old film. Click beside the wheel to spin it, hold to keep it going, and pull the cord for the whistle.", make: boatToy },
  run: { name: "Acorn run", hint: "Hold the left button to run, right click to jump: hold it for a higher jump.", make: runToy },
};
