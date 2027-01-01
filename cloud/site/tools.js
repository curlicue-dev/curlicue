// The tools of Chat on the phone: the same cards as on the PC, the pages that a model wrote, and the sheet with a switch for each.
import { h, icon, plural, toast } from "./js/util.js";
import { cite, copy, markdown } from "./js/markdown.js";
import { card, cookAt, placing, readReport, resultCard, runner, typeOut } from "./js/cards.js";
import { kitchen } from "./js/cook.js";
import { showable, titleOf } from "./js/stage.js";
import { on, state as shared } from "./js/state.js";

const SIGNS = { pages: "page", recipes: "pot", study: "brain", charts: "chart", sums: "sums", lists: "choose", maps: "place", code: "play" };
const read = (name) => { try { return localStorage.getItem(name); } catch { return null; } }, keep = (name, value) => { try { localStorage.setItem(name, value); } catch { /* then only until the page is closed */ } };

/** A sheet that comes up from below. fill() gives what is in it, and is asked again after every press. */
export function sheet(name, fill) {
  const body = h("div", { class: "sheet-in" }), node = h("dialog", { class: "sheet", "aria-label": name, onclick: (event) => { if (event.target === node) node.close(); }, onclose: () => node.remove() }, h("div", { class: "row" }, h("h2", { class: "grow" }, name), h("button", { class: "plain round", "aria-label": "Close", onclick: () => node.close() }, icon("cross"))), body);
  const draw = () => { const at = [...body.querySelectorAll("button")].indexOf(document.activeElement); body.replaceChildren(...[fill(draw)].flat(Infinity).filter(Boolean)); body.querySelectorAll("button")[at]?.focus({ preventScroll: true }); };
  draw(); document.body.append(node); node.showModal();
  return { draw, close: () => node.close() };
}
/** A row with a switch. */
export const flip = (sign, name, about, is, press) => h("button", { class: "flip", role: "switch", "aria-checked": String(is), onclick: press }, icon(sign), h("span", {}, h("b", {}, name), h("small", {}, about)), h("i", { class: "knob" }));

/** Once, when Search is switched on for the first time. */
function searchNote() {
  if (read("search-told")) return;
  keep("search-told", "1");
  const note = sheet("Just so you know", () => [h("p", {}, "Search is not private. Your PC sends a few search words to a search service on the internet. It sees them and your PC's internet address, and may keep them."),
    h("p", { class: "faint" }, "The rest of your chat is not sent there. For something private, leave Search off."), h("button", { class: "main", onclick: () => note.close() }, "Got it")]);
}

/** say(text): sends it, and says whether that worked. put(text): into the message box. chat(): what is open now. changed(): something was switched. */
export function toolbox({ say, put, chat, changed }) {
  let all = null, mine = [], searching = false;
  try { mine = JSON.parse(read("tools") || "[]").map(String); } catch { /* none */ }
  const using = () => (all || []).map((t) => t.key).filter((k) => mine.includes(k));
  const button = h("button", { class: "plain think", onclick: () => sheet("Tools", (again) => [
    flip("globe", "Search", "Your PC looks things up on the internet, and shows you where. Off again in the next chat", searching, () => { searching = !searching; changed(); again(); if (searching) searchNote(); }),
    all.map((t) => flip(SIGNS[t.key] || "spark", t.name, t.key === "pages" ? "Web pages, small games and tools that you can try right here" : t.about, mine.includes(t.key), () => { mine = mine.includes(t.key) ? mine.filter((k) => k !== t.key) : [...mine, t.key]; keep("tools", JSON.stringify(mine)); changed(); again(); })),
    h("p", { class: "faint" }, "The model only hears about what is on. Each one takes a little of its memory.")]) });

  const said = () => [...chat().entries.filter((e) => e.who === "you").map((e) => e.text), ...(chat().waiting || [])], results = () => said().map((text) => readReport(text)?.fixed).filter(Boolean);
  const before = (code) => { const list = chat().entries, at = list.findIndex((e) => e.text?.includes(code.trim())); return list.slice(0, at < 0 ? list.length : at).map((e) => e.text).join("\n"); };
  const room = document.getElementById("room"), stove = kitchen({ closed: () => {} }); room.append(stove.node);
  const tellAll = (text, slowly) => { if (slowly) typeOut(text); return say(text); };
  function block(kind, code, busy, now) {
    if (showable(kind, code) && (code.length > 400 || mine.includes("pages"))) { const lines = plural(code.split("\n").length, "line"); return h("button", { class: "sheet-card", disabled: busy, onclick: () => page(code, say) }, icon("page"), h("span", {}, h("b", { class: "clip" }, titleOf(code)), h("span", { class: "faint" }, busy ? `Writing it: ${lines}` : `${lines}. Tap to open`))); }
    return card(kind, code, busy && now, { say: tellAll, cook: (recipe, step) => (recipe ? stove.start(recipe, step) : stove.close()), chat: () => shared.chat, before: () => before(code), sent: (fixed) => results().includes(fixed) });
  }
  const below = (kind, code, busy) => (busy || !/^(python|py|python3)$/.test(kind) || !all?.some((t) => t.key === "code") ? null : runner(code, (text, now) => (now ? say(text) : put(text))));
  on("timer-open", ({ id, step, chat: where }) => { if (where !== shared.chat || !cookAt(id, step)) toast("That recipe is in another chat, or further up."); });

  return {
    button,
    /** What the PC can do. An older Curlicue says nothing about it: then there is no button. */
    known(list) { all = list || null; },
    buttons() { const n = using().length + (searching ? 1 : 0); button.hidden = !all; button.replaceChildren(icon("tools"), h("span", {}, n ? String(n) : "")); button.setAttribute("aria-label", n ? `Tools, ${n} on` : "Tools"); button.classList.toggle("on", n > 0); },
    /** What goes with a message. */
    order: () => (all ? { search: searching, tools: using() } : {}),
    fresh() { searching = false; },
    /** An answer. at: which message it is. now: it is being written. */
    prose(text, at, now, sources) { placing(`${shared.chat}-${at}`); return cite(h("div", { class: "prose" }, markdown(text, (kind, code, busy) => block(kind, code, busy, now), below)), sources); },
    result: resultCard,
    /** Changes when a card may look different, although its text is the same. */
    mark: () => `${results().length}${all?.length || 0}`,
    searched(s) {
      if (!s) return null;
      if (!s.words.length) return h("p", { class: "faint" }, `Did not search: ${s.problem}`);
      if (s.problem) return h("p", { class: "faint" }, `Searched for ${s.words.join(", ")}: ${s.problem}`);
      return h("details", { class: "faint" }, h("summary", {}, `Searched for ${s.words.join(", ")} · ${s.sources.length} found`), h("ol", {}, s.sources.map((x) => h("li", {}, /^https?:\/\//.test(x.address) ? h("a", { href: x.address, target: "_blank", rel: "noreferrer noopener" }, x.title) : x.title))));
    },
    leave() { stove.close(); },
  };
}

/** A page that a model wrote, over the whole screen. It is in a frame of its own (/page/), which has other rules: no internet, and no way to the chats or the key. */
function page(code, say) {
  let frame = null, showing = false; const title = titleOf(code), place = h("div", { class: "page-place" }), note = h("div", { class: "page-note", hidden: true }), before = document.activeElement;
  const act = (sign, name, run) => h("button", { class: "plain round", "aria-label": name, onclick: run }, icon(sign));
  function close() { removeEventListener("message", heard); node.remove(); before?.focus?.({ preventScroll: true }); }
  function start() { showing = false; note.hidden = true; frame = h("iframe", { src: "/page/", title, sandbox: "allow-scripts allow-forms allow-pointer-lock", referrerpolicy: "no-referrer" }); place.replaceChildren(frame); }
  function tell(words, name, ask) { if (!note.hidden) return; note.hidden = false; note.replaceChildren(h("span", { class: "grow" }, words), h("button", { onclick: () => { close(); say(ask); } }, name)); }
  function heard({ source, data }) {
    const told = frame && source === frame.contentWindow && data?.curlicue; if (!told) return;
    if (told.ready && !showing) { showing = true; frame.contentWindow.postMessage({ html: code }, "*"); }
    if (typeof told.alert === "string") toast(told.alert);
    if (told.escape) close();
    if (typeof told.link === "string") toast("Links to other pages do not open here.");
    if (typeof told.blocked === "string") tell("It wants something from the internet, which is off here.", "Ask it to change this", "The page asks for something from the internet, and that is blocked. Write it again with everything inside the one file.");
    if (typeof told.problem === "string") tell(told.problem.slice(0, 160), "Ask it to fix this", `The page has this error:\n${told.problem.slice(0, 400)}\nFind the cause, and send the whole corrected file.`);
  }
  async function save() {
    const svg = /^\s*<svg/i.test(code), file = new File([code], `${title.replace(/[^\w -]/g, "").trim() || "page"}.${svg ? "svg" : "html"}`, { type: svg ? "image/svg+xml" : "text/html" });
    if (navigator.canShare?.({ files: [file] })) try { return await navigator.share({ files: [file] }); } catch (error) { if (error.name === "AbortError") return; }
    await copy(code);
  }
  const node = h("div", { class: "viewer page-viewer", role: "dialog", "aria-modal": "true", "aria-label": title, onkeydown: (event) => { if (event.key === "Escape") close(); } }, h("div", { class: "row" }, act("cross", "Close", close), h("b", { class: "grow clip" }, title), act("again", "Start it again", start), act("save", "Save or share the file", save)), note, place);
  addEventListener("message", heard); document.body.append(node); start(); node.querySelector("button").focus();
}
