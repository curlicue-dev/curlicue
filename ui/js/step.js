// The slide-over with everything about one step.
import { clock, diffView, h, icon } from "./util.js";
import { get, on, post, state, tell } from "./state.js";
import { STEP, describe } from "./words.js";

const drawer = document.getElementById("drawer");
export function closeDrawer() {
  if (drawer.hidden) return;
  drawer.hidden = true;
  drawer.replaceChildren();
  state.picked = null;
  tell("steps");
}

export const checks = (rows) => h("div", { class: "checks" }, rows.map((r) => h("div", { class: r.ok ? "yes" : "no" }, icon(r.ok ? "check" : "cross"), h("div", {}, r.name, r.error && h("div", { class: "mono faint break" }, r.error)))));

// The details of one event, wherever it is shown.
export function detail(event) {
  const d = event.data, parts = [], add = (title, node) => node && parts.push(h("div", {}, title && h("div", { class: "faint small" }, title), node));
  const text = (value) => value && h("pre", {}, value);
  if (event.kind === "model_call") {
    if (d.thinking) add("", h("details", {}, h("summary", {}, "Thinking"), h("pre", {}, d.thinking)));
    add("Reply", text(d.reply));
    add("", h("details", {}, h("summary", {}, `What it was given (${d.prompt_tokens} tokens)`), d.system && h("pre", {}, d.system), h("pre", {}, d.asked)));
    add("", h("span", { class: "faint small num" }, `${d.speed} tokens a second, ${d.seconds} s`));
  } else if (event.kind === "file") add("", d.diff && diffView(d.diff));
  else if (event.kind === "tests_run") { add("", d.rows?.length > 0 && checks(d.rows)); add("", text(d.note)); }
  else if (event.kind === "breakages") add("", checks([...(d.caught || []).map((name) => ({ name, ok: true })), ...(d.missed || []).map((name) => ({ name, ok: false, error: "The tests did not notice" }))]));
  else if (event.kind === "tests_written") add("", text(d.code));
  else if (event.kind === "picture") add("", h("img", { class: "big-picture", src: `/api/picture?path=${encodeURIComponent(d.path)}`, alt: d.prompt || "Screenshot" }));
  else if (event.kind === "web") add("", text(d.text || (d.results || []).map((r) => `${r.title}\n${r.address}\n${r.text}`).join("\n\n")));
  else for (const [key, value] of Object.entries(d)) if (value && !["title", "ok", "command", "number", "limit", "text"].includes(key)) add(key[0].toUpperCase() + key.slice(1).replaceAll("_", " "), text(Array.isArray(value) ? value.map((v) => (typeof v === "string" ? v : Object.values(v).join(", "))).join("\n") : String(value)));
  if (!parts.length && d.text) parts.push(text(d.text));
  return h("div", { class: "more" }, parts.length ? parts : h("span", { class: "faint" }, "Nothing more to show."));
}

function editor(step) {
  const field = (label, value, rows) => { const input = rows ? h("textarea", { rows, value }) : h("input", { type: "text", value }); return [h("label", {}, label, input), input]; };
  const [titleRow, title] = field("Name", step.title), [goalRow, goal] = field("Goal", step.goal, 5), [filesRow, files] = field("Files, separated by commas", step.files.join(", "));
  const [mustRow, must] = field("Must be true, one on each line", step.must.join("\n"), 5), [faceRow, face] = field("Names that other steps rely on", step.interface, 3);
  const others = state.steps.filter((s) => s.id !== step.id);
  const waits = others.map((s) => h("input", { type: "checkbox", checked: step.depends.includes(s.id), value: s.id }));
  const save = async () => {
    const lines = (v, by) => v.split(by).map((x) => x.trim()).filter(Boolean);
    if (await post("edit-step", { id: step.id, changes: { title: title.value, goal: goal.value, files: lines(files.value, ","), must: lines(must.value, "\n"), interface: face.value, depends: waits.filter((w) => w.checked).map((w) => w.value) } })) openStep(step.id);
  };
  return h("div", { class: "body" }, titleRow, goalRow, filesRow, mustRow, faceRow,
    others.length > 0 && h("div", {}, h("div", { class: "muted small" }, "Waits for"), others.map((s, i) => h("label", { class: "row" }, h("span", { class: "row" }, waits[i], s.title)))),
    h("div", { class: "row" }, h("button", { class: "main", onclick: save }, "Save"), h("button", { onclick: () => openStep(step.id) }, "Cancel")));
}

export async function openStep(id, editing = false) {
  state.picked = id;
  let data;
  try { data = await get("step", { id }); } catch { return closeDrawer(); }
  if (state.picked !== id) return;
  const { step, events } = data, started = step.attempts > 0 || !["draft", "ready", "queued"].includes(step.state);
  const order = state.steps.filter((s) => s.parent === step.parent), index = order.findIndex((s) => s.id === id);
  const scroll = drawer.querySelector(".body")?.scrollTop || 0, opened = new Set([...drawer.querySelectorAll("details[open]")].map((d) => d.dataset.id));
  const tone = { passed: "good", failed: "bad", skipped: "warn", running: "live", testing: "live", replanning: "live" }[step.state] || "";
  const head = h("header", {}, h("div", { class: "grow" }, h("h2", {}, step.title), h("div", { class: "row wrap" }, h("span", { class: `pill ${tone}` }, STEP[step.state]), step.attempts > 0 && h("span", { class: "faint small" }, `${step.attempts} ${step.attempts === 1 ? "try" : "tries"}`))),
    !started && !editing && h("div", { class: "row" },
      h("button", { class: "icon quiet", "aria-label": "Move earlier", title: "Move earlier", disabled: index < 1, onclick: async () => { await post("move-step", { id, before: order[index - 1]?.id }); openStep(id); } }, icon("up")),
      h("button", { class: "icon quiet", "aria-label": "Move later", title: "Move later", disabled: index >= order.length - 1, onclick: async () => { await post("move-step", { id, before: order[index + 2]?.id || null }); openStep(id); } }, icon("down")),
      h("button", { class: "icon quiet", "aria-label": "Delete step", title: "Delete step", onclick: async () => { if (await post("delete-step", { id })) closeDrawer(); } }, icon("bin")),
      h("button", { onclick: () => openStep(id, true) }, icon("pencil"), "Edit")),
    h("button", { class: "icon quiet", "aria-label": "Close", onclick: closeDrawer }, icon("cross")));
  const part = (title, ...content) => h("section", {}, h("h3", {}, title), ...content);
  const tests = events.filter((e) => e.kind === "tests_run").at(-1), pictures = events.filter((e) => e.kind === "picture").slice(-2);
  const names = step.depends.map((d) => state.steps.find((s) => s.id === d)?.title).filter(Boolean);
  const body = editing ? editor(step) : h("div", { class: "body" },
    step.summary && h("p", {}, step.summary),
    part("Goal", h("p", { class: "break" }, step.goal)),
    step.must.length > 0 && part("Must be true", h("ul", {}, step.must.map((m) => h("li", {}, m)))),
    (step.files.length > 0 || names.length > 0) && part("Files and order", h("p", {}, h("span", { class: "mono" }, step.files.join(", "))), names.length > 0 && h("p", { class: "muted" }, `Waits for: ${names.join(", ")}`)),
    step.interface && part("Names that other steps rely on", h("p", { class: "break muted" }, step.interface)),
    tests?.data.rows?.length > 0 && part("Latest tests", checks(tests.data.rows)),
    pictures.length > 0 && part("How it looks", h("div", { class: "gallery" }, pictures.map((p) => h("img", { class: "big-picture", src: `/api/picture?path=${encodeURIComponent(p.data.path)}`, alt: "Screenshot" })))),
    step.notes.length > 0 && part("What was tried", h("ul", {}, step.notes.map((n) => h("li", { class: "break" }, n)))),
    events.length > 0 && part("Everything it did", events.slice(-120).map((e) => {
      const [, sign, tone2, text] = describe(e), box = h("details", { "data-id": e.id }, h("summary", { class: `line ${tone2}` }, h("span", { class: "faint num" }, clock(e.time)), icon(sign), h("span", { class: "clip" }, text)));
      const fill = () => box.childElementCount === 1 && box.append(detail(e));
      box.addEventListener("toggle", () => box.open && fill());
      if (opened.has(String(e.id))) { fill(); box.open = true; }
      return box;
    })));
  const fresh = drawer.hidden;
  drawer.replaceChildren(head, body);
  drawer.hidden = false;
  if (!fresh) drawer.style.animation = "none"; else drawer.style.animation = "";
  body.scrollTop = scroll;
  drawer.dataset.editing = editing;
  tell("steps");
}

let timer;
on("event", (e) => { if (!drawer.hidden && e.step === state.picked && drawer.dataset.editing !== "true") { clearTimeout(timer); timer = setTimeout(() => openStep(state.picked), 700); } });
