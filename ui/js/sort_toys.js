// Toys that put things in order, each with the real sorting method that it names. How a toy works is told at the top of toys.js.
import { any, between, COLOURS, sparks } from "./toybox.js";
import { sfx } from "./sound.js";

/** Every method is a generator: it changes the list a and says after each step which places it touched. */
function ways(a) {
  const n = a.length, swap = (i, k) => { [a[i], a[k]] = [a[k], a[i]]; };
  return {
    "Quicksort": function* () { const todo = [[0, n - 1]]; while (todo.length) { const [l, h] = todo.pop(); if (l >= h) continue; swap((l + h) >> 1, h); yield [(l + h) >> 1, h]; let k = l; for (let i = l; i < h; i++) { yield [i, h]; if (a[i] < a[h]) { if (i !== k) { swap(i, k); yield [k, i]; } k++; } } swap(k, h); yield [k, h]; todo.push([k + 1, h], [l, k - 1]); } },
    "Heapsort": function* () { const down = function* (i, end) { for (;;) { let k = 2 * i + 1; if (k >= end) return; if (k + 1 < end && a[k + 1] > a[k]) k++; if (a[i] >= a[k]) return; swap(i, k); yield [i, k]; i = k; } }; for (let i = n >> 1; i >= 0; i--) yield* down(i, n); for (let e = n - 1; e > 0; e--) { swap(0, e); yield [0, e]; yield* down(0, e); } },
    "Shellsort": function* () { for (let g = n >> 1; g > 0; g >>= 1) for (let i = g; i < n; i++) for (let k = i; k >= g; k -= g) { yield [k, k - g]; if (a[k - g] <= a[k]) break; swap(k, k - g); } },
    "Cocktail sort": function* () { let l = 0, h = n - 1; while (l < h) { let e = l; for (let i = l; i < h; i++) { if (a[i] > a[i + 1]) { swap(i, i + 1); e = i; } yield [i, i + 1]; } h = e; e = h; for (let i = h; i > l; i--) { if (a[i] < a[i - 1]) { swap(i, i - 1); e = i; } yield [i, i - 1]; } if (e === h) break; l = e; } },
    "Insertion sort": function* () { for (let i = 1; i < n; i++) for (let k = i; k > 0; k--) { yield [k, k - 1]; if (a[k - 1] <= a[k]) break; swap(k, k - 1); } },
    "Selection sort": function* () { for (let i = 0; i < n - 1; i++) { let low = i; for (let k = i + 1; k < n; k++) { yield [k, low]; if (a[k] < a[low]) low = k; } if (low !== i) swap(i, low); yield [i, low]; } },
    "Comb sort": function* () { let gap = n, again = true; while (gap > 1 || again) { gap = Math.max(1, Math.floor(gap / 1.3)); again = false; for (let i = 0; i + gap < n; i++) { if (a[i] > a[i + gap]) { swap(i, i + gap); again = true; } yield [i, i + gap]; } } },
    "Merge sort": function* () { for (let s = 1; s < n; s *= 2) for (let l = 0; l < n; l += 2 * s) { const m = Math.min(l + s, n), h = Math.min(l + 2 * s, n), x = a.slice(l, m), y = a.slice(m, h); let i = 0, k = 0; for (let o = l; o < h; o++) { a[o] = k >= y.length || i < x.length && x[i] <= y[k] ? x[i++] : y[k++]; yield [o]; } } },
    "Radix sort": function* () { for (let b = 0; 1 << b < n; b++) { const lists = [[], []]; for (let i = 0; i < n; i++) { lists[a[i] >> b & 1].push(a[i]); yield [i]; } const all = lists.flat(); for (let i = 0; i < n; i++) { a[i] = all[i]; yield [i]; } } },
  };
}
const ALL = Object.keys(ways([])), SWAPS = ALL.slice(0, 7), BRISK = ["Quicksort", "Heapsort", "Shellsort", "Comb sort", "Merge sort", "Radix sort", "Cocktail sort"];      // in SWAPS nothing is ever there twice, not even for a moment
const sorted = (a) => a.every((v, i) => v === i);

/** Mixes 0 to n-1, sorts them in about so many seconds, runs along them once, and starts again. hot tells how recently a place was touched. */
function sorter(n, seconds, names) {
  const it = {
    a: Array.from({ length: n }, (_, i) => i), hot: new Float32Array(n), state: "mix", name: "", clock: 0, round: 0, job: null, rate: 1, due: 0,
    begin() { it.name = any(names.filter((x) => x !== it.name)); const probe = ways([...it.a])[it.name](); let steps = 0; while (!probe.next().done) steps++; it.rate = Math.max(6, steps / seconds); it.job = ways(it.a)[it.name](); it.state = "sort"; it.due = 0; },
    swap(i, k) { [it.a[i], it.a[k]] = [it.a[k], it.a[i]]; it.hot[i] = it.hot[k] = 1; },
    step(dt) {
      it.clock += dt; const cool = Math.exp(-dt * 11); for (let i = 0; i < n; i++) it.hot[i] *= cool;
      if (it.state === "mix") { for (let k = 0; k < Math.ceil(n * dt * 1.6); k++) it.swap(Math.floor(Math.random() * n), Math.floor(Math.random() * n)); sfx.tick(Math.floor(between(0, 10)), 0.06); if (it.clock > 1.2) it.begin(); }
      else if (it.state === "sort") { it.due += dt * it.rate; let touched = null; while (it.due >= 1) { it.due--; const s = it.job.next(); if (s.done) { it.clock = 0; if (sorted(it.a)) it.state = "sweep"; else it.begin(); break; } touched = s.value; for (const i of touched) it.hot[i] = 1; } if (touched) sfx.tick(Math.floor(it.a[touched[0]] / n * 15) - 5, 0.12); }
      else { const upto = Math.floor(it.clock / 0.9 * n), from = Math.floor((it.clock - dt) / 0.9 * n); for (let i = Math.max(0, from); i < Math.min(n, upto); i++) { it.hot[i] = 1.6; if (i % Math.ceil(n / 14) === 0) sfx.chime(Math.floor(i / n * 14), 0.24); } if (it.clock > 2.8) { it.state = "mix"; it.clock = 0; it.round++; } }
    },
    mess(at, wide) { for (let k = 0; k < wide * 3; k++) it.swap(((Math.floor(at + between(-wide, wide)) % n) + n) % n, Math.floor(Math.random() * n)); it.state = "mix"; it.clock = 0.5; sfx.smash(0.3); },
    get label() { return it.state === "mix" ? "Shuffling" : it.name; },
  };
  return it;
}
const write = (pen, text, x, y, size, align = "left", alpha = 0.75, colour = "#8a8780") => { pen.globalAlpha = alpha; pen.fillStyle = colour; pen.font = `600 ${size}px "Segoe UI", sans-serif`; pen.textAlign = align; pen.textBaseline = "middle"; pen.fillText(text, x, y); pen.globalAlpha = 1; }, letters = (tall) => Math.max(12, tall * 0.045);

/** Bars. */
function barToy(w, tall) {
  const n = Math.round(Math.max(40, Math.min(110, w / 9))), wide = w * 0.96 / n, it = sorter(n, 9, BRISK);
  return {
    frame(pen, dt) {
      it.step(dt); const low = tall * 0.47, high = tall * 0.84; for (let i = 0; i < n; i++) { const v = (it.a[i] + 1) / n, lift = Math.min(1, it.hot[i]), h = v * high + lift * tall * 0.012, x = (i - n / 2) * wide; pen.fillStyle = lift > 0.45 ? "#fff" : `hsl(${v * 300} 62% ${60 + lift * 50}%)`; pen.fillRect(x + wide * 0.08, low - h, wide * 0.84, h); }
      write(pen, it.label, -w * 0.48, -tall * 0.44, letters(tall));
    },
    poke(x) { it.mess(x / wide + n / 2, Math.ceil(n * 0.12)); },
  };
}

/** Six methods get the same mess and the same number of steps a second. */
function raceToy(w, tall) {
  const cols = w / tall > 1.2 ? 3 : 2, rows = 6 / cols, n = 36, bw = w * 0.96 / cols, bh = tall * 0.95 / rows, bits = sparks(); let lanes, clock = 0, place = 0, over = 0, due = 0;
  const start = () => { const mix = Array.from({ length: n }, (_, i) => i).sort(() => Math.random() - 0.5); lanes = [...ALL].sort(() => Math.random() - 0.5).slice(0, 6).map((name) => { const a = [...mix]; return { name, a, job: ways(a)[name](), hot: new Float32Array(n), steps: 0, place: 0, glow: 0 }; }); clock = place = over = due = 0; }; start();
  return {
    frame(pen, dt) {
      clock += dt; const cool = Math.exp(-dt * 12); for (const l of lanes) { l.glow *= Math.exp(-dt * 2); for (let i = 0; i < n; i++) l.hot[i] *= cool; }
      if (clock > 1) due += dt * 62; while (due >= 1) { due--; lanes.forEach((l, k) => { if (l.place) return; const s = l.job.next(); if (s.done) { l.place = ++place; l.glow = 1; l.hot.fill(1.4); bits.add((k % cols - (cols - 1) / 2) * bw, (Math.floor(k / cols) - (rows - 1) / 2) * bh, l.place === 1 ? "#ffd166" : any(COLOURS), l.place === 1 ? 40 : 12, tall * 0.6); for (let c = 0; c < 4; c++) sfx.chime(14 - l.place * 2 - c, 0.2, c * 0.06); } else { l.steps++; for (const i of s.value) l.hot[i] = 1; if (k === Math.floor(clock * 7) % 6) sfx.tick(Math.floor(l.a[s.value[0]] / n * 14) - 4, 0.07); } }); }
      if (place === 6 && (over += dt) > 3) start();
      lanes.forEach((l, k) => { const x0 = (k % cols - cols / 2) * bw + bw * 0.04, low = (Math.floor(k / cols) - rows / 2 + 1) * bh - bh * 0.05, inside = bw * 0.92, thick = inside / n, high = bh * 0.7; if (l.glow > 0.02) { pen.globalAlpha = l.glow * 0.2; pen.fillStyle = "#ffd166"; pen.fillRect(x0 - bw * 0.02, low - bh * 0.92, inside + bw * 0.04, bh * 0.94); } pen.globalAlpha = 1; for (let i = 0; i < n; i++) { const v = (l.a[i] + 1) / n, hot = l.hot[i]; pen.fillStyle = hot > 0.45 ? "#fff" : `hsl(${v * 300} 62% 60%)`; pen.fillRect(x0 + i * thick, low - v * high, thick * 0.84, v * high); } const size = Math.min(bh * 0.085, bw * 0.062); write(pen, l.name, x0, low - bh * 0.84, size); write(pen, l.place ? `${["1st", "2nd", "3rd", "4th", "5th", "6th"][l.place - 1]} · ${l.steps} steps` : `${l.steps}`, x0 + inside, low - bh * 0.84, size, "right", 0.85, l.place === 1 ? "#ffd166" : "#8a8780"); }); bits.draw(pen, dt);
    },
    poke() { start(); sfx.whoosh(0.4); },
  };
}

/** A pie. In order it is a colour wheel, or a snail shell. */
function pieToy(w, tall) {
  const n = 120, R = Math.min(tall * 0.43, w * 0.43), it = sorter(n, 10, BRISK), bits = sparks(); let turn = 0, was = "";
  return {
    frame(pen, dt) {
      it.step(dt); turn += dt * (it.state === "sweep" ? 0.9 : 0.06); if (it.state === "sweep" && was !== "sweep") for (let k = 0; k < 24; k++) { const a = k / 24 * 6.2832; bits.add(Math.cos(a) * R, Math.sin(a) * R, `hsl(${k * 15} 75% 62%)`, 4, tall * 0.4); } was = it.state;
      const shell = it.round % 2, step = 6.2832 / n, hole = R * 0.2; for (let i = 0; i < n; i++) { const v = it.a[i] / n, hot = Math.min(1, it.hot[i]), out = R * (shell ? 0.34 + 0.66 * v : 0.93) + hot * R * 0.07, a = turn - 1.5708 + i * step, b = a + step * 1.04; pen.fillStyle = hot > 0.55 ? "#fff" : `hsl(${v * 360} 68% ${58 + hot * 45}%)`; pen.beginPath(); pen.moveTo(Math.cos(a) * hole, Math.sin(a) * hole); pen.lineTo(Math.cos(a) * out, Math.sin(a) * out); pen.lineTo(Math.cos(b) * out, Math.sin(b) * out); pen.lineTo(Math.cos(b) * hole, Math.sin(b) * hole); pen.fill(); }
      bits.draw(pen, dt); write(pen, it.label, w > tall * 1.3 ? -w * 0.48 : 0, -tall * 0.455, letters(tall), w > tall * 1.3 ? "left" : "center");
    },
    poke(x, y) { it.mess((Math.atan2(y, x) - turn + 1.5708 + 12.5664) / 6.2832 * n, Math.ceil(n * 0.1)); },
  };
}

/** A picture cut into strips. Sorting puts it together again. */
function pictureToy(w, tall) {
  const high = tall * 0.86, wide = Math.min(w * 0.96, high * 2.1), n = Math.round(Math.max(48, Math.min(120, wide / 7))), it = sorter(n, 11, ALL.filter((x) => x !== "Selection sort" && x !== "Insertion sort")), sheet = document.createElement("canvas"), q = sheet.getContext("2d"); sheet.width = Math.round(wide); sheet.height = Math.round(high); let drawn = -1;
  const fade = (...colours) => { const g = q.createLinearGradient(0, 0, 0, high); colours.forEach((c, i) => g.addColorStop(i / (colours.length - 1), c)); return g; }, blob = (x, y, r) => { q.beginPath(); q.arc(x, y, r, 0, 6.2832); q.fill(); }, hills = (y, rough, colour, seed) => { q.fillStyle = colour; q.beginPath(); q.moveTo(0, high); for (let x = 0; x <= wide; x += 4) q.lineTo(x, high * (y - rough * (Math.sin(x / high * 2.3 + seed) + 0.5 * Math.sin(x / high * 5.1 + seed * 2) + 0.22 * Math.sin(x / high * 13 + seed * 3)))); q.lineTo(wide, high); q.fill(); };
  const SCENES = [
    () => { q.fillStyle = fade("#2b2350", "#8c3f6d", "#ea7a55", "#ffc46b", "#ffc46b"); q.fillRect(0, 0, wide, high); q.fillStyle = "#fff1c9"; blob(wide * 0.62, high * 0.56, high * 0.13); q.fillStyle = "#3a2a55"; q.fillRect(0, high * 0.64, wide, high * 0.36); q.fillStyle = "#ffc46b"; for (let i = 0; i < 26; i++) { const y = high * (0.65 + i * 0.013), long = high * (0.24 - i * 0.004) * between(0.5, 1); q.globalAlpha = 0.75 - i * 0.02; q.fillRect(wide * 0.62 - long / 2 + between(-0.03, 0.03) * high, y, long, high * 0.006); } q.globalAlpha = 1; hills(0.7, 0.05, "#1c1631", 1.5); q.fillStyle = "#1c1631"; q.fillRect(wide * 0.2, high * 0.38, high * 0.035, high * 0.35); q.fillStyle = "#ffd166"; q.fillRect(wide * 0.2 - high * 0.005, high * 0.34, high * 0.045, high * 0.05); },
    () => { q.fillStyle = fade("#0b1030", "#1d2c5e", "#3d5a94"); q.fillRect(0, 0, wide, high); q.fillStyle = "#fff"; for (let i = 0; i < 150; i++) { q.globalAlpha = between(0.2, 1); blob(between(0, wide), between(0, high * 0.6), between(0.5, 1.6)); } q.globalAlpha = 1; q.fillStyle = "#f4efdc"; blob(wide * 0.25, high * 0.25, high * 0.1); q.fillStyle = "#152352"; blob(wide * 0.25 + high * 0.045, high * 0.23, high * 0.088); hills(0.6, 0.11, "#6f86b8", 4); hills(0.7, 0.09, "#3f5689", 2); hills(0.82, 0.07, "#22335e", 7); q.fillStyle = "#101a38"; for (let i = 0; i < 40; i++) { const x = between(0, wide), y = high * between(0.88, 1.02), s = high * between(0.06, 0.13); q.beginPath(); q.moveTo(x, y - s); q.lineTo(x + s * 0.3, y + s * 0.3); q.lineTo(x - s * 0.3, y + s * 0.3); q.fill(); } },
    () => { q.fillStyle = fade("#4aa3dd", "#a9d8ee", "#fdf0d0"); q.fillRect(0, 0, wide, high); q.fillStyle = "#fff"; for (let i = 0; i < 6; i++) { const x = between(0, wide), y = high * between(0.1, 0.5); q.globalAlpha = 0.8; for (let k = 0; k < 5; k++) blob(x + k * high * 0.05, y + Math.sin(k * 2) * high * 0.015, high * between(0.03, 0.06)); } q.globalAlpha = 1; hills(0.86, 0.05, "#7fb069", 3); hills(0.93, 0.03, "#5b8f4e", 6); [[0.2, 0.36, 0.15], [0.52, 0.24, 0.11], [0.8, 0.44, 0.17]].forEach(([x, y, r], b) => { x *= wide; y *= high; r *= high; for (let k = 0; k < 5; k++) { q.fillStyle = COLOURS[(k % 2 ? b * 2 + 1 : b * 2) % 7]; q.beginPath(); q.ellipse(x, y, r * (1 - k * 0.22), r * 1.08, 0, 0, 6.2832); q.fill(); } q.strokeStyle = "#6b4a2e"; q.lineWidth = 1.5; for (const s of [-1, 1]) { q.beginPath(); q.moveTo(x + s * r * 0.45, y + r * 0.95); q.lineTo(x + s * r * 0.14, y + r * 1.4); q.stroke(); } q.fillStyle = "#8a5a34"; q.fillRect(x - r * 0.16, y + r * 1.38, r * 0.32, r * 0.24); }); },
  ];
  return {
    frame(pen, dt) {
      if (drawn !== it.round) { SCENES[it.round % SCENES.length](); drawn = it.round; } it.step(dt); const s = wide / n, top = -high / 2 + tall * 0.035; for (let i = 0; i < n; i++) { const hot = Math.min(1, it.hot[i]); pen.drawImage(sheet, it.a[i] * sheet.width / n, 0, sheet.width / n, sheet.height, -wide / 2 + i * s, top - hot * tall * 0.012, s + 0.6, high); if (hot > 0.1) { pen.globalAlpha = hot * 0.5; pen.fillStyle = "#fff"; pen.fillRect(-wide / 2 + i * s, top - hot * tall * 0.012, s, high); pen.globalAlpha = 1; } }
      write(pen, it.label, -wide / 2, -tall * 0.46, letters(tall));
    },
    poke(x) { it.mess((x + wide / 2) / wide * n, Math.ceil(n * 0.12)); },
  };
}

const WORDS = [
  "ant bear cat deer eagle fox goat horse ibis jaguar koala lion moose newt otter panda quail rabbit seal tiger urchin viper whale yak zebra crab dolphin frog gecko heron lemur mouse owl pig raven swan",
  "apple banana cherry date elderberry fig grape honeydew kiwi lemon mango nectarine olive papaya quince raspberry strawberry tomato walnut apricot blueberry coconut guava lime melon orange peach pear plum pumpkin",
  "Austria Brazil Canada Denmark Egypt France Greece Hungary India Japan Kenya Laos Mexico Norway Oman Peru Qatar Rwanda Spain Turkey Uganda Vietnam Yemen Zambia Australia Belgium Chile Finland Iceland Nepal Poland Sweden Tonga",
  "amber beige coral denim ebony flax gold hazel indigo jade khaki lilac mint navy olive pink ruby silver teal umber violet white yellow azure black cyan emerald green ivory lime maroon orange plum red sand",
].map((x) => x.split(" "));
/** Words or numbers on tiles that slide to their place. */
function wordToy(w, tall) {
  const cols = Math.max(4, Math.min(7, Math.round(w / tall * 3.2))), rows = Math.max(4, Math.min(6, Math.round(cols * tall / w * 2.2))), n = cols * rows, bw = w * 0.96 / cols, bh = tall * 0.86 / rows, it = sorter(n, 15, SWAPS.filter((x) => x !== "Cocktail sort")), bits = sparks(), slot = (i) => [(i % cols - (cols - 1) / 2) * bw, (Math.floor(i / cols) - (rows - 1) / 2) * bh + tall * 0.045]; let texts = [], drawn = -1, tiles = Array.from({ length: n }, (_, v) => { const [x, y] = slot(v); return { x, y, hot: 0 }; }), was = "";
  const deal = () => { drawn = it.round; if (it.round % 2) { const all = new Set(); while (all.size < n) all.add(Math.floor(Math.random() ** 2 * 999) + 1); texts = [...all].sort((a, b) => a - b).map(String); } else texts = [...any(WORDS.filter((x) => x.length >= Math.min(n, 30)))].sort(() => Math.random() - 0.5).slice(0, n).sort((a, b) => a.localeCompare(b)); while (texts.length < n) texts.push("~"); };
  return {
    frame(pen, dt) {
      if (drawn !== it.round) deal(); it.step(dt); const ease = 1 - Math.exp(-dt * 13); it.a.forEach((v, i) => { const t = tiles[v], [x, y] = slot(i); t.x += (x - t.x) * ease; t.y += (y - t.y) * ease; t.hot = Math.max(it.hot[i], t.hot * Math.exp(-dt * 8)); t.far = Math.abs(x - t.x) + Math.abs(y - t.y); }); if (it.state === "sweep" && was !== "sweep") for (let k = 0; k < 5; k++) bits.add(between(-0.4, 0.4) * w, between(-0.3, 0.3) * tall, any(COLOURS), 14, tall * 0.6); was = it.state;
      const size = Math.min(bh * 0.42, bw * 0.17), order = tiles.map((_, v) => v).sort((a, b) => tiles[a].far - tiles[b].far); for (const v of order) { const t = tiles[v], hot = Math.min(1, t.hot), grow = 1 + Math.min(0.12, t.far / bw * 0.1); pen.fillStyle = `hsl(${v / n * 300} ${46 + hot * 20}% ${42 + hot * 22}%)`; pen.beginPath(); pen.roundRect(t.x - bw * 0.46 * grow, t.y - bh * 0.42 * grow, bw * 0.92 * grow, bh * 0.84 * grow, bh * 0.16); pen.fill(); write(pen, texts[v], t.x, t.y + size * 0.04, size * grow, "center", 1, "#fff"); }
      bits.draw(pen, dt); write(pen, it.label, -w * 0.48, -tall * 0.455, letters(tall)); write(pen, it.round % 2 ? "Numbers, small to big" : "Words, A to Z", w * 0.48, -tall * 0.455, letters(tall) * 0.85, "right", 0.55);
    },
    poke(x, y) { it.mess(Math.max(0, Math.min(rows - 1, Math.round((y - tall * 0.045) / bh + (rows - 1) / 2))) * cols + Math.max(0, Math.min(cols - 1, Math.round(x / bw + (cols - 1) / 2))), 3); },
  };
}

export const SORTS = {
  sort: { name: "Sorting", hint: "Watch it get tidy. Click to make a mess again.", make: barToy },
  race: { name: "Sorting race", hint: "Six methods, the same mess, the same number of steps a second. Click for another race.", make: raceToy },
  pie: { name: "Sorting pie", hint: "It becomes a colour wheel, then a snail shell. Click to mess it up.", make: pieToy },
  puzzle: { name: "Sorting picture", hint: "The strips of a picture find their place. Click to mess it up.", make: pictureToy },
  words: { name: "Sorting words", hint: "Words and numbers slide into order. Click to mess up a few.", make: wordToy },
};
