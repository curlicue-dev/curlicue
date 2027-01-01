// What moves on the page. Without it, everything that is to be read is there all the same.
import { line } from "./line.js";
import { plug } from "./plug.js";
import { thirst } from "./thirst.js";

const $ = (s, from = document) => from.querySelector(s), all = (s, from = document) => [...from.querySelectorAll(s)], still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const near = (node, run, margin = "0px") => new IntersectionObserver((seen, eye) => { if (seen.some((e) => e.isIntersecting)) { eye.disconnect(); run(); } }, { rootMargin: margin }).observe(node);

// ---------------------------------------------------------------- the page holds still, and scrolling makes these grow. Before the line, which measures where everything is
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
/** How far the user has scrolled through this part, 0 to 1. Where it does not fit in the window it grows while it goes by. */
function scrolled(stick) {
  const hold = stick.parentElement; let wide = 0, high = 0;
  const fit = () => { if (innerWidth === wide && Math.abs(innerHeight - high) < 130) return; wide = innerWidth; high = innerHeight; hold.classList.remove("pinned"); hold.classList.toggle("pinned", !still && stick.offsetHeight <= innerHeight - 84); };      // the bars of a phone come and go: that is no new size
  fit(); addEventListener("resize", fit);
  return () => { const box = hold.getBoundingClientRect(); return still ? 1 : clamp((hold.classList.contains("pinned") ? -box.top / (box.height - innerHeight) : (innerHeight * 0.85 - box.top) / box.height) / 0.88); };
}
thirst($("#thirst"), scrolled($("#rise")));

// who could drink the water: one figure is a million people
{
  const PEOPLE = 60, crowd = $("#crowd"), many = $("#many"), far = scrolled($("#drink")), body = "M12 0a5 5 0 1 1 0 10a5 5 0 0 1 0-10M8 12h8a6 6 0 0 1 6 6v11a2 2 0 0 1-4 0V19h-1v29a2.3 2.3 0 0 1-4.6 0V32h-.8v16a2.3 2.3 0 0 1-4.6 0V19H6v10a2 2 0 0 1-4 0V18a6 6 0 0 1 6-6z", NS = "http://www.w3.org/2000/svg";
  const all60 = Array.from({ length: PEOPLE }, () => { const one = document.createElementNS(NS, "svg"); one.setAttribute("viewBox", "0 0 24 51"); for (const kind of ["dry", "wet"]) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", body); p.setAttribute("class", kind); one.append(p); } crowd.append(one); return one; });
  let before = -1, asked = false;
  function show() {
    asked = false; const now = far() * (PEOPLE + 6); if (now === before) return; before = now;
    all60.forEach((one, i) => { one.classList.toggle("up", now > i); one.lastChild.style.clipPath = `inset(${100 - 100 * clamp((now - i - 1) / 5)}% 0 0 0)`; });
    many.textContent = `${clamp(Math.ceil(now), 1, PEOPLE)} million people`;
  }
  const ask = () => { if (!asked) { asked = true; requestAnimationFrame(show); } };
  addEventListener("scroll", ask, { passive: true }); addEventListener("resize", ask); show();
}

let light = null; try { light = line($("#line"), all("[data-line]")); } catch (error) { console.warn(error); }
if (!light) $("#line").replaceWith(Object.assign(document.createElement("img"), { id: "line", src: "/icon.svg", alt: "", style: "opacity:.12;object-fit:contain" }));

// ---------------------------------------------------------------- how much the page says. The slider at the bottom changes it, see level.js
const root = document.documentElement, level = () => Number(root.dataset.level), levelled = [];
/** Runs now, and whenever another level is chosen. */
const atLevel = (run) => { levelled.push(run); run(level()); };
{
  const bar = $("#levels"), slider = $("#level"), names = all("span", bar).map((s) => s.textContent), parts = all("main > section"); let moving = null;
  const label = () => { slider.value = level(); slider.setAttribute("aria-valuetext", names[level() - 1]); };
  /** Another level, with the part that somebody is reading still in front of them. */
  function put(to) {
    const middle = innerHeight / 2, there = (p) => p.getClientRects().length > 0, box = (p) => p.getBoundingClientRect(), at = parts.findIndex((p) => there(p) && box(p).bottom > middle), was = scrollY > 60 && at >= 0 && box(parts[at]), far = was && (middle - was.top) / was.height, held = was && there(parts[at]) && parts[at];
    root.dataset.level = to; label(); for (const run of levelled) run(to);
    if (!was) return;
    const now = there(held) ? held : parts.slice(at).find(there) || parts.findLast(there), next = box(now);
    scrollTo({ top: scrollY + next.top + (now === held ? far * next.height - middle : -84), behavior: "instant" });
  }
  slider.addEventListener("input", () => {
    const to = Number(slider.value); if (to === level()) return;
    try { localStorage.setItem("detail", to); } catch { /* then until the page is closed */ }
    if (location.search) history.replaceState(null, "", location.pathname + location.hash);
    if (still || !document.startViewTransition) { put(to); return; }
    const mine = moving = document.startViewTransition(() => put(to)); mine.ready.catch(() => { /* the slider was already moved on */ }); mine.finished.finally(() => { if (moving === mine) moving = null; });
  });
  // While the page changes, the browser holds still pictures over it, and a press reaches only the page as a whole. One on the slider counts all the same
  let pulled = false;
  const follow = (event) => { const r = slider.getBoundingClientRect(), to = 1 + Math.round(Math.max(0, Math.min(1, (event.clientX - r.left) / r.width)) * 2); if (to !== Number(slider.value)) { slider.value = to; slider.dispatchEvent(new Event("input")); } };
  addEventListener("pointerdown", (event) => {
    if (!moving || event.target !== root) return; const r = slider.getBoundingClientRect(); moving.skipTransition();
    if (event.clientX >= r.left && event.clientX <= r.right && event.clientY >= r.top && event.clientY <= r.bottom) { pulled = true; follow(event); }
  });
  addEventListener("pointermove", (event) => { if (pulled) follow(event); }); for (const end of ["pointerup", "pointercancel"]) addEventListener(end, () => { pulled = false; });
  const away = () => bar.classList.toggle("away", scrollY > innerHeight * 0.35); addEventListener("scroll", away, { passive: true }); away(); label();
}

// ---------------------------------------------------------------- what somebody could ask, for people who never did
{
  const SAID = [
    ["What can I cook with eggs and an onion?", "An omelette with soft onions. Slice the onion and let it go golden in butter, slowly, for ten minutes. Whisk three eggs with a pinch of salt, pour them over, and fold it when the middle is just set. Old bread? Toast it and put the omelette on top."],
    ["Write a thank-you note to my neighbour", "Dear Anna,\n\nThank you for looking after the plants while we were away. We came home to flowers, which has never happened before.\n\nThere is cake on Saturday, and one piece has your name on it.\n\nShall I make it shorter, or a little more formal?"],
    ["What does this letter want from me?", "Take a photo of it, or drop the file in here. I will tell you in plain words what it says, what you have to do, and by when.\n\nI can misread things, so check the date and the amount yourself before you pay anything."],
    ["Explain fractions to my daughter", "Cut a pizza into four equal pieces. Eat one. You ate one of four, and that is written 1/4.\n\nNow cut another pizza into eight. Which piece is bigger, one of the four or one of the eight? The more pieces you cut, the smaller each one gets.\n\nWould you like a small quiz about it?"],
    ["Plan a rainy Sunday with the kids", "Morning: build a den from blankets, and have breakfast inside.\nMidday: everybody picks one topping, and you make one strange pizza.\nAfternoon: a treasure hunt with six clues. I can write them, if you tell me where the hiding places are.\nEvening: the film that the youngest one chooses."],
  ];
  const q = $("#askq"), a = $("#aska"), row = $("#asks"); let turn = 0;
  async function show(n) {
    const mine = ++turn, [ask, answer] = SAID[n]; [...row.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === n))); q.textContent = ask;
    if (still) { a.textContent = answer; return; }
    a.textContent = ""; a.setAttribute("aria-busy", "true"); await new Promise((ok) => setTimeout(ok, 420));
    for (const word of answer.split(/(?<=\s)/)) { if (mine !== turn) return; a.textContent += word; await new Promise((ok) => setTimeout(ok, 34)); }
    a.removeAttribute("aria-busy");
  }
  row.append(...SAID.map(([ask], n) => Object.assign(document.createElement("button"), { type: "button", textContent: ask, onclick: () => show(n) }))); [...row.children].forEach((b, i) => b.setAttribute("aria-pressed", String(!i)));
}

// ---------------------------------------------------------------- on a phone the download is of no use, but its address is
if (matchMedia("(pointer: coarse)").matches && !/Windows/.test(navigator.userAgent)) for (const link of all('a.button[href="/download"]')) {
  const small = link.classList.contains("small"), name = link.textContent = small ? "Send to my PC" : "Send the link to my PC"; link.href = "/";
  link.addEventListener("click", async (event) => {
    event.preventDefault(); const url = `${location.origin}/`;
    try { if (navigator.share) return await navigator.share({ title: "Curlicue", url }); await navigator.clipboard.writeText(url); link.textContent = "Link copied"; } catch (error) { if (error.name === "AbortError") return; link.textContent = location.host; }
    setTimeout(() => { link.textContent = name; }, 2500);
  });
}

// ---------------------------------------------------------------- the words nobody wants to learn
{
  const storm = $("#storm"), button = $("#find"), said = $("#found");
  const words = ["quantization", "n_gpu_layers", "KV cache", "context length", "speculative decoding", "GGUF", "flash attention", "batch size", "rope scaling", "top_p 0.95", "min_p", "MoE offload", "imatrix", "chat template", "--ubatch-size 512", "draft model", "tokens", "temperature", "ROCm or Vulkan?", "Q4_K_M", "mmproj", "repeat_penalty", "safetensors", "out of memory", "threads: 8?", "CUDA 12.8", "tensor split", "logits", "mlock", "embedding"];
  let seed = 7; const chance = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  words.forEach((word) => { const s = document.createElement("span"), size = 15 + chance() * 25; s.textContent = word; Object.assign(s.style, { fontSize: `clamp(12px, ${size / 13}vw, ${size}px)`, fontFamily: chance() > 0.45 ? "var(--mono)" : "", rotate: `${(chance() - 0.5) * 9}deg`, opacity: 0.45 + chance() * 0.55, transitionDelay: `${chance() * 0.35}s` }); s.dataset.turn = String((chance() - 0.5) * 160); s.dataset.side = String((chance() - 0.5) * 260); storm.append(s); });
  /** Each word where no other one is yet. Those that find no place stay away. */
  function scatter() {
    const w = storm.clientWidth, high = storm.clientHeight, taken = [[w / 2 - 170, high - 215, w / 2 + 170, high], [w / 2 - 310, high - 112, w / 2 + 310, high]]; let dice = 11; const roll = () => (dice = dice * 16807 % 2147483647) / 2147483647;
    for (const s of storm.children) { const sw = s.offsetWidth + 14, sh = s.offsetHeight + 4; s.hidden = true; for (let k = 0; k < 90; k++) { const x = roll() * (w - sw), y = roll() * (high - sh - 10); if (taken.some(([a, b, c, d]) => x < c && x + sw > a && y < d && y + sh > b)) continue; taken.push([x, y, x + sw, y + sh]); s.style.left = `${x}px`; s.style.top = `${y}px`; s.hidden = false; break; } }
  }
  let last = 0; new ResizeObserver(() => { if (storm.clientWidth === last) return; last = storm.clientWidth; for (const s of storm.children) s.hidden = false; scatter(); }).observe(storm);
  let gone = false;
  const label = () => {
    $("#easyname").textContent = gone ? "This is what it looks like here." : level() === 3 ? "You know these words. You still have better things to do." : "This is what running your own AI usually looks like.";
    said.textContent = gone ? "That's it. In the app, Curlicue looks at your computer, downloads a model that fits, and finds its fastest settings by itself. The words are still there for people who like them." : level() === 3 ? "Press it. The app does the search over settings, and shows you what it found." : "Press it. In the app it is one button too.";
  };
  atLevel(label);
  button.addEventListener("click", () => {
    gone = !gone; storm.classList.toggle("gone", gone); light?.swap($("#easy"), "curl", innerWidth < 900 ? [0, 0.02, 0.46, 0.95] : [0.08, 0.0, 0.92, 1.05], gone); label();
    for (const s of storm.children) s.style.transform = gone && !still ? `translate(${s.dataset.side}px, ${innerHeight * 0.75}px) rotate(${s.dataset.turn}deg)` : "";
    button.textContent = gone ? "Bring the words back" : "Find my best model";
  });
}

// ---------------------------------------------------------------- the race
{
  const hard = "Two trains leave at the same time, from towns that are 300 km apart, and travel towards each other. One goes at 70 km an hour, the other at 80. A bird flies back and forth between them at 120 km an hour until they meet. How far does the bird fly?\n\nIt looks as if you had to add up every flight of the bird, each one shorter than the last. You don't. Ask how long the bird is in the air instead.\n\nThe trains come closer by 70 + 80 = 150 km every hour. They start 300 km apart, so they meet after 300 / 150 = 2 hours.\n\nThe bird flies all that time, at 120 km an hour. So it flies 2 x 120 = 240 km.\n\nIs that possible? The bird is faster than both trains, so it can always reach the other one before they meet. Yes.\n\nThe bird flies 240 km.";
  const code = "def longest_streak(days):\n    \"\"\"The most days in a row on which something was done.\n    days: dates, in any order, some of them more than once.\"\"\"\n    best = now = 0\n    before = None\n    for day in sorted(set(days)):\n        if before and (day - before).days == 1:\n            now += 1\n        else:\n            now = 1\n        best = max(best, now)\n        before = day\n    return best\n\n\ndef test_longest_streak():\n    d = lambda n: date(2026, 3, n)\n    assert longest_streak([]) == 0\n    assert longest_streak([d(5)]) == 1\n    assert longest_streak([d(3), d(1), d(2)]) == 3\n    assert longest_streak([d(1), d(1), d(2)]) == 2\n    assert longest_streak([d(1), d(3), d(4)]) == 2\n";
  // MEASURED: tokens a second on a laptop with 16 GB of memory and no graphics card of its own, the same model before and after
  const races = {
    hard: { text: hard, before: 8.3, after: 22.5, says: ["8.3", "22.5"], times: "2.7 times", of: "as fast, on the average of eight hard tasks.", how: "A 27B model" },
    code: { text: code, code: true, before: 10.5, after: 27, says: ["10 to 11", "24 to 30"], times: "2.2 to 3 times", of: "as fast at writing code.", how: "A 12B model" },
    edit: { text: code.replaceAll("streak", "run"), code: true, before: 10.5, after: 42, says: ["10 to 11", "37 to 47"], times: "3.5 to 4 times", of: "as fast at changing code that is already there, because most of it can be guessed ahead.", how: "A 12B model" },
  };
  const lanes = all(".lane").map((node) => ({ node, pre: $("pre", node), now: $("[data-now]", node), speed: $("[data-speed]", node) })); let race = "hard", begun = 0, running = false, asked = 0;
  const pieces = (text) => text.match(/\s*[A-Za-z]{1,6}|\s*[a-z]+|\s*\d|\s*[^\sA-Za-z\d]|\s+/g) || [];                                                                   // about as long as real tokens
  function set(name) {
    race = name; const r = races[name]; for (const b of all("[data-race]")) b.setAttribute("aria-pressed", String(b.dataset.race === name));
    lanes.forEach((l, i) => { l.speed.textContent = r.says[i]; l.pre.classList.toggle("code", Boolean(r.code)); }); $("#times").textContent = r.times; $("#timesof").textContent = r.of;
    method(); start();
  }
  function method() {
    const r = races[race]; $("#timesof").textContent = level() === 1 ? "as fast. It is the same AI on the same laptop, with nothing bought." : r.of;
    $("#method").textContent = level() === 1 ? "Curlicue tries things out while you are away, and keeps what is quicker. The text appears at speeds that we measured, the words are an example, and your computer will give other numbers." : level() === 3 ? `Generation speed, replayed as measured. ${r.how}, the same file before and after, on a laptop with 16 GB of shared memory and integrated graphics. ${race === "hard" ? "The mean of eight hard tasks." : "The range over several tasks. How much guessing ahead brings depends on how predictable the text is."} The words are an example. Your hardware will give other numbers. We compare a model with itself before tuning, not with other apps.` : `The text appears at the speeds that we measured. ${r.how}, on a laptop with 16 GB of memory and no graphics card of its own. The words are an example. Your computer will give other numbers. We compare a model with itself before tuning, not with other apps.`;
  }
  atLevel((to) => { if (to === 1 && race !== "hard") set("hard"); else method(); });
  function start() {
    const r = races[race], parts = pieces(r.text), mine = ++asked, rates = [r.before, r.after]; begun = 0; running = true;
    const show = (l, n) => { const text = parts.slice(0, n).join(""); if (l.shown !== n) { l.shown = n; l.pre.textContent = text; l.pre.scrollTop = l.pre.scrollHeight; l.now.textContent = String((text.match(/\S+/g) || []).length); const over = n >= parts.length; if (over && !l.node.classList.contains("done") && !still) $("header p", l.node).lastChild.textContent = ` words, done in ${((performance.now() - begun) / 1000).toFixed(0)} seconds`; else if (!over) $("header p", l.node).lastChild.textContent = " words so far"; if (over && !l.node.classList.contains("done") && l === lanes[1] && !still) light?.burst(0.22); l.node.classList.toggle("done", over); } };
    if (still) { lanes.forEach((l) => show(l, parts.length)); return; }
    lanes.forEach((l) => show(l, 0));
    requestAnimationFrame(function step(time) { if (mine !== asked) return; begun ||= time; const at = (time - begun) / 1000; lanes.forEach((l, i) => show(l, Math.min(parts.length, Math.floor(at * rates[i])))); if (lanes.some((l) => l.shown < parts.length)) requestAnimationFrame(step); else running = false; });
  }
  for (const b of all("[data-race]")) b.addEventListener("click", () => set(b.dataset.race)); $("#again").addEventListener("click", start);
  set("hard"); if (!still) { asked++; near($(".race"), start, "-20% 0px"); }
}
for (const bar of all(".bar i")) { bar.style.setProperty("--w", still ? bar.dataset.w : 0); if (!still) near(bar, () => bar.style.setProperty("--w", bar.dataset.w), "-12% 0px"); }

// ---------------------------------------------------------------- a word in light. It is drawn here, and sent nowhere
{
  const part = $("#write"), field = $("#word"); let wait = 0;
  if (!light) part.remove(); else {
    $("#points").textContent = light.count.toLocaleString("en"); $("form", part).addEventListener("submit", (event) => { event.preventDefault(); field.blur(); });
    near(part, () => { if (!field.value) light.write(part, "hello"); }, "60% 0px");
    field.addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(() => light.write(part, field.value.trim() || "hello"), 160); }); let wide = innerWidth;
    addEventListener("resize", () => { if (innerWidth === wide) return; wide = innerWidth; clearTimeout(wait); wait = setTimeout(() => light.write(part, field.value.trim() || "hello"), 300); });
  }
}

// ---------------------------------------------------------------- pull the plug
{
  const talk = [["What can I make with eggs, rice and half a cabbage?", "Fried rice. Slice the cabbage thinly and fry it hot for three minutes, until the edges brown. Push it aside, scramble two eggs in the gap, then add cold rice, soy sauce and a little vinegar. Ten minutes, one pan."], ["Will you still answer without the internet?", "Yes. I run on your graphics card, and everything I know is in one file on your disk. I can't look up today's news without a connection, but I can keep talking all night."], ["Explain tides to a six-year-old.", "The Moon is so big that it pulls on the sea, like a very gentle magnet. The water piles up a little on that side. As the Earth turns, your beach moves into the pile, and then out again. That's the tide coming in and going out."]];
  const q = $("#q"), a = $("#a"), net = $("#net"), button = $("#pull"); let n = 0, seen = false, turn = 0;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  async function say(k) { const mine = ++turn; n = k % talk.length; const [ask, answer] = talk[n]; q.textContent = ask; a.textContent = ""; await wait(still ? 0 : 650); for (const word of answer.split(/(?<= )/)) { if (mine !== turn) return; while (!seen && !still) { await wait(300); if (mine !== turn) return; } a.textContent += word; if (!still) await wait(62); } if (still) return; await wait(4200); if (mine === turn) say(n + 1); }
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; document.body.classList.toggle("offline", seen && !cable.on); light?.flow(cable.on || !seen); }).observe($("#private"));
  const cable = plug($("#plug"), (on) => { net.textContent = on ? "Internet: on" : "Internet: off. It keeps answering."; net.className = `net ${on ? "on" : "off"}`; button.textContent = on ? "Unplug the internet" : "Plug it back in"; button.setAttribute("aria-pressed", String(!on)); document.body.classList.toggle("offline", !on); light?.flow(on); if (!on) light?.burst(0.12); if (!on && n !== 1) say(1); });
  button.addEventListener("click", () => cable.set(!cable.on)); say(0);
}

// ---------------------------------------------------------------- the pictures of the app
{
  const tilt = $(".tilt"), shots = all("[data-shot]"), steps = all("[data-step]"), show = $(".show");
  const watch = new IntersectionObserver((seen) => { for (const e of seen) if (e.isIntersecting) { for (const s of steps) s.classList.toggle("now", s === e.target); for (const s of shots) s.classList.toggle("now", s.dataset.shot === e.target.dataset.step); } }, { rootMargin: "-48% 0px -48% 0px" }); steps.forEach((s) => watch.observe(s)); steps[0].classList.add("now");
  if (!still) addEventListener("scroll", () => { const b = show.getBoundingClientRect(), v = Math.max(0, Math.min(1, -b.top / (b.height - innerHeight || 1))); tilt.style.setProperty("--ry", `${11 - 9 * Math.sin(v * Math.PI)}deg`); tilt.style.setProperty("--rx", `${4 - 8 * v}deg`); }, { passive: true });
}

// ---------------------------------------------------------------- real toys, fetched when somebody comes near
near($("#toys"), async () => {
  const canvas = $("#toy"), hint = $("#toyhint"), tabs = $("#toytabs");
  try {
    const [{ TOYS }, { listen, seat }, { sound, useContext }] = await Promise.all([import("/js/toys.js"), import("/js/toybox.js"), import("/js/sound.js")]); sound(false);
    const loud = $("#loud"), drop = $("#drop"); let wanted = true, speaker = null, lastX = 0;
    const pen = canvas.getContext("2d"), names = ["rings", "water", "slice", "race", "swirl", "sandtetris"].filter((n) => TOYS[n]); let chosen = "", toy = null, mouse = null, last = 0, begun = 0, seen = false, slow = 0, sharp = Math.min(devicePixelRatio || 1, 2);
    const coarse = matchMedia("(pointer: coarse)").matches, words = (text) => (coarse ? text.replace(/\bClick\b/g, "Tap").replace(/\bclick\b/g, "tap").replace(/your mouse|the mouse/g, "your finger") : text);
    // A finger has no right button: what that does gets a button of its own
    const THUMB = { sandtetris: ["Drop", "Tap a board to play your own game. Slide to move the piece, tap to turn it."], water: ["Shake", "Push it with your finger, hold to suck it up, tap to splash."] };
    const chair = seat();
    const show = (name) => { chosen = name; toy = null; chair.fresh(); begun = performance.now(); const thumb = coarse && THUMB[name]; hint.textContent = thumb ? thumb[1] : words(TOYS[name].hint); drop.hidden = !thumb; if (thumb) drop.textContent = thumb[0]; for (const b of tabs.children) b.setAttribute("aria-pressed", String(b.dataset.toy === name)); };
    tabs.replaceChildren(...names.map((name) => Object.assign(document.createElement("button"), { type: "button", textContent: TOYS[name].name, onclick: () => show(name) }))); [...tabs.children].forEach((b, i) => { b.dataset.toy = names[i]; });
    const place = (e) => { const b = canvas.getBoundingClientRect(); return { x: (e.clientX - b.left - b.width / 2) / chair.size, y: (e.clientY - b.top - b.height / 2) / chair.size }; };
    listen(canvas, place, (m) => { mouse = m; if (m) lastX = m.x; }, () => toy, () => chair.touch()); canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    if (coarse) { canvas.style.touchAction = "pan-y"; canvas.addEventListener("click", () => { canvas.style.touchAction = "none"; }); }           // on a phone the page scrolls over the toy until it is tapped
    // A browser lets a page sound only after a click or a tap somewhere on it, so the first one switches it on. Out of sight it is quiet
    const hear = () => sound(Boolean(wanted && speaker && seen && !document.hidden));
    const wake = () => { if (!wanted) return; if (!speaker) { speaker = new AudioContext(); useContext(speaker); } if (speaker.state !== "running" && seen) speaker.resume(); hear(); };
    for (const kind of ["pointerup", "click", "keydown"]) document.addEventListener(kind, wake);
    loud.onclick = () => { wanted = !wanted; loud.textContent = wanted ? "Sound on" : "Sound off"; loud.setAttribute("aria-pressed", String(wanted)); hear(); };
    drop.onclick = () => toy?.second?.(lastX, 0);
    function frame(time) {
      if (!seen || document.hidden) { last = 0; return; } requestAnimationFrame(frame);
      if (last && time - last < 7) return; if (last && time - last > 30) { if (++slow > 60 && sharp > 1) { sharp = 1; slow = 0; } } const dt = Math.max(0.001, Math.min(0.034, (time - last) / 1000)); last = time; const cw = canvas.clientWidth, ch = canvas.clientHeight; if (cw < 50) return;
      if (canvas.width !== Math.round(cw * sharp) || canvas.height !== Math.round(ch * sharp)) { canvas.width = Math.round(cw * sharp); canvas.height = Math.round(ch * sharp); } if (chair.stale(cw, ch) || !toy) toy = TOYS[chosen].make(cw, ch);
      chair.ready(pen, sharp, cw, ch); toy.frame(pen, dt, { time, shape: 0.5 - 0.5 * Math.cos(Math.min((time - begun) / 5000, 3.14159 + Math.max(0, (time - begun) / 5000 - 4.5))), mouse }); pen.restore();
    }
    show(names[0]); new IntersectionObserver(([e]) => { const was = seen; seen = e.isIntersecting; hear(); if (!seen && coarse) canvas.style.touchAction = "pan-y"; if (seen && !was) requestAnimationFrame(frame); }).observe(canvas); document.addEventListener("visibilitychange", () => { hear(); if (!document.hidden && seen) requestAnimationFrame(frame); });
  } catch (error) { console.warn(error); hint.textContent = "The toys did not load here. They are in the app."; }
}, "900px");

// ---------------------------------------------------------------- is my PC good enough
{
  const gb = $("#gb"), fits = $("#fits"), out = $("#gbout"), guess = $("#guess"), steps = [
    ["None", "It works, slowly. A laptop shares the computer's memory: with 16 GB, count on about 9 GB for a model."], ["4 to 6 GB", "A small, quick model for short questions."], ["8 to 12 GB", "A good all-rounder for chat, writing and pictures you show it."], ["16 GB", "A bigger one that is still quick, or a strong one for code."], ["24 GB", "Big, recent models, with room for long conversations."], ["32 GB and more", "Big, recent models, with room for long conversations and to spare."]];
  const set = () => { const [name, says] = steps[gb.value]; out.textContent = name; gb.setAttribute("aria-valuetext", name); fits.textContent = says; light?.rush([0.6, 2, 4, 7, 11, 16][gb.value]); }; gb.addEventListener("input", set); set();
  // The usual amount of memory of a card with that name. The ones in laptops have less
  const cards = [[/RTX (5090)/, 5], [/RTX (4090|3090)|RX (7900 XTX)/, 4], [/RTX (5080|5070 Ti|4080)|RX (9070|7800 XT|6800|6900|6950|7900 GRE)/, 3], [/RTX (5070|4070|3080|3060)\b|RX (7700 XT|6700 XT|6750)|Arc.{0,8}B580/, 2], [/RTX (4060|3070|2080|2070|3050)|RX (7600|6600|6650)|GTX 1080/, 2], [/RTX 2060|GTX (1660|1060|1650|1070)/, 1], [/Intel.*(UHD|Iris|HD Graphics|Arc.{0,8}(Graphics|1[34]0[VT]))|Radeon.*(Graphics|7[68]0M|8[89]0M)|Vega/, 0]];
  try {
    const gl = document.createElement("canvas").getContext("webgl"), about = gl?.getExtension("WEBGL_debug_renderer_info"), raw = about ? String(gl.getParameter(about.UNMASKED_RENDERER_WEBGL)) : "", found = cards.find(([sign]) => sign.test(raw));
    const name = raw.replace(/^ANGLE \([^,]*, /, "").replace(/ \(0x.*| Direct3D.*| \(TM\)|\(TM\)|\(R\)/g, "").replace(/^(NVIDIA|AMD|Intel) /, "").trim().slice(0, 44);
    if (found && /Windows/.test(navigator.userAgent)) { gb.value = /Laptop/.test(raw) && found[1] > 2 ? found[1] - 1 : found[1]; set(); atLevel((to) => { guess.textContent = to === 1 ? (found[1] ? "It looks like it. This computer has what it takes." : "Yes, it will run. On a computer like this one the answers come a little slower.") : found[1] ? `This looks like a ${name}. Yes, that will do nicely.` : `This looks like ${name}, which shares your computer's memory. It works, with smaller models.`; }); }
    else if (!/Windows/.test(navigator.userAgent)) atLevel((to) => { guess.textContent = to === 1 ? "Curlicue needs a Windows PC. This device is something else, but most PCs at home will do." : "Curlicue needs a Windows PC. Move the slider to see what yours could run."; });
    else atLevel((to) => { guess.textContent = to === 1 ? "Probably. Most PCs from the last years will do." : "Probably. It depends on the memory of your graphics card."; });
  } catch { /* then the slider alone */ }
}

// ---------------------------------------------------------------- what the server sees: really locked, here in the browser
if (crypto.subtle) {
  const field = $("#secret"), middle = $("#sealedtext"), opened = $("#opened"), note = $("#sealednote"), first = note.textContent, LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const key = crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]); let round = 0, sealed = "", drawing = 0;
  const bytes = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
  /** Every letter turns over a few times before it stands, from left to right. */
  function show(text, hit = -1) {
    while (middle.children.length > text.length) middle.lastChild.remove();
    while (middle.children.length < text.length) { const at = middle.children.length, b = document.createElement("button"); b.type = "button"; b.tabIndex = at ? -1 : 0; b.addEventListener("click", () => change(at)); middle.append(b); }
    const start = performance.now(); cancelAnimationFrame(drawing);
    const step = (now) => {
      let busy = false;
      [...middle.children].forEach((b, i) => { const done = still || hit >= 0 || now - start > 120 + i * 5; busy ||= !done; const c = done ? text[i] : LETTERS[Math.floor(Math.random() * 64)]; if (b.textContent !== c) b.textContent = c; b.classList.toggle("hit", i === hit); });
      if (busy) drawing = requestAnimationFrame(step);
    };
    step(start);
  }
  async function open(text) {
    const mine = round, data = bytes(text); let words = null;
    try { words = new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: data.subarray(0, 12) }, await key, data.subarray(12))); } catch { /* it was changed on the way */ }
    if (mine !== round) return;
    opened.classList.toggle("bad", words === null); opened.textContent = words === null ? "Somebody changed this on the way. Thrown away." : words.trimEnd() || "\u2026";
    note.textContent = words === null ? "One letter was enough. Your PC notices, and does not even show it. Type on to send a new one." : first;
  }
  /** Filled up to 60 letters, so that every message here is about as long as the others. */
  async function seal() {
    const mine = ++round, iv = crypto.getRandomValues(new Uint8Array(12)), locked = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv }, await key, new TextEncoder().encode(field.value.padEnd(60))));
    if (mine !== round) return;
    sealed = btoa(String.fromCharCode(...iv, ...locked)); show(sealed); open(sealed);
  }
  function change(at) {
    if (sealed[at] === "=" || !sealed) return;
    round++; const other = LETTERS[(LETTERS.indexOf(sealed[at]) + 32) % 64], text = sealed.slice(0, at) + other + sealed.slice(at + 1); show(text, at); open(text);
  }
  middle.addEventListener("keydown", (event) => { const go = { ArrowRight: 1, ArrowLeft: -1 }[event.key], next = go && middle.children[[...middle.children].indexOf(event.target) + go]; if (next) { event.preventDefault(); next.focus(); } });
  field.addEventListener("input", seal); near($("#sealed"), seal);
}

// ---------------------------------------------------------------- copy twice, here with the keys of whoever looks
{
  const letter = $("#letter"), answer = $("#answer"), wishes = $("#wishes"), card = $("#asked"), keys = $("#twice"), caps = all("kbd", keys), mail = letter.textContent;
  // What a 4B model answered to the same words that the app sends
  const SAID = {
    "Fix the writing": "Hi Sarah, sorry for the late reply, I was really busy this week. The meeting on Thursday doesn't work for me because I'm at the dentist. Could we do Friday instead? Also, can you send me the numbers from last month again? I can't find them anymore.",
    "Make it shorter": "Hi Sarah, sorry for the late reply. Thursday doesn't work as I'm at the dentist; can we meet Friday instead? Also, please resend last month's numbers. Thanks!",
    "Make it friendlier": "Hi Sarah,\n\nSo sorry for the late reply; I've been really swamped this week.\n\nThursday just won't work for me since I'm at the dentist, but would Friday be okay instead?\n\nAlso, could you please send me last month's numbers again? I can't seem to find them anywhere.\n\nThanks so much!",
  };
  /** Each letter in a box of its own, but a word stays together at the end of a line. */
  const letters = (node, text) => { node.replaceChildren(...text.split(/(?<=\s)(?!\s)/).map((word) => { if (/\n/.test(word)) { const b = document.createDocumentFragment(); b.append(box(word.trimEnd()), document.createElement("br"), Object.assign(document.createElement("i"), { className: "gap" })); return b; } return box(word); })); return all(".word > span", node); };
  const box = (word) => { const w = Object.assign(document.createElement("span"), { className: "word" }); w.append(...[...word].map((c) => Object.assign(document.createElement("span"), { textContent: c }))); return w; };
  /** Which letters of the old text go on in the new one: the longest row that both have. */
  function pairs(a, b) {
    const wide = b.length + 1, best = new Uint16Array((a.length + 1) * wide), found = [];
    for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) best[i * wide + j] = a[i].toLowerCase() === b[j].toLowerCase() ? best[(i + 1) * wide + j + 1] + 1 : Math.max(best[(i + 1) * wide + j], best[i * wide + j + 1]);
    for (let i = 0, j = 0; i < a.length && j < b.length;) { if (a[i].toLowerCase() === b[j].toLowerCase()) found.push([i++, j++]); else if (best[(i + 1) * wide + j] >= best[i * wide + j + 1]) i++; else j++; }
    return found;
  }
  const spot = (span) => span.getBoundingClientRect(), ease = "cubic-bezier(.3, .9, .25, 1)";
  /** The letters fly from one text into the next. New ones appear, and those that are not needed fall away. */
  function fly(from, to, text, stay) {
    const old = from.map((s) => [s.textContent, spot(s)]), next = letters(to, text); $("#answersaid").textContent = text; if (still) return;
    const home = to.getBoundingClientRect(), both = pairs(old.map(([c]) => c), next.map((s) => s.textContent)), went = new Set(both.map(([i]) => i)), came = new Map(both.map(([i, j]) => [j, i]));
    next.forEach((s, j) => {
      if (!came.has(j)) return s.animate([{ opacity: 0, transform: "scale(.2)", color: "#fff" }, { opacity: 1, transform: "none" }], { duration: 420, delay: 520 + j * 1.6, easing: ease, fill: "backwards" });
      const [, was] = old[came.get(j)], now = spot(s), x = was.left - now.left, y = was.top - now.top; if (Math.abs(x) + Math.abs(y) < 1) return;
      s.animate([{ transform: `translate(${x}px, ${y}px)` }, { transform: `translate(${x * 0.5}px, ${y * 0.5 - Math.min(90, Math.abs(x) * 0.16)}px) rotate(${(j % 7 - 3) * 9}deg)`, offset: 0.5 }, { transform: "none" }], { duration: 760, delay: stay ? j * 2.2 : j * 1.2, easing: "cubic-bezier(.45, 0, .2, 1)", fill: "backwards" });
    });
    if (!stay) old.forEach(([c, was], i) => { if (went.has(i) || !c.trim()) return; const g = Object.assign(document.createElement("span"), { className: "ghost", textContent: c }); g.style.left = `${was.left - home.left}px`; g.style.top = `${was.top - home.top}px`; to.append(g); g.animate([{ opacity: 1, color: "#d9876c" }, { opacity: 0, transform: `translate(${(i % 5 - 2) * 9}px, 70px) rotate(${(i % 9 - 4) * 14}deg)`, color: "#d9876c" }], { duration: 640, easing: "ease-in", fill: "forwards" }).onfinish = () => g.remove(); });
  }
  let there = false;
  const press = (cap, down) => cap.classList.toggle("down", down), wait = (ms) => new Promise((ok) => setTimeout(ok, still ? 0 : ms));
  function bring() {
    letter.classList.add("marked"); card.classList.add("on"); fly(letters(letter, mail), answer, mail, true); there = true;
    wishes.replaceChildren(...Object.entries(SAID).map(([name, text]) => { const b = Object.assign(document.createElement("button"), { type: "button", textContent: name }); b.setAttribute("aria-pressed", "false"); b.addEventListener("click", () => { for (const o of wishes.children) o.setAttribute("aria-pressed", String(o === b)); fly(all(".word > span", answer), answer, text, false); }); return b; }));
    wishes.hidden = false; if (!still) [...wishes.children].forEach((b, i) => b.animate([{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "none" }], { duration: 420, delay: 900 + i * 90, easing: ease, fill: "backwards" }));
  }
  let busy = false;
  keys.addEventListener("click", async () => { if (busy) return; busy = true; letter.classList.remove("marked"); press(caps[0], true); await wait(170); press(caps[1], true); await wait(110); press(caps[1], false); await wait(90); press(caps[2], true); await wait(110); press(caps[2], false); press(caps[0], false); bring(); busy = false; });
  // the real keys, while the desk is in sight
  let seen = false, last = 0; new IntersectionObserver((e) => { seen = e.at(-1).isIntersecting; }, { threshold: 0.4 }).observe($(".desk"));
  addEventListener("keydown", (event) => { if (!seen || event.repeat) return; if (event.key === "Control") press(caps[0], true); if (!event.ctrlKey || event.key.toLowerCase() !== "c") return; const again = event.timeStamp - last < 600; press(caps[again ? 2 : 1], true); last = again ? 0 : event.timeStamp; if (again) bring(); });
  addEventListener("keyup", (event) => { if (event.key === "Control") caps.forEach((c) => press(c, false)); else if (event.key.toLowerCase() === "c") { press(caps[1], false); press(caps[2], false); } }); addEventListener("blur", () => caps.forEach((c) => press(c, false)));
}

// ---------------------------------------------------------------- the film
{
  const film = $("#film"), video = $("video", film);
  $("#watch").addEventListener("click", (event) => { event.preventDefault(); film.showModal(); video.play().catch(() => { /* then the button of the player does it */ }); });
  film.addEventListener("close", () => video.pause()); film.addEventListener("click", (event) => { if (event.target === film) film.close(); });
}
