// Activity, files, gallery and timeline.
import { clock, diffView, h, icon, plural, size } from "./util.js";
import { get, load, on, post, state } from "./state.js";
import { BUSY, GROUPS, describe } from "./words.js";
import { detail } from "./step.js";
import { map } from "./map.js";
import { showSheet } from "./sheets.js";

let filter = "all";
export function activity(view) {
  const list = h("div", { class: "activity" }), more = h("button", { class: "quiet", onclick: () => { limit += 300; draw(true); } }, "Show older"), rows = new Map();
  let limit = 300;
  const bar = h("div", { class: "filters", role: "group", "aria-label": "Filter" }, Object.entries(GROUPS).map(([key, name]) => h("button", { "aria-pressed": String(key === filter), "data-key": key, onclick: () => { filter = key; for (const b of bar.children) b.setAttribute("aria-pressed", b.dataset.key === key); draw(true); view.scrollTop = 0; } }, name)));
  view.replaceChildren(bar, list, more);

  function row(event) {
    const [, sign, tone, text] = describe(event), box = h("div", { class: `act ${tone}` });
    box.append(h("button", { "aria-expanded": "false", onclick: async (e) => {
      if (box.childElementCount > 1) { box.lastChild.remove(); return e.currentTarget.setAttribute("aria-expanded", "false"); }
      e.currentTarget.setAttribute("aria-expanded", "true");
      if (event.light) { try { event.data = (await get("event", { id: event.id })).data; event.light = false; } catch (error) { event.data.text = error.message; } }
      box.append(detail(event));
    } }, h("time", {}, clock(event.time)), icon(sign), h("span", { class: "clip" }, text)));
    return box;
  }
  function draw(all) {
    const found = state.events.filter((e) => filter === "all" || describe(e)[0] === filter), shown = found.slice(-limit).reverse();   // newest first
    if (all) rows.clear();
    const keep = shown.map((e) => { if (!rows.has(e.id)) rows.set(e.id, row(e)); return rows.get(e.id); });
    if (all || !list.childElementCount || !shown.length) list.replaceChildren(...(keep.length ? keep : [h("p", { class: "empty" }, "Nothing here yet.")]));
    else { list.querySelector(".empty")?.remove(); for (let i = keep.length - 1; i >= 0; i--) if (!keep[i].isConnected) list.prepend(keep[i]); while (list.childElementCount > limit) list.lastChild.remove(); }
    more.hidden = found.length <= limit;
  }
  draw(true);
  return () => draw(false);
}

export function files(view) {
  const nav = h("nav", { "aria-label": "Files" }), content = h("div", { class: "file-view" }, h("p", { class: "empty" }, "Choose a file."));
  let chosen = null, changes = false, seen = 0;
  view.replaceChildren(h("div", { class: "files" }, nav, content));
  async function open(path) {
    chosen = path;
    for (const b of nav.querySelectorAll("button")) b.setAttribute("aria-current", b.dataset.path === path);
    try {
      const file = await get("file", { path });
      if (file.picture) return content.replaceChildren(h("h3", {}, path), h("img", { class: "big-picture", src: `/api/picture?path=${encodeURIComponent(file.picture)}`, alt: path }));
      const history = state.events.filter((e) => e.kind === "file" && e.data.path === path);
      content.replaceChildren(h("div", { class: "row" }, h("h3", { class: "grow clip" }, path), h("div", { class: "segments" }, h("button", { "aria-pressed": String(!changes), onclick: () => { changes = false; open(path); } }, "File"), h("button", { "aria-pressed": String(changes), onclick: () => { changes = true; open(path); } }, "Changes"))));
      if (!changes) return content.append(h("pre", { class: "numbered" }, file.text.replace(/\n$/, "").split("\n").map((line) => h("span", {}, line || " "))));
      if (!history.length) content.append(h("p", { class: "muted" }, "This job has not changed this file with a command."));
      for (const e of history.slice(-20).reverse()) {
        if (e.light) { e.data = (await get("event", { id: e.id })).data; e.light = false; }
        content.append(h("div", { class: "faint small" }, `${clock(e.time)}, ${e.data.action}`), diffView(e.data.diff || ""));
      }
    } catch (error) { content.replaceChildren(h("p", { class: "empty" }, error.message)); }
  }
  async function draw() {
    const count = state.events.filter((e) => ["file", "undo", "step_passed", "picture"].includes(e.kind)).length;
    if (count === seen && nav.childElementCount) return;
    seen = count;
    try {
      const { files: found, folder } = await get("files");
      nav.replaceChildren(...found.map((f) => h("button", { "data-path": f.path, "aria-current": String(f.path === chosen), onclick: () => open(f.path) }, h("span", { class: "clip", title: f.path }, f.path), h("span", { class: "faint small num" }, size(f.size)))), found.length ? h("p", { class: "faint small break" }, folder) : h("p", { class: "empty" }, "No files yet."));
    } catch { /* the folder may be gone */ }
  }
  draw();
  return draw;
}

export function gallery(view) {
  let seen = -1;
  const open = (e) => showSheet(e.data.kind === "screenshot" ? `Screenshot of ${e.data.of}` : "Picture", [h("img", { class: "big-picture", src: `/api/picture?path=${encodeURIComponent(e.data.path)}`, alt: "" }),
    e.data.prompt && h("div", {}, h("h3", {}, "Prompt"), h("p", {}, e.data.prompt)), e.data.verdict && h("div", {}, h("h3", {}, `Verdict: ${e.data.verdict.score} out of 10`), h("p", {}, e.data.verdict.seen), h("ul", {}, e.data.verdict.problems.map((p) => h("li", {}, p))))], true);
  function draw() {
    const pictures = state.events.filter((e) => e.kind === "picture").slice(-60).reverse();
    if (pictures.length === seen) return;
    seen = pictures.length;
    view.replaceChildren(pictures.length ? h("div", { class: "gallery" }, pictures.map((e) => {
      const look = state.events.find((x) => x.kind === "looked" && x.data.pictures?.includes(e.data.path)), step = state.steps.find((s) => s.id === e.step);
      return h("button", { class: "shot", onclick: () => open(e) }, h("img", { loading: "lazy", src: `/api/picture?path=${encodeURIComponent(e.data.path)}`, alt: e.data.prompt || `Screenshot of ${e.data.of}` }),
        h("div", {}, h("div", { class: "row" }, h("span", { class: "grow clip" }, step?.title || "Final check"), h("span", { class: "faint small num" }, clock(e.time))),
          e.data.verdict ? h("div", { class: "muted small" }, `${e.data.verdict.score} out of 10. ${e.data.verdict.seen}`) : look ? h("div", { class: "muted small" }, look.data.seen) : h("div", { class: "faint small" }, e.data.prompt || "Screenshot")));
    })) : h("p", { class: "empty" }, "Pictures and screenshots will show up here."));
  }
  draw();
  return draw;
}

async function undo(id, label) {
  try {
    const { changes } = await get("undo-preview", { id });
    if (!changes.length) return showSheet("Nothing to undo", [h("p", {}, "The files are already like this.")]);
    const sheet = showSheet(`Go back to “${label}”?`, [h("p", {}, `${plural(changes.length, "file")} in your project will change. The files are saved as they are now first, so you can undo this too.`),
      h("div", { class: "checks" }, changes.slice(0, 200).map((c) => h("div", {}, icon("file"), h("span", {}, h("span", { class: "mono" }, c.path), h("span", { class: "muted" }, ` ${c.action}`))))),
      h("div", { class: "row" }, h("button", { class: "main", onclick: async () => { if (await post("undo", { id })) { sheet.close(); load(); } } }, "Go back"), h("button", { onclick: () => sheet.close() }, "Cancel"))]);
  } catch (error) { showSheet("That did not work", [h("p", {}, error.message)]); }
}

const MOMENTS = ["user", "plan_ready", "approved", "step_passed", "step_failed", "step_skipped", "attempt_failed", "replanned", "snapshot", "undo", "halt", "report"];
export function timeline(view) {
  const list = h("div", { class: "timeline" }), past = h("div", { class: "past", hidden: true }), label = h("span", { class: "grow clip" }), slider = h("input", { type: "range", min: 0, max: 1000, value: 1000, "aria-label": "Scroll back through the job" });
  const back = h("button", { class: "quiet", hidden: true, onclick: () => { slider.value = 1000; move(); } }, "Back to now");
  const pane = h("div", { class: "view" }, past, list);
  view.replaceChildren(h("div", { class: "files", vars: { "grid-template-columns": "1fr", "grid-template-rows": "minmax(0, 1fr) auto" } }, pane, h("div", { class: "scrub" }, h("div", { class: "row" }, label, back), h("div", { class: "rail" }, slider))));
  let drawMap = null;
  function move() {
    const events = state.events, at = Math.round((slider.value / 1000) * (events.length - 1)), event = events[at], now = Number(slider.value) >= 1000;
    state.scrub = now || !event ? null : event.time;
    past.hidden = now;
    list.hidden = !now;
    back.hidden = now;
    label.textContent = now ? "Drag to look back through the job" : `${clock(event.time)}  ${describe(event)[3]}`;
    if (now) { drawMap = null; past.replaceChildren(); } else { past.style.height = "100%"; if (!drawMap) drawMap = map(past); else drawMap(); }
  }
  slider.addEventListener("input", move);
  function draw() {
    if (!view.contains(slider)) { state.scrub = null; return; }
    if (Number(slider.value) < 1000) return;
    const idle = !BUSY.includes(state.job.state);
    list.replaceChildren(...state.events.filter((e) => MOMENTS.includes(e.kind)).slice(-250).reverse().map((e) => {
      const [, , tone, text] = describe(e), save = e.kind === "snapshot";
      return h("div", { class: `moment ${save ? "save" : tone}` }, h("time", { class: "faint small num" }, clock(e.time)), h("span", { class: "dot" }), h("span", { class: "break" }, text), save && h("button", { disabled: !idle, title: idle ? "" : "Pause the job first", onclick: () => undo(e.data.id, e.data.label) }, icon("back"), "Go back"));
    }));
    if (!list.childElementCount) list.append(h("p", { class: "empty" }, "Nothing has happened yet."));
  }
  move(); draw();
  return draw;
}
on("show-tab reload", () => { state.scrub = null; });
