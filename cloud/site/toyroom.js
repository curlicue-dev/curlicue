// The toys on the phone: a shelf to choose from, and each toy over the whole screen. They run on the phone itself, so they also work while the PC is off.
import { h, icon } from "./js/util.js";
import { sfx, sound, soundChoice } from "./js/sound.js";
import { bestOf, listen, pace, power, seat } from "./js/toybox.js";
import { find, groups, inGroup, isLoved, keepGroup, lastGroup, love } from "./js/toy_shelf.js";
import { lucky, TOYS } from "./js/toys.js";

// The toys say what to do with a mouse. Here it is a finger
const tap = (text) => String(text).replace(/\b(hold) the right button\b/gi, "$1").replace(/\bA click\b/g, "A tap").replace(/\bClick\b/g, "Tap").replace(/\bCLICK\b/g, "TAP").replace(/\bclick/g, "tap").replace(/\b(your|the) mouse\b/gi, (m) => (m[0] < "a" ? "Your finger" : "your finger"));
for (const name of ["fillText", "strokeText", "measureText"]) { const real = CanvasRenderingContext2D.prototype[name]; CanvasRenderingContext2D.prototype[name] = function (text, ...rest) { return real.call(this, /click|mouse/i.test(text) ? tap(text) : text, ...rest); }; }
const HINTS = { water: "Push it with your finger, hold to suck it up, tap to splash.", run: "Hold the screen or the arrow to run. A longer press on Jump jumps higher.", fractal: "Hold to dive in where your finger is. Left alone, it finds its own way.", tetris: "It plays by itself. Tap the board to play your own game: then a tap turns the piece.", sandtetris: "One colour from wall to wall disappears. Tap the board to play your own game: then a tap turns the piece." };
/** Buttons for what needs keys or a second mouse button on the PC: [sign, what it does, the key, or "second" or "right"]. */
const BLOCKS = [["prev", "Left", "a"], ["again", "Turn", "w"], ["next", "Right", "d"], ["down", "Drop", "s"]], PADS = { tetris: BLOCKS, sandtetris: BLOCKS, run: [["prev", "Back", "a"], ["next", "Run", "d"], ["up", "Jump", " "]], water: [["spark", "Shake", "second"]], fractal: [["back", "Zoom out", "right"]], patience: [["up", "Send up", "second"]] };
const WIDE = ["pool", "golf", "guard"];                         // these lie on their side
const may = soundChoice("toys-sound", false);                    // off at first: a phone is often used among other people
power.free = true;                                               // as sharp as the screen, until the phone cannot keep up

export function toyShelf() {
  let group = lastGroup();
  const search = h("input", { type: "search", placeholder: "Search toys", "aria-label": "Search toys", oninput: () => draw() }), kinds = h("div", { class: "kinds", role: "group", "aria-label": "Kinds of toys" }), list = h("div", { class: "shelf" });
  function draw() {
    const words = search.value.trim(), names = words ? find(words) : inGroup(group), at = kinds.scrollLeft;
    kinds.replaceChildren(...groups().map((g) => h("button", { "aria-pressed": String(!words && g === group), onclick: () => { group = g; keepGroup(g); search.value = ""; draw(); } }, g))); kinds.scrollLeft = at;
    list.replaceChildren(...names.map((n) => h("button", { onclick: () => play(n, () => (inGroup(group).includes(n) ? inGroup(group) : inGroup("All")), draw) }, h("span", { class: "clip" }, TOYS[n].name), isLoved(n) && h("span", { class: "star" }, "★"))), ...(names.length ? [] : [h("p", { class: "faint" }, words ? "No toy fits that." : "Tap the star beside a toy's name to keep it here.")]));
  }
  draw();
  return h("div", { class: "toys" }, h("div", { class: "row" }, h("div", { class: "grow" }, search), h("button", { onclick: () => play(lucky(""), () => inGroup("All"), draw) }, icon("dice"), "Random")), kinds, list);
}

/** One toy over the whole screen. */
function play(name, among, closed) {
  let toy = null, mouse = null, held = null, last = 0, begun = performance.now(), fine = pace(); const chair = seat(), before = document.activeElement;
  const canvas = h("canvas", { role: "img", "aria-label": "A toy" }), pen = canvas.getContext("2d"), title = h("b", { class: "clip" }), best = h("span", { class: "faint clip" }), hint = h("p", { class: "faint" }), pad = h("div", { class: "pad" });
  const act = (sign, name, run) => h("button", { class: "plain round", "aria-label": name, onclick: run }, icon(sign)), star = act("dot", "", () => { love(name); label(); }), voice = act("mute", "Sound", () => { may.flip(); wake(); label(); });
  const wake = () => { sound(may.on); if (may.on) sfx.tick(0, 0.0001); };      // a phone lets a page make sound only after a touch
  function label() {
    const mine = isLoved(name); star.textContent = mine ? "★" : "☆"; star.setAttribute("aria-label", mine ? "One of your favourites" : "Add to favourites"); star.setAttribute("aria-pressed", String(mine));
    voice.replaceChildren(icon(may.on ? "speaker" : "mute")); voice.setAttribute("aria-pressed", String(may.on));
  }
  function button([sign, what, key]) {
    const down = (event) => { event.preventDefault(); event.currentTarget.setPointerCapture?.(event.pointerId); chair.touch(); wake(); if (key === "second") toy?.second?.(0, 0); else if (key === "right") held = { x: 0, y: 0, down: false, right: true, touch: true }; else toy?.key?.(key, true, false); }, up = () => { held = null; if (key.length === 1) toy?.key?.(key, false); };
    return h("button", { "aria-label": what, onpointerdown: down, onpointerup: up, onpointercancel: up, oncontextmenu: (event) => event.preventDefault() }, icon(sign), h("span", {}, what));
  }
  function show(next) { name = next; toy = null; mouse = held = null; chair.fresh(); fine = pace(); begun = performance.now(); title.textContent = TOYS[name].name; hint.textContent = `${HINTS[name] || tap(TOYS[name].hint)}${WIDE.includes(name) ? " Turn the phone sideways to see it bigger." : ""}`; pad.replaceChildren(...(PADS[name] || []).map(button)); told(); label(); }
  const told = () => { best.textContent = bestOf(name); };
  const step = (by) => { const all = among(), at = all.indexOf(name); show(all[(Math.max(0, at) + by + all.length) % all.length]); };
  function close() { node.remove(); sound(false); closed(); before?.focus?.({ preventScroll: true }); }
  const node = h("div", { class: "viewer play", role: "dialog", "aria-modal": "true", "aria-label": "Toy", onkeydown: (event) => { if (event.key === "Escape") close(); } },
    h("div", { class: "row" }, act("cross", "Close", close), h("div", { class: "grow named" }, title, best), star, voice, act("again", "Start this toy again", () => show(name))), h("div", { class: "play-place" }, canvas),
    h("div", { class: "play-foot" }, pad, h("div", { class: "row" }, act("prev", "The toy before", () => step(-1)), hint, act("dice", "A random toy", () => show(lucky(name))), act("next", "The next toy", () => step(1)))));
  const place = (event) => { const box = canvas.getBoundingClientRect(); return { x: (event.clientX - box.left - box.width / 2) / chair.size, y: (event.clientY - box.top - box.height / 2) / chair.size }; };
  listen(canvas, place, (m) => { mouse = m; }, () => toy, () => chair.touch());
  canvas.addEventListener("pointerup", wake); canvas.addEventListener("contextmenu", (event) => event.preventDefault());
  let counted = 0;
  function frame(time) {
    if (!node.isConnected) return;
    requestAnimationFrame(frame); sound(may.on && !document.hidden);
    if (document.hidden || time - last < power.wait(toy, false)) return;
    const dt = Math.max(0.001, Math.min(0.034, (time - last) / 1000 || 0.016)), w = canvas.clientWidth, tall = canvas.clientHeight, ratio = Math.min(2, fine(time, w, tall, toy)); last = time;
    if (time - counted > 1000) { counted = time; told(); }
    if (w < 50 || tall < 50) return;
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(tall * ratio)) { canvas.width = Math.round(w * ratio); canvas.height = Math.round(tall * ratio); }
    if (chair.stale(w, tall) || !toy) toy = TOYS[name].make(w, tall);
    chair.ready(pen, ratio, w, tall);
    toy.frame(pen, dt, { time, shape: 0.5 - 0.5 * Math.cos(Math.min((time - begun) / 5000, 3.14159 + Math.max(0, (time - begun) / 5000 - 4.5))), mouse: held || mouse }); pen.restore();
  }
  document.addEventListener("visibilitychange", () => { if (node.isConnected && document.hidden) sound(false); });
  document.body.append(node); show(name); node.querySelector("button").focus({ preventScroll: true }); requestAnimationFrame(frame);
}
