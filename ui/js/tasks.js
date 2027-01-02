// Planned tasks, beside our own agent: what a model does by itself at a set time, and what came of it.
import { ago, h, icon, onFrame, plural } from "./util.js";
import { get, on, post, simple, state } from "./state.js";
import { markdown } from "./markdown.js";
import { showSheet } from "./sheets.js";
import { swap } from "./motion.js";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], EVERY = [0, 1, 2, 3, 4, 5, 6];
const IDEAS = [
  { name: "Morning news", about: "The main news, each morning", prompt: "Find the most important news of today. Give the five biggest stories, each with one sentence and its address.", uses: ["search"], when: { kind: "days", time: "07:30", days: EVERY }, tell: "always" },
  { name: "Watch a page", about: "Tells you when something on it changes", prompt: "Open https://example.com and look at … Tell me what changed since last time.", uses: ["browse"], when: { kind: "every", minutes: 180 }, tell: "news" },
  { name: "Price log", about: "Notes a price each day in a file", prompt: "Open https://example.com and find the price of … Add a line with the date and the price to prices.csv. Tell me when it is lower than before.", uses: ["browse", "files"], when: { kind: "days", time: "12:00", days: EVERY }, tell: "news" },
  { name: "Reminder", about: "Only a message, without a model", prompt: "Stand up and stretch.", uses: [], when: { kind: "every", minutes: 60 }, tell: "always", model: "" },
];
const two = (n) => String(n).padStart(2, "0"), local = (seconds) => { const d = new Date(seconds * 1000); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}T${two(d.getHours())}:${two(d.getMinutes())}`; };
const moment = (seconds) => new Date(seconds * 1000).toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
function said(when) {
  if (when.kind === "once") return `Once, ${moment(when.at)}`;
  if (when.kind === "every") return when.minutes % 1440 === 0 ? (when.minutes === 1440 ? "Every 24 hours" : `Every ${when.minutes / 1440} days`) : when.minutes % 60 === 0 ? (when.minutes === 60 ? "Every hour" : `Every ${when.minutes / 60} hours`) : `Every ${when.minutes} minutes`;
  if (when.kind === "month") return `Day ${when.day} of each month at ${when.time}`;
  const key = when.days.join("");
  return `${key === "0123456" ? "Every day" : key === "01234" ? "Weekdays" : key === "56" ? "Weekends" : when.days.map((d) => DAYS[d]).join(", ")} at ${when.time}`;
}
const STATES = { done: ["Done", "good"], same: ["Nothing new", ""], failed: ["Did not work", "bad"], stopped: ["Stopped", "warn"], running: ["Running", "live"] };

let refresh = null, open = "", had = null;      // had: what was there last time, so that nothing pops in
on("warm", async () => { if (!simple() && !had) try { had ||= await get("tasks"); } catch { /* it is asked again when it is opened */ } });
on("tasks", (message) => refresh?.(message));

export function tasks() {
  const page = h("section", { class: "claw tasks" });
  let view = had, line = null;
  async function look() {
    try { view = had = await get("tasks"); } catch (error) { return page.replaceChildren(h("div", { class: "line warn" }, icon("alert"), error.message)); }
    draw();
  }
  const soon = onFrame(look), act = (path, body) => async (event) => { const b = event.currentTarget; b.disabled = true; await post(path, body); b.disabled = false; look(); };

  function result(run, latest) {
    const [name, tone] = STATES[run.state] || STATES.failed;
    return h("details", { class: "task-run", open: latest }, h("summary", {}, h("span", { class: `pill ${tone}` }, name), h("span", { class: "faint small" }, moment(run.start), run.end ? ` · ${Math.max(1, Math.round(run.end - run.start))} s` : "")),
      run.text && h("div", { class: "prose" }, run.state === "done" ? markdown(run.text) : h("div", { class: "break" }, run.text)),
      run.steps.length > 0 && h("details", { class: "small" }, h("summary", {}, `What it did, ${plural(run.steps.length, "step")}`), h("ol", { class: "muted" }, run.steps.map((s) => h("li", { class: s.ok ? "" : "bad-text" }, s.what)))));
  }

  function card(task) {
    const running = view.now === task.id, last = task.runs.at(-1), wide = open === task.id, late = !running && (task.again || (task.on && task.next && task.next * 1000 < Date.now()));
    const status = running ? h("span", { class: "typing small" }, view.status || "Starting") : h("span", { class: "faint small" }, late ? "Waits until nothing else is running" : task.on ? `Next ${moment(task.next)}` : "Off");
    if (running) line = status;
    return h("article", { class: "task", "data-id": task.id },
      h("div", { class: "row" }, h("button", { class: "task-name grow", "aria-expanded": String(wide), onclick: () => { open = wide ? "" : task.id; draw(); } }, h("b", { class: "clip" }, task.name), h("span", { class: "muted small" }, said(task.when))),
        last && last.state !== "running" && h("span", { class: `pill ${STATES[last.state][1]}`, title: ago(last.start) }, STATES[last.state][0]),
        h("input", { type: "checkbox", role: "switch", class: "switch", checked: task.on, "aria-label": `${task.name} on`, onchange: (event) => act("task-switch", { id: task.id, on: event.currentTarget.checked })(event) })),
      h("div", { class: "row" }, h("span", { class: "grow" }, status), running ? h("button", { class: "small", onclick: act("task-stop", {}) }, icon("stop"), "Stop") : h("button", { class: "small", disabled: Boolean(view.now), onclick: act("task-run", { id: task.id }) }, icon("play"), "Run now")),
      wide && h("div", { class: "task-more" }, h("div", { class: "break muted small" }, task.prompt),
        h("div", { class: "row wrap" }, h("button", { class: "small", disabled: running, onclick: () => form(task) }, icon("pencil"), "Change"), task.uses.includes("files") && h("button", { class: "small", onclick: act("task-files", { id: task.id }) }, icon("file"), "Its folder"),
          h("button", { class: "quiet small", disabled: running, onclick: (event) => { const b = event.currentTarget; if (b.dataset.sure) return act("task-delete", { id: task.id })({ currentTarget: b }); b.dataset.sure = "1"; b.textContent = "Delete it? Press again"; } }, "Delete")),
        task.runs.some((r) => r.state !== "running") ? [...task.runs].reverse().filter((r) => r.state !== "running").map((r, i) => result(r, i === 0)) : h("div", { class: "faint small" }, "It has not run yet.")));
  }

  function draw() {
    line = null;
    const none = !view.tasks.length;
    swap(page, [
      h("div", { class: "row wrap" }, h("h1", { class: "grow" }, "Planned tasks"), !none && h("button", { class: "main", onclick: () => form() }, icon("plus"), "New task")),
      h("p", { class: "muted" }, "A model does something for you at a set time, and tells you what came of it."),
      ...[...view.tasks].sort((a, b) => (b.on - a.on) || ((a.next || 0) - (b.next || 0))).map(card),
      h("h3", {}, none ? "Start with one of these" : "Ideas"),
      h("div", { class: "task-ideas" }, IDEAS.map((idea) => h("button", { onclick: () => form(null, idea) }, h("b", {}, idea.name), h("span", { class: "muted small" }, idea.about))), none && h("button", { onclick: () => form() }, h("b", {}, "Something else"), h("span", { class: "muted small" }, "Write it yourself"))),
      h("label", { class: "row" }, h("input", { type: "checkbox", role: "switch", class: "switch", checked: state.settings.background, onchange: (event) => post("settings", { background: event.currentTarget.checked }) }),
        h("span", {}, "Keep running after I close the window ", h("span", { class: "faint small" }, "Without this, tasks run only while Curlicue is open. One that was missed runs once when you open it again."))),
      h("p", { class: "faint small" }, "Tasks wait until nothing else has used a model for a minute, and make room as soon as you start something. The computer must be awake."),
    ].filter(Boolean));
  }

  function form(task, idea) {
    const from = task || idea || {}, able = [...view.models].filter((m) => m.tools).sort((a, b) => (b.score ?? -1) - (a.score ?? -1))[0] || view.models[0];      // the best at using tools, if they were tested
    let when = structuredClone(from.when || { kind: "days", time: "08:00", days: EVERY }), model = from.model ?? able?.key ?? "", tell = from.tell || "always";
    const uses = new Set(from.uses || ["search"]);
    const name = h("input", { type: "text", value: from.name || "", placeholder: "Morning news", maxlength: 80 }), prompt = h("textarea", { rows: 5, placeholder: "What should it do? Name pages, places and files as exactly as you can." }, from.prompt || "");
    prompt.value = from.prompt || "";
    const times = h("div", { class: "task-when" }), may = h("div", { class: "task-may" }), think = h("input", { type: "checkbox", role: "switch", class: "switch", checked: Boolean(from.think) });
    const segments = (label, list, value, pick) => h("div", { class: "segments", role: "group", "aria-label": label }, list.map(([k, text]) => h("button", { type: "button", "aria-pressed": String(k === value()), onclick: (event) => { pick(k); for (const b of event.currentTarget.parentNode.children) b.setAttribute("aria-pressed", String(b === event.currentTarget)); } }, text)));
    function drawWhen() {
      const time = () => h("input", { type: "time", value: when.time, "aria-label": "Time", required: true, onchange: (e) => { when.time = e.currentTarget.value; } });
      const kinds = segments("When", [["days", "On days"], ["every", "Every …"], ["month", "Each month"], ["once", "Once"]], () => when.kind, (kind) => {
        when = kind === "days" ? { kind, time: when.time || "08:00", days: when.days || EVERY } : kind === "every" ? { kind, minutes: 60 } : kind === "month" ? { kind, time: when.time || "08:00", day: 1 } : { kind, at: Math.ceil(Date.now() / 3600000) * 3600 }; drawWhen(); });
      const unit = when.kind === "every" ? (when.minutes % 1440 === 0 ? 1440 : when.minutes % 60 === 0 ? 60 : 1) : 0;
      times.replaceChildren(kinds, h("div", { class: "row wrap" }, when.kind === "days" ? [h("div", { class: "segments task-days", role: "group", "aria-label": "Days" }, DAYS.map((d, i) => h("button", { type: "button", "aria-pressed": String(when.days.includes(i)), onclick: () => { when.days = when.days.includes(i) ? when.days.filter((x) => x !== i) : [...when.days, i].sort(); drawWhen(); } }, d))), time()]
        : when.kind === "every" ? [h("input", { type: "number", min: 1, max: 999, value: when.minutes / unit, "aria-label": "How many", oninput: (e) => { when.minutes = Math.round(Number(e.currentTarget.value) * Number(e.currentTarget.nextSibling.value)); } }), h("select", { "aria-label": "Unit", onchange: (e) => { when.minutes = Math.round(Number(e.currentTarget.previousSibling.value) * Number(e.currentTarget.value)); } }, [[1, "minutes"], [60, "hours"], [1440, "days"]].map(([v, t]) => h("option", { value: v, selected: v === unit }, t)))]
        : when.kind === "month" ? [h("span", {}, "Day"), h("input", { type: "number", min: 1, max: 31, value: when.day, "aria-label": "Day of the month", oninput: (e) => { when.day = Number(e.currentTarget.value); } }), time()]
        : h("input", { type: "datetime-local", value: local(when.at), "aria-label": "Day and time", onchange: (e) => { when.at = new Date(e.currentTarget.value).getTime() / 1000; } })));
    }
    function drawMay() {
      const chosen = view.models.find((m) => m.key === model);
      if (!chosen) return may.replaceChildren(h("div", { class: "faint small" }, "Only a message at the set time. No model is loaded."));
      const row = (key, title, about, off) => h("label", { class: "row" }, h("input", { type: "checkbox", role: "switch", class: "switch", checked: uses.has(key) && !off, disabled: Boolean(off), onchange: (e) => { e.currentTarget.checked ? uses.add(key) : uses.delete(key); if (key === "act" && uses.has("act")) uses.add("browse"); if (key === "browse" && !uses.has("browse")) uses.delete("act"); drawMay(); } }), h("span", {}, title, " ", h("span", { class: "faint small" }, about)));
      const links = view.links.filter((l) => l.ready), online = uses.has("search") || uses.has("browse"), linked = links.some((l) => uses.has(l.key));
      may.replaceChildren(...[!chosen.tools && h("div", { class: "line warn small" }, icon("alert"), "This model cannot use tools. It can only write."), ...view.groups.map((g) => row(g.key, g.name, g.about, !chosen.tools)),
        ...links.map((l) => row(l.key, l.name, l.tools ? `Connector, ${plural(l.tools, "tool")} that you always allow` : "Set a tool to always allowed under Connectors first", !chosen.tools || !l.tools)),
        uses.has("act") && h("div", { class: "line warn small" }, icon("alert"), "Nobody checks what it presses. It has no sign-ins, and never fills in passwords or cards."),
        online && linked && h("div", { class: "line warn small" }, icon("alert"), "With the web and a connector together, a bad page could try to get at what the connector shows. Use only pages that you trust.")].filter(Boolean));
    }
    const pickModel = h("select", { onchange: () => { model = pickModel.value; drawMay(); } }, view.models.map((m) => h("option", { value: m.key, selected: m.key === model }, m.score == null ? m.name : `${m.name} · ${m.score} of 100 with tools`)), h("option", { value: "", selected: !model }, "No model, only a reminder"));
    const save = h("button", { class: "main", type: "submit" }, task ? "Save" : "Plan it");
    const sheet = showSheet(task ? "Change the task" : "New task", h("form", { class: "task-form", onsubmit: async (event) => {
      event.preventDefault(); save.disabled = true;
      const made = await post("task-save", { id: task?.id, name: name.value, prompt: prompt.value, when, model, think: think.checked, uses: [...uses], tell });
      save.disabled = false; if (made) { open = made.id; sheet.close(); look(); }
    } }, h("label", {}, "Name", name), h("label", {}, "What it does", prompt), h("div", { class: "task-part" }, h("b", {}, "When"), times), h("label", {}, "Model", pickModel), h("div", { class: "task-part" }, h("b", {}, "It may use"), may),
    h("label", { class: "row" }, think, h("span", {}, "Think before answering ", h("span", { class: "faint small" }, "slower, better at hard tasks"))),
    h("div", { class: "task-part" }, h("b", {}, "Notify me"), segments("Notify me", [["always", "Always"], ["news", "Only if there is something new"], ["never", "Never"]], () => tell, (k) => { tell = k; })), h("div", { class: "row" }, save)), true);
    drawWhen(); drawMay();
  }
  refresh = (message) => { if (!page.isConnected) { refresh = null; return; } if (message.status !== undefined && line) line.textContent = message.status || "Starting"; if (message.changed) soon(); };
  if (view) draw();
  look();
  return page;
}
