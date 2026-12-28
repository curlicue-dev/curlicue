// All sounds of the toys, made on the spot: no sound files. Nothing sounds until sound(true). Every sound has a shortest gap, so that a hundred hits at once stay pleasant.
// They are built the way real things ring. A struck thing has a few tones of its own that do not fit a scale and die out one after the other, a string is a wave that runs to and fro,
// a drop is a bubble that shrinks. Each is made in a few versions, so that no two hits are the same, and all of it stands in one small room.
let ctx = null, out = null, room = null, noise = null, on = false, holds = {}, made = new Map(); const last = {};
const STEPS = [0, 2, 5, 7, 10];                                  // five notes that fit together in any order, without sounding like a nursery
const pitch = (i) => 220 * 2 ** (Math.floor(i / 5) + STEPS[((Math.round(i) % 5) + 5) % 5] / 12), some = (a, b) => a + Math.random() * (b - a);

/** Turns all sound on or off. May be called at every frame. */
export function sound(wanted) {
  if (wanted === on) return;
  on = wanted;
  if (ctx?.suspend) on ? ctx.resume() : ctx.suspend();
}
function buffer(seconds, fill, sides = 1) {
  const b = ctx.createBuffer(sides, Math.ceil(ctx.sampleRate * seconds), ctx.sampleRate);
  for (let side = 0; side < sides; side++) fill(b.getChannelData(side), ctx.sampleRate, side);
  return b;
}
export function useContext(other) {                              // the tests listen with one that is not connected to the speakers
  ctx = other; holds = {}; made = new Map(); for (const name in last) delete last[name];
  out = ctx.createGain(); out.gain.value = 1.5; const soft = ctx.createDynamicsCompressor(); soft.threshold.value = -14; soft.ratio.value = 5; out.connect(soft); soft.connect(ctx.destination);
  // Noise with more low than high, like wind and water: white noise sounds like a radio
  noise = buffer(3, (data) => { let a = 0, b = 0, c = 0; for (let i = 0; i < data.length; i++) { const w = Math.random() * 2 - 1; a = 0.997 * a + 0.03 * w; b = 0.963 * b + 0.08 * w; c = 0.57 * c + 0.3 * w; data[i] = (a + b + c + w * 0.12) * 0.2; } });
  // The room: a few early reflections and a short tail that loses its high tones first
  room = ctx.createConvolver(); room.buffer = buffer(0.55, (data, rate) => { let low = 0; for (let i = 0; i < data.length; i++) { const t = i / rate, dull = Math.min(0.93, 0.35 + t * 2.2); low = low * dull + (Math.random() * 2 - 1) * (1 - dull); data[i] = low * Math.exp(-t * 11) * 0.5; } for (let k = 0; k < 7; k++) data[Math.floor(rate * some(0.004, 0.045))] += some(-0.5, 0.5); }, 2);
  const wet = ctx.createGain(); wet.gain.value = 0.2; room.connect(wet); wet.connect(out);
}
function ready(name, gap) {
  if (!on) return false;
  if (!ctx) useContext(new AudioContext());
  if (ctx.state === "suspended") ctx.resume?.();
  const now = ctx.currentTime; if (now - (last[name] ?? -9) < gap) return false;
  last[name] = now; return true;
}

/** Something that is struck. modes: [how much higher than the lowest, how loud, seconds until it is quiet]. soft: seconds that the hit lasts, which takes the high tones away. knock: the noise of the hit itself. */
function struck(base, modes, soft, knock) {
  return (data, rate) => {
    for (const [times, loud, long] of modes) {
      const f = base * times * some(0.992, 1.008), a = loud * some(0.7, 1.15) * Math.exp(-((f * soft) ** 2)), fall = Math.exp(-6.9 / (long * some(0.85, 1.15) * rate)), turn = 2 * Math.PI * f / rate; let now = a;
      if (f < rate * 0.45) for (let i = 0; i < data.length && now > 1e-4; i++) { data[i] += now * Math.sin(turn * i); now *= fall; }
    }
    let low = 0; const dull = Math.exp(-1 / (soft * rate * 0.6 + 0.6)), until = Math.min(data.length, rate * (0.003 + soft * 6));
    for (let i = 0; i < until; i++) { low = low * dull + (Math.random() * 2 - 1) * (1 - dull); data[i] += low * knock * 3 * (1 - i / until) ** 2; }
    for (let i = 0; i < 24 && i < data.length; i++) data[i] *= i / 24;
    for (let i = 1; i <= 200 && i < data.length; i++) data[data.length - i] *= i / 200;
  };
}
/** A plucked string: a short noise runs round and round and gets duller each time. */
function string(f) {
  return (data, rate) => {
    const size = rate / f, line = new Float32Array(Math.ceil(size) + 2), where = 0.21 * size; let low = 0;
    for (let i = 0; i < line.length; i++) { low = low * 0.72 + (Math.random() * 2 - 1) * 0.28; line[i] = low; }
    const start = line.slice(); for (let i = Math.ceil(where); i < line.length; i++) line[i] -= start[i - Math.floor(where)] * 0.8;      // plucked near one end, which takes some overtones away
    const lose = Math.min(0.9985, 0.9985 - f / 260000), whole = Math.floor(size - 0.5), part = size - 0.5 - whole, ring = new Float32Array(data.length); let top = 0;
    for (let i = 0; i < data.length; i++) { const at = (k) => (k < 0 ? 0 : ring[k]), a = at(i - whole) * (1 - part) + at(i - whole - 1) * part, b = at(i - whole - 1) * (1 - part) + at(i - whole - 2) * part; ring[i] = (i < size ? line[i] : 0) + lose * 0.5 * (a + b); top = Math.max(top, Math.abs(ring[i])); }
    for (let i = 0; i < data.length; i++) data[i] = ring[i] / (top || 1) * 0.8 * Math.min(1, i / 40, (data.length - i) / 2000);
  };
}
/** A drop: a click on the water, and then the bubble under it, which rings higher as it closes. */
function bubble(f, rise, long) {
  return (data, rate) => { let turn = 0; const delay = Math.floor(rate * 0.006); for (let i = 0; i < data.length; i++) { const t = (i - delay) / rate; if (t < 0) { data[i] = (Math.random() * 2 - 1) * 0.05 * (i / delay); continue; } turn += 2 * Math.PI * f * (1 + rise * t / long) / rate; data[i] = Math.sin(turn) * Math.min(1, t * 900) * Math.exp(-5 * t / long) * 0.8; } };
}
const ONES = {
  wood: [0.22, () => struck(520, [[1, 0.8, 0.13], [2.57, 0.4, 0.07], [4.13, 0.25, 0.045], [6.4, 0.14, 0.025]], 0.00022, 0.35)],
  twig: [0.12, () => struck(1250, [[1, 0.5, 0.055], [2.31, 0.36, 0.035], [3.77, 0.24, 0.02]], 0.00007, 0.4)],
  ivory: [0.09, () => struck(2480, [[1, 0.5, 0.032], [1.63, 0.42, 0.026], [2.71, 0.25, 0.014]], 0.00004, 0.5)],
  tine: [1.1, () => struck(220, [[1, 0.75, 1.15], [2.02, 0.09, 0.5], [5.42, 0.2, 0.16], [8.9, 0.07, 0.06]], 0.00016, 0.16)],
  cork: [0.12, () => struck(some(560, 700), [[1, 0.8, 0.05], [1.9, 0.3, 0.025], [3.4, 0.12, 0.012]], 0.00012, 0.6)],
  rubber: [0.3, () => struck(118, [[1, 1, 0.17], [1.59, 0.5, 0.11], [2.65, 0.3, 0.07], [4.9, 0.12, 0.03]], 0.0011, 0.55)],
  floor: [0.45, () => struck(52, [[1, 1.1, 0.3], [1.7, 0.6, 0.18], [2.9, 0.35, 0.1], [5.3, 0.16, 0.05]], 0.0022, 0.9)],
  shard: [0.4, () => struck(some(1900, 3600), [[1, 0.34, some(0.1, 0.36)], [1.71, 0.26, 0.17], [2.42, 0.2, 0.1]], 0.00002, 0.3)],
  drop: [0.16, () => bubble(some(620, 900), 0.75, 0.13)],
  spark: [0.03, () => struck(some(1200, 3800), [[1, 0.25, 0.006]], 0.00003, 0.9)],
};
/** A steamboat's whistle: three pipes tuned to a chord, blown by the same steam. They come up to pitch as the valve opens and sag as it shuts, and the steam itself can be heard. */
function pipes(data, rate) {
  const long = data.length / rate, ways = [[233.1, 0.9], [293.7, 0.8], [349.2, 0.75], [466.2, 0.3]].map(([f, a]) => [f, a, Math.random() * 6.28, 0.6 + Math.random() * 0.5]), phase = ways.map(() => 0); let low = 0, breath = 0;
  for (let i = 0; i < data.length; i++) {
    const t = i / rate, open = Math.min(1, t / 0.11), shut = Math.min(1, Math.max(0, (long - 0.08 - t) / 0.34)), air = open * open * (3 - 2 * open) * shut ** 1.6, pull = 1 - 0.1 * (1 - open) ** 2 - 0.07 * (1 - shut) ** 2;
    const n = Math.random() * 2 - 1; low += (n - low) * 0.22; breath += (low - breath) * 0.02; let sum = 0;
    ways.forEach(([f, a, begin, slow], k) => { phase[k] += 6.28318 * f * pull * (1 + 0.0022 * Math.sin(t * 30 * slow + begin) + breath * 0.02) / rate; const p = phase[k]; sum += a * (Math.sin(p) + 0.34 * Math.sin(2 * p + begin) + 0.2 * Math.sin(3 * p) + 0.07 * Math.sin(5 * p)); });
    data[i] = air * (sum * 0.24 * (1 + low * 0.35) + (low - breath) * 0.3 * (0.35 + 0.9 * (1 - open)));
  }
}
/** Plays one of a few versions of a thing. rate makes it higher or lower, which also makes it smaller or bigger. */
function hit(name, loud, rate = 1, wait = 0, bright = 1) {
  const key = `${name}${Math.floor(Math.random() * 4)}`; let own = made.get(key);
  if (!own) { const [long, make] = ONES[name]; made.set(key, own = buffer(long, make())); }
  play(own, loud, rate * some(0.985, 1.015), wait, bright);
}
function play(what, loud, rate, wait = 0, bright = 1) {
  const at = ctx.currentTime + wait, s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(), side = ctx.createStereoPanner(); s.buffer = what; s.playbackRate.value = rate;
  f.type = "lowpass"; f.frequency.value = Math.min(19000, (1400 + 21000 * Math.min(1, loud)) * bright); g.gain.value = 1.8 * loud * some(0.88, 1.08); side.pan.value = some(-0.3, 0.3);      // a softer hit is duller too
  s.connect(f); f.connect(g); g.connect(side); side.connect(out); side.connect(room); s.start(at);
}
/** A string tuned to n (60 is middle C), kept for the next time. */
function pluck(n, loud, wait = 0) {
  const key = `string${n}`; let own = made.get(key);
  if (!own) { if (made.size > 90) made.clear(); made.set(key, own = buffer(1.5, string(440 * 2 ** ((n - 69) / 12)))); }
  play(own, loud, 1, wait, 0.55);
}
function tone(from, to, long, loud, type, wait, through) {
  const at = ctx.currentTime + wait, o = ctx.createOscillator(), g = ctx.createGain(), f = ctx.createBiquadFilter(); o.type = type; f.type = "bandpass"; f.frequency.value = through; f.Q.value = 3.5;
  o.frequency.setValueAtTime(from, at); o.frequency.exponentialRampToValueAtTime(to, at + long);
  g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + 0.012); g.gain.exponentialRampToValueAtTime(0.0005, at + long);
  o.connect(f); f.connect(g); g.connect(out); g.connect(room); o.start(at); o.stop(at + long + 0.02);
}
function hiss(from, to, long, loud, kind = "bandpass", q = 1, wait = 0, rise = 0.005) {
  const at = ctx.currentTime + wait, s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(); s.buffer = noise; f.type = kind; f.Q.value = q;
  f.frequency.setValueAtTime(from, at); f.frequency.exponentialRampToValueAtTime(to, at + long);
  g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + rise); g.gain.exponentialRampToValueAtTime(0.0005, at + long);
  s.connect(f); f.connect(g); g.connect(out); g.connect(room); s.start(at, Math.random() * 2); s.stop(at + long + 0.02);
}

/** The ring of a wind-up kitchen timer: a hammer runs against a small steel bell, slows down with its spring, and the bell rings on. */
export function ringOf(data, rate) {
  const one = new Float32Array(Math.ceil(rate * 1.5)), base = 1720;
  struck(base, [[1, 0.42, 1.3], [1.0035, 0.34, 1.15], [2.63, 0.3, 0.62], [2.641, 0.2, 0.55], [4.72, 0.17, 0.3], [7.1, 0.08, 0.14]], 0.00003, 0.05)(one, rate);      // two of each, close together: no bell is quite round, and that makes it shimmer
  let at = 0.01, gap = 0.043;
  for (let n = 0; at < 1.25; n++) {
    const from = Math.floor(at * rate), loud = (n % 2 ? 0.62 : 1) * some(0.8, 1.1) * Math.min(1, 0.55 + n * 0.12);      // the hammer hits harder one way than the other
    for (let i = 0; i < one.length && from + i < data.length; i++) data[from + i] += one[i] * loud;
    at += gap * some(0.93, 1.07); gap *= 1.022;
  }
  for (const [late, part] of [[0.011, 0.28], [0.019, 0.2], [0.031, 0.13]]) { const by = Math.floor(late * rate); for (let i = data.length - 1; i >= by; i--) data[i] += data[i - by] * part; }      // the table and the walls
  let top = 0, low = 0;
  for (let i = 0; i < data.length; i++) { low += (data[i] - low) * 0.62; data[i] = low; top = Math.max(top, Math.abs(low)); }
  for (let i = 0; i < data.length; i++) data[i] *= 0.5 / top * Math.min(1, (data.length - i) / (rate * 0.2));
}
let ringing = null;
/** Rings once. It is not a toy, so it also sounds when those are silent. */
export function bell() {
  try {
    const own = new AudioContext(), s = own.createBufferSource();
    if (!ringing || ringing.sampleRate !== own.sampleRate) { ringing = own.createBuffer(1, Math.ceil(own.sampleRate * 2.6), own.sampleRate); ringOf(ringing.getChannelData(0), own.sampleRate); }
    s.buffer = ringing; s.connect(own.destination); s.onended = () => own.close(); s.start();
  } catch { /* it is still shown */ }
}

export const sfx = {
  pop: (high = 1) => { if (ready("pop", 0.018)) hit("cork", 0.75, some(0.8, 1.25) * high); },
  tick: (i = 0, loud = 0.25) => { if (ready("tick", 0.022)) hit("twig", loud * 1.5, pitch(i) / 262); },
  tock: (i = 0, loud = 0.3) => { if (ready("tock", 0.03)) hit("wood", loud * 1.4, pitch(i) / 262); },
  clack: (loud = 0.5) => { if (ready("clack", 0.03)) hit("ivory", Math.min(0.9, loud * 1.1), some(0.9, 1.12)); },
  chime: (i = 0, loud = 0.3, wait = 0) => { if (ready(`chime${i}${wait}`, 0.06)) hit("tine", loud, pitch(i) / 220, wait); },
  /** An exact note, for real tunes. 60 is middle C. */
  note: (n, loud = 0.3) => { if (ready(`note${n}`, 0.04)) pluck(n, loud * 1.5); },
  bloop: (i = 0, loud = 0.4) => { if (ready("bloop", 0.05)) hit("drop", loud * 0.8, pitch(i) / 330); },
  boing: (i = 0, loud = 0.35) => { if (ready("boing", 0.05)) hit("rubber", loud * 1.7, (pitch(i) / 262) ** 0.6); },
  thud: (loud = 0.6) => { if (ready("thud", 0.06)) hit("floor", loud, some(1.1, 1.4)); },
  boom: (loud = 0.7) => { if (ready("boom", 0.09)) { hit("floor", loud * 1.2, some(0.62, 0.78)); hiss(700, 70, 1.1, loud * 4, "lowpass", 0.6, 0.01); for (let k = 0; k < 6; k++) hit("spark", loud * some(0.1, 0.35), some(0.3, 0.8), some(0.05, 0.6)); } },
  crackle: (loud = 0.12) => { if (ready("crackle", 0.2)) for (let k = 0; k < 16; k++) hit("spark", loud * some(0.3, 1.6), some(0.7, 1.5), 0.35 + Math.random() ** 1.6); },
  smash: (loud = 0.4) => { if (ready("smash", 0.05)) { hiss(4200, 1800, 0.14, loud * 4, "highpass", 0.7); hit("ivory", loud, 0.6); for (let k = 0; k < 9; k++) hit("shard", loud * some(0.12, 0.5), some(0.7, 1.7), 0.32 * Math.random() ** 2); } },
  slash: (loud = 0.5) => { if (ready("slash", 0.07)) { hiss(900, 5200, 0.13, loud * 1.2, "bandpass", 0.9, 0, 0.05); hiss(500, 220, 0.1, loud, "lowpass", 0.7, 0.07); } },
  whoosh: (loud = 0.55) => { if (ready("whoosh", 0.12)) hiss(260, 1300, 0.45, loud * 1.1, "bandpass", 0.7, 0, 0.17); },
  whistle: (loud = 0.07) => { if (ready("whistle", 0.15)) { hiss(900, 2300, 0.8, loud * 34, "bandpass", 14, 0, 0.1); hiss(500, 900, 0.6, loud * 6, "bandpass", 0.8, 0, 0.05); } },
  splash: (loud = 0.5) => { if (ready("splash", 0.08)) { hiss(2600, 420, 0.42, loud * 3, "bandpass", 0.5, 0, 0.015); for (let k = 0; k < 7; k++) hit("drop", loud * some(0.12, 0.4), some(0.6, 2.2), 0.04 + Math.random() * 0.35); } },
  steam: (loud = 0.3) => { if (ready("steam", 1.5)) { if (!made.has("steam")) made.set("steam", buffer(1.75, pipes)); play(made.get("steam"), loud, 1, 0, 0.5); } },
  drip: (loud = 0.2) => { if (ready("drip", 0.09)) hit("drop", loud * 1.4, some(0.9, 1.9)); },
  quack: () => { if (ready("quack", 0.15)) for (const [wait, loud] of [[0, 0.8], [0.18, 0.55]]) for (const [through, part] of [[980, 1], [1750, 0.7], [2700, 0.35]]) tone(some(218, 236), some(150, 165), 0.15, loud * part, "sawtooth", wait, through); },
  party: () => { if (ready("party", 0.8)) { [45, 52, 57, 61, 64, 69].forEach((n, k) => pluck(n, 0.3 - k * 0.015, k * 0.022 + some(0, 0.008))); for (let k = 0; k < 4; k++) hiss(5200, 4600, 0.07, 0.9, "bandpass", 1.2, 0.25 + k * 0.125, 0.012); } },
  /** A sound that lasts as long as this is called at every frame: wind, water, sand. loud from 0 to 1. */
  hold: (name, loud, high, q = 0.8) => {
    if (!on || (!holds[name] && loud < 0.01) || !ready(`hold-${name}`, 0)) return;
    const h = holds[name] ??= (() => { const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(); s.buffer = noise; s.loop = true; f.type = "bandpass"; g.gain.value = 0; s.connect(f); f.connect(g); g.connect(out); g.connect(room); s.start(); return { f, g }; })(), at = ctx.currentTime;
    h.f.Q.value = q; h.f.frequency.setTargetAtTime(high * (1 + 0.18 * Math.sin(at * 1.7) + 0.09 * Math.sin(at * 4.3)), at, 0.08); h.g.gain.cancelScheduledValues(at); h.g.gain.setTargetAtTime(Math.min(2, loud * 2.2) * (0.85 + 0.15 * Math.sin(at * 2.3)), at, 0.06); h.g.gain.setTargetAtTime(0, at + 0.12, 0.08);
  },
};
export const SOUNDS = Object.keys(sfx).filter((name) => name !== "hold");

const read = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
/** A place where toys are shown remembers by itself whether it may make sound. */
export function soundChoice(key, usual) {
  let may = (read(key) ?? (usual ? "1" : "0")) === "1";
  return { get on() { return may; }, flip() { may = !may; try { localStorage.setItem(key, may ? "1" : "0"); } catch { /* then only until the page is closed */ } return may; } };
}
