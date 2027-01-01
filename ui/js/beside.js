// The answers of several models to the same question, next to each other.
import { h } from "./util.js";
import { simple } from "./state.js";
import { markdown } from "./markdown.js";
import { showSheet } from "./sheets.js";

/** e: an answer with its others. question: what was asked. models: who could answer as well. use(n): that answer counts from now on. ask(key): this model answers too. */
export function besideSheet({ e, question, models, use, ask }) {
  const { others = [], at = 0, ...own } = e, all = [...others.slice(0, at), ...(own.text ? [own] : []), ...others.slice(at)], now = own.text ? at : -1, had = new Set(all.map((a) => a.model)), fresh = models.filter((m) => m.ready && !m.only);
  const asks = fresh.length > 0 && h("div", { class: "beside-more" }, h("span", { class: "muted small" }, all.length > 1 ? "Ask another one:" : "Who should answer as well?"), fresh.sort((a, b) => had.has(a.name) - had.has(b.name)).map((m) => h("button", { class: "chip", onclick: () => { sheet.close(); ask(m.key); } }, m.name, had.has(m.name) && h("span", { class: "faint" }, " again"))));
  const sheet = showSheet(all.length > 1 ? "Side by side" : "Compare with another model", [
    question && h("p", { class: "muted break beside-question" }, question.length > 300 ? `${question.slice(0, 300)}…` : question),
    h("div", { class: "beside", tabindex: "0", role: "group", "aria-label": "Answers" }, all.map((a, n) => h("section", { class: n === now ? "on" : "" },
      h("div", { class: "row" }, h("b", { class: "grow break" }, a.model || "An answer"), n === now ? h("span", { class: "pill good" }, "In the chat") : h("button", { class: "small", onclick: () => { sheet.close(); use(n); } }, "Use this one")),
      h("p", { class: "faint small num" }, [`${a.text.trim().split(/\s+/).length} words`, !simple() && a.speed && `${a.speed} tokens/s`, a.edited && "edited by you"].filter(Boolean).join(" · ")),
      h("div", { class: "prose" }, markdown(a.text))))),
    asks], true);
  return sheet;
}
