// The Chat section, and the first thing you see. Conversations are saved on this computer, except in private mode: then they only live in memory.
import { h, icon, onFrame, plural, speedWords, toast } from "./util.js";
import { get, on, post, state, tell, simple } from "./state.js";
import { cite, copy, markdown } from "./markdown.js";
import { bestFirst, picker } from "./menu.js";
import { leave, swap } from "./motion.js";
import { privateSide, roomBar } from "./private.js";
import { squirrel } from "./squirrel.js";
import { BUSY, JOB, OPEN } from "./words.js";
import { stream, waiting } from "./waiting.js";
import { recorder } from "./voice.js";
import { besideSheet } from "./beside.js";
import { askAbout } from "./marked.js";
import { attach, clock, PICTURES } from "./attach.js";
import { folderOf, folderSheet, folderSources, folderWords, watchFolders } from "./folders.js";
import { promptSheet, slash } from "./prompts.js";
import { getEars, getVoice } from "./ears.js";
import { searchNote, showSheet } from "./sheets.js";
import { moveSheet, topicSheet } from "./topics.js";
import { card, cookAt, forget, inPlace, placing, readReport, resultCard, runner, typeOut } from "./cards.js";
import { kitchen } from "./cook.js";
import { pagesOf, showable, stage, titleOf } from "./stage.js";
import { EXAMPLES, toolMenu } from "./tools.js";
import { connectorSheet } from "./connectors.js";
import { choice, follower, hush, onSpeaking, readAloud, speaking, voiceSheet, warm } from "./speech.js";
import { trouble } from "./trouble.js";
import { finding, lasts } from "./finder.js";

const wait = waiting({ small: true }), flow = stream(), live = h("div", { class: "answer live" }, wait.node, flow.node);
const keep = (name, value) => { if (state.private) return; try { localStorage.setItem(`talk-${name}`, value); } catch { /* it is only a habit */ } };
const kept = (name) => { try { return localStorage.getItem(`talk-${name}`); } catch { return null; } };
const SAY = { loading: "Loading the model", writing: "Reading what you wrote", memory: "Making a note", search: "Searching the internet", compact: "Summing up the chat", reading: "Reading the file", looking: "Describing the picture" };

/** How hard each model is asked to think: {model: level}. Without an entry it is the usual level. */
const savedEfforts = () => { try { const all = JSON.parse(kept("effort") || "{}"); return all && typeof all === "object" ? all : {}; } catch { return {}; } };
let efforts = savedEfforts();
const nothing = { talks: [], models: [], talk: null, working: false, busy: false, status: "" };
let view = nothing, current = "", picked = kept("model") || "", thinking = kept("think") === "1", notes = kept("notes") === "1", searching = false, images = [], files = [], reads = 0, doing = "", editing = -1, found = null, draw = null, asked = 0, spoken = false, reading = null, draft = "", before = null;
/** What goes with a question: false, true for the usual effort, or the name of a level. */
/** Opens Chat with this model picked. */
/** The model that new chats begin with. Answers the one before. */
export function chatsUse(key) { const was = kept("model") || ""; picked = key; keep("model", key); return was; }
export function chatWith(key) { picked = key; keep("model", key); tell("go", { to: "chat", text: "" }); }
const think = () => thinking && (efforts[picked] || true);
/** The tools that are on. The model is only told about these, and they are remembered. */
const savedTools = () => { try { const all = JSON.parse(kept("tools") || "[]"); return Array.isArray(all) ? all : []; } catch { return []; } };
let tools = savedTools(), aimed = null, act = { say() {}, page() {}, put() {}, retake() {}, toEnd() {}, cook() {} };
let folder = null;                                  // the folder that is asked about. null: as this chat had it
let topic = "";                                     // the topic that a new chat begins in
const topicNow = () => (state.private ? null : (view.topics || []).find((t) => (current ? t.chats.includes(current) : t.id === topic)));
const asksFolder = () => state.private ? "" : folder ?? view.talk?.folder ?? topicNow()?.folder ?? "";
const unfolded = new Set((kept("topics") || "").split(" ").filter(Boolean));
const using = () => (view.tools || []).map((t) => t.key).filter((k) => tools.includes(k));
/** Blocks in an answer that are more than code. A page can always be opened, also when the tool is off: that takes nothing from the conversation. */
let writing = false;
/** The results of quizzes that are in this chat. */
const results = () => [...(view.talk?.entries || []).filter((e) => e.who === "you"), ...(view.queued || [])].map((e) => readReport(e.text)?.fixed).filter(Boolean);
/** What was said in this chat before the answer with this block. */
const saidBefore = (code) => { const all = view.talk?.entries || [], at = all.findIndex((e) => e.text?.includes(code.trim())); return all.slice(0, at < 0 ? all.length : at).map((e) => e.text).join("\n"); };
function block(kind, code, busy) {
  if (showable(kind, code) && (code.length > 400 || tools.includes("pages"))) return h("button", { class: "sheet-card", disabled: busy, onclick: () => act.page(code) }, icon("page"), h("span", {}, h("b", { class: "clip" }, titleOf(code)), h("span", { class: `faint small num ${busy ? "typing" : ""}` }, busy ? `Writing it: ${code.split("\n").length} lines` : `${code.split("\n").length} lines. Press to open`)));
  return card(kind, code, busy && writing, { say: (text, slowly) => act.say(text, slowly), cook: (recipe, step) => act.cook(recipe, step), chat: () => current, before: () => saidBefore(code), free: !state.private || !view.working, sent: (fixed) => results().includes(fixed) });      // an answer that was stopped is not being written any more
}
const below = (kind, code, busy) => (busy || state.private || !/^(python|py|python3)$/.test(kind) || !view.tools?.some((t) => t.key === "code") ? null : runner(code, (text, now) => (now ? act.say(text) : act.put(text))));
/** Saved chats and private mode have the same orders, with another name in front. */
const order = (name, body) => post(`${state.private ? "private" : "talk"}-${name}`, body);

async function open(id = current) {
  const turn = ++asked;
  try {
    const next = await (state.private ? get("private") : get("talk", id ? { id } : {}));
    if (turn !== asked) return;                                  // another one was opened meanwhile
    if (id !== current) { editing = -1; if (current || !id) folder = null; }
    [view, current] = [next, state.private ? "private" : id];
    if (state.private) state.holds = next.holds;
  } catch (error) { if (turn !== asked) return; if (id && !state.private) { current = ""; return open(""); } return toast(error.message); }
  if (!view.models.some((m) => m.key === picked && m.ready)) picked = view.models.find((m) => m.ready)?.key || "";
  draw?.(); besideReady();
}
/** Somebody clicked on a timer: to its chat, and to the step in the cooking view. */
on("timer-open", async ({ key, id, step, chat }) => {
  if (state.private !== key.startsWith("p")) return toast("That recipe is in a saved chat. Leave private mode to open it.");
  if (!document.querySelector(".talk-main")) { tell("go", { to: "chat" }); await open(chat); } else if (current !== chat) await open(chat);
  if (current !== chat || !cookAt(id, step)) toast("That recipe is not there any more.");
});
/** To one chat, from anywhere. */
on("chat-open", async (chat) => {
  if (state.private) return toast("Leave private mode to open that chat.");
  if (!document.querySelector(".talk-main")) tell("go", { to: "chat" });
  if (current !== chat) await open(chat);
});
const redraw = onFrame(() => { draw?.(); besideReady(); });
function hear(message) {
  if (message.goto) { if (message.problem) toast(message.problem); if (message.id === current) return open(message.goto); return; }
  if (message.changed) return open();
  if (message.id !== current || !view.talk) return;
  const last = view.talk.entries.at(-1);
  if (message.part && last) last[message.part] = (last[message.part] || "") + message.text;
  if (message.status) view.status = message.status;
  if (message.meter) view.meter = message.meter;
  redraw();
}
on("talk", (message) => state.private || hear(message));
on("private", (message) => state.private && hear(message));
on("job reload finder engines", () => redraw());
on("ears-here", () => open()); on("mouth-here", () => open());
on("connectors", () => { if (draw && !state.private) open(); });
let syncing = "";
on("sync", () => { const now = `${state.sync?.state}${state.sync?.last}`; if (now !== syncing && state.sync?.state !== "working" && draw && !state.private) open(); syncing = now; });      // the signs beside the chats
on("private-wiping", () => { forget(); aimed = null; files = []; images = []; draft = doing = ""; reads++; editing = -1; if (speaking()) hush(); });
on("private-mode", () => {                                       // nothing of one side may be seen on the other
  before = state.private && view.talk?.entries.length ? { id: current, title: view.talk.title } : null;
  asked++; reads++; doing = ""; view = nothing; files = []; images = []; draft = ""; editing = -1; found = reading = null; searching = spoken = false; aimed = null;
  current = state.private ? "private" : "";
  if (!state.private) { picked = kept("model") || ""; thinking = kept("think") === "1"; efforts = savedEfforts(); tools = savedTools(); }
});
/** The next time Chat opens it is a new one. */
/** Text from another program (harness/anywhere.py): it lies ready in a new chat, with what one mostly wants. */
let tapes = [], taping = "";                                     // long recordings from the microphone that are not written down yet, and how long the one that runs is
let goback = "";                                                // the chat whose answer belongs into another program
export function bring(text) { if (!state.private) current = ""; files = [{ name: "Copied text", text, note: `${text.split(/\s+/).length} words`, brought: true }]; images = []; aimed = null; }
const HOME_TONGUE = (() => { try { return new Intl.DisplayNames(["en"], { type: "language" }).of(navigator.language.split("-")[0]); } catch { return "English"; } })();
const WISHES = [["Explain it", "Explain this in simple words."], ["Fix the writing", "Correct the spelling and the grammar. Keep my words and my tone. Answer with the corrected text only."], ["Make it shorter", "Make this shorter, and keep what matters. Answer with the text only."], ["Make it friendlier", "Rewrite this in a warmer, friendlier tone. It stays a message from the same writer to the same person, and says the same things. Answer with the text only."], ["Write a reply", "Somebody sent me this. Write a short, friendly reply from me to them. Do not promise anything that I have not said. Answer with the reply only."], [`Into ${HOME_TONGUE}`, `Translate this into ${HOME_TONGUE}. Answer with the translation only.`]];
/** What the model reads of a file: the text of a PDF, or what was said in a recording. */
function fileSheet(f) {
  const name = `${f.name.replace(/\.[^.]{1,5}$/, "")}.txt`, save = () => { const link = h("a", { href: URL.createObjectURL(new Blob([f.text], { type: "text/plain" })), download: name }); link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 9000); };
  showSheet(f.name, [h("p", { class: "faint small" }, "This is what the model reads."), h("pre", { class: "file-text" }, f.text), h("div", { class: "row" }, h("button", { onclick: save }, icon("save"), "Save as text"), h("button", { class: "quiet", onclick: () => copy(f.text) }, icon("copy"), "Copy"))], true);
}
const fileChip = (f) => (f.text ? h("button", { class: "file", title: "See what the model reads", onclick: () => fileSheet(f) }, icon("file"), f.name) : h("div", { class: "file" }, icon("file"), f.name));

/** Somebody who reads English needs no translation of an English text. */
const athome = (text) => HOME_TONGUE === "English" && (text.match(/\b(the|and|is|are|to|of|you|for|it)\b/gi) || []).length > text.split(/\s+/).length / 12;
export const greet = () => { if (!state.private) current = ""; };

const online = () => searching && navigator.onLine;
const linkIn = (text) => /https?:\/\/[^\s<>()"']+/.exec(text || "")?.[0].replace(/[.,;:!?]+$/, "") || "";
let opens = "";                                      // the link in the message box that is to be read, although Search is off
const hostOf = (link) => { try { return new URL(link).hostname.replace(/^www\./, ""); } catch { return ""; } };
for (const name of ["online", "offline"]) addEventListener(name, () => draw?.());

const tool = (sign, name, run) => h("button", { class: "icon quiet", title: name, "aria-label": name, onclick: run }, icon(sign));

async function drop(i) {
  const id = current;
  if (await order("cut", { id, index: i })) { await vanish(i, i + 1); await open(); toast("Message deleted.", () => putBack(id)); }
}
/** Messages that were just deleted shrink away before the chat is drawn again. Of many only those that can be seen. */
let vanish = async () => {};
async function putBack(id) { if (await order("cut", { id, back: true }) && id === current) open(); }
/** Back to how the chat was before this message of yours, which you can then write anew, or to right after an answer. */
async function rollBack(e, i) {
  const id = current, mine = e.who === "you";
  if (!await order("cut", { id, index: mine ? i : i + 1, after: true })) return;
  await vanish(mine ? i : i + 1);
  await open();
  act.toEnd();
  const undo = mine ? act.retake(readReport(e.text) ? {} : e) : null;
  toast(mine ? "Rolled back to before this message." : "Rolled back to this answer.", () => { undo?.(); putBack(id); });
}

function editor(e, i) {
  const quiz = e.who === "you" && readReport(e.text);             // the result of a quiz stays as it is, only the question under it can change
  const box = h("textarea", { value: quiz ? quiz.ask : e.text, "aria-label": quiz ? "Change what you ask about your result" : "Change this message" });
  const end = () => { editing = -1; draw(); };
  const save = async () => { if (await order("edit", { id: current, index: i, text: quiz ? [quiz.fixed, box.value.trim()].filter(Boolean).join("\n\n") : box.value, model: picked, thinking: think(), search: online(), tools: using(), folder: asksFolder() })) { editing = -1; open(); } };
  box.addEventListener("keydown", (event) => { if (event.key === "Escape") end(); if (event.key === "Enter" && event.ctrlKey) save(); });
  setTimeout(() => { box.style.height = `${Math.min(box.scrollHeight + 4, 480)}px`; box.focus(); });
  return h("div", { class: "editor" }, quiz && resultCard(quiz.fixed), box, h("div", { class: "row" }, h("span", { class: "grow faint small" }, e.summary ? "The model reads this in place of the earlier chat." : e.who === "you" ? "It answers again, and what came after this goes." : "From now on it believes it said this."),
    h("button", { onclick: end }, "Cancel"), h("button", { class: "main", onclick: save }, e.who === "you" && !e.summary ? "Send" : "Save")));
}

function remembered(change) {
  if (!change) return null;
  if (change.problem) return h("div", { class: "faint small" }, "The memory could not be changed. You can do it yourself with Memory at the bottom left.");
  return h("div", { class: "noted small" }, icon("note"), h("div", { class: "break" }, [...(change.added || []).map((x) => h("div", {}, `Remembered: ${x}`)), ...(change.removed || []).map((x) => h("div", {}, `Forgotten: ${x}`))]));
}

/** How a file was read that is too long for the model: what it did not see matters as much as the answer. */
const wasRead = (r) => r && h("div", { class: "faint small", title: r.whole ? "The file is too long for this model at once, so it read all of it part by part and took notes" : "The file is too long for this model at once, so the app looked up what fits your question. If something is missing, ask for it in other words, or ask it to read all of it" },
  r.whole ? "Read the whole file, part by part" : r.read ? `Read ${r.parts} of ${r.of} parts of the file, those that fit best` : `Looked up ${r.parts} of ${r.of} passages in the file`);
function searched(s) {
  if (!s) return null;
  if (!s.words.length) return h("div", { class: "faint small" }, `Did not search: ${s.problem}`);
  if (s.problem) return h("div", { class: "faint small" }, `Searched for ${s.words.join(", ")}: ${s.problem}`);
  return h("details", { class: "small" }, h("summary", {}, `Searched for ${s.words.join(", ")} · ${s.sources.length} found`), h("ol", { class: "sources" }, s.sources.map((x) => h("li", {}, h("a", { href: x.address, target: "_blank", rel: "noreferrer noopener", title: x.address }, x.title)))));
}

const CALL = { asking: "wants to use", running: "Using", done: "Used", failed: "Tried", refused: "Did not use" };
/** What the model did with connectors, and the question whether it may. */
function called(all) {
  return all?.length > 0 && h("div", { class: "calls" }, all.map((c) => (c.state === "asking" ? h("div", { class: "call-ask", role: "group", "aria-label": `Permission for ${c.by}` },
    h("div", { class: "row" }, icon("plug"), h("b", { class: "grow break" }, `Use ${c.by}: ${c.tool}?`)), h("div", { class: "faint small" }, `This is what it sends to ${c.by}:`), h("pre", { class: "small" }, c.input),
    h("div", { class: "row wrap" }, h("button", { class: "main", onclick: () => post("talk-allow", { id: c.id, answer: "once" }) }, "Allow once"), h("button", { onclick: () => post("talk-allow", { id: c.id, answer: "always" }) }, "Always allow this tool"), h("button", { class: "quiet", onclick: () => post("talk-allow", { id: c.id, answer: "no" }) }, "Don't allow")))
    : h("details", { class: `small call ${c.state}` }, h("summary", {}, icon("plug"), `${CALL[c.state] || "Used"} ${c.by} · ${c.tool}`), h("div", { class: "faint" }, "Sent"), h("pre", {}, c.input), c.output && h("div", { class: "faint" }, c.state === "failed" ? "It did not work" : "Came back"), c.output && h("pre", {}, c.output)))));
}

async function branch(i) {
  const made = await post("talk-branch", { id: current, index: i });
  if (made) { toast("This is a copy up to that message."); open(made.id); }
}

/** Every answer to the same question stays. Which one shows is the one that counts for what comes after. */
function answers(e, i) {
  if (!e.others?.length || state.private) return null;
  const all = e.others.length + (e.text ? 1 : 0), at = e.at ?? 0, to = (n) => async () => { if (await post("talk-flip", { id: current, index: i, to: n }) !== null) open(); };
  const turn = (name, words, n) => h("button", { class: "icon quiet", title: words, "aria-label": words, disabled: view.working || n < 0 || n >= all, onclick: to(n) }, icon(name));
  return h("span", { class: "row flip" }, turn("left", "The answer before", at - 1), h("span", { class: "faint small num" }, e.text ? `${at + 1} of ${all}` : `${all} earlier`), turn("right", "The next answer", e.text ? at + 1 : all));
}

/** Several models on the same question. Once the other one has answered, both are shown next to each other. */
let beside = null;
function compare(e, i, last) {
  const question = view.talk.entries.slice(0, i).findLast((x) => x.who === "you")?.text || "";
  besideSheet({ e, question, models: last ? view.models : [], use: async (n) => { if (await post("talk-flip", { id: current, index: i, to: n }) !== null) open(); },
    ask: async (key) => { if (await order("again", { id: current, model: key, thinking: think(), search: online(), tools: using(), folder: asksFolder() }) !== null) beside = { chat: current, place: i, many: (e.others?.length || 0) + 1, old: e.text }; } });
}
/** Called with every drawing: opens the comparison when the answer that it waits for is there. */
function besideReady() {
  if (!beside) return;
  if (beside.chat !== current || state.private) { beside = null; return; }
  const { place, many, old } = beside, e = view.talk?.entries[place];
  if (!e || place !== view.talk.entries.length - 1) { beside = null; return; }      // the chat went on without it
  if (view.working || !e.text || (e.others?.length || 0) + 1 <= many && e.text === old) return;      // only eight are kept, so the number may stay the same
  beside = null; if (document.getElementById("sheet").hidden) compare(e, place, true);
}

function entry(e, last, i) {
  if (editing === i) return editor(e, i);
  const edit = tool("pencil", "Edit", () => { editing = i; draw(); });
  if (e.summary) return h("div", { class: "summed" }, h("div", { class: "row" }, icon("shrink"), h("b", { class: "grow" }, "Summary of the earlier chat"), !state.private && h("button", { class: "quiet small", onclick: () => open(e.from) }, "Open it"), !view.working && edit), h("details", { open: view.talk.entries.length < 2 }, h("summary", {}, "What it knows"), h("div", { class: "prose" }, markdown(e.text))));
  if (e.who === "you") return h("div", { class: "mine" }, resultCard(e.text) || h("div", { class: "bubble you break" }, [e.image, ...(e.images || [])].filter(Boolean).map((src) => h("img", { src, alt: "Your picture" })), e.away && h("span", { class: "faint small block" }, `${plural(Object.keys(e.away).length, "picture")}, on your other PC`), e.seen && h("details", { class: "seen" }, h("summary", {}, `Described by ${e.seen.by}`), h("div", { class: "small" }, e.seen.told.join("\n\n"))), (e.files || []).map(fileChip), e.text),
    h("div", { class: `row tools ${view.working ? "later" : ""}` }, tool("copy", "Copy", () => copy(e.text)), e.text && !state.private && tool("star", "Save as a prompt, to use it again with /", () => promptSheet(e.text)), edit, tool("back", "Roll back to before this message", () => rollBack(e, i)), tool("bin", "Delete this message", () => drop(i))));      // its place is kept, or everything below it would shift
  const busy = last && view.working;
  writing = busy; placing(`${current}:${i}`);
  if (busy && !e.text) return e.calls ? h("div", { class: "answer" }, called(e.calls), e.calls.at(-1).state !== "asking" && live) : live;                               // one block that stays, so that nothing flickers
  return h("div", { class: "answer" },
    e.thinking && h("details", {}, h("summary", {}, "Thoughts"), h("div", { class: "break thoughts" }, e.thinking)),
    called(e.calls),
    e.text && cite(h("div", { class: "prose" }, markdown(e.text, block, below)), e.search?.sources),
    busy && view.meter?.phase === "memory" && h("div", { class: "faint small typing" }, "Making a note"),
    searched(e.search), wasRead(e.read), !state.private && folderSources(e.folder, e.text || ""),
    remembered(e.memory),
    !busy && trouble(e, last ? () => order("again", { id: current, model: picked, thinking: think(), search: online(), tools: using(), folder: asksFolder() }) : null),
    !busy && !view.working && last && e.text && goback && goback === current && h("div", { class: "row" }, h("button", { class: "main", onclick: async () => { if (await copy(e.text)) post("anywhere-back"); } }, icon("copy"), "Copy and go back"), h("span", { class: "faint small" }, "Then press Ctrl+V")),
    !busy && h("div", { class: "row tools" },
      answers(e, i),
      e.text && tool("copy", "Copy", () => copy(e.text)), e.text && edit,
      last && tool("again", "Answer again, with the model picked below. This answer stays as well", () => order("again", { id: current, model: picked, thinking: think(), search: online(), tools: using(), folder: asksFolder() })),
      !state.private && !view.working && e.text && (e.others?.length > 0 || last && view.models.filter((m) => m.ready && !m.only).length > 1) && tool("columns", e.others?.length ? "See the answers side by side" : "Let another model answer too, and compare", () => compare(e, i, last)),
      e.text && view.voices && tool("speaker", "Read aloud, or stop", () => { if (!view.voices.length) return getVoice(); reading = null; readAloud(e.text); }), !state.private && tool("split", "New chat from here", () => branch(i)),
      !view.working && !last && tool("back", "Roll back to here: what comes after goes", () => rollBack(e, i)), !view.working && tool("bin", "Delete this message", () => drop(i)),
      h("span", { class: "faint small" }, [e.model, e.edited ? "edited by you" : e.speed && (simple() ? "" : `${e.speed} tokens/s`)].filter(Boolean).join(" · "))));
}

export function talkRoom() {
  let room = null;
  const bar = roomBar(), side = h("div", { class: "talks" }), list = h("div", { class: "chat", role: "log" }), inner = h("div", { class: "talk-inner" });
  list.append(inner);
  const input = h("textarea", { rows: 1, placeholder: state.private ? "Ask anything. Nothing is saved…" : "Ask anything…", "aria-label": "Message", autocomplete: "off", spellcheck: state.private ? "false" : "true", value: draft });      // autocomplete off: or Edge keeps typed text in its session file
  const grow = () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 220)}px`; };
  askAbout(list, (words) => { input.value = draft = `About this part of your answer:\n“${words}”\n\n${input.value.trim()}`; grow(); input.focus(); input.setSelectionRange(input.value.length, input.value.length); input.scrollTop = input.scrollHeight; });
  const toolbox = toolMenu(connectorSheet), leftRow = h("div", { class: "row wrap" }), rightRow = h("div", { class: "row" }), controls = h("div", { class: "row controls" }, leftRow, rightRow), added = h("div", { class: "added" });
  const file = h("input", { type: "file", multiple: true, hidden: true, onchange: () => { [...file.files].forEach(add); file.value = ""; } });
  // One file after another, so that each knows how much room is left. reads goes up when the message is dropped: then what was being read is dropped too
  let line = Promise.resolve();
  const add = (chosen) => { const turn = reads; if (chosen) line = line.then(() => turn === reads && take(chosen, turn)); };
  act = {
    /** Sends this now, and leaves alone what is being typed. Answers whether it went. */
    say(text, slowly = false) { if (view.working && state.private) { toast("It is still busy."); return false; } aimed = null; return send(text, slowly); },
    put(text) { input.value = draft = [text, input.value.trim()].filter(Boolean).join("\n\n"); grow(); input.focus(); },
    /** Puts a message back in the box to write it anew. Answers how to take it out again. */
    retake(e) {
      const words = e.text || "", held = [images, files];
      if (words) { input.value = draft = [words, input.value.trim()].filter(Boolean).join("\n\n"); images = [e.image, ...(e.images || []), ...images].filter(Boolean); files = [...(e.files || []), ...files]; }
      const now = input.value;
      grow(); draw(); input.focus();
      return () => { if (words && input.value === now) { input.value = draft = now === words ? "" : now.slice(words.length + 2); [images, files] = held; grow(); draw(); } };
    },
    toEnd() { goal = "end"; draw(); },
    /** Opens a recipe over the panel, or with null closes it. */
    cook(recipe, step) { if (recipe) { cookChat = current; stove.start(recipe, step); } else stove.close(); },
    page(code) { theatre.show(code); room.classList.add("staged"); },
  };
  const theatre = stage({ say: (text) => act.say(text), aim: (what) => { aimed = what; draw(); input.focus(); }, closed: () => room?.classList.remove("staged") });
  const stove = kitchen({ closed: () => input.focus({ preventScroll: true }) });
  let cookChat = "";
  let pageKey = "", pagesNow = [], pageChat = null;
  /** Finds the pages in this chat, and opens a new one by itself while the tool is on. */
  function drawPages() {
    if (stove.open && (cookChat !== current || !view.talk?.entries?.length)) stove.close();
    const all = view.talk?.entries || [], key = `${current} ${all.length} ${view.working} ${all.at(-1)?.text?.length}`;
    if (key === pageKey || (view.working && all.at(-1)?.text)) return;      // only when an answer is complete
    pageKey = key;
    const same = pageChat === current && !blankBefore, before = pagesNow.length; pagesNow = pagesOf(all); blankBefore = false;
    if (pageChat !== current) { pageChat = current; if (theatre.open) theatre.close(); theatre.update([], false); }
    theatre.update(pagesNow, same && pagesNow.length > before && tools.includes("pages"));
    room.classList.toggle("staged", theatre.open);
  }
  let blankBefore = true;
  const sees = () => view.models.find((m) => m.key === picked)?.sees;
  async function take(chosen, turn) {
    const tell = (text) => { if (turn === reads) { doing = `${chosen.name || "Picture"}: ${text}`; draw(); } };
    const left = 385000 - files.reduce((all, f) => all + f.text.length, 0);      // more than the model can hold is read in passages (harness/reading.py)
    tell("Opening it");
    try {
      const got = await attach(chosen, { letters: Math.max(0, left), pictures: PICTURES - images.length, tell, hears: view.hears, wanted: () => turn === reads });
      if (turn !== reads) return;
      images.push(...got.images);
      if (got.file) files.push(got.file);
      if (got.file) tapes = tapes.filter((t) => t !== chosen);
      if (got.images.length && !sees() && !view.eye) toast("None of your models can see pictures. Link one that can in Models.");
    } catch (error) { if (turn === reads) toast(error.message); }
    if (turn === reads) { doing = ""; draw(); }
  }
  let sending = false, addedKey = "";
  async function send(given, slowly = false) {
    const own = typeof given !== "string", typed = own ? input.value.trim() : given, text = own && aimed && typed ? `${typed}\n\nI mean this part of the page:\n\`\`\`\n${aimed.html}\n\`\`\`` : typed;
    if (own && doing) return toast("A file is still being read. One moment.");
    if ((!text && !images.length && !files.length) || sending) return false;
    sending = true;
    const aloud = view.voices?.length > 0 && (choice.when === "always" || choice.when === "talk" && spoken);
    if (speaking()) hush();
    const theirs = own && files.some((f) => f.brought);
    const done = await order("send", { text, images: own ? images : [], files: (own ? files : []).map(({ name, text: words }) => ({ name, text: words })), id: current, model: picked, thinking: think(), notes, search: online() || Boolean(own && opens && navigator.onLine && opens === linkIn(input.value)), tools: using(), folder: asksFolder(), topic: current ? "" : topic });
    sending = false;
    if (!done) return false;
    if (theirs) goback = done.id;
    reading = aloud ? { id: done.id, text, follow: null } : null;
    spoken = false;
    if (own) { input.value = draft = opens = ""; images = []; files = []; aimed = null; grow(); }
    if (slowly) typeOut(text);
    await open(done.id);
    goal = slowly ? "glide" : view.queued?.length ? "end" : "mine";
    draw();
    return true;
  }
  input.addEventListener("input", () => { const before = linkIn(draft); draft = input.value; grow(); if (linkIn(draft) !== before) draw(); if (!input.value.trim()) spoken = false; });
  const saved = slash(input, (text) => { input.value = draft = text; grow(); });
  input.addEventListener("keydown", (event) => { if (saved.key(event)) return; if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(); } });
  input.addEventListener("paste", (event) => { const items = [...event.clipboardData.files]; if (items.length) { event.preventDefault(); return items.forEach(add); }
    const text = event.clipboardData.getData("text/plain");      // a very long text is a file to talk about, and not a question
    if (text.length > 6000 && text.length + files.reduce((all, f) => all + f.text.length, 0) < 385000) { event.preventDefault(); files.push({ name: files.some((f) => f.name === "Pasted text") ? `Pasted text ${files.length + 1}` : "Pasted text", text, note: `${text.trim().split(/\s+/).length} words` }); draw(); } });
  const drop = (event) => { if (event.dataTransfer?.types.includes("Files")) { event.preventDefault(); if (event.type === "drop") [...event.dataTransfer.files].forEach(add); } };
  const search = h("input", { type: "text", placeholder: "Search", "aria-label": "Search in chats", autocomplete: "off" }), shelf = h("div", { class: "talk-list" }), foot = h("div", { class: "row side-foot" });
  const several = h("button", { class: "icon quiet", title: "Choose several chats", "aria-label": "Choose several chats", onclick: () => choose(chosen ? null : new Set()) }, icon("choose")),
    grouping = h("button", { class: "icon quiet", title: "New topic: chats that belong together", "aria-label": "New topic", onclick: () => topicSheet(null, (id) => { if (id) { unfolded.add(id); fresh(id); } }) }, icon("files")), finder = h("div", { class: "row seek" }, search, grouping, several);
  let typing;
  search.addEventListener("input", () => { clearTimeout(typing); typing = setTimeout(async () => { const words = search.value.trim(); try { found = words ? (await get("talk-search", { words })).found : null; } catch { found = null; } draw(); }, 200); });
  const toEnd = h("button", { class: "icon to-end", title: "To the end", "aria-label": "To the end", hidden: true, onclick: () => { list.scrollTop += past(); } }, icon("down2"));
  const mic = recorder((words) => { input.value = draft = [input.value.trim(), words].filter(Boolean).join(" "); grow(); input.focus(); spoken = true; if (choice.send) send(); }, () => { if (speaking()) hush(); if (choice.when !== "never" && view.voices?.length) warm(); }, () => { if (!view.hears) getEars(); return !view.hears; },
    { tick: (seconds) => { taping = seconds > 20 ? clock(seconds) : ""; draw(); }, done: (file) => { tapes.push(file); if (room.isConnected) { add(file); draw(); } } });
  const saveTape = (tape) => { const link = h("a", { href: URL.createObjectURL(tape), download: tape.name }); link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 9000); };
  let goal = "end", shown = "", nodes = [], waits = [];
  vanish = (from, to) => Promise.all(nodes.slice(from, to).map(({ node }) => { const r = node.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight && leave(node); }));
  // The chat never scrolls by itself while a model thinks or writes. It moves once when you open a chat (to its end) or send something (your message goes to the top, and the answer has room below it)
  const past = () => (inner.lastChild ? Math.ceil(inner.lastChild.getBoundingClientRect().bottom - list.getBoundingClientRect().bottom) + 12 : 0);      // how much of the chat is below the window
  const showEnd = () => { toEnd.hidden = past() < 90; };
  list.addEventListener("scroll", showEnd);
  /** What you are looking at: call the answer after the page has changed, and it is in the same place again. */
  function hold() {
    const edge = list.getBoundingClientRect().top, i = [...inner.childNodes].findIndex((n) => n.getBoundingClientRect().bottom > edge + 4), before = inner.childNodes[i]?.getBoundingClientRect().top, need = list.scrollTop + list.clientHeight;
    return () => {
      if (list.scrollHeight < need) reserve(need);               // something got shorter: without this the browser would jump up
      const now = inner.childNodes[i]?.getBoundingClientRect().top;
      if (i >= 0 && now !== undefined && Math.abs(now - before) >= 1) list.scrollTop += now - before;
    };
  }
  const reserve = (height) => { inner.style.minHeight = height ? `${height - (list.scrollHeight - inner.offsetHeight)}px` : ""; };
  function moveOnce() {
    if (goal === "end") { reserve(0); list.scrollTop += past(); }
    const mine = goal !== "end" && [...inner.childNodes].filter((n) => n.classList?.contains("mine")).at(-1);
    if (mine) {
      const from = list.scrollTop, top = Math.max(0, from + mine.getBoundingClientRect().top - list.getBoundingClientRect().top - 14);
      reserve(0);
      if (list.scrollHeight < top + list.clientHeight) reserve(top + list.clientHeight);
      if (goal === "glide" && !matchMedia("(prefers-reduced-motion: reduce)").matches) { list.scrollTop = from; glide(mine); } else list.scrollTop = top;
    }
    goal = "";
  }
  /** Moves slowly to a message, and lets go as soon as you scroll yourself. */
  let gliding = 0;
  function glide(node) {
    const run = ++gliding, begun = performance.now(), from = list.scrollTop, at = [...inner.childNodes].indexOf(node), lasts = 1300;
    const step = (time) => {
      const mine = inner.childNodes[at];                         // it is drawn anew when its turn comes, in the same place
      if (run !== gliding || !mine || !list.isConnected) return;
      const p = Math.max(0, Math.min(1, (time - begun) / lasts)), soft = p < 0.5 ? 4 * p ** 3 : 1 - (2 - 2 * p) ** 3 / 2;
      const top = list.scrollTop + mine.getBoundingClientRect().top - list.getBoundingClientRect().top - 14;
      list.scrollTop = from + (top - from) * soft;
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }
  for (const kind of ["wheel", "touchmove", "pointerdown", "keydown"]) list.addEventListener(kind, () => { gliding++; }, { passive: true });

  const queuedMessage = (q) => h("div", { class: "mine" }, resultCard(q.text) || h("div", { class: "bubble you break queued" }, q.image && h("div", { class: "file" }, icon("file"), "A picture"), q.files.map((name) => h("div", { class: "file" }, icon("file"), name)), q.text),
    h("div", { class: "row small faint" }, h("span", {}, "Queued"), tool("cross", "Take it back", async () => { if (!await post("talk-unqueue", { key: q.key })) return; if (!input.value.trim()) { input.value = draft = q.text; grow(); } input.focus(); })));
  const fresh = async (into = "") => { topic = typeof into === "string" ? into : ""; images = []; files = []; doing = ""; reads++; await open(""); input.focus(); };
  function row(talk) {
    const name = h("button", { class: "clip name", title: talk.title, onclick: () => { goal = "end"; open(talk.id); } }, h("span", { class: "clip" }, talk.title), talk.state && h("span", { class: `state ${talk.state}` }, h("i"), talk.state === "running" ? "Answering" : "Queued"), talk.piece && h("span", { class: "clip faint small" }, talk.piece));
    const rename = () => {
      const box = h("input", { type: "text", value: talk.title, "aria-label": "Name of this chat" });
      let over = false;
      const end = async (save) => { if (over) return; over = true; if (save && box.value.trim() && box.value !== talk.title) await post("talk-rename", { id: talk.id, title: box.value }); open(); };
      box.addEventListener("keydown", (event) => { if (event.key === "Enter") end(true); if (event.key === "Escape") end(false); });
      box.addEventListener("blur", () => end(true));
      name.replaceWith(box); box.focus(); box.select();
    };
    const box = chosen && h("input", { type: "checkbox", checked: chosen.has(talk.id), tabindex: "-1", "aria-hidden": "true" });
    name.addEventListener("click", (event) => { if (!chosen && (event.ctrlKey || event.shiftKey)) choose(new Set()); if (chosen) { event.stopImmediatePropagation(); mark(talk, event.shiftKey); } }, true);
    if (chosen) { name.setAttribute("aria-pressed", String(chosen.has(talk.id))); name.prepend(box); }
    return h("div", { "data-id": talk.id, class: `talk ${talk.id === current ? "on" : ""} ${talk.pinned ? "pinned" : ""} ${chosen?.has(talk.id) ? "chosen" : ""}` }, name,
      !chosen && [tool("pin", talk.pinned ? "Unpin" : "Pin to the top", async () => { await post("talk-pin", { id: talk.id, pinned: !talk.pinned }); open(); }), h("button", { class: "icon quiet", title: "Rename", "aria-label": `Rename ${talk.title}`, onclick: rename }, icon("pencil")), tool("files", "Move to a topic", () => moveSheet(view.topics || [], [talk.id], () => open())),
        h("button", { class: "icon quiet", title: "Delete", "aria-label": `Delete ${talk.title}`, onclick: () => remove([talk.id]) }, icon("bin"))], where(talk));
  }

  const kilo = (n) => `${Math.round(n / 1024)}k`;
  const setThinking = (on) => { thinking = on; keep("think", on ? "1" : "0"); draw(); };
  /** The arrow beside Think. It is remembered for each model, and picking a level turns thinking on. */
  function effortMenu(model) {
    const { usual, levels } = model.effort, saved = efforts[model.key], level = levels.find((l) => l.key === saved) ? saved : usual;
    return picker({ label: "How hard it thinks", value: level, text: thinking && level !== usual ? levels.find((l) => l.key === level).name : "", options: levels.map((l) => ({ ...l, about: simple() ? String(l.about).replace(/^At most ([\d,]+) tokens of thinking/, (_, n) => `Up to about ${(Math.round(Number(n.replace(/,/g, "")) / 130) * 100).toLocaleString("en")} words of thinking`) : l.about, name: l.key === usual ? `${l.name} (usual)` : l.name })),
      pick: (key) => { efforts = { ...efforts, [model.key]: key }; if (key === usual) delete efforts[model.key]; keep("effort", JSON.stringify(efforts)); setThinking(true); } });
  }

  /** The sign that says where a chat is: in the cloud too, on its way there, or only here. Pressing it changes that. */
  function where(talk) {
    if (!talk.here && !view.synced) return null;                 // nothing is synced, so there is nothing to tell
    const [sign, words] = talk.here ? ["pc", view.synced ? "Only on this PC. Press to sync it" : "Only on this PC, also when you turn on sync"] : view.synced.includes(talk.id) ? ["cloud", "Synced. Press to keep it on this PC only"] : ["cloudup", "Not in the cloud yet: it goes there by itself. Press to keep it on this PC only"];
    return h("button", { class: `icon quiet where ${sign}`, title: words, "aria-label": `${talk.title}: ${words}`, onclick: () => settle([talk.id], !talk.here) }, icon(sign));
  }
  async function settle(ids, here) {
    const changing = view.talks.filter((t) => ids.includes(t.id) && t.here !== here).map((t) => t.id), many = changing.length > 1, there = changing.some((id) => view.synced?.includes(id));
    if (!changing.length) return toast(here ? "Already only on this PC." : "Already set to sync.");
    await post("talk-here", { ids: changing, here });
    open();
    toast(here ? `${many ? `${changing.length} chats stay` : "This chat stays"} on this PC only${there ? ", and will be removed from the cloud and your other computers" : ""}.` : `${many ? `${changing.length} chats` : "This chat"} will sync.`, async () => { await post("talk-here", { ids: changing, here: !here }); open(); });
  }

  async function remove(ids) {
    const done = await post("talk-delete", { ids });             // one that is still being answered stays, and then a message says so
    const next = ids.includes(current) && done ? "" : current;
    choose(null);
    await open(next);
    const gone = ids.filter((id) => !view.talks.some((t) => t.id === id));
    if (gone.length) toast(gone.length > 1 ? `${gone.length} chats deleted.` : "Chat deleted.", async () => { await post("talk-restore", { ids: gone }); open(); });
  }

  async function bins() {
    let rows;
    try { rows = (await get("talk-deleted")).deleted; } catch (error) { return toast(error.message); }
    const sheet = document.getElementById("sheet"), end = () => { sheet.hidden = true; sheet.replaceChildren(); }, days = (when) => Math.max(1, 30 - Math.floor((Date.now() / 1000 - when) / 86400));
    const act = (path, ids) => async () => { await post(path, { ids }); await open(); bins(); };
    let sure = false;
    const empty = h("button", { class: "danger", onclick: () => { if (sure) return act("talk-forget", rows.map((r) => r.id))(); sure = true; empty.textContent = "Press again: this cannot be undone"; } }, "Delete all for good");
    sheet.replaceChildren(h("div", { class: "sheet", role: "dialog", "aria-label": "Deleted chats" }, h("h2", {}, "Deleted chats"), h("p", { class: "muted small" }, "They stay on this computer for 30 days, in case it was a mistake."),
      rows.length ? h("div", { class: "bins" }, rows.map((r) => h("div", { class: "row" }, h("span", { class: "grow clip", title: r.title }, r.title), h("span", { class: "faint small" }, `${days(r.when)} days left`), h("button", { class: "small", onclick: act("talk-restore", [r.id]) }, "Bring back")))) : h("p", { class: "faint" }, "Nothing here."),
      h("div", { class: "row" }, rows.length > 0 && empty, h("span", { class: "grow" }), h("button", { class: "main", onclick: end }, "Close"))));
    sheet.hidden = false;
  }

  // Choosing several chats at once: the button beside the search box, or Ctrl and a click
  let chosen = null, lastMark = "";
  const seen = () => found || view.talks;
  function choose(set) { chosen = set; lastMark = ""; draw(); }
  function mark(talk, range) {
    const ids = seen().map((t) => t.id), from = ids.indexOf(lastMark), to = ids.indexOf(talk.id);
    if (range && from >= 0) for (const id of ids.slice(Math.min(from, to), Math.max(from, to) + 1)) chosen.add(id);
    else if (!chosen.delete(talk.id)) chosen.add(talk.id);
    lastMark = talk.id;
    draw();
  }
  function choosing() {
    const ids = [...chosen], none = !ids.length, all = seen().length > 0 && seen().every((t) => chosen.has(t.id));
    return h("div", { class: "choosing" }, h("div", { class: "row small" }, h("span", { class: "grow" }, none ? "Choose chats" : `${ids.length} chosen`), h("button", { class: "quiet small", onclick: () => { chosen = new Set(all ? [] : seen().map((t) => t.id)); draw(); } }, all ? "None" : "All"), h("button", { class: "quiet small", onclick: () => choose(null) }, "Done")),
      h("div", { class: "row" }, h("button", { class: "small danger grow", disabled: none, onclick: () => remove(ids) }, icon("bin"), "Delete"), h("button", { class: "icon small", disabled: none, title: "Move to a topic", "aria-label": "Move to a topic", onclick: () => moveSheet(view.topics || [], ids, () => { choose(null); open(); }) }, icon("files")),
        (view.synced || view.talks.some((t) => t.here)) && h("button", { class: "icon small", disabled: none, title: "Sync these, and show them on the phone", "aria-label": "Sync these, and show them on the phone", onclick: () => settle(ids, false) }, icon("cloudup")), view.synced && h("button", { class: "icon small", disabled: none, title: "Keep these on this PC only", "aria-label": "Keep these on this PC only", onclick: () => settle(ids, true) }, icon("pc")),
        h("button", { class: "icon small", title: "Deleted chats", "aria-label": "Deleted chats", onclick: bins }, icon("back"))));
  }

  /** The chats under the days they belong to, as one looks for them. */
  let many = 200;                                                  // somebody who brings their chats along can have thousands
  function shelves(talks) {
    if (found) return talks.map(row);
    const topics = view.topics || [], taken = new Set(topics.flatMap((t) => t.chats));
    const fold = (t) => { if (!unfolded.delete(t.id)) unfolded.add(t.id); keep("topics", [...unfolded].join(" ")); draw(); };
    const top = topics.map((t) => {
      const own = talks.filter((talk) => t.chats.includes(talk.id)), on = unfolded.has(t.id);
      return [h("div", { class: `talk topic ${!current && topic === t.id ? "on" : ""}`, "data-id": `topic ${t.id}` }, h("button", { class: "clip name", "aria-expanded": String(on), onclick: () => fold(t) }, h("span", { class: "clip" }, icon("right"), t.name, h("span", { class: "faint num" }, own.length || ""))),
        tool("plus", `New chat in ${t.name}`, () => { unfolded.add(t.id); fresh(t.id); }), tool("pencil", `Change ${t.name}`, () => topicSheet(t, () => open()))), on && h("div", { class: "in-topic", "data-id": `in ${t.id}` }, own.length ? own.map(row) : h("p", { class: "faint small" }, "No chats yet"))];
    }).flat().filter(Boolean);
    talks = talks.filter((t) => !taken.has(t.id));
    const today = new Date().setHours(0, 0, 0, 0) / 1000, day = 86400;
    const shelf = (t) => (t.pinned ? "Pinned" : t.updated >= today ? "Today" : t.updated >= today - day ? "Yesterday" : t.updated >= today - 7 * day ? "This week" : t.updated >= today - 30 * day ? "This month" : "Older");
    let last = ""; const hidden = talks.length - many;
    return [...top, ...talks.slice(0, many).flatMap((t) => { const name = shelf(t), top = name !== last && h("h2", { class: "slot-title", "data-id": `shelf ${name}` }, name); last = name; return [top, row(t)].filter(Boolean); }), hidden > 0 && h("button", { class: "quiet small", "data-id": "more chats", onclick: () => { many += 300; draw(); } }, `Show more (${hidden.toLocaleString("en")} older)`)].filter(Boolean);
  }

  function save() {
    const text = `# ${view.talk.title}\n\n${view.talk.entries.map((e) => `**${e.who === "you" ? "You" : e.model}:**\n\n${e.text}`).join("\n\n---\n\n")}\n`;
    const link = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/markdown" })), download: `${view.talk.title.replace(/[^\w -]/g, "").trim() || "chat"}.md` });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
  }
  const used = () => {                                           // how much of the model's room this chat takes
    const u = view.used || { tokens: 0, parts: [] }, model = view.models.find((m) => m.key === picked), room = model?.room || 1;
    return { ...u, room, kept: model?.kept || 0, part: Math.min(1, u.tokens / room), full: u.tokens >= room * 0.99, grows: Boolean(model?.grows) };
  };
  const compact = async () => { const made = await post("talk-compact", { id: current, model: picked }); if (made) { goal = "end"; open(made.id); } };
  const canCompact = () => !view.busy && (view.talk?.entries || []).filter((e) => e.who === "you").length > 1;
  function explain() {
    const u = used(), sheet = document.getElementById("sheet"), end = () => { sheet.hidden = true; sheet.replaceChildren(); };
    const count = (n) => n.toLocaleString("en"), rows = u.parts.map(([name, n], i) => [name, n, i]);
    sheet.replaceChildren(h("div", { class: "sheet", role: "dialog", "aria-label": "Room in this chat" }, h("h2", {}, "Room in this chat"),
      h("p", {}, simple() ? `This chat is ${Math.round(u.part * 100)}% full. A model can only keep so much in mind at once.` : `${u.counted ? "" : "About "}${count(u.tokens)} of ${count(u.room)} tokens used (${Math.round(u.part * 100)}%). A token is about four letters.`),
      h("div", { class: "split-bar" }, rows.map(([name, n, i]) => h("i", { class: `kind${i % 8}`, title: name, vars: { "--share": Math.min(1, n / u.room) } }))),
      h("div", { class: "split-list" }, rows.map(([name, n, i]) => [h("i", { class: `kind${i % 8}` }), h("span", {}, name), h("span", { class: "num" }, simple() ? "" : count(n)), h("span", { class: "num faint" }, `${(n / u.room * 100).toFixed(1)}%`)]),
        h("i", { class: "free" }), h("span", {}, "Free"), h("span", { class: "num" }, simple() ? "" : count(Math.max(0, u.room - u.tokens))), h("span", { class: "num faint" }, `${Math.round((1 - u.part) * 100)}%`)),
      h("p", { class: "faint small" }, `${simple() ? "" : `Another ${count(u.kept)} tokens always stay free for the next answer and for compacting. The split is estimated. `}${u.grows ? "At 100% it gets a longer memory, which takes a few seconds." : "At 100% your next message goes on in a new chat, with a summary of this one."} Compact sums it up and goes on in a new one, and this one stays as it is.`),
      h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: end }, "Close"), h("button", { class: "main", disabled: !canCompact(), onclick: () => { end(); compact(); } }, icon("shrink"), "Compact into a new chat"))));
    sheet.hidden = false;
  }
  const ring = h("button", { class: "ring", onclick: explain }, h("i"), h("span", { class: "num" })), full = h("div", { class: "full", hidden: true });
  const instruct = () => write("Instructions for every chat", "What should the model know about you, and how should it answer?", view.instructions, "For example: keep answers short. I know Python well.", "talk-instructions");
  const recall = () => write("What it remembers", "One fact on each line. Change or delete whatever you like.", view.memory.join("\n"), "Nothing yet. Say remember that… in a chat, or turn on Memory next to Think.", "talk-memory");
  function write(name, about, value, placeholder, path) {
    const sheet = document.getElementById("sheet"), box = h("textarea", { rows: 10, value, placeholder });
    const end = () => { sheet.hidden = true; sheet.replaceChildren(); };
    sheet.replaceChildren(h("div", { class: "sheet", role: "dialog", "aria-label": name }, h("h2", {}, name), h("label", {}, about, box),
      h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: end }, "Cancel"), h("button", { class: "main", onclick: async () => { if (await post(path, { text: box.value })) { end(); open(); } } }, "Save"))));
    sheet.hidden = false;
    box.focus();
  }

  const moving = () => { const last = view.talk?.entries.at(-1); if (!view.working || !last || last.text) return; flow.set(last.thinking || ""); wait.update(`${current} ${view.talk.entries.length} ${view.talk.updated}`, { ...view.meter, title: last.thinking ? "Thinking it over" : (view.meter?.phase === "reading" && view.status) || SAY[view.meter?.phase] || "Busy" }); };
  /** Reads the answer to the last spoken message while it is written. */
  const listen = () => {
    if (!reading || reading.id !== current) return;
    const all = view.talk?.entries || [], i = all.length - 1, last = all[i];
    if (!last || last.who === "you" || all[i - 1]?.who !== "you" || all[i - 1].text !== reading.text) return;
    if (!last.text) { if (!view.working) reading = null; return; }
    reading.follow ||= follower();
    if (!reading.follow(last.text, !view.working)) reading = null;
  };
  const hour = new Date().getHours(), hero = squirrel(76, "hero"), carry = before;
  const hello = h("div", { class: "hello" }, h("button", { class: "bare", title: "Throw the nut", "aria-label": "The squirrel", onclick: () => hero.toss() }, hero),
    h("h1", {}, state.private ? "Just between us" : hour < 5 ? "Still up?" : hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"),
    state.private && h("p", { class: "muted" }, "Any model, nothing saved. When you leave, it is gone."),
    state.private && carry && h("button", { class: "chip", onclick: async () => { if (await post("private-carry-on", { id: carry.id })) { before = null; open(); } } }, icon("split"), h("span", { class: "clip" }, `Carry on with “${carry.title}”`)));
  hero.once();
  const launch = h("div", { class: "launch" }), move = (to) => { const text = input.value.trim(); if (text) { draft = ""; } tell("go", { to, text: to === "toys" ? "" : text }); };
  const tile = (sign, name, about, to) => h("button", { onclick: () => move(to) }, icon(sign), h("b", { class: "clip" }, name), h("span", { class: "clip" }, about));
  let launchKey = "", startKey = "";
  const starters = h("div", { class: "starters", hidden: true }); let growing = null;
  /** What the tools that are on can do, for an empty chat. */
  function drawStarters(blank) {
    const brought = blank && files.some((f) => f.brought), on = using(), key = `${blank}${on}${brought}`;
    if (key === startKey) return;
    if (brought) { startKey = key; growing?.cancel(); growing = null; const words = files.find((f) => f.brought).text; starters.replaceChildren(...WISHES.filter(([name]) => !name.startsWith("Into ") || !athome(words)).map(([name, words]) => h("button", { class: "chip", onclick: () => { input.value = draft = words; send(); } }, name))); starters.hidden = false; return; }
    const live = blank && startKey.startsWith("true") && !matchMedia("(prefers-reduced-motion: reduce)").matches, from = starters.hidden ? 0 : starters.offsetHeight;      // live: a tool was switched while you look at it
    startKey = key;
    const each = on.length > 3 ? 1 : on.length > 1 ? 2 : 3;
    const there = new Map([...starters.children].map((c) => [c.textContent, c])), fresh = [];
    const chips = on.flatMap((k) => (EXAMPLES[k] || []).slice(0, each)).slice(0, 6).map((text) => {
      if (there.has(text)) return there.get(text);
      const chip = h("button", { class: "chip", onclick: () => { input.value = draft = text; grow(); input.focus(); } }, text);
      fresh.push(chip);
      return chip;
    });
    const done = () => { starters.replaceChildren(...chips); starters.hidden = !blank || !on.length; };
    growing?.cancel(); growing = null;
    if (on.length || !live) done();                              // with the last tool off they stay until the space has closed
    if (!live) return;
    const to = on.length ? starters.offsetHeight : 0, ease = "cubic-bezier(.2, .8, .2, 1)";
    const run = growing = starters.animate([{ height: `${from}px`, paddingTop: from ? "12px" : "0px", opacity: from ? 1 : 0, overflow: "hidden" }, { height: `${to}px`, paddingTop: to ? "12px" : "0px", opacity: to ? 1 : 0, overflow: "hidden" }], { duration: 380, easing: ease });
    fresh.forEach((chip, i) => chip.animate([{ opacity: 0, transform: "scale(.8)" }, { opacity: 1, transform: "none" }], { duration: 320, delay: 60 + i * 45, easing: ease, fill: "backwards" }));
    run.onfinish = () => { if (growing === run) { growing = null; done(); } };
  }
  function drawLaunch(shown) {
    launch.hidden = !shown;
    const found = finding(), job = state.job, open = job && OPEN.includes(job.state), ready = view.models.some((m) => m.ready), key = JSON.stringify([open && job.title, open && job.state, simple(), ready, !ready && [found.state, found.step, Math.round((found.left || 0) / 60), found.models?.some((m) => m.usable)]]);
    if (!shown || key === launchKey) return;
    launchKey = key;
    launch.classList.toggle("first", !ready && !state.private);
    if (!ready && !state.private && ["on", "stopped"].includes(found.state)) {
      const usable = found.models.some((m) => m.usable), on = found.state === "on", show = () => tell("go", { to: "models", text: "" });
      return launch.replaceChildren(h("div", { class: "first-step" }, h("div", { class: "grow" }, h("b", {}, usable ? "Your model is ready" : on ? "Your model is on its way" : "The setup is paused"), h("p", { class: "muted small" }, usable ? "Curlicue opens again with it. The rest of the setup goes on later by itself." : on ? `${lasts(found.left).replace(/^a/, "A")} left. You can look around meanwhile.` : "What is done is kept. It goes on where it was.")), usable && state.unlinked ? h("button", { class: "main", onclick: () => post("open-again") }, icon("chat"), "Start chatting") : h("button", { class: "main", onclick: show }, on ? "Show" : "Go on")));
    }
    if (!ready && !state.private) return launch.replaceChildren(h("div", { class: "first-step" }, h("div", { class: "grow" }, h("b", {}, "One step first: get a model"), h("p", { class: "muted small" }, "A model is the part that thinks. Curlicue finds the one that suits this computer. It stays here, and costs nothing.")), h("button", { class: "main", onclick: () => tell("go", { to: "models", text: "" }) }, icon("fast"), "Find my model")));
    launch.replaceChildren(tile("image", "Draw a picture", "Describe it and watch it appear", "image"),
      simple() ? tile("box", "Your models", "Get one, or find the best one", "models") : open ? tile("hammer", job.title, BUSY.includes(job.state) ? `The agent: ${JOB[job.state][0].toLowerCase()}` : JOB[job.state][0], "agent") : tile("hammer", "Build something", "The agent plans and codes it", "agent"),
      tile("ball", "Take a break", "Marbles, chimes, tiny worlds", "toys"));
  }
  onSpeaking(redraw);                                            // later, never in the middle of drawing
  let sideKey = "", controlsKey = "", searched = false;
  draw = () => {
    if (!room.isConnected && nodes.length) { reading = null; if (speaking()) hush(); return; }
    const entries = view.talk?.entries || [];
    moving();
    listen();
    if (shown !== current) { nodes = []; shown = current; goal = "end"; gliding++; if (speaking() && reading?.id !== current) hush(); }
    const next = entries.map((e, i) => {                         // only what changed is drawn again: a long reply would flicker otherwise
      const last = i === entries.length - 1, key = JSON.stringify([editing === i, editing === i || e.edited, Boolean(e.seen), view.working, e.text, e.text || !last || !view.working ? e.thinking : "live", e.note, last, last && view.working, last && view.working && view.meter?.phase === "memory", e.memory, e.search, e.read, e.folder, e.others?.length, e.at, e.calls, last && picked, thinking, e.who === "model" && results().length]);
      if (nodes[i]?.key === key) return nodes[i];
      const before = nodes[i]?.node, opened = before?.querySelector("details[open]"), node = inPlace(before, entry(e, last, i));
      if (opened) node.querySelector("details")?.setAttribute("open", "");
      return { key, node };
    });
    nodes = next;
    waits = (view.queued || []).map((q) => waits.find((w) => w.key === q.key) || { key: q.key, node: queuedMessage(q) });
    const wanted = nodes.length || waits.length ? [...nodes, ...waits].map((n) => n.node) : [hello];
    const blank = !nodes.length && !waits.length;
    room.classList.toggle("fresh", blank);
    ring.hidden = blank;
    drawLaunch(blank && !state.private);
    drawStarters(blank);
    drawPages();
    bar.say(blank ? "" : view.talk?.title || "");
    const still = hold();
    while (inner.childNodes.length > wanted.length) inner.lastChild.remove();
    wanted.forEach((node, i) => { if (inner.childNodes[i] !== node) inner.childNodes[i] ? inner.childNodes[i].replaceWith(node) : inner.append(node); });
    if (goal) moveOnce(); else still();
    showEnd();

    const u = used();
    ring.style.setProperty("--part", u.part);
    ring.lastChild.textContent = `${Math.round(u.part * 100)}%`;
    ring.title = simple() ? `This chat is ${Math.round(u.part * 100)}% full. Press for more` : `${u.tokens.toLocaleString("en")} of ${u.room.toLocaleString("en")} tokens used. Press for more`;
    ring.setAttribute("aria-label", ring.title);
    ring.classList.toggle("high", u.part >= 0.8);
    const tight = !state.private && u.part >= 0.8 && !u.grows && canCompact();      // it gets more room by itself
    full.hidden = !tight;
    if (tight) full.replaceChildren(h("span", { class: "grow" }, u.full ? "This chat is full. Your next message goes on in a new part, with a summary of this one." : "This chat is nearly full."), h("button", { class: "small", onclick: compact }, icon("shrink"), "Compact into a new chat"));
    const newSide = JSON.stringify([many, [...unfolded], view.topics, topic, state.private, view.talks, view.synced, current, found, chosen && [...chosen]]);
    if (newSide !== sideKey) {
      sideKey = newSide;
      if (state.private) side.replaceChildren(privateSide());
      else {
        if (finder.parentNode !== side) side.replaceChildren(h("button", { class: "new", onclick: fresh }, icon("plus"), "New chat"), finder, shelf, foot);      // the search box stays where it is, or it would lose the cursor while you type
        swap(shelf, [shelves(found || view.talks), found && !found.length && h("div", { class: "empty" }, "Nothing found.")].flat(Infinity).filter(Boolean), { calm: Boolean(found || searched) });
        searched = Boolean(found);
        several.setAttribute("aria-pressed", String(Boolean(chosen)));
        foot.classList.toggle("row", !chosen);
        if (chosen) foot.replaceChildren(choosing());
        else foot.replaceChildren(h("button", { class: "quiet small", onclick: instruct }, icon("pencil"), "Instructions"), h("button", { class: "quiet small", onclick: recall }, icon("note"), "Memory"), h("button", { class: "quiet small", disabled: !current, title: "Save this chat as a file", "aria-label": "Save this chat as a file", onclick: save }, icon("save")));
      }
    }
    const model = view.models.find((m) => m.key === picked), newControls = JSON.stringify([view.models, view.picks, picked, view.busy, thinking, efforts[picked], notes, view.hears, view.voices?.length, speaking(), searching, navigator.onLine, tools, view.tools, simple(), asksFolder()]);
    if (newControls !== controlsKey) {
      controlsKey = newControls;
      const left = [
        h("button", { class: "icon quiet", title: "Add files: pictures, PDF, Office, text, code or sound", "aria-label": "Add files: pictures, PDF, Office, text, code or sound", onclick: () => file.click() }, icon("clip")),
        picker({ label: "Model", value: picked, pick: (key) => { picked = key; keep("model", key); draw(); }, options: bestFirst(view.models.map((m) => ({ ...m, about: [speedWords(m.speed, simple(), true), m.mb > 0 && `${(m.mb / 1024).toFixed(1)} GB`].filter(Boolean).join(" · ") || m.about, off: !m.ready && "Not downloaded yet", group: m.only ? "Only in private mode" : "" })), view.picks) }),
        !simple() && !state.private && model?.contexts?.length > 1 && picker({ label: "How much it remembers", value: model.context, text: kilo(model.context), options: model.contexts.map((c) => ({ key: c.size, name: `${kilo(c.size)} tokens`, about: c.about })), pick: async (size) => { await post("talk-context", { model: model.key, size }); toast(`${model.name} remembers ${kilo(size)} tokens from your next message on.`); open(); } }),
        model?.thinks && h("div", { class: `think thinker ${thinking ? "on" : ""}` }, h("button", { class: "quiet", "aria-pressed": String(thinking), title: thinking ? "Thinks before it answers. Press to turn it off" : "Slower, but better at hard questions", onclick: () => setThinking(!thinking) }, icon("brain"), "Think"), model.effort && effortMenu(model)),
        !state.private && h("button", { class: `think brief ${online() ? "on" : "quiet"}`, disabled: !navigator.onLine, "aria-label": "Search", "aria-pressed": String(online()), title: navigator.onLine ? "Looks things up on the internet first. The search words leave this computer" : "You are offline", onclick: () => { searching = !searching; draw(); if (searching) searchNote(); } }, icon("globe"), "Search"),
        !state.private && h("button", { class: `think brief ${asksFolder() ? "on" : "quiet"}`, "aria-label": "Folder", "aria-pressed": String(Boolean(asksFolder())), title: "Ask about a folder of documents on this PC", onclick: () => folderSheet(asksFolder, (id) => { folder = id; draw(); }) }, icon("files"), "Folder"),
        !state.private && h("button", { class: `think brief ${notes ? "on" : "quiet"}`, "aria-label": "Memory", "aria-pressed": String(notes), title: "On: it adds lasting facts about you to its memory by itself. Remember and forget always work", onclick: () => { notes = !notes; keep("notes", notes ? "1" : "0"); draw(); } }, icon("note"), "Memory"),
        view.tools?.length > 0 && toolbox.update(view.tools, tools, (next) => { tools = next; keep("tools", JSON.stringify(next)); draw(); }),
      ], right = [
        !state.private && ring,
        view.voices && (speaking() ? h("button", { class: "icon talking", title: "Stop talking", "aria-label": "Stop talking", onclick: () => { reading = null; hush(); } }, icon("speaker")) : h("button", { class: "icon quiet", title: "Voice: when it reads aloud, and how it sounds", "aria-label": "Voice", onclick: () => view.voices.length ? voiceSheet(view.voices) : getVoice() }, icon("speaker"))),
        view.hears !== undefined && mic.node,                    // not in private mode
        view.busy && h("button", { class: "icon", title: "Stop", "aria-label": "Stop", onclick: () => { reading = null; if (speaking()) hush(); order("stop"); } }, icon("stop")),
        h("button", { class: "main icon", title: view.busy && !state.private ? "Send: it waits for its turn" : "Send", "aria-label": "Send", onclick: send }, icon("send")),
      ];
      const fresh = left.filter(Boolean);
      if (fresh.at(-1) === toolbox.node && toolbox.node.parentNode === leftRow) {      // it stays where it is: taken out and put back, an open menu would flash
        for (const old of [...leftRow.children]) if (old !== toolbox.node) old.remove();
        toolbox.node.before(...fresh.slice(0, -1));
      } else leftRow.replaceChildren(...fresh);
      rightRow.replaceChildren(...right.filter(Boolean));
    }
    const seers = view.models.filter((m) => m.sees && m.ready && !m.only), eye = view.models.find((m) => m.key === view.eye), blind = images.length > 0 && !sees() && eye;
    const link = state.private || online() || !navigator.onLine ? "" : linkIn(input.value);
    const addedNow = JSON.stringify([files.map((f) => [f.name, f.note]), images.length, images.at(-1)?.length, doing, blind && eye.key, aimed, asksFolder(), folderOf(asksFolder()), topicNow(), hostOf(link), opens === link, taping, !doing && tapes.map((t) => t.name)]);
    if (addedNow !== addedKey) {
      addedKey = addedNow;
      added.replaceChildren(...[...files.map((f, i) => h("span", { class: "pill" }, icon("file"), h("button", { class: "link clip", title: "See what the model reads", onclick: () => fileSheet(f) }, f.name), f.note && h("span", { class: "faint" }, f.note), h("button", { class: "icon quiet", "aria-label": `Remove ${f.name}`, onclick: () => { files.splice(i, 1); draw(); } }, icon("cross")))),
        ...images.map((src, i) => h("span", { class: "thumb" }, h("img", { src, alt: "A picture to send" }), h("button", { class: "icon quiet", "aria-label": "Remove the picture", onclick: () => { images.splice(i, 1); draw(); } }, icon("cross")))),
        topicNow() && h("button", { class: "pill", title: "The topic of this chat. Its instructions count here", onclick: () => topicSheet(topicNow(), () => open()) }, icon("note"), h("span", { class: "clip" }, topicNow().name)),
        asksFolder() && h("span", { class: "pill", title: folderOf(asksFolder()) ? folderWords(folderOf(asksFolder())) : "" }, icon("files"), h("span", { class: "clip" }, folderOf(asksFolder()) ? `${folderOf(asksFolder()).name}: ${folderWords(folderOf(asksFolder()))}` : "A folder that is not in the list any more"), h("button", { class: "icon quiet", "aria-label": "Do not ask the folder", onclick: () => { folder = ""; draw(); } }, icon("cross"))),
        hostOf(link) && h("button", { class: `pill ${opens === link ? "on" : ""}`, "aria-pressed": String(opens === link), title: "Curlicue opens this one page and shows it to the model. The website sees your internet address. No search service is asked", onclick: () => { opens = opens === link ? "" : link; draw(); input.focus(); } }, icon("globe"), h("span", { class: "clip" }, opens === link ? `Reads the page at ${hostOf(link)}` : `Read the page at ${hostOf(link)}`)),
        aimed && h("span", { class: "pill" }, icon("aim"), h("span", { class: "clip" }, `About: ${aimed.text || aimed.tag}`), h("button", { class: "icon quiet", "aria-label": "Not about this part", onclick: () => { aimed = null; draw(); } }, icon("cross"))),
        taping && h("span", { class: "pill", title: "Up to four minutes, your words go into the box. After that it becomes a recording with the time of each part, for two hours at most" }, icon("mic"), h("span", {}, `${taping}. Press the microphone to end it`)),
        ...(doing ? [] : tapes).map((tape) => h("span", { class: "pill" }, icon("mic"), h("button", { class: "link clip", title: tape.name, onclick: () => add(tape) }, "Write down the recording"), h("button", { class: "icon quiet", title: "Save the sound", "aria-label": "Save the sound", onclick: () => saveTape(tape) }, icon("save")), h("button", { class: "icon quiet", "aria-label": "Throw the recording away", onclick: () => { tapes = tapes.filter((t) => t !== tape); draw(); } }, icon("cross")))),
        doing && h("span", { class: "pill" }, h("span", { class: "clip reading" }, doing), h("button", { class: "icon quiet", "aria-label": "Stop reading the file", onclick: () => { reads++; doing = ""; draw(); } }, icon("cross"))),
        blind && h("div", { class: "row small muted blind" }, icon("eyeoff"), h("span", {}, "This model cannot see, so"), seers.length > 1 ? picker({ label: "Describes pictures", value: eye.key, options: seers, pick: async (key) => { if (await post("settings", { eyes: key })) open(); } }) : h("b", {}, eye.name), h("span", {}, "describes the picture first. That takes longer: both are loaded in turn."))].filter(Boolean));
    }
  };
  room = h("section", { class: "talk-main", ondragover: drop, ondrop: drop }, bar, h("div", { class: "air" }), list, h("div", { class: "talk-box" }, toEnd, full, h("div", { class: "composer" }, saved.node, added, input, controls), file), h("div", { class: "under" }, starters, launch), theatre.node, stove.node);
  if (!state.private) watchFolders(() => { if (!room.isConnected) return false; draw(); });
  const keys = (event) => { if (state.private) return; if (event.key === "Escape" && chosen) choose(null); if (event.ctrlKey && event.key === "k") { event.preventDefault(); search.focus(); } if (event.ctrlKey && event.shiftKey && event.key === "O") { event.preventDefault(); fresh(); } };
  for (const part of [room, side]) part.addEventListener("keydown", keys);
  draw();
  open().then(() => { grow(); input.focus(); });
  return Object.assign(room, { side });
}
