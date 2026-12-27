// The Image section: describe a picture, and find the earlier ones back. In private mode the same room shows pictures that only live in memory.
import { h, icon, onFrame, toast } from "./util.js";
import { get, on, post, state } from "./state.js";
import { picker } from "./menu.js";
import { privateSide, roomBar } from "./private.js";
import { waiting } from "./waiting.js";

const SAVED = { load: "easel", make: "easel-make", stop: "easel-stop", drop: "easel-delete", see: "easel-picture" }, SECRET = { load: "private-easel", make: "private-make", stop: "private-stop", drop: "private-delete", see: "private-picture" };
const from = () => (state.private ? SECRET : SAVED);
const SHAPES = { square: ["Square", 1], wide: ["Wide", 1.4], tall: ["Tall", 0.71] }, SIZES = { small: ["Small", "The fastest"], medium: ["Medium", "About twice the work"], large: ["Large", "About four times the work"] };
const WISHES = ["A lighthouse in a storm, oil painting", "A tiny village inside a teapot, soft light", "A red fox asleep in autumn leaves, close up", "A quiet street in the rain at night, neon signs"];

const wait = waiting(), empty = { pictures: [], models: [], working: false, now: {}, status: "", problem: "" };
let arrived = "", view = empty, model = "", shape = "square", size = "small", count = 1, shown = "", draw = null, words = "", asked = 0;
const address = (p) => `/api/${from().see}?name=${encodeURIComponent(p.name)}`;
const form = (p) => (p.shape === "large" ? ["square", "large"] : [SHAPES[p.shape] ? p.shape : "square", SIZES[p.size] ? p.size : "small"]);      // large was a shape of its own once

async function fetchAll() {
  const newest = view.pictures[0]?.name, busy = view.working, turn = ++asked;
  let next;
  try { next = await get(from().load); } catch { return; }
  if (turn !== asked) return;
  view = next;
  if (state.private) state.holds = view.holds;
  if (busy && view.pictures[0] && view.pictures[0].name !== newest) shown = arrived = view.pictures[0].name;
  if (!view.models.some((m) => m.key === model && m.ready)) model = view.models.find((m) => m.ready)?.key || "";
  draw?.();
}
const redraw = onFrame(() => draw?.());
function hear(message) {
  if (message.changed) return fetchAll();
  if (message.status) view.status = message.status;
  if (message.meter) view.meter = message.meter;
  redraw();
}
on("easel", (message) => state.private || hear(message));
on("private", (message) => state.private && hear(message));
on("private-wiping", () => { words = shown = ""; });
on("private-mode", () => { asked++; view = empty; shown = arrived = words = ""; count = 1; });

export function easelRoom() {
  const bar = roomBar(), side = h("div", { class: "slot-list" });
  const text = h("textarea", { rows: 2, value: words, placeholder: "What is in it, the style, the light…", "aria-label": "Picture description", autocomplete: "off", spellcheck: state.private ? "false" : "true", oninput: () => { words = text.value; } });
  const controls = h("div", { class: "row wrap" }), easel = h("section", { class: "easel-now" }), wall = h("section", { class: "wall", "aria-label": "Your pictures" });
  const make = async (extra = {}) => { if (!view.working && (await post(from().make, { prompt: text.value, model, shape, size, count, ...extra }))) { shown = ""; scroll.scrollTop = 0; fetchAll(); } };
  const reuse = (p) => { text.value = words = p.prompt || ""; [shape, size] = form(p); draw(); };
  text.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); make(); } });
  const segments = (label, options, value, set) => h("div", { class: "segments", role: "group", "aria-label": label }, options.map(([key, name, about]) => h("button", { title: about, "aria-pressed": String(key === value), onclick: () => { set(key); draw(); } }, name)));

  /** The words and buttons that go with a picture. done runs when it is left. */
  function about(p, done = () => {}) {
    const bin = h("button", { class: "quiet", onclick: async () => {
      if (!bin.dataset.sure) { bin.dataset.sure = "1"; bin.classList.add("danger"); setTimeout(() => { delete bin.dataset.sure; bin.classList.remove("danger"); }, 4000); return toast("Press Delete again to delete this picture."); }
      if (await post(from().drop, { name: p.name })) { shown = ""; done(); fetchAll(); }
    } }, icon("bin"), "Delete");
    return [p.prompt && h("p", { class: "caption" }, p.prompt),
      h("div", { class: "row wrap" }, h("button", { onclick: () => { done(); reuse(p); make({ prompt: p.prompt, shape, size, count: 1 }); }, disabled: view.working || !p.prompt }, icon("again"), "Another version"),
        h("button", { onclick: () => { done(); reuse(p); text.focus(); }, disabled: !p.prompt }, icon("pencil"), "Change the words"), h("a", { class: "button", href: address(p), download: p.name }, icon("save"), "Save a copy"), bin),
      h("p", { class: "faint small" }, [p.model, p.seconds && `${Math.round(p.seconds)} s`, p.seed !== undefined && `number ${p.seed}`].filter(Boolean).join(" · "))].filter(Boolean);
  }

  /** One picture, big, with the ones before and after it. */
  function look(name) {
    const sheet = document.getElementById("sheet"), at = view.pictures.findIndex((p) => p.name === name), p = view.pictures[at];
    if (!p) return;
    const close = () => { sheet.hidden = true; sheet.replaceChildren(); }, step = (by) => { const next = view.pictures[at + by]; if (next) look(next.name); };
    const arrow = (sign, label, by) => h("button", { class: "icon", title: label, "aria-label": label, disabled: !view.pictures[at + by], onclick: () => step(by) }, icon(sign));
    const box = h("div", { class: "sheet viewer", role: "dialog", "aria-modal": "true", "aria-label": "Picture", tabindex: "-1", onkeydown: (event) => { const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key]; if (by) { event.preventDefault(); step(by); } } },
      h("img", { src: address(p), alt: p.prompt || "Picture" }),
      h("div", { class: "viewer-side" }, h("div", { class: "row" }, arrow("prev", "Newer (left arrow)", -1), arrow("next", "Older (right arrow)", 1), h("span", { class: "grow faint small num" }, `${at + 1} of ${view.pictures.length}`), h("button", { class: "icon quiet", "aria-label": "Close", onclick: close }, icon("cross"))), about(p, close)));
    sheet.replaceChildren(box);
    sheet.hidden = false;
    sheet.onclick = (event) => event.target === sheet && close();
    box.focus({ preventScroll: true });
  }

  let controlsKey = "", sideKey = "";
  draw = () => {
    if (!room.isConnected && controlsKey) return;
    const now = view.now, chosen = view.pictures.find((p) => p.name === shown), none = !view.pictures.length && !view.working;
    room.classList.toggle("fresh", none);
    const newControls = JSON.stringify([view.models, model, shape, size, count, view.working]);
    if (newControls !== controlsKey) {
      controlsKey = newControls;
      controls.replaceChildren(
        picker({ label: "Model", value: model, down: true, options: view.models.map((m) => ({ ...m, off: !m.ready && "Not downloaded yet" })), pick: (key) => { model = key; draw(); } }),
        segments("Shape", Object.entries(SHAPES).map(([k, [name]]) => [k, name]), shape, (v) => { shape = v; }),
        segments("Size", Object.entries(SIZES).map(([k, [name, hint]]) => [k, name, hint]), size, (v) => { size = v; }),
        segments("How many", [1, 2, 4].map((n) => [n, `${n}×`, `${n} picture${n > 1 ? "s" : ""}`]), count, (v) => { count = v; }), h("span", { class: "grow" }),
        view.working ? h("button", { class: "danger", onclick: () => post(from().stop) }, icon("stop"), "Stop") : h("button", { class: "main", onclick: () => make() }, icon("spark"), "Draw it"));
    }
    if (view.working) wait.update(`${now.started}`, { ...view.meter, title: `${now.count > 1 ? `Picture ${now.number} of ${now.count}: ` : ""}${view.meter?.phase === "drawing" ? `step ${view.meter.step} of ${view.meter.steps}` : "getting the paint out"}` });
    const key2 = JSON.stringify([view.problem, view.working, chosen?.name, none]);
    if (easel.dataset.key !== key2) easel.dataset.key = key2, easel.replaceChildren(...[
      view.problem && h("div", { class: "banner bad" }, icon("alert"), h("span", { class: "grow break" }, view.problem)),
      view.working && wait.node,
      ...(chosen ? [h("button", { class: "bare", title: "See it bigger", onclick: () => look(chosen.name) }, h("img", { src: address(chosen), alt: chosen.prompt || "Picture", class: chosen.name === arrived ? "arrive" : "" })), ...about(chosen)] : []),
      none && !view.problem && h("div", { class: "wishes" }, WISHES.map((wish) => h("button", { class: "chip", onclick: () => { text.value = words = wish; text.focus(); } }, wish))),
    ].filter(Boolean));
    const key = JSON.stringify([view.pictures.map((p) => p.name)]);
    if (wall.dataset.key !== key) {
      wall.dataset.key = key;
      wall.replaceChildren(...view.pictures.map((p) => h("button", { class: "bare", title: p.prompt, vars: { "--wide": SHAPES[form(p)[0]][1] }, onclick: () => look(p.name) }, h("img", { src: address(p), alt: p.prompt || "Picture", loading: "lazy" }))));
    }
    const newSide = JSON.stringify([state.private, view.pictures.map((p) => p.prompt)]);
    if (newSide !== sideKey) {
      sideKey = newSide;
      const said = [...new Map(view.pictures.filter((p) => p.prompt).map((p) => [p.prompt, p])).values()].slice(0, 30);
      side.replaceChildren(...(state.private ? [privateSide()] : [h("h2", { class: "slot-title" }, "Used before"), ...(said.length ? said.map((p) => h("button", { class: "slot-row", title: p.prompt, onclick: () => { reuse(p); text.focus(); } }, h("span", { class: "clip" }, p.prompt))) : [h("p", { class: "faint small" }, "Descriptions you used will be here, to use again.")])]));
    }
  };
  const scroll = h("div", { class: "easel-scroll" }, h("div", { class: "easel-inner" }, h("h1", {}, "What do you want to see?"), h("div", { class: "composer" }, text, controls), easel), wall);
  const room = h("section", { class: "easel-room" }, bar, scroll);
  draw();
  fetchAll();
  setTimeout(() => text.focus(), 30);
  return Object.assign(room, { side });
}
/** Another section hands over what was already typed. */
export const describe = (text) => { if (text) words = text; };
