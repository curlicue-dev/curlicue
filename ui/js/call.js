// A call with a model: it listens all the time, notices by itself when somebody has said something, and speaks its answers. You can talk over it. The sound stays on this computer.
import { h, icon, toast } from "./util.js";
import { post } from "./state.js";
import { pack } from "./voice.js";
import { getEars, getVoice } from "./ears.js";
import { hush, onSpeaking, readOn, speaking, warm } from "./speech.js";

const PIECE = 512 / 16000, BEFORE = 10, QUIET = 1.3, SHORT = 0.25, LONGEST = 60;      // seconds: of one piece, until a sentence is over, what is only a noise, and the longest that is said at once. BEFORE: pieces
const NOISE = /^[\s.]*$|^\W*(you|thank you|thanks|thank you for watching|thanks for watching|bye|the end|okay)?\W*$/i;      // what the speech model makes of a cough
const WORDS = { ready: "Listening", hears: "I hear you", reads: "One moment", works: "Working", speaks: "Speaking", muted: "Microphone off" };

/** Notices when somebody speaks. feed(piece, other) answers {begins} or {said: pieces}. other: the computer itself is speaking, so it takes a louder voice. */
export class Listener {
  constructor() { this.floor = 0.004; this.kept = []; this.said = null; this.loud = 0; this.still = 0; this.peak = 0; this.recent = []; this.echo = 0.012; }
  feed(piece, other = false) {
    const level = Math.sqrt(piece.reduce((sum, v) => sum + v * v, 0) / piece.length), bar = other ? Math.max(0.022, this.floor * 4.5, this.echo * 2.5) : Math.max(0.01, this.floor * 3.2), voice = level > bar;
    // FOUND by the first real talk: the computer's own voice raised what counted as the room, until nobody could speak loud enough to interrupt it. So it is measured by itself
    if (other && !this.said) { if (!voice) this.echo += (Math.min(level, 0.03) - this.echo) * (level > this.echo ? 0.05 : 0.01); }
    else if (!this.said) this.floor += (Math.min(level, 0.05) - this.floor) * (level < this.floor ? 0.2 : 0.008);      // what the room sounds like
    this.level = level; this.recent.push(level); if (this.recent.length > 40) this.recent.shift();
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

/** What an answer to a question means: true, false or null for something else. A yes with a "but" is not a yes. */
export function yesOrNo(text) {
  const t = text.toLowerCase().replace(/’/g, "'").replace(/[^\w' ]+/g, " ").replace(/\bdon't ask( me)? again\b/, "always").replace(/\s+/g, " ").trim().replace(/^(?:(?:um+|uh+|oh|well|so|alright|all right) )+(?=\w)/, ""), short = t.split(" ").length <= 10;
  if (/^(no|nope|nah|don't|do not|stop|cancel|never)\b/.test(t)) return false;
  if (!short || /\b(but|not|don't|wait|first|except|unless|instead|only if|no)\b/.test(t)) return null;
  return /^(yes|yeah|yep|yup|ok|okay|sure|go ahead|go on|do it|run it|allow|allowed|please do|of course|go for it|that's fine|sounds good|alright|all right|you can|you may|i allow|permission granted|you have (my )?permission|i give (you )?permission)\b/.test(t) ? true : null;
}
/** "Yes, always" allows the same for the whole chat. */
export const forAlways = (text) => /\b(always|for this chat|every time|don't ask (me )?again|stop asking)\b/i.test(text);
/** Somebody did not catch the question. */
export const pardon = (text) => /^\W*(what|sorry|pardon|huh|hm+|say that again|repeat( that)?|come again|what was that|what did you say|can you (say|repeat) that( again)?)\W*$/i.test(text);

/** A sentence that stops in its middle, so more is coming: "Could you, um". */
export const unfinished = (text) => !/[?!]\s*$/.test(text) && /(?:\.\.\.|…|,|\b(?:um+|uh+|er|a|an|the|and|or|but|to|of|my|your|for|with|from|because|if|can you|could you|i want|i want you to))\W*$/i.test(text.trim());
/** "Can you end the call?", but not "end the call on Teams". */
export const goodbye = (text) => /^\W*(good ?bye|bye( bye)?|hang up)\W*$/i.test(text) || /^\W*(?:(?:ok|okay|alright|all right|please|now|so|well|can you|could you|would you|i want to|i want you to|let's|let us|just)\W+)*(?:end|stop|finish|close|hang up|leave) (?:the|this|our) (?:\w+ )?(?:call|talk|conversation)\b(?! (?:on|in|with|from|at)\b)/i.test(text);
const plain = (text) => text.toLowerCase().replace(/[^\p{L}\p{N}' ]+/gu, " ").split(/\s+/).filter(Boolean);
/** Did the microphone only hear the computer's own voice? */
export function itself(text, spoken) { const heard = plain(text), mine = new Set(plain(spoken)); return heard.length > 2 && heard.filter((w) => mine.has(w)).length >= heard.length * 0.85; }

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
  let muted = false, reading = 0, working = "", last = "", over_ = false, lately = "", half = "", more = null, later = [];      // half: a sentence that goes on. later: what waits to be spoken while the user has the word: [text, a question]
  const busy = () => Boolean(listener.said) || reading > 0 || Boolean(half);
  const say = (text) => { lately = `${lately} ${text}`.slice(-1500); readOn(text); };
  const free = () => { if (!now || busy()) return; const all = later; later = []; all.forEach(([text]) => say(text)); };
  function pass(text) {
    half = ""; clearTimeout(more);
    const asked = later.some(([, question]) => question); later = later.filter(([, question]) => question);      // what the user says counts more than an answer from before
    if (goodbye(text)) return now.end();
    heard(text, asked); free();
  }
  const waitOn = () => { clearTimeout(more); more = setTimeout(() => { if (!half || !now) return; if (listener.said || reading) return waitOn(); pass(half); }, 2500); };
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
    if (came.begins) { over_ = other; if (other) hush(); }       // whoever talks over it gets the word, and nothing new is said until they are done
    if (came.begins || came.over) show();
    if (!came.said) return came.over ? free() : undefined;
    const loud = listener.peak, across = over_;
    reading++; show();
    const all = new Float32Array(came.said.length * 512); came.said.forEach((p, i) => all.set(p, i * 512));
    const done = await post("talk-voice", { sound: pack(all) });
    reading--;
    if (!now) return;
    show();
    const text = done?.text?.trim() || "";
    const nothing = !text || NOISE.test(text) && !/^\W*(okay|bye)\W*$/i.test(text);
    if (across && (nothing || itself(text, lately))) { listener.echo = Math.min(0.06, Math.max(listener.echo, loud * 0.6)); return free(); }      // it was the computer's own voice: next time it takes a louder one
    if (nothing) return free();
    if (across && plain(text).length < 3 && yesOrNo(text) && plain(lately.slice(-300)).includes(plain(text)[0])) return now.speak("Was that a yes? Please say it once more.", true);      // one word that it had just said itself must never allow anything
    const whole = half ? `${half.replace(/[\s.…]+$/, "")} ${text}` : text;
    said.textContent = `“${whole}”`;
    if (unfinished(text)) { half = whole; return waitOn(); }
    pass(whole);
  };
  onSpeaking(show, "call");
  warm();
  now = { node, status: (text) => { working = text; last = ""; show(); }, speak: (text, question = false) => { if (!text?.trim()) return; if (busy()) later.push([text, question]); else say(text); }, end: () => { now = null; clearTimeout(more); hush(); over(); node.remove(); stopped(); } };
  sound.getAudioTracks()[0].onended = () => now?.end();
  show();
  return now;
}
