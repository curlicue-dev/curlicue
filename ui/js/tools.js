// The Tools button in Chat: a menu with a switch for each. What is off is never mentioned to the model.
import { h, icon } from "./util.js";

const SIGNS = { pages: "page", recipes: "pot", study: "brain", charts: "chart", sums: "sums", lists: "choose", code: "play" };
/** Something to try, for each tool. */
export const EXAMPLES = { pages: ["A one-page site for a small bakery", "A game where I catch falling stars", "A stopwatch with laps"], recipes: ["A quick dinner with eggs and rice"], study: ["Quiz me on the planets", "Flash cards for 15 French verbs"], charts: ["Draw the average rain per month in Sydney"], sums: ["Work out what a road trip costs"], lists: ["A packing list for a weekend of camping"], code: ["Write Python that simulates 10,000 dice rolls"] };
let open = false, focused = "", shut = () => {};
document.addEventListener("pointerdown", (event) => { if (open && !event.target.closest?.(".tools-menu")) shut(); });

/** all: [{key, name, about, cost}], on: the keys that are on, change(keys). It stays open while you switch several. */
export function toolMenu(all, on, change) {
  const mine = all.filter((t) => on.includes(t.key)), cost = mine.reduce((sum, t) => sum + t.cost, 0);
  const button = h("button", { type: "button", class: `think ${mine.length ? "on" : "quiet"}`, "aria-haspopup": "menu", "aria-expanded": String(open), title: mine.length ? `On: ${mine.map((t) => t.name).join(", ")}` : "Pages, recipes, charts and more. All off, so the model hears nothing about them" }, icon("tools"), mine.length ? `Tools ${mine.length}` : "Tools");
  const flip = (key) => { focused = key; change(on.includes(key) ? on.filter((k) => k !== key) : [...on, key]); };
  const list = h("div", { class: "menu-list", role: "menu", "aria-label": "Tools", hidden: !open }, all.map((t) => h("button", { type: "button", role: "menuitemcheckbox", class: "tool-row", "data-key": t.key, "aria-checked": String(on.includes(t.key)), onclick: () => flip(t.key) }, icon(SIGNS[t.key] || "spark"), h("span", { class: "menu-name" }, t.name), h("span", { class: "switch" }), h("span", { class: "menu-about" }, t.about))),
    h("div", { class: "menu-group" }, mine.length ? `These take about ${cost.toLocaleString("en")} tokens of every chat while they are on.` : "Everything is off. The model is only told about what you switch on."));
  const set = (to, back) => { open = to; list.hidden = !to; button.setAttribute("aria-expanded", String(to)); if (to) list.querySelector("button")?.focus(); else if (back) button.focus(); };
  shut = () => set(false);
  button.addEventListener("click", () => set(!open, true));
  list.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.stopPropagation(); return set(false, true); }
    const by = { ArrowDown: 1, ArrowUp: -1 }[event.key], rows = [...list.querySelectorAll("button")];
    if (by) { event.preventDefault(); rows[(rows.indexOf(document.activeElement) + by + rows.length) % rows.length].focus(); }
  });
  if (open) setTimeout(() => list.querySelector(`[data-key="${focused}"]`)?.focus());
  return h("div", { class: "menu tools-menu" }, button, list);
}
