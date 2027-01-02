// The Image section: describe a picture or a video, change a picture, and find the earlier ones back. In private mode the same room shows pictures that only live in memory.
import { h, icon, onFrame, toast } from "./util.js";
import { get, on, post, state, tell, simple } from "./state.js";
import { picker } from "./menu.js";
import { privateSide, roomBar } from "./private.js";
import { waiting } from "./waiting.js";
import { land, player } from "./player.js";
import { starter } from "./alter.js";
import { swap } from "./motion.js";
import { trouble } from "./trouble.js";
import { line } from "./running.js";
import { recorder } from "./voice.js";
import { getEars } from "./ears.js";

const SAVED = { load: "easel", make: "easel-make", stop: "easel-stop", drop: "easel-delete", improve: "easel-improve", see: "easel-picture" }, SECRET = { load: "private-easel", make: "private-make", stop: "private-stop", drop: "private-delete", improve: "private-improve", see: "private-picture" };
const from = () => (state.private ? SECRET : SAVED);
const SHAPES = { square: ["Square", 1], wide: ["Wide", 1.4], tall: ["Tall", 0.71] }, SIZES = { small: ["Small", "The fastest"], medium: ["Medium", "About twice the work"], large: ["Large", "About four times the work"] };
const WISHES = ["A lighthouse in a storm, oil painting", "A tiny village inside a teapot, soft light", "A red fox asleep in autumn leaves, close up", "A quiet street in the rain at night, neon signs"];

const wait = waiting(), empty = { pictures: [], models: [], working: false, now: {}, status: "", problem: "" };
/** What you do here: make a picture, change one, or make a video. */
const MODES = { draw: { name: "Draw", title: "What do you want to see?", hint: "What is in it, the style, the light…", go: "Draw it", fits: (m) => m.makes !== "video", none: "" },
  edit: { name: "Edit", title: "What should change?", hint: "", go: "Change it", fits: (m) => m.makes !== "video" && m.edit, none: "No linked model can change pictures yet." },
  video: { name: "Video", title: "What should move?", hint: "What happens, how the camera moves, the style…", go: "Make the video", fits: (m) => m.makes === "video", none: "No video model is linked on this computer yet. SETUP.md says how: any video model that stable-diffusion.cpp can run." } };
wait.node.dataset.id = "wait";
const isVideo = (p) => p.name.endsWith(".webm");
const models = {}; let mode = "draw", strength = null, seconds = 0;
/** A video plays by itself, without sound, while it is looked at. */
const shows = (p, more = {}) => (isVideo(p) ? h("video", { src: address(p), loop: true, muted: true, playsinline: true, "aria-label": p.prompt || "Video", ...more }) : h("img", { src: address(p), alt: p.prompt || "Picture", ...more }));
let arrived = "", view = empty, model = "", shape = "square", size = "small", count = 1, shown = "", draw = null, words = "", asked = 0, improving = false, improved = null, helper = "", eye = "", more = false;
try { helper = localStorage.getItem("picture-words") || ""; eye = localStorage.getItem("picture-words-eye") || ""; } catch { /* only a habit */ }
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
  if (improving && !view.working) { improving = false; if (view.better) improved?.(view.better); }
  choose();
  draw?.();
}
/** The model for what you are doing: the one from last time, or the first that can. */
function choose() { const fit = view.models.filter((m) => m.ready && MODES[mode].fits(m)); model = (fit.find((m) => m.key === models[mode]) || fit[0])?.key || ""; }
const redraw = onFrame(() => draw?.());
function hear(message) {
  if (message.changed) return fetchAll();
  if (message.status) view.status = message.status;
  if (message.meter) view.meter = message.meter;
  redraw();
}
on("warm", () => { if (!state.private && view === empty) fetchAll(); });
on("easel", (message) => state.private || hear(message));
on("private", (message) => state.private && hear(message));
on("ears-here", () => state.private || fetchAll());
on("private-wiping", () => { words = shown = ""; });
on("private-mode", () => { asked++; view = empty; shown = arrived = words = ""; count = 1; mode = "draw"; });

export function easelRoom() {
  const bar = roomBar(), side = h("div", { class: "slot-list" });
  const text = h("textarea", { rows: 2, value: words, placeholder: "What is in it, the style, the light…", "aria-label": "Picture description", autocomplete: "off", spellcheck: state.private ? "false" : "true", oninput: () => { words = text.value; counting(); } });
  /** Picture models read only so much. How much is shown as soon as there are words. */
  const counted = h("div", { class: "small faint num counted", role: "status", hidden: true }), long = () => text.value.trim().replace(/\s+/g, " ").length, most = () => view.letters || 2000;
  function counting() { const n = long(), over = n > most(); counted.hidden = !n; counted.classList.toggle("over", over); counted.textContent = `${n.toLocaleString("en")} of ${most().toLocaleString("en")} characters${over ? `. ${view.writers?.length ? "Press Improve the words, and a model makes it shorter" : "Make it shorter"}` : ""}`; }
  const controls = h("div", { class: "row wrap" }), easel = h("section", { class: "easel-now" }), wall = h("section", { class: "wall", "aria-label": "Your pictures" });
  const start = starter({ changed: () => draw(), shaped: (kind) => { shape = kind; } });
  const dims = () => (view[mode === "video" ? "video_sizes" : "sizes"]?.[size]?.[shape] || [512, 512]), usual = () => view.models.find((m) => m.key === model) || {};
  const heading = h("h1", {}), switcher = h("div", { class: "modes" }), below = h("div", { class: "row wrap start-more" });
  const turn = (to) => { mode = to; strength = null; choose(); draw(); };
  /** Starts from a picture that is already here. */
  const begin = (p, to) => { turn(to); start.use(address(p)); scroll.scrollTop = 0; text.value = words = ""; counting(); text.focus(); };
  const more = () => (mode === "draw" ? {} : { ...start.get(dims()), ...(mode === "edit" ? { strength } : { seconds: seconds || usual().seconds?.[0] }) });
  const make = async (extra = {}) => { if (mode === "edit" && !start.has && !extra.prompt) return toast("Choose a picture first."); if (!model) return toast(MODES[mode].none || "Link a model first."); if (!extra.prompt && long() > most()) { text.focus(); return toast(counted.textContent); } if (state.private && view.working) return toast("It is still busy. Press Stop, or wait until it is ready.");
    const done = await post(from().make, { prompt: text.value, model, makes: mode === "video" ? "video" : "picture", shape, size, count, wait: true, ...more(), ...extra });
    if (!done) return;
    if (done.queued) toast(mode === "video" ? "The video waits for its turn." : "It waits for its turn."); else { shown = ""; scroll.scrollTop = 0; }
    fetchAll();
  };
  const queue = line("image"), mic = recorder((said) => { text.value = words = [text.value.trim(), said].filter(Boolean).join(" "); counting(); text.focus(); }, undefined, () => { if (!view.hears) getEars(); return !view.hears; });
  const reuse = (p) => { if (isVideo(p) !== (mode === "video") || p.edited) turn(isVideo(p) ? "video" : "draw"); text.value = words = p.prompt || ""; [shape, size] = form(p); draw(); };
  text.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); make(); } });
  /** Words about a picture that is there already need a model that sees it. */
  const looks = () => mode === "edit" || (mode === "video" && start.has && usual().begins !== "words");
  /** A model writes a better description. The old one is one press away. */
  const improve = async () => {
    const before = text.value;
    if (before.trim().length < 3) { text.focus(); return toast("Write a few words first."); }
    if (mode === "edit" && !start.has) return toast("Choose a picture first.");
    if (await post(from().improve, { prompt: before, mode, model: looks() ? eye : helper, painter: model, ...(looks() ? start.seen(dims()) : {}) })) { improving = true; fetchAll(); }
  };
  improved = ({ text: next, of }) => { text.value = words = next; counting(); toast("The description is improved.", () => { text.value = words = of; counting(); }); };
  const segments = (label, options, value, set) => h("div", { class: "segments", role: "group", "aria-label": label }, options.map(([key, name, about]) => h("button", { title: about, "aria-pressed": String(key === value), onclick: () => { set(key); draw(); } }, name)));

  /** Pictures go away for 30 days, so that can be taken back. Private ones are gone at once. */
  async function drop(names) {
    if (!await post(from().drop, { names })) return false;
    if (names.includes(shown)) shown = "";
    for (const p of view.pictures.filter((x) => names.includes(x.name))) land(address(p));
    chosen = null;
    fetchAll();
    if (!state.private) toast(names.length === 1 ? "Deleted." : `${names.length} pictures deleted.`, async () => { if (await post("easel-restore", { names })) fetchAll(); });
    return true;
  }
  let chosen = null;                                               // the names, while several are chosen
  const pickOut = (next) => { chosen = next; draw(); }, mark = (name) => { if (!chosen.delete(name)) chosen.add(name); draw(); };
  const picking = h("div", { class: "row wall-bar" });
  function drawPicking() {
    const all = view.pictures.length, n = chosen?.size || 0, kinds = view.pictures.some(isVideo) ? "pictures and videos" : "pictures";
    picking.hidden = !all;
    picking.replaceChildren(...(!chosen ? [h("span", { class: "grow" }), h("button", { class: "quiet small", onclick: () => pickOut(new Set()) }, icon("check"), "Choose")] : [h("span", { class: "grow small" }, n ? `${n} chosen` : `Choose ${kinds}`),
      h("button", { class: "quiet small", onclick: () => pickOut(new Set(n === all ? [] : view.pictures.map((p) => p.name))) }, n === all ? "None" : "All"), h("button", { class: "small danger", disabled: !n, onclick: () => drop([...chosen]) }, icon("bin"), "Delete"), h("button", { class: "small", onclick: () => pickOut(null) }, "Done")]));
  }

  /** The words and buttons that go with a picture. done runs when it is left. */
  function about(p, done = () => {}) {
    const bin = h("button", { class: "quiet", onclick: async () => {
      if (state.private && !bin.dataset.sure) { bin.dataset.sure = "1"; bin.classList.add("danger"); setTimeout(() => { delete bin.dataset.sure; bin.classList.remove("danger"); }, 4000); return toast("Press Delete again to delete this picture."); }
      if (await drop([p.name])) done();
    } }, icon("bin"), "Delete");
    return [p.prompt && h("p", { class: "caption" }, p.prompt),
      h("div", { class: "row wrap" }, !isVideo(p) && h("button", { onclick: () => { done(); begin(p, "edit"); } }, icon("pencil"), "Edit this"), !isVideo(p) && view.models.some((m) => MODES.video.fits(m) && m.begins !== "words") && h("button", { onclick: () => { done(); begin(p, "video"); } }, icon("play"), "Make it move"), !isVideo(p) && !state.private && h("button", { onclick: () => { done(); tell("go", { to: "other", text: "", picture: address(p) }); } }, icon("box"), "Make it 3D"), !p.edited && h("button", { onclick: () => { done(); reuse(p); make({ prompt: p.prompt, shape, size, count: 1 }); }, disabled: view.working || !p.prompt }, icon("again"), "Another version"),
        h("button", { onclick: () => { done(); reuse(p); text.focus(); }, disabled: !p.prompt }, icon("chat"), "Use the words again"), h("a", { class: "button", href: address(p), download: p.name }, icon("save"), "Save a copy"), bin),
      h("p", { class: "faint small" }, [p.model, p.edited && "edited", p.seconds_long && `${p.seconds_long} s long`, p.seconds && `made in ${p.seconds > 99 ? `${Math.round(p.seconds / 60)} min` : `${Math.round(p.seconds)} s`}`, p.seed !== undefined && `number ${p.seed}`].filter(Boolean).join(" · "))].filter(Boolean);
  }

  /** One picture, big, with the ones before and after it. */
  function look(name) {
    const sheet = document.getElementById("sheet"), at = view.pictures.findIndex((p) => p.name === name), p = view.pictures[at];
    if (!p) return;
    const close = () => { sheet.hidden = true; sheet.replaceChildren(); }, step = (by) => { const next = view.pictures[at + by]; if (next) look(next.name); };
    const arrow = (sign, label, by) => h("button", { class: "icon", title: label, "aria-label": label, disabled: !view.pictures[at + by], onclick: () => step(by) }, icon(sign));
    const box = h("div", { class: "sheet viewer", role: "dialog", "aria-modal": "true", "aria-label": "Picture", tabindex: "-1", onkeydown: (event) => { const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key]; if (by) { event.preventDefault(); step(by); } } },
      isVideo(p) ? player({ src: address(p), title: p.prompt || "Video" }) : shows(p),
      h("div", { class: "viewer-side" }, h("div", { class: "row" }, arrow("prev", "Newer (left arrow)", -1), arrow("next", "Older (right arrow)", 1), h("span", { class: "grow faint small num" }, `${at + 1} of ${view.pictures.length}`), h("button", { class: "icon quiet", "aria-label": "Close", onclick: close }, icon("cross"))), about(p, close)));
    sheet.replaceChildren(box);
    sheet.hidden = false;
    sheet.onclick = (event) => { if (event.target === sheet) close(); };
    box.focus({ preventScroll: true });
  }

  let controlsKey = "", sideKey = "", betterKey = "";
  const better = h("div", { class: "row small better" });
  draw = () => {
    if (!room.isConnected && controlsKey) return;
    counting();
    const seeing = looks(), able = (view.writers || []).filter((w) => w.sees || !seeing), newBetter = JSON.stringify([able, seeing, helper, eye, view.working, view.now.improving, simple()]);
    if (newBetter !== betterKey) {
      betterKey = newBetter;
      better.hidden = !view.writers?.length;
      const own = seeing ? eye : helper;
      better.replaceChildren(...[h("button", { class: "small", disabled: view.working || !able.length, title: seeing ? "A model looks at your picture, and at the part you painted, and writes a better description" : "A text model writes a better description of what you typed", onclick: improve }, icon("spark"), view.working && view.now.improving ? "Improving…" : "Improve the words"),
        able.length ? !simple() && picker({ label: "Model that improves the words", value: able.some((w) => w.key === own) ? own : able[0].key, down: true, options: able, pick: (key) => { if (seeing) eye = key; else helper = key; try { localStorage.setItem(seeing ? "picture-words-eye" : "picture-words", key); } catch { /* only a habit */ } draw(); } }) : h("span", { class: "faint" }, "It has to look at the picture, and none of your models can see. Get one under Models.")].filter(Boolean));
    }
    const now = view.now, front = view.pictures.find((p) => p.name === shown), none = !view.pictures.length && !view.working;
    room.classList.toggle("fresh", none);
    const kind = usual(), film = mode === "video", [dw, dh] = dims();
    start.show(mode === "edit" || (film && kind.begins && kind.begins !== "words"), dw / dh, mode === "edit" && kind.edit === "start");
    const newControls = JSON.stringify([view.models, model, shape, size, count, view.working, Boolean(view.queued?.length), view.hears, mode, strength, seconds, start.has, simple(), more]);
    mic.node.hidden = view.hears === undefined;                  // not in private mode
    if (newControls !== controlsKey) {
      controlsKey = newControls;
      const all = !simple(), fitting = view.models.filter(MODES[mode].fits), full = all || more || size !== "small" || count !== 1;      // what was chosen differently is never hidden
      controls.replaceChildren(...[
        (all || fitting.filter((m) => m.ready).length > 1) && picker({ label: "Model", value: model, down: true, options: fitting.map((m) => ({ ...m, off: !m.ready && "Not downloaded yet" })), pick: (key) => { model = models[mode] = key; strength = null; draw(); } }),
        segments("Shape", Object.entries(SHAPES).map(([k, [name]]) => [k, name]), shape, (v) => { shape = v; }),
        full && segments("Size", Object.entries(SIZES).map(([k, [name, hint]]) => [k, name, hint]), size, (v) => { size = v; }),
        film ? segments("Length", (kind.seconds || []).map((n) => [n, `${n} s`]), seconds || kind.seconds?.[0], (v) => { seconds = v; }) : full && segments("How many", [1, 2, 4].map((n) => [n, `${n}×`, `${n} picture${n > 1 ? "s" : ""}`]), count, (v) => { count = v; }), !full && h("button", { class: "quiet", onclick: () => { more = true; draw(); } }, "More"), h("span", { class: "grow" }),
        h("div", { class: "row make-row" }, view.working && h("button", { class: "danger", onclick: () => post(from().stop) }, icon("stop"), "Stop"),
        !(state.private && view.working) && h("button", { class: "main", disabled: !model, title: view.working ? "It begins by itself when the one before is ready" : null, onclick: () => make() }, icon(view.working || view.queued?.length ? "clock" : "spark"), view.working || view.queued?.length ? "Queue it" : MODES[mode].go))].filter(Boolean));
      heading.textContent = MODES[mode].title;
      text.placeholder = mode !== "edit" ? MODES[mode].hint : kind.edit === "reference" ? "Say what to change: make it night, take the car away…" : "Describe the whole picture, as it should become…";
      switcher.replaceChildren(segments("What to do", Object.entries(MODES).filter(([k, m]) => all || k !== "video" || k === mode || view.models.some((x) => x.ready && m.fits(x))).map(([k, m]) => [k, m.name]), mode, (v) => { mode = v; strength = null; choose(); }));
      const slider = h("input", { type: "range", min: 0.5, max: 1, step: 0.05, value: strength ?? kind.strength ?? 0.8, "aria-label": "How much may change", oninput: () => { strength = slider.valueAsNumber; } });
      below.replaceChildren(...[!model && mode !== "video" && !state.private && h("div", { class: "line small" }, icon("image"), h("span", { class: "grow" }, mode === "edit" && view.models.some((m) => m.ready) ? "None of your models can change pictures yet." : "Drawing needs a picture model. Getting one takes one press."), h("button", { class: "main small", onclick: () => { state.want = "pictures"; tell("go", { to: "models", text: "" }); } }, icon("save"), "Get one")),
        !model && MODES[mode].none && (mode === "video" || state.private) && view.models.length > 0 && h("div", { class: "line small" }, icon("play"), h("span", { class: "grow" }, MODES[mode].none)),
        mode === "edit" && start.has && kind.edit === "start" && h("label", { class: "row small" }, h("span", { class: "muted" }, "Keep most of it"), slider, h("span", { class: "muted" }, "Change a lot"))].filter(Boolean));
      below.hidden = !below.children.length;
    }
    if (view.working) wait.update(`${now.begun || now.started}`, { ...view.meter, piece: now.number || 1, pieces: now.count || 1, title: `${now.count > 1 ? `${film ? "Video" : "Picture"} ${now.number} of ${now.count}: ` : ""}${view.meter?.phase === "drawing" ? `step ${view.meter.step} of ${view.meter.steps}` : view.meter?.phase === "finishing" ? "all steps done, putting it together" : now.improving ? "Finding better words" : now.video ? "loading the model" : "getting the paint out"}` });
    const key2 = JSON.stringify([view.problem, view.working, front?.name, none, mode]);
    if (easel.dataset.key !== key2) easel.dataset.key = key2, swap(easel, [
      view.problem && h("div", { "data-id": "problem" }, trouble({ note: view.problem, help: ["again"], ...view.trouble }, text.value.trim() ? () => make() : null)),
      view.working && wait.node,
      front && h("div", { class: "easel-shown", "data-id": `picture ${front.name}` }, isVideo(front) ? player({ src: address(front), title: front.prompt || "Video", bigger: () => { easel.querySelector("video")?.pause(); look(front.name); } }) : h("button", { class: "bare", title: "See it bigger", onclick: () => look(front.name) }, shows(front, { class: front.name === arrived ? "arrive" : "" })), about(front)),
      none && mode === "draw" && !view.problem && h("div", { class: "wishes", "data-id": "wishes" }, WISHES.map((wish) => h("button", { class: "chip", onclick: () => { text.value = words = wish; text.focus(); } }, wish))),
    ].filter(Boolean));
    if (chosen) chosen = new Set([...chosen].filter((name) => view.pictures.some((p) => p.name === name)));
    drawPicking();
    wall.classList.toggle("picking", Boolean(chosen));
    const key = JSON.stringify([view.pictures.map((p) => p.name), chosen && [...chosen]]);
    if (wall.dataset.key !== key) {
      wall.dataset.key = key;
      swap(wall, view.pictures.map((p) => h("button", { class: "bare", "data-id": p.name, title: p.prompt, vars: { "--wide": SHAPES[form(p)[0]][1] }, "aria-pressed": chosen ? String(chosen.has(p.name)) : null, onclick: () => (chosen ? mark(p.name) : look(p.name)), ...(isVideo(p) ? { onpointerenter: (e) => e.currentTarget.querySelector("video").play(), onpointerleave: (e) => e.currentTarget.querySelector("video").pause(), class: "bare film" } : {}) }, shows(p, isVideo(p) ? { preload: "metadata" } : { loading: "lazy" }))), { sideways: true });
    }
    const newSide = JSON.stringify([state.private, view.pictures.map((p) => p.prompt)]);
    if (newSide !== sideKey) {
      sideKey = newSide;
      const said = [...new Map(view.pictures.filter((p) => p.prompt).map((p) => [p.prompt, p])).values()].slice(0, 30);
      side.replaceChildren(...(state.private ? [privateSide()] : [h("h2", { class: "slot-title" }, "Used before"), ...(said.length ? said.map((p) => h("button", { class: "slot-row", title: p.prompt, onclick: () => { reuse(p); text.focus(); } }, h("span", { class: "clip" }, p.prompt))) : [h("p", { class: "faint small" }, "Descriptions you used will be here, to use again.")])]));
    }
  };
  const scroll = h("div", { class: "easel-scroll" }, h("div", { class: "easel-inner" }, heading, switcher, h("div", { class: "composer" }, start.node, below, h("div", { class: "wish-box" }, text, mic.node), counted, better, controls), queue, easel), picking, wall);
  const room = h("section", { class: "easel-room" }, bar, scroll);
  room.addEventListener("dragover", (event) => { if ([...event.dataTransfer.types].includes("Files")) event.preventDefault(); });
  room.addEventListener("drop", (event) => { const file = [...event.dataTransfer.files].find((f) => f.type.startsWith("image/")); if (!file) return; event.preventDefault(); if (mode === "draw") turn("edit"); start.take(file); });
  room.addEventListener("paste", (event) => { const file = [...event.clipboardData.files].find((f) => f.type.startsWith("image/")); if (!file) return; event.preventDefault(); if (mode === "draw") turn("edit"); start.take(file); });
  draw();
  fetchAll();
  setTimeout(() => text.focus(), 30);
  return Object.assign(room, { side });
}
/** Another section hands over what was already typed. */
export const describe = (text) => { if (text) words = text; };
