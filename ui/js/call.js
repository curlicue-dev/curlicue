// A call with a model: it listens all the time, notices by itself when somebody has said something, and speaks its answers. You can talk over it. The sound stays on this computer.
import { h, icon, toast } from "./util.js";
import { post } from "./state.js";
import { pack } from "./voice.js";
import { getEars, getVoice } from "./ears.js";
import { hush, onSpeaking, readOn, speaking, warm } from "./speech.js";

const PIECE = 512 / 16000, BEFORE = 10, QUIET = 0.75, SHORT = 0.25, LONGEST = 60;      // seconds: of one piece, until a sentence is over, what is only a noise, and the longest that is said at once. BEFORE: pieces
const NOISE = /^[\s.]*$|^\W*(you|thank you|thanks|thank you for watching|thanks for watching|bye|the end|okay)?\W*$/i;      // what the speech model makes of a cough
const WORDS = { ready: "Listening", hears: "I hear you", reads: "One moment", works: "Working", speaks: "Speaking", muted: "Microphone off" };

/** Notices when somebody speaks. feed(piece, other) answers {begins} or {said: pieces}. other: the computer itself is speaking, so it takes a louder voice. */
export class Listener {
  constructor() { this.floor = 0.004; this.kept = []; this.said = null; this.loud = 0; this.still = 0; this.peak = 0; this.recent = []; }
  feed(piece, other = false) {
    const level = Math.sqrt(piece.reduce((sum, v) => sum + v * v, 0) / piece.length), bar = Math.max(0.01, this.floor * 3.2) * (other ? 2.2 : 1), voice = level > bar;
    this.level = level; this.recent.push(level); if (this.recent.length > 40) this.recent.shift();
    if (!this.said) this.floor += (Math.min(level, 0.05) - this.floor) * (level < this.floor ? 0.2 : 0.008);      // what the room sounds like
    if (this.said) {
      this.peak = Math.max(this.peak, level);
      if (this.recent.length === 40) this.floor = Math.max(this.floor, Math.min(...this.recent));      // somebody who speaks is quiet for a moment all the time. What goes on evenly is a fan
      if (this.peak < this.floor * 2.5) { this.said = null; this.loud = 0; this.kept = []; return { said: null, over: true }; }
      this.said.push(piece); this.still = level > bar * 0.6 ? 0 : this.still + 1;
      if (this.still * PIECE < QUIET && this.said.length * PIECE < LONGEST) return {};
      const said = this.said, spoken = said.length - this.still - BEFORE;
      this.said = null; this.loud = 0; this.kept = [];
      return { said: spoken * PIECE >= SHORT ? said : null, over: true };
    }
    this.kept.push(piece); if (this.kept.length > BEFORE) this.kept.shift();
    this.loud = voice ? this.loud + 1 : Math.max(0, this.loud - 1);
    if (this.loud < (other ? 7 : 4)) return {};
    this.said = [...this.kept]; this.still = 0; this.peak = level; this.recent = [];
    return { begins: true };
  }
}

/** What an answer to a question means: true, false or null for something else. */
export function yesOrNo(text) {
  const t = text.toLowerCase().replace(/[^\w' ]+/g, " ").trim(), short = t.split(/\s+/).length <= 7;
  if (/^(no|nope|nah|don't|do not|stop|cancel|never)\b/.test(t)) return false;
  return short && /^(yes|yeah|yep|yup|ok|okay|sure|go ahead|do it|allow|allowed|please do|of course|go for it|that's fine|sounds good)\b/.test(t) ? true : null;
}

let now = null;
export const calling = () => now !== null;
export const endCall = () => now?.end();

/** Begins a call. view: {hears, voices}. heard(text) gets what was said. stopped() when it is over. Answers {node, status(words), speak(text)}, or null. */
export async function startCall({ hears, voices }, heard, stopped) {
  if (!hears) { getEars(); return null; }
  if (!voices?.length) { getVoice(); return null; }
  if (now) return now;
  let sound, context;
  try { sound = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, noiseSuppression: true, echoCancellation: true, autoGainControl: true } }); }
  catch (error) { toast(error.name === "NotAllowedError" ? "The microphone is not allowed. Allow it when the window asks, or in Windows: Privacy, Microphone." : "No microphone was found."); return null; }
  const over = () => { sound.getTracks().forEach((t) => t.stop()); context?.close(); };
  try { context = new AudioContext({ sampleRate: 16000 }); await context.audioWorklet.addModule("/js/ear_worklet.js"); }
  catch { over(); toast("The call could not begin. Try it once more."); return null; }
  const listener = new Listener(), ear = new AudioWorkletNode(context, "ear", { numberOfOutputs: 0 });
  context.createMediaStreamSource(sound).connect(ear);
  let muted = false, reading = 0, working = "", last = "";
  const orb = h("i", { class: "call-orb" }), words = h("span", { class: "grow clip" }), said = h("span", { class: "faint small clip" });
  const mute = h("button", { class: "icon", title: "Switch the microphone off", "aria-label": "Switch the microphone off", "aria-pressed": "false", onclick: () => { muted = !muted; mute.setAttribute("aria-pressed", String(muted)); mute.classList.toggle("on", muted); show(); } }, icon("mute"));
  const node = h("div", { class: "call-bar", role: "status" }, orb, h("div", { class: "grow call-words" }, words, said), mute, h("button", { class: "main danger", onclick: () => now?.end() }, "End call"));
  function show() {
    const state = muted ? "muted" : listener.said ? "hears" : speaking() ? "speaks" : reading ? "reads" : working ? "works" : "ready";
    if (state === last && state !== "works") return;
    last = state; node.dataset.state = state; words.textContent = state === "works" ? working : WORDS[state];
  }
  ear.port.onmessage = async ({ data }) => {
    if (muted || !now) return;
    const other = speaking(), came = listener.feed(data, other);
    orb.style.setProperty("--loud", Math.min(1, listener.level * 9).toFixed(2));
    if (came.begins && other) hush();                            // whoever talks over it gets the word
    if (came.begins || came.over) show();
    if (!came.said) return;
    reading++; show();
    const all = new Float32Array(came.said.length * 512); came.said.forEach((p, i) => all.set(p, i * 512));
    const done = await post("talk-voice", { sound: pack(all) });
    reading--;
    if (!now) return;
    show();
    const text = done?.text?.trim() || "";
    if (!text || NOISE.test(text) && !/^\W*(okay|bye)\W*$/i.test(text)) return;
    said.textContent = `“${text}”`;
    if (/^\W*(good ?bye|bye( bye)?|hang up|end (the )?call)\W*$/i.test(text)) return now.end();
    heard(text);
  };
  onSpeaking(show, "call");
  warm();
  now = { node, status: (text) => { working = text; last = ""; show(); }, speak: (text) => { if (text?.trim()) readOn(text); }, end: () => { now = null; hush(); over(); node.remove(); stopped(); } };
  sound.getAudioTracks()[0].onended = () => now?.end();
  show();
  return now;
}
