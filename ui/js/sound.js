// All sounds of the toys, made on the spot: no sound files. Nothing sounds until sound(true). Every sound has a shortest gap, so that a hundred hits at once stay pleasant.
let ctx = null, out = null, noise = null, on = false, holds = {}; const last = {};
const STEPS = [0, 2, 4, 7, 9];                                   // five notes that always sound well together
const pitch = (i) => 262 * 2 ** (Math.floor(i / 5) + STEPS[((Math.round(i) % 5) + 5) % 5] / 12), some = (a, b) => a + Math.random() * (b - a);

/** Turns all sound on or off. May be called at every frame. */
export function sound(wanted) {
  if (wanted === on) return;
  on = wanted;
  if (ctx?.suspend) on ? ctx.resume() : ctx.suspend();
}
export function useContext(other) {                              // the tests listen with one that is not connected to the speakers
  ctx = other; holds = {}; for (const name in last) delete last[name];
  out = ctx.createGain(); out.gain.value = 1.9; const soft = ctx.createDynamicsCompressor(); soft.threshold.value = -16; soft.ratio.value = 8; out.connect(soft); soft.connect(ctx.destination);
  noise = ctx.createBuffer(1, ctx.sampleRate * 1.5, ctx.sampleRate); const data = noise.getChannelData(0); for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
}
function ready(name, gap) {
  if (!on) return false;
  if (!ctx) useContext(new AudioContext());
  if (ctx.state === "suspended") ctx.resume?.();
  const now = ctx.currentTime; if (now - (last[name] ?? -9) < gap) return false;
  last[name] = now; return true;
}
function tone(from, to, long, loud, type = "sine", wait = 0) {
  const at = ctx.currentTime + wait, o = ctx.createOscillator(), g = ctx.createGain(); o.type = type;
  o.frequency.setValueAtTime(Math.max(20, from), at); o.frequency.exponentialRampToValueAtTime(Math.max(20, to), at + long);
  g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + 0.004); g.gain.exponentialRampToValueAtTime(0.0005, at + long);
  o.connect(g); g.connect(out); o.start(at); o.stop(at + long + 0.02);
}
function hiss(from, to, long, loud, kind = "bandpass", q = 1, wait = 0) {
  const at = ctx.currentTime + wait, s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(); s.buffer = noise; f.type = kind; f.Q.value = q;
  f.frequency.setValueAtTime(from, at); f.frequency.exponentialRampToValueAtTime(to, at + long);
  g.gain.setValueAtTime(0, at); g.gain.linearRampToValueAtTime(loud, at + 0.005); g.gain.exponentialRampToValueAtTime(0.0005, at + long);
  s.connect(f); f.connect(g); g.connect(out); s.start(at, Math.random()); s.stop(at + long + 0.02);
}

export const sfx = {
  pop: (high = 1) => { if (!ready("pop", 0.018)) return; const f = some(380, 560) * high; tone(f, f * 2.6, 0.07, 0.5); hiss(2600, 1500, 0.03, 0.25); },
  tick: (i = 0, loud = 0.25) => { if (ready("tick", 0.022)) { tone(pitch(i) * 4, pitch(i) * 3, 0.045, loud, "triangle"); hiss(4200, 3000, 0.015, loud * 0.5); } },
  tock: (i = 0, loud = 0.3) => { if (ready("tock", 0.03)) tone(pitch(i) * 1.5, pitch(i) * 1.2, 0.09, loud, "triangle"); },
  clack: (loud = 0.5) => { if (ready("clack", 0.03)) { const v = Math.min(0.6, loud * 0.6); tone(2350, 2300, 0.13, v * 0.5); tone(3720, 3680, 0.07, v * 0.35); hiss(5000, 3500, 0.012, v); } },
  chime: (i = 0, loud = 0.3, wait = 0) => { if (ready(`chime${i}${wait}`, 0.06)) { const f = pitch(i); tone(f, f, 0.8, loud * 0.6, "sine", wait); tone(f * 2.01, f * 2, 0.35, loud * 0.22, "sine", wait); tone(f * 4.02, f * 4, 0.12, loud * 0.1, "sine", wait); } },
  /** An exact note, for real tunes. 60 is middle C. */
  note: (n, loud = 0.3) => { if (ready(`note${n}`, 0.04)) { const f = 440 * 2 ** ((n - 69) / 12); tone(f, f, 1, loud * 0.62, "triangle"); tone(f * 2.003, f * 2, 0.45, loud * 0.2); tone(f * 4.01, f * 4, 0.1, loud * 0.12); } },
  bloop: (i = 0, loud = 0.4) => { if (ready("bloop", 0.05)) { const f = pitch(i); tone(f * 0.6, f * 1.35, 0.16, loud); } },
  boing: (i = 0, loud = 0.35) => { if (ready("boing", 0.05)) { const f = pitch(i) * 0.5; tone(f * 1.7, f * 0.9, 0.09, loud, "triangle"); tone(f * 0.9, f * 1.3, 0.28, loud * 0.7, "sine", 0.05); } },
  thud: (loud = 0.6) => { if (ready("thud", 0.06)) { tone(150, 45, 0.2, loud); hiss(500, 150, 0.06, loud * 0.4, "lowpass"); } },
  boom: (loud = 0.7) => { if (ready("boom", 0.09)) { tone(110, 32, 0.5, loud); hiss(900, 90, 0.7, loud * 0.8, "lowpass"); } },
  crackle: (loud = 0.12) => { if (ready("crackle", 0.2)) for (let k = 0; k < 14; k++) hiss(some(2500, 6000), 2000, 0.02, loud * some(0.3, 1), "bandpass", 3, 0.35 + Math.random() * 0.8); },
  smash: (loud = 0.4) => { if (ready("smash", 0.05)) { hiss(5200, 1200, 0.22, loud, "highpass", 0.7); for (let k = 0; k < 3; k++) tone(some(1500, 3500), some(1200, 2500), some(0.1, 0.3), loud * 0.15); } },
  slash: (loud = 0.5) => { if (ready("slash", 0.07)) { hiss(1400, 7000, 0.11, loud, "bandpass", 1.6); hiss(700, 250, 0.09, loud * 0.8, "lowpass", 1, 0.05); } },
  whoosh: (loud = 0.55) => { if (ready("whoosh", 0.12)) hiss(350, 2400, 0.38, loud, "bandpass", 1.3); },
  whistle: (loud = 0.07) => { if (ready("whistle", 0.15)) tone(620, 1750, 0.75, loud); },
  splash: (loud = 0.5) => { if (ready("splash", 0.08)) { hiss(1700, 380, 0.4, loud * 0.7, "bandpass", 0.8); for (let k = 0; k < 4; k++) { const f = some(300, 900); tone(f, f * 1.9, 0.07, loud * 0.25, "sine", 0.05 + Math.random() * 0.25); } } },
  drip: (loud = 0.2) => { if (ready("drip", 0.09)) { const f = some(500, 1000); tone(f, f * 2, 0.08, loud); } },
  quack: () => { if (ready("quack", 0.15)) for (const wait of [0, 0.17]) { const f = some(300, 340); tone(f * 1.25, f * 0.85, 0.12, 0.16, "sawtooth", wait); tone(f * 2.6, f * 2, 0.1, 0.09, "square", wait); } },
  party: () => { if (ready("party", 0.8)) [0, 2, 4, 5, 7, 9, 10].forEach((i, k) => { const f = pitch(i + 5); tone(f, f, 0.7, 0.16, "triangle", k * 0.07); }); },
  /** A sound that lasts as long as this is called at every frame: wind, water, sand. loud from 0 to 1. */
  hold: (name, loud, high, q = 0.8) => {
    if (!on || (!holds[name] && loud < 0.01) || !ready(`hold-${name}`, 0)) return;
    const h = holds[name] ??= (() => { const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain(); s.buffer = noise; s.loop = true; f.type = "bandpass"; g.gain.value = 0; s.connect(f); f.connect(g); g.connect(out); s.start(); return { f, g }; })(), at = ctx.currentTime;
    h.f.Q.value = q; h.f.frequency.setTargetAtTime(high, at, 0.05); h.g.gain.cancelScheduledValues(at); h.g.gain.setTargetAtTime(Math.min(0.5, loud * 0.5), at, 0.05); h.g.gain.setTargetAtTime(0, at + 0.12, 0.08);
  },
};
export const SOUNDS = Object.keys(sfx).filter((name) => name !== "hold");

const read = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
/** A place where toys are shown remembers by itself whether it may make sound. */
export function soundChoice(key, usual) {
  let may = (read(key) ?? (usual ? "1" : "0")) === "1";
  return { get on() { return may; }, flip() { may = !may; try { localStorage.setItem(key, may ? "1" : "0"); } catch { /* then only until the page is closed */ } return may; } };
}
