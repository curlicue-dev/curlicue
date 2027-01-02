// The Tools button in Chat: a menu with a switch for each. What is off is never mentioned to the model.
import { within } from "./menu.js";
import { h, icon } from "./util.js";

const SIGNS = { pages: "page", recipes: "pot", study: "brain", charts: "chart", sums: "sums", lists: "choose", maps: "place", code: "play" };
/** Something to try, for each tool. */
export const EXAMPLES = { pages: ["A one-page site for a small bakery", "A game where I catch falling stars", "A stopwatch with laps"], recipes: ["A quick dinner with eggs and rice"], study: ["Quiz me on the planets", "Flash cards for 15 French verbs"], charts: ["Draw the average rain per month in Sydney"], sums: ["Work out what a road trip costs"], lists: ["A packing list for a weekend of camping"], maps: ["Show me five things to see in Rome on a map"], code: ["Write Python that simulates 10,000 dice rolls"] };

/** One menu that stays on the page: update() changes what is different in it, so nothing flashes or scrolls back while you switch several. */
export function toolMenu(connect) {
  let on = [], change = () => {}, made = "", rows = new Map();
  const count = h("span"), button = h("button", { type: "button", "aria-haspopup": "menu", "aria-expanded": "false" }, icon("tools"), count);
  const items = h("div", { role: "presentation" }), about = h("div", { class: "menu-group" }), list = h("div", { class: "menu-list", role: "menu", "aria-label": "Tools", hidden: true }, items, about);
  if (connect) list.append(h("div", { class: "menu-group" }, h("button", { type: "button", class: "quiet small", onclick: () => { set(false); connect(); } }, icon("plug"), "Connectors")));
  const node = h("div", { class: "menu tools-menu" }, button, list);
  const outside = (event) => { if (!node.contains(event.target)) set(false); };
  function set(to, back) {
    if (list.hidden === !to) return;
    list.hidden = !to; if (to) within(list, button); button.setAttribute("aria-expanded", String(to));
    if (to) { document.addEventListener("pointerdown", outside); list.querySelector("button")?.focus(); }
    else { document.removeEventListener("pointerdown", outside); if (back) button.focus(); }
  }
  button.addEventListener("click", () => set(list.hidden, true));
  list.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.stopPropagation(); return set(false, true); }
    const by = { ArrowDown: 1, ArrowUp: -1 }[event.key], all = [...rows.values()];
    if (by) { event.preventDefault(); all[(all.indexOf(document.activeElement) + by + all.length) % all.length].focus(); }
  });
  /** all: [{key, name, about, cost}], now: the keys that are on, then(keys): called when one is switched. */
  function update(all, now, then) {
    [on, change] = [now, then];
    const key = JSON.stringify(all.map((t) => [t.key, t.name, t.about]));
    if (key !== made) {
      made = key;
      rows = new Map(all.map((t) => [t.key, h("button", { type: "button", role: "menuitemcheckbox", class: "tool-row", "data-key": t.key, onclick: () => change(on.includes(t.key) ? on.filter((k) => k !== t.key) : [...on, t.key]) }, icon(t.sign || SIGNS[t.key] || "spark"), h("span", { class: "menu-name" }, t.name), h("span", { class: "switch" }), h("span", { class: "menu-about" }, t.about))]));
      items.replaceChildren(...rows.values());
    }
    for (const [k, row] of rows) row.setAttribute("aria-checked", String(on.includes(k)));
    const mine = all.filter((t) => on.includes(t.key)), cost = mine.reduce((sum, t) => sum + t.cost, 0);
    button.className = `think ${mine.length ? "on" : "quiet"}`;
    button.title = mine.length ? `On: ${mine.map((t) => t.name).join(", ")}` : "Pages, recipes, charts and more. All off, so the model hears nothing about them";
    count.textContent = mine.length ? `Tools ${mine.length}` : "Tools";
    about.textContent = mine.length ? `These take about ${cost.toLocaleString("en")} tokens of every chat while they are on.` : "Everything is off. The model is only told about what you switch on.";
    return node;
  }
  return { node, update };
}
