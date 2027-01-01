// The right column: model stage, gauges, queue and assumptions.
import { gigabytes, h, icon, onFrame, svg, toast } from "./util.js";
import { on, post, state } from "./state.js";
import { modelChoices, WHO } from "./home.js";
import { picker } from "./menu.js";
import { BUSY, modelTag, PHASE, ROLE } from "./words.js";

function stage() {
  const top = h("div", { class: "stage-top" }), thoughts = h("div", { class: "words" }), words = h("div", { class: "words" });
  const thinking = h("div", { class: "speech thought", hidden: true }, h("details", { open: true }, h("summary", {}, "Thinking"), thoughts)), reply = h("div", { class: "speech", hidden: true }, words);
  const drawText = onFrame(() => {
    for (const [box, node, text] of [[thinking, thoughts, state.stream.thinking], [reply, words, state.stream.reply]]) {
      box.hidden = !text;
      const atEnd = node.scrollHeight - node.scrollTop - node.clientHeight < 40;
      node.textContent = text.slice(-6000);
      if (atEnd || !node.scrollTop) node.scrollTop = node.scrollHeight;
    }
    const live = BUSY.includes(state.job?.state);
    thoughts.classList.toggle("typing", live && !state.stream.reply);
    words.classList.toggle("typing", live);
  });
  const drawTop = onFrame(() => {
    const m = state.latest.model || { state: "empty" }, work = state.latest["working-on"], speed = state.latest.speed, busy = BUSY.includes(state.job?.state);
    const name = m.model && state.models[m.model]?.name;
    const rows = [];
    if (m.state === "loading") rows.push(modelTag(m.model, name, "stage-name"), h("div", { class: "muted small" }, m.progress ? `Loading, ${Math.round(m.progress * 100)}%${m.left ? `, about ${Math.ceil(m.left)} s left` : ""}` : "Waiting for free memory"), h("div", { class: "bar", vars: { "--part": m.progress || 0.02 } }, h("i")));
    else if (m.state === "finishing") rows.push(modelTag(m.model, name, "stage-name"), h("div", { class: "muted small" }, "All steps done, putting it together")); else if (m.state === "drawing") rows.push(modelTag(m.model, name, "stage-name"), h("div", { class: "muted small" }, `Drawing, step ${m.step} of ${m.steps}, ${m.seconds} s`), h("div", { class: "bar", vars: { "--part": m.step / m.steps } }, h("i")));
    else if (m.state === "ready") {
      rows.push(modelTag(m.model, name, "stage-name"), h("div", { class: "muted small" }, busy && work ? (work.model === m.model ? `Now ${ROLE[work.role] || work.role}` : "Changing model") : "Loaded, doing nothing"));
      if (speed?.context) rows.push(h("div", { class: "gauge" }, h("div", { class: "top" }, h("span", { class: "muted" }, "Context used"), h("span", { class: "num" }, `${speed.context_used.toLocaleString()} of ${speed.context.toLocaleString()}`)), h("div", { class: "bar", vars: { "--part": Math.min(1, speed.context_used / speed.context) } }, h("i"))));
    } else rows.push(h("div", { class: "stage-name" }, m.state === "unloading" ? "Unloading" : "No model loaded"), h("div", { class: "muted small" }, busy ? "Running tests or changing model" : "A model loads when a job needs it"));
    top.replaceChildren(...rows);
  });
  drawTop(); drawText();
  Object.assign(side, { drawTop, drawText });
  return h("div", { class: "stage" }, top, thinking, reply);
}

function gauge(label, used, total, limits, note) {
  const part = used / total, level = part >= limits[1] ? 2 : part >= limits[0] ? 1 : 0;
  return h("div", { class: "gauge", title: note }, h("div", { class: "top" }, h("span", {}, label), h("span", { class: "num muted" }, `${gigabytes(used)} of ${gigabytes(total)}`, level ? h("span", { class: "state", vars: { color: "" } }, level === 2 ? ", nearly full" : ", getting full") : "")),
    h("div", { class: "bar", role: "meter", "aria-label": label, "aria-valuenow": Math.round(part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": Math.min(1, part), "--tone": ["var(--good)", "var(--warn)", "var(--bad)"][level] } }, h("i")));
}

// Tokens per second for the latest replies. One series, so the heading names it.
function speedChart() {
  const box = h("div", { class: "speed" });
  const draw = onFrame(() => {
    const data = state.speeds.slice(-60);
    if (data.length < 2) return box.replaceChildren(h("p", { class: "faint small" }, "Shows up after a few replies. A falling line usually means the computer is hot."));
    const most = Math.max(...data.map((d) => d.speed)) * 1.15, X = (i) => (i / (data.length - 1)) * 300, Y = (v) => 56 - (v / most) * 52;
    const cross = svg("line", { class: "cross", y1: 0, y2: 56, visibility: "hidden" }), tip = h("div", { class: "tip", hidden: true });
    const picture = svg("svg", { viewBox: "0 0 300 58", preserveAspectRatio: "none", role: "img", "aria-label": `Speed of the last ${data.length} replies, latest ${data.at(-1).speed} tokens a second` },
      svg("line", { class: "axis", x1: 0, x2: 300, y1: 56, y2: 56 }), svg("path", { class: "trace", d: data.map((d, i) => `${i ? "L" : "M"}${X(i).toFixed(1)} ${Y(d.speed).toFixed(1)}`).join("") }), cross);
    picture.addEventListener("pointermove", (event) => {
      const area = picture.getBoundingClientRect(), i = Math.max(0, Math.min(data.length - 1, Math.round(((event.clientX - area.left) / area.width) * (data.length - 1))));
      cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i)); cross.setAttribute("visibility", "visible");
      tip.hidden = false;
      tip.textContent = `${data[i].speed} tokens a second`;
      tip.style.left = `${Math.max(24, Math.min(76, (X(i) / 300) * 100))}%`;
    });
    picture.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); tip.hidden = true; });
    box.replaceChildren(picture, tip);
  });
  side.drawSpeed = draw;
  draw();
  return box;
}

function assumptions(list) {
  const items = state.job?.assumptions || [];
  list.replaceChildren(...(items.length ? items.map((a, index) => {
    const row = h("div", { class: "assumption" }, h("span", { class: "grow break", title: a.question || "" }, a.text), h("button", { class: "icon quiet", "aria-label": "Change this", title: "Change this", onclick: () => {
      const input = h("textarea", { value: a.text, rows: 2 });
      row.replaceChildren(h("div", { class: "grow" }, input, h("div", { class: "row" }, h("button", { onclick: () => post("assumption", { index, text: input.value }) }, "Save"), h("button", { class: "quiet", onclick: () => assumptions(list) }, "Cancel"))));
      input.focus();
    } }, icon("pencil")));
    return row;
  }) : [h("p", { class: "faint small" }, "Things decided without asking you will be listed here.")]));
}

/** Who does what in this job. It can be changed while the job runs. */
function castBox() {
  const box = h("div", { class: "cast cast-side", role: "group", "aria-label": "Models for this job" }); let drawn = "";
  side.drawCast = () => {
    const now = Object.fromEntries(Object.keys(WHO).map((role) => [role, state.models[state.job?.models?.[role]] ? state.job.models[role] : state.roles?.[role]])), options = modelChoices(), key = JSON.stringify([now, options]);
    if (key === drawn) return; drawn = key;
    box.replaceChildren(...Object.entries(WHO).map(([role, [name, about]]) => h("div", { class: "cast-one", title: about }, h("span", { class: "small faint" }, name), picker({ label: name, value: now[role], options, down: true,
      pick: async (which) => { if (which === now[role]) return; if (await post("job-models", { [role]: which })) toast(BUSY.includes(state.job?.state) ? "It takes over after the reply that is being written." : "It is used from now on."); } }))));
  };
  side.drawCast(); return box;
}

export function side() {
  const gauges = h("div", { class: "gauges" }), queue = h("ol", { class: "queue" }), decided = h("div"), now = h("span", { class: "small muted num" });
  side.drawGauges = onFrame(() => {
    const g = state.gauges;
    if (!g) return;
    const about = h("p", { class: "faint small" }, `${g.disk_free} GB of disk free. `, g.plugged_in ? "Plugged in." : `On battery${g.battery === null ? "" : `, ${g.battery}%`}. Long jobs run faster on mains power.`);
    gauges.replaceChildren(gauge("Memory", g.ram_total - g.ram_free, g.ram_total, [0.88, 0.95], "RAM in use by everything"), g.gpu_used !== null && g.gpu_total > 0 ? gauge("Graphics memory", g.gpu_used, g.gpu_total, [0.95, 0.99], g.gpu_own ? "The graphics card's own memory, where models run" : "The part of RAM that models run in") : "", gauge("Memory plus pagefile", g.commit_used, g.commit_total, [0.8, 0.92], "Everything Windows has promised to programs"), about);
  });
  side.drawNow = onFrame(() => { const s = state.latest.speed; now.textContent = s?.speed ? `${s.speed} tokens a second` : ""; });
  side.drawQueue = onFrame(() => {
    const rows = [];
    for (const item of state.queue.slice(0, 6)) {
      const name = state.models[item.model]?.name;
      if (item.swap) rows.push(h("li", { class: "swap" }, `then load ${name}`));
      rows.push(h("li", {}, h("span", { class: "clip" }, item.title), modelTag(item.model, name?.split(" ")[0], "small"), h("span", { class: "small" }, `${PHASE[item.phase]}, because ${item.why}`)));
    }
    queue.replaceChildren(...(rows.length ? rows : [h("p", { class: "faint small" }, state.job?.state === "working" ? "Nothing is waiting after this." : "Nothing is waiting.")]));
  });
  side.drawAssumptions = () => !decided.contains(document.activeElement) && assumptions(decided);
  const column = h("aside", { class: "column side" }, h("section", {}, h("h2", {}, "Model"), stage(), castBox()), h("section", {}, h("h2", {}, "Up next"), queue), h("section", {}, h("h2", {}, "Assumptions"), decided),
    h("section", {}, h("h2", {}, "Computer"), gauges), h("section", {}, h("h2", {}, "Speed", now), speedChart()));
  side.drawGauges(); side.drawNow(); side.drawQueue(); assumptions(decided);
  return column;
}
on("model", () => side.drawTop?.());
on("speed", (m) => { side.drawTop?.(); side.drawNow?.(); if (m.done) side.drawSpeed?.(); });
on("stream", () => side.drawText?.());
on("gauges", () => side.drawGauges?.());
on("queue", () => side.drawQueue?.());
on("job", () => { side.drawCast?.(); side.drawTop?.(); side.drawText?.(); side.drawQueue?.(); side.drawAssumptions?.(); });
