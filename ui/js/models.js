// The Models section: what is linked, finding more, downloading, testing and tuning. It goes online only when you search or download.
import { h, icon, onFrame, size, toast } from "./util.js";
import { get, on, post, state } from "./state.js";
import { showSheet } from "./sheets.js";
import { copy } from "./markdown.js";

const KINDS = { chat: "Chat", code: "Code", sees: "Sees pictures" }, ORDERS = { trendingScore: "Popular now", downloads: "Most downloaded", createdAt: "Newest" };
const ROLES = { planner: ["Planner", "Plans, asks, and checks the work"], coder: ["Coder", "Writes tests and code"], second_coder: ["Second coder", "Takes over when a step keeps failing"], helper: ["Helper", "Small, quick questions"] };
const FITS = { good: ["Fits well", "good"], tight: ["Tight", "warn"], big: ["Too big to be quick", "bad"] };
let view = { models: [], loose: [], load: { state: "idle" }, bench: {}, room: 0, chips: [] }, known = false, draw = null, found = null, looking = false, words = "", kind = "chat", order = "trendingScore", problem = "", comparing = false;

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

async function start(key, mode, length = "medium") { if (await post("bench-start", { key, mode, length })) { document.querySelector(".shop-room")?.scrollTo({ top: 0, behavior: "smooth" }); refresh(); } }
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

/** The programming tasks, a row for each language. A square is a task: full when it was right at once, half after a second try. */
function solved(rows, open = false) {
  const names = [...new Set(rows.map((r) => r.language))], words = ["Not solved", "Right after a second try", "Right at once"];
  return h("div", { class: "solved" }, names.map((language) => {
    const own = rows.filter((r) => r.language === language), speed = own.reduce((sum, r) => sum + r.speed, 0) / own.length;
    return h("div", { class: "solved-row" }, h("b", {}, language), h("span", { class: "squares" }, own.map((r) => h("i", { class: ["no", "once", "again"][r.passed_on], title: `${r.task}: ${words[r.passed_on ? 3 - r.passed_on : 0]}`, role: "img", "aria-label": `${r.task}: ${words[r.passed_on ? 3 - r.passed_on : 0]}` }))),
      h("span", { class: "small faint num" }, `${own.filter((r) => r.passed_on).length} of ${own.length} · ${Math.round(speed)} tokens a second`));
  }), open && rows.map((r) => h("details", {}, h("summary", { class: "small" }, `${r.language}, ${r.task}: ${words[r.passed_on ? 3 - r.passed_on : 0].toLowerCase()}, ${r.seconds} s`), r.problem && h("p", { class: "small muted break" }, r.problem), h("pre", { class: "small code-answer" }, r.code || "No code"))));
}

const LENGTHS = { short: "Short", medium: "Medium", long: "Long" };
const PLANS = {
  tune: { title: "Tune", about: "Tries one setting at a time and measures it, always on the same work: reading, writing code in a few languages, thinking and editing. The winner runs against your old settings once more. Nothing changes until you say so.",
    short: ["The other llama.cpp builds you have, the best helper, and guessing from words it saw before.", 7, 700], medium: ["Also every helper, how far to guess ahead, how much to read at once, and a longer memory. Then one long text, to see that it holds.", 19, 1100], long: ["Also more steps in between, three languages, and longer texts. Best while you do something else.", 28, 1300] },
  code: { title: "Coding test", about: "Small programs with known right answers. What it writes runs in the sandbox, and it gets one second try with the error message.",
    short: ["4 tasks in Python and JavaScript.", 4, 900], medium: ["8 tasks in Python and JavaScript, and one each in C++, Rust and C# if their tools are here.", 11, 900], long: ["20 tasks in Python and JavaScript, the hard ones too, and two in each other language.", 26, 1100] },
};
PLANS.quiz = { title: "Knowledge test", about: "Short questions with one right answer: science, history, places, culture and daily life. A few are about things that do not exist, and then it should say so instead of making something up.",
  short: ["18 questions, three of each kind.", 18, 40], medium: ["All 54 questions.", 54, 40] };
/** How long, before it starts. */
function plan(m, mode) {
  const p = PLANS[mode], speed = m.results?.quick?.writing || 0;
  const minutes = ([, times, words]) => { const n = times * (words / speed + (mode === "tune" ? 8 : mode === "quiz" ? 1 : 5)) / 60; return n < 1.5 ? "about a minute" : n < 90 ? `about ${Math.round(n < 10 ? n : n / 5) * (n < 10 ? 1 : 5)} minutes` : `about ${Math.round(n / 60)} hours`; };
  const sheet = showSheet(`${p.title}: ${m.name}`, [h("p", { class: "muted small" }, p.about), h("div", { class: "lengths" }, Object.entries(LENGTHS).filter(([key]) => p[key]).map(([key, name]) => h("button", { class: "length", onclick: () => { sheet.close(); start(m.key, mode, key); } }, h("b", {}, name), h("span", { class: "small muted" }, p[key][0], mode === "code" && m.results?.code_part?.length === key && ` ${m.results.code_part.rows.length} are done already: it goes on from there.`), h("span", { class: "small faint num" }, speed ? minutes(p[key]) : "Press Test first to see how long")))),
    h("p", { class: "faint small" }, "Plug a laptop in first: on its battery it is slower, and less even. You can stop at any time.")], true);
}

/** Which model is best at what, side by side. */
function compared(models) {
  const rows = models.filter((m) => m.results?.quick);
  if (rows.length < 2) return null;
  const code = (m) => m.results.code?.rows, best = (f) => Math.max(...rows.map((m) => f(m) || 0)), cell = (f, show) => (m) => h("td", { class: f(m) && f(m) === best(f) ? "num best" : "num" }, f(m) ? show(f(m), m) : "–");
  const columns = [["Questions", cell((m) => m.results.quick.right, (v, m) => `${v} of ${m.results.quick.of}`)], ["Coding", cell((m) => code(m) && code(m).filter((r) => r.passed_on).length / code(m).length, (v, m) => `${code(m).filter((r) => r.passed_on).length} of ${code(m).length}`)],
    ["Knows", cell((m) => m.results.quiz && m.results.quiz.rows.filter((r) => r.right).length / m.results.quiz.rows.length, (v) => `${Math.round(v * 100)}%`)],
    ["Reads", cell((m) => m.results.quick.reading, Math.round)], ["Writes", cell((m) => m.results.quick.writing, Math.round)], ["Edits", cell((m) => m.results.quick.editing, Math.round)], ["Remembers", cell((m) => m.context, tokens)], ["Memory left", cell((m) => m.results.quick.free, gb)]];
  return h("details", { class: "compare", open: comparing }, h("summary", { onclick: () => { comparing = !comparing; } }, "Compare them"), h("div", { class: "table-box" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Model"), columns.map(([name]) => h("th", { class: "num" }, name)))), h("tbody", {}, rows.map((m) => h("tr", {}, h("td", {}, m.name), columns.map(([, show]) => show(m))))))), h("p", { class: "faint small" }, "Speeds are tokens a second, from the last Test. Coding counts only compare when both tests were the same length."));
}

function details(m) {
  const quick = m.results?.quick, tuned = m.results?.tuned, name = h("input", { type: "text", value: m.name, "aria-label": "Name" }), run = async (path, body) => { if (await post(path, body)) { sheet.close(); refresh(); } };
  const roles = h("div", { class: "row wrap" }, Object.entries(ROLES).map(([key, [title, about]]) => h("button", { class: "chip", title: about, "aria-pressed": String(m.roles.includes(key)), disabled: m.roles.includes(key), onclick: () => run("shop-role", { role: key, key: m.key }) }, m.roles.includes(key) && icon("check"), title)));
  const sheet = showSheet(m.name, [
    m.mine && h("div", { class: "row" }, name, h("button", { onclick: () => run("shop-rename", { key: m.key, name: name.value }) }, "Rename")),
    !m.private && h("div", {}, h("h3", {}, "What it does for the agent"), h("p", { class: "muted small" }, "Press a job to give it to this model. In a chat you can pick any model."), roles),
    quick && h("div", {}, h("h3", {}, `Test: ${quick.right} of ${quick.of} right`), h("p", { class: "muted small" }, `${speeds(quick)}. It loaded in ${Math.round(quick.loading)} s and left ${gb(quick.free)} of memory free.`), h("div", { class: "checks" }, quick.answers.map((a) => h("div", { class: a.right ? "yes" : "no" }, icon(a.right ? "check" : "cross"), h("div", { class: "small break" }, a.question, h("div", { class: "faint" }, a.answer || "No answer")))))),
    m.results?.quiz && h("div", {}, h("h3", {}, "Knowledge test"), knowledge(m.results.quiz.rows, true)),
    m.results?.code && h("div", {}, h("h3", {}, "Coding test"), solved(m.results.code.rows, true)),
    tuned && h("div", {}, h("h3", {}, "Tuning"), tried(tuned.trials)),
    h("div", {}, h("h3", {}, "Settings"), h("p", { class: "mono small break muted" }, `${m.file}\n${m.program}\n${m.flags.join(" ")}`)),
    h("div", { class: "row wrap" }, m.results && h("button", { onclick: () => copy(report(m)) }, icon("copy"), "Copy a report"), m.tuned && h("button", { onclick: () => run("shop-keep", { key: m.key, better: false }) }, icon("back"), "Undo the tuning"), m.mine && h("button", { class: "danger", title: "The file stays on your disk", onclick: () => run("shop-unlink", { key: m.key }) }, icon("cross"), "Unlink")),
  ], true);
}

/** What a knowledge test found, by kind, and what it got wrong. */
function knowledge(rows, open = false) {
  const kinds = {}; for (const r of rows) (kinds[r.kind] ||= []).push(r.right);
  const wrong = rows.filter((r) => !r.right);
  return h("div", { class: "checks" }, h("p", { class: "small muted num" }, Object.entries(kinds).map(([name, all]) => `${name[0].toUpperCase()}${name.slice(1)}: ${all.filter(Boolean).length} of ${all.length}`).join(" · ")),
    ...(open ? wrong : wrong.slice(-3)).map((r) => h("div", { class: "no" }, icon("cross"), h("div", { class: "small break" }, r.question, h("div", { class: "faint" }, r.answer || "No answer")))));
}
/** Everything that was measured, as text to keep or to give to somebody who picks models. */
function report(m) {
  const { quick, code, quiz, tuned } = m.results, out = [`# ${m.name}`, `File: ${m.file.split(/[\\/]/).pop()}, ${gb(m.mb)}, remembers ${m.context} tokens`, `Flags: ${m.flags.join(" ")}`, `Computer: ${view.chips.join(", ") || "unknown"}`];
  if (quick) out.push("", "## Test", `${quick.right} of ${quick.of} right. It ${speeds(quick)}. Loaded in ${quick.loading} s, ${quick.free} MB free.`);
  if (quiz) { const kinds = {}; for (const r of quiz.rows) (kinds[r.kind] ||= []).push(r.right); out.push("", "## Knowledge", ...Object.entries(kinds).map(([k, all]) => `- ${k}: ${all.filter(Boolean).length} of ${all.length}`)); }
  if (code) out.push("", `## Coding (${code.length})`, totals(code.rows), "", "| Language | Task | Solved | Seconds | Tokens |", "|---|---|---|---|---|", ...code.rows.map((r) => `| ${r.language} | ${r.task} | ${r.passed_on ? `try ${r.passed_on}` : "no"} | ${r.seconds} | ${r.tokens || ""} |`));
  if (tuned) out.push("", `## Tuning${tuned.gain ? `: ${tuned.gain}× as fast` : ""}`, "| Tried | Seconds for the same work | Reads | Writes | Edits | |", "|---|---|---|---|---|---|", ...tuned.trials.map((t) => `| ${t.name} | ${t.seconds ?? ""} | ${t.reading ?? ""} | ${t.writing ?? ""} | ${t.editing ?? ""} | ${t.won ? "better" : t.note || ""} |`));
  return out.join("\n");
}
/** Solved tasks alone say little: a slow model that solves one more may still be the worse one. */
const totals = (rows) => { const all = (f) => rows.reduce((sum, r) => sum + (r[f] || 0), 0), time = all("seconds"); return `${rows.filter((r) => r.passed_on).length} of ${rows.length} solved, ${rows.filter((r) => r.passed_on === 1).length} on the first try, in ${time > 120 ? `${Math.round(time / 60)} min` : `${time} s`}${all("tokens") ? ` and ${all("tokens").toLocaleString("en")} tokens` : ""}`; };

function card(m, busy) {
  const quick = m.results?.quick, better = m.results?.tuned?.better && !m.tuned, gain = m.results?.tuned?.gain;
  return h("article", { class: "model-card" },
    h("div", { class: "row" }, h("h3", { class: "grow clip", title: m.file }, m.name), m.private && h("span", { class: "pill" }, "Private mode only"), m.tuned && h("span", { class: "pill good" }, "Tuned"), h("button", { class: "quiet small", onclick: () => details(m) }, "Details")),
    h("div", { class: "small muted num" }, m.ready ? [gb(m.mb), `remembers ${tokens(m.context)} tokens`, m.sees && "sees pictures"].filter(Boolean).join(" · ") : "Its file is missing."),
    m.roles.length > 0 && h("div", { class: "row wrap" }, m.roles.map((r) => h("span", { class: "pill", title: ROLES[r][1] }, ROLES[r][0]))),
    h("div", { class: "small faint num" }, quick ? `${quick.right} of ${quick.of} right · ${speeds(quick)}` : "Not tested yet"),
    better && h("div", { class: "line good small" }, icon("fast"), h("span", { class: "grow" }, gain && gain > 1.03 ? `Tuning found settings that are ${gain}× as fast.` : `Tuning found that it can remember ${tokens(m.results.tuned.better.context)} tokens at about the same speed.`), h("button", { class: "small main", disabled: busy, onclick: async () => { if (await post("shop-keep", { key: m.key, better: true })) refresh(); } }, "Use them")),
    h("div", { class: "row card-foot" }, h("button", { disabled: busy || !m.ready, title: "Eight questions and its speed, in a minute or two", onclick: () => start(m.key, "quick") }, icon("flask"), "Test"), h("button", { disabled: busy || !m.ready, title: "Small programs with known right answers, in up to five languages", onclick: () => plan(m, "code") }, icon("code"), "Coding"), h("button", { disabled: busy || !m.ready, title: "Questions with one right answer, and some that have none", onclick: () => plan(m, "quiz") }, icon("brain"), "Knowledge"), h("button", { disabled: busy || !m.ready, title: "Finds the fastest settings on this computer", onclick: () => plan(m, "tune") }, icon("fast"), "Tune")));
}

function benchCard() {
  const b = view.bench;
  if (!b.key || (!b.working && !b.problem && !b.trials?.length && !b.rows?.length)) return null;
  const part = b.meter?.part || 0, left = part > 0.12 ? (Date.now() / 1000 - b.begun) * (1 - part) / part : 0, doing = { tune: "Tuning", code: "Coding test for", quiz: "Knowledge test for" }[b.mode] || "Testing";
  const over = b.problem ? "not finished" : b.mode === "quiz" ? `${b.rows.filter((r) => r.right).length} of ${b.rows.length} right` : b.mode === "code" ? `${b.rows.filter((r) => r.passed_on).length} of ${b.rows.length} tasks solved` : b.better ? "found better settings" : "its settings are the best already";
  return h("section", { class: "shop-now" }, h("div", { class: "row" }, h("h3", { class: "grow" }, b.working ? `${doing} ${b.name}` : `${b.name}: ${over}`), b.working && h("button", { class: "danger", onclick: () => post("bench-stop") }, icon("stop"), "Stop")),
    b.working && h("div", { class: "small muted" }, `${b.status || "Starting"}${left > 90 ? `. About ${Math.round(left / 60)} min left` : ""}`), b.working && progress(part), b.working && b.battery && !["code", "quiz"].includes(b.mode) && h("div", { class: "line warn small" }, icon("alert"), "This computer runs on its battery, so speeds are lower and less even. Plug it in for a fair result."), b.problem && h("div", { class: "line warn small" }, icon("alert"), b.problem), b.trials?.length > 0 && tried(b.trials), b.rows?.length > 0 && (b.mode === "quiz" ? knowledge(b.rows) : solved(b.rows)),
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
      compared(view.models), view.loose.length > 0 && h("div", { class: "loose" }, h("p", { class: "muted small" }, "Also in your models folder:"), view.loose.map((f) => h("div", { class: "size-row" }, h("span", { class: "grow break small" }, f.name), h("span", { class: "num small faint" }, gb(f.mb)), h("button", { class: "small", onclick: () => link(f.path) }, "Link"))))].filter(Boolean));
    kinds.replaceChildren(segments("Kind", KINDS, kind, (v) => { kind = v; }), segments("Order", ORDERS, order, (v) => { order = v; }));
    results.replaceChildren(...(looking ? [h("p", { class: "muted" }, "Asking Hugging Face…")] : !found ? [h("p", { class: "faint small" }, "Searching asks huggingface.co, and only then goes online. Anyone can put models there, so look at who made one.")] : !found.length ? [h("p", { class: "muted" }, "Nothing found.")]
      : found.map((r) => { const [maker, name] = r.repo.split("/"); return h("button", { class: "found-row", onclick: () => repository(r.repo) }, h("span", { class: "break" }, h("b", {}, name), h("span", { class: "faint small" }, ` by ${maker}`)), h("span", { class: "faint small num" }, [`${many(r.downloads)} downloads`, `${many(r.likes)} likes`, r.context && `${tokens(r.context)} tokens`, r.licence, r.gated && "asks for a sign-in"].filter(Boolean).join(" · "))); })));
    side.replaceChildren(h("h2", {}, "Linked"), ...view.models.map((m) => h("button", { class: "slot-row", title: m.name, onclick: () => details(m) }, h("span", { class: "clip" }, m.name))));
  };
  draw();
  refresh();
  return Object.assign(room, { side });
}
