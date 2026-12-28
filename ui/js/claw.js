// OpenClaw, beside our own agent: install it, choose a model, start it, and open its window.
import { h, icon } from "./util.js";
import { get, on, post } from "./state.js";
import { waiting } from "./waiting.js";

const GOOD = 60;                                               // from this score on a model gets most of the work right
let refresh = null, shown = false, chosen = "", think = false, wait = null;
on("claw", (message) => refresh?.(message));

export function claw() {
  const page = h("section", { class: "claw" });
  let view = null, line = null, bar = null, again = 0;
  async function look() {
    try { view = await get("claw"); } catch (error) { return page.replaceChildren(h("div", { class: "line warn" }, icon("alert"), error.message)); }
    draw();
  }
  const act = (path, body = {}) => async (event) => { const button = event.currentTarget; button.disabled = true; await post(path, body); button.disabled = false; look(); };
  const twice = (words, sure, path) => h("button", { class: "quiet", onclick: (event) => { const b = event.currentTarget; if (b.dataset.sure) return act(path)({ currentTarget: b }); b.dataset.sure = "1"; b.textContent = sure; } }, words);
  const link = (text, address) => h("a", { href: address, target: "_blank", rel: "noreferrer" }, text);

  function draw() {
    const { state, version, models } = view, can = models.filter((m) => !m.no);
    if (!can.some((m) => m.key === chosen)) chosen = can.some((m) => m.key === view.model) ? view.model : [...can].sort((a, b) => (b.test?.score ?? -1) - (a.test?.score ?? -1))[0]?.key || "";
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
      const testing = view.testing, best = [...can].filter((m) => m.test).sort((a, b) => b.test.score - a.test.score || a.test.each - b.test.each)[0], fresh = can.filter((m) => !m.test), rank = (m) => (m.no ? -2 : m.test?.score ?? -1), sorted = [...models].sort((a, b) => rank(b) - rank(a) || (a.test?.each || 0) - (b.test?.each || 0)), tried = can.filter((m) => m.test).length;
      const words = (m) => m.no || [m.test ? `${m.test.right} of ${m.test.of} jobs right · ${m.test.each} s each · ${m.test.speed} tokens a second` : "Not tested yet", `${Math.round(m.context / 1024)}k context`, m.sees && (m.test?.sees === false ? "missed the test picture" : "sees pictures")].filter(Boolean).join(" · ");
      parts.push(h("div", { class: "row wrap" }, h("h3", { class: "grow" }, "Model"), testing ? h("button", { class: "small", onclick: act("claw-stop") }, icon("stop"), "Stop the test") : can.length > 0 && h("button", { class: "small", onclick: act("claw-test", { keys: (fresh.length ? fresh : can).map((m) => m.key) }) }, icon("flask"), fresh.length && fresh.length < can.length ? "Test the new ones" : can.length > 1 ? "Test them all" : "Test it")),
        testing && h("div", { class: "claw-testing" }, line = h("div", { class: "small typing" }, `${testing.name}: ${testing.doing}`), bar = h("div", { class: "bar", vars: { "--part": testing.part, "--tone": "var(--accent)" } }, h("i"))),
        h("div", { class: "claw-models", role: "group", "aria-label": "Model" }, sorted.map((m) => h("button", { disabled: Boolean(m.no), "aria-pressed": String(m.key === chosen), onclick: () => { chosen = m.key; draw(); } }, h("span", { class: "grow" }, h("b", {}, m.name), h("span", { class: "faint small block" }, words(m))), m === best && tried > 1 && m.test.score >= GOOD && h("span", { class: "pill good" }, "Best here"), m.test && h("span", { class: "claw-score", title: "Score of 100. Hard jobs count more" }, h("b", { class: "num" }, m.test.score), h("i", { vars: { "--part": m.test.score / 100, "--tone": `var(--${m.test.score >= GOOD ? "good" : m.test.score >= 40 ? "warn" : "bad"})` } }))))),
        best && !fresh.length && best.test.score < GOOD && h("div", { class: "line warn small" }, icon("alert"), "None of these is reliable at this kind of work. Give it small tasks and check what it did, or try a stronger model."),
        chosen && models.find((m) => m.key === chosen)?.test && result(models.find((m) => m.key === chosen)),
        h("p", { class: "faint small" }, "The test gives a model 16 jobs on a made-up computer, from easy to hard, and looks at how it left things. Hard jobs count three times as much. It takes 5 to 20 minutes for each model. Using tools reliably matters most, then a long context and speed. Seeing pictures is only needed for screenshots and photos: files and web pages reach it as text."),
        !models.length && h("div", { class: "empty" }, "Add a model under Models first."),
        h("label", { class: "row" }, h("input", { type: "checkbox", role: "switch", class: "switch", checked: think, onchange: (event) => { think = event.currentTarget.checked; } }), h("span", {}, "Think before answering ", h("span", { class: "faint small" }, "slower, better at hard tasks"))),
        h("div", { class: "row wrap" }, h("button", { class: "main", disabled: !chosen || Boolean(view.testing), onclick: () => act("claw-start", { model: chosen, think })({ currentTarget: page.querySelector("button.main") }) }, icon("play"), "Start"), h("button", { onclick: act("claw-files") }, icon("file"), "Its folder"),
          view.newer && h("button", { onclick: act("claw-install") }, icon("again"), `Change to version ${view.offered}`), twice("Remove", "Remove the program? Press again", "claw-remove")));
    }
    parts.push(h("div", { class: "line warn" }, icon("shield"), h("span", {}, "OpenClaw is not in Curlicue's sandbox: it runs with your own rights. It starts with careful settings: it works in its own folder and asks before new commands. Read what it asks before you allow it.")),
      h("p", { class: "faint small" }, "OpenClaw is free software (MIT licence) by the OpenClaw Foundation. Curlicue is not made by them. ", link("openclaw.ai", "https://openclaw.ai"), " · ", link("Its guide", "https://docs.openclaw.ai"), version && ` · version ${version}`));
    page.replaceChildren(...parts.filter(Boolean));
  }
  const result = ({ key, name, test: t }) => h("details", { class: "small", open: shown, ontoggle: (event) => { shown = event.currentTarget.open; } }, h("summary", {}, `What ${name} could do`), h("ul", { class: "claw-jobs" }, t.jobs.map((j) => h("li", { class: j.ok ? "" : "bad-text" }, icon(j.ok ? "check" : "cross"), h("span", { class: "grow" }, j.name), h("span", { class: "faint" }, ["", "Easy", "Medium", "Hard"][j.points])))), h("p", { class: "faint" }, `The first message takes about ${Math.round(t.first)} s, because it reads long instructions first.`), !view.testing && h("button", { class: "small", onclick: act("claw-test", { keys: [key] }) }, icon("again"), "Test it again"));
  function told(words) { if (line) line.replaceChildren(words && h("span", { class: "typing small muted" }, words)); }
  refresh = (message) => {
    if (!page.isConnected) { refresh = null; return; }
    if (message.state === "installing" && view?.state === "installing" && !message.problem) { view.told = message.told; return wait?.update("claw", { phase: "loading", title: message.told, part: 0 }); }
    if (message.testing && view?.testing && bar?.isConnected) { line.textContent = `${message.testing.name}: ${message.testing.doing}`; bar.style.setProperty("--part", message.testing.part); return; }
    if (message.state) { clearTimeout(again); again = setTimeout(look, 60); return; }
    if (message.working !== undefined || message.note) told(message.note || (message.working ? "Answering" : ""));
  };
  look();
  return page;
}
