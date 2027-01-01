// Folders that Chat can be asked about: the list, and the reading of their PDFs, which happens here in the window.
import { h, icon, toast } from "./util.js";
import { get, on, post, state } from "./state.js";
import { pdf } from "./pdf.js";
import { showSheet } from "./sheets.js";

let rows = null, busy = false, watchers = new Set();
export const folderOf = (id) => rows?.find((r) => r.id === id);
const redraw = () => { watchers = new Set([...watchers].filter((draw) => draw() !== false)); };
on("folders", (message) => { rows = message.folders; redraw(); readPdfs(); });
export async function lookAtFolders() { try { rows = (await get("folders")).folders; redraw(); readPdfs(); } catch { /* the next message brings them */ } }
/** draw: called when something changed, until it answers false. */
export const watchFolders = (draw) => { watchers.add(draw); if (!rows) lookAtFolders(); };

/** One PDF after the other, as long as there are some. */
async function readPdfs() {
  if (busy || state.private || !rows?.some((r) => r.pdfs && r.there && r.part === null)) return;
  busy = true;
  try {
    for (;;) {
      const next = await post("folders", { do: "pdf" });
      if (!next?.file) break;
      let text = "", why = "";
      try {
        const bytes = Uint8Array.from(atob(next.data), (c) => c.charCodeAt(0));
        text = (await pdf(new File([bytes], next.file, { type: "application/pdf" }), 385000, 0, () => {})).file?.text || "";
      } catch (error) { why = / is a scan/.test(error.message) ? "a scan: it has pictures of pages and no text" : / password/.test(error.message) ? "it has a password" : "it could not be read"; }
      if (!await post("folders", { do: "told", id: next.id, file: next.file, text, why })) break;
    }
  } finally { busy = false; }
}

const many = (n, one, more) => `${n.toLocaleString("en")} ${n === 1 ? one : more}`;
export const folderWords = (r) => !r.there ? "Not where it was. What was read before can still be asked" : r.part !== null ? `Reading it, ${Math.round(r.part * 100)}%` : [many(r.files, "document", "documents"), r.pdfs && `${many(r.pdfs, "PDF", "PDFs")} still to read`, r.unread.length && `${r.unread.length} could not be read`, r.more && `${r.more.toLocaleString("en")} more than fit`].filter(Boolean).join(", ");

/** chosen(): the id of the folder that this chat asks. choose(id): another one, or none with "". */
export function folderSheet(chosen, choose) {
  const body = h("div", { class: "leaving" });
  const sheet = showSheet("Ask a folder", [body]);
  const pick = (id) => { choose(id); sheet.close(); };
  async function add() {
    const done = await post("folders", { do: "add" });
    if (done?.id) { rows = done.folders; pick(done.id); toast("Curlicue reads the folder now. You can ask already, and it gets to know more as it reads."); }
  }
  function draw() {
    if (!body.isConnected) return false;
    body.replaceChildren(...[h("p", {}, "Choose a folder, and ask about everything in it: contracts, notes, papers, manuals. Each answer shows which files it comes from."),
      ...(rows || []).map((r) => h("div", { class: "setting" }, h("div", { class: "grow" }, h("b", {}, r.name), h("div", { class: "small muted num" }, folderWords(r)), h("div", { class: "small faint break" }, r.path),
        r.unread.length > 0 && h("details", {}, h("summary", { class: "small" }, "What could not be read"), h("ul", { class: "small" }, r.unread.map(([name, why]) => h("li", { class: "break" }, `${name}: ${why}`))))),
        h("button", { class: "icon quiet", title: "Take it out of the list. Your documents stay", "aria-label": `Take ${r.name} out of the list`, onclick: async () => { if (await post("folders", { do: "drop", id: r.id }) && chosen() === r.id) choose(""); } }, icon("cross")),
        chosen() === r.id ? h("button", { onclick: () => pick("") }, "Stop asking it") : h("button", { class: "main", onclick: () => pick(r.id) }, "Ask it"))),
      h("div", { class: "row" }, h("button", { class: rows?.length ? "" : "main", onclick: add }, icon("plus"), "Choose a folder"), h("span", { class: "grow" })),
      h("p", { class: "small muted" }, "Everything is read on this PC and stays here: nothing goes online, and your documents are not synced. An answer belongs to its chat, like every other answer. Your documents are not changed. PDF, Word, Excel, PowerPoint, web pages, mails, text and code can be read, pictures and scans cannot. Curlicue looks for what fits your question, so it can miss something: open the file when it matters.")].filter(Boolean));
  }
  draw(); watchFolders(draw);
}

/** Under an answer: where it looked. */
export const folderSources = (f, text) => {
  if (!f) return null;
  const names = f.files.filter((n) => text.includes(n.split("/").at(-1))), files = names.length ? names : f.files.slice(0, 3);      // those that the answer names, or else where it looked first
  return h("div", { class: "faint small from-folder" }, files.length ? [names.length ? `From ${f.name}:` : `Looked in ${f.name}:`, ...files.map((name, i) => [h("button", { class: "quiet small", title: `Show ${name} in its folder`, onclick: () => post("folders", { do: "show", id: f.id, file: name }) }, name.split("/").at(-1))]).flat()] : `Nothing in ${f.name} fits the question`);
};
