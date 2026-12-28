// The Computer side of the Agent section: say what should happen on this computer, watch it step by step, and allow what needs it.
import { ago, diffView, h, icon, onFrame, toast } from "./util.js";
import { get, on, post } from "./state.js";
import { markdown } from "./markdown.js";
import { picker } from "./menu.js";
import { showSheet } from "./sheets.js";
import { swap } from "./motion.js";
import { waiting } from "./waiting.js";

const GOOD = 60;                                                 // from this score on a model gets most of the work right
const IDEAS = [["file", "Tidy my Downloads", "Look in my Downloads folder and suggest how to sort it into folders by kind. Show me the plan, then do it when I say yes."],
  ["spark", "Find a file", "Find the newest PDF files on this computer from the last 30 days and tell me in one line each what they are about."],
  ["pencil", "Sum up a document", "Read the newest document in my Documents folder and write a summary of half a page next to it."],
  ["globe", "Look something up", "Find out on the web which films came out this week, and save the list as films.md in your folder."],
  ["box", "Check this computer", "Check how this computer is doing: free space, memory, battery and what uses the most. Tell me what I could do about it."],
  ["code", "Rename photos", "Look in my Pictures folder and suggest better names for the files there, with the date first."]];
const SIGN = { look_in: "file", find_files: "file", find_text: "file", read_file: "file", write_file: "pencil", change_file: "pencil", make_folder: "plus", move: "next", copy: "copy", to_bin: "bin", run_command: "code", open_for_user: "play", about_computer: "box", look_at_screen: "image" };
const kept = (name) => localStorage.getItem(`computer-${name}`) || "", keep = (name, value) => localStorage.setItem(`computer-${name}`, value);

let current = "", draft = "", refresh = null, openSteps = new Set();
on("computer", (message) => refresh?.(message));

/** Another part of the app wants this chat on the screen. */
export const openComputer = (id) => { current = id; refresh?.({ changed: true }); };

export function computer() {
  const room = h("div", { class: "talk-main computer" }), list = h("div", { class: "chat", role: "log" }), inner = h("div", { class: "talk-inner" }), side = h("div", { class: "slot-list" }), under = h("div", { class: "launch" }), problem = h("div", { class: "talk-inner" });
  let view = null, chosen = kept("model"), think = kept("think") === "1", asked = "", bottom = true, wait = null;
  list.append(inner);
  list.addEventListener("scroll", () => { bottom = list.scrollHeight - list.scrollTop - list.clientHeight < 60; });
  const input = h("textarea", { rows: 1, placeholder: "What should it do on this computer?", "aria-label": "What it should do", value: draft }), grow = () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 220)}px`; };
  input.addEventListener("input", () => { draft = input.value; grow(); });
  input.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(); } });
  const left = h("div", { class: "row wrap" }), right = h("div", { class: "row" });
  const box = h("div", { class: "talk-box" }, h("div", { class: "composer" }, input, h("div", { class: "row controls" }, left, right)));
  const note = h("p", { class: "faint small computer-note" }, "It works with your rights on your real files, and asks before it changes anything outside of its own folder. Read what it asks. Models make mistakes.");
  room.append(h("div", { class: "air" }), list, problem, box, h("div", { class: "under" }, under, note));

  async function look() {
    try { view = await get("computer", current ? { id: current } : {}); } catch (error) { return problem.replaceChildren(h("div", { class: "line warn" }, icon("alert"), error.message)); }
    if (current && !view.chat) { current = ""; }
    draw();
  }
  const soon = onFrame(look);
  const open = (id) => { current = id; bottom = true; look(); if (!id) input.focus(); };

  async function send(text = input.value.trim()) {
    if (!text) return input.focus();
    if (view?.working) return toast("It is still busy. Press Stop first.");
    if (!chosen) return models();
    const made = await post("computer-send", { text, model: chosen, think, id: current });
    if (!made) return;
    if (text === input.value.trim()) { input.value = draft = ""; grow(); }
    current = made.id; bottom = true;
    look();
  }

  // -------------------------------------------------------------- the conversation
  const stepNode = (s, id, key) => {
    if (s.say) return h("div", { class: "prose did-say" }, markdown(s.say));
    const mark = { ok: "check", bad: "cross", no: "cross", stopped: "stop" }[s.state];
    const head = [mark ? icon(mark) : h("i", { class: "live-dot live" }), icon(SIGN[s.tool] || "globe"), h("span", { class: "grow break" }, s.what, { no: " · you said no", bad: " · did not work", asks: " · asks you" }[s.state] && h("span", { class: "faint" }, { no: " · you said no", bad: " · did not work", asks: " · asks you" }[s.state])),
      s.undo && !view.working && h("button", { class: "quiet small", onclick: async (event) => { event.preventDefault(); if (await post("computer-undo", { id, step: s.undo })) { toast("Taken back."); look(); } } }, icon("back"), "Undo"), s.undone && h("span", { class: "faint small" }, "taken back")];
    return s.came ? h("details", { class: `did ${s.state}`, open: openSteps.has(key), ontoggle: (event) => { openSteps[event.currentTarget.open ? "add" : "delete"](key); } }, h("summary", {}, head), h("pre", { class: "small" }, s.came)) : h("div", { class: `did ${s.state}` }, head);
  };

  function question(ask) {
    const say = h("input", { type: "text", placeholder: "Or say what it should do instead", "aria-label": "What it should do instead", maxlength: 500 }), reply = (yes, always = false) => async () => { await post("computer-answer", { question: ask.id, yes, always, note: yes ? "" : say.value }); look(); };
    say.addEventListener("keydown", (event) => { if (event.key === "Enter" && say.value.trim()) reply(false)(); });
    return h("div", { class: "call-ask computer-ask", role: "group", "aria-label": "It asks for permission" }, h("div", { class: "row" }, icon("shield"), h("b", { class: "grow break" }, `${ask.title}?`)),
      ask.detail && (ask.kind === "diff" ? diffView(ask.detail) : h("pre", { class: "small" }, ask.detail)),
      h("div", { class: "row wrap" }, h("button", { class: "main", onclick: reply(true) }, "Allow"), ask.rule && h("button", { onclick: reply(true, true) }, ask.rule.startsWith("write") ? "Allow this folder in this chat" : "Allow the same in this chat"), h("button", { onclick: reply(false) }, "No")), say);
  }

  function entry(e, last, id, at) {
    if (e.who === "you") return h("div", { class: "mine" }, h("div", { class: "bubble you break" }, e.text));
    const busy = last && view.working && view.now === id;
    return h("div", { class: "answer" }, (e.steps || []).length > 0 && h("div", { class: "did-list" }, e.steps.map((s, i) => stepNode(s, id, `${at} ${i}`))),
      busy && view.asking && question(view.asking), e.text && h("div", { class: "prose" }, markdown(e.text)), e.note && h("div", { class: "faint small" }, e.note),
      busy && !view.asking && !e.text && h("div", { class: "typing small muted" }, view.status || "Starting"));
  }

  // -------------------------------------------------------------- the page
  function draw() {
    const { chat } = view, able = view.models.filter((m) => !m.no), best = [...able].sort((a, b) => (b.test?.score ?? -1) - (a.test?.score ?? -1))[0], fresh = !chat;
    if (!able.some((m) => m.key === chosen)) chosen = best?.key || "";
    const mine = able.find((m) => m.key === chosen), here = view.working && view.now === chat?.id;
    room.classList.toggle("fresh", fresh);
    const typed = inner.querySelector(".computer-ask input")?.value, focused = document.activeElement?.closest?.(".computer-ask") !== null && document.activeElement?.tagName === "INPUT";
    if (view.asking && view.asking.id === asked && inner.querySelector(".computer-ask")) { /* nothing moves under the mouse while it asks */ }
    else {
      asked = view.asking?.id || "";
      inner.replaceChildren(...(fresh ? [h("div", { class: "hello" }, h("h1", {}, "What should I do?"), h("p", { class: "muted" }, "Files, programs, commands and web pages: a model works on this computer for you, step by step."))] : chat.entries.map((e, i) => entry(e, i === chat.entries.length - 1, chat.id, i))));
      if (typed && focused) { const again = inner.querySelector(".computer-ask input"); if (again) { again.value = typed; again.focus(); } }
      if (bottom) list.scrollTop = list.scrollHeight;
    }
    under.hidden = !fresh;
    if (fresh && !under.childElementCount) under.replaceChildren(...IDEAS.map(([sign, name, text]) => h("button", { onclick: () => { input.value = draft = text; grow(); input.focus(); } }, icon(sign), h("b", { class: "clip" }, name), h("span", { class: "clip" }, text))));
    problem.replaceChildren(...[view.testing && testLine(), !view.testing && view.problem && h("div", { class: "line warn" }, icon("alert"), h("span", { class: "break" }, view.problem)),
      !able.length && h("div", { class: "line warn" }, icon("alert"), h("span", { class: "grow" }, "None of your models can use tools. Get one under Models: the ones that are suggested there can.")),
      mine?.test && mine.test.score < GOOD && fresh && h("div", { class: "faint small center" }, `${mine.name} got ${mine.test.score} of 100 in the test, so give it small jobs and check what it did.`)].filter(Boolean));
    left.replaceChildren(h("button", { class: "small", title: "Choose the model, and test which is best at this", onclick: models }, icon("box"), mine ? mine.name : "Choose a model", mine?.test && h("span", { class: "faint num" }, ` ${mine.test.score}`)),
      h("button", { class: `small think ${think ? "on" : ""}`, "aria-pressed": String(think), title: "Slower, better at hard jobs", onclick: () => { think = !think; keep("think", think ? "1" : ""); draw(); } }, icon("brain"), "Think"));
    right.replaceChildren(h("button", { class: "icon small quiet", title: "Its own folder", "aria-label": "Its own folder", onclick: () => post("computer-files") }, icon("file")),
      here ? h("button", { class: "icon main", title: "Stop", "aria-label": "Stop", onclick: () => post("computer-stop") }, icon("stop")) : h("button", { class: "icon main", title: "Send", "aria-label": "Send", onclick: () => send() }, icon("send")));
    swap(side, [h("button", { class: "main", "data-id": "new", onclick: () => open("") }, icon("plus"), "New"), ...view.chats.map((c) => h("div", { class: `talk ${c.id === current ? "on" : ""}`, "data-id": c.id },
      h("button", { class: "name", title: c.title, onclick: () => open(c.id) }, h("span", { class: "clip" }, c.title), h("span", { class: "faint small" }, c.working ? "Working" : ago(c.changed))),
      h("button", { class: "icon quiet", title: "Delete this chat", "aria-label": `Delete ${c.title}`, onclick: (event) => remove(c.id, event.currentTarget) }, icon("bin"))))], { calm: true });
  }
  async function remove(id, button) {
    if (!button.dataset.sure) { button.dataset.sure = "1"; button.classList.add("danger"); button.title = "Press again to delete it"; toast("Press the bin again to delete this chat. The files it made stay."); return; }
    if (await post("computer-delete", { id })) { if (id === current) current = ""; look(); }
  }

  // -------------------------------------------------------------- which model
  let line = null, bar = null, sheet = null, shown = false;
  function testLine() {
    const t = view.testing;
    return h("div", { class: "claw-testing" }, h("div", { class: "row" }, line = h("div", { class: "small typing grow" }, `${t.name}: ${t.doing}`), h("button", { class: "small", onclick: () => post("computer-stop") }, icon("stop"), "Stop the test")), bar = h("div", { class: "bar", vars: { "--part": t.part, "--tone": "var(--accent)" } }, h("i")));
  }
  const words = (m) => m.no || [m.test ? `${m.test.right} of ${m.test.of} jobs right · ${m.test.each} s each · ${m.test.speed} tokens a second` : "Not tested yet", `${Math.round(m.context / 1024)}k context`, m.sees && (m.test?.sees === false ? "missed the test picture" : "can look at the screen")].filter(Boolean).join(" · ");
  const result = ({ name, test: t }) => h("details", { class: "small", open: shown, ontoggle: (event) => { shown = event.currentTarget.open; } }, h("summary", {}, `What ${name} could do`), h("ul", { class: "claw-jobs" }, t.jobs.map((j) => h("li", { class: j.ok ? "" : "bad-text" }, icon(j.ok ? "check" : "cross"), h("span", { class: "grow" }, j.name), h("span", { class: "faint" }, ["", "Easy", "Medium", "Hard"][j.level] || "")))));
  function models() {
    const can = view.models.filter((m) => !m.no), rank = (m) => (m.no ? -2 : m.test?.score ?? -1), sorted = [...view.models].sort((a, b) => rank(b) - rank(a)), fresh = can.filter((m) => !m.test), best = can.filter((m) => m.test).sort((a, b) => b.test.score - a.test.score || a.test.each - b.test.each)[0], picked = can.find((m) => m.key === chosen);
    const test = async (all) => { if (await post("computer-test", { keys: all.map((m) => m.key) })) { sheet?.close(); look(); } };
    sheet = showSheet("Which model does the work", [
      h("div", { class: "claw-models", role: "group", "aria-label": "Model" }, sorted.map((m) => h("button", { disabled: Boolean(m.no), "aria-pressed": String(m.key === chosen), onclick: () => { chosen = m.key; keep("model", chosen); sheet.close(); draw(); } }, h("span", { class: "grow" }, h("b", {}, m.name), h("span", { class: "faint small block" }, words(m))),
        m === best && m.test.score >= GOOD && h("span", { class: "pill good" }, "Best at this"), m.test && h("span", { class: "claw-score", vars: { "--part": m.test.score / 100, "--tone": m.test.score >= GOOD ? "var(--good)" : "var(--warn)" } }, h("b", { class: "num" }, m.test.score), h("i"))))),
      !view.models.length && h("p", { class: "muted" }, "Add a model under Models first."),
      picked?.test && result(picked),
      h("p", { class: "faint small" }, "The test gives a model 16 jobs on a made-up computer, from easy to hard, and looks at how it left things. It takes 5 to 20 minutes for each model."),
      can.length > 0 && h("div", { class: "row wrap" }, fresh.length > 0 && fresh.length < can.length && h("button", { onclick: () => test(fresh) }, icon("flask"), "Test the new ones"), h("button", { onclick: () => test(can) }, icon("flask"), can.length > 1 ? "Test all" : "Test it")),
      view.old && h("div", { class: "line" }, h("span", { class: "grow small muted" }, "OpenClaw is not needed any more: this does its work inside Curlicue. Its program still takes about 0.7 GB."), h("button", { class: "small", onclick: async () => { if (await post("computer-old")) { sheet.close(); toast("Removed. Its files and what it knew stay."); look(); } } }, "Remove it"))], true);
  }

  refresh = (message) => {
    if (!room.isConnected && view) { refresh = null; return; }
    if (message.testing && line?.isConnected) { line.textContent = `${message.testing.name}: ${message.testing.doing}`; bar.style.setProperty("--part", message.testing.part); return; }
    if (message.part) return;                                    // single words: the answer is drawn when a step is over
    soon();
  };
  look();
  return Object.assign(room, { side });
}
