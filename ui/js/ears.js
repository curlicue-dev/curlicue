// The microphone and the voice, before what they need is here: what that is, and the download.
import { h, icon, toast } from "./util.js";
import { on, post, tell } from "./state.js";
import { showSheet } from "./sheets.js";

/** kind: the name of its messages and of its address. Answers what opens the sheet. */
function offer(kind, { title, what, how, meanwhile, get, ready }) {
  let doing = null, problem = "", body = null, sheet = null, next = null, also = "";      // next: what somebody wanted to do when this was missing
  on(kind, (message) => {
    const was = doing; ({ doing, problem } = message); draw();
    if (!was || doing || problem) return;
    const go = next, watched = body?.isConnected; next = null;
    if (watched) sheet.close();
    tell(`${kind}-here`); if (go && watched) go(); else toast(ready);
  });
  function draw() {
    if (!body?.isConnected) return;
    body.replaceChildren(...[
      h("p", {}, what), also && h("p", {}, also), h("p", { class: "muted" }, how),
      problem && h("div", { class: "line warn small" }, icon("alert"), problem),
      doing ? [h("div", { class: "bar", role: "progressbar", "aria-label": doing.doing, "aria-valuenow": Math.round(doing.part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": doing.part } }, h("i")),
        h("div", { class: "row" }, h("span", { class: "grow small faint" }, `You can close this and go on. ${meanwhile}`), h("button", { class: "small", onclick: () => post(kind, { do: "stop" }) }, icon("stop"), "Stop"))]
        : h("div", { class: "row" }, h("button", { class: "main", onclick: async () => { if (await post(kind, { do: "get" })) { problem = ""; } } }, icon("down"), get)),
    ].flat().filter(Boolean));
  }
  return async (then = null, more = "") => {
    const now = await post(kind, { do: "look" }); if (!now) return;
    if (now.ready && !now.doing) { tell(`${kind}-here`); if (then) then(); else toast(ready); return; }      // it came while this page was open
    ({ doing, problem } = now); next = then; also = more; body = h("div", { class: `fetching ${kind}` }); sheet = showSheet(title, [body]); draw();
  };
}

export const getEars = offer("ears", { title: "Talk instead of typing", what: "Press the microphone, talk, and your words are written into the box. For that Curlicue needs a small speech program and its model.",
  how: "It is fetched once, from GitHub and Hugging Face. After that your voice is turned into text on this PC, and the recording is deleted straight away. It understands English.",
  meanwhile: "The microphone tells you when it is ready.", get: "Get it, 200 MB", ready: "The microphone is ready. Press it and talk." });
export const getVoice = offer("mouth", { title: "Let it read to you", what: "Curlicue can read answers aloud with a natural voice, while it is still writing them. For that it needs a voice, and a small program that speaks with it.",
  how: "It is fetched once, from GitHub and the Python package index. After that the voice is made on this PC, and nothing of it is saved or sent.",
  meanwhile: "Curlicue tells you when it is ready.", get: "Get it, 150 MB", ready: "The voice is ready." });
