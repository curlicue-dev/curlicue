// The Models section: what is linked, finding more, downloading, testing and tuning. It goes online only when you search or download.
import { h, icon, onFrame, size, toast } from "./util.js";
import { get, on, post, state } from "./state.js";
import { showSheet } from "./sheets.js";

const KINDS = { chat: "Chat", code: "Code", sees: "Sees pictures" }, ORDERS = { trendingScore: "Popular now", downloads: "Most downloaded", createdAt: "Newest" };
const ROLES = { planner: ["Planner", "Plans, asks, and checks the work"], coder: ["Coder", "Writes tests and code"], second_coder: ["Second coder", "Takes over when a step keeps failing"], helper: ["Helper", "Small, quick questions"] };
const FITS = { good: ["Fits well", "good"], tight: ["Tight", "warn"], big: ["Too big to be quick", "bad"] };
let view = { models: [], loose: [], load: { state: "idle" }, bench: {}, room: 0, chips: [] }, known = false, draw = null, found = null, looking = false, words = "", kind = "chat", order = "trendingScore", problem = "";

async function refresh() {
  try { view = await get("shop", state.private ? { private: 1 } : {}); known = true; } catch (error) { toast(error.message); }
  draw?.();
}
const redraw = onFrame(() => draw?.());
on("shop", (message) => {
  if (message.changed) return refresh();
  if (message.load) {
    const before = view.load.state;
    view.load = message.load;
    if (before !== "done" && message.load.state === "done") { toast(message.load.key ? "Downloaded and linked." : "Downloaded."); refresh(); }
  }
  if (message.bench) { const before = view.bench.working; view.bench = message.bench; if (before && !message.bench.working) refresh(); }
  redraw();
});

const gb = (mb) => `${(mb / 1024).toFixed(1)} GB`, many = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1000 ? `${Math.round(n / 1000)}k` : String(n)), tokens = (n) => `${Math.round(n / 1024)}k`;
const speeds = (r) => [["reads", r.reading], ["writes", r.writing], ["thinks", r.thinking], ["edits", r.editing]].filter(([, v]) => v).map(([name, v]) => `${name} ${Math.round(v)}`).join(" · ") + " tokens a second";
const progress = (part) => h("div", { class: "bar", role: "progressbar", "aria-valuenow": Math.round(part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": part } }, h("i"));

async function start(key, mode) { if (await post("bench-start", { key, mode })) { document.querySelector(".shop-room")?.scrollTo({ top: 0, behavior: "smooth" }); refresh(); } }
async function link(path) { const done = await post("shop-link", { path }); if (done) { toast("Linked. Press Test to see how it does here."); refresh(); } }
async function browse() { const picked = await post("browse", { model: true }); if (picked?.folder) link(picked.folder); }

async function search() {
  looking = true; problem = ""; draw();
  const answer = await post("shop-search", { words, kind, order });
  looking = false;
  if (answer?.repo) repository(answer.repo); else if (answer) found = answer.found;
  draw?.();
}

/** One repository: which size, and what goes with it. */
async function repository(repo) {
  const waiting = showSheet(repo, h("p", { class: "muted" }, "Looking what is in it…"), true), data = await post("shop-files", { repo });
  if (!waiting.box.isConnected) return;
  if (!data) return waiting.close();
  if (!data.models.length) return showSheet(repo, h("p", { class: "muted" }, "There are no GGUF files in this repository. Many makers have a second one with “GGUF” in its name."));
  let chosen = data.models.find((m) => m.best) || data.models[0];
  const extras = new Set([...data.eyes.slice(0, 1), ...data.helpers.slice(0, 1)]), total = h("span", { class: "muted small grow" }), go = h("button", { class: "main", onclick: async () => { if (await post("shop-download", { repo, files: [...chosen.files, ...[...extras].flatMap((e) => e.files)] })) { sheet.close(); refresh(); } } }, icon("save"), "Download and link");
  const add = () => { const bytes = chosen.bytes + [...extras].reduce((sum, e) => sum + e.bytes, 0); total.textContent = `${size(bytes)} to download. ${size(data.free)} of disk is free.`; };
  const pickSize = h("div", { class: "sizes", role: "radiogroup", "aria-label": "Size" }, data.models.map((m) => h("label", { class: "size-row" }, h("input", { type: "radio", name: "size", checked: m === chosen, onchange: () => { chosen = m; add(); } }), h("span", { class: "grow break" }, h("b", {}, m.quant || m.name), m.quant && h("span", { class: "faint small" }, ` ${m.name}`)), m.best && h("span", { class: "pill live" }, "Best for this computer"), h("span", { class: `pill ${FITS[m.fits][1]}` }, FITS[m.fits][0]), h("span", { class: "num small size-of" }, size(m.bytes)))));
  const extra = (list, title, about) => list.length > 0 && h("div", {}, h("h3", {}, title), h("p", { class: "muted small" }, about), list.map((e) => h("label", { class: "size-row" }, h("input", { type: "checkbox", checked: extras.has(e), onchange: (event) => { if (event.target.checked) extras.add(e); else extras.delete(e); add(); } }), h("span", { class: "grow break small" }, e.name), h("span", { class: "num small size-of" }, size(e.bytes)))));
  add();
  const sheet = showSheet(repo, [h("p", { class: "muted small" }, "The same model in different sizes. A bigger one is a little cleverer and slower. ", h("a", { href: `https://huggingface.co/${repo}`, target: "_blank", rel: "noreferrer" }, "Read about it on Hugging Face")), pickSize,
    extra(data.eyes, "Eyes", "With one of these it can see pictures."), extra(data.helpers, "Helpers", "A small model that guesses ahead. It often makes the big one a lot faster. Tuning tries it out."), h("div", { class: "row" }, total, go)], true);
}

/** Every setting that was tried, the quickest with the longest bar. */
function tried(trials) {
  const best = Math.min(...trials.filter((t) => t.seconds).map((t) => t.seconds));
  return h("div", { class: "trials" }, trials.map((t) => h("div", { class: `trial ${t.won ? "won" : ""}` }, h("span", { class: "break" }, t.won && icon("check"), t.name), h("span", { class: "small faint num" }, t.seconds ? `${speeds(t)} · ${gb(t.free)} free` : t.note || "Trying…"), h("div", { class: "bar", vars: { "--part": t.seconds ? best / t.seconds : 0, "--tone": t.won ? "var(--accent)" : "var(--ink-3)" } }, h("i")))));
}

function details(m) {
  const quick = m.results?.quick, tuned = m.results?.tuned, name = h("input", { type: "text", value: m.name, "aria-label": "Name" }), run = async (path, body) => { if (await post(path, body)) { sheet.close(); refresh(); } };
  const roles = h("div", { class: "row wrap" }, Object.entries(ROLES).map(([key, [title, about]]) => h("button", { class: "chip", title: about, "aria-pressed": String(m.roles.includes(key)), disabled: m.roles.includes(key), onclick: () => run("shop-role", { role: key, key: m.key }) }, m.roles.includes(key) && icon("check"), title)));
  const sheet = showSheet(m.name, [
    m.mine && h("div", { class: "row" }, name, h("button", { onclick: () => run("shop-rename", { key: m.key, name: name.value }) }, "Rename")),
    !m.private && h("div", {}, h("h3", {}, "What it does for the agent"), h("p", { class: "muted small" }, "Press a job to give it to this model. In a chat you can pick any model."), roles),
    quick && h("div", {}, h("h3", {}, `Test: ${quick.right} of ${quick.of} right`), h("p", { class: "muted small" }, `${speeds(quick)}. It loaded in ${Math.round(quick.loading)} s and left ${gb(quick.free)} of memory free.`), h("div", { class: "checks" }, quick.answers.map((a) => h("div", { class: a.right ? "yes" : "no" }, icon(a.right ? "check" : "cross"), h("div", { class: "small break" }, a.question, h("div", { class: "faint" }, a.answer || "No answer")))))),
    tuned && h("div", {}, h("h3", {}, "Tuning"), tried(tuned.trials)),
    h("div", {}, h("h3", {}, "Settings"), h("p", { class: "mono small break muted" }, `${m.file}\n${m.flags.join(" ")}`)),
    h("div", { class: "row wrap" }, m.tuned && h("button", { onclick: () => run("shop-keep", { key: m.key, better: false }) }, icon("back"), "Undo the tuning"), m.mine && h("button", { class: "danger", title: "The file stays on your disk", onclick: () => run("shop-unlink", { key: m.key }) }, icon("cross"), "Unlink")),
  ], true);
}

function card(m, busy) {
  const quick = m.results?.quick, better = m.results?.tuned?.better && !m.tuned, gain = m.results?.tuned?.gain;
  return h("article", { class: "model-card" },
    h("div", { class: "row" }, h("h3", { class: "grow clip", title: m.file }, m.name), m.private && h("span", { class: "pill" }, "Private mode only"), m.tuned && h("span", { class: "pill good" }, "Tuned")),
    h("div", { class: "small muted num" }, m.ready ? [gb(m.mb), `remembers ${tokens(m.context)} tokens`, m.sees && "sees pictures"].filter(Boolean).join(" · ") : "Its file is missing."),
    m.roles.length > 0 && h("div", { class: "row wrap" }, m.roles.map((r) => h("span", { class: "pill", title: ROLES[r][1] }, ROLES[r][0]))),
    h("div", { class: "small faint num" }, quick ? `${quick.right} of ${quick.of} right · ${speeds(quick)}` : "Not tested yet"),
    better && h("div", { class: "line good small" }, icon("fast"), h("span", { class: "grow" }, gain && gain > 1.03 ? `Tuning found settings that are ${gain}× as fast.` : `Tuning found that it can remember ${tokens(m.results.tuned.better.context)} tokens at the same speed.`), h("button", { class: "small main", disabled: busy, onclick: async () => { if (await post("shop-keep", { key: m.key, better: true })) refresh(); } }, "Use them")),
    h("div", { class: "row card-foot" }, h("button", { disabled: busy || !m.ready, title: "Eight questions and its speed, in a minute or two", onclick: () => start(m.key, "quick") }, icon("flask"), "Test"), h("button", { disabled: busy || !m.ready, title: "Tries helpers that guess ahead and other settings, and shows what is fastest here. Often 5 to 20 minutes", onclick: () => start(m.key, "tune") }, icon("fast"), "Tune"), h("span", { class: "grow" }), h("button", { class: "quiet", onclick: () => details(m) }, "Details")));
}

function benchCard() {
  const b = view.bench;
  if (!b.key || (!b.working && !b.problem && !b.trials?.length)) return null;
  return h("section", { class: "shop-now" }, h("div", { class: "row" }, h("h3", { class: "grow" }, b.working ? `${b.mode === "tune" ? "Tuning" : "Testing"} ${b.name}` : `${b.name}: ${b.problem ? "not finished" : b.better ? "found better settings" : "its settings are the best already"}`), b.working && h("button", { class: "danger", onclick: () => post("bench-stop") }, icon("stop"), "Stop")),
    b.working && h("div", { class: "small muted" }, b.status || "Starting"), b.working && progress(b.meter?.part || 0), b.problem && h("div", { class: "line warn small" }, icon("alert"), b.problem), b.trials?.length > 0 && tried(b.trials),
    b.working && h("p", { class: "faint small" }, "You can go to other sections, but only one model fits in memory, so chats wait until this is done."));
}

function loadCard() {
  const l = view.load;
  if (l.state === "idle" || l.state === "done") return null;
  const left = l.speed ? (l.total - l.done) / l.speed : 0, going = l.state === "running";
  return h("section", { class: "shop-now" }, h("div", { class: "row" }, h("h3", { class: "grow break" }, l.state === "checking" ? "Linking it" : going ? `Downloading ${l.repo}` : l.repo), going && h("button", { class: "danger", onclick: () => post("shop-cancel") }, icon("stop"), "Stop")),
    l.problem ? h("div", { class: "line warn small" }, icon("alert"), l.problem) : [progress(l.total ? l.done / l.total : 0), h("div", { class: "small faint num" }, l.total ? [`${size(l.done)} of ${size(l.total)}`, l.speed && `${size(l.speed)} a second`, left && (left > 90 ? `about ${Math.round(left / 60)} min left` : `about ${Math.round(left)} s left`)].filter(Boolean).join(" · ") : "Starting…")]);
}

export function modelRoom() {
  const now = h("div", { class: "shop-part" }), yours = h("section", { class: "shop-part" }), side = h("div", { class: "slot-list" }), results = h("div", { class: "found" }), kinds = h("div", { class: "row wrap" });
  const text = h("input", { type: "text", value: words, placeholder: "Search, or paste owner/name", "aria-label": "Search models on Hugging Face", autocomplete: "off", spellcheck: "false", oninput: () => { words = text.value; }, onkeydown: (event) => { if (event.key === "Enter") search(); } });
  const segments = (label, options, value, set) => h("div", { class: "segments", role: "group", "aria-label": label }, Object.entries(options).map(([key, name]) => h("button", { "aria-pressed": String(key === value), onclick: () => { set(key); search(); } }, name)));
  const chip = h("p", { class: "muted" });
  const room = h("section", { class: "shop-room" }, h("div", { class: "shop-inner" }, h("header", {}, h("h1", {}, "Models"), chip), now, yours,
    h("section", { class: "shop-part" }, h("div", { class: "row" }, h("h2", { class: "grow" }, "Find a model"), h("button", { onclick: browse }, icon("file"), "Link a file you have")), h("div", { class: "row shop-search" }, text, h("button", { class: "main", onclick: search }, "Search")), kinds, results)));
  draw = () => {
    if (!room.isConnected && draw.done) return;
    draw.done = true;
    const busy = view.bench.working || false;
    chip.textContent = known ? `${view.chips[0] || "This computer"}: room for a model of up to about ${gb(Math.max(0, view.room * 0.9 - 1000))}.` : "";
    now.replaceChildren(...[!view.program && known && h("div", { class: "banner warn" }, icon("alert"), h("div", { class: "grow" }, "The program that runs models, llama-server, is not on this computer yet. docs/SETUP.md says where to get it.")),
      view.restart && h("div", { class: "banner" }, h("div", { class: "grow" }, "Curlicue has to open again before the changes count."), h("button", { class: "main", onclick: () => post("open-again") }, icon("again"), "Open again")), loadCard(), benchCard()].filter(Boolean));
    yours.replaceChildren(...[h("h2", {}, "Yours"), view.models.length ? h("div", { class: "model-cards" }, view.models.map((m) => card(m, busy))) : !known ? h("p", { class: "faint" }, "Looking at your models…") : h("p", { class: "muted" }, "Nothing is linked yet. Find one below: “Best for this computer” is a good first choice."),
      view.loose.length > 0 && h("div", { class: "loose" }, h("p", { class: "muted small" }, "Also in your models folder:"), view.loose.map((f) => h("div", { class: "size-row" }, h("span", { class: "grow break small" }, f.name), h("span", { class: "num small faint" }, gb(f.mb)), h("button", { class: "small", onclick: () => link(f.path) }, "Link"))))].filter(Boolean));
    kinds.replaceChildren(segments("Kind", KINDS, kind, (v) => { kind = v; }), segments("Order", ORDERS, order, (v) => { order = v; }));
    results.replaceChildren(...(looking ? [h("p", { class: "muted" }, "Asking Hugging Face…")] : !found ? [h("p", { class: "faint small" }, "Searching asks huggingface.co, and only then goes online. Anyone can put models there, so look at who made one.")] : !found.length ? [h("p", { class: "muted" }, "Nothing found.")]
      : found.map((r) => { const [maker, name] = r.repo.split("/"); return h("button", { class: "found-row", onclick: () => repository(r.repo) }, h("span", { class: "break" }, h("b", {}, name), h("span", { class: "faint small" }, ` by ${maker}`)), h("span", { class: "faint small num" }, [`${many(r.downloads)} downloads`, `${many(r.likes)} likes`, r.context && `${tokens(r.context)} tokens`, r.licence, r.gated && "asks for a sign-in"].filter(Boolean).join(" · "))); })));
    side.replaceChildren(h("h2", {}, "Linked"), ...view.models.map((m) => h("button", { class: "slot-row", title: m.name, onclick: () => details(m) }, h("span", { class: "clip" }, m.name))));
  };
  draw();
  refresh();
  return Object.assign(room, { side });
}
