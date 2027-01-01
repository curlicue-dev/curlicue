// What a new version brought: told once after an update, and under Settings at any time.
import { h, toast } from "./util.js";
import { get, post, state } from "./state.js";
import { showSheet } from "./sheets.js";

/** since: the version before the update. What came after it stands first. All others follow, down to the very first one. */
export async function newsSheet(since) {
  let news;
  try { news = await get("news"); } catch (error) { return toast(error.message); }
  const list = (name, lines) => lines.length > 0 && [h("h4", {}, name), h("ul", {}, lines.map((line) => { const [, where, what] = line.match(/^([A-Z][\w ,>-]{1,28}): (.+)$/) || [null, "", line]; return h("li", {}, where && h("b", {}, `${where}: `), what); }))];
  const one = (n) => h("details", { class: "news", open: true }, h("summary", {}, h("h3", {}, `Version ${n.version}`), n.version === news.version && h("span", { class: "pill good" }, "You have this")), n.words.map((line) => h("p", { class: "muted" }, line)), list("New", n.new), list("Fixed", n.fixed));
  const all = news.news, fresh = Math.max(1, typeof since === "string" ? all.findIndex((n) => n.version === since) : 1);
  showSheet("What is new", all.length ? [all.slice(0, fresh).map(one), all.length > fresh && h("h3", { class: "news-before" }, "Earlier versions"), all.slice(fresh).map(one)] : [h("p", { class: "muted" }, "Nothing is written down here.")]);
}

/** After an update a small message, once. Somebody new gets the tour instead. */
export async function tellNews() {
  const { version, seen } = await get("news").catch(() => ({}));
  if (!version || seen === version) return;
  if (state.settings.toured) toast(`Curlicue is now version ${version}.`, () => newsSheet(seen), "What is new");
  post("settings", { news: version });
}
