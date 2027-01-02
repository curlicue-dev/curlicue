// What runs and what waits, in the sidebar of every section. When something is ready while you are somewhere else, it says so and takes you there.
import { h, icon, toast } from "./util.js";
import { get, on, post, state, tell } from "./state.js";
import { swap } from "./motion.js";

const PLACE = { chat: "Chat", image: "Image", other: "Other", models: "Models", agent: "Agent", tasks: "Tasks", computer: "Computer", coder: "Code" };
const nodes = new Map(), list = h("div", { class: "running-list" }), title = h("div", { class: "slot-title" });
export const running = h("div", { class: "running", role: "group", "aria-label": "Running now", hidden: true }, title, list);
let rows = [], count = -1, asked = 0, timer = 0, here = () => "", visit = () => {};

/** where(): the part of the app that is on the screen. open(row): goes to a piece of work. */
export function follow(where, open) { [here, visit] = [where, open]; look(); }

/** Is there work that a new job has to wait for? Downloads go on beside it. */
export const occupied = () => rows.some((r) => r.state === "running" ? !/^(download|engine) ?/.test(r.key) : r.to === "agent");
async function takeOut(row) {
  const done = await post("unqueue", { key: row.key });
  look();
  if (done) toast(`Taken out: ${row.title}`, done.back && (async () => { await post("requeue", { key: row.key }); look(); }));
}
const cross = (row) => h("button", { class: "icon quiet unqueue", title: "Take it out of the line", "aria-label": `Take out: ${row().title}`, onclick: () => takeOut(row()) }, icon("cross"));
/** What waits in one section, to take out again. It keeps itself up to date while it is on the screen. */
const lines = new Set();
export function line(to) {
  const node = h("section", { class: "in-line", "aria-label": "Waiting", hidden: true });
  node.draw = () => {
    const mine = state.private ? [] : rows.filter((r) => r.state === "queued" && r.to === to), key = JSON.stringify(mine.map((r) => r.key));
    if (key === node.dataset.key) return;
    node.dataset.key = key;
    node.hidden = !mine.length;
    node.replaceChildren(h("h2", { class: "slot-title" }, mine.length > 1 ? `${mine.length} waiting` : "Waiting"), ...mine.map((r) => h("div", { class: "row" }, h("span", { class: "grow clip", title: r.title }, r.title), cross(() => r))));
  };
  node.draw();
  lines.add(new WeakRef(node));
  return node;
}

function draw(found) {
  const { more } = found;
  rows = found.rows;
  for (const ref of lines) { const node = ref.deref(); if (node) node.draw(); else lines.delete(ref); }
  const names = new Set(rows.map((r) => r.key));
  for (const key of nodes.keys()) if (!names.has(key)) nodes.delete(key);
  const next = rows.map((r) => {
    let row = nodes.get(r.key);
    if (!row) {
      const dot = h("i"), name = h("span", { class: "clip" }), about = h("span", { class: "faint clip" }), bar = h("span", { class: "bar" }, h("i"));
      row = { now: r, dot, name, about, bar, open: h("button", { class: "slot-row running-row", onclick: () => visit(row.now) }, dot, h("span", { class: "grow" }, name, about, bar)) };
      row.node = h("div", { class: "running-one", "data-id": r.key }, row.open, r.state === "queued" && cross(() => row.now));
      nodes.set(r.key, row);
    }
    row.now = r;
    row.dot.className = `live-dot ${r.state === "running" ? "live" : ""}`;
    row.name.textContent = r.title;
    row.about.textContent = [PLACE[r.to], r.status].filter(Boolean).join(" · ");
    row.open.title = `${r.title}\n${row.about.textContent}`;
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
  tell("running");
}

let notes = [];                          // FOUND: "needs you" lay over the buttons of the very job that was open by then
addEventListener("click", () => setTimeout(() => { const now = here(); notes.filter((n) => n.to === now).forEach((n) => n.away()); notes = notes.filter((n) => n.to !== now); }, 60));

function told({ over, count: now }) {
  if (count >= 0) {
    for (const o of over.filter((x) => x.n > count && x.to !== here())) {
      if (Boolean(o.private) !== state.private && o.private) continue;       // nothing about a private chat outside of it
      const away = toast(`${o.title}: ${{ ready: "ready", failed: "did not work", asks: "needs you" }[o.how]}`, () => visit(o), "Show");
      notes.push({ to: o.to, away });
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
on("easel other shop tasks computer coder job steps online reload jobs-waiting", soon);
