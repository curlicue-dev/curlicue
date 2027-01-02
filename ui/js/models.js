// The Models section: what is linked, finding more, downloading, testing and tuning. Opening it asks Hugging Face for its list.
import { h, icon, onFrame, plural, size, speedWords, toast } from "./util.js";
import { blindBanner, shareLink } from "./share.js";
import { ask, get, on, post, state, tell, simple } from "./state.js";
import { showSheet } from "./sheets.js";
import { copy } from "./markdown.js";
import { chatsUse, chatWith } from "./talk.js";
import { pictureStart, quickStart } from "./welcome.js";
import { finderPanel, finding } from "./finder.js";

import { swap } from "./motion.js";
const KINDS = { chat: "Chat", code: "Code", sees: "Sees pictures" }, ORDERS = { trendingScore: "Popular now", downloads: "Most downloaded", createdAt: "Newest" };
const ROLES = { planner: ["Planner", "Plans, asks, and checks the work"], coder: ["Coder", "Writes tests and code"], second_coder: ["Second coder", "Takes over when a step keeps failing"], helper: ["Helper", "Small, quick questions"] };
const FITS = { good: ["Fits well", "good"], tight: ["Tight", "warn"], big: ["Too big to be quick", "bad"] };
const JOBS = [["chat", "Chat", "chat"], ["code", "Code", "code"], ["quick", "Speed", "fast"]], SORTS = { usual: "As added", speed: "Speed", parameters: "Parameters" };
let sorting = "usual"; try { sorting = SORTS[localStorage.getItem("models-sort")] ? localStorage.getItem("models-sort") : sorting; } catch { /* it is only a habit */ }
let view = { models: [], pictures: [], loose: [], waiting: [], unfinished: [], load: { state: "idle" }, bench: {}, room: 0, chips: [] }, known = false, draw = null, found = null, looking = false, words = "", kind = "chat", order = "trendingScore", problem = "", comparing = false;

const checking = h("span", { class: "checking small faint", role: "status", hidden: true }, h("i"), "Checking your models");
let asking = 0, lost = "";
async function refresh() {
  asking++;
  if (lost) { lost = ""; draw?.(); }
  checking.hidden = false;
  // the list of the last time is shown at once, and the real one takes its place. Never in private mode
  if (!known && !state.private) get("shop", { old: 1 }).then((old) => { if (!known && old.models) { view = old; known = true; draw?.(); } }, () => { /* then it waits for the real one */ });
  try { view = await get("shop", state.private ? { private: 1 } : {}); known = true; lost = ""; } catch (error) { if (known) toast(error.message); else lost = error.message || "That did not work."; }
  checking.hidden = !--asking;
  draw?.();
}
const redraw = onFrame(() => draw?.());
on("warm", async () => { if (!state.private) lookAtStrata(); if (!known && !state.private) try { let old = await get("shop", { old: 1 }); if (!old.models) old = await get("shop"); if (!known && !state.private && old.models) { view = old; known = true; } } catch { /* it is asked again when it is opened */ } });
let second = null;                       // Strata, the second engine: {here, ours, doing, problem, megabytes, engine}
async function lookAtStrata() { if (simple()) return; try { second = await get("strata"); redraw(); } catch { /* it is only an extra */ } }
on("strata", (message) => { const came = message.here && second && !second.here; second = second && { ...second, ...message }; if (came) toast("Strata is ready. Open Details of a model to try it."); if (came || !message.doing) { lookAtStrata(); refresh(); } redraw(); });
on("engines", (message) => { if (message.doing) redraw(); else { if (message.problem && finding().state !== "on") toast(message.problem); refresh(); } });
on("shop", (message) => {
  if (message.note) toast(message.note);
  if (message.changed) return refresh();
  if (message.load) {
    const before = view.load.state;
    view.load = message.load;
    if (before !== "done" && message.load.state === "done") { toast(message.load.picture ? "It is ready. Open Image to use it." : message.load.key ? "Your model is here. Press “Set it up” to make it quick." : message.load.setup ? "Everything is here. Setting the model up…" : "Downloaded."); refresh(); }
  }
  if (message.bench) { const before = view.bench.working; view.bench = message.bench; if (before && !message.bench.working) refresh(); }
  redraw();
});

const gb = (mb) => `${(mb / 1024).toFixed(1)} GB`, many = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1000 ? `${Math.round(n / 1000)}k` : String(n)), tokens = (n) => `${Math.round(n / 1024)}k`;
const speeds = (r) => [["reads", r.reading], ["writes", r.writing], ["thinks", r.thinking], ["edits", r.editing]].filter(([, v]) => v).map(([name, v]) => `${name} ${Math.round(v)}`).join(" · ") + " tokens a second";
/** The same for people who do not count tokens. MEASURED: a word is about 1.3 of them, and people read about four words a second. */
const wordsOf = (r) => Math.max(1, Math.round((r.writing || 0) / 1.3));
const pace = (r) => { const n = wordsOf(r); return [n < 4 ? "Slow" : n < 10 ? "Good speed" : n < 30 ? "Fast" : "Very fast", `about ${n} word${n === 1 ? "" : "s"} a second`]; };
const progress = (part) => h("div", { class: "bar", role: "progressbar", "aria-valuenow": Math.round(part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": part } }, h("i"));

async function start(key, mode, length = "medium") { if (await post("bench-start", { key, mode, length })) { document.querySelector(".shop-room")?.scrollTo({ top: 0, behavior: "smooth" }); refresh(); } }
async function link(path) { const done = await post("shop-link", { path }); if (done) { toast("Added. Press “Set it up” to make it quick."); refresh(); } }
async function browse() { const picked = await post("browse", { model: true }); if (picked?.folder) link(picked.folder); }

const DRAWS = { pictures: "Pictures", videos: "Videos" };
let turn = 0, asked = 0;
async function search(quiet = false) {
  const mine = ++turn;
  looking = true; problem = ""; draw?.();
  const answer = quiet ? await ask("shop-search", { words, kind, order }) : await post("shop-search", { words, kind, order });
  if (mine !== turn) return;                                     // another search began meanwhile
  looking = false; asked = Date.now(); if (!answer) found = null;
  if (answer?.repo) repository(answer.repo); else if (answer) found = answer.found;
  draw?.();
}

/** One repository: which size, and what goes with it. */
async function repository(repo, paints = kind in DRAWS) {
  if (paints) return painting(repo);
  const waiting = showSheet(repo, h("p", { class: "muted" }, "Looking what is in it…"), true), data = await post("shop-files", { repo });
  if (!waiting.box.isConnected) return;
  if (!data) return waiting.close();
  if (data.draws) return painting(repo);                         // it was looked for among those to talk to
  if (!data.models.length) return showSheet(repo, h("p", { class: "muted" }, "There are no GGUF files in this repository. Many makers have a second one with “GGUF” in its name."));
  const best = data.models.find((m) => m.best), usual = best || data.models[0];
  let chosen = usual;
  const extras = new Set([...data.eyes.slice(0, 1), ...data.helpers.slice(0, 1)]), total = h("span", { class: "muted small grow" }), go = h("button", { class: "main", onclick: async () => { if (await post("shop-download", { repo, files: [...chosen.files, ...[...extras].flatMap((e) => e.files)] })) { sheet.close(); toTop(); refresh(); } } }, icon("save"), "Download");
  const add = () => { const bytes = chosen.bytes + [...extras].reduce((sum, e) => sum + e.bytes, 0); total.textContent = `${size(bytes)} to download. ${size(data.free)} of disk is free.`; };
  const row = (m) => h("label", { class: "size-row" }, h("input", { type: "radio", name: "size", checked: m === chosen, onchange: () => { chosen = m; add(); } }), h("span", { class: "grow break" }, m === best ? h("b", {}, "The best one for this computer") : h("b", {}, m.quant || m.name), h("span", { class: "faint small" }, ` ${m === best ? m.quant || m.name : m.quant ? m.name : ""}`)), h("span", { class: `pill ${m.shared ? "warn" : FITS[m.fits][1]}`, title: m.shared ? "Bigger than your graphics card, so a part of it works from the computer's memory. It uses only a small part of itself for each word, so it stays usable." : null }, m.shared ? "Shared with memory" : FITS[m.fits][0]), h("span", { class: "num small size-of", title: m.table ? `${size(m.table)} of it is a table that is read from your disk. It takes no room on the graphics card.` : null }, size(m.bytes)));
  const others = data.models.filter((m) => m !== usual);
  const extra = (list, title, about) => list.length > 0 && h("label", { class: "size-row" }, h("input", { type: "checkbox", checked: true, onchange: (event) => { if (event.target.checked) extras.add(list[0]); else extras.delete(list[0]); add(); } }), h("span", { class: "grow" }, h("b", {}, title), h("span", { class: "faint small" }, ` ${about}`)), h("span", { class: "num small size-of" }, size(list[0].bytes)));
  add();
  const sheet = showSheet(repo.split("/")[1], [h("p", { class: "muted small" }, `By ${repo.split("/")[0]}. `, h("a", { href: `https://huggingface.co/${repo}`, target: "_blank", rel: "noreferrer" }, "Read about it on Hugging Face")),
    !best && h("div", { class: "line warn small" }, icon("alert"), "No size of this one fits this computer well. It may be slow, or not start."),
    h("div", { class: "sizes", role: "radiogroup", "aria-label": "Size" }, row(usual), others.length > 0 && h("details", {}, h("summary", { class: "small muted" }, `Other sizes (${others.length})`), h("p", { class: "muted small" }, "It is the same model each time. A bigger file is a little cleverer, slower, and needs more memory."), others.map(row))),
    h("div", {}, extra(data.eyes, "Can see pictures", "You can show it photos and screenshots."), extra(data.helpers, "Predictor", "A tiny model that guesses the next words. It can make the big one much faster.")), h("div", { class: "row" }, total, go)], true);
}
/** One that makes pictures or videos: which size. The other files that it needs come along by themselves. */
async function painting(repo) {
  const waiting = showSheet(repo, h("p", { class: "muted" }, "Looking what is in it…"), true), data = await post("shop-painter", { repo });
  if (!waiting.box.isConnected) return;
  if (!data) return waiting.close();
  const read = h("a", { href: `https://huggingface.co/${repo}`, target: "_blank", rel: "noreferrer" }, "Read about it on Hugging Face");
  if (!data.models.length) return showSheet(repo.split("/")[1], [h("p", {}, data.why), h("p", { class: "small" }, read)]);
  const best = data.models.find((m) => m.best), usual = best || data.models[0], total = h("span", { class: "muted small grow" });
  let chosen = usual;
  const about = h("p"), parts = h("p", { class: "muted small" });
  const add = () => { about.textContent = `${chosen.about}.`; parts.textContent = chosen.more > 0 ? `${size(chosen.more)} of other files come along, which it needs to understand your words and to finish the ${data.video ? "video" : "picture"}. Then it is ready in the Image section.` : "Everything else that it needs is here already."; total.textContent = `${size(chosen.bytes + chosen.more)} to download. ${size(data.free)} of disk is free.`; };
  const row = (m) => h("label", { class: "size-row" }, h("input", { type: "radio", name: "size", checked: m === chosen, onchange: () => { chosen = m; add(); } }), h("span", { class: "grow break" }, h("b", {}, m === best ? "The best one for this computer" : m.quant || m.name), h("span", { class: "faint small" }, ` ${m === best || m.quant ? m.name : ""}`)), h("span", { class: `pill ${FITS[m.fits][1]}` }, FITS[m.fits][0]), h("span", { class: "num small size-of" }, size(m.bytes)));
  const others = data.models.filter((m) => m !== usual);
  add();
  const sheet = showSheet(repo.split("/")[1], [about, h("p", { class: "muted small" }, `By ${repo.split("/")[0]}. `, read),
    data.gated && h("div", { class: "line warn small" }, icon("alert"), "Its maker asks for a sign-in on Hugging Face first, so the download will probably be refused."),
    !best && h("div", { class: "line warn small" }, icon("alert"), "No size of this one fits this computer well. It may be very slow, or not work."),
    h("div", { class: "sizes", role: "radiogroup", "aria-label": "Size" }, row(usual), others.length > 0 && h("details", {}, h("summary", { class: "small muted" }, `Other sizes (${others.length})`), h("p", { class: "muted small" }, "A bigger file draws finer details, and needs more memory."), others.map(row))),
    parts,
    h("div", { class: "row" }, total, h("button", { class: "main", onclick: async () => { if (await post("shop-picture", { id: chosen.id })) { sheet.close(); toTop(); refresh(); } } }, icon("save"), "Download"))], true);
}
const toTop = () => document.querySelector(".shop-room")?.scrollTo({ top: 0, behavior: "smooth" });

/** One press for somebody who only wants a good model: the predictor, the fastest settings, and a test. */
async function setUp(m) {
  const place = h("div", { class: "steps-list" }), line = (sign, title, about, end) => h("div", { class: "size-row" }, icon(sign), h("span", { class: "grow" }, h("b", {}, title), h("span", { class: "muted small block" }, about)), end);
  let wants = true, found = m.predictor ? { have: m.predictor } : null;
  const go = h("button", { class: "main", disabled: !found, onclick: async () => {
    const fetch = found?.repo && wants;
    if (await post(...(fetch ? ["shop-download", { repo: found.repo, files: found.files, setup: m.key }] : ["bench-start", { key: m.key, mode: "setup" }]))) { sheet.close(); toTop(); refresh(); }
  } }, icon("fast"), "Start");
  const show = () => {
    go.disabled = !found;
    place.replaceChildren(
      !found ? line("globe", "1. Predictor", "Looking on Hugging Face for one that belongs to this model…")
        : found.have ? line("check", "1. Predictor", found.have === "inside" ? "This model has one built in. It only has to be switched on." : "It is here already.")
        : found.repo ? line("save", "1. Predictor", "A tiny model that guesses the next words. It can make this one much faster.", h("label", { class: "row small" }, h("input", { type: "checkbox", checked: wants, onchange: (event) => { wants = event.target.checked; } }), `Download ${size(found.bytes)}`))
        : line("check", "1. Predictor", `${found.why} It will try guessing from words it saw before instead.`),
      line("fast", "2. Fastest settings", "Tries a few, measures each one, and keeps what is really quicker on this computer."),
      line("flask", "3. Test", "Eight short questions, to see that it still answers well."));
  };
  const sheet = showSheet(`Set up ${m.name}`, [h("p", { class: "muted" }, "Curlicue makes this model as quick as it can be here. You do not have to choose anything."), place,
    h("p", { class: "faint small" }, "Usually 5 to 20 minutes, longer with a big model. Chats wait until it is done, and you can stop at any time. Plug a laptop in first."), h("div", { class: "row" }, h("span", { class: "grow" }), go)], true);
  show();
  if (!found) { found = await post("shop-predictor", { key: m.key }) || { why: "It could not be looked up just now." }; if (sheet.box.isConnected) show(); }
}

/** Everything that can be measured, for who wants to know more. */
function tests(m) {
  const choice = (sign, title, about, run) => h("button", { class: "test-row", onclick: () => { sheet.close(); run(); } }, icon(sign), h("span", {}, h("b", {}, title), h("span", { class: "muted small block" }, about)));
  const sheet = showSheet(`Test ${m.name}`, h("div", { class: "test-list" },
    choice("flask", "Quick test", "Eight questions and its speed. A minute or two.", () => start(m.key, "quick")),
    choice("brain", "Knowledge", "Science, history, places and daily life, and things that do not exist.", () => plan(m, "quiz")),
    choice("note", "How much it remembers", "Fills longer and longer texts, until one does not fit on this computer. A few minutes, longer for a big one.", () => start(m.key, "context")),
    choice("code", "Coding", "It writes small programs that are run and checked.", () => plan(m, "code")),
    choice("cap", "Official coding test", "HumanEval: 164 small Python tasks that most makers of models publish a score for.", () => plan(m, "examcode")),
    choice("cap", "Official maths test", "GSM8K: 1,319 word problems from school.", () => plan(m, "exammaths")),
    !m.engine && choice("fast", "Look for faster settings", "What “Set it up” does, but you choose how thorough, and whether to use what it finds.", () => plan(m, "tune"))), true);
}

async function remove(m, path = "shop-delete") {
  const what = await post(path, { key: m.key });
  if (!what) return;
  const sheet = showSheet(`Delete ${m.name}?`, [h("p", {}, `This frees ${size(what.bytes)}. To use it again you would have to download it again.`), h("p", { class: "faint small break" }, what.files.join(", ")),
    h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: () => sheet.close() }, "Keep it"), h("button", { class: "danger", onclick: async () => { if (await post(path, { key: m.key, sure: true })) { sheet.close(); toast(`${m.name} is deleted.`); refresh(); } } }, icon("cross"), "Delete"))]);
}

/** Every setting that was tried, the quickest with the longest bar. */
/** How much a model remembers, in words for everybody. A page has about 500 words, and a word is about one and a third tokens. */
const pages = (context) => { const n = context / 667; return `about ${n < 20 ? Math.round(n) : Math.round(n / 5) * 5} pages`; };
/** All settings together against none. The work is the same mix of reading, writing, thinking and editing. */
const PARTS = [["writing", "writes"], ["reading", "reads"], ["editing", "edits"], ["thinking", "thinks"]];
const againstPlain = (p) => p?.gain && p.gain < 1.05 ? simple() ? "It was already as fast as it gets here." : `About as fast as plain llama.cpp with nothing set (${p.gain}×): this model ran well from the start.` : p?.gain ? simple() ? `${p.gain} times as fast as without any settings.` : `${p.gain}× as fast as plain llama.cpp with nothing set, for the same work. ${PARTS.filter(([key]) => p[key]).map(([key, word]) => `${word} ${p[key]}×`).join(", ").replace(/^./, (c) => c.toUpperCase())}.` : p?.note ? `Plain llama.cpp could not be compared: ${p.note}.` : "";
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
  }), open && rows.map((r) => h("details", {}, h("summary", { class: "small" }, `${r.language}, ${r.task}: ${r.skipped ? "not reached" : `${words[r.passed_on ? 3 - r.passed_on : 0].toLowerCase()}${!r.passed_on && r.passed ? `, but ${r.passed} of ${r.of} answers right` : ""}, ${r.seconds} s`}`), r.tries?.length > 1 && [h("p", { class: "small muted break" }, `First try, ${r.tries[0].passed} of ${r.of} answers right. ${r.tries[0].problem}`), h("pre", { class: "small code-answer" }, r.tries[0].code || "No code"), h("p", { class: "small muted" }, "Second try:")], r.problem && h("p", { class: "small muted break" }, r.problem), h("pre", { class: "small code-answer" }, r.code || "No code"))));
}

const LENGTHS = { short: "Short", medium: "Medium", long: "Long" };
const PLANS = {
  tune: { title: "Tune", about: "Tries one setting at a time and measures it, always on the same work: reading, writing code in a few languages, thinking and editing. The winner runs against your old settings once more. Nothing changes until you say so.",
    short: ["The other llama.cpp builds you have, the best predictor, and guessing from words it saw before.", 7, 700], medium: ["Also every predictor, how far to guess ahead, how much to read at once, and a longer memory. Then one long text, to see that it holds.", 19, 1100], long: ["Also more steps in between, three languages, and longer texts. Best while you do something else.", 28, 1300] },
  code: { title: "Coding test", about: "Small programs with known right answers. What it writes runs in the sandbox, and it gets one second try with the error message.",
    short: ["4 tasks in Python and JavaScript.", 4, 900], medium: ["8 tasks in Python and JavaScript, and one each in C++, Rust and C# if their tools are here.", 11, 900], long: ["20 tasks in Python and JavaScript, the hard ones too, and two in each other language.", 26, 1100] },
};
PLANS.quiz = { title: "Knowledge test", about: "Short questions with one right answer: science, history, places, culture and daily life. A few are about things that do not exist, and then it should say so instead of making something up.",
  short: ["18 questions, three of each kind.", 18, 40], medium: ["All 54 questions.", 54, 40] };
const OFFICIAL = "The questions come from their makers' own pages and are asked once, without a second try, so the score can stand beside others. ";
PLANS.examcode = { title: "Official coding test", about: `${OFFICIAL}What it writes runs in the sandbox, against the first tests of HumanEval and the stricter ones of HumanEval+.`,
  short: ["50 of them, a fair sample. The score is an estimate, and says how sure it is.", 50, 350], long: ["All 164. Only this is the real score.", 164, 350] };
PLANS.exammaths = { title: "Official maths test", about: `${OFFICIAL}Only the number at the end counts.`,
  short: ["50 of them, a fair sample. The score is an estimate, and says how sure it is.", 50, 250], long: ["All 1,319. Only this is the real score. Best over night.", 1319, 250] };
/** One official test: its scores as bars, with the part that is not sure yet drawn lighter. */
function examScore(e) {
  return h("div", { class: "exam" }, e.scores.map((s) => h("div", { class: "exam-row" }, h("b", {}, s.name), h("div", { class: "exam-bar", role: "img", "aria-label": `${s.percent}%`, vars: { "--at": s.percent, "--low": s.low, "--high": s.high } }, h("i"), h("u")), h("b", { class: "num" }, `${s.percent}%`), h("span", { class: "small faint num" }, e.asked < e.of ? `between ${s.low} and ${s.high}% with all questions` : `${s.right} of ${e.of} right`))),
    h("p", { class: "small muted" }, e.asked < e.of ? `${e.asked} of ${e.of} questions so far. Start it again to go on from here.` : "All questions, so this is its real score.", e.thinking === undefined ? "" : e.thinking ? " It thought before it answered." : " Without thinking first."));
}
function official(m) {
  const all = Object.values(m.results?.exams || {}), place = h("div"), ask = h("button", { class: "small", onclick: async () => { ask.disabled = true; const found = await post("shop-published", { key: m.key }); ask.disabled = false; if (found) { ask.remove(); place.replaceChildren(published(found)); } } }, icon("globe"), "What others measured");
  return h("div", {}, h("h3", {}, "Official tests"), all.length ? all.map((e) => [examScore(e), e.wrong?.length > 0 && h("details", {}, h("summary", { class: "small muted" }, "What it got wrong"), e.wrong.map((r) => h("details", {}, h("summary", { class: "small" }, `${r.id}: ${r.problem}`), h("pre", { class: "small code-answer" }, r.ask), h("pre", { class: "small code-answer" }, r.answer || "No answer"))))]) : h("p", { class: "muted small" }, "None yet. They are under Test."), ask, place);
}
/** Scores from Hugging Face. They were measured elsewhere, so they never stand among our own. */
function published({ rows, why, asked }) {
  if (!rows?.length) return h("p", { class: "muted small" }, why || "Nobody has published scores for this model on Hugging Face.");
  const names = [...new Set(rows.map((r) => r.model))], date = (d) => d && new Date(d).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
  return h("div", {}, h("p", { class: "small muted" }, `Published on Hugging Face for ${asked.join(" and ")}. Others measured these, on their computers and with their settings, mostly with the full-size model and long thinking. The smaller file that runs here can be a little worse.`),
    names.map((name) => h("div", { class: "table-box" }, h("table", { class: "published" }, h("thead", {}, h("tr", {}, h("th", {}, name), h("th", { class: "num" }, "Score"), h("th", {}, "From"))), h("tbody", {}, rows.filter((r) => r.model === name).map((r) => h("tr", { title: r.notes }, h("td", {}, r.test, r.part && h("div", { class: "faint small" }, r.part.replace(/[_-]+/g, " "))), h("td", { class: "num" }, String(r.value)), h("td", { class: "small" }, r.link ? h("a", { href: r.link, target: "_blank", rel: "noreferrer" }, r.source || "Source") : r.source || "Not said", h("div", { class: "faint" }, [date(r.date), r.checked && "checked by Hugging Face"].filter(Boolean).join(" · "))))))))));
}
/** How long, before it starts. */
function plan(m, mode) {
  const p = PLANS[mode], speed = m.results?.quick?.writing || 0;
  const minutes = ([, times, words]) => { const n = times * (words / speed + (mode === "tune" ? 8 : mode === "quiz" || mode.startsWith("exam") ? 1 : 5)) / 60; return n < 1.5 ? "about a minute" : n < 90 ? `about ${Math.round(n < 10 ? n : n / 5) * (n < 10 ? 1 : 5)} minutes` : `about ${Math.round(n / 60)} hours`; };
  const sheet = showSheet(`${p.title}: ${m.name}`, [h("p", { class: "muted small" }, p.about), h("div", { class: "lengths" }, Object.entries(LENGTHS).filter(([key]) => p[key]).map(([key, name]) => h("button", { class: "length", onclick: () => { sheet.close(); start(m.key, mode, key); } }, h("b", {}, name), h("span", { class: "small muted" }, p[key][0], mode === "code" && m.results?.code_part?.length === key && ` ${m.results.code_part.rows.length} are done already: it goes on from there.`, mode.startsWith("exam") && m.results?.exams?.[mode] && ` ${m.results.exams[mode].asked} are done already: it goes on from there.`), h("span", { class: "small faint num" }, speed ? minutes(p[key]) : "Press Test first to see how long")))),
    h("p", { class: "faint small" }, "Plug a laptop in first: on its battery it is slower, and less even. You can stop at any time.")], true);
}

/** Which model is best at what, side by side. */
function compared(models) {
  const rows = models.filter((m) => m.results?.quick);
  if (rows.length < 2) return null;
  const code = (m) => m.results.code?.rows, best = (f) => Math.max(...rows.map((m) => f(m) || 0)), cell = (f, show) => (m) => h("td", { class: f(m) && f(m) === best(f) ? "num best" : "num" }, f(m) ? show(f(m), m) : "–");
  const columns = [["Questions", cell((m) => m.results.quick.right, (v, m) => `${v} of ${m.results.quick.of}`)], ["Coding", cell((m) => code(m) && code(m).filter((r) => r.passed_on).length / code(m).length, (v, m) => `${code(m).filter((r) => r.passed_on).length} of ${code(m).length}`)],
    ["Knows", cell((m) => m.results.quiz && m.results.quiz.rows.filter((r) => r.right).length / m.results.quiz.rows.length, (v) => `${Math.round(v * 100)}%`)],
    ["Reads", cell((m) => m.results.quick.reading, Math.round)], ["Writes", cell((m) => m.results.quick.writing, Math.round)], ["Edits", cell((m) => m.results.quick.editing, Math.round)], ["HumanEval", cell((m) => m.results.exams?.examcode?.scores[0].percent, (v, m) => `${Math.round(v)}%${m.results.exams.examcode.asked < 164 ? " ±" : ""}`)], ["GSM8K", cell((m) => m.results.exams?.exammaths?.scores[0].percent, (v, m) => `${Math.round(v)}%${m.results.exams.exammaths.asked < 1319 ? " ±" : ""}`)], ["Remembers", cell((m) => m.context, tokens)], ["Memory left", cell((m) => m.results.quick.free, gb)]];
  return h("details", { class: "compare", open: comparing }, h("summary", { onclick: () => { comparing = !comparing; } }, "Compare them"), h("div", { class: "table-box" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Model"), columns.map(([name]) => h("th", { class: "num" }, name)))), h("tbody", {}, rows.map((m) => h("tr", {}, h("td", {}, m.name), columns.map(([, show]) => show(m))))))), h("p", { class: "faint small" }, "Speeds are tokens a second, from the last Test. Coding counts only compare when both tests were the same length."));
}

let computers = { computers: [], rows: [] };
async function lookAtComputers() { if (!state.sync?.address || simple()) return; try { computers = await get("devices"); draw?.(); } catch { /* it is only an extra */ } }
on("sync", () => { if (state.sync?.state === "ok") lookAtComputers(); });
const THERE = { good: "Should fit", tight: "Only just fits", big: "Too big" };
/** Every model on every computer of yours: how fast it was there, or whether it should fit. */
function sideBySide() {
  const { computers: all, rows } = computers;
  if (all.length < 2 || !rows.length) return null;
  const about = (c) => [c.chip, c.card ? `${c.card} GB` : `${c.ram} GB shared`].filter(Boolean).join(", ");
  return h("section", { class: "shop-part devices" }, h("h2", {}, "Your computers"), h("p", { class: "muted small" }, "What Test and Find my best model measured on each. Where a model was not tried, its size tells whether it should fit."),
    h("div", { class: "table-box" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Model"), all.map((c, i) => h("th", { title: about(c) }, c.name, h("div", { class: "faint small" }, i ? about(c) : `This one · ${about(c)}`), i > 0 && h("button", { class: "quiet small", title: `Take ${c.name} off this list. It comes back when it syncs again`, onclick: async () => { await post("device-forget", { id: c.id }); lookAtComputers(); } }, "Remove"))))),
      h("tbody", {}, rows.map((r) => { const best = Math.max(...r.cells.map((c) => c.writes)); return h("tr", {}, h("td", {}, r.name, h("div", { class: "faint small num" }, gb(r.mb))), r.cells.map((c) => h("td", { class: c.writes && c.writes === best ? "num best" : "num" }, c.big ? "Too big to run" : c.writes ? [`${Math.round(c.writes)} tokens a second`, h("div", { class: "faint small" }, `${c.right} of ${c.of} right`)] : h("span", { class: c.has ? "" : "faint" }, c.has ? "There, not tested yet" : THERE[c.fits] || "–")))); })))));
}

function details(m) {
  const quick = m.results?.quick, tuned = m.results?.tuned, name = h("input", { type: "text", value: m.name, "aria-label": "Name" }), run = async (path, body) => { if (await post(path, body)) { sheet.close(); refresh(); } };
  const roles = h("div", { class: "row wrap" }, Object.entries(ROLES).map(([key, [title, about]]) => h("button", { class: "chip", title: about, "aria-pressed": String(m.roles.includes(key)), disabled: m.roles.includes(key), onclick: () => run("shop-role", { role: key, key: m.key }) }, m.roles.includes(key) && icon("check"), title)));
  const sheet = showSheet(m.name, [
    m.mine && h("div", { class: "row" }, name, h("button", { onclick: () => run("shop-rename", { key: m.key, name: name.value }) }, "Rename")),
    !m.private && h("div", {}, h("h3", {}, "What it does for the agent"), h("p", { class: "muted small" }, "Press a job to give it to this model. In a chat you can pick any model."), roles),
    m.results?.big && h("div", { class: "line warn" }, icon("alert"), "It was too big to run here the last time: there was not enough free memory for it."),
    quick && h("div", {}, h("h3", {}, `Test: ${quick.right} of ${quick.of} right`), h("p", { class: "muted small" }, `${speeds(quick)}. It loaded in ${Math.round(quick.loading)} s and left ${gb(quick.free)} of memory free.`), h("div", { class: "checks" }, quick.answers.map((a) => h("div", { class: a.right ? "yes" : "no" }, icon(a.right ? "check" : "cross"), h("div", { class: "small break" }, a.question, h("div", { class: "faint" }, a.answer || "No answer")))))),
    m.results?.quiz && h("div", {}, h("h3", {}, "Knowledge test"), knowledge(m.results.quiz.rows, true)),
    !m.private && official(m),
    m.results?.code && h("div", {}, h("h3", {}, "Coding test"), solved(m.results.code.rows, true)),
    tuned && h("div", {}, h("h3", {}, "Tuning"), tuned.advice && h("p", { class: "muted small" }, tuned.advice), againstPlain(tuned.plain) && h("p", { class: "small" }, againstPlain(tuned.plain)), tried(tuned.trials)),
    h("div", {}, h("h3", {}, "Settings"), h("p", { class: "mono small break muted" }, `${m.file}\n${m.program}\n${m.flags.join(" ")}`)),
    h("div", { class: "row wrap" }, m.results && h("button", { onclick: () => copy(report(m)) }, icon("copy"), "Copy a report"), m.strata && !m.private && !simple() && !view.models.some((x) => x.engine && x.file === m.file) && h("button", { title: "Links the same file a second time, run by the Strata on this computer. Then compare the two with Tests", onclick: () => run("shop-strata", { key: m.key }) }, icon("split"), "Try it with Strata"), m.tuned && h("button", { onclick: () => run("shop-keep", { key: m.key, better: false }) }, icon("back"), "Undo the tuning"), m.mine && h("button", { class: "danger", title: "Takes it out of the list. The file stays on your disk", onclick: () => run("shop-unlink", { key: m.key }) }, icon("cross"), "Unlink"), m.mine && h("button", { class: "danger", onclick: () => remove(m) }, icon("cross"), "Delete from disk")),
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
  if (tuned) out.push("", `## Tuning${tuned.gain ? `: ${tuned.gain}× as fast` : ""}`, ...(tuned.plain ? [againstPlain(tuned.plain), ""] : []), "| Tried | Seconds for the same work | Reads | Writes | Edits | |", "|---|---|---|---|---|---|", ...tuned.trials.map((t) => `| ${t.name} | ${t.seconds ?? ""} | ${t.reading ?? ""} | ${t.writing ?? ""} | ${t.editing ?? ""} | ${t.won ? "better" : t.note || ""} |`));
  return out.join("\n");
}
/** Solved tasks alone say little: a slow model that solves one more may still be the worse one. */
const totals = (rows) => { const all = (f) => rows.reduce((sum, r) => sum + (r[f] || 0), 0), time = all("seconds"); return `${rows.filter((r) => r.passed_on).length} of ${rows.length} solved, ${rows.filter((r) => r.passed_on === 1).length} on the first try, in ${time > 120 ? `${Math.round(time / 60)} min` : `${time} s`}${all("tokens") ? ` and ${all("tokens").toLocaleString("en")} tokens` : ""}`; };

/** A model that draws. */
/** One that came without its other files, so it cannot draw yet. */
const half = (m) => h("div", { class: "line warn small half" }, icon("alert"), h("span", { class: "grow break" }, h("b", {}, m.name), m.id ? ` is here, but it cannot make ${m.video ? "videos" : "pictures"} yet: ${m.more > 0 ? `${size(m.more)} of other files that it needs are missing.` : "it is not connected."}` : " makes pictures or videos, but Curlicue does not know how to use this one. Another version of it may work: search under “For videos” or “For pictures”."),
  m.id && h("button", { class: "small main", onclick: async () => { if (await post("shop-picture", { id: m.id })) { toTop(); refresh(); } } }, icon("save"), "Finish it"));
const painter = (m) => h("article", { class: "model-card" }, h("div", { class: "row" }, h("h3", { class: "grow clip" }, m.name), h("span", { class: "pill" }, m.makes === "video" ? "Videos" : "Pictures")),
  h("div", { class: "small muted num" }, [m.mb >= 100 && gb(m.mb), m.makes !== "video" && (m.edit === "reference" ? "draws, and changes a picture as you say" : m.edit ? "draws, and paints over a picture" : "draws")].filter(Boolean).join(" · ")),
  h("div", { class: "row wrap card-foot" }, h("button", { class: "main", onclick: () => tell("go", { to: "image", text: "" }) }, icon("image"), m.makes === "video" ? "Make a video" : "Draw"), m.mine && h("button", { class: "quiet", onclick: () => remove(m, "shop-picture-delete") }, icon("cross"), "Delete")));

const billions = (n) => `${n >= 1e10 ? Math.round(n / 1e9) : (n / 1e9).toFixed(1).replace(/\.0$/, "")} billion parameters`;
/** In the order that the user likes. What is not known yet goes last. */
const ordered = (models) => sorting === "usual" ? models : [...models].sort((a, b) => sorting === "speed" ? (b.speed?.now || 0) - (a.speed?.now || 0) : (b.parameters || 0) - (a.parameters || 0));

/** Makes a model the one for a job, or lets the test decide again. Chats and the agent begin with it from now on. */
async function giveJob(job, name, m) {
  const held = view.picks?.find((p) => p.key === m.key), key = held?.mine?.includes(name) ? "" : m.key;
  const made = await post("finder", { do: "job", job, key });
  if (!made) return;
  const began = (to) => { if (job === "chat") return chatsUse(to); if (job === "code") { const was = localStorage.getItem("coder-model") || ""; localStorage.setItem("coder-model", to); return was; } return ""; };
  const was = key ? began(key) : "";
  view.picks = made.picks; draw?.();
  toast(key ? `${m.name} is your model for ${name.toLowerCase()} now.` : `${name} is no longer set by you. The test decides again.`, async () => {
    const undone = await post("finder", { do: "job", job, key: made.before, agent: made.agent });
    if (undone) { if (key) began(was); view.picks = undone.picks; draw?.(); }
  });
}
function jobsOf(m) {
  const held = view.picks?.find((p) => p.key === m.key);
  return h("div", { class: "row wrap small job-row", role: "group", "aria-label": `What ${m.name} is for` }, h("span", { class: "muted" }, "Use for"), JOBS.map(([job, name, sign]) => { const on = held?.jobs.includes(name), mine = held?.mine?.includes(name);
    return h("button", { class: "chip", "aria-pressed": String(Boolean(on)), title: mine ? "Chosen by you. Press to let the test decide again" : on ? "Chosen by the test. Press to keep it, whatever later tests say" : `Make this your model for ${name.toLowerCase()}`, onclick: () => giveJob(job, name, m) }, icon(sign), name, mine && icon("check")); }));
}

function card(m, busy) {
  const quick = m.results?.quick, better = m.results?.tuned?.better && !m.tuned, gain = m.results?.tuned?.gain;
  return h("article", { class: "model-card", "data-id": m.key },
    h("div", { class: "row" }, h("h3", { class: "grow clip", title: m.file }, m.name), m.private && h("span", { class: "pill" }, "Private mode only"), m.engine && h("span", { class: "pill", title: "Another program than llama.cpp runs this one" }, "Strata"), m.tuned && h("span", { class: "pill good" }, simple() ? "Made fast" : "Tuned"), h("button", { class: "quiet small", onclick: () => details(m) }, "Details")),
    h("div", { class: "small muted num" }, m.ready ? [gb(m.mb), m.parameters > 0 && !simple() && billions(m.parameters), simple() ? `remembers ${pages(m.context)}` : `remembers ${tokens(m.context)} tokens`, !simple() && m.results?.limit?.most > m.context && `up to ${tokens(m.results.limit.most)} fit here`, m.sees && "sees pictures"].filter(Boolean).join(" · ") : "Its file is missing."),
    !simple() && m.roles.length > 0 && h("div", { class: "row wrap" }, m.roles.map((r) => h("span", { class: "pill", title: ROLES[r][1] }, ROLES[r][0]))),
    quick ? h("div", { class: "small" }, h("b", {}, pace(quick)[0]), h("span", { class: "muted" }, ` · ${speedWords(m.speed, simple()) || pace(quick)[1]} · ${quick.right} of ${quick.of} test questions right`)) : h("div", { class: "small muted" }, m.engine ? "New. The first start can take many minutes: Strata prepares the model then." : "New. Set it up once, and it finds out how to run it fastest here."),
    better && h("div", { class: "line good small" }, icon("fast"), h("span", { class: "grow" }, gain && gain > 1.03 ? simple() ? `It can be ${gain} times as fast here.` : `Tuning found settings that are ${gain}× as fast.` : simple() ? "It can keep longer chats in mind here, at about the same speed." : `Tuning found that it can remember ${tokens(m.results.tuned.better.context)} tokens at about the same speed.`), h("button", { class: "small main", disabled: busy, onclick: async () => { if (await post("shop-keep", { key: m.key, better: true })) refresh(); } }, "Use them")),
    !simple() && m.ready && !m.private && !state.private && view.models.length > 1 && jobsOf(m),
    h("div", { class: "row wrap card-foot" }, !quick && h("button", { class: "main", disabled: busy || !m.ready, onclick: () => (m.engine ? start(m.key, "quick") : setUp(m)) }, icon(m.engine ? "flask" : "fast"), m.engine ? "Test it" : "Set it up"),
      h("button", { class: quick ? "main" : "", disabled: !m.ready || view.restart, title: view.restart ? "Open Curlicue again first" : null, onclick: () => chatWith(m.key) }, icon("chat"), "Chat"),
      quick && !m.engine && !m.tuned && !better && !m.results?.tuned && h("button", { disabled: busy || !m.ready, onclick: () => setUp(m) }, icon("fast"), "Make it faster"), !simple() && h("button", { class: "quiet", disabled: busy || !m.ready, onclick: () => tests(m) }, icon("flask"), "Tests")));
}

let showing = false;                                             // the list of what a set-up tried
function setupResult(b) {
  const q = b.quick || {}, [word, speed] = pace(q), m = view.models.find((x) => x.key === b.key);
  return h("div", { class: "row wrap" }, h("p", { class: "grow" }, `${word}: it writes ${speed}. ${b.plain?.gain > 1.03 ? `${simple() ? "That is " : ""}${againstPlain(b.plain)} ` : b.kept && b.gain > 1.03 ? `That is ${b.gain}× as fast as without its new settings. ` : b.kept ? "" : "Its settings were the best already. "}It got ${q.right} of ${q.of} test questions right.${simple() && m ? ` It remembers ${pages(m.context)} of a chat.` : ""}`), m && h("button", { class: "main", disabled: view.restart, onclick: () => chatWith(m.key) }, icon("chat"), "Chat with it"));
}
function limitResult(b) {
  const { most, clear, failed } = b.limit, m = view.models.find((x) => x.key === b.key);
  return h("div", { class: "row wrap" }, h("p", { class: "grow" }, `${failed ? `${tokens(failed)} did not fit or left too little free. ` : ""}${clear === most ? "It found everything in a full text of that length." : clear ? `It found everything up to ${tokens(clear)} tokens, and overlooks things in longer texts.` : "It overlooked things in the long text."}`),
    m && !m.private && most !== m.context && h("button", { class: "main", onclick: async () => { if (await post("talk-context", { model: m.key, size: most })) toast(`Chat now uses ${tokens(most)} tokens for ${m.name}. You can change it below the chat.`); } }, `Use ${tokens(most)} in Chat`));
}
const shortMemory = (b) => { const m = view.models.find((x) => x.key === b.key); return m && m.context <= 4096 && h("div", { class: "line warn small" }, icon("alert"), "Memory is tight, so it only remembers a short conversation. A smaller model, or closing other apps and setting it up again, helps."); };
function benchCard() {
  const b = view.bench;
  if (!b.key || (!b.working && !b.problem && !b.trials?.length && !b.rows?.length && !b.exam)) return null;
  const part = b.meter?.part || 0, left = part > 0.12 ? (Date.now() / 1000 - b.begun) * (1 - part) / part : 0, doing = { setup: "Setting up", tune: "Tuning", code: "Coding test for", quiz: "Knowledge test for", context: "Memory test for", examcode: "Official coding test for", exammaths: "Official maths test for" }[b.mode] || "Testing";
  const over = b.problem ? "not finished" : b.exam ? `${b.exam.scores[0].name} ${b.exam.scores[0].percent}%${b.exam.asked < b.exam.of ? ", estimated" : ""}` : b.mode === "quiz" ? `${b.rows.filter((r) => r.right).length} of ${b.rows.length} right` : b.mode === "code" ? `${b.rows.filter((r) => r.passed_on).length} of ${b.rows.length} tasks solved` : b.mode === "context" ? (b.done ? (b.limit?.most ? `remembers up to ${tokens(b.limit.most)} tokens here` : "no length held") : "stopped") : b.mode === "setup" ? (b.done ? "ready" : "stopped") : b.better ? "found better settings" : "its settings are the best already";
  return h("section", { class: "shop-now" }, h("div", { class: "row" }, h("h3", { class: "grow" }, b.working ? `${doing} ${b.name}` : `${b.name}: ${over}`), b.working && h("button", { class: "danger", onclick: () => post("bench-stop") }, icon("stop"), "Stop")),
    b.mode === "setup" && b.done && setupResult(b), b.exam && examScore(b.exam), b.mode === "context" && b.done && b.limit?.most > 0 && limitResult(b), b.working && h("div", { class: "small muted" }, `${b.status || "Starting"}${left > 90 ? `. About ${Math.round(left / 60)} min left` : ""}`), b.working && progress(part), b.working && b.battery && !["code", "quiz", "examcode", "exammaths"].includes(b.mode) && h("div", { class: "line warn small" }, icon("alert"), "This computer runs on its battery, so speeds are lower and less even. Plug it in for a fair result."), b.problem && h("div", { class: "line warn small" }, icon("alert"), b.problem), b.advice && h("div", { class: "line small" }, icon("spark"), b.advice), b.mode !== "setup" && !b.working && againstPlain(b.plain) && h("div", { class: "line good small" }, icon("fast"), againstPlain(b.plain)), b.mode === "setup" && b.done && shortMemory(b), b.trials?.length > 0 && (b.mode === "setup" ? h("details", { open: showing, ontoggle: (event) => { showing = event.target.open; } }, h("summary", { class: "small muted" }, "What it tried"), tried(b.trials)) : tried(b.trials)), b.rows?.length > 0 && (b.mode === "quiz" ? knowledge(b.rows) : solved(b.rows)),
    b.working && h("p", { class: "faint small" }, "You can go to other sections, but only one model fits in memory, so chats wait until this is done."));
}

function loadCard() {
  const l = view.load;
  if (!["running", "checking"].includes(l.state)) return null;             // one that was broken off is in the list of unfinished ones
  const left = l.speed ? (l.total - l.done) / l.speed : 0, going = l.state === "running";
  return h("section", { class: "shop-now" }, h("div", { class: "row" }, h("h3", { class: "grow break" }, l.state === "checking" ? "Getting it ready" : `Downloading ${l.title || l.repo.split("/")[1]}`), going && h("button", { class: "danger", onclick: () => post("shop-cancel") }, icon("stop"), "Stop")),
    l.problem ? h("div", { class: "line warn small" }, icon("alert"), l.problem) : [progress(l.total ? l.done / l.total : 0), h("div", { class: "small faint num" }, l.total ? [`${size(l.done)} of ${size(l.total)}`, l.speed && `${size(l.speed)} a second`, left && (left > 90 ? `about ${Math.round(left / 60)} min left` : `about ${Math.round(left)} s left`)].filter(Boolean).join(" · ") : "Starting…")]);
}

/** Downloads that wait for their turn, and those that were broken off. */
function laterCard() {
  const row = (d, words, ...buttons) => h("div", { class: "size-row" }, h("span", { class: "grow break" }, d.title || d.repo.split("/")[1], h("span", { class: "muted small block" }, words)), buttons), act = (path, d) => async () => { if (await post(path, { id: d.id })) refresh(); };
  const list = [...view.waiting.map((d) => row(d, "Waits for the one above", h("button", { class: "small quiet", onclick: act("shop-drop", d) }, "Remove"))),
    ...view.unfinished.map((d) => row(d, [d.problem || "Not finished yet.", d.lost && "It is tried again by itself every minute or two.", d.have > 0 && `${size(d.have)} is here already.`].filter(Boolean).join(" "), h("button", { class: "small main", onclick: act("shop-carry-on", d) }, icon("save"), "Go on"), h("button", { class: "small quiet", onclick: act("shop-drop", d) }, "Remove")))];
  return list.length > 0 && h("section", { class: "shop-now later" }, h("h3", {}, view.unfinished.length ? "Downloads to finish" : "Next"), list);
}

/** Where models are kept: the folder for new ones, and those that were used before, which may still hold some. */
let foldersOpen = false;
/** Installs, renews or removes Strata, and says what that means before anything is fetched. */
function getStrata() {
  const sheet = showSheet("Strata, a second engine", [
    h("p", {}, "Strata is another program that runs models. It can be faster with a model that is too big for the graphics card and is made of many parts, of which only a few work on each word. With others it wins little or nothing, so compare the two with Tests."),
    h("p", {}, `It is free and open source, and comes from its makers on GitHub (Niko1221/Strata). Now ${second.megabytes} MB are fetched. At the first start of a model it fetches its engine for your graphics card, ${second.engine}. On the disk it can take 3 GB.`),
    h("p", { class: "muted small" }, "It is not checked by Windows as a known program, and it is not used in private mode. It may write its own settings and prepared files into your user folder."),
    h("div", { class: "row wrap" }, h("button", { class: "main", onclick: async () => { if (await post("strata", { do: "install" })) sheet.close(); } }, icon("save"), "Install Strata")),
  ]);
}
function dropStrata() {
  const sheet = showSheet("Remove Strata?", [h("p", {}, "Strata and its engines go, and the models linked with it are unlinked. The files of your models stay."),
    h("div", { class: "row wrap" }, h("button", { class: "danger", onclick: async () => { if (await post("strata", { do: "remove" })) { sheet.close(); refresh(); } } }, icon("cross"), "Remove"), h("button", { onclick: () => sheet.close() }, "Keep it"))]);
}
function strataCard() {
  if (!second || !(second.doing || second.problem || second.ours || !second.here)) return null;
  const go = (what) => () => post("strata", { do: what });
  return h("div", { class: "loose" }, h("div", { class: "row wrap" }, h("div", { class: "grow" }, h("b", {}, "Strata, a second engine"), h("p", { class: "small muted" }, second.doing ? `${second.doing.doing}…` : second.ours ? "Installed by Curlicue. Link a model with it under Details." : "Can be faster with models that are too big for the graphics card.")),
    second.doing ? h("button", { class: "small", onclick: go("stop") }, icon("stop"), "Stop") : second.ours ? [h("button", { class: "small", title: "Fetches its newest version and the newest engines", onclick: go("renew") }, icon("again"), "Update"), h("button", { class: "small danger", title: "Takes away Strata and its engines, and unlinks what it ran. The files of your models stay", onclick: dropStrata }, "Remove")] : h("button", { class: "small", onclick: getStrata }, "Install Strata")),
    second.doing && progress(second.doing.part), second.problem && h("div", { class: "line warn small" }, icon("alert"), second.problem));
}

function folderCard() {
  const rows = view.folders || [], use = async (path) => { const done = await post("shop-folder", { path }); if (done) { toast(done.found ? `New models go there now. ${plural(done.found, "model")} found again there.` : "New models go there now."); refresh(); } };
  const pick = async () => { const picked = await post("browse", { keep: true }); if (picked?.folder) use(picked.folder); };
  const row = (f) => h("div", { class: "folder-row", "data-id": f.path }, h("div", { class: "grow" }, h("div", { class: "row wrap" }, h("b", { class: "mono small break" }, f.path), f.now && h("span", { class: "pill good" }, "New models go here"), !f.there && h("span", { class: "pill warn" }, "Not there now")),
    h("div", { class: "faint small num" }, f.there ? [f.count ? `${gb(f.mb)} of models` : "No models in it", `${size(f.free)} free on this drive`].join(" · ") : f.now ? "It is made with the first download, if its drive is connected." : "Its drive may not be connected.")),
    !f.now && h("button", { class: "small", onclick: () => use(f.path) }, "Use for new ones"), f.there && h("button", { class: "small quiet", onclick: () => post("shop-folder-open", { path: f.path }) }, "Open"), !f.now && !f.usual && h("button", { class: "icon quiet small", title: "Take it out of this list. Nothing is deleted", "aria-label": `Take ${f.path} out of the list`, onclick: async () => { if (await post("shop-folder-forget", { path: f.path })) refresh(); } }, icon("cross")));
  return h("details", { class: "folders", open: foldersOpen, ontoggle: (event) => { foldersOpen = event.currentTarget.open; } }, h("summary", {}, "Where models are kept", rows[0] && h("span", { class: "faint small mono clip" }, rows[0].path)), rows.map(row),
    h("div", { class: "row wrap" }, h("button", { class: "small", onclick: pick }, icon("plus"), "Choose another folder"), h("span", { class: "faint small grow" }, "Models stay where they are, and all of these folders are looked at. If you move a model to another of them yourself, Curlicue finds it there.")));
}

export function modelRoom() {
  const firsts = quickStart(() => { toTop(); refresh(); }, true);
  const paints = pictureStart(() => { toTop(); refresh(); }), sort = h("div", { class: "row" }), choice = h("div");
  let shown = "", want = state.want === "pictures" || kind in DRAWS ? (kind === "videos" && !simple() ? "videos" : "pictures") : "words";
  if (want === "pictures") setTimeout(() => sort.scrollIntoView({ block: "center", behavior: "smooth" }), 500);
  state.want = "";
  const others = h("section", { class: "shop-part" });
  const now = h("div", { class: "shop-part" }), yours = h("section", { class: "shop-part" }), side = h("div", { class: "slot-list" }), results = h("div", { class: "found" }), kinds = h("div", { class: "row wrap" });
  const text = h("input", { type: "text", value: words, placeholder: "Search, or paste owner/name", "aria-label": "Search models on Hugging Face", autocomplete: "off", spellcheck: "false", oninput: () => { words = text.value; }, onkeydown: (event) => { if (event.key === "Enter") search(); } });
  const segments = (label, options, value, set) => h("div", { class: "segments", role: "group", "aria-label": label }, Object.entries(options).map(([key, name]) => h("button", { "aria-pressed": String(key === value), onclick: () => { set(key); search(); } }, name)));
  const chip = h("p", { class: "muted" });
  const finder = finderPanel({ others: () => quickStart(() => { toTop(); refresh(); }, true), pictures: () => pictureStart(() => { toTop(); refresh(); }), begun: () => refresh(), closed: () => view.models.length > 0 || !known });
  const getting = h("section", { class: "shop-part" }, h("div", { class: "row" }, h("h2", { class: "grow" }, "Get a model"), !simple() && h("button", { onclick: browse }, icon("file"), "Add a file you have")), sort, choice);
  const room = h("section", { class: "shop-room" }, h("div", { class: "shop-inner" }, h("header", {}, h("div", { class: "row" }, h("h1", { class: "grow" }, "Models"), h("button", { onclick: () => getting.scrollIntoView({ block: "start", behavior: "smooth" }) }, icon("down"), "Get a model")), chip), finder, now, yours,
    getting, simple() ? h("p", { class: "small faint" }, "Other models from Hugging Face, files of your own and tests are there when you choose Advanced in the corner.") : others));
  const title = h("h2");
  others.append(title, h("div", { class: "row shop-search" }, text, h("button", { class: "main", onclick: () => search() }, "Search")), kinds, results);
  const sorted = () => { sort.replaceChildren(h("div", { class: "segments", role: "group", "aria-label": "What for" }, [["words", "To talk to", "chat"], ["pictures", "For pictures", "image"], ["videos", "For videos", "play"]].filter(([k]) => k !== "videos" || !simple()).map(([k, name, sign]) => h("button", { "aria-pressed": String(k === want), onclick: () => { if (want === k) return; want = k; text.value = words = ""; sorted(); } }, icon(sign), name)))); choice.replaceChildren(...(want === "pictures" ? [paints] : want === "words" ? [firsts] : [h("p", { class: "muted" }, "Making videos takes a strong graphics card, and even then a few minutes for some seconds. The sizes that fit this computer are marked.")]));
    title.textContent = want === "videos" ? "On Hugging Face" : "Others on Hugging Face";
    const fits = want === "words" ? !(kind in DRAWS) : kind === want;
    if (!fits) { kind = want === "words" ? "chat" : want; found = null; }
    if (!simple() && (!found || Date.now() - asked > 600000)) search(true); };
  const cards = h("div", { class: "model-cards" });
  sorted();
  draw = () => {
    if (!room.isConnected && draw.done) return;
    draw.done = true;
    finder.redraw();
    const busy = view.bench.working || false;
    chip.textContent = known ? simple() ? "The models on this computer. A model is the part that thinks." : `${view.chips[0] || "This computer"}: room for a model of up to about ${gb(Math.max(0, view.room * 0.9 - 1000))}.` : "";
    now.replaceChildren(...[!view.program && known && !(finding().state === "on") && (view.models.length > 0 || finding().engine) && h("div", { class: "banner warn" }, icon("alert"), h("div", { class: "grow" }, "The program that runs models is missing."), h("button", { class: "main", disabled: Boolean(finding().engine), onclick: () => post("engine") }, icon("save"), finding().engine ? `Getting it: ${Math.round(finding().engine.part * 100)}%` : "Get it, 30 MB")),
      view.program && blindBanner(), view.restart && h("div", { class: "banner" }, h("div", { class: "grow" }, "Almost there: Curlicue has to open again to use what you added."), h("button", { class: "main", onclick: () => post("open-again") }, icon("again"), "Open again")), !(finding().state === "on" && finding().step === "get") && loadCard(), laterCard(), !(view.bench.chain && finding().state !== "off") && benchCard()].filter(Boolean));
    swap(cards, ordered(view.models).map((m) => card(m, busy)));
    yours.replaceChildren(...[h("div", { class: "row" }, h("h2", {}, "Yours"), checking, h("span", { class: "grow" }), view.models.length > 1 && h("div", { class: "segments", role: "group", "aria-label": "Order of your models" }, Object.entries(SORTS).map(([key, name]) => h("button", { "aria-pressed": String(key === sorting), onclick: () => { sorting = key; try { localStorage.setItem("models-sort", key); } catch { /* it is only a habit */ } draw(); } }, simple() && key === "parameters" ? "Size" : name)))), view.models.length ? cards : lost && !asking ? h("div", { class: "line warn" }, icon("alert"), h("span", { class: "grow break" }, `Your models could not be read. ${lost}`), h("button", { class: "small", onclick: refresh }, "Try again")) : !known ? h("div", { class: "model-cards", "aria-hidden": "true" }, [1, 2].map(() => h("div", { class: "card-soon" }))) : h("p", { class: "muted" }, ["running", "checking"].includes(view.load.state) ? "None yet. The first one is on its way." : "None yet. Pick one below: the first is a good start."),
      shareLink(), !simple() && compared(view.models), !simple() && sideBySide(), view.pictures.length > 0 && h("div", { class: "model-cards" }, view.pictures.map(painter)), ...(view.halves || []).map(half), !simple() && view.loose.length > 0 && h("div", { class: "loose" }, h("p", { class: "muted small" }, "Also in your models folder, but not in use:"), view.loose.map((f) => h("div", { class: "size-row" }, h("span", { class: "grow break small" }, f.name), h("span", { class: "num small faint" }, gb(f.mb)), h("button", { class: "small", onclick: () => link(f.path) }, "Add")))), view.elsewhere?.length > 0 && h("div", { class: "loose" }, h("p", { class: "muted small" }, "Already on this computer, from other programs. Curlicue uses them where they are, without a copy:"), view.elsewhere.map((f) => h("div", { class: "size-row" }, h("span", { class: "grow break small" }, f.name, h("span", { class: "faint" }, ` · ${f.from}`), f.fits === "big" && h("span", { class: "faint" }, " · too big to run well here")), h("span", { class: "num small faint" }, gb(f.mb)), h("button", { class: "small", onclick: () => link(f.path) }, "Use it")))), !simple() && strataCard(), !simple() && known && folderCard()].filter(Boolean));
    const have = JSON.stringify([view.models.map((m) => m.file), view.load.state, view.waiting.length, view.pictures.length]);
    if (known && have !== shown) { shown = have; firsts.look(); paints.look(); }
    kinds.replaceChildren(...[want === "words" && segments("Kind", KINDS, kind, (v) => { kind = v; })].filter(Boolean), segments("Order", ORDERS, order, (v) => { order = v; }));
    results.replaceChildren(...(looking ? [h("p", { class: "muted" }, "Asking Hugging Face…")] : !found ? [h("p", { class: "faint small" }, "Hugging Face could not be asked just now. Press Search to try again.")] : !found.length ? [h("p", { class: "muted" }, "Nothing found.")]
      : found.map((r) => { const [maker, name] = r.repo.split("/"); return h("button", { class: `found-row ${r.works === false ? "off" : ""}`, onclick: () => repository(r.repo) }, h("span", { class: "break" }, h("b", {}, name), h("span", { class: "faint small" }, ` by ${maker}`), r.about && r.works && h("span", { class: "muted small block" }, r.about)), h("span", { class: "faint small num" }, [`${many(r.downloads)} downloads`, `${many(r.likes)} likes`, r.context && `${tokens(r.context)} tokens`, r.licence, r.gated && "asks for a sign-in", r.works === false && "not supported yet"].filter(Boolean).join(" · "))); })));
    side.replaceChildren(...[view.models.length > 0 && h("h2", {}, "Yours")].filter(Boolean), ...ordered(view.models).map((m) => h("button", { class: "slot-row", title: m.name, onclick: () => details(m) }, h("span", { class: "clip" }, m.name))));
  };
  draw();
  lookAtStrata();
  refresh();
  lookAtComputers();
  return Object.assign(room, { side });
}
