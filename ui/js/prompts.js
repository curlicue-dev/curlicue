// Saved prompts. A message that begins with "/" opens the list above the box; what is typed after it filters.
import { h, icon } from "./util.js";
import { get, post } from "./state.js";
import { showSheet } from "./sheets.js";

let rows = [];
const load = async () => { try { rows = (await get("prompts")).prompts; } catch { /* the list stays as it was */ } };

/** Chosen first: names that begin with the words, then names that hold them, then texts. */
export const matching = (all, words) => {
  const w = words.trim().toLowerCase(), rank = (p) => p.name.toLowerCase().startsWith(w) ? 0 : p.name.toLowerCase().includes(w) ? 1 : p.text.toLowerCase().includes(w) ? 2 : 3;
  return all.filter((p) => rank(p) < 3).sort((a, b) => rank(a) - rank(b));
};

/** The list with its editor. text: what was typed already, for a new one. */
export async function promptSheet(text = "") {
  await load();
  const body = h("div", { class: "leaving" });
  const sheet = showSheet("Saved prompts", [body]);
  function edit(p = {}) {
    const name = h("input", { value: p.name || "", maxlength: 60, placeholder: "Answer a mail", autocomplete: "off" }), words = h("textarea", { rows: 7, value: p.text || "", maxlength: 8000, placeholder: "Write a friendly, short answer to this mail: {mail}" });
    const save = async () => { const done = await post("prompts", { do: "save", id: p.id || "", name: name.value, text: words.value }); if (done) { rows = done.prompts; list(); } };
    body.replaceChildren(h("label", {}, "Name", name), h("label", {}, "Prompt", words), h("p", { class: "small muted" }, "Write {something} where you want to fill in a word each time."),
      h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: () => list() }, "Back"), h("button", { class: "main", onclick: save }, "Save")));
    name.focus();
  }
  function list() {
    body.replaceChildren(h("p", {}, "What you ask often. Type / in the message box to use one."),
      ...rows.map((p) => h("div", { class: "setting" }, h("div", { class: "grow" }, h("b", {}, p.name), h("div", { class: "small muted clip" }, p.text)), h("button", { class: "icon quiet", title: "Change it", "aria-label": `Change ${p.name}`, onclick: () => edit(p) }, icon("pencil")),
        h("button", { class: "icon quiet", title: "Delete it", "aria-label": `Delete ${p.name}`, onclick: async () => { const done = await post("prompts", { do: "drop", id: p.id }); if (done) { rows = done.prompts; list(); } } }, icon("bin")))),
      h("div", { class: "row" }, h("button", { class: rows.length ? "" : "main", onclick: () => edit() }, icon("plus"), "New prompt"), h("span", { class: "grow" }), rows.length > 0 && h("button", { onclick: () => sheet.close() }, "Done")));
  }
  if (text) edit({ text }); else list();
}

/** The list over a message box. put(text): takes its place in the box. Answers { node, key }: key(event) says whether it used the key. */
export function slash(input, put) {
  const node = h("div", { class: "menu-list slash", role: "listbox", "aria-label": "Saved prompts", hidden: true });
  let found = [], at = 0, asked = false;
  const close = () => { node.hidden = true; asked = false; };
  function use(p) {
    close(); put(p.text);
    const blank = /\{[^{}\n]{1,40}\}/.exec(p.text); input.focus();
    if (blank) input.setSelectionRange(blank.index, blank.index + blank[0].length);
  }
  function draw() {
    const words = input.value;
    if (!/^\/[^\n/]{0,60}$/.test(words)) return close();
    if (!asked) { asked = true; load().then(draw); }
    found = matching(rows, words.slice(1)); at = Math.min(at, Math.max(0, found.length - 1));
    if (!found.length && words.length > 1) { node.hidden = true; return undefined; }
    node.replaceChildren(...found.slice(0, 30).map((p, i) => h("button", { role: "option", "aria-selected": String(i === at), class: i === at ? "now" : "", onmousedown: (event) => event.preventDefault(), onclick: () => use(p) }, h("span", { class: "menu-name" }, p.name), h("span", { class: "menu-about clip" }, p.text))),
      h("button", { onmousedown: (event) => event.preventDefault(), onclick: () => { close(); put(""); promptSheet(); } }, h("span", { class: "menu-name" }, found.length ? "Change the list" : "Save your first prompt"), !found.length && h("span", { class: "menu-about" }, "For what you ask often. Then type / to use it")));
    node.hidden = false;
    node.querySelector(".now")?.scrollIntoView({ block: "nearest" });
    return undefined;
  }
  input.addEventListener("input", () => { at = 0; draw(); });
  input.addEventListener("blur", () => setTimeout(() => { if (!node.contains(document.activeElement)) close(); }, 150));
  return { node, key(event) {
    if (node.hidden || event.isComposing) return false;
    if (event.key === "Escape") { close(); event.preventDefault(); event.stopPropagation(); return true; }
    if ((event.key === "ArrowDown" || event.key === "ArrowUp") && found.length) { at = (at + (event.key === "ArrowDown" ? 1 : found.length - 1)) % found.length; draw(); event.preventDefault(); return true; }
    if ((event.key === "Enter" || event.key === "Tab") && found.length) { use(found[at]); event.preventDefault(); return true; }
    return false;
  } };
}
