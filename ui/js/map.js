// The plan as a map, left to right or top to bottom. Steps light up as they run.
import { h, icon, svg } from "./util.js";
import { state } from "./state.js";
import { modelName, modelTag, PHASE, STEP } from "./words.js";
import { openStep } from "./step.js";

const WIDE = 206, HIGH = 92, ENDS = 142, DOWN = 26, EDGE = 26;
export const leaves = (steps) => { const parents = new Set(steps.map((s) => s.parent)); return steps.filter((s) => !parents.has(s.id)); };

// What a step really waits for, once groups are replaced by the steps inside them.
function links(steps) {
  const byId = new Map(steps.map((s) => [s.id, s])), inside = (id) => steps.filter((s) => s.parent === id);
  const lasts = (id) => { const parts = inside(id); if (!parts.length) return [id]; const used = new Set(parts.flatMap((p) => p.depends)); return parts.filter((p) => !used.has(p.id)).flatMap((p) => lasts(p.id)); };
  const result = new Map();
  for (const step of leaves(steps)) {
    let at = step, waits = [];
    while (at) { if (at.depends.length) { waits = at.depends; break; } at = byId.get(at.parent); }
    result.set(step.id, [...new Set(waits.filter((d) => byId.has(d)).flatMap(lasts))]);
  }
  return result;
}

function phases(step) {
  if (step.role !== "code") return null;
  const all = step.test === "none" ? ["code"] : ["tests", "audit", "code"], at = step.state === "passed" ? all.length : all.indexOf(["look", "review"].includes(step.phase) ? "code" : step.phase);
  return h("span", { class: "track", title: all.map((p) => PHASE[p]).join(", then ") }, all.map((p, i) => h("i", { class: i < at ? "did" : i === at && ["running", "testing"].includes(step.state) ? "now" : "" })));
}

// Step states as they were at a moment in the past, worked out from the events.
export function statesAt(time) {
  const then = {};
  for (const e of state.events) {
    if (e.time > time) break;
    if (e.kind === "step_started") then[e.step] = "running";
    else if (e.kind === "step_passed") then[e.step] = "passed";
    else if (e.kind === "step_failed") then[e.step] = "failed";
    else if (e.kind === "step_skipped") then[e.step] = "skipped";
    else if (e.kind === "attempt_failed") then[e.step] = "queued";
  }
  return then;
}

export function map(view) {
  const edges = svg("svg", { class: "edges" }), field = h("div", { class: "map" }, edges), nodes = new Map();
  let focused = null, by = 1, fits = 1, drawn = 1;                         // by: how much the user made it bigger. drawn: with what fits by itself (fits)
  const whole = h("button", { class: "small map-whole", hidden: true, title: "The size that it had by itself", onclick: () => closer(1 / by) }, "Normal size");
  view.replaceChildren(field, whole);
  view.addEventListener("wheel", (event) => {
    if (!field.isConnected || event.shiftKey) return;            // with Shift it scrolls, as everywhere else
    event.preventDefault();
    closer(Math.exp(-Math.max(-120, Math.min(120, event.deltaY * (event.deltaMode ? 30 : 1))) * 0.0018), event.clientX, event.clientY);
  }, { passive: false });
  let held = null;                                               // the wheel makes it bigger, so the map is moved by pulling it
  view.addEventListener("pointerdown", (event) => { if (field.isConnected && event.button === 0 && event.pointerType !== "touch" && event.target.closest(".map")) held = { x: event.clientX, y: event.clientY, left: view.scrollLeft, top: view.scrollTop, moved: false }; });
  view.addEventListener("pointermove", (event) => {
    if (!held) return;
    if (!(event.buttons & 1)) { held = null; view.classList.remove("pulled"); return; }
    const x = event.clientX - held.x, y = event.clientY - held.y;
    if (!held.moved && Math.hypot(x, y) < 5) return;
    held.moved = true; view.classList.add("pulled"); view.scrollLeft = held.left - x; view.scrollTop = held.top - y;
  });
  view.addEventListener("pointerup", () => { const pulled = held?.moved; held = null; view.classList.remove("pulled"); if (pulled) { const stop = (event) => { event.stopPropagation(); event.preventDefault(); }; view.addEventListener("click", stop, { capture: true, once: true }); setTimeout(() => view.removeEventListener("click", stop, { capture: true })); } });
  let size = "";                                                 // the map is laid out again when its place changes
  new ResizeObserver((_, watcher) => { if (!field.isConnected) return watcher.disconnect(); const now = `${view.clientWidth} ${view.clientHeight}`; if (now !== size) { size = now; render(); } }).observe(view);

  /** Bigger or smaller, and what lies under the mouse stays there. */
  function closer(times, mx, my) {
    const box = view.getBoundingClientRect(), before = field.getBoundingClientRect(), was = drawn;
    mx ??= box.left + box.width / 2; my ??= box.top + box.height / 2;
    by = Math.max(0.4, Math.min(3, by * times)); if (Math.abs(by - 1) < 0.02) by = 1;
    drawn = fits * by; field.style.zoom = drawn; whole.hidden = by === 1;
    const after = field.getBoundingClientRect(), grown = drawn / was;
    view.scrollLeft += after.left + (mx - before.left) * grown - mx; view.scrollTop += after.top + (my - before.top) * grown - my;
  }

  render();
  return render;

  function render() {
    const past = state.scrub ? statesAt(state.scrub) : null;
    const steps = leaves(state.steps).map((s) => (past ? { ...s, state: past[s.id] || "queued" } : s));
    const waits = links(state.steps), byId = new Map(steps.map((s) => [s.id, s])), level = new Map();
    const levelOf = (id, seen = new Set()) => {
      if (level.has(id)) return level.get(id);
      if (seen.has(id)) return 0;
      seen.add(id);
      const value = Math.max(-1, ...(waits.get(id) || []).map((d) => levelOf(d, seen))) + 1;
      level.set(id, value);
      return value;
    };
    steps.forEach((s) => levelOf(s.id));
    const columns = [];
    for (const step of steps) (columns[level.get(step.id)] ||= []).push(step);
    // Left to right if that fits, else from top to bottom: then a long plan scrolls the way everything else does
    const room = view.clientWidth - 6, gaps = columns.length + 1, solid = EDGE * 2 + ENDS * (steps.length ? 2 : 1) + WIDE * columns.length, down = steps.length > 0 && solid + 40 * gaps > room;
    const most = Math.max(1, ...columns.map((c) => c?.length || 0)), spots = new Map();
    let wide, height, zoom;
    if (down) {
      const NEXT = 34, BESIDE = 18;
      wide = Math.max(room, EDGE * 2 + most * (WIDE + BESIDE) - BESIDE);
      zoom = Math.max(0.7, Math.min(1, room / wide));
      wide = Math.max(wide, room / zoom);
      const whole = 56 * 2 + columns.length * HIGH + gaps * NEXT;
      height = Math.max(view.clientHeight / zoom - 4, whole + EDGE * 2);
      let y = Math.max(EDGE, (height - whole) / 2);
      spots.set("start", { x: (wide - ENDS) / 2, y, w: ENDS, h: 56 });
      y += 56 + NEXT;
      for (const column of columns) {
        const left = (wide - column.length * (WIDE + BESIDE) + BESIDE) / 2;
        column.forEach((step, i) => spots.set(step.id, { x: left + i * (WIDE + BESIDE), y, w: WIDE, h: HIGH }));
        y += HIGH + NEXT;
      }
      spots.set("end", { x: (wide - ENDS) / 2, y, w: ENDS, h: 56 });
    } else {
      const ACROSS = Math.max(40, Math.min(76, (room - solid) / gaps));
      zoom = 1;
      height = Math.max(view.clientHeight - 4, most * (HIGH + DOWN) + EDGE * 2);
      const middle = height / 2;
      let x = Math.max(EDGE, (room - solid - ACROSS * gaps) / 2 + EDGE);
      if (!steps.length) x = EDGE;
      spots.set("start", { x, y: middle - 28, w: ENDS, h: 56 });
      x += ENDS + ACROSS;
      for (const column of columns) {
        const top = middle - (column.length * (HIGH + DOWN) - DOWN) / 2;
        column.forEach((step, i) => spots.set(step.id, { x, y: top + i * (HIGH + DOWN), w: WIDE, h: HIGH }));
        x += WIDE + ACROSS;
      }
      if (steps.length) { spots.set("end", { x, y: middle - 28, w: ENDS, h: 56 }); x += ENDS; }
      wide = Math.max(room, x + EDGE);
    }
    field.style.width = `${wide}px`;
    field.style.height = `${height - 2}px`;
    fits = zoom; drawn = zoom * by; field.style.zoom = drawn;
    edges.setAttribute("width", wide);
    edges.setAttribute("height", height - 2);

    const curve = (from, to, kind) => {
      const a = spots.get(from), b = spots.get(to);
      if (down) {
        const x1 = a.x + a.w / 2, y1 = a.y + a.h, x2 = b.x + b.w / 2, bend = Math.max(16, (b.y - y1) / 2);
        return svg("path", { d: `M${x1} ${y1}C${x1} ${y1 + bend} ${x2} ${b.y - bend} ${x2} ${b.y}`, class: kind });
      }
      const x1 = a.x + a.w, y1 = a.y + a.h / 2, y2 = b.y + b.h / 2, bend = Math.max(34, (b.x - x1) / 2);
      return svg("path", { d: `M${x1} ${y1}C${x1 + bend} ${y1} ${b.x - bend} ${y2} ${b.x} ${y2}`, class: kind });
    };
    const lines = [], used = new Set();
    const now = (s) => ["running", "testing", "replanning"].includes(s.state);
    for (const step of steps) {
      const from = (waits.get(step.id) || []).filter((d) => byId.has(d));
      from.forEach((d) => used.add(d));
      for (const d of from.length ? from : ["start"]) lines.push(curve(d, step.id, now(step) ? "flowing" : step.state === "passed" ? "done" : ""));
    }
    const finished = state.job.state === "finished" && !past;
    steps.filter((s) => !used.has(s.id)).forEach((s) => lines.push(curve(s.id, "end", state.job.state === "finishing" ? "flowing" : finished ? "done" : "")));
    edges.replaceChildren(...lines);

    const wanted = new Map([["start", null], ...steps.map((s) => [s.id, s]), ...(steps.length ? [["end", null]] : [])]);
    for (const [id, node] of nodes) if (!wanted.has(id)) { node.remove(); nodes.delete(id); }
    let number = 0;
    for (const [id, step] of wanted) {
      const spot = spots.get(id);
      let node = nodes.get(id);
      if (!node) { node = h("button", { class: "node fresh", onclick: () => step && openStep(id) }); nodes.set(id, node); field.append(node); }
      node.style.left = `${spot.x}px`;
      node.style.top = `${spot.y}px`;
      if (!step) {
        const thinking = id === "start" && ["understanding", "planning"].includes(state.job.state);
        node.className = `node end ${thinking || (id === "end" && state.job.state === "finishing") ? "running" : id === "start" || finished ? "passed" : ""}`;
        node.replaceChildren(h("span", { class: "badge" }, icon(id === "start" ? "chat" : "flag")), h("span", { class: "name" }, id === "start" ? (state.job.state === "planning" ? "Planning" : "Your request") : "Finished"));
        continue;
      }
      number += 1;
      const model = step.phase === "code" && step.attempts >= state.secondFrom ? state.second : state.phases?.[step.phase];
      const mark = { passed: "check", failed: "cross", skipped: "alert" }[step.state], busy = now(step), parent = state.steps.find((s) => s.id === step.parent);
      node.className = `node ${step.state} ${state.picked === id ? "picked" : ""}`;
      node.title = parent ? `${step.title}\nPart of “${parent.title}”` : step.title;
      if (busy && !past && focused !== id) { focused = id; node.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" }); }
      node.replaceChildren(h("span", { class: "badge" }, mark ? icon(mark) : String(number)), h("span", { class: "name" }, step.title),
        h("span", { class: "under" }, h("span", { class: "clip" }, busy && !past ? (step.state === "testing" ? "Testing" : PHASE[step.phase] || STEP[step.state]) : STEP[step.state], step.attempts > 1 && !past ? `, try ${step.attempts}` : ""),
          busy && !past && model ? modelTag(model, modelName(model).split(" ")[0]) : phases(step) || ""));
    }
  }
}
