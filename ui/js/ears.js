// The microphone, before there is anything that understands speech: what it needs, and the download.
import { h, icon, toast } from "./util.js";
import { on, post, tell } from "./state.js";
import { showSheet } from "./sheets.js";

let doing = null, problem = "", body = null, sheet = null;
on("ears", (message) => {
  const was = doing; ({ doing, problem } = message); draw();
  if (!was || doing || problem) return;
  if (body?.isConnected) sheet.close();
  tell("ears-here"); toast("The microphone is ready. Press it and talk.");
});
function draw() {
  if (!body?.isConnected) return;
  body.replaceChildren(...[
    h("p", {}, "Press the microphone, talk, and your words are written into the box. For that Curlicue needs a small speech program and its model."),
    h("p", { class: "muted" }, "It is fetched once, from GitHub and Hugging Face. After that your voice is turned into text on this PC, and the recording is deleted straight away. It understands English."),
    problem && h("div", { class: "line warn small" }, icon("alert"), problem),
    doing ? [h("div", { class: "bar", role: "progressbar", "aria-label": doing.doing, "aria-valuenow": Math.round(doing.part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": doing.part } }, h("i")),
      h("div", { class: "row" }, h("span", { class: "grow small faint" }, "You can close this and go on. The microphone tells you when it is ready."), h("button", { class: "small", onclick: () => post("ears", { do: "stop" }) }, icon("stop"), "Stop"))]
      : h("div", { class: "row" }, h("button", { class: "main", onclick: async () => { if (await post("ears", { do: "get" })) { problem = ""; } } }, icon("down"), "Get it, 200 MB")),
  ].flat().filter(Boolean));
}
export function getEars() { body = h("div", { class: "ears" }); sheet = showSheet("Talk instead of typing", [body]); draw(); }
