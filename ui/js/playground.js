// The Toys section: the toys from the waiting screen, big, to go through one by one.
import { h, icon } from "./util.js";
import { fullButton } from "./full.js";
import { sound, soundChoice } from "./sound.js";
import { running } from "./running.js";
import { state } from "./state.js";
import { bestOf, hurry, listen, pace, power, seat, SPEEDS } from "./toybox.js";
import { find, groups, inGroup, isLoved, isNew, keepGroup, lastGroup, love } from "./toy_shelf.js";
import { lucky, TOYS } from "./toys.js";

let chosen = Object.keys(TOYS)[0];
const may = soundChoice("toys-sound", true);

export function toyRoom() {
  const canvas = h("canvas", { class: "toy-canvas", role: "img", "aria-label": "A physics toy" }), pen = canvas.getContext("2d"), hint = h("div", { class: "faint grow" }), record = h("span", { class: "toy-best num" }), title = h("h1", {}), row = h("div", { class: "toy-row", role: "group", "aria-label": "Toys" }), kinds = h("div", { class: "toy-kinds", role: "group", "aria-label": "Kinds of toys" });
  const search = h("input", { type: "text", class: "toy-search", placeholder: "Search toys (/)", "aria-label": "Search toys", oninput: () => shelf() }), star = h("button", { class: "icon", onclick: () => { love(chosen); shelf(); } });
  let group = lastGroup();
  const listed = () => (search.value.trim() ? find(search.value) : inGroup(group));
  /** The groups, and the toys of the chosen one. */
  function shelf() {
    const looking = search.value.trim(), list = listed(), mine = isLoved(chosen);
    kinds.replaceChildren(...groups().map((g) => h("button", { class: "small", "aria-pressed": String(!looking && g === group), onclick: () => { group = g; keepGroup(g); search.value = ""; const at = kinds.scrollLeft; shelf(); kinds.scrollLeft = at; } }, g, g !== "All" && h("span", { class: "toy-count" }, String(inGroup(g).length)))));
    row.replaceChildren(...list.map((n) => h("button", { class: "slot-row", "aria-pressed": String(n === chosen), title: TOYS[n].hint, onclick: () => show(n) }, isLoved(n) ? "★ " : "", TOYS[n].name, isNew(n) && h("span", { class: "pill good toy-new" }, "New"))),
      ...(list.length ? [] : [h("span", { class: "faint" }, looking ? "No toy fits that." : "Press the star beside a toy's name to keep it here.")]));
    star.textContent = mine ? "★" : "☆"; star.classList.toggle("loved", mine); star.title = mine ? "One of your favourites" : "Add to favourites"; star.setAttribute("aria-label", star.title); star.setAttribute("aria-pressed", String(mine));
  }
  const told = () => { const all = bestOf(chosen); record.title = all && `${all}. Only games that you played yourself count`; record.textContent = all && `Best ${all.match(/[\d,]+%?/)[0]}`; };
  let fine = pace(), toy = null, mouse = null, last = 0, begun = performance.now();
  const chair = seat();
  function show(name) {
    chosen = name; toy = null; chair.fresh(); fine = pace(); begun = performance.now();
    title.textContent = TOYS[name].name; told(); hint.textContent = TOYS[name].hint; hint.title = TOYS[name].hint;
    shelf();
  }
  const voice = h("button", { class: "icon quiet", onclick: () => { may.flip(); label(); } }), label = () => { voice.replaceChildren(icon(may.on ? "speaker" : "mute")); voice.title = may.on ? "Sound is on" : "Sound is off"; voice.setAttribute("aria-label", "Sound"); voice.setAttribute("aria-pressed", String(may.on)); };
  label();
  const card = state.gauges?.gpu_own; power.usual = Boolean(card);
  let shown = 0, counted = 0; const rate = h("span", { class: "num rate" }), strong = h("button", { onclick: () => { power.flip(); fine = pace(); shown = 0; counted = performance.now(); rate.textContent = ""; strength(); } }, icon("spark"), h("span", {}, "Performance"), rate);
  const strength = () => { strong.classList.toggle("main", power.on); strong.setAttribute("aria-pressed", String(power.on)); strong.title = power.on ? "Full quality all the time, also while a model works. Press to leave it the graphics chip" : "Full quality while nothing else runs. A working model gets the graphics chip first. Press to keep full quality then too"; };
  strength();
  let times = 1;
  const fast = h("button", { title: "Fast forward (F)", onclick: () => { times = SPEEDS[(SPEEDS.indexOf(times) + 1) % SPEEDS.length]; quick(); } }), quick = () => { fast.replaceChildren(icon("fast"), times === 1 ? "Fast forward" : `${times}× speed`); fast.classList.toggle("main", times > 1); };
  quick();
  const step = (by) => { const list = listed().length ? listed() : inGroup("All"), at = list.indexOf(chosen); show(list[at < 0 ? 0 : (at + by + list.length) % list.length]); };       // within the group that is open
  function frame(time) {
    sound(room.isConnected && may.on);
    if (!room.isConnected) { power.free = false; return; }        // another section was opened
    requestAnimationFrame(frame);
    const model = state.latest.model, working = model?.model && model.state !== "empty";   // then the graphics chip is needed there: 30 pictures a second, less sharp
    power.free = (!working || model.state === "ready") && !Number(running.dataset.count);
    if (document.hidden || time - last < power.wait(toy, working && (!power.best || model.state !== "ready"))) return;
    const dt = Math.max(0.001, Math.min(0.034, (time - last) / 1000 || 0.016)), w = canvas.clientWidth, tall = canvas.clientHeight, ratio = Math.min(working && !power.best ? 1 : 2, fine(time, w, tall, toy));
    last = time; shown++;
    if (time - counted > 1000) { rate.textContent = `${Math.round(shown * 1000 / (time - counted))} fps`; told(); counted = time; shown = 0; }
    if (w < 50 || tall < 50) return;
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(tall * ratio)) { canvas.width = Math.round(w * ratio); canvas.height = Math.round(tall * ratio); }
    if (chair.stale(w, tall) || !toy) toy = TOYS[chosen].make(w, tall);
    chair.ready(pen, ratio, w, tall);
    const seen = { time, shape: 0.5 - 0.5 * Math.cos(Math.min((time - begun) / 5000, 3.14159 + Math.max(0, (time - begun) / 5000 - 4.5))), mouse };
    hurry(toy, times, dt, seen);
    toy.frame(pen, dt, seen); pen.restore();
  }
  const place = (event) => { const box = canvas.getBoundingClientRect(); return { x: (event.clientX - box.left - box.width / 2) / chair.size, y: (event.clientY - box.top - box.height / 2) / chair.size }; };
  listen(canvas, place, (m) => { mouse = m; }, () => toy, () => { chair.touch(); room.focus({ preventScroll: true }); });
  /** Some toys also take W, A, S, D and the space bar, but only here, where nothing is typed. */
  const letter = (event) => { const key = event.key; if (!toy?.typing || event.ctrlKey || event.altKey || event.metaKey || event.target.closest?.("button, input") || !(/^[a-z]$/i.test(key) || key === "Backspace" || key === "Enter" || (key === " " && toy.spaces))) return false; chair.touch(); toy.type(key.toLowerCase()); event.preventDefault(); return true; };      // a toy with a word field gets letters once somebody clicked on that field
  const held = new Set(), give = (event, down) => { const name = event.key.toLowerCase(); if (!["w", "a", "s", "d", " "].includes(name) || event.ctrlKey || event.altKey || event.metaKey || event.target.closest?.("button, input") || !toy?.key?.(name, down, event.repeat)) return false; chair.touch(); if (down) held.add(name); else held.delete(name); event.preventDefault(); return true; };
  const keys = (event) => { if (event.target === search) { if (event.key === "Enter" && listed()[0]) { show(listed()[0]); room.focus(); } if (event.key === "Escape") { search.value = ""; shelf(); room.focus(); } return; } if (letter(event) || give(event, true)) return; if (event.key === "/") { event.preventDefault(); search.focus(); } if (event.key === "ArrowRight") step(1); if (event.key === "ArrowLeft") step(-1); if (event.key === "f") fast.click(); if (event.key === "r" && !event.ctrlKey) show(lucky(chosen)); };
  const side = h("div", { class: "toy-shelf", onkeydown: keys }, search, kinds, row);
  const room = h("section", { class: "toy-room", tabindex: "-1", onkeydown: keys, onkeyup: (event) => give(event, false), onfocusout: () => { for (const name of held) toy?.key?.(name, false); held.clear(); } },
    h("div", { class: "row toy-bar" }, h("button", { class: "icon", title: "The one before (left arrow)", "aria-label": "The toy before", onclick: () => step(-1) }, icon("prev")), title, star, h("button", { class: "icon", title: "The next one (right arrow)", "aria-label": "The next toy", onclick: () => step(1) }, icon("next")), hint, record, fullButton(), h("button", { title: "Show a random toy (R)", onclick: () => show(lucky(chosen)) }, icon("dice"), "Random"), strong, fast, voice, h("button", { class: "icon quiet", title: "Start this toy again", "aria-label": "Start this toy again", onclick: () => show(chosen) }, icon("again"))),
    canvas);
  show(chosen);
  requestAnimationFrame((time) => { room.focus(); frame(time); });
  return Object.assign(room, { side });
}
