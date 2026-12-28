// OpenClaw, beside our own agent: install it, choose a model, start it, and open its window.
import { h, icon } from "./util.js";
import { get, on, post } from "./state.js";
import { waiting } from "./waiting.js";

let refresh = null, chosen = "", think = false, wait = null;
on("claw", (message) => refresh?.(message));

export function claw() {
  const page = h("section", { class: "claw" });
  let view = null, line = null, again = 0;
  async function look() {
    try { view = await get("claw"); } catch (error) { return page.replaceChildren(h("div", { class: "line warn" }, icon("alert"), error.message)); }
    draw();
  }
  const act = (path, body = {}) => async (event) => { const button = event.currentTarget; button.disabled = true; await post(path, body); button.disabled = false; look(); };
  const twice = (words, sure, path) => h("button", { class: "quiet", onclick: (event) => { const b = event.currentTarget; if (b.dataset.sure) return act(path)({ currentTarget: b }); b.dataset.sure = "1"; b.textContent = sure; } }, words);
  const link = (text, address) => h("a", { href: address, target: "_blank", rel: "noreferrer" }, text);

  function draw() {
    const { state, version, models } = view, can = models.filter((m) => !m.no);
    if (!can.some((m) => m.key === chosen)) chosen = can.some((m) => m.key === view.model) ? view.model : can[0]?.key || "";
    line = null;
    const parts = [h("h1", {}, "OpenClaw"), h("p", { class: "muted" }, "An assistant that keeps working on its own: it reads and writes files, runs commands and remembers what you told it. Here it uses the models on this computer.")];
    if (view.problem) parts.push(h("div", { class: "line warn" }, icon("alert"), h("span", { class: "break" }, view.problem)));
    if (state === "installing") {
      wait ||= waiting({ small: true });
      wait.update("claw", { phase: "loading", title: view.told, part: 0 });
      parts.push(wait.node, h("div", { class: "row" }, h("button", { onclick: act("claw-stop") }, "Stop")));
    } else if (!version) {
      parts.push(
        h("ul", { class: "muted" }, h("li", {}, "About 250 MB to download, and 0.7 GB on the drive. It takes 2 to 5 minutes."), h("li", {}, "It comes from its makers through npm, with Node.js from nodejs.org. Both stay in one folder, and nothing is added to Windows.")),
        h("div", { class: "row" }, h("button", { class: "main", onclick: act("claw-install") }, icon("down"), "Install OpenClaw")));
    } else if (state === "running" || state === "starting") {
      line = h("span", { class: "grow" });
      parts.push(h("div", { class: "row wrap" }, h("span", { class: `pill ${state === "running" ? "good" : "live"}` }, state === "running" ? "Running" : "Starting"), h("span", { class: "muted" }, models.find((m) => m.key === view.model)?.name), line),
        h("div", { class: "row wrap" }, h("button", { class: "main", disabled: state !== "running", onclick: act("claw-open") }, "Open OpenClaw"), h("button", { onclick: act("claw-files") }, icon("file"), "Its folder"), h("button", { onclick: act("claw-stop") }, icon("stop"), "Stop")),
        h("p", { class: "muted small" }, "It takes turns with Chat and Image, because one model fits in memory at a time. It stops when you close Curlicue."));
      told(view.working ? "Answering" : "");
    } else {
      parts.push(h("h3", {}, "Model"), h("div", { class: "claw-models", role: "group", "aria-label": "Model" }, models.map((m) => h("button", { disabled: Boolean(m.no), "aria-pressed": String(m.key === chosen), onclick: () => { chosen = m.key; draw(); } }, h("span", { class: "grow" }, m.name), h("span", { class: "faint small" }, m.no)))),
        !models.length && h("div", { class: "empty" }, "Add a model under Models first."),
        h("label", { class: "row" }, h("input", { type: "checkbox", role: "switch", class: "switch", checked: think, onchange: (event) => { think = event.currentTarget.checked; } }), h("span", {}, "Think before answering ", h("span", { class: "faint small" }, "slower, better at hard tasks"))),
        h("div", { class: "row wrap" }, h("button", { class: "main", disabled: !chosen, onclick: () => act("claw-start", { model: chosen, think })({ currentTarget: page.querySelector("button.main") }) }, icon("play"), "Start"), h("button", { onclick: act("claw-files") }, icon("file"), "Its folder"),
          view.newer && h("button", { onclick: act("claw-install") }, icon("again"), `Change to version ${view.offered}`), twice("Remove", "Remove the program? Press again", "claw-remove")));
    }
    parts.push(h("div", { class: "line warn" }, icon("shield"), h("span", {}, "OpenClaw is not in Curlicue's sandbox: it runs with your own rights. It starts with careful settings: it works in its own folder and asks before new commands. Read what it asks before you allow it.")),
      h("p", { class: "faint small" }, "OpenClaw is free software (MIT licence) by the OpenClaw Foundation. Curlicue is not made by them. ", link("openclaw.ai", "https://openclaw.ai"), " · ", link("Its guide", "https://docs.openclaw.ai"), version && ` · version ${version}`));
    page.replaceChildren(...parts.filter(Boolean));
  }
  function told(words) { if (line) line.replaceChildren(words && h("span", { class: "typing small muted" }, words)); }
  refresh = (message) => {
    if (!page.isConnected) { refresh = null; return; }
    if (message.state === "installing" && view?.state === "installing" && !message.problem) { view.told = message.told; return wait?.update("claw", { phase: "loading", title: message.told, part: 0 }); }
    if (message.state) { clearTimeout(again); again = setTimeout(look, 60); return; }
    if (message.working !== undefined || message.note) told(message.note || (message.working ? "Answering" : ""));
  };
  look();
  return page;
}
