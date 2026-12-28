// What runs and what waits, in the sidebar of every section. When something is ready while you are somewhere else, it says so and takes you there.
import { h, icon, toast } from "./util.js";
import { get, on, state } from "./state.js";
import { swap } from "./motion.js";

const PLACE = { chat: "Chat", image: "Image", models: "Models", agent: "Agent", tasks: "Tasks", computer: "Computer", coder: "Code" };
const nodes = new Map(), list = h("div", { class: "running-list" }), title = h("div", { class: "slot-title" });
export const running = h("div", { class: "running", role: "group", "aria-label": "Running now", hidden: true }, title, list);
let count = -1, asked = 0, timer = 0, here = () => "", visit = () => {};

/** where(): the part of the app that is on the screen. open(row): goes to a piece of work. */
export function follow(where, open) { [here, visit] = [where, open]; look(); }

function draw({ rows, more }) {
  const names = new Set(rows.map((r) => r.key));
  for (const key of nodes.keys()) if (!names.has(key)) nodes.delete(key);
  const next = rows.map((r) => {
    let row = nodes.get(r.key);
    if (!row) {
      const dot = h("i"), name = h("span", { class: "clip" }), about = h("span", { class: "faint clip" }), bar = h("span", { class: "bar" }, h("i"));
      row = { node: h("button", { class: "slot-row running-row", "data-id": r.key, onclick: () => visit(row.now) }, dot, h("span", { class: "grow" }, name, about, bar)), dot, name, about, bar };
      nodes.set(r.key, row);
    }
    row.now = r;
    row.dot.className = `live-dot ${r.state === "running" ? "live" : ""}`;
    row.name.textContent = r.title;
    row.about.textContent = [PLACE[r.to], r.status].filter(Boolean).join(" · ");
    row.node.title = `${r.title}\n${row.about.textContent}`;
    row.bar.hidden = r.part === null;
    row.bar.style.setProperty("--part", r.part ?? 0);
    return row.node;
  });
  if (more) next.push(h("p", { class: "faint small", "data-id": "more" }, `and ${more} more`));
  const live = rows.filter((r) => r.state === "running").length, waiting = rows.length - live + more;
  title.textContent = [live && "Running", waiting && `${waiting} waiting`].filter(Boolean).join(" · ");
  running.hidden = !rows.length;
  running.dataset.count = rows.length + more;
  swap(list, next);
}

function told({ over, count: now }) {
  if (count >= 0) {
    for (const o of over.filter((x) => x.n > count && x.to !== here())) {
      if (Boolean(o.private) !== state.private && o.private) continue;       // nothing about a private chat outside of it
      toast(`${o.title}: ${{ ready: "ready", failed: "did not work", asks: "needs you" }[o.how]}`, () => visit(o), "Show");
    }
  }
  count = now;
}

async function look() {
  clearTimeout(timer);
  timer = 0;
  asked = Date.now();
  try { const found = await get("running"); draw(found); told(found); } catch { /* the next one will do */ }
}
/** Soon, but not for every word that a model writes. */
const soon = () => { timer ||= setTimeout(look, Math.max(120, 900 - (Date.now() - asked))); };
for (const kind of ["talk", "private"]) on(kind, (message) => { if (!message.text) soon(); });
on("easel shop tasks computer coder job steps online reload", soon);
