// Settings, Python environments and other full-size boxes.
import { h, icon, size, toast } from "./util.js";
import { get, on, post, state, simple } from "./state.js";
import { persistencePicker } from "./home.js";
import { welcome } from "./welcome.js";

const holder = document.getElementById("sheet");
export function showSheet(title, content, wide = false) {
  const close = () => { holder.hidden = true; holder.replaceChildren(); };
  const box = h("div", { class: `sheet ${wide ? "wide" : ""}`, role: "dialog", "aria-modal": "true", "aria-label": title }, h("div", { class: "row" }, h("h2", { class: "grow" }, title), h("button", { class: "icon quiet", "aria-label": "Close", onclick: close }, icon("cross"))), ...[content].flat().filter(Boolean));
  holder.replaceChildren(box);
  holder.hidden = false;
  holder.onclick = (event) => event.target === holder && close();
  box.querySelector("button, input")?.focus({ preventScroll: true });
  return { close, box };
}

export function addStepSheet() {
  const title = h("input", { type: "text", placeholder: "Sound effects" }), goal = h("textarea", { rows: 4, placeholder: "Play a short sound when the snake eats, and another when the game ends." });
  const sheet = showSheet("Add a step", [h("label", {}, "Name", title), h("label", {}, "What should it do?", goal), h("p", { class: "faint small" }, "It goes at the end of the plan. Click it on the map to set its files and checks."),
    h("div", { class: "row" }, h("button", { class: "main", onclick: async () => { if (await post("add-step", { title: title.value, goal: goal.value })) sheet.close(); } }, "Add step"))]);
  title.focus();
}

export function settingsSheet() {
  const s = state.settings;
  const row = (title, about, control) => h("div", { class: "setting" }, h("div", {}, h("b", {}, title), h("div", { class: "muted small" }, about)), control);
  const toggle = (key, title, about) => row(title, about, h("input", { type: "checkbox", role: "switch", class: "switch", checked: s[key], "aria-label": title, onchange: (e) => post("settings", { [key]: e.target.checked }) }));
  const number = (key, title, about, options) => row(title, about, h("select", { "aria-label": title, vars: { width: "130px" }, onchange: (e) => post("settings", { [key]: Number(e.target.value) }) }, options.map(([value, name]) => h("option", { value, selected: value === s[key] }, name))));
  const folders = h("div"), path = h("input", { type: "text", placeholder: "C:\\path\\to\\folder" }), mode = h("select", { vars: { width: "150px" } }, h("option", { value: "read" }, "Read only"), h("option", { value: "edit" }, "Read and change"));
  const save = async (projects) => { if (await post("settings", { projects })) { state.settings.projects = projects; drawFolders(); return true; } return false; };
  function drawFolders() {
    folders.replaceChildren(...state.settings.projects.map((p, i) => h("div", { class: "row" }, icon("file"), h("span", { class: "grow mono clip", title: p.path }, p.path), h("span", { class: "pill" }, p.mode === "edit" ? "Read and change" : "Read only"), h("button", { class: "icon quiet", "aria-label": "Remove", onclick: () => save(state.settings.projects.filter((_, n) => n !== i)) }, icon("bin")))));
  }
  drawFolders();
  const persistence = persistencePicker(state.job?.persistence || s.persistence, (value) => { post("settings", { persistence: value }); if (state.job) post("persistence", { value }); });
  const version = h("div", { class: "muted small" }, "Looking which version this is…"), look = h("button", { onclick: async () => { look.disabled = true; version.textContent = "Looking for a new version…"; const now = await post("update-check"); look.disabled = false; if (now) tellVersion(now); } }, "Look now");
  const SAID = { current: "This is the newest.", ready: "A new version is ready. It is installed when you open the app again.", none: "No version is published online yet.", off: "This copy cannot update itself." };
  function tellVersion(now) { look.hidden = !now.possible; version.textContent = [`Version ${now.number}${now.version ? ` of ${now.version}` : ""}.`, now.problem || SAID[now.possible ? now.state : "off"]].filter(Boolean).join(" "); }
  get("update").then(tellVersion).catch(() => {});
  const syncState = h("div", { class: "muted small" }), tellSync = () => { syncState.textContent = syncWords(); };
  tellSync();
  watching = tellSync;
  const all = !simple();
  showSheet("Settings", [
    row("Simple view", "Only what most people need. Without it you also get Agent, tests and all settings", h("input", { type: "checkbox", role: "switch", class: "switch", checked: !all, "aria-label": "Simple view", onchange: async (e) => { const on = e.target.checked; if (await post("settings", { simple: on })) { state.settings.simple = on; settingsSheet(); } } })),
    row("Sync", syncState, h("button", { onclick: syncSheet }, state.sync?.address ? "Change" : "Set up")),
    state.phone?.possible && row("Phone", state.phone.on ? "On. Chat from your phone" : "Chat with the models of this PC from your phone", h("button", { onclick: async () => (await import("./phone.js")).phoneSheet() }, state.phone.on ? "Open" : "Set up")),
    all && row("Connectors", "Tools of other services and programs, for Chat (MCP)", h("button", { onclick: async () => (await import("./connectors.js")).connectorSheet() }, "Open")),
    row("New versions", version, look),
    row("What is new", "What the last versions brought", h("button", { onclick: async () => (await import("./news.js")).newsSheet() }, "Read")),
    row("Tour", "What is where, in a minute", h("button", { onclick: () => welcome() }, "Show me")),
    toggle("updates", "Look for new versions by itself", "Now and then, online. A new version is tried out first and installed when you open the app."),
    all && row("Persistence", "How many times a step is tried before it is given up", persistence),
    toggle("toys", "Toys while you wait", "A chat shows a toy while the model works. Off, the squirrel draws itself."),
    toggle("thinking", "Let models think", "Better plans and fixes, but slower"),
    all && toggle("web", "Web access", "Models may search and read web pages. Scripts they write never get internet access."),
    all && toggle("notes", "Leave notes in projects", "Short descriptions in the scripts, and a map and a change log in the agent-notes folder. They help the next change."),
    all && number("step_seconds", "Time limit for a script", "Longer runs are stopped", [[30, "30 seconds"], [60, "1 minute"], [120, "2 minutes"], [300, "5 minutes"]]),
    all && number("memory_mb", "Memory limit for a script", "Bigger ones are stopped", [[1024, "1 GB"], [2048, "2 GB"], [3072, "3 GB"]]),
    all && h("div", { class: "setting", vars: { display: "grid" } }, h("div", {}, h("b", {}, "Other folders"), h("div", { class: "muted small" }, "The project folder is always allowed. Add others here. Everything else on your computer is off limits. Changes apply to the next job.")), folders,
      h("div", { class: "row" }, path, mode, h("button", { onclick: async () => { if (path.value.trim() && (await save([...state.settings.projects, { path: path.value.trim(), mode: mode.value }]))) path.value = ""; } }, "Add"))),
  ].filter(Boolean));
}

let watching = null;
on("sync", () => watching?.());
function syncWords() {
  const s = state.sync || {};
  if (!s.address) return "Off. It keeps chats and pictures the same on all your computers.";
  const ago = Math.round((Date.now() / 1000 - s.last) / 60);
  return s.problem || (s.state === "working" ? "Syncing…" : s.last ? `Everything is synced. Last looked ${ago < 1 ? "just now" : ago < 90 ? `${ago} min ago` : "a while ago"}.` : "It starts by itself.");
}

/** Sync goes through a private repository of the user's own. */
export function syncSheet() {
  const on = Boolean(state.sync?.address), words = h("div", { class: "muted small" }), address = h("input", { type: "text", placeholder: "https://github.com/you/your-data", "aria-label": "Address of your repository", autocomplete: "off", spellcheck: "false" });
  const act = (path, body, done) => async (event) => { const button = event.currentTarget; button.disabled = true; const answer = await post(path, body?.() ?? {}); button.disabled = false; if (answer) { const now = await get("sync").catch(() => null); if (now) state.sync = now; done?.(); syncSheet(); } };
  watching = () => { words.textContent = syncWords(); };
  watching();
  showSheet("Sync", on ? [
    h("p", {}, h("b", { class: "break" }, state.sync.address)), words, state.sync.detail && h("details", {}, h("summary", { class: "small faint" }, "What the program said"), h("p", { class: "mono small break muted" }, state.sync.detail)), h("p", { class: "muted small" }, `Chats, pictures, memory, your instructions, and what this computer can do with its models. Never private mode, the agent's jobs or these settings. This computer is called ${state.sync.name}. The sign beside each chat shows whether it is synced. Press it to keep that chat on this computer only.`),
    h("div", { class: "row wrap" }, h("button", { class: "main", onclick: act("sync-now") }, icon("again"), "Sync now"), h("button", { title: "Old versions and deleted chats stay in the history of a repository. This removes them there", onclick: act("sync-forget", null, () => toast("The history is clean.")) }, "Clean up the cloud history"), h("button", { class: "danger", title: "Nothing is deleted, here or there", onclick: act("sync-off") }, "Stop syncing here")),
  ] : [
    h("p", { class: "muted" }, "Your chats and pictures go through a private git repository of your own, so there is no account to make here. Make an empty private one, on github.com for example, and paste its address. Do the same on your other computer."), address, words,
    h("p", { class: "faint small" }, "Whoever runs the site of the repository could read what is in it. Private mode is never synced."), h("div", { class: "row" }, h("button", { class: "main", onclick: act("sync-connect", () => ({ address: address.value }), () => toast("Connected.")) }, "Connect"), h("span", { class: "faint small" }, "A window may ask you to sign in.")),
  ]);
}

export async function environmentSheet() {
  let data;
  try { data = await get("packs"); } catch (error) { return toast(error.message); }
  const chosen = new Set(), about = h("p", { class: "muted" }), name = h("input", { type: "text", placeholder: "A name, such as Games" });
  const chosenPacks = () => data.packs.filter((p) => chosen.has(p.name));
  const check = h("button", { onclick: async () => { check.disabled = true; about.textContent = "Looking up the sizes online. This downloads no packages."; const found = await post("measure-packs", { packs: [...chosen] }); if (found) about.textContent = `${found.files.length} packages, ${size(found.bytes)} to download. ${data.disk_free} GB of disk is free.`; else about.textContent = ""; download.disabled = !found; check.disabled = false; } }, "Check the size");
  const download = h("button", { disabled: true, onclick: async () => { if (await post("download-packs", { packs: [...chosen] })) { about.textContent = "Downloading. You can close this box."; download.disabled = true; } } }, "Download");
  const make = h("button", { class: "main", onclick: async () => { make.disabled = true; about.textContent = "Making the environment. This can take a minute."; const done = await post("environment", { name: name.value, packs: [...chosen] }); make.disabled = false; about.textContent = ""; if (done) { state.environments = done.environments; environmentSheet(); toast("The environment is ready."); } } }, "Make environment");
  const update = () => { const picked = chosenPacks(), missing = picked.filter((p) => !p.ready); check.hidden = download.hidden = !missing.length; download.disabled = true; make.disabled = missing.length > 0; about.textContent = missing.length ? `Not downloaded yet: ${missing.map((p) => p.name).join(", ")}. This is the only part that needs internet.` : picked.length ? "Everything chosen is on this computer." : "Choose packs, or none for a plain environment."; };
  const packs = h("div", { class: "packs" }, data.packs.map((p) => h("label", { class: "pack" }, h("input", { type: "checkbox", onchange: (e) => { if (e.target.checked) chosen.add(p.name); else chosen.delete(p.name); update(); } }), h("span", { class: "row" }, h("b", { class: "grow" }, p.name), p.ready && h("span", { class: "pill good" }, "On this computer")), h("span"), h("span", { class: "small muted" }, p.packages.join(", ")))));
  update();
  showSheet("Python environments", [data.environments.length > 0 && h("div", {}, h("h3", {}, "Yours"), data.environments.map((e) => h("p", {}, h("b", {}, e.name), h("span", { class: "muted" }, e.packages.length ? `: ${e.packages.join(", ")}` : ": no extra packages")))), h("h3", {}, "New environment"), packs, about, h("div", { class: "row" }, name, check, download, make)], true);
}
on("download", (m) => toast(m.state === "done" ? "The packages are downloaded." : m.state === "failed" ? `The download failed: ${m.error}` : "Downloading…"));
