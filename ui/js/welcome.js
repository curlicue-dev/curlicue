// The quick start (a first model that fits, and its download) and the short tour, which can be taken while it loads.
import { h, icon, onFrame, size, toast } from "./util.js";
import { get, on, post, state, tell, simple } from "./state.js";
import { squirrel } from "./squirrel.js";
import { finderPanel } from "./finder.js";

const KINDS = { all: "For everything", code: "For code", small: "Quick answers", big: "Bigger than the card" };
const OPEN = ["apache-2.0", "mit"];                               // every other licence is named
let load = { state: "idle" }, restart = false, watching = null;
const redraw = onFrame(() => watching?.());
const wantedFirst = (list) => [...list.filter((m) => !m.have), ...list.filter((m) => m.have)];      // what is here already needs no place at the top
on("engines", (message) => { if (!message.doing) tell("engine-here", message); });
on("shop", (message) => {
  if (message.load) load = message.load;
  if (message.changed || message.load?.state === "done") return check();
  redraw();
});
async function check() {
  try { const shop = await get("shop"); load = shop.load; restart = shop.restart; } catch { /* the next message brings it */ }
  redraw();
}

/** How far the download is, in one line with a bar. */
function progress() {
  if (load.state === "idle") return null;
  if (load.problem) return h("div", { class: "line warn small" }, icon("alert"), h("span", { class: "grow" }, load.problem));
  const part = load.state === "done" || load.state === "checking" ? 1 : load.total ? load.done / load.total : 0, left = load.speed ? (load.total - load.done) / load.speed : 0;
  const words = load.state === "done" ? "Your model is here." : load.state === "checking" ? "Checking and linking it…" : load.total ? [`${size(load.done)} of ${size(load.total)}`, left && (left > 90 ? `about ${Math.round(left / 60)} min left` : `about ${Math.max(1, Math.round(left))} s left`)].filter(Boolean).join(" · ") : "Starting the download…";
  return h("div", { class: "first-load" }, h("div", { class: "row small" }, load.state === "done" && icon("check"), h("span", { class: "grow num" }, words), load.state === "running" && h("button", { class: "small quiet", onclick: () => post("shop-cancel") }, "Stop")),
    h("div", { class: "bar", role: "progressbar", "aria-label": "Download", "aria-valuenow": Math.round(part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": part } }, h("i")));
}

/** A first model for this computer, or for another graphics card. after() runs when a download has begun. */
/** What was offered last time. It stands there at once, and the newest takes its place. */
const had = {};
on("warm", async () => { for (const what of ["starters", "painters"]) if (!had[what]) try { had[what] = await get(what, what === "starters" ? { gb: 0 } : {}); } catch { /* it is asked again when it is opened */ } });

export function quickStart(after = () => {}, later = false) {
  const box = h("div", { class: "first" });
  let gb = 0, seen = had.starters || null, problem = "", all = false;
  const fetchIt = (m) => async () => { if (await post("shop-download", { repo: m.repo, files: m.files })) { if (load.state !== "running") load = { state: "running", total: 0, done: 0 }; draw(); after(); } };
  const fits = (m) => m.have ? "You have it" : { good: "fits", tight: "only just fits", big: "too big for this computer's graphics" }[m.fits_here];
  async function look() {
    try { seen = await get("starters", { gb }); if (!gb) had.starters = seen; problem = ""; } catch (error) { problem = error.message; }
    draw();
  }
  function draw() {
    if (!seen) return box.replaceChildren(problem ? h("p", { class: "muted" }, problem) : h("span", { class: "checking muted", role: "status" }, h("i"), "Looking at your computer"));
    const busy = !later && ["running", "checking"].includes(load.state), room = Math.max(0, seen.room / 1024);
    box.replaceChildren(...[
      simple() ? h("p", { class: "muted small" }, "These suit this computer. The first one is a good start.") : h("p", { class: "muted small" }, gb ? `What suits a card with ${gb} GB of its own memory.` : [h("b", {}, seen.chip || "This computer"), seen.own ? `: its own memory gives a model about ${room.toFixed(0)} GB of room.` : `: it shares the computer's memory, and a model can use about ${room.toFixed(0)} GB of it.`]),
      !simple() && h("div", { class: "row wrap", role: "group", "aria-label": "Graphics memory" }, h("button", { class: "chip", "aria-pressed": String(!gb), onclick: () => { gb = 0; look(); } }, "This computer"), seen.cards.map((n) => h("button", { class: "chip", "aria-pressed": String(gb === n), onclick: () => { gb = n; look(); } }, `${n} GB`))),
      !seen.program && h("p", { class: "muted small" }, "The program that runs models comes along with the first one, about 30 MB."),
      h("div", { class: "firsts" }, wantedFirst(seen.picks.filter((m) => m.kind !== "big" || !simple())).map((m, i) => h("article", { class: `first-card ${i || m.have ? "" : "best"}` },
        h("div", { class: "row" }, h("span", { class: "small muted grow" }, KINDS[m.kind]), m.have ? h("span", { class: "pill" }, "You have it") : !i && h("span", { class: "pill good" }, "Start with this")),
        h("h3", {}, m.name), h("p", { class: "small" }, `${m.about}.`),
        h("div", { class: "small faint num" }, [size(m.bytes), m.sees && "sees pictures", m.quicker && "extra quick", `by ${m.maker}`, !simple() && !OPEN.includes(m.licence) && "its own licence"].filter(Boolean).join(" · ")),
        m.shared ? h("p", { class: "small muted" }, "A part of it runs in the computer's memory, so it is slower.") : m.fits_here !== "good" && h("div", { class: "line warn small" }, icon("alert"), m.fits_here === "big" ? "Too big to be quick on this computer." : "Only just fits on this computer."),
        h("div", { class: "row card-foot" }, h("button", { class: i ? "" : "main", disabled: busy || m.have, onclick: fetchIt(m) }, icon("save"), "Download"),
          h("a", { class: "small", href: `https://huggingface.co/${m.repo}`, target: "_blank", rel: "noreferrer" }, "Read about it")))),
      ),
      !simple() && seen.rest?.length > 0 && h("details", { class: "tested", open: all, ontoggle: (e) => { all = e.currentTarget.open; } }, h("summary", { class: "small" }, `All models we tested: ${seen.rest.length} more`),
        wantedFirst(seen.rest).map((m) => h("div", { class: "size-row" }, h("div", { class: "grow" }, h("b", {}, m.name), h("div", { class: "small muted" }, `${m.about}.`), h("div", { class: "small faint num" }, [KINDS[m.kind], size(m.bytes), fits(m), `by ${m.maker}`, !OPEN.includes(m.licence) && "its own licence"].filter(Boolean).join(" · "))), h("button", { class: "small", disabled: busy || m.have, "aria-label": `Download ${m.name}`, onclick: fetchIt(m) }, icon("save"))))),
      h("p", { class: "faint small" }, `Downloads come from huggingface.co. ${size(seen.free)} of your disk is free. ${later ? "You can start several: they come one after another." : "You can add others later, or a file you already have, under Models."}`),
    ].filter(Boolean));
  }
  on("engine-here", (message) => { if (box.isConnected) { if (message.problem) toast(message.problem); look(); } });
  draw(); look();
  return Object.assign(box, { redraw: draw, look });
}

/** Models that draw. One press gets everything: the model, its parts, and the program that draws. */
export function pictureStart(after = () => {}) {
  const box = h("div", { class: "first" }), KIND = { draw: "Draws from words", change: "Draws, and changes photos" };
  let seen = had.painters || null, problem = "";
  async function look() {
    try { seen = had.painters = await get("painters"); problem = ""; } catch (error) { problem = error.message; }
    draw();
  }
  function draw() {
    if (!seen) return box.replaceChildren(problem ? h("p", { class: "muted" }, problem) : h("span", { class: "checking muted", role: "status" }, h("i"), "Looking at your computer"));
    box.replaceChildren(h("p", { class: "muted small" }, "The size that suits this computer is chosen already. When a download is done, the model is ready in the Image section."),
      h("div", { class: "firsts" }, seen.picks.map((m, i) => h("article", { class: `first-card ${i ? "" : "best"}` },
        h("div", { class: "row" }, h("span", { class: "small muted grow" }, KIND[m.kind]), m.have ? h("span", { class: "pill" }, "You have it") : !i && h("span", { class: "pill good" }, "Start with this")),
        h("h3", {}, m.name), h("p", { class: "small" }, `${m.about}.`),
        h("div", { class: "small faint num" }, [m.have ? size(m.whole) : `${size(m.bytes)} to download`, !m.have && m.bytes < m.whole * 0.98 && `${size(m.whole)} in all, some of it is here already`, `by ${m.maker}`].filter(Boolean).join(" · ")),
        !m.have && m.fits !== "good" && h("div", { class: "line warn small" }, icon("alert"), m.fits === "big" ? "Too big for this computer. It may be very slow, or not work." : "Only just fits on this computer."),
        h("div", { class: "row card-foot" }, m.have ? h("button", { onclick: () => tell("go", { to: "image", text: "" }) }, icon("image"), "Draw") : h("button", { class: i ? "" : "main", onclick: async () => { if (await post("shop-picture", { id: m.id })) { after(); look(); } } }, icon("save"), "Download"),
          h("a", { class: "small", href: `https://huggingface.co/${m.repo}`, target: "_blank", rel: "noreferrer" }, "Read about it"))))),
      h("p", { class: "faint small" }, `Models come from huggingface.co, and the program that draws, stable-diffusion.cpp, from github.com. ${size(seen.free)} of your disk is free.`));
  }
  draw(); look();
  return Object.assign(box, { look });
}

// ---------------------------------------------------------------- the tour
const PAGES = [
  ["chat", "Just ask", "Type in Chat and press Enter. Everything runs on this computer, so nobody else reads along, and it works without internet.",
    ["Hover over a message to copy, change or delete it, or to roll the chat back to that point.", "The paper clip adds pictures, PDFs, documents and code.", "Think lets a model take its time over hard questions."]],
  ["tools", "Give it tools", "Next to the message box, Tools has switches for more than text.",
    ["Recipes with a cooking view and timers.", "Quizzes, flash cards, charts and checklists.", "Small web pages and apps that open beside the chat."]],
  ["copy", "Help in every program", "Mark text anywhere, hold Ctrl and press C twice. It opens here, ready to be explained, corrected or made shorter.",
    ["Copy and go back takes you to where you were. Then press Ctrl+V.", "A single copy is never read. What you bring here becomes a chat like any other."], ["anywhere", "Ask from any program"]],
  ["eyeoff", "Private mode", "The switch in the corner of Chat and Image. Curlicue saves nothing in it, and leaving wipes it.",
    ["Everything else is kept on this computer until you delete it."]],
  ["hammer", "More rooms", "They are in the sidebar.",
    ["Image draws pictures. It needs a model of its own: get one under Models > For pictures.", "Agent plans, writes and tests a small program for you. It is there when you choose Advanced in the corner.", "Toys are for while you wait."]],
];

/** first: the very first start, so it begins with the choice of a model. */
export function welcome(first = Boolean(state.unlinked)) {
  let touring = false;
  const way = () => [...(state.settings.picked ? [] : ["view"]), ...(first && !touring ? ["model"] : []), ...(first && simple() && !touring ? [] : [...PAGES, "end"])];      // in Simple the setup is all there is, and the tour waits behind its button
  let pages = way();
  const holder = document.getElementById("sheet"), body = h("div", { class: "tour-page" }), foot = h("div", { class: "row tour-foot" }), strip = h("div");
  const hero = squirrel(72, "hero"), list = first && quickStart(() => { if (!simple()) { at = pages.indexOf("model") + 1; show(); } }), begin = async () => { if (restart) { await post("settings", { toured: true }); post("open-again"); } else { close(); tell("go", { to: "chat", text: "" }); } };
  const start = first && finderPanel({ others: () => list, pictures: () => pictureStart(() => { if (!simple()) { at = pages.indexOf("model") + 1; show(); } }), chat: begin, begun: () => { if (!simple()) { at = pages.indexOf("model") + 1; show(); } } });
  let at = 0, moved = false;
  const close = () => { watching = null; holder.onclick = null; holder.hidden = true; holder.replaceChildren(); if (!state.settings.toured) post("settings", { toured: true }); };
  const box = h("div", { class: "sheet wide tour", role: "dialog", "aria-modal": "true", "aria-label": "Welcome to Curlicue" }, body, strip, foot);
  const pick = (on) => async () => { if (!await post("settings", { simple: on, picked: true })) return; state.settings.simple = on; state.settings.picked = true; pages = way(); at = 0; moved = true; start?.redraw(); list?.look(); show(); };
  const under = () => {
    foot.hidden = pages[at] === "view"; strip.hidden = simple() && first && !touring;
    if (foot.hidden) return;
    if (pages.length === 1) return foot.replaceChildren(h("button", { class: "quiet", onclick: () => { touring = true; pages = way(); at = 0; show(); } }, "Show me around"), h("span", { class: "grow" }), h("button", { class: "quiet", onclick: close }, "Close"));
    const now = progress(), done = load.state === "done" || restart, last = at === pages.length - 1;
    strip.replaceChildren(...(now && (first || ["running", "checking"].includes(load.state)) ? [now] : []));
    foot.replaceChildren(...[h("button", { class: "quiet", onclick: close }, last ? "Close" : "Skip"), h("span", { class: "grow dots", "aria-label": `Page ${at + 1} of ${pages.length}`, role: "img" }, pages.map((_, i) => h("i", { class: i === at ? "on" : "" }))),
      at > 0 && h("button", { onclick: () => turn(-1) }, "Back"),
      last ? first && !done && load.state === "idle" ? h("button", { class: "main", onclick: () => { touring = false; pages = way(); at = 0; show(); } }, "Pick a model") : h("button", { class: "main", disabled: first && !done || ["running", "checking"].includes(load.state), onclick: begin }, "Start chatting") : h("button", { class: at || !first ? "main" : "", onclick: () => turn(1) }, at || !first ? "Next" : "Look around first")].filter(Boolean));
  };
  const turn = (by) => { at = Math.max(0, Math.min(pages.length - 1, at + by)); moved = true; show(); };
  function show(replay = true) {
    const page = pages[at];
    if (page === "view") body.replaceChildren(h("div", { class: "row tour-head" }, hero, h("div", {}, h("h2", {}, "Welcome to Curlicue"), h("p", { class: "muted" }, "Your own AI, on your own computer. It is free, and nobody else reads along."))),
      h("p", { class: "pick-one" }, "How do you want to use it? Pick one."),
      h("div", { class: "goals two" }, h("button", { class: "goal", onclick: pick(true) }, icon("chat"), h("b", {}, "Simple"), h("span", {}, "Curlicue sets itself up and shows only what you need."), h("span", { class: "pill good" }, "Best for most people")),
        h("button", { class: "goal", onclick: pick(false) }, icon("gear"), h("b", {}, "Advanced"), h("span", {}, "Every setting and number, tests, the Agent, and your own model files."), h("span", { class: "pill" }, "For people who know local AI"))),
      h("p", { class: "muted small" }, "You can change this at any time, at the bottom of the side bar."));
    else if (page === "model") body.replaceChildren(h("div", { class: "row tour-head" }, hero, h("div", {}, h("h2", {}, "Welcome to Curlicue"), h("p", { class: "muted" }, "Your own AI, on your own computer. It is free, and nobody else reads along."))), start);
    else if (page === "end") body.replaceChildren(h("div", { class: "tour-one" }, hero, h("h2", {}, "That is all"), h("p", { class: "muted" }, first && load.state === "running" ? "Your model is still on its way. You can close this and look around: the Models section shows how far it is." : first && load.state === "idle" && !restart ? "You still need a model before you can chat." : "You find this tour again in the settings."),
      h("p", { class: "muted small" }, "While you are away from the computer, Curlicue finds the fastest settings for your model by itself. The Models section shows what it found.")));
    else { const [sign, title, text, points, choice] = page; body.replaceChildren(h("div", { class: "tour-one" }, h("span", { class: "tour-sign" }, icon(sign)), h("h2", {}, title), h("p", { class: "muted" }, text), h("ul", {}, points.map((p) => h("li", {}, p))),
      choice && h("label", { class: "row tour-switch" }, h("input", { type: "checkbox", role: "switch", class: "switch", checked: state.settings[choice[0]], onchange: (e) => { state.settings[choice[0]] = e.target.checked; post("settings", { [choice[0]]: e.target.checked }); } }), choice[1]))); }
    if (replay && (page === "view" || page === "model" || page === "end")) { hero.rest(); hero.once(); }
    under();
    if (moved && replay) box.querySelector(".tour-foot .main")?.focus({ preventScroll: true });
  }
  watching = () => { if (!box.isConnected) { watching = null; return; } list?.redraw?.(); if (pages[at] === "end") show(false); else under(); };
  box.addEventListener("keydown", (event) => { if (event.key === "ArrowRight" && at < pages.length - 1) turn(1); if (event.key === "ArrowLeft" && at > 0) turn(-1); });
  holder.replaceChildren(box);
  holder.hidden = false;
  holder.onclick = null;                                         // a click beside it must not throw away the first start
  show();
  check();
}

/** Opens by itself once: for somebody without a model, or without a single chat. */
export async function greetNew() {
  if (state.settings.toured) return;
  if (state.unlinked) return welcome(true);
  try { const { talks } = await get("talk"); if (talks && !talks.length) welcome(false); } catch { /* another time */ }
}
