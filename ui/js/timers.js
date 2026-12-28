// Timers for recipes. They go on wherever you are in the app: the app keeps the time (harness/timers.py) and lets Windows say when one is done.
import { h, icon } from "./util.js";
import { on, post, state } from "./state.js";

const clocks = new Map();                                        // key: {end, what, title, done, missed}. Keys of private mode begin with p
const ticking = (left) => { const s = Math.ceil(left), hours = Math.floor(s / 3600), rest = String(s % 60).padStart(2, "0"); return hours ? `${hours}:${String(Math.floor(s / 60) % 60).padStart(2, "0")}:${rest}` : `${Math.floor(s / 60)}:${rest}`; };
const left = (c) => Math.max(0, (c.end - Date.now()) / 1000);
const strip = h("div", { id: "timers", role: "region", "aria-label": "Timers" });
document.getElementById("stage").append(strip);
let tick = 0, rings = 0;

function ring() {
  try {
    const sound = new AudioContext(), now = sound.currentTime;
    for (const [i, pitch] of [[0, 660], [1, 880], [2, 660], [3, 880]]) { const tone = sound.createOscillator(), loud = sound.createGain(); tone.type = "triangle"; tone.frequency.value = pitch; loud.gain.setValueAtTime(0.0001, now + i * 0.28); loud.gain.exponentialRampToValueAtTime(0.25, now + i * 0.28 + 0.02); loud.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.28 + 0.26); tone.connect(loud).connect(sound.destination); tone.start(now + i * 0.28); tone.stop(now + i * 0.28 + 0.3); }
    setTimeout(() => sound.close(), 1600);
  } catch { /* it is still shown */ }
}
/** Four times, until somebody presses OK. */
function ringing(again) { clearTimeout(rings); if (!again || ![...clocks.values()].some((c) => c.done && !c.missed)) return; ring(); rings = setTimeout(() => ringing(again - 1), 3500); }

function save() { try { localStorage.setItem("timers", JSON.stringify([...clocks].filter(([key, c]) => !key.startsWith("p") && !c.done))); } catch { /* then until the window is closed */ } }
/** Windows keeps notifications in a list, so what is cooking in private mode is not in them. */
const book = (key, c) => post("timer-set", { key, end: c.end / 1000, title: "Time is up", text: key.startsWith("p") ? "A timer is done." : [c.what, c.title].filter(Boolean).join("\n") });
function start(key, minutes, what, title) { const c = { end: Date.now() + minutes * 60000, what, title }; clocks.set(key, c); book(key, c); changed(); }
function stop(key) { const c = clocks.get(key); clocks.delete(key); if (c && !c.done) post("timer-drop", { key }); changed(); }
function finish(key) { const c = clocks.get(key); if (!c || c.done) return; c.done = true; changed(); ringing(4); }
function more(key) { const c = clocks.get(key); c.end = Math.max(Date.now(), c.end) + 60000; c.done = c.missed = false; book(key, c); changed(); }
on("timer", (e) => { const c = clocks.get(e.key); if (c && left(c) < 2) finish(e.key); });      // not when a minute was just added

function changed() {
  save(); clearInterval(tick);
  if ([...clocks.values()].some((c) => !c.done)) tick = setInterval(beat, 250);
  strip.replaceChildren(...[...clocks].map(([key, c]) => h("div", { class: `running ${c.done ? "over" : ""}`, "data-key": key, role: c.done ? "alert" : null }, icon("clock"),
    h("span", { class: "clip", title: c.what }, c.missed ? `While Curlicue was closed: ${c.what}` : c.what), h("b", { class: "num" }), h("button", { class: "small quiet num", title: "One minute more", onclick: () => more(key) }, "+1 min"),
    c.done ? h("button", { class: "small main", onclick: () => stop(key) }, "OK") : h("button", { class: "icon quiet", title: "Stop this timer", "aria-label": `Stop the timer: ${c.what}`, onclick: () => stop(key) }, icon("cross")))));
  beat();
}
function beat() {
  for (const [key, c] of clocks) if (!c.done && c.end <= Date.now()) return finish(key);
  for (const row of strip.children) { const c = clocks.get(row.dataset.key); row.querySelector("b").textContent = c.done ? "Time is up" : ticking(left(c)); }
  for (const button of document.querySelectorAll(".timer[data-key]")) paint(button);
}
function paint(button) {
  const c = clocks.get(button.dataset.key), runs = Boolean(c && !c.done), words = runs ? ticking(left(c)) : button.dataset.words;
  if (button.textContent !== words || button.classList.contains("on") !== runs) button.replaceChildren(icon(runs ? "stop" : "clock"), words);
  button.classList.toggle("on", runs);
  button.title = runs ? "Stop this timer" : "Start a timer";
}
/** A button that starts a timer and shows it counting down. There can be several for the same one. */
export function timer(key, minutes, what, title, words = `${minutes} min`) {
  const button = h("button", { class: "small timer num", "data-key": key, "data-words": words, onclick: () => { const c = clocks.get(key); if (c && !c.done) stop(key); else start(key, minutes, what, title); } });
  paint(button);
  return button;
}
/** Nothing of private mode stays behind. */
export function forgetTimers() { for (const key of [...clocks.keys()]) if (key.startsWith("p")) stop(key); }

let read = false;
on("reload", () => {                                             // the window was opened: what was running goes on
  if (read) return;
  read = true;
  let old = [];
  try { old = JSON.parse(localStorage.getItem("timers")) || []; } catch { /* none */ }
  for (const [key, c] of old) {
    if (c.end > Date.now()) { clocks.set(key, c); book(key, c); } else if (Date.now() - c.end < 12 * 3600000) clocks.set(key, { ...c, done: true, missed: true });
  }
  if (old.length) changed();
});
