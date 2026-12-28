// Private mode: the switch in the corner of Chat and Image. The harness keeps what happens in it in memory only, and leaving wipes it.
import { h, icon, toast } from "./util.js";
import { post, state, tell } from "./state.js";
import { land } from "./player.js";

/** Wipes everything private. Answers false if something would not go; the harness has then said so. */
export async function wipe() {
  const main = document.getElementById("main");
  main.classList.add("burning");
  tell("private-wiping");
  land();                                                        // a small player would go on showing it
  for (const box of main.querySelectorAll("textarea")) box.value = "";
  const done = await post("private-fire");
  setTimeout(() => main.classList.remove("burning"), 500);
  if (done) state.holds = false;
  return Boolean(done);
}

export function enter() { state.private = true; tell("private-mode"); }

let sure = 0;
async function leave(button) {
  if (state.holds && Date.now() - sure > 5000) {
    sure = Date.now();
    button.classList.add("danger"); button.lastChild.textContent = "Wipe and leave?";
    setTimeout(() => { if (button.isConnected) { button.classList.remove("danger"); button.lastChild.textContent = "Leave"; } }, 5000);
    return;
  }
  sure = 0;
  button.disabled = true;
  if (!state.holds || await wipe()) { state.private = false; tell("private-mode"); }
  button.disabled = false;
}

/** The top of Chat and Image: what is open on the left, private mode in the corner. */
export function roomBar() {
  const name = h("div", { class: "room-name clip" });
  const on = h("button", { class: "quiet private-switch", title: "Private mode: nothing is saved, for any model (Ctrl+Shift+P)", "aria-pressed": "false", onclick: enter }, icon("eyeoff"), "Private");
  const clear = h("button", { class: "quiet", title: "Forget everything private now, and stay here", onclick: async () => { if (await wipe()) toast("Wiped. Nothing private is left in the app."); } }, icon("fire"), "Wipe");
  const off = h("button", { title: "Leave private mode. This wipes it", onclick: () => leave(off) }, icon("cross"), h("span", {}, "Leave"));
  return Object.assign(h("header", { class: "room-bar" }, state.private ? [h("div", { class: "private-badge" }, icon("eyeoff"), "Private"), h("span", { class: "grow" }), clear, off] : [name, h("span", { class: "grow" }), on]), { say(text) { if (name.textContent !== text) name.textContent = name.title = text; } });
}

/** What stands in the sidebar meanwhile, in place of the saved chats or pictures. */
export function privateSide() {
  const line = (sign, text) => h("li", {}, icon(sign), h("span", {}, text));
  return h("div", { class: "private-side" }, h("h2", {}, "Private mode"), h("ul", {},
    line("eyeoff", "Chats and pictures stay in memory. They are never saved, logged or synced."),
    line("note", "The model does not get your memory or your instructions."),
    line("globe", "Nothing goes online. Search is off."),
    line("fire", "Leaving or closing the app wipes it.")),
  h("p", { class: "faint small" }, "Windows may still put a copy of memory in its swap file. The app cannot reach that."));
}
