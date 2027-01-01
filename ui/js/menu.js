// A small menu to pick one thing from, with a line about each. Used for the models.
import { h, icon } from "./util.js";

let shut = () => {};
document.addEventListener("pointerdown", (event) => { if (!event.target.closest?.(".menu")) shut(); });

/** The models that did best here stand on top, each with its job, and apart from the others. */
export function bestFirst(options, picks = []) {
  const top = picks.map((p) => [p, options.find((o) => o.key === p.key && !o.off)]).filter(([, o]) => o), keys = new Set(top.map(([p]) => p.key));
  return top.length ? [...top.map(([p, o]) => ({ ...o, lead: p.jobs.join(" and ").replace(" and ", p.jobs.length > 2 ? ", " : " and "), group: picks.some((p) => p.mine?.length) ? "For each job" : "Best on this computer" })), ...options.filter((o) => !keys.has(o.key)).map((o) => ({ ...o, group: o.group || "Other models" }))] : options;
}

/** options: [{ key, name, lead, about, off, group }]. off is said instead of about, and makes it impossible to pick. */
export function picker({ label, value, options, pick, down = false, text }) {
  const chosen = options.find((o) => o.key === value);
  const button = h("button", { type: "button", class: "quiet pick", "aria-haspopup": "listbox", "aria-expanded": "false", "aria-label": `${label}: ${chosen?.name || "none"}`, title: chosen?.about }, (text ?? true) && h("span", { class: "clip" }, text || chosen?.name || `No ${label.toLowerCase()}`), icon("down2"));
  const list = h("div", { class: `menu-list ${down ? "down" : ""}`, role: "listbox", "aria-label": label, hidden: true });
  const close = (back) => { list.hidden = true; button.setAttribute("aria-expanded", "false"); if (shut === close) shut = () => {}; if (back === true) button.focus(); };
  const rows = () => [...list.querySelectorAll("button:not(:disabled)")];
  let group = "";
  for (const o of options) {
    if ((o.group || "") !== group) { group = o.group; list.append(h("div", { class: "menu-group" }, group)); }
    list.append(h("button", { type: "button", role: "option", "aria-selected": String(o.key === value), disabled: Boolean(o.off), onclick: () => { close(true); pick(o.key); } }, h("span", { class: "menu-name" }, o.lead && h("span", { class: "menu-job" }, `${o.lead} - `), o.name), h("span", { class: "menu-about" }, o.off || o.about), o.key === value && icon("check")));
  }
  if (!options.length) list.append(h("div", { class: "menu-group" }, "Nothing is linked yet."));
  button.addEventListener("click", () => {
    if (!list.hidden) return close();
    shut(); shut = close;
    list.style.maxHeight = "";
    const at = button.getBoundingClientRect(), free = (down ? innerHeight - at.bottom : at.top) - 20;      // never past the edge of the window
    if (free < Math.min(420, innerHeight * 0.6)) list.style.maxHeight = `${Math.max(140, free)}px`;
    list.hidden = false; button.setAttribute("aria-expanded", "true");
    (list.querySelector("[aria-selected=true]:not(:disabled)") || rows()[0])?.focus();
  });
  list.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.stopPropagation(); return close(true); }
    const by = { ArrowDown: 1, ArrowUp: -1 }[event.key], all = rows();
    if (!by || !all.length) return;
    event.preventDefault();
    all[(all.indexOf(document.activeElement) + by + all.length) % all.length].focus();
  });
  return h("div", { class: "menu" }, button, list);
}
