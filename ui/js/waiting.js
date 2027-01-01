// What you see while a model works: the squirrel that draws itself, or something nice to play with, such as rings to break out of, marbles over pegs, or dots that gather into a creature.
// The mouse pushes and a click bursts. The numbers under it are real, only the words are silly.
import { h, icon } from "./util.js";
import { sound, soundChoice } from "./sound.js";
import { post, state } from "./state.js";
import { squirrel } from "./squirrel.js";
import { hurry, listen, pace, power, seat, SPEEDS } from "./toybox.js";
import { lucky, pick, TOYS } from "./toys.js";

const WORDS = {
  loading: ["Digging that one up", "Waking it up with a gentle poke", "Carrying seven gigabytes upstairs", "Looking for its glasses", "Making it a tiny cup of coffee", "Untangling some neurons", "Reminding it what words are", "Warming up the fan"],
  drawing: ["Shaking the noise until it looks like something", "Mixing the colours", "Arguing about the light", "Counting fingers, to be safe", "Stepping back to squint at it", "Painting the happy little details", "Blowing on it so it dries"],
  finishing: ["Letting the paint dry", "Gluing the pieces together", "Looking for the right frame", "Blowing the dust off", "Signing it in the corner"],
  making: ["Tuning everything by ear", "Walking round it, to see the back", "Looking for the right hammer", "Humming while it works", "Sanding the edges", "Asking the cat for an opinion"],
  search: ["Asking the outside world", "Flipping through the encyclopedia", "Following a trail of links", "Sending out a pigeon"],
  reading: ["Putting on its reading glasses", "Following the lines with one finger", "Folding down the corner of a page", "Going back a page, to be sure"],
  compact: ["Folding it up neatly", "Sitting on the suitcase to close it", "Keeping the good bits"],
  room: ["Looking under the cushions", "Checking who is hogging the sofa", "Counting tabs, and there are many", "Clearing a corner of the desk"],
  memory: ["Tying a knot in its handkerchief", "Writing it on a sticky note", "Looking for the notebook"],
  writing: ["Finding the right words", "Reading it all once more", "Clearing its throat", "Sharpening a pencil", "Asking the rubber duck"],
};
const still = matchMedia("(prefers-reduced-motion: reduce)");

/** Thoughts that flow by while they are being thought. set(text) may be called for every word: the words come in at an even pace and the page is never rebuilt. */
export function stream() {
  const text = h("div", { class: "flow-text" }), node = h("div", { class: "flow", "aria-label": "Thoughts" }, text);
  let whole = "", shown = 0, running = false, carry = 0, last = 0;
  /** Takes away what has long gone by. Only up to a word that begins a line: otherwise every line after it breaks in another place, and all the text jumps. */
  function tidy() {
    if (text.childElementCount < 400) return;
    const left = text.getBoundingClientRect().left + parseFloat(getComputedStyle(text).paddingLeft) + 1;
    let first = text.children[200];
    while (first && !(first.getClientRects()[0]?.left <= left)) first = first.previousElementSibling;
    if (first) while (text.firstChild !== first) text.firstChild.remove();
  }
  function frame(time) {
    if (!node.isConnected || shown >= whole.length) { running = false; return; }
    requestAnimationFrame(frame);
    const behind = whole.length - shown;
    carry += Math.min(0.1, (time - last) / 1000) * Math.max(45, behind * 1.6);       // letters a second: a bit faster when it falls behind
    last = time;
    let to = shown + Math.floor(carry);
    if (to <= shown) return;
    const gap = whole.slice(to).search(/\s/);                    // whole words only
    if (gap < 0 && behind < 40 && to < whole.length) return;
    to = Math.min(whole.length, gap < 0 ? whole.length : to + gap + 1);
    carry = 0;
    text.append(h("span", {}, whole.slice(shown, to).replace(/\n{2,}/g, "\n").replace(/[*_#`]{1,3}/g, "")));
    shown = to;
    tidy();
    node.scrollTop = node.scrollHeight;
  }
  return {
    node,
    set(next) {
      if (!next.startsWith(whole.slice(0, 200)) || next.length < shown) { whole = ""; shown = 0; text.replaceChildren(); }      // another answer
      whole = next;
      if (!running && shown < whole.length) requestAnimationFrame((time) => { if (running || !node.isConnected) return; running = true; last = time - 16; frame(time); });
    },
  };
}

let lastToy = "";
const wantsToys = () => state.settings.toys !== false;           // Settings, and the button beside the toy
const may = soundChoice("wait-sound", false);                     // quiet unless the user turns it on

export function waiting({ small = false } = {}) {
  const canvas = h("canvas", { class: "wait-dots", role: "img", "aria-label": "A moving toy to watch while you wait" }), pen = canvas.getContext("2d");
  const title = h("div", { class: "wait-title grow" }), words = h("div", { class: "wait-words faint small" }), fill = h("i"), bar = h("div", { class: "bar wait-bar", vars: { "--part": 0 } }, fill), left = h("span", { class: "faint small num" });
  // Several pictures at once: a second bar for all of them together
  const allBar = h("div", { class: "bar", vars: { "--part": 0 } }, h("i")), allWords = h("span", { class: "grow" }), allLeft = h("span"), all = h("div", { class: "wait-all", hidden: true }, allBar, h("div", { class: "row faint small num" }, allWords, allLeft));
  const other = h("button", { class: "quiet small", title: "A random toy", onclick: () => { choose(lucky(name)); } }, icon("dice"), "Random toy");
  // A chat waits with a toy, or with the squirrel if toys are off in the settings. A picture takes minutes: always a toy
  const mark = small && squirrel(54, "wait-mark"), swap = small && h("button", { class: "quiet small", onclick: () => { toys = !toys; state.settings.toys = toys; post("settings", { toys }); dress(); start(); } });
  let toys = !small || wantsToys();
  let times = 1;
  const fast = h("button", { class: "quiet small", title: "Fast forward the toy", "aria-label": "Fast forward the toy", onclick: () => { times = SPEEDS[(SPEEDS.indexOf(times) + 1) % SPEEDS.length]; fast.replaceChildren(icon("fast"), times > 1 ? `${times}×` : ""); } }, icon("fast"));
  const voice = h("button", { class: "quiet small", onclick: () => { may.flip(); label(); } }), label = () => { const text = may.on ? "Turn the toy's sound off" : "Turn the toy's sound on"; voice.replaceChildren(icon(may.on ? "speaker" : "mute")); voice.title = text; voice.setAttribute("aria-label", text); };
  label();
  const node = h("div", { class: `wait ${small ? "small-wait" : ""}` }, mark || "", canvas, h("div", { class: "wait-side" }, h("div", { class: "row" }, title, fast, voice, other, swap || ""), bar, h("div", { class: "row" }, h("div", { class: "grow" }, words), left), all));
  function dress() {
    node.classList.toggle("calm", !toys);
    for (const part of [canvas, fast, voice, other]) part.hidden = !toys;
    if (!small) return;
    mark.style.display = toys ? "none" : "";
    swap.replaceChildren(icon(toys ? "cross" : "ball"), toys ? "Hide" : "Something to watch");
    if (toys) mark.rest(); else mark.play();
  }
  let fine = pace(), toy = null, name = "", shape = 0, running = false, mouse = null, spoken = -1e9, last = 0, now = { phase: "", part: 0 }, begun = 0, stepAt = 0, stepTime = 0, seen = -1, pieceAt = 0, pieceTime = 0, most = 0, leftAt = 0;

  const chair = seat();
  function choose(next) { name = lastToy = next; toy = null; chair.fresh(); fine = pace(); }   // it is built at the next frame, when the size is known
  /** How far the work is, moving on between two steps at the speed of the steps so far. Never says more than is true by a full step. */
  function part(time) {
    if (!now.steps) return now.part || 0;
    const inside = stepTime ? Math.max(0, Math.min(0.92, (time - stepAt) / stepTime)) : 0;
    return Math.min(0.99, ((now.step || 0) + inside) / now.steps);
  }
  function frame(time) {
    if (!node.isConnected || document.hidden) { running = false; sound(false); return; }
    sound(toys && may.on);
    requestAnimationFrame(frame);
    if (!toys) { if (time - last < 60) return; last = time; tellTime(time, part(time)); return; }
    if (time - last < (power.on ? 14 : toy?.slow ? 30 : 14)) return;                     // 60 pictures a second are enough here: something else is working
    const dt = Math.max(0.001, Math.min(0.034, (time - last) / 1000 || 0.016)), w = canvas.clientWidth, tall = canvas.clientHeight, ratio = Math.min(w * tall < 2e5 ? 2 : 1.25, fine(time, w, tall, toy));
    last = time;
    if (!w || !tall) return;
    if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(tall * ratio)) { canvas.width = Math.round(w * ratio); canvas.height = Math.round(tall * ratio); }
    if (chair.stale(w, tall) || !toy) toy = TOYS[name].make(w, tall);
    const goal = part(time);
    shape += ((now.steps || now.part ? goal : 0.35 + 0.35 * Math.sin((time - begun) / 5000 - 1.5)) - shape) * Math.min(1, dt * 2);
    chair.ready(pen, ratio, w, tall);
    hurry(toy, times, dt, { time, shape, mouse });
    toy.frame(pen, dt, { time, shape, mouse }); pen.restore();
    tellTime(time, goal);
  }
  function tellTime(time, goal) {
    if (time - spoken > 4200) { spoken = time; words.textContent = pick(WORDS[now.phase] || WORDS.writing, words.textContent); }
    bar.style.setProperty("--part", goal);
    const loads = now.left !== undefined, ends = now.phase === "finishing" && !loads, span = (n) => (n > 90 ? `${Math.round(n / 60)} min` : `${n} s`);      // ends: after the last step, and nobody knows yet how long that takes here
    const rest = loads ? Math.max(0, Math.round(now.left - (time - leftAt) / 1000)) : now.steps && stepTime && !ends ? Math.max(1, Math.round((now.steps - (now.step || 0)) * stepTime / 1000 - (time - stepAt) / 1000 + (now.after || 0))) : 0;
    const text = rest ? `about ${span(rest)} ${now.phase === "drawing" && !now.after ? "for the steps" : "left"}` : loads ? "any moment now" : ends ? `${span(Math.max(0, Math.round((time - stepAt) / 1000)))} so far` : begun ? `${Math.max(0, Math.round((time - begun) / 1000))} s` : "";
    if (left.textContent !== text) left.textContent = text;
    if (now.pieces > 1) tellAll(time, goal);
  }
  /** How far all pictures are together. It never goes back, and says how long it takes once the first is done. */
  function tellAll(time, goal) {
    most = Math.max(most, (now.piece - 1 + (now.steps ? goal : 0)) / now.pieces);
    allBar.style.setProperty("--part", most);
    const rest = pieceTime ? Math.max(1, (pieceTime * (now.pieces - now.piece + 1) - (time - pieceAt)) / 1000) : 0;
    const words = `${now.piece - 1} of ${now.pieces} done`, text = rest ? `about ${rest > 90 ? `${Math.round(rest / 60)} min` : `${Math.round(rest)} s`} left in all` : "";
    if (allWords.textContent !== words) allWords.textContent = words;
    if (allLeft.textContent !== text) allLeft.textContent = text;
  }
  const place = (event) => { const box = canvas.getBoundingClientRect(); return { x: (event.clientX - box.left - box.width / 2) / chair.size, y: (event.clientY - box.top - box.height / 2) / chair.size }; };
  listen(canvas, place, (m) => { mouse = m; }, () => toy, () => chair.touch());

  function start() {
    if (running || still.matches) return;
    running = true;
    last = performance.now() - 16;
    requestAnimationFrame(frame);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden && node.isConnected) start(); });

  return {
    node,
    /** Tells it what is happening: {phase: loading | drawing | writing, title, part: 0 to 1, step, steps}. run is a name for this piece of work: a new one gets a new toy. */
    update(run, next) {
      const time = performance.now();
      if (small && toys !== wantsToys()) toys = !toys;
      dress();
      if (run !== node.dataset.run) { node.dataset.run = run; begun = pieceAt = time; stepTime = pieceTime = most = 0; seen = -1; shape = 0; now = { phase: "", part: 0 }; choose(pick(Object.keys(TOYS), lastToy)); }
      if (now.piece && next.piece > now.piece) {                 // the next picture of the same work: the toy plays on
        const took = (time - pieceAt) / (next.piece - now.piece);
        pieceTime = pieceTime ? (pieceTime + took) / 2 : took;
        pieceAt = begun = time; stepTime = 0; seen = -1;
      }
      all.hidden = !(next.pieces > 1);
      if (next.phase !== now.phase) { spoken = -1e9; seen = -1; stepTime = 0; }
      if (next.steps && next.step !== seen) {
        if (seen >= 0 && next.step > seen) { const took = Math.max(50, (time - stepAt) / (next.step - seen)); stepTime = stepTime ? stepTime * 0.5 + took * 0.5 : took; }
        seen = next.step; stepAt = time;
      }
      if (next.left !== now.left) leftAt = time;
      now = next;
      if (title.textContent !== (next.title || "Busy")) title.textContent = next.title || "Busy";
      bar.classList.toggle("unknown", !next.steps && !next.part);
      if (still.matches) { bar.style.setProperty("--part", part(time)); words.textContent ||= pick(WORDS[next.phase] || WORDS.writing); if (next.pieces > 1) tellAll(time, part(time)); }
      requestAnimationFrame(() => node.isConnected && start());
    },
  };
}
