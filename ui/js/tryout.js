// The corner of the Agent section: one button that runs what was made, and stops it. A page gets a locked frame (harness/tryout.py), a program its output and a line to type in.
import { h, icon, toast } from "./util.js";
import { get, on, post, state } from "./state.js";
import { picker } from "./menu.js";

let found = { file: "", files: [], now: { state: "off" } }, drawn = "", later = null, asked = 0, shownFor = "";
const corner = h("div", { class: "try-corner", hidden: true }), place = h("div", { class: "try-place" }), notes = h("div", { class: "try-notes" }), name = h("b", { class: "grow clip" }), said = h("span", { class: "small faint num" });
const act = (sign, title, run) => h("button", { class: "icon quiet", title, "aria-label": title, onclick: run }, icon(sign));
const room = h("section", { class: "try-room", hidden: true, "aria-label": "What was made" }, h("header", { class: "row" }, name, said, act("again", "Start it again", () => start()), act("full", "Fill the window", () => room.classList.toggle("whole")), act("cross", "Stop and close", () => stop())), notes, place);
const output = h("pre", { class: "try-output" }), line = h("input", { type: "text", class: "grow", "aria-label": "Type here for the program", placeholder: "If it asks for something, type here, then Enter", autocomplete: "off", spellcheck: "false" });
const form = h("form", { class: "row", onsubmit: (event) => { event.preventDefault(); const text = line.value; line.value = ""; post("run", { do: "type", text }); } }, line, h("button", { class: "small", type: "submit" }, "Enter"));
let frame = null;
const live = () => found.now.state === "on", open = () => found.now.state !== "off";

async function look() {
  clearTimeout(later); const mine = ++asked; if (!state.job) { found = { file: "", files: [], now: { state: "off" } }; return draw(); }
  try { const next = await get("run"); if (mine === asked) found = next; } catch { return; } draw();
}
/** Files come and go while the Agent works: a look now and then is enough. */
const soon = () => { clearTimeout(later); later = setTimeout(look, 1200); };
async function start(file) { await post("run", { do: "start", ...(file ? { file } : {}) }); look(); }
async function stop() { await post("run", { do: "stop" }); look(); }

function draw() {
  const { file, files, now } = found, key = JSON.stringify([file, files, now.state, now.address, state.job?.id]);
  if (now.kind === "program") { const low = place.scrollHeight - place.scrollTop - place.clientHeight < 30; output.textContent = now.output || (live() ? "" : now.good ? "It printed nothing." : "It stopped without a message."); if (low) place.scrollTop = place.scrollHeight; }
  if (key === drawn) return; drawn = key;
  corner.hidden = !state.job || (!file && !open());
  corner.replaceChildren(...[!open() && files.length > 1 && picker({ label: "File to run", value: file, options: files.map((f) => ({ key: f, name: f })), pick: (f) => start(f) }), !open() && files.length === 1 && h("span", { class: "small muted clip" }, file),
    live() ? h("button", { class: "danger try-go", title: `Stop ${now.file}`, onclick: stop }, icon("stop"), "Stop") : h("button", { class: "main try-go", title: `Run ${file}`, onclick: () => start() }, icon("play"), "Run")].filter(Boolean));
  room.hidden = !open(); if (room.hidden) { room.classList.remove("whole"); place.replaceChildren(); notes.replaceChildren(); frame = null; shownFor = ""; return; }
  name.textContent = now.file; said.textContent = live() ? "" : now.stopped ? `Stopped: ${now.stopped}` : `${now.good ? "Done" : "It ended with an error"}${now.seconds ? ` after ${now.seconds} s` : ""}`; said.classList.toggle("bad", !live() && !now.good);
  if (now.kind === "program") { form.hidden = !live(); if (shownFor !== "program") { shownFor = "program"; frame = null; notes.replaceChildren(); place.replaceChildren(output, form); } if (live()) line.focus({ preventScroll: true }); }
  else if (shownFor !== now.address) { shownFor = now.address; notes.replaceChildren(); frame = h("iframe", { src: now.address, title: now.file, sandbox: "allow-scripts allow-forms allow-pointer-lock", referrerpolicy: "no-referrer", onload: () => frame?.focus() }); place.replaceChildren(frame); }
}
const note = (kind, text) => { if (![...notes.children].some((n) => n.dataset.kind === kind)) notes.append(h("div", { class: "line warn small", "data-kind": kind }, icon("alert"), h("span", { class: "grow break" }, text))); };
addEventListener("message", (event) => {
  if (!frame || event.source !== frame.contentWindow || !event.data?.curlicue) return; const told = event.data.curlicue;
  if (typeof told.alert === "string") toast(told.alert); if (told.escape) room.classList.remove("whole"); if (typeof told.link === "string") toast("Links to websites do not open here.");
  if (typeof told.blocked === "string") note("web", `It wants something from the internet, which is off here: ${told.blocked.slice(0, 80)}`); if (typeof told.problem === "string") note("bad", told.problem.slice(0, 400));
});
on("run", (message) => { const { type, ...now } = message; if (now.state === "off" || now.job === state.job?.id) { found = { ...found, now }; draw(); } });
on("job steps", soon);
/** The button and the room behind it, for the studio. */
export function tryout() { drawn = ""; look(); return [room, corner]; }
