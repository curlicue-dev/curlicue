// Settings, Phone: the switch, and the code that lets a phone in.
import { ago, h, icon, toast } from "./util.js";
import { on, post, state } from "./state.js";
import { showSheet } from "./sheets.js";
import { copy } from "./markdown.js";
import { qr } from "./qr.js";

let told = null, shown = "", here = null, timer = null, known = null;
on("phone", () => {
  const now = (state.phone?.list || []).map((one) => one.sign);
  if (known) for (const one of state.phone.list) if (!known.includes(one.sign)) toast(`${one.name} is in. It can read your chats and write in them.`);
  known = now; told?.();
});
/** The code is good only while this page is open: the PC hears that it is, and that it is not any more. */
function doorkeeper() {
  if (timer) return; let count = 0;
  const shut = () => { clearInterval(timer); timer = null; if (state.phone?.on) post("phone-shut", {}); };
  const open = async () => { const now = await post("phone-open", {}); if (!now) return; state.phone = now; told?.(); };
  timer = setInterval(() => { if (!here?.isConnected || !state.phone?.on) return shut(); if (++count % 45 === 0 && !document.hidden) open(); }, 1000); open();
}
export function phoneWords(p = state.phone || {}) {
  if (!p.on) return "Off. Chat, search and make pictures on your phone, with the models of this PC.";
  return p.state === "ready" ? (p.phones ? `${p.phones === 1 ? "A phone is" : `${p.phones} phones are`} connected.` : "Ready. No phone is connected just now.") : p.state === "elsewhere" ? "Another copy of Curlicue looks after your phone just now." : p.state === "connecting" ? "Connecting…" : "No connection just now. It tries again by itself.";
}
export function phoneSheet() {
  const p = state.phone || {}, what = (v) => JSON.stringify([v.on, v.link, v.asking, (v.list || []).map((one) => [one.sign, one.here, one.pin])]), words = h("p", { class: "muted", role: "status" }), act = async (path, body, said) => { const now = await post(path, body); if (now) { state.phone = now; if (said) toast(said); phoneSheet(); } };
  known ??= (p.list || []).map((one) => one.sign); shown = what(p); told = () => { if (here?.isConnected && what(state.phone || {}) !== shown) return phoneSheet(); words.textContent = phoneWords(); }; words.textContent = phoneWords();
  const row = (one) => { let sure = false; const out = h("button", { class: "small", "aria-label": `Remove ${one.name}`, onclick: () => { if (sure) return act("phone-remove", { sign: one.sign }, `${one.name} is out.`); sure = true; out.textContent = "Press again to remove"; } }, "Remove"); return h("div", { class: "row phone-one" }, h("span", { class: `dot ${one.here ? "here" : ""}` }), h("span", { class: "grow" }, one.name, h("span", { class: "faint small block" }, `${one.here ? "Connected" : `Last here ${ago(one.seen)}`}${one.pin ? " · asks for its PIN" : ""}`)), out); };
  here = showSheet("Phone", p.on ? [
    p.asking?.length > 0 && h("div", { class: "phone-knock", role: "alert" }, h("h3", {}, p.asking.length > 1 ? "More than one is waiting" : `${p.asking[0].name} wants to come in`), h("p", { class: "muted" }, p.asking.length > 1 ? "Each phone shows its number. Let in only those that you know: they can read your chats, write in them and see your pictures." : "Is that the phone in your hand? Then it can read your chats, write in them and see your pictures."),
      p.asking.length > 1 && p.asking.map((one) => h("div", { class: "row phone-one" }, h("span", { class: "grow" }, one.name, one.number && h("b", { class: "num" }, ` ${one.number}`)), h("button", { class: "main small", "aria-label": `Let in ${one.name} ${one.number}`, onclick: () => act("phone-in", { id: one.id }) }, "Let it in"))),
      h("div", { class: "row" }, p.asking.length < 2 && h("button", { class: "main", onclick: () => act("phone-in", { id: p.asking[0].id }) }, "Let it in"), h("button", { onclick: () => act("phone-away", {}, "It stays out, and this is a new code.") }, p.asking.length > 1 ? "None of them" : "No"))),
    p.list?.length > 0 && h("div", { class: "phone-list" }, p.list.map(row)),
    p.list?.length > 0 && p.link && h("h3", {}, "Add another phone"),
    p.link ? h("div", { class: "phone-code" }, qr(p.link), h("div", { class: "phone-steps" }, h("ol", {}, h("li", {}, "Point the camera of your phone at this code, and open the page."), h("li", {}, "Come back here and press Let it in."), h("li", {}, "To keep it: Share, then Add to Home Screen.")), words)) : h("p", { class: "muted" }, p.full ? "All places are taken. Remove a phone to add another." : "Making a code…"),
    h("p", { class: "muted small" }, "The code only works while this page is open, and only when you let the phone in. After that it is good for nothing. On the phone you can choose a PIN or Face ID too: press the gear there. Curlicue must be open on this PC, and the PC must be awake."),
    h("p", { class: "muted small" }, "All that passes between the phone and this PC is locked with a key that only they have. Our server passes it on, and cannot read or keep it. Private mode, and chats that you keep only on this PC, are not shown on the phone."),
    h("label", { class: "row" }, h("span", { class: "grow" }, "Keep this PC awake for the phone", h("span", { class: "faint small block" }, "Only while it is plugged in and Curlicue is open. The screen may still go dark.")), h("input", { type: "checkbox", role: "switch", class: "switch", checked: p.awake, onchange: (event) => act("phone-awake", { on: event.target.checked }) })),
    h("div", { class: "row wrap" }, p.link && h("button", { title: "It works as long as this page is open", onclick: () => copy(p.link) }, icon("copy"), "Copy the link"), p.link && h("button", { title: "The code above is good for nothing then. Phones that are in stay in", onclick: () => act("phone-fresh", {}, "This is a new code.") }, icon("again"), "New code"), h("button", { class: "danger", onclick: () => act("phone-switch", { on: false }, "Switched off.") }, "Switch off")),
  ] : [
    h("p", {}, "Ask the models of this PC from anywhere, on your phone. Answers appear while they are written."),
    h("p", { class: "muted small" }, "This PC keeps a connection to a small server of Curlicue. What passes there is locked, and the server cannot read it. The phone can chat with the tools of Chat, make and see the pictures of the Image section, and see what this PC is busy with. When you ask for it there, this PC searches the internet or runs a program that a model wrote, in the locked sandbox. The phone never reaches your other files, your connectors, your settings or the Agent."),
    h("div", { class: "row" }, h("button", { class: "main", onclick: () => act("phone-switch", { on: true }) }, "Switch on"), h("span", { class: "faint small" }, "This is a trial. You can switch it off at any time.")),
  ]).box;
  if (p.on) doorkeeper();
}
