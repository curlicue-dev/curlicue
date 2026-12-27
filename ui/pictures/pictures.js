import { h, icon, toast } from "/js/util.js";

const SHAPES = { square: ["Square", "512 by 512, about 40 seconds"], wide: ["Wide", "768 by 512, about a minute"], tall: ["Tall", "512 by 768, about a minute"], large: ["Large", "1024 by 1024, about 4 and a half minutes"] };
let token = "", now = { state: "idle" }, pictures = [], shown = null, shape = "square", behind = 0;
const main = document.getElementById("main"), address = (p) => `/api/picture?name=${encodeURIComponent(p.name)}`;

async function call(path, body) {
  try {
    const reply = await fetch(`/api/${path}`, body ? { method: "POST", headers: { "Content-Type": "application/json", "X-Token": token }, body: JSON.stringify(body) } : {});
    const data = await reply.json();
    if (!reply.ok) throw new Error(data.error);
    return data;
  } catch (error) { toast(error.message === "Failed to fetch" ? "The picture maker has been closed." : error.message); return null; }
}

const text = h("textarea", { rows: 3, placeholder: "Describe a picture: what is in it, the style, the light…", "aria-label": "Picture description" });
const shapes = h("div", { class: "segments", role: "group", "aria-label": "Shape" }), easel = h("section", { class: "easel" }), wall = h("section");
const button = h("button", { class: "main" });
button.addEventListener("click", () => (working() ? call("stop", {}) : make()));
text.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); if (!working()) make(); } });
const working = () => ["loading", "drawing"].includes(now.state);

async function make(seed) {
  if (await call("make", { prompt: text.value, shape, ...(seed === undefined ? {} : { seed }) })) { shown = null; look(); }
}
function drawShapes() {
  shapes.replaceChildren(...Object.entries(SHAPES).map(([key, [name, about]]) => h("button", { title: about, "aria-pressed": String(key === shape), onclick: () => { shape = key; drawShapes(); } }, name)));
}
function draw() {
  button.replaceChildren(working() ? "Stop" : "Make picture", icon(working() ? "stop" : "send"));
  if (working()) {
    const seconds = Math.max(0, Math.round((Date.now() + behind) / 1000 - now.started)), part = now.state === "drawing" ? now.step / now.steps : 0.02;
    easel.replaceChildren(h("div", { class: `canvas drawing ${now.shape}` }, h("div", { class: "status" }, h("div", {}, now.state === "drawing" ? `Drawing, step ${now.step} of ${now.steps}` : "Reading your description"),
      h("div", { class: "bar", vars: { "--part": part } }, h("i")), h("div", { class: "faint small num" }, `${seconds} seconds`))), h("p", { class: "muted small" }, now.prompt));
  } else if (now.state === "failed" && !shown) easel.replaceChildren(h("div", { class: "banner bad" }, icon("alert"), h("span", { class: "grow break" }, now.error)));
  else if (shown) easel.replaceChildren(h("div", { class: `canvas ${shown.shape || "square"}` }, h("img", { src: address(shown), alt: shown.prompt || "Picture", onclick: () => window.open(address(shown)) })),
    h("p", { class: "muted" }, shown.prompt), h("div", { class: "row" }, h("button", { onclick: () => { text.value = shown.prompt; shape = shown.shape; drawShapes(); make(); } }, "Another version"),
      h("button", { onclick: () => { text.value = shown.prompt; text.focus(); } }, icon("pencil"), "Change the words"), h("a", { class: "button", href: address(shown), download: shown.name }, "Save a copy")),
    h("p", { class: "faint small num" }, [shown.seconds && `Took ${Math.round(shown.seconds)} seconds`, shown.seed !== undefined && `number ${shown.seed}`].filter(Boolean).join(", ")));
  else easel.replaceChildren();
}
function drawWall() {
  wall.replaceChildren(...(pictures.length ? [h("h2", {}, "Your pictures"), h("div", { class: "gallery" }, pictures.map((p) => h("button", { class: `shot ${shown?.name === p.name ? "picked" : ""}`, title: p.prompt, onclick: () => { shown = p; draw(); drawWall(); scrollTo({ top: 0, behavior: "smooth" }); } }, h("img", { loading: "lazy", src: address(p), alt: p.prompt || "" }))))] : []));
}
async function load() {
  const all = await call("everything");
  if (!all) return;
  ({ token, now, pictures } = all);
  shown = pictures.find((p) => p.name === now.made) || (now.state === "failed" ? null : pictures[0]) || null;
  draw(); drawWall();
}
let looking = false;
async function look() {
  if (looking) return;
  looking = true;
  let data;
  do {
    data = await call("now");
    if (!data) break;
    ({ now } = data);
    behind = data.clock * 1000 - Date.now();
    draw();
    if (working()) await new Promise((done) => setTimeout(done, 1000));
  } while (working());
  looking = false;
  if (data) load();
}

drawShapes();
main.append(h("h1", {}, "What do you want to see?"), h("div", { class: "composer" }, text, h("div", { class: "row" }, shapes, h("span", { class: "grow" }), button)), easel, wall);
load().then(() => { text.focus(); if (working()) look(); });
