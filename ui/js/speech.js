// The voice that reads answers aloud. It is made on this computer, sentence by sentence, so that it can start while the model is still writing.
import { h, toast } from "./util.js";
import { post } from "./state.js";

const kept = (name, usual) => { try { return localStorage.getItem(`voice-${name}`) ?? usual; } catch { return usual; } };
const keep = (name, value) => { try { localStorage.setItem(`voice-${name}`, value); } catch { /* it is only a habit */ } };
export const choice = { when: kept("when", "talk"), voice: kept("who", "light_m1"), speed: Number(kept("speed", "1")), send: kept("send", "0") === "1" };
const set = (name, value) => { choice[name] = value; keep(name === "voice" ? "who" : name, name === "send" ? (value ? "1" : "0") : value); };

/** How much of the text can be read now? Answers with a length, or 0: wait for more. Code and tables are taken as one piece. */
export function ripe(text, done, first) {
  const fence = text.indexOf("```"), table = text.search(/^[ \t]*\|/m), special = Math.min(...[fence, table].filter((n) => n >= 0), Infinity);
  if (special < Infinity && !text.slice(0, special).trim()) {
    if (special === fence) { const end = text.indexOf("```", fence + 3); return end >= 0 ? end + 3 : done ? text.length : 0; }
    const end = table + text.slice(table).match(/^(?:[ \t]*\|.*(?:\n|$))+/)[0].length;
    return end < text.length || done ? end : 0;
  }
  const head = text.slice(0, Math.min(text.length, special)), least = first ? 2 : 50;
  for (const m of head.matchAll(/[.!?…]["')\]*_]*\s+|\n\s*\n|\n(?=\s*(?:[-*+]|\d+[.)])\s)|:\s*\n/g)) {
    const end = m.index + m[0].length;
    if (end >= least && /\w/.test(head.slice(0, end)) && !/(?:\b(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc|e\.g|i\.e|approx)|(?:^|\n)\s*\d+)\.\s+$/.test(head.slice(0, end))) return end;
  }
  if (special < Infinity || done) return head.length;
  return head.length > 420 ? Math.max(head.lastIndexOf(", ", 400) + 2, head.lastIndexOf(" ", 400) + 1, 200) : 0;
}

let told = false, turn = 0, context = null, ends = 0, chain = Promise.resolve(), open = 0;
const asks = {}, changed = () => Object.values(asks).forEach((run) => run());
/** who: the page, or a call that goes on beside it. */
export const onSpeaking = (run, who = "page") => { asks[who] = run; };
export const speaking = () => open > 0;
export function hush() { turn++; open = 0; chain = Promise.resolve(); context?.close(); context = null; ends = 0; changed(); }

/** Makes the sound for one piece of text and puts it behind the others. */
function add(text) {
  const mine = turn;
  open++; changed();
  const over = () => { if (mine === turn) { open--; changed(); } };
  chain = chain.then(async () => {
    if (mine !== turn) return;
    if (ends - (context?.currentTime ?? 0) > 25) await new Promise((r) => setTimeout(r, (ends - context.currentTime - 20) * 1000));      // far enough ahead
    if (mine !== turn) return;
    const made = await post("talk-say", { text, voice: choice.voice, speed: choice.speed });
    if (mine !== turn) return;
    if (!made) return hush();                                    // it said why: once is enough
    if (made.light && !choice.voice.startsWith("light") && !told) { told = true; toast("Memory is tight, so the light voice is speaking."); }
    if (!made.sound) return over();
    context ||= new AudioContext();
    const sound = await context.decodeAudioData(Uint8Array.from(atob(made.sound), (c) => c.charCodeAt(0)).buffer);
    if (mine !== turn) return;
    const source = context.createBufferSource();
    source.buffer = sound; source.connect(context.destination); source.onended = over;
    ends = Math.max(ends, context.currentTime + 0.05); source.start(ends); ends += sound.duration + 0.12;
  }).catch(() => { if (mine === turn) { hush(); toast("The voice could not be played."); } });
}

export function readAloud(text) {
  if (speaking()) return hush();
  readOn(text);
}

/** Says this after what it is saying already. */
export function readOn(text) {
  let from = 0;
  while (from < text.length) { const n = ripe(text.slice(from), true, false) || text.length - from; add(text.slice(from, from + n)); from += n; }
}

/** Reads an answer while it is being written. Give it the whole text so far, each time. */
export function follower() {
  let from = 0; const mine = ++turn; open = 0; context?.close(); context = null; ends = 0; chain = Promise.resolve();
  return (text, done) => {
    if (mine !== turn) return false;                             // it was told to be quiet
    for (let n; from < text.length && (n = ripe(text.slice(from), done, from === 0));) { const piece = text.slice(from, from + n); from += n; add(piece); }
    return !done;
  };
}
export const warm = () => post("talk-warm", { voice: choice.voice });

export function voiceSheet(voices) {
  const sheet = document.getElementById("sheet"), end = () => { hush(); sheet.hidden = true; sheet.replaceChildren(); };
  const pick = (name, value, list, more) => h("label", {}, name, h("select", { onchange: (event) => { more(event.target.value); } }, list.map(([key, text]) => h("option", { value: key, selected: String(key) === String(value) }, text))));
  const hear = () => { hush(); readAloud("Hi! This is how I sound. I can read my answers to you while I'm still writing them."); };
  sheet.replaceChildren(h("div", { class: "sheet", role: "dialog", "aria-label": "Voice" }, h("h2", {}, "Voice"),
    pick("Read answers aloud", choice.when, [["talk", "When I talk to it"], ["always", "Always"], ["never", "Only when I press the speaker"]], (v) => { set("when", v); changed(); }),
    h("div", { class: "voices", role: "group", "aria-label": "Voice" }, voices.map(([key, name]) => h("button", { class: key === choice.voice ? "on" : "", "aria-pressed": String(key === choice.voice),
      onclick: (event) => { set("voice", key); for (const b of event.currentTarget.parentElement.children) { const on = b === event.currentTarget; b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); } hear(); } }, name))),
    pick("Speed", choice.speed, [[0.85, "Slower"], [1, "Normal"], [1.15, "Faster"], [1.3, "Fast"]], (v) => { set("speed", Number(v)); hear(); }),
    h("label", { class: "row" }, h("input", { type: "checkbox", checked: choice.send, onchange: (event) => set("send", event.target.checked) }), "Send what I said right away"),
    h("p", { class: "faint small" }, "The voice is made on this computer and nothing of it is saved."),
    h("div", { class: "row" }, h("button", { onclick: hear }, "Hear it again"), h("span", { class: "grow" }), h("button", { class: "main", onclick: end }, "Done"))));
  sheet.hidden = false;
}
