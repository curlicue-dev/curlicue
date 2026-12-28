// What a new version brought: told once after an update, and under Settings at any time.
import { h, toast } from "./util.js";
import { get, post, state } from "./state.js";
import { showSheet } from "./sheets.js";

const LATEST = 6;
/** since: the version before the update. Everything after it is open, also when several versions came at once. */
export async function newsSheet(since) {
  let news;
  try { news = await get("news"); } catch (error) { return toast(error.message); }
  const list = (name, lines) => lines.length > 0 && [h("h4", {}, name), h("ul", {}, lines.map((line) => { const [, where, what] = line.match(/^([A-Z][\w ,>-]{1,28}): (.+)$/) || [null, "", line]; return h("li", {}, where && h("b", {}, `${where}: `), what); }))];
  const one = (n, open) => h("details", { class: "news", open }, h("summary", {}, h("h3", {}, `Version ${n.version}`), n.version === news.version && h("span", { class: "pill good" }, "You have this")), n.words.map((line) => h("p", { class: "muted" }, line)), list("New", n.new), list("Fixed", n.fixed));
  const fresh = typeof since === "string" ? news.news.findIndex((n) => n.version === since) : 0;
  showSheet("What is new", news.news.length ? news.news.slice(0, Math.max(LATEST, fresh)).map((n, i) => one(n, i < Math.max(1, fresh))) : [h("p", { class: "muted" }, "Nothing is written down here.")]);
}

/** After an update a small message, once. Somebody new gets the tour instead. */
export async function tellNews() {
  const { version, seen } = await get("news").catch(() => ({}));
  if (!version || seen === version) return;
  if (state.settings.toured) toast(`Curlicue is now version ${version}.`, () => newsSheet(seen), "What is new");
  post("settings", { news: version });
}
