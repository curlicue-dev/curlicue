// Two sides of the Agent section that work alike: Computer does things on this computer, Code works on the code in a folder. Say what should happen, watch it step by step, and allow what needs it.
import { ago, diffView, h, icon, onFrame, toast } from "./util.js";
import { get, on, post, simple } from "./state.js";
import { markdown } from "./markdown.js";
import { picker } from "./menu.js";
import { showSheet } from "./sheets.js";
import { swap } from "./motion.js";
import { waiting } from "./waiting.js";
import { trouble } from "./trouble.js";
import { getEars, getVoice } from "./ears.js";
import { speaking, hush, voiceSheet } from "./speech.js";
import { recorder } from "./voice.js";
import { calling, endCall, forAlways, pardon, startCall, yesOrNo } from "./call.js";

const GOOD = 60;                                                 // from this score on a model gets most of the work right
const IDEAS = [["file", "Tidy my Downloads", "Look in my Downloads folder and suggest how to sort it into folders by kind. Show me the plan, then do it when I say yes."],
  ["spark", "Find a file", "Find the newest PDF files on this computer from the last 30 days and tell me in one line each what they are about."],
  ["pencil", "Sum up a document", "Read the newest document in my Documents folder and write a summary of half a page next to it."],
  ["globe", "Look something up", "Find out on the web which films came out this week, and save the list as films.md in your folder."],
  ["box", "Check this computer", "Check how this computer is doing: free space, memory, battery and what uses the most. Tell me what I could do about it."],
  ["screen", "Show me how", "Open Settings on my screen and show me where I can change the size of text. Go slowly and say what you do."]];
const SIGN = { look_in: "file", find_files: "file", find_text: "file", read_file: "file", write_file: "pencil", change_file: "pencil", make_folder: "plus", move: "next", copy: "copy", to_bin: "bin", run_command: "code", read: "file", glob: "file", grep: "file", write: "pencil", edit: "pencil", shell: "code", open_for_user: "play", about_computer: "box", look_at_screen: "image", see_window: "screen", click: "aim", type_text: "pencil", press_keys: "pencil", scroll: "down", drag: "aim", wait: "clock" };
const CODE_IDEAS = [["file", "Explain this project", "Look through this project and tell me what it does, how it is built, and where to begin reading."],
  ["aim", "Find a mistake", "Something is wrong: … Find the cause, mend it there, and tell me what it was."],
  ["plus", "Add something", "Add … in the same style as the code that is there."],
  ["flask", "Write tests", "Write tests for the most important parts of this project that have none, and run them."],
  ["pencil", "Tidy the code", "Find the part of this project that is hardest to read and make it simpler, without changing what it does."],
  ["spark", "Start something new", "Make a small web page in this folder: …"]];
const SIDES = {
  computer: { ideas: IDEAS, title: "What should I do?", about: "Files, programs, commands and web pages: a model works on this computer for you, step by step.", hint: "What should it do on this computer?", folder: "Its own folder",
    note: "It works with your rights on your real files, and asks before it changes anything outside of its own folder. Read what it asks. Models make mistakes.",
    test: "The test gives a model 16 jobs on a made-up computer, from easy to hard, and looks at how it left things. It takes 5 to 20 minutes for each model." },
  coder: { ideas: CODE_IDEAS, title: "What should I build?", about: "Choose a folder with code, and say what to change, mend or build. A model works on it, step by step.", hint: "What should change in this project?", folder: "Open the folder",
    note: "It changes files in the folder without asking, and each change has an Undo button. It asks before each command: a command can do anything that you could do. Models make mistakes.",
    test: "The test gives a model 12 small projects, from easy to hard, and tries the code afterwards. It takes 10 to 40 minutes for each model." },
};
const kept = {};                                                 // for each side: the chat that is open, what is typed, and who draws it
for (const kind of Object.keys(SIDES)) { kept[kind] = { current: "", draft: "", refresh: null, open: new Set() }; on(kind, (message) => kept[kind].refresh?.(message)); }
on("warm", async () => { if (!simple()) for (const kind of Object.keys(SIDES)) if (!kept[kind].view && !kept[kind].current) try { kept[kind].view ||= await get(kind); } catch { /* it is asked again when it is opened */ } });
const goTo = (kind) => (id) => { kept[kind].current = id; kept[kind].refresh?.({ changed: true }); };
/** Another part of the app wants this chat on the screen. */
export const openComputer = goTo("computer"), openCoder = goTo("coder");
export const computer = () => build("computer"), coder = () => build("coder");

function build(kind) {
  const my = kept[kind], about = SIDES[kind], code = kind === "coder", recall = (name) => localStorage.getItem(`${kind}-${name}`) || "", keep = (name, value) => localStorage.setItem(`${kind}-${name}`, value);
  let place = recall("place");
  const room = h("div", { class: "talk-main computer" }), list = h("div", { class: "chat", role: "log" }), inner = h("div", { class: "talk-inner" }), side = h("div", { class: "slot-list" }), under = h("div", { class: "launch" }), problem = h("div", { class: "talk-inner" });
  let view = null, chosen = recall("model"), think = recall("think") === "1", asked = "", bottom = true, call = null, live = !code && recall("live") === "1", told = { entry: -1, steps: 0, done: false, ask: "" };
  list.append(inner);
  list.addEventListener("scroll", () => { bottom = list.scrollHeight - list.scrollTop - list.clientHeight < 60; });
  const input = h("textarea", { rows: 1, placeholder: about.hint, "aria-label": "What it should do", value: my.draft }), grow = () => { input.style.height = "auto"; input.style.height = `${Math.min(input.scrollHeight, 220)}px`; };
  input.addEventListener("input", () => { my.draft = input.value; grow(); });
  input.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey && !event.isComposing) { event.preventDefault(); send(); } });
  const mic = recorder((said) => { input.value = my.draft = [input.value.trim(), said].filter(Boolean).join(" "); grow(); input.focus(); }, () => { if (speaking()) hush(); }, () => { if (!view.hears) getEars(() => look()); return !view.hears; });
  const left = h("div", { class: "row wrap" }), right = h("div", { class: "row" });
  const box = h("div", { class: "talk-box" }, h("div", { class: "composer" }, input, h("div", { class: "row controls" }, left, right)));
  const note = h("p", { class: "faint small computer-note" }, about.note), line_ = h("div", { class: "talk-inner" });
  room.append(h("div", { class: "air" }), list, problem, line_, box, h("div", { class: "under" }, under, note));

  async function look() {
    try { view = await get(kind, my.current ? { id: my.current } : {}); } catch (error) { return problem.replaceChildren(h("div", { class: "line warn" }, icon("alert"), error.message)); }
    if (my.current && !view.chat) { my.current = ""; }
    my.view = view;
    draw();
    if (call) tellNew();
  }
  const soon = onFrame(look);
  const open = (id) => { my.current = id; bottom = true; look(); if (!id) input.focus(); };

  async function send(text = input.value.trim()) {
    if (!text) return input.focus();
    if (!code && view?.working && view.now === my.current && !view.testing) {      // a word in between
      if (await post("computer-hear", { text }) && text === input.value.trim()) { input.value = my.draft = ""; grow(); }
      return;
    }
    if (view?.working) return toast("It is still busy. Press Stop first.");
    if (!chosen) return models();
    if (code && !view.installed) return toast("Install the coding engine first.");
    if (code && !my.current && !place) return folders();
    const made = await post(`${kind}-send`, { text, model: chosen, think, id: my.current, place, live, spoken: Boolean(call) });
    if (!made) return;
    if (text === input.value.trim()) { input.value = my.draft = ""; grow(); }
    my.current = made.id; bottom = true;
    look();
  }

  // -------------------------------------------------------------- the screen, and the call
  const liveWords = [h("p", {}, "It sees what stands in your windows, moves the mouse and types, and you can watch every step."),
    h("ul", { class: "small muted" }, ["Move the mouse yourself, and it waits until you are done.", "A line at the top of the screen says what it does, with a button to stop it.", "It asks before it sends, buys, deletes or installs something, and before it types a command.", "Passwords stay yours: it cannot type in password fields, or look into password managers.",
      "Everything runs on this computer. Nobody else sees your screen."].map((t) => h("li", {}, t))), h("p", { class: "small muted" }, "Models make mistakes. Stay near, and save your work first.")];
  const setLive = (on) => { live = on; keep("live", on ? "1" : ""); draw(); };
  function askLive(then) {
    if (live || recall("live-known")) { setLive(true); return then?.(); }
    const sheet_ = showSheet("Let it use your screen", [...liveWords, h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: () => sheet_.close() }, "Not now"), h("button", { class: "main", onclick: () => { keep("live-known", "1"); sheet_.close(); setLive(true); then?.(); } }, "Let it"))]);
  }
  async function phone() {
    if (calling()) return endCall();
    if (!chosen) return models();
    if (!view.hears || !view.voices?.length) {                   // FOUND by the first real talk: it said to press the microphone, and there was none here. Now one thing follows the other, and then the call begins
      const on_ = async () => { await look(); if (room.isConnected) phone(); };
      return view.hears ? getVoice(on_, "This is the last part. Then the call begins.") : getEars(on_, view.voices?.length ? "Then the call begins." : "For a call it then also needs a voice to speak with, 150 MB more. It asks for that next.");
    }
    const last = view.chat?.entries.length - 1;
    told = { entry: last, steps: Infinity, done: true, ask: "" };   // what stands there already is not read out
    call = await startCall(view, heard, () => { call = null; if (room.isConnected) draw(); });
    if (!call) return;
    line_.replaceChildren(call.node);
    call.speak("Hi. What should I do?");
    draw();
  }
  /** A question as it is spoken. A short command is read out, a long one has to be looked at. It holds no word that would allow something, for the microphone may hear it. */
  const aloud = (ask) => ask.kind !== "command" ? `${ask.title}. Shall I?` : ask.detail.length <= 90 && !ask.detail.includes("\n") ? `I want to run a command. ${ask.title}. The command is: ${ask.detail}. Shall I?` : `I want to run a command. ${ask.title}. It is a long one, so look at it in Curlicue. Shall I?`;
  /** early: the question was not read out yet when they began to speak, so this is no answer to it. */
  async function heard(text, early) {
    const ask = !early && view.now === my.current && view.asking;
    if (ask) {
      if (pardon(text)) return call.speak(aloud(ask), true);
      const yes = yesOrNo(text);
      await post("computer-answer", { question: ask.id, yes: yes === true, always: yes === true && Boolean(ask.rule) && forAlways(text), note: yes === true || /^\W*\w+\W*$/.test(text) ? "" : text });
    } else if (view.working && /^\W*(stop|wait|cancel|hold on|pause|stop it|stop that)\W*$/i.test(text)) { await post("computer-stop"); call?.speak("Stopped."); }
    else await send(text);
    look();
  }
  /** Reads out what is new: what it says on the way, what it asks, and its answer. */
  function tellNew() {
    const at = (view.chat?.entries.length || 0) - 1, e = view.chat?.entries[at];
    if (!e || e.who !== "model") return;
    if (at !== told.entry) told = { entry: at, steps: 0, done: false, ask: "" };
    const steps = e.steps || [], busy = view.working && view.now === view.chat.id;
    steps.slice(told.steps).forEach((s) => s.say && call.speak(s.say)); told.steps = Math.max(steps.length, told.steps === Infinity ? 0 : told.steps);
    call.status(busy ? view.status || "Working" : "");
    if (busy && view.asking && view.asking.id !== told.ask) { told.ask = view.asking.id; call.speak(aloud(view.asking), true); }
    if (!busy && !told.done) { told.done = true; call.speak(e.note?.startsWith("You said no") ? e.note : e.text || (e.note === "Stopped." ? "" : e.note) || ""); }
  }

  // -------------------------------------------------------------- the conversation
  const stepNode = (s, id, key) => {
    if (s.heard) return h("div", { class: "mine" }, h("div", { class: "bubble you break" }, s.heard));
    if (s.say) return h("div", { class: "prose did-say" }, markdown(s.say));
    const mark = { ok: "check", bad: "cross", no: "cross", stopped: "stop" }[s.state];
    const head = [mark ? icon(mark) : h("i", { class: "live-dot live" }), icon(SIGN[s.tool] || "globe"), h("span", { class: "grow break" }, s.what, { no: " · you said no", bad: " · did not work", asks: " · asks you" }[s.state] && h("span", { class: "faint" }, { no: " · you said no", bad: " · did not work", asks: " · asks you" }[s.state])),
      s.undo && !view.working && h("button", { class: "quiet small", onclick: async (event) => { event.preventDefault(); if (await post(`${kind}-undo`, { id, step: s.undo })) { toast("Taken back."); look(); } } }, icon("back"), "Undo"), s.undone && h("span", { class: "faint small" }, "taken back")];
    const more = s.diff ? diffView(s.diff) : s.came && h("pre", { class: "small" }, s.came);
    return more ? h("details", { class: `did ${s.state}`, open: my.open.has(key), ontoggle: (event) => { my.open[event.currentTarget.open ? "add" : "delete"](key); } }, h("summary", {}, head), more) : h("div", { class: `did ${s.state}` }, head);
  };

  function question(ask) {
    const say = h("input", { type: "text", placeholder: "Or say what it should do instead", "aria-label": "What it should do instead", maxlength: 500 }), reply = (yes, always = false) => async () => { await post(`${kind}-answer`, { question: ask.id, yes, always, note: yes ? "" : say.value }); look(); };
    say.addEventListener("keydown", (event) => { if (event.key === "Enter" && say.value.trim()) reply(false)(); });
    return h("div", { class: "call-ask computer-ask", role: "group", "aria-label": "It asks for permission" }, h("div", { class: "row" }, icon("shield"), h("b", { class: "grow break" }, `${ask.title}?`)),
      ask.detail && (ask.kind === "diff" ? diffView(ask.detail) : h("pre", { class: "small" }, ask.detail)),
      h("div", { class: "row wrap" }, h("button", { class: "main", onclick: reply(true) }, "Allow"), ask.rule && h("button", { onclick: reply(true, true) }, ask.rule.startsWith("write") ? "Allow this folder in this chat" : code ? "Allow exactly this in this chat" : "Allow the same in this chat"), h("button", { onclick: reply(false) }, "No")), say);
  }

  function entry(e, last, id, at) {
    if (e.who === "you") return h("div", { class: "mine" }, h("div", { class: "bubble you break" }, e.text));
    const busy = last && view.working && view.now === id;
    return h("div", { class: "answer" }, (e.steps || []).length > 0 && h("div", { class: "did-list" }, e.steps.map((s, i) => stepNode(s, id, `${at} ${i}`))),
      busy && view.asking && question(view.asking), e.text && h("div", { class: "prose" }, markdown(e.text)), !busy && trouble(e, null),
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
      inner.replaceChildren(...(fresh ? [h("div", { class: "hello" }, h("h1", {}, about.title), h("p", { class: "muted" }, about.about))] : chat.entries.map((e, i) => entry(e, i === chat.entries.length - 1, chat.id, i))));
      if (typed && focused) { const again = inner.querySelector(".computer-ask input"); if (again) { again.value = typed; again.focus(); } }
      if (bottom) list.scrollTop = list.scrollHeight;
    }
    under.hidden = !fresh;
    if (fresh && !under.childElementCount) under.replaceChildren(...about.ideas.map(([sign, name, text]) => h("button", { onclick: () => { input.value = my.draft = text; grow(); input.focus(); if (sign === "screen" && !live) askLive(); } }, icon(sign), h("b", { class: "clip" }, name), h("span", { class: "clip" }, text))));
    problem.replaceChildren(...[code && engine(), view.testing && testLine(), !view.testing && view.problem && h("div", { class: "line warn" }, icon("alert"), h("span", { class: "break" }, view.problem)),
      !able.length && h("div", { class: "line warn" }, icon("alert"), h("span", { class: "grow" }, "None of your models can use tools. Get one under Models: the ones that are suggested there can.")),
      mine?.test && mine.test.score < GOOD && fresh && h("div", { class: "faint small center" }, `${mine.name} got ${mine.test.score} of 100 in the test, so give it small jobs and check what it did.`)].filter(Boolean));
    left.replaceChildren(...[code && h("button", { class: "small", title: chat ? chat.place : place || "Choose the folder with your code", disabled: Boolean(chat), onclick: folders }, icon("file"), h("span", { class: "clip" }, nameOf(chat ? chat.place : place) || "Choose a folder")), h("button", { class: "small", title: "Choose the model, and test which is best at this", onclick: models }, icon("box"), mine ? mine.name : "Choose a model", mine?.test && h("span", { class: "faint num" }, ` ${mine.test.score}`)),
      h("button", { class: `small think ${think ? "on" : ""}`, "aria-pressed": String(think), title: "Slower, better at hard jobs", onclick: () => { think = !think; keep("think", think ? "1" : ""); draw(); } }, icon("brain"), "Think"),
      !code && h("button", { class: `small think ${live ? "on" : ""}`, "aria-pressed": String(live), title: "It sees your windows, and uses the mouse and the keyboard", onclick: () => live ? setLive(false) : askLive() }, icon("screen"), "Use my screen")].filter(Boolean));
    input.placeholder = here && !code ? "Say something in between" : about.hint;
    right.replaceChildren(...[!code && able.length > 0 && view.hears !== undefined && h("button", { class: `small ${call ? "on" : ""}`, title: "Talk with it while it works on your screen", onclick: () => call ? phone() : askLive(phone) }, icon("phone"), call ? "End call" : "Call it"), !code && view.voices?.length > 0 && h("button", { class: "icon small quiet", title: "How it sounds in a call", "aria-label": "Voice", onclick: () => voiceSheet(view.voices) }, icon("speaker")), !code && !call && view.hears !== undefined && mic.node, (!code || chat) && h("button", { class: "icon small quiet", title: about.folder, "aria-label": about.folder, onclick: () => post(`${kind}-files`, { id: my.current }) }, icon("file")),
      here ? h("button", { class: "icon main", title: "Stop", "aria-label": "Stop", onclick: () => post(`${kind}-stop`) }, icon("stop")) : h("button", { class: "icon main", title: "Send", "aria-label": "Send", onclick: () => send() }, icon("send"))].filter(Boolean));
    swap(side, [h("button", { class: "main", "data-id": "new", onclick: () => open("") }, icon("plus"), "New"), ...view.chats.map((c) => h("div", { class: `talk ${c.id === my.current ? "on" : ""}`, "data-id": c.id },
      h("button", { class: "name", title: c.title, onclick: () => open(c.id) }, h("span", { class: "clip" }, c.title), h("span", { class: "faint small clip" }, [code && nameOf(c.place), c.working ? "Working" : ago(c.changed)].filter(Boolean).join(" · "))),
      h("button", { class: "icon quiet", title: "Delete this chat", "aria-label": `Delete ${c.title}`, onclick: (event) => remove(c.id, event.currentTarget) }, icon("bin"))))], { calm: true });
  }
  async function remove(id, button) {
    if (!button.dataset.sure) { button.dataset.sure = "1"; button.classList.add("danger"); button.title = "Press again to delete it"; toast("Press the bin again to delete this chat. The files it made stay."); return; }
    if (await post(`${kind}-delete`, { id })) { if (id === my.current) my.current = ""; look(); }
  }

  // -------------------------------------------------------------- the folder and the engine of the Code side
  const nameOf = (path) => (path || "").split("\\").filter(Boolean).pop() || "";
  function folders() {
    const take = (folder) => { if (!folder) return; place = folder; keep("place", folder); box_.close(); draw(); input.focus(); };
    const box_ = showSheet("Which folder", [h("p", { class: "muted small" }, "The folder of one project. An empty one is fine too, to start something new."),
      ...view.places.map((p) => h("button", { class: "slot-row", onclick: () => take(p) }, icon("file"), h("span", { class: "grow" }, h("b", { class: "block" }, nameOf(p)), h("span", { class: "faint small block break" }, p)))),
      h("div", { class: "row" }, h("button", { class: "main", onclick: async () => take((await post("browse", {}))?.folder) }, icon("plus"), "Choose a folder"))]);
  }
  let loading = null;
  function engine() {
    if (view.installing) return h("div", { class: "claw-testing" }, h("div", { class: "row" }, h("div", { class: "small typing grow" }, `${view.installing.doing} the coding engine`), h("button", { class: "small", onclick: () => post("coder-stop") }, icon("stop"), "Stop")), loading = h("div", { class: "bar", vars: { "--part": view.installing.part, "--tone": "var(--accent)" } }, h("i")));
    if (view.installed && !view.newer) return null;
    return h("div", { class: "line" }, icon("box"), h("span", { class: "grow small" }, view.installed ? "A newer coding engine is ready." : `This side works with opencode, an open source coding agent (MIT licence). Curlicue downloads it once, ${view.megabytes} MB.`),
      h("button", { class: "main small", onclick: async () => { await post("coder-install", {}); look(); } }, icon("save"), view.installed ? "Update it" : "Install"));
  }

  // -------------------------------------------------------------- which model
  let line = null, bar = null, sheet = null, shown = false;
  function testLine() {
    const t = view.testing;
    return h("div", { class: "claw-testing" }, h("div", { class: "row" }, line = h("div", { class: "small typing grow" }, `${t.name}: ${t.doing}`), h("button", { class: "small", onclick: () => post(`${kind}-stop`) }, icon("stop"), "Stop the test")), bar = h("div", { class: "bar", vars: { "--part": t.part, "--tone": "var(--accent)" } }, h("i")));
  }
  const words = (m) => m.no || [m.test ? `${m.test.right} of ${m.test.of} jobs right · ${m.test.each} s each · ${m.test.speed} tokens a second` : "Not tested yet", `${Math.round(m.context / 1024)}k context`, m.sees && (m.test?.sees === false ? "missed the test picture" : "can look at the screen")].filter(Boolean).join(" · ");
  const result = ({ name, test: t }) => h("details", { class: "small", open: shown, ontoggle: (event) => { shown = event.currentTarget.open; } }, h("summary", {}, `What ${name} could do`), h("ul", { class: "claw-jobs" }, t.jobs.map((j) => h("li", { class: j.ok ? "" : "bad-text" }, icon(j.ok ? "check" : "cross"), h("span", { class: "grow" }, j.name), h("span", { class: "faint" }, ["", "Easy", "Medium", "Hard"][j.level] || "")))));
  function models() {
    const can = view.models.filter((m) => !m.no), rank = (m) => (m.no ? -2 : m.test?.score ?? -1), sorted = [...view.models].sort((a, b) => rank(b) - rank(a)), fresh = can.filter((m) => !m.test), best = can.filter((m) => m.test).sort((a, b) => b.test.score - a.test.score || a.test.each - b.test.each)[0], picked = can.find((m) => m.key === chosen);
    const test = async (all) => { if (await post(`${kind}-test`, { keys: all.map((m) => m.key) })) { sheet?.close(); look(); } };
    sheet = showSheet("Which model does the work", [
      h("div", { class: "claw-models", role: "group", "aria-label": "Model" }, sorted.map((m) => h("button", { disabled: Boolean(m.no), "aria-pressed": String(m.key === chosen), onclick: () => { chosen = m.key; keep("model", chosen); sheet.close(); draw(); } }, h("span", { class: "grow" }, h("b", {}, m.name), h("span", { class: "faint small block" }, words(m))),
        m === best && m.test.score >= GOOD && h("span", { class: "pill good" }, "Best at this"), m.test && h("span", { class: "claw-score", vars: { "--part": m.test.score / 100, "--tone": m.test.score >= GOOD ? "var(--good)" : "var(--warn)" } }, h("b", { class: "num" }, m.test.score), h("i"))))),
      !view.models.length && h("p", { class: "muted" }, "Add a model under Models first."),
      picked?.test && result(picked),
      h("p", { class: "faint small" }, about.test),
      can.length > 0 && h("div", { class: "row wrap" }, fresh.length > 0 && fresh.length < can.length && h("button", { onclick: () => test(fresh) }, icon("flask"), "Test the new ones"), h("button", { onclick: () => test(can) }, icon("flask"), can.length > 1 ? "Test all" : "Test it")),
      code && view.installed && h("div", { class: "line" }, h("span", { class: "grow small muted" }, `The coding engine is opencode ${view.installed}. It takes 0.3 GB.`), h("button", { class: "small", onclick: async () => { if (await post("coder-remove", {})) { sheet.close(); toast("Removed. Your chats stay."); look(); } } }, "Remove it")),
      !code && view.old && h("div", { class: "line" }, h("span", { class: "grow small muted" }, "OpenClaw is not needed any more: this does its work inside Curlicue. Its program still takes about 0.7 GB."), h("button", { class: "small", onclick: async () => { if (await post("computer-old")) { sheet.close(); toast("Removed. Its files and what it knew stay."); look(); } } }, "Remove it"))], true);
  }

  my.refresh = (message) => {
    if (!room.isConnected && view) { my.refresh = null; if (call) endCall(); return; }
    if (message.installing && view?.installing && loading?.isConnected && message.installing.doing === view.installing.doing) { loading.style.setProperty("--part", message.installing.part); return; }
    if (message.testing && line?.isConnected) { line.textContent = `${message.testing.name}: ${message.testing.doing}`; bar.style.setProperty("--part", message.testing.part); return; }
    if (message.part) return;                                    // single words: the answer is drawn when a step is over
    if (call) { clearTimeout(soon.timer); soon.timer = setTimeout(look, 60); return; }      // also while another window lies over this one
    soon();
  };
  // What it showed last time stands there in the first picture. MEASURED: before, the box to type in jumped 323 dots at every visit
  if (my.view && (my.view.chat?.id || "") === my.current) queueMicrotask(() => { if (!view && room.isConnected) { view = my.view; draw(); } });
  look();
  return Object.assign(room, { side });
}
