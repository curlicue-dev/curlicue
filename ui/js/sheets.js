// Settings, Python environments and other full-size boxes.
import { h, icon, size, toast } from "./util.js";
import { get, on, post, slips, state, simple } from "./state.js";
import { copy } from "./markdown.js";
import { persistencePicker } from "./home.js";
import { welcome } from "./welcome.js";

const holder = document.getElementById("sheet");
export function showSheet(title, content, wide = false, corner = null) {
  const close = () => { holder.hidden = true; holder.replaceChildren(); };
  const box = h("div", { class: `sheet ${wide ? "wide" : ""}`, role: "dialog", "aria-modal": "true", "aria-label": title }, h("div", { class: "row" }, h("h2", { class: "grow" }, title), corner, h("button", { class: "icon quiet", "aria-label": "Close", onclick: close }, icon("cross"))), ...[content].flat().filter(Boolean));
  holder.replaceChildren(box);
  holder.hidden = false;
  holder.onclick = (event) => { if (event.target === holder) close(); };      // with braces: an answer of false would cancel every press in the sheet
  box.querySelector("button, input")?.focus({ preventScroll: true });
  return { close, box };
}

/** Once, when Search is switched on for the first time: this one tool is not private. */
export function searchNote() {
  if (state.settings.search_told) return;
  state.settings.search_told = true; post("settings", { search_told: true });
  const sheet = showSheet("Just so you know", [h("p", {}, "Search is not private. A few search words go to a search service on the internet. It sees them and your internet address, and may keep them."),
    h("p", { class: "muted" }, "The rest of your chat stays on this PC. For something private, leave Search off."), h("div", { class: "row" }, h("button", { class: "main", onclick: () => sheet.close() }, "Got it"))]);
  sheet.box.querySelector("button.main").focus({ preventScroll: true });
}

export function addStepSheet() {
  const title = h("input", { type: "text", placeholder: "Sound effects" }), goal = h("textarea", { rows: 4, placeholder: "Play a short sound when the snake eats, and another when the game ends." });
  const sheet = showSheet("Add a step", [h("label", {}, "Name", title), h("label", {}, "What should it do?", goal), h("p", { class: "faint small" }, "It goes at the end of the plan. Click it on the map to set its files and checks."),
    h("div", { class: "row" }, h("button", { class: "main", onclick: async () => { if (await post("add-step", { title: title.value, goal: goal.value })) sheet.close(); } }, "Add step"))]);
  title.focus();
}

/** Simple or Advanced. show() marks the one that is on. */
export function viewPicker(pick) {
  const node = h("div", { class: "segments views", role: "group", "aria-label": "How much Curlicue shows" }, [[true, "Simple", "Only what most people need"], [false, "Advanced", "Also Agent, tests, all numbers and all settings"]].map(([on, name, about]) => h("button", { class: "small", title: about, "data-simple": String(on), onclick: () => on !== simple() && pick(on) }, name)));
  const show = () => { for (const b of node.children) b.setAttribute("aria-pressed", (b.dataset.simple === "true") === simple()); }; show();
  return { node, show };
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
  const copilot = h("div", { hidden: true }), tellCopilot = (k) => {
    copilot.hidden = !k.there;
    copilot.replaceChildren(row("Copilot key", k.taken ? "Another program uses this shortcut, so the key can't open Curlicue just now" : k.restart ? "Restart Windows once, then the key opens Curlicue" : k.on ? "If your keyboard has one, it opens Curlicue while Curlicue is running. Switch this off before you remove Curlicue"
      : "If your keyboard has one, it can open Curlicue instead. Windows asks for permission, and it works after a restart", h("input", { type: "checkbox", role: "switch", class: "switch", checked: k.on, "aria-label": "Copilot key", onchange: async (e) => { e.target.disabled = true; tellCopilot(await post("copilot", { on: e.target.checked }) || k); } })));
  };
  get("copilot").then(tellCopilot).catch(() => {});
  const syncState = h("div", { class: "muted small" }), tellSync = () => { syncState.textContent = syncWords(); };
  tellSync();
  watching = tellSync;
  const all = !simple(), thinks = toggle("thinking", "Let models think", "Better answers to hard questions, but slower"), known = [
    row("New versions", version, look),
    row("What is new", "What the last versions brought", h("button", { onclick: async () => (await import("./news.js")).newsSheet() }, "Read")),
    row("Tour", "What is where, in a minute", h("button", { onclick: () => welcome() }, "Show me")),
    row("Something not working?", "Write a report. You read it first, and it is only sent if you press Send", h("button", { onclick: () => reportSheet() }, "Write one")),
    row("Chats from elsewhere", "Bring your chats from ChatGPT, Claude, Open WebUI and others here", h("button", { onclick: () => bringSheet() }, "Bring them in")),
    row("Uninstall", "Take Curlicue off this computer. You choose what goes with it", h("button", { class: "danger", onclick: () => uninstallSheet() }, "Uninstall…")),
    toggle("updates", "Look for new versions by itself", "Now and then, online. A new version is tried out first and installed when you open the app.")];
  showSheet("Settings", [
    row("How much Curlicue shows", all ? "Everything: Agent, tests, all numbers and all settings" : "Only what most people need. Advanced brings Agent, tests and all settings", viewPicker(async (on) => { if (await post("settings", { simple: on })) { state.settings.simple = on; settingsSheet(); } }).node),
    row("Sync", syncState, h("button", { onclick: () => syncSheet() }, state.sync?.address ? "Change" : "Set up")),
    state.phone?.possible && row("Phone", state.phone.on ? "On. Chat from your phone" : "Chat with the models of this PC from your phone", h("button", { onclick: async () => (await import("./phone.js")).phoneSheet() }, state.phone.on ? "Open" : "Set up")),
    all && row("Connectors", "Tools of other services and programs, for Chat (MCP)", h("button", { onclick: async () => (await import("./connectors.js")).connectorSheet() }, "Open")),
    all && row("For other programs", "Let programs on this PC use your models, such as an editor or a notes app", h("button", { onclick: () => lendSheet() }, "Open")),
    all && known,
    toggle("anywhere", "Ask from any program", "Mark text anywhere, hold Ctrl and press C twice, quickly. It opens here, and you say what to do with it. Nothing is read on a single copy."),
    copilot,
    all && row("Persistence", "How many times a step is tried before it is given up", persistence),
    toggle("toys", "Toys while you wait", "A chat shows a toy while the model works. Off, the squirrel draws itself."),
    all && thinks,
    !all && h("details", { class: "more-settings" }, h("summary", {}, "More"), known, thinks),
    all && toggle("web", "Web access", "Models may search and read web pages. The search service sees the words and may keep them. Scripts they write never get internet access."),
    all && toggle("notes", "Leave notes in projects", "Short descriptions in the scripts, and a map and a change log in the agent-notes folder. They help the next change."),
    all && number("step_seconds", "Time limit for a script", "Longer runs are stopped", [[30, "30 seconds"], [60, "1 minute"], [120, "2 minutes"], [300, "5 minutes"]]),
    all && number("memory_mb", "Memory limit for a script", "Bigger ones are stopped", [[1024, "1 GB"], [2048, "2 GB"], [3072, "3 GB"]]),
    all && h("div", { class: "setting", vars: { display: "grid" } }, h("div", {}, h("b", {}, "Other folders"), h("div", { class: "muted small" }, "The project folder is always allowed. Add others here. Everything else on your computer is off limits. Changes apply to the next job.")), folders,
      h("div", { class: "row" }, path, mode, h("button", { onclick: async () => { if (path.value.trim() && (await save([...state.settings.projects, { path: path.value.trim(), mode: mode.value }]))) path.value = ""; } }, "Add"))),
  ].filter(Boolean));
}

/** The address and the key with which other programs on this computer reach the models. */
async function lendSheet() {
  const body = h("div", { class: "leaving" }); showSheet("Your models in other programs", [body]);
  let view; try { view = await get("lend"); } catch (error) { body.replaceChildren(h("p", {}, error.message)); return; }
  const act = async (what) => { const made = await post("lend", { do: what }); view = made || await get("lend"); draw(); };
  const line = (name, text) => h("div", { class: "setting" }, h("div", { class: "grow" }, h("b", {}, name), h("div", { class: "mono small break" }, text)), h("button", { onclick: () => copy(text) }, icon("copy"), "Copy"));
  function draw() {
    body.replaceChildren(...[h("p", {}, "Many programs can talk to a model through an address, in the way that OpenAI made common. Switch this on, and give them this address and this key."),
      h("div", { class: "setting" }, h("div", {}, h("b", {}, "Let other programs in"), h("div", { class: "muted small" }, view.on ? "On, as long as Curlicue is open" : "Off")), h("input", { type: "checkbox", role: "switch", class: "switch", checked: view.on, "aria-label": "Let other programs in", onchange: (e) => act(e.target.checked ? "on" : "off") })),
      view.problem && !view.on && h("div", { class: "line warn small" }, icon("alert"), view.problem),
      view.on && line("Address", view.address), view.on && line("Key", view.key),
      view.on && view.models.length > 0 && h("details", {}, h("summary", { class: "small" }, "Names of the models"), h("ul", { class: "small" }, view.models.map((m) => h("li", {}, h("span", { class: "mono" }, m.key), `, ${m.name}`))), h("p", { class: "small muted" }, "A program that asks for another name gets the model that is loaded, or the first one.")),
      h("ul", { class: "small muted" }, ["Only programs on this PC can reach it, and only with the key. Web pages are turned away.", "Requests wait for their turn with your chats: one model at a time fits in memory.", "Curlicue shows that it writes for another program, and keeps nothing of what is said. What the other program keeps is up to that program."].map((t) => h("li", {}, t))),
      view.on && h("div", { class: "row" }, h("span", { class: "grow small faint" }, view.served ? `${view.served === 1 ? "One answer" : `${view.served} answers`} since Curlicue was opened` : ""), h("button", { class: "quiet", title: "Programs with the old key are turned away", onclick: () => act("key") }, "Make a new key"))].filter(Boolean));
  }
  draw();
}

/** Chats from other services, out of the file that they send to whoever asks for it. */
function bringSheet() {
  const WAYS = [["ChatGPT", "Settings, Data controls, Export data. A link to a zip comes by email"], ["Claude", "On the website: Settings, Privacy, Export data. The link comes by email and works for 24 hours"], ["Open WebUI", "Settings, Data controls, Export chats"], ["Others", "Look in their settings under Privacy or Data for an export. If the zip has a list called conversations.json, try it"]];
  const end = h("div", { class: "leaving" }), pick = h("button", { class: "main", onclick: async () => {
    pick.disabled = true; end.replaceChildren(h("p", { class: "muted" }, "Choose the file in the window of Windows. A big one takes a minute to read."));
    const done = await post("bring-chats"); pick.disabled = false;
    if (!done?.chosen) { end.replaceChildren(); return; }
    const n = done.new.length, count = (k, one, more) => (k === 1 ? one : `${k.toLocaleString("en")} ${more}`), back = h("button", { onclick: async () => { back.disabled = true; if (await post("talk-delete", { ids: done.new })) end.replaceChildren(h("p", {}, "They are out again. For 30 days they are among the deleted chats.")); else back.disabled = false; } }, "Take them out again");
    end.replaceChildren(h("p", {}, h("b", {}, n ? `${count(n, "One chat is", "chats are")} here now.` : "Nothing new in this file."), " ", [done.newer && `${count(done.newer, "One", "others")} had gone on and ${done.newer === 1 ? "is" : "are"} up to date again.`, done.same && `${count(done.same, "One was", "were")} here already, or among the deleted ones.`, done.empty && `${count(done.empty, "One was", "were")} empty and left out.`].filter(Boolean).join(" ")),
      ...(n ? [h("p", { class: "muted small" }, "You find them in Chat under their old dates, and can go on with any of them. They stay on this PC only. To sync some or to see them on your phone, choose them with the small button under Search."), h("div", { class: "row" }, h("span", { class: "grow" }), back)] : []));
  } }, icon("plus"), "Choose the file");
  showSheet("Chats from elsewhere", [h("p", {}, "Ask the other service for your data. Curlicue reads the file here on this PC: nothing goes online, and you sign in nowhere."),
    h("ul", {}, WAYS.map(([name, way]) => h("li", {}, h("b", {}, name), `: ${way}.`))), h("p", { class: "muted small" }, "Choose the zip as it came. Questions, answers and the text of attached files come along. Pictures don't."), h("div", { class: "row" }, pick), end]);
}

/** Curlicue goes, and with it what is ticked. First the choice, then the question. Nothing is deleted before the second button. */
async function uninstallSheet() {
  const NAMES = { models: ["All models", "You can download them again"], projects: ["All projects", "What the Agent made and changed, with its undo steps"], pictures: ["All images, videos, music and 3D models", "Everything made under Image and Other"],
    chats: ["All chats", "With what Curlicue remembers about you, your settings and the test results"], engines: ["The engines", "Programs that Curlicue downloaded to run the models. They are of no use without it"] };
  const body = h("div", { class: "leaving" }, h("p", { class: "muted" }, "Looking what is there…")), sheet = showSheet("Uninstall Curlicue", [body]);
  let view; try { view = await get("uninstall"); } catch (error) { body.replaceChildren(h("p", {}, error.message)); return; }
  if (!view.possible) { body.replaceChildren(h("p", {}, "This copy was not put here by the installer, so Curlicue leaves it alone. To remove it, delete its folder.")); return; }
  if (view.key) { body.replaceChildren(h("p", {}, "The Copilot key of your keyboard still opens Curlicue. Switch that off in the settings first, or the key does nothing afterwards."), h("div", { class: "row" }, h("button", { onclick: settingsSheet }, "Back to the settings"))); return; }
  const there = view.things.filter((t) => t.many), picked = new Set(there.filter((t) => t.id === "engines").map((t) => t.id));
  const name = (t) => NAMES[t.id]?.[0] || "Models in another folder", about = (t) => NAMES[t.id]?.[1] || "Other programs may use this folder too";
  function choose() {
    body.replaceChildren(h("p", {}, "Curlicue itself goes. Tick what else you want to delete. What you leave stays where it is."),
      ...there.map((t) => h("label", { class: "setting" }, h("div", {}, h("b", {}, name(t)), h("div", { class: "muted small" }, about(t)), h("div", { class: "faint small break" }, `${size(t.bytes)} in ${t.place}`)), h("input", { type: "checkbox", checked: picked.has(t.id), "data-thing": t.id, "aria-label": name(t), onchange: (e) => { if (e.target.checked) picked.add(t.id); else picked.delete(t.id); } }))),
      ...(view.synced ? [h("p", { class: "muted small" }, "Your synced chats stay on your other computers.")] : []),
      h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: sheet.close }, "Keep Curlicue"), h("button", { class: "danger", onclick: sure }, "Go on…")));
  }
  function sure() {
    const goes = there.filter((t) => picked.has(t.id)), stays = there.filter((t) => !picked.has(t.id)), list = (rows) => h("ul", {}, rows.map((t) => h("li", {}, `${name(t)}, ${size(t.bytes)}`, NAMES[t.id] ? "" : ` (${t.place})`)));
    const go = h("button", { class: "danger", onclick: async () => { go.disabled = true; const done = await post("uninstall", { things: [...picked], sure: true }); if (done) body.replaceChildren(h("p", {}, "Curlicue closes now and removes itself. A small window tells you when it is done.")); else go.disabled = false; } }, icon("bin"), "Remove Curlicue");
    body.replaceChildren(h("h3", {}, "Are you sure?"), h("p", {}, goes.length ? "This is deleted for good, and cannot be brought back:" : "Only the program is removed."), ...(goes.length ? [list(goes)] : []), h("p", {}, stays.length ? "This stays on your computer:" : "Nothing of yours stays on this computer."), ...(stays.length ? [list(stays)] : []),
      h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: choose }, "Back"), go));
  }
  choose();
}

/** What is known about a problem, to read, to shorten and to copy. */
export async function reportSheet() {
  const box = h("textarea", { class: "mono small report", rows: 16, spellcheck: "false", "aria-label": "The report", disabled: true, value: "Looking at this computer…" }), take = h("button", { disabled: true, onclick: () => copy(box.value) }, icon("copy"), "Copy it");
  const send = h("button", { class: "main", disabled: true, onclick: async () => { send.disabled = true; const done = await post("send-report", { text: box.value }); if (done) end.replaceChildren(h("p", {}, icon("check"), ` Thank you. It arrived as report ${done.number}.`)); else send.disabled = false; } }, icon("send"), "Send it"), end = h("div", { class: "row wrap" });
  showSheet("A report", [h("p", { class: "muted" }, "This is all that is in it: no chats, and no folders. Say in the first line what you did and what happened. Take out what you don't want to show. Send it, and it goes to the makers of Curlicue, who delete it after 90 days. If you would like an answer, write your email address into it."), box,
    end]);
  end.append(send, take, h("a", { class: "small", href: "https://github.com/curlicue-dev/curlicue/issues", target: "_blank", rel: "noreferrer" }, "Problems that others reported"));
  let text; try { text = (await get("report")).text; } catch (error) { text = `The report could not be written: ${error.message}`; }
  box.value = ["What I did, and what happened: ", "", text, ...(slips.length ? ["", "Mistakes in the window:", ...slips.map((s) => `- ${s}`)] : [])].join("\n"); box.disabled = take.disabled = send.disabled = false; box.focus(); box.setSelectionRange(31, 31);
}

let watching = null;
on("sync", () => watching?.());
function syncWords() {
  const s = state.sync || {};
  if (!s.address) return s.problem || "Off. It keeps your chats the same on all your computers.";
  const ago = Math.round((Date.now() / 1000 - s.last) / 60);
  return s.problem || (s.state === "working" ? "Syncing…" : s.last ? `Everything is synced. Last looked ${ago < 1 ? "just now" : ago < 90 ? `${ago} min ago` : "a while ago"}.` : "It starts by itself.");
}

/** How it stands with the pictures, which only travel while two computers are on. */
function straightWords() {
  if (!state.settings.sync_pictures) return "Off: pictures stay on the PC where they are. Switched on, they go to your other PCs while both are on, locked, and our server keeps none of them. Switch it on there as well.";
  const { others = 0, left = 0 } = state.sync?.direct || {};
  return !others ? "Waiting for another PC of yours that is on and has this switched on too." : left ? `Your other PC is on. ${left === 1 ? "One picture is" : `${left} pictures are`} on the way.` : "Your other PC is on, and all pictures are here.";
}

/** The oldest chats move out of sync. First it says how many. */
function makeRoom() {
  const box = h("div", { class: "row wrap" }), ask = async (event, sure) => {
    event.currentTarget.disabled = true; const found = await post("sync-room", { sure });
    if (!found) return syncSheet();
    if (sure) { state.sync = await get("sync").catch(() => state.sync); toast("There is room again."); return syncSheet(); }
    if (!found.chats) return box.replaceChildren(h("span", { class: "muted small" }, "There are no older chats to move out."));
    const last = new Date(found.until * 1000).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });
    box.replaceChildren(h("p", {}, `Your ${found.chats === 1 ? "oldest chat" : `${found.chats} oldest chats`}, last used until ${last}, would stay on this PC only. ${found.chats === 1 ? "It goes" : "They go"} from the server and from your other PCs. Pinned chats come last.`), h("button", { class: "main", onclick: (e) => ask(e, true) }, "Yes, make room"), h("button", { onclick: () => syncSheet() }, "Leave it"));
  };
  box.append(h("button", { onclick: (e) => ask(e, false) }, "Make room")); return box;
}

/** An address for mail, without an account: a code goes there and is typed in here. Shown only when the server offers it. */
function linkPart(s) {
  if (typeof s.email !== "boolean") return null;
  const box = h("div", { class: "sync-link" }), ask = async (button, body) => { button.disabled = true; const now = await post("sync-email", body); button.disabled = false; if (now) state.sync = now; return now; };
  const field = (name, more) => h("input", { type: "text", "aria-label": name, placeholder: name, autocomplete: "off", spellcheck: "false", ...more });
  const row = (input, label, run) => { const b = h("button", { onclick: () => input.value.trim() ? run(b) : input.focus() }, label); input.onkeydown = (e) => { if (e.key === "Enter" && !b.disabled) b.click(); }; return h("div", { class: "row" }, input, b); };
  const begin = () => {
    const address = field("Your email", { inputmode: "email" });
    box.replaceChildren(h("p", {}, h("b", {}, "Link your email"), " (optional)"), h("p", { class: "muted small" }, "No account and no password. You get a code by email and type it in here. We keep no readable copy of the address."),
      row(address, "Send the code", async (b) => { if (await ask(b, { email: address.value })) typeCode(address.value.trim()); }));
  };
  const typeCode = (address) => {
    const code = field("Six digits", { inputmode: "numeric", maxlength: 9 });
    box.replaceChildren(h("p", { class: "break" }, `A code is on its way to ${address}. It is good for ten minutes.`), row(code, "Link", async (b) => { if (await ask(b, { code: code.value })) { toast("Your email is linked."); done(); } }), h("div", { class: "row" }, h("button", { class: "quiet", onclick: begin }, "Another address")));
    code.focus();
  };
  const done = () => box.replaceChildren(h("div", { class: "row" }, h("p", { class: "grow" }, "Your email is linked."), h("button", { onclick: async (e) => { if (await ask(e.currentTarget, {})) begin(); } }, "Remove the link")));
  const paper = h("div", { class: "sync-paper" }), show = h("button", { onclick: async () => { const got = await post("sync-recovery"); if (!got) return;
    paper.replaceChildren(h("p", { class: "mono break" }, got.recovery), h("p", { class: "muted small" }, "Write it down or print it, and keep it away from your PCs. If you lose them all, type it under Sync on a new one, and your chats are back. Whoever has it can read them. We do not have it, and cannot send it to you."),
      h("div", { class: "row" }, h("button", { onclick: async () => { await navigator.clipboard.writeText(got.recovery); toast("Copied."); } }, icon("copy"), "Copy"), h("button", { onclick: () => paper.replaceChildren(show) }, "Hide"))); } }, "Show my recovery code");
  paper.append(show); s.email ? done() : begin();
  return [box, paper];
}

/** Sync goes over the server of Curlicue, locked, or through a private repository of the user's own. */
export function syncSheet(code = "") {
  const s = state.sync || {}, on = Boolean(s.address), words = h("div", { class: "muted small" }), text = (placeholder, name) => h("input", { type: "text", placeholder, "aria-label": name, autocomplete: "off", spellcheck: "false" });
  const act = (path, body, done) => async (event) => { const button = event.currentTarget; button.disabled = true; const answer = await post(path, body?.() ?? {}); button.disabled = false; if (answer) { const now = await get("sync").catch(() => null); if (now) state.sync = now; done?.(answer); if (!answer.code) syncSheet(); } };
  const straight = h("p", { class: "muted small" }), pictures = h("input", { type: "checkbox", role: "switch", class: "switch", checked: state.settings.sync_pictures, "aria-label": "Pictures too", onchange: async (e) => { const on = e.target.checked; if (await post("settings", { sync_pictures: on })) state.settings.sync_pictures = on; else e.target.checked = !on; watching(); } });
  const room = h("span", { class: "pill sync-room", title: "How much of your space on the server is used" }), fill = () => {
    const { used = 0, full = 0 } = state.sync || {}, mb = used / 1048576; room.hidden = !full; room.classList.toggle("warn", used > full * 0.85);
    room.textContent = `${used && mb < 0.1 ? "<0.1" : mb.toFixed(mb < 10 ? 1 : 0)} / ${Math.round(full / 1048576)} MB`; };
  watching = () => { words.textContent = syncWords(); straight.textContent = straightWords(); fill(); };
  watching();
  const sure = (first, second, run) => { let asked = false; const b = h("button", { class: "danger", onclick: (event) => { if (asked) return run(event); asked = true; b.textContent = second; } }, first); return b; };
  const said = s.detail && h("details", {}, h("summary", { class: "small faint" }, "What the program said"), h("p", { class: "mono small break muted" }, s.detail)), stop = h("button", { title: "Nothing is deleted, here or there", onclick: act("sync-off") }, "Stop syncing here");
  if (on && s.locked) return showSheet("Sync", [
    words, code ? h("div", { class: "sync-code" }, h("p", {}, "On your other PC, open Settings, Sync, and type:"), h("strong", {}, code), h("p", { class: "muted small" }, "It works once, for ten minutes. Whoever types it can read your chats, so show it to nobody.")) : h("div", { class: "row" }, h("button", { class: "main", onclick: act("sync-code", null, (answer) => syncSheet(answer.code)) }, icon("plus"), "Add another PC"), h("button", { onclick: act("sync-now") }, icon("again"), "Sync now")),
    h("p", { class: "muted small" }, `Chats, memory, your instructions, and what this computer can do with its models. Private mode is never sent. The sign beside each chat shows whether it is synced. Press it to keep that chat on this PC only.`),
    h("label", { class: "row sync-pictures" }, pictures, h("span", { class: "grow" }, "Pictures too")), straight,
    s.long?.length ? h("p", { class: "muted small" }, `Too long for sync, so ${s.long.length === 1 ? "it stays" : "they stay"} on this PC: ${s.long.slice(0, 3).join(", ")}${s.long.length > 3 ? ` and ${s.long.length - 3} more` : ""}.`) : null,
    s.crowded || s.used > s.full * 0.85 ? makeRoom() : null,
    ...(linkPart(s) || []),
    s.full ? h("p", { class: "faint small" }, `This computer is called ${s.name}.`) : null,
    h("div", { class: "row wrap" }, stop, sure("Delete it from the server", "Press again: the server's copy goes, your PCs keep theirs", act("sync-delete", null, () => toast("The server has nothing of yours any more.")))),
  ], false, room);
  if (on) return showSheet("Sync", [
    h("p", {}, h("b", { class: "break" }, s.address)), words, said, h("p", { class: "muted small" }, `Chats, pictures, memory, your instructions, and what this computer can do with its models. Never private mode, the agent's jobs or these settings. This computer is called ${s.name}. The sign beside each chat shows whether it is synced. Press it to keep that chat on this computer only.`),
    h("div", { class: "row wrap" }, h("button", { class: "main", onclick: act("sync-now") }, icon("again"), "Sync now"), h("button", { title: "Old versions and deleted chats stay in the history of a repository. This removes them there", onclick: act("sync-forget", null, () => toast("The history is clean.")) }, "Clean up the cloud history"), stop),
  ]);
  const address = text("https://github.com/you/your-data", "Address of your repository"), typed = text("K7QM-9XRT-2HPW", "Code from your other PC"), join = act("sync-connect", () => ({ address: typed.value.trim() || "-" }), () => toast("Connected. Your chats are here."));
  const own = [h("p", { class: "muted small" }, "Chats and pictures go through a private git repository. Make an empty private one, on github.com for example, and paste its address here and on your other computer. Whoever runs that site could read what is in it."), address, h("div", { class: "row" }, h("button", { onclick: act("sync-connect", () => ({ address: address.value }), () => toast("Connected.")) }, "Connect"), h("span", { class: "faint small" }, "A window may ask you to sign in."))];
  showSheet("Sync", s.possible ? [
    h("p", {}, "The same chats on all your PCs. No account."), s.problem ? words : null, h("div", { class: "row" }, h("button", { class: "main", onclick: act("sync-connect", () => ({ address: "new" }), () => toast("Sync is on. Now add your other PC.")) }, "Switch on")),
    h("div", { class: "sync-join" }, h("label", {}, "It is on already on another PC? Type the code from there", typed), h("button", { onclick: join }, "Connect")),
    h("p", { class: "muted small" }, "Your chats are locked on this PC before they leave. Our server keeps them, up to 10 MB of text, and cannot read them: only your PCs have the key. It does see how much there is, when it changes, when your PCs are on, and your internet address. What nobody asked for in 180 days is deleted there. Lose all your PCs, and nobody can open it, not even we."),
    h("details", {}, h("summary", { class: "small" }, "Use a repository of your own, with pictures"), h("div", { class: "sync-own" }, own)),
  ] : [...own, words]);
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
  environmentSheet.again = async () => { if (!about.isConnected) return; try { data = await get("packs"); update(); } catch { /* opening it again shows it */ } };      // then it can be made right away
  const packs = h("div", { class: "packs" }, data.packs.map((p) => h("label", { class: "pack" }, h("input", { type: "checkbox", onchange: (e) => { if (e.target.checked) chosen.add(p.name); else chosen.delete(p.name); update(); } }), h("span", { class: "row" }, h("b", { class: "grow" }, p.name), p.ready && h("span", { class: "pill good" }, "On this computer")), h("span"), h("span", { class: "small muted" }, p.packages.join(", ")))));
  update();
  showSheet("Python environments", [data.environments.length > 0 && h("div", {}, h("h3", {}, "Yours"), data.environments.map((e) => h("p", {}, h("b", {}, e.name), h("span", { class: "muted" }, e.packages.length ? `: ${e.packages.join(", ")}` : ": no extra packages")))), h("h3", {}, "New environment"), packs, about, h("div", { class: "row" }, name, check, download, make)], true);
}
on("download", async (m) => { if (m.state === "done") environmentSheet.again?.(); toast(m.state === "done" ? "The packages are downloaded." : m.state === "failed" ? `The download failed: ${m.error}` : "Downloading…"); });
