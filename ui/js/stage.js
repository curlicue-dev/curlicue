// The panel beside a chat where a page that the model wrote is shown and tried. The page lives in a locked frame (harness/extras.py): no internet, and no way to the app but a few messages.
import { h, icon, toast } from "./util.js";
import { post, state } from "./state.js";
import { copy } from "./markdown.js";

const FENCE = /^[ \t]*(```+|~~~+)[ \t]*(html|svg|xml)?[ \t]*\n([\s\S]*?)(?:^[ \t]*\1[ \t]*$|(?![\s\S]))/gim;
/** Is this code something that can be shown by itself? */
export const showable = (kind, code) => /^(html|svg|xml|)$/i.test(kind || "") && (/<!doctype html|<html[\s>]|<body[\s>]/i.test(code) || (/^html$/i.test(kind) && /<\w+[^>]*>/.test(code)) || /^\s*<svg[\s>]/i.test(code));
export const titleOf = (code) => (/<title>([^<]{1,80})/i.exec(code)?.[1] || /<h1[^>]*>([^<]{1,80})/i.exec(code)?.[1] || (/^\s*<svg/i.test(code) ? "Drawing" : "Page")).trim();
/** All finished pages in the answers of a chat, the oldest first. */
export function pagesOf(entries) {
  const found = [];
  for (const e of entries) if (e.who === "model" && e.text?.includes("<")) for (const m of e.text.replace(/\r/g, "").matchAll(FENCE)) if (m[0].trimEnd().endsWith(m[1]) && showable(m[2], m[3])) found.push(m[3].trimEnd());
  return found;
}

/** say(text): sends a message to the model. aim({html, tag, text}): the user pointed at a part of the page. */
export function stage({ say, aim, closed }) {
  let pages = [], at = -1, shown = "", id = "", code = false, pointing = false, wide = "full", turn = 0;
  const name = h("b", { class: "clip grow" }), place = h("div", { class: "theatre-place" }), notes = h("div", { class: "theatre-notes" }), which = h("span", { class: "small faint num" });
  const act = (sign, title, run) => h("button", { class: "icon quiet", title, "aria-label": title, onclick: run }, icon(sign));
  const older = act("prev", "The version before", () => go(at - 1)), newer = act("next", "The next version", () => go(at + 1));
  const point = act("aim", "Point at a part of the page to change it", () => aimAt(!pointing)), source = act("code", "Show the code", () => { code = !code; paint(); });
  const sizes = h("div", { class: "segments", role: "group", "aria-label": "Width" }, [["full", "Full"], ["tablet", "Tablet"], ["phone", "Phone"]].map(([key, title]) => h("button", { class: "small", "data-size": key, onclick: () => { wide = key; paint(); } }, title)));
  const node = h("aside", { class: "theatre", hidden: true, "aria-label": "Page" }, h("header", { class: "row" }, name, older, which, newer, act("cross", "Close", close)),
    h("div", { class: "row theatre-tools" }, sizes, h("span", { class: "grow" }), point, source, act("again", "Start it again", () => { shown = ""; paint(); }), act("full", "Fill the window", () => node.classList.toggle("whole")), act("save", "Save it", saving)), notes, place);
  let frame = null;
  const page = () => pages[at] || "";
  function aimAt(on) { pointing = on; point.setAttribute("aria-pressed", String(on)); frame?.contentWindow?.postMessage({ curlicue: { point: on } }, "*"); }
  function go(to) { at = Math.max(0, Math.min(pages.length - 1, to)); paint(); }
  function close() { turn++; node.hidden = true; node.classList.remove("whole"); shown = ""; place.replaceChildren(); frame = null; aimAt(false); closed(); }
  async function paint() {
    const now = page(), mine = ++turn;
    name.textContent = titleOf(now); older.disabled = at < 1; newer.disabled = at >= pages.length - 1;
    which.textContent = pages.length > 1 ? `${at + 1} of ${pages.length}` : ""; older.hidden = newer.hidden = pages.length < 2;
    source.setAttribute("aria-pressed", String(code)); place.dataset.size = wide;
    for (const b of sizes.children) b.setAttribute("aria-pressed", String(b.dataset.size === wide));
    if (code) { shown = ""; frame = null; notes.replaceChildren(); return place.replaceChildren(h("div", { class: "theatre-code" }, h("button", { class: "small", onclick: () => copy(now) }, icon("copy"), "Copy"), h("pre", {}, now))); }
    if (shown === now && frame) return;
    const made = await post("sheet-show", { html: now });
    if (!made || mine !== turn) return;
    shown = now; id = made.id; notes.replaceChildren(); pointing = false; point.setAttribute("aria-pressed", "false");
    frame = h("iframe", { src: `/api/sheet?id=${encodeURIComponent(id)}`, title: titleOf(now), sandbox: "allow-scripts allow-forms allow-pointer-lock", referrerpolicy: "no-referrer" });
    place.replaceChildren(frame);
  }
  const problems = [];
  addEventListener("message", (event) => {
    if (!node.isConnected || !frame || event.source !== frame.contentWindow || !event.data?.curlicue) return;
    const told = event.data.curlicue;
    if (typeof told.alert === "string") toast(told.alert);
    if (told.escape) { if (pointing) aimAt(false); else node.classList.remove("whole"); }
    if (typeof told.link === "string") toast("Links to other pages do not open here.");
    if (told.pointed) { aimAt(false); node.classList.remove("whole"); aim({ html: String(told.pointed.html).slice(0, 500), text: String(told.pointed.text).slice(0, 60), tag: String(told.pointed.tag).slice(0, 20) }); }
    if (typeof told.blocked === "string") note("web", h("div", { class: "line warn small" }, icon("alert"), h("span", { class: "grow break" }, `It wants something from the internet, which is off here: ${told.blocked.slice(0, 80)}`), h("button", { class: "small", onclick: () => say("The page asks for something from the internet, and that is blocked. Write it again with everything inside the one file.") }, "Ask it to change this")));
    if (typeof told.problem === "string") { problems.push(told.problem.slice(0, 400)); const all = [...new Set(problems.splice(0))]; note("bad", h("div", { class: "line warn small" }, icon("alert"), h("span", { class: "grow break" }, all[0]), h("button", { class: "small", onclick: () => say(`The page has this error:\n${all.join("\n")}\nFind the cause, and send the whole corrected file.`) }, "Ask it to fix this"))); }
  });
  function note(kind, line) { line.dataset.kind = kind; for (const old of [...notes.children]) if (old.dataset.kind === kind) return; notes.append(line); }
  function saving() {
    const sheet = document.getElementById("sheet"), end = () => { sheet.hidden = true; sheet.replaceChildren(); }, now = page(), title = titleOf(now), file = `${title.replace(/[^\w -]/g, "").trim() || "page"}.${/^\s*<svg/i.test(now) ? "svg" : "html"}`;
    sheet.replaceChildren(h("div", { class: "sheet", role: "dialog", "aria-label": "Save this page" }, h("h2", {}, "Save this page"),
      h("button", { class: "choice", onclick: () => { const link = h("a", { href: URL.createObjectURL(new Blob([now], { type: "text/html" })), download: file }); link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 5000); end(); } }, icon("save"), h("b", {}, "As a file"), h("span", { class: "small muted" }, "One file that opens in any browser. You can send it to somebody.")),
      !state.private && h("button", { class: "choice", onclick: async () => { const made = await post("sheet-keep", { html: now, title }); if (made) { end(); toast(`Saved in ${made.folder}`); } } }, icon("hammer"), h("b", {}, "As a project"), h("span", { class: "small muted" }, "A folder in your projects. The agent can go on with it, add more files and test it.")),
      h("div", { class: "row" }, h("span", { class: "grow" }), h("button", { onclick: end }, "Cancel"))));
    sheet.hidden = false;
  }
  return {
    node,
    get open() { return !node.hidden; },
    /** The pages of the chat that is open. A new one is shown at once when the panel is open, or when the user switched the tool on. */
    update(all, fresh) {
      const more = all.length > pages.length, last = at === pages.length - 1; pages = all;
      if (!all.length) { if (!node.hidden) close(); at = -1; return; }
      if (fresh && more) return this.show(all.at(-1));
      if (!node.hidden) { if (more && last) at = all.length - 1; at = Math.min(at, all.length - 1); if (page() !== shown && !code) paint(); }
    },
    show(which) { at = Math.max(0, pages.lastIndexOf(which)); if (!pages.length) { pages = [which]; at = 0; } if (page() !== which) { pages = [...pages, which]; at = pages.length - 1; } node.hidden = false; code = false; paint(); },
    close,
  };
}
