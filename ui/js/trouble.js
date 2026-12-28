// What went wrong, in plain words, with a button that helps. The words of the program itself are there for who wants them, folded away.
import { h, icon } from "./util.js";
import { post, tell } from "./state.js";

const HELP = {
  models: [["box", "Choose another model"], () => tell("go", { to: "models", text: "" })],
  open: [["again", "Open Curlicue again"], () => post("open-again")],
};

/** what: { note, help, detail } as the app sends it. again: does the same once more, or null when that is not possible here. */
export function trouble({ note, help = [], detail = "" }, again = null) {
  if (!note) return null;
  if (!help.length) return h("div", { class: "faint small" }, note);
  const buttons = help.map((name) => (name === "again" ? again && [["again", "Try again"], again] : HELP[name])).filter(Boolean);
  return h("div", { class: "line warn trouble", role: "alert" }, icon("alert"), h("div", { class: "grow" }, h("p", { class: "break" }, note),
    buttons.length > 0 && h("div", { class: "row wrap" }, buttons.map(([[sign, name], act]) => h("button", { class: "small", onclick: act }, icon(sign), name))),
    h("button", { class: "quiet small", title: "For whoever helps you. You read it first, and nothing is sent", onclick: async () => (await import("./sheets.js")).reportSheet() }, "Write a report"),
    detail && h("details", {}, h("summary", { class: "small faint" }, "What the program said"), h("p", { class: "mono small break muted" }, detail))));
}
