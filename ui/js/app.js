// Puts the page together: the sidebar, the five sections, and the studio of the agent.
import "./keys.js";
import { gigabytes, h, icon, onFrame, toast } from "./util.js";
import { connect, load, on, post, state, tell, simple } from "./state.js";
import { BUSY, JOB, OPEN } from "./words.js";
import { home, jobsSide } from "./home.js";
import { chat } from "./chat.js";
import { coder, computer, openCoder, openComputer } from "./computer.js";
import { tasks } from "./tasks.js";
import { tryout } from "./tryout.js";
import { leaves, map } from "./map.js";
import { side } from "./side.js";
import { activity, files, gallery, timeline } from "./tabs.js";
import { enter } from "./private.js";
import { bring, greet, talkRoom } from "./talk.js";
import { describe, easelRoom } from "./easel.js";
import { otherRoom, shape } from "./other.js";
import { toyRoom } from "./playground.js";
import { modelRoom } from "./models.js";
import { fullButton } from "./full.js";
import { follow, running } from "./running.js";
import { greetNew } from "./welcome.js";
import { tellNews } from "./news.js";
import "./room.js";
import { closeDrawer } from "./step.js";
import { squirrel } from "./squirrel.js";
import { waiting } from "./waiting.js";
import { addStepSheet, environmentSheet, settingsSheet, viewPicker } from "./sheets.js";

const TABS = { chat: ["Chat", (view) => { view.replaceChildren(chat()); }], details: ["Details", (view) => { view.replaceChildren(side()); }], map: ["Map", map], activity: ["Activity", activity], files: ["Files", files], gallery: ["Gallery", gallery], timeline: ["Timeline", timeline] };
const SECTIONS = { chat: ["Chat", "chat"], image: ["Image", "image"], other: ["Other", "other"], agent: ["Agent", "hammer"], toys: ["Toys", "ball"], models: ["Models", "box"] };
const sections = () => Object.entries(SECTIONS).filter(([key]) => key !== "agent" || !simple());
const root = document.documentElement, nav = document.getElementById("nav"), top = document.getElementById("top"), main = document.getElementById("main");
let pausing = false, section = "chat", renewing = false;
/** Puts the new version in. An even newer one is fetched first, which takes some seconds. */
async function renew() {
  if (renewing) return;
  renewing = true; refreshTop(); refreshAbout();
  try { await post("open-again", { update: true }); } catch (error) { toast(error.message); }
  renewing = false; refreshTop(); refreshAbout();
}

function go(there, text = "", picture = "") {
  if (there === "other" && picture) shape(picture);
  if (there === "image") describe(text);
  if (there === "agent" && text) home.text = text;
  if (there === "agent" && simple()) { state.settings.simple = false; viewed = false; post("settings", { simple: false }); toast("Agent belongs to Advanced, so that is on now."); }
  section = there;
  drawAll();
}
on("go", ({ to, text, picture }) => go(to, text, picture));
/** Copied twice in another program: a new chat with it. It can be fetched once, so a window that opens later asks as well. */
async function came() { const got = await post("anywhere", {}, true); if (got?.text) { bring(got.text); go("chat"); } }
on("anywhere", came);

// ---------------------------------------------------------------- the sidebar
const studio = () => section === "agent" && Boolean(state.job) && !state.planning && !otherSide();      // planning: the start page for a job that waits, while another one is open
const remember = (key, value) => { try { localStorage.setItem(key, value); } catch { /* it is only a habit */ } }, recall = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
// The studio has columns of its own, so the sidebar starts out narrow there. Both choices are remembered
const slim = () => (recall(studio() ? "slim-studio" : "slim") ?? (studio() ? "1" : "0")) === "1";
const fold = () => { remember(studio() ? "slim-studio" : "slim", slim() ? "0" : "1"); drawNav(); };

const mark = squirrel(30, "logo"), slot = h("div", { class: "slot" }), links = h("div", { class: "links" }), about = h("div", { class: "nav-about" }), tools = h("div", { class: "nav-tools" });
const views = viewPicker((on) => post("settings", { simple: on }));
let viewed;
const folder = h("button", { class: "icon quiet fold", onclick: fold }, icon("panel"));
nav.append(h("div", { class: "nav-top" }, h("button", { class: "brand", title: "Curlicue: start a new chat", onclick: () => { greet(); go("chat"); } }, mark, h("span", {}, "Curlicue")), folder), links, running, slot, h("div", { class: "nav-foot" }, about, h("div", { class: "view-switch" }, views.node), tools));

function drawNav() {
  const job = state.job, busy = Boolean(job && BUSY.includes(job.state) && state.online), light = root.dataset.theme === "light", narrow = slim();
  root.classList.toggle("slim", narrow);
  folder.title = narrow ? "Open the sidebar (Ctrl+B)" : "Fold the sidebar (Ctrl+B)";
  folder.setAttribute("aria-label", folder.title);
  if (busy) mark.play(7); else mark.rest();      // a job takes hours: it moves now and then, and leaves the chip to the model
  const [words, tone] = JOB[job?.state] || [];
  links.replaceChildren(...sections().map(([key, [name, sign]]) => h("button", { class: "link", title: narrow ? name : null, "aria-label": name, "aria-current": section === key ? "page" : null, onclick: () => go(key) }, icon(sign), h("span", { class: "grow" }, name),
    key === "agent" && job && OPEN.includes(job.state) && h("i", { class: `live-dot ${tone}`, title: words }))));
  tools.replaceChildren(...(narrow && state.update?.state === "ready" ? [h("button", { class: "icon quiet update", title: "Update ready: restart", "aria-label": "Update ready: restart", onclick: renew }, icon("again"))] : []), h("button", { class: "icon quiet", title: light ? "Dark theme" : "Light theme", "aria-label": "Change theme", onclick: () => post("settings", { theme: light ? "dark" : "light" }) }, icon(light ? "moon" : "sun")),
    fullButton(), h("button", { class: "icon quiet", title: "Settings", "aria-label": "Settings", onclick: settingsSheet }, icon("gear")));
  views.show();
  drawAbout();
}

const TONES = ["var(--tone2)", "var(--tone4)", "var(--tone1)"], toneOf = new Map();
/** Who fills the memory: the model by its name, the big programs, Windows, and everything small together. A program keeps its colour, in both bars. */
function parts(used, total, who, loaded) {
  if (!who) return [{ name: "In use", mb: used, tone: "var(--ink-3)" }];
  const isModel = (name) => ["The model", "The picture model"].includes(name), sum = who.reduce((all, [, mb]) => all + mb, 0), shrink = Math.min(1, used / (sum || 1));
  const big = who.filter(([name, mb]) => isModel(name) || (name !== "Other" && mb >= total * 0.04)).slice(0, 4), other = sum - big.reduce((all, [, mb]) => all + mb, 0);
  const rows = big.map(([name, mb]) => {
    if (!isModel(name) && !toneOf.has(name)) toneOf.set(name, TONES[toneOf.size % TONES.length]);
    return { name: isModel(name) && loaded ? loaded : name, mb, tone: isModel(name) ? "var(--accent)" : toneOf.get(name) };
  });
  // What no program holds is the system's: its own parts, its drivers and what it keeps ready
  rows.push({ name: "Windows", mb: used - sum, tone: "var(--tone0)" }, { name: "Other apps", mb: other, tone: "var(--ink-3)" });
  return rows.map((r) => ({ ...r, mb: r.name === "Windows" ? r.mb : r.mb * shrink })).filter((r) => r.mb > 50);
}

/** How full the memory is: that decides which model fits, in every section. */
function drawAbout() {
  if (!state.online) return about.replaceChildren(h("div", { class: "line bad small" }, icon("alert"), h("span", {}, "The app's engine is not running. Start Curlicue again.")));
  const g = state.gauges, loaded = g?.loaded;
  if (!g) return about.replaceChildren();
  const card = g.gpu_own && g.gpu_used !== null;
  // Which lists are open: what you chose by pressing a bar, or else what fits, because a low window needs its room for the chats
  const opened = (name) => (recall(`memory-${name}`) ?? (innerHeight - running.offsetHeight > (card && name === "RAM" ? 880 : 740) ? "1" : "0")) === "1";
  // A graphics card has memory of its own, and that is where models go. Other chips use the computer's memory, so there is only one bar
  const full = (name, used, total, who) => {
    const part = used / (total || 1), rows = parts(used, total, who, loaded), closed = !opened(name);
    return h("button", { class: "memory", title: `${gigabytes(used)} of ${gigabytes(total)} in use${rows.map((r) => `\n${r.name}: ${gigabytes(r.mb)}`).join("")}\nPress to ${closed ? "show" : "hide"} the programs`, "aria-expanded": String(!closed), onclick: () => { remember(`memory-${name}`, closed ? "1" : "0"); drawAbout(); } },
      h("span", { class: "row small faint num" }, h("span", { class: "grow" }, name), h("span", { class: part > 0.95 ? "bad" : part > 0.88 ? "warn" : "" }, `${gigabytes(Math.max(0, total - used))} free`)),
      h("span", { class: "split" }, rows.map((r) => h("i", { vars: { "--share": `${100 * r.mb / (total || 1)}%`, "--tone": r.tone } }))),
      !closed && rows.map((r) => h("span", { class: "row faint num who" }, h("i", { class: "dot", vars: { "--tone": r.tone } }), h("span", { class: "grow clip" }, r.name), h("span", {}, gigabytes(r.mb)))));
  };
  about.replaceChildren(...[(renewing || state.update?.state === "ready") && h("button", { class: "small update", disabled: renewing, title: state.update.news.join("\n") || null, onclick: renew }, icon("again"), h("span", {}, renewing ? "Getting the newest version" : "Update ready: restart")), !simple() && loaded && !opened(card ? "VRAM" : "RAM") && h("div", { class: "small clip" }, loaded),
    !simple() && card && full("VRAM", g.gpu_used, g.gpu_total, g.users?.gpu), !simple() && full("RAM", g.ram_total - g.ram_free, g.ram_total, g.users?.ram)].filter(Boolean));
}

// ---------------------------------------------------------------- the top of a job
/** The Agent section has four sides: projects, code in a folder, things to do on this computer, and planned tasks. */
const OTHER = { tasks, computer, coder }, otherSide = () => (section === "agent" && recall("agent-side") in OTHER ? recall("agent-side") : "");
const sides = () => h("div", { class: "segments sides", role: "group", "aria-label": "Which agent" }, [["", "Projects"], ["coder", "Code"], ["computer", "Computer"], ["tasks", "Tasks"]].map(([key, name]) => h("button", { "aria-pressed": String(key === otherSide()), onclick: () => { remember("agent-side", key); drawAll(); } }, name)));
function drawTop() {
  const job = state.job;
  top.hidden = section !== "agent";
  if (top.hidden) return;
  if (otherSide() || !job) return top.replaceChildren(sides());
  const [text, tone] = JOB[job.state] || [], busy = BUSY.includes(job.state);
  top.replaceChildren(...[
    sides(),
    h("h1", { class: "title clip", title: job.title }, job.title),
    h("span", { class: `pill ${tone}` }, pausing && busy ? "Pausing after this action" : text),
    h("span", { class: "grow" }),
    busy && h("button", { onclick: () => post("pause"), disabled: pausing }, icon("pause"), "Pause"),
    ["paused", "waiting", "stopped"].includes(job.state) && h("button", { class: "main", onclick: () => post("resume") }, icon("play"), "Resume"),
    busy && h("button", { class: "danger", onclick: () => post("stop") }, icon("stop"), "Stop"),
    !busy && h("button", { onclick: closeJob }, OPEN.includes(job.state) ? "Close job" : [icon("plus"), "New job"]),
    h("button", { class: "icon quiet", title: "Python environments", "aria-label": "Python environments", onclick: environmentSheet }, icon("box")),
  ].filter(Boolean));
}

async function closeJob() {
  if (OPEN.includes(state.job.state)) {
    const unfinished = state.steps.some((s) => ["passed", "running", "testing"].includes(s.state));
    if (unfinished && !closeJob.sure) {
      closeJob.sure = true;
      setTimeout(() => { closeJob.sure = false; }, 6000);
      return toast("This job is not finished. Press Close job again to end it. Its files stay.");
    }
  }
  closeJob.sure = false;
  await post("close");
}

function banner() {
  const job = state.job;
  if (job.state === "approval") return h("div", { class: "banner" }, h("div", { class: "grow" }, h("b", {}, "Here is the plan. "), "Click a step to read or change it. Nothing runs until you approve."), h("button", { onclick: addStepSheet }, icon("plus"), "Add step"), h("button", { class: "main", onclick: () => post("approve") }, icon("check"), "Approve"));
  if (job.state === "waiting") return h("div", { class: "banner bad" }, icon("alert"), h("div", { class: "grow break" }, job.waiting_for), h("button", { onclick: () => post("resume") }, "Resume"));
  if (job.state === "asking") return h("div", { class: "banner warn" }, icon("chat"), "There are questions for you in the chat.");
  if (["paused", "stopped"].includes(job.state)) return h("div", { class: "banner warn" }, h("div", { class: "grow" }, "Paused. You can change steps that have not started, or undo from the timeline."), h("button", { onclick: addStepSheet }, icon("plus"), "Add step"));
  return null;
}

// ---------------------------------------------------------------- the middle
let view, tabBar, bannerSpot, current, toy, toySpot;
// Three columns need room. With less, what is on the sides becomes a tab
const small = matchMedia("(max-width: 1240px)"), tiny = matchMedia("(max-width: 860px)"), shownTabs = () => ["chat", "map", "activity", "files", "gallery", "timeline", "details"].filter((n) => (n !== "chat" || tiny.matches) && (n !== "details" || small.matches));
for (const size of [small, tiny]) size.addEventListener("change", () => { if (studio()) drawMain(); });

/** Something to watch below the map while the agent works. It can take an hour. */
function drawToy() {
  if (!toySpot) return;
  const job = state.job, on = Boolean(job && BUSY.includes(job.state) && state.tab === "map");
  toySpot.hidden = !on;
  if (!on) return toySpot.replaceChildren();
  toy ||= waiting({ small: true });
  if (!toySpot.contains(toy.node)) toySpot.replaceChildren(toy.node);
  const steps = leaves(state.steps), done = steps.filter((s) => ["passed", "failed", "skipped"].includes(s.state)).length, now = steps.find((s) => ["running", "testing", "replanning"].includes(s.state));
  toy.update(job.id, { phase: "writing", title: now ? `Step ${Math.min(steps.length, done + 1)} of ${steps.length}: ${now.title}` : JOB[job.state][0], part: steps.length ? done / steps.length : 0 });
}

function showTab(name) {
  if (!shownTabs().includes(name)) name = "map";
  state.tab = name;
  for (const button of tabBar.children) button.setAttribute("aria-selected", button.dataset.tab === name);
  view.classList.toggle("whole", name === "chat");
  current = TABS[name][1](view);
  drawToy();
}
const drawBanner = () => bannerSpot?.replaceChildren(...[banner()].filter(Boolean));

function drawMain() {
  closeDrawer();
  root.classList.toggle("private", state.private && ["chat", "image"].includes(section));
  bannerSpot = current = toySpot = null;
  if (section !== "agent") {
    const room = ({ chat: talkRoom, image: easelRoom, other: otherRoom, toys: toyRoom, models: modelRoom })[section]();
    slot.replaceChildren(room.side);
    return main.replaceChildren(room);
  }
  if (otherSide()) {
    const page = OTHER[otherSide()]();
    slot.replaceChildren(...(page.side ? [page.side] : []));
    return main.replaceChildren(page);
  }
  slot.replaceChildren(jobsSide(closeJob));
  if (!state.job || state.planning) return main.replaceChildren(home());
  tabBar = h("div", { class: "tabs", role: "tablist" }, shownTabs().map((name) => [name, TABS[name]]).map(([name, [label]]) => h("button", { role: "tab", "data-tab": name, onclick: () => showTab(name) }, label)));
  view = h("div", { class: "view" });
  bannerSpot = h("div");
  toySpot = h("div", { class: "studio-toy" });
  main.replaceChildren(h("div", { class: "studio" }, !tiny.matches && chat(), h("section", { class: "column" }, tabBar, bannerSpot, view, toySpot), !small.matches && side(), ...tryout()));
  drawBanner();
  showTab(state.tab);
}
const drawAll = () => { drawNav(); drawTop(); drawMain(); };

/** The other view: the page is drawn again, and somebody in Agent goes to Chat when it is no longer there. */
let offered = 0;
/** Something of ours broke. Once in ten minutes it offers a report, and never sends one itself. */
on("said", (message) => toast(message.text));
on("slip", () => { if (state.private || Date.now() - offered < 600000) return; offered = Date.now(); toast("Something in Curlicue broke.", async () => (await import("./sheets.js")).reportSheet(), "Report it"); });
on("settings reload", () => { const now = simple(); if (viewed === undefined || viewed === now) { viewed = now; return; } viewed = now; if (now && section === "agent") section = "chat"; drawAll(); });
const refreshToy = onFrame(() => drawToy()), refreshTop = onFrame(() => { drawNav(); drawTop(); }), refreshTab = onFrame(() => current?.()), refreshAbout = onFrame(() => { if (!about.querySelector(":active")) drawAbout(); });      // not between pressing a bar and letting go: the press would be lost
/** To a piece of work that the sidebar shows. */
function visit({ to, chat, private: hidden }) {
  if (to === "agent") state.planning = false;
  if (to in OTHER || to === "agent") remember("agent-side", to === "agent" ? "" : to);
  if (to === "chat" && chat && !hidden) return section === "chat" ? tell("chat-open", chat) : (go("chat"), tell("chat-open", chat));
  if (to === "computer" && chat) openComputer(chat);
  if (to === "coder" && chat) openCoder(chat);
  go(to in OTHER ? "agent" : to);
}
follow(() => otherSide() || section, visit);
running.addEventListener("click", (event) => { if (event.target === running && slim()) fold(); });      // the number in the narrow sidebar
let opened = false;
// A change of the job must not tear down a chat that is being written, so the other sections stay as they are
on("reload", () => { if (state.latest.anywhere) came(); pausing = false; drawNav(); drawTop(); if (section === "agent" || !opened) drawMain(); if (!opened) setTimeout(() => tell("warm"), 1200); opened = true; });      // warm: the other sections fetch what they will show
on("job", (before) => { if (before !== state.job.state) { pausing = false; drawBanner(); } refreshTop(); refreshTab(); refreshToy(); });
on("model online settings jobs update", refreshTop);
on("gauges", refreshAbout);
window.addEventListener("resize", refreshAbout);
on("pausing", () => { pausing = true; refreshTop(); });
on("steps event queue", refreshTab);
on("steps", refreshToy);
on("planning", () => { if (section === "agent") drawAll(); });
on("show-tab", (name) => studio() && showTab(name));
on("private-mode", () => { if (["chat", "image"].includes(section)) drawMain(); });

document.addEventListener("visibilitychange", () => root.classList.toggle("asleep", document.hidden));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") { const sheet = document.getElementById("sheet"); if (!sheet.hidden) { sheet.hidden = true; sheet.replaceChildren(); } else closeDrawer(); }
  if (!event.ctrlKey || event.altKey) return;
  const key = event.key.toLowerCase();
  if (key === "b" && !event.shiftKey) { event.preventDefault(); fold(); }
  if (key === "p" && event.shiftKey && !state.private && ["chat", "image"].includes(section)) { event.preventDefault(); enter(); }
  if ("123456".includes(event.key) && !event.shiftKey) { event.preventDefault(); const [there] = sections()[Number(event.key) - 1] || []; if (there) go(there); }
});

load().then(connect).then(greetNew).then(tellNews).catch(() => { document.body.textContent = "The app's engine is not answering. Start Curlicue again."; });
