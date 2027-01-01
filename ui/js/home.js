// The start of the Agent section: what do you want to make? And the earlier jobs, in the sidebar.
import { ago, h, icon, toast } from "./util.js";
import { load, on, post, state, tell } from "./state.js";
import { JOB, OPEN } from "./words.js";
import { environmentSheet } from "./sheets.js";
import { picker } from "./menu.js";
import { line, occupied } from "./running.js";

const CHANGES = ["Fix a bug: ", "Add a dark mode", "Make the text bigger and easier to read", "Add a setting for the speed"];
const IDEAS = ["Make me a Snake game", "A web page that tests my reaction time", "A Python script that renames photos by date", "A colourful clock with a night mode"];
export const PERSISTENCE = { quick: ["Quick", "2 tries for each step"], normal: ["Normal", "5 tries for each step"], relentless: ["Relentless", "Keeps trying until you stop it"] };

export const WHO = { planner: ["Plans and checks", "Reads what you want, makes the plan and checks the work"], coder: ["Writes the code", "Writes the tests and the code"], second_coder: ["Helps when stuck", "Takes over when a step keeps failing"] };

export const modelChoices = () => Object.entries(state.models).filter(([, m]) => m.chat).map(([key, m]) => ({ key, name: m.name, about: m.ready ? m.about : "", off: m.ready ? "" : "Its file is not here" }));
/** Which model does what in the next job. The usual ones are picked already. Nothing outside the Agent section changes. */
function whoDoesWhat() {
  const box = h("div", { class: "cast", role: "group", "aria-label": "Models for this job" });
  const chosen = home.models = Object.fromEntries(Object.keys(WHO).map((key) => [key, state.models[home.models?.[key]] ? home.models[key] : state.roles?.[key]]));
  const draw = () => {
    const options = modelChoices();
    const other = Object.keys(WHO).some((key) => chosen[key] !== state.roles[key]);
    box.replaceChildren(...Object.entries(WHO).map(([key, [name, about]]) => h("div", { class: "cast-one", title: about }, h("span", { class: "small faint" }, name), picker({ label: name, value: chosen[key], options, down: true, pick: (which) => { chosen[key] = which; if (key === "second_coder") home.second = true; else if (!home.second) chosen.second_coder = chosen.planner; draw(); } }))),
      other ? h("div", { class: "row cast-keep" }, h("span", { class: "small muted" }, "For this job."), h("button", { type: "button", class: "small", onclick: async () => { const now = await post("agent-models", chosen); if (now) { state.roles = now.roles; toast("The Agent uses these from now on."); draw(); } } }, icon("check"), "Always use these"), h("button", { type: "button", class: "small quiet", onclick: () => { home.second = false; Object.assign(chosen, state.roles); draw(); } }, "Back to the usual")) : "");
  };
  draw();
  return box;
}

export function persistencePicker(value, change) {
  const box = h("div", { class: "segments", role: "group", "aria-label": "Persistence" });
  const draw = (now) => box.replaceChildren(...Object.entries(PERSISTENCE).map(([key, [name, about]]) => h("button", { type: "button", title: about, "aria-pressed": String(key === now), onclick: () => { draw(key); change(key); } }, name)));
  draw(value);
  return box;
}

export function home() {
  let persistence = state.settings.persistence;
  let changing = home.changing || false;
  const text = h("textarea", { "aria-label": "Your request", rows: 3, value: home.text || "", oninput: () => { home.text = text.value; } });
  const folder = h("input", { type: "text", value: home.folder || "", "aria-label": "Project folder" });
  const title = h("h1"), ideas = h("div", { class: "ideas" }), about = h("div", { class: "about-folder", "aria-live": "polite" });
  const kinds = h("div", { class: "segments", role: "group", "aria-label": "New or existing" });
  const browse = h("button", { type: "button", onclick: async () => { browse.disabled = true; const found = await post("browse"); browse.disabled = false; if (found?.folder) { folder.value = found.folder; look(); } } }, "Browse…");
  const known = [...new Set(state.jobs.filter((j) => ["finished", "failed", "closed"].includes(j.state)).map((j) => j.folder))].slice(0, 5);
  const recent = known.length > 0 && h("div", { class: "ideas" }, known.map((path) => h("button", { type: "button", title: path, onclick: () => { folder.value = path; look(); } }, icon("file"), path.split("\\").pop())));
  const place = h("div", { class: "place" }, h("div", { class: "row" }, folder, browse), recent, about);
  async function look() {
    const path = folder.value.trim();
    home.folder = path;
    about.replaceChildren();
    if (!changing || !path) return;
    const found = await post("check-folder", { folder: path, environment: environment.value });
    if (!found || path !== folder.value.trim()) return;
    const line = (sign, tone, words) => h("div", { class: `line ${tone}` }, icon(sign), h("span", { class: "break" }, words));
    about.replaceChildren(...[
      !found.exists ? line("alert", "warn", "There is no such folder yet. It would be made new.") : line("check", found.code ? "good" : "warn", `${found.words[0].toUpperCase()}${found.words.slice(1)}. ${found.tests ? `${found.tests} test file${found.tests === 1 ? "" : "s"}, run before and after the change.` : "No tests of its own."}`),
      found.notes && line("flag", "", "It has notes from an earlier job. They are read first."),
      found.missing?.length > 0 && line("alert", "warn", `Uses ${found.missing.join(", ")}, which this Python environment does not have. That code can be changed but not tested. Python packages, below, makes an environment with more.`),
      found.exists && line("back", "", "Your files are saved first, so you can undo everything from the timeline."),
    ].filter(Boolean));
  }
  folder.addEventListener("change", look);
  function draw() {
    home.changing = changing;
    title.textContent = changing ? "What shall we change?" : "What shall we make?";
    text.placeholder = changing ? "Describe what should be different…" : "Describe what you want to make…";
    folder.placeholder = changing ? "C:\\path\\to\\your\\project" : `A new folder in ${state.projectsFolder}`;
    place.hidden = !changing;
    ideas.replaceChildren(...(changing ? CHANGES : IDEAS).map((idea) => h("button", { type: "button", onclick: () => { text.value = home.text = idea; text.focus(); } }, idea)));
    surprise.hidden = changing;
    if (changing) cards.replaceChildren();
    kinds.replaceChildren(...[["Something new", false], ["Change a project", true]].map(([name, value]) => h("button", { type: "button", "aria-pressed": String(value === changing), onclick: () => { changing = value; draw(); look(); } }, name)));
  }
  const cards = h("div", { class: "surprises", "aria-live": "polite" });
  const surprise = h("button", { type: "button", class: "surprise", onclick: async () => {
    surprise.disabled = true;
    const found = await post("ideas", { skip: home.seen || [] });
    surprise.disabled = false;
    if (!found || changing) return;
    home.seen = [...(home.seen || []), ...found.ideas.map((i) => i.title)].slice(-20);
    cards.replaceChildren(...found.ideas.map((idea) => h("button", { type: "button", onclick: () => start(idea) }, h("span", { class: "pill" }, idea.kind), h("b", {}, idea.title), h("span", { class: "muted small" }, idea.request), h("span", { class: "go" }, "Make this", icon("send")))));
    surprise.lastChild.textContent = "Three more";
  } }, icon("spark"), h("span", {}, "Surprise me"));
  const environment = h("select", {}, h("option", { value: "" }, "Python with no extra packages"), state.environments.map((e) => h("option", { value: e.name }, e.name)));
  environment.addEventListener("change", look);
  const start = async (idea) => {
    if (changing && !folder.value.trim()) { toast("Choose the project folder first."); return folder.focus(); }
    const all = [button, ...cards.children];
    all.forEach((b) => { b.disabled = true; });
    const done = await post("start", idea ? { request: idea.request, folder: "", persistence, environment: idea.environment, models: home.models, wait: true } : { request: text.value, folder: changing ? folder.value : "", persistence, environment: environment.value, models: home.models, wait: true });
    all.forEach((b) => { b.disabled = false; });
    if (done) { home.folder = home.text = ""; home.changing = false; home.models = null; home.second = false; if (done.queued) toast("The job waits for its turn."); state.planning = false; await load(); }
  };
  const button = h("button", { class: "main", onclick: () => start() }), still = h("div", { class: "line small", hidden: true });
  if (!state.job) state.planning = false;
  /** Starts now, or waits for its turn: the button says which. */
  home.mark = () => {
    const job = state.job && OPEN.includes(state.job.state) ? state.job : null, waits = Boolean(job) || occupied();
    button.replaceChildren(waits ? "Queue it" : "Start", icon(waits ? "clock" : "send"));
    still.hidden = !waits;
    still.replaceChildren(icon("clock"), h("span", { class: "grow" }, job ? `“${job.title}” is still open. This one begins by itself when that is finished or closed.` : "Something else is running. This begins by itself when that is done."),
      state.job ? h("button", { type: "button", class: "small", onclick: () => { state.planning = false; tell("planning"); } }, "Back to it") : "");
  };
  home.mark();
  text.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); start(); } });
  setTimeout(() => text.focus(), 50);
  draw();
  look();
  const missing = Object.values(state.models).filter((m) => !m.ready).map((m) => m.name);
  return h("div", { class: "home" }, h("div", { class: "home-inner" },
    h("div", { class: "home-top" }, kinds, title),
    place,
    h("div", { class: "composer" }, text, h("div", { class: "row" }, persistencePicker(persistence, (v) => { persistence = v; }), h("span", { class: "grow" }), button)),
    still,
    !state.unlinked && whoDoesWhat(), line("agent"),
    h("div", { class: "idea-row" }, surprise, ideas), cards,
    missing.length > 0 && h("div", { class: "line warn" }, icon("alert"), state.unlinked || `Not downloaded yet: ${missing.join(", ")}.`),
    h("details", {}, h("summary", {}, "Python packages"), h("div", { class: "row wrap" }, h("div", { class: "grow" }, environment), h("button", { type: "button", onclick: environmentSheet }, icon("box"), "Make an environment"))),
    h("div", { class: "demo" }, h("div", { class: "grow" }, h("b", {}, state.jobs.length ? "Want to see it work?" : "New here?"), h("p", { class: "muted small" }, "The demo plays a scripted model through the real engine, sandbox and tests. It takes about two minutes and loads no AI model.")), h("button", { onclick: async () => { if (await post("demo")) load(); } }, icon("play"), "Watch a demo")),
  ));
}

on("running job", () => home.mark?.());

/** The jobs in the sidebar. close: ends the open one, for a new job. */
export function jobsSide(close) {
  const list = h("div", { class: "slot-list" }), tone = (job) => JOB[job.state]?.[1] || "";
  const draw = () => list.replaceChildren(h("button", { class: "new", onclick: () => { if (state.job && OPEN.includes(state.job.state) && !state.planning) { state.planning = true; return tell("planning"); } return state.job && !state.planning ? close() : document.querySelector(".home textarea")?.focus(); } }, icon("plus"), "New job"), h("h2", { class: "slot-title" }, "Earlier jobs"),
    ...(state.jobs.length ? state.jobs.map((job) => h("button", { class: "slot-row", title: `${job.title}\n${JOB[job.state]?.[0] || job.state}, ${ago(job.created)}`, "aria-current": job.id === state.job?.id ? "true" : null, onclick: async () => { if (job.id === state.job?.id) { if (state.planning) { state.planning = false; tell("planning"); } } else if (await post("open", { id: job.id })) { state.planning = false; load(); } } },
      h("i", { class: `live-dot still ${tone(job)}` }), h("span", { class: "grow clip" }, job.title), h("span", { class: "faint small num" }, ago(job.created)))) : [h("p", { class: "faint small" }, "Your jobs will be listed here.")]));
  jobsSide.draw = draw;
  draw();
  return list;
}
on("jobs job", () => jobsSide.draw?.());
