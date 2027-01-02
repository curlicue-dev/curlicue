// The Other section: music from a description, and 3D models from a picture. What they need is fetched here, when somebody wants it.
import { h, icon, onFrame, toast } from "./util.js";
import { get, on, post, state } from "./state.js";
import { roomBar } from "./private.js";
import { waiting } from "./waiting.js";
import { swap } from "./motion.js";
import { trouble } from "./trouble.js";
import { line } from "./running.js";
import { solid } from "./solid.js";

const SIDES = {
  music: { name: "Music", title: "What should it sound like?", go: "Make the music", sign: "music",
    what: "Describe a song, write the words if you want it sung, and a music model on this PC plays it to you.", why: "a music program and its model" },
  solid: { name: "3D model", title: "What should become 3D?", go: "Make it 3D", sign: "box",
    what: "Choose a picture of one thing, such as a chair, a toy or an animal. A model on this PC works out the other sides, and you can turn it, print it or use it in a game.", why: "a 3D program and its model" },
};
const IDEAS = ["Calm piano and soft rain, slow, for reading", "Happy ukulele pop with hand claps, a woman sings", "Dark synthwave, driving bass, no singing", "Acoustic folk, warm male voice, campfire"];
const LEVELS = { quick: ["Quick", "Good for small things and for trying out"], fine: ["Fine", "More detail, and several times the wait"] };
const wait = waiting(); wait.node.dataset.id = "wait";
let side = "music", view = null, words = "", song = "", sung = false, seconds = 0, level = "", picture = "", shown = "", arrived = "", draw = null, asked = 0, load = { doing: null, problem: "" }, opened = null, asking = false;

const long = (s) => (s >= 60 ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")} min` : `${Math.round(s)} s`);
const address = (t, what = "") => `/api/other-${what || "file"}?name=${encodeURIComponent(t.name)}`;
/** The name that a copy gets: what was asked for, so that it can be found again. */
const called = (t) => `${(t.prompt || SIDES[t.kind].name).replace(/[^\p{L}\p{N} ,'-]/gu, "").trim().slice(0, 60) || SIDES[t.kind].name}${t.name.slice(t.name.lastIndexOf("."))}`;

async function fetchAll() {
  const turn = ++asked, busy = view?.working, newest = view?.things[0]?.name; let next;
  try { next = await get("other"); } catch { return; }
  if (turn !== asked) return;
  // asking: a quick one can be ready before this page ever saw it at work
  view = next; if ((busy || asking) && view.things[0] && view.things[0].name !== newest) { asking = false; shown = arrived = view.things[0].name; side = view.things[0].kind; }
  draw?.();
}
const redraw = onFrame(() => draw?.());
on("warm", () => { if (!view) fetchAll(); });
on("other", (message) => { if (message.changed) return fetchAll(); if (view) { if (message.status) view.status = message.status; if (message.meter) view.meter = message.meter; } return redraw(); });
on("makers", (message) => { const was = load.doing?.kind; load = message; if (was && !load.doing) fetchAll().then(() => { if (view?.makers.find((m) => m.key === was)?.ready) toast(`${SIDES[was].name} is ready to use.`); }); redraw(); });

/** A picture of any size becomes a PNG of at most 1024 dots. What was see-through stays so: then nothing has to be cut out. */
async function take(source) {
  try {
    const image = new Image(); image.src = typeof source === "string" ? source : URL.createObjectURL(source); await image.decode(); const by = Math.min(1, 1024 / Math.max(image.naturalWidth, image.naturalHeight)), c = document.createElement("canvas"); c.width = Math.max(1, Math.round(image.naturalWidth * by)); c.height = Math.max(1, Math.round(image.naturalHeight * by));
    const pen = c.getContext("2d"); pen.imageSmoothingQuality = "high"; pen.drawImage(image, 0, 0, c.width, c.height); picture = c.toDataURL("image/png"); if (typeof source !== "string") URL.revokeObjectURL(image.src);
  } catch { toast("That picture cannot be opened."); }
  draw?.();
}
/** Another section hands over a picture, to make it 3D. */
export function shape(from) { side = "solid"; shown = ""; take(from); }

export function otherRoom() {
  const bar = roomBar(), aside = h("div", { class: "slot-list" }), heading = h("h1", {}), switcher = h("div", { class: "modes" }), box = h("div", { class: "composer" }), now = h("section", { class: "easel-now" }), shelf = h("section", { class: "other-shelf", "aria-label": "What you made" }), queue = line("other");
  const text = h("textarea", { rows: 2, value: words, placeholder: "The style, the instruments, the mood, how fast, who sings…", "aria-label": "What the music is like", oninput: () => { words = text.value; } });
  const lines = h("textarea", { rows: 7, value: song, class: "song", placeholder: "[verse]\nThe words of the first verse…\n\n[chorus]\nThe words of the chorus…", "aria-label": "The words to sing", oninput: () => { song = lines.value; } });
  const chooser = h("input", { type: "file", accept: "image/*", hidden: true, onchange: () => { if (chooser.files[0]) take(chooser.files[0]); chooser.value = ""; } });
  const segments = (label, options, value, set) => h("div", { class: "segments", role: "group", "aria-label": label }, options.map(([key, name, about]) => h("button", { title: about, "aria-pressed": String(key === value), onclick: () => { set(key); draw(); } }, name)));
  const maker = () => view?.makers.find((m) => m.key === side);
  const make = async () => {
    if (side === "music" && words.trim().length < 3) { text.focus(); return toast("Say what the music is like first."); } if (side === "solid" && !picture) return toast("Choose a picture first.");
    const before = shown; asking = true; if (!view.working) shown = "";
    const done = await post("other-make", side === "music" ? { kind: side, prompt: words, lyrics: sung ? song : "", seconds: seconds || maker().lengths[0], wait: true } : { kind: side, picture, level: level || maker().levels[0], wait: true });
    if (!done) { asking = false; shown ||= before; draw(); return undefined; } if (done.queued) { asking = false; toast("It waits for its turn."); } else scroll.scrollTop = 0; return fetchAll();
  };
  text.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); make(); } });
  async function drop(t) { if (!await post("other-delete", { names: [t.name] })) return; if (shown === t.name) shown = ""; fetchAll(); toast("Deleted.", async () => { if (await post("other-restore", { names: [t.name] })) fetchAll(); }); }
  const details = (t) => h("p", { class: "faint small" }, [t.seconds_long && `${long(t.seconds_long)} long`, t.seconds && `made in ${long(t.seconds)}`, t.level && LEVELS[t.level]?.[0].toLowerCase(), `${t.mb} MB`].filter(Boolean).join(" · "));
  const buttons = (t) => h("div", { class: "row wrap" }, h("a", { class: "button", href: address(t), download: called(t) }, icon("save"), "Save a copy"),
    h("button", { onclick: () => { side = t.kind; if (t.kind === "music") { text.value = words = t.prompt || ""; lines.value = song = t.lyrics || ""; sung = Boolean(t.lyrics); seconds = t.seconds_long || 0; } else take(address(t, "picture")); scroll.scrollTop = 0; draw(); } }, icon("again"), t.kind === "music" ? "Use the words again" : "Use the picture again"), h("button", { class: "quiet", onclick: () => drop(t) }, icon("bin"), "Delete"));
  /** The one in front: a song plays, a 3D model turns. */
  function front(t) {
    if (t.kind === "music") return h("div", { class: "other-front", "data-id": `thing ${t.name}` }, h("audio", { src: address(t), controls: true, preload: "metadata", "aria-label": t.prompt || "Music" }), t.prompt && h("p", { class: "caption" }, t.prompt), t.lyrics && h("details", {}, h("summary", { class: "small muted" }, "The words"), h("p", { class: "sung" }, t.lyrics)), buttons(t), details(t));
    if (opened?.name !== t.name || opened.it.now().ended) { opened?.it.done(); opened = { name: t.name, it: solid(address(t)) }; }
    return h("div", { class: "other-front", "data-id": `thing ${t.name}` }, opened.it.node, h("p", { class: "faint small" }, "Drag to turn it, scroll to come nearer, double click to put it back. The file is a GLB: games, browsers, Blender and the 3D Viewer of Windows open it."), buttons(t), details(t));
  }
  function fetching(m) {
    const s = SIDES[side], mine = load.doing?.kind === side;
    return [h("p", {}, s.what), h("p", { class: "muted small" }, `That needs ${s.why}. They are fetched once, from GitHub and Hugging Face. After that nothing leaves this PC.${m.licence ? ` Licences: ${m.licence}.` : ""}`), m.fits && h("div", { class: "line small" }, icon("alert"), m.fits),
      load.problem && !load.doing && h("div", { class: "line warn small", role: "alert" }, icon("alert"), load.problem),
      mine ? [h("div", { class: "bar", role: "progressbar", "aria-label": load.doing.doing, "aria-valuenow": Math.round(load.doing.part * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": load.doing.part } }, h("i")), h("div", { class: "row" }, h("span", { class: "grow small faint num" }, `${load.doing.doing || "Downloading"}${load.doing.left ? `, about ${long(load.doing.left)} left` : ""}. You can go on with something else. After a break it goes on where it was.`), h("button", { class: "small", onclick: () => post("makers", { do: "stop" }) }, icon("stop"), "Stop"))]
        : h("div", { class: "row" }, h("button", { class: "main", disabled: Boolean(load.doing), onclick: () => post("makers", { do: "get", kind: side }) }, icon("down"), load.doing ? "Another download is running" : `Get it, ${m.gb} GB`))].flat().filter(Boolean);
  }
  let boxKey = "", nowKey = "", shelfKey = "", asideKey = "";
  draw = () => {
    if (!room.isConnected && boxKey) return; if (!view) return; const m = maker(), s = SIDES[side], busy = view.working || view.queued.length, mine = view.things.filter((t) => t.kind === side), at = mine.find((t) => t.name === shown);
    const key = JSON.stringify([side, m, busy, view.working, sung, seconds, level, picture.length, picture.slice(-40), m.ready ? 0 : load, state.private]);
    if (key !== boxKey) {
      boxKey = key; heading.textContent = s.title; switcher.replaceChildren(segments("What to make", Object.entries(SIDES).map(([k, v]) => [k, v.name]), side, (v) => { side = v; shown = ""; }));
      const go = h("div", { class: "row make-row" }, view.working && h("button", { class: "danger", onclick: () => post("other-stop") }, icon("stop"), "Stop"), h("button", { class: "main", title: view.working ? "It begins by itself when the one before is ready" : null, onclick: make }, icon(busy ? "clock" : "spark"), busy ? "Queue it" : s.go));
      box.replaceChildren(...(!m.ready ? [h("div", { class: "other-get" }, fetching(m))] : side === "music" ? [text, sung && lines, h("div", { class: "row wrap" }, segments("Singing", [[false, "No words", "The model plays, or sings what it likes"], [true, "My words", "You write what is sung"]], sung, (v) => { sung = v; }), segments("Length", m.lengths.map((n) => [n, long(n).replace(":00 min", " min")]), seconds || m.lengths[0], (v) => { seconds = v; }), h("span", { class: "grow" }), go)]
        : [chooser, picture ? h("div", { class: "start-board" }, h("div", { class: "start-canvas" }, h("img", { src: picture, alt: "The picture that becomes 3D" }))) : h("button", { class: "start-drop", onclick: () => chooser.click() }, icon("image"), h("b", {}, "Choose a picture"), h("span", { class: "small muted" }, "or drop or paste one here. Best is one whole thing, with nothing in front of it")),
          h("div", { class: "row wrap" }, picture && h("button", { class: "small", onclick: () => chooser.click() }, "Another picture"), m.levels.length > 1 && segments("Detail", m.levels.map((k) => [k, ...LEVELS[k]]), level || m.levels[0], (v) => { level = v; }), h("span", { class: "grow" }), go)]).filter(Boolean));
    }
    if (view.working) wait.update(`${view.now.begun}`, { ...view.meter, title: view.status || "Starting" });
    const key2 = JSON.stringify([view.problem, view.working, at?.name, mine.length > 0, side, m.ready]);
    if (key2 !== nowKey) { nowKey = key2; swap(now, [view.problem && h("div", { "data-id": "problem" }, trouble({ note: view.problem, help: ["again"], ...view.trouble }, m.ready ? make : null)), view.working && wait.node, at && front(at), m.ready && !mine.length && !view.working && !view.problem && side === "music" && h("div", { class: "wishes", "data-id": "wishes" }, IDEAS.map((idea) => h("button", { class: "chip", onclick: () => { text.value = words = idea; text.focus(); } }, idea)))].filter(Boolean)); if (at?.name === arrived) arrived = ""; if (at?.kind !== "solid") { opened?.it.done(); opened = null; } }
    const key3 = JSON.stringify([mine.map((t) => t.name), shown]);
    if (key3 !== shelfKey) { shelfKey = key3; swap(shelf, mine.map((t) => h("button", { class: "other-one", "data-id": t.name, title: t.prompt || s.name, "aria-pressed": String(t.name === shown), onclick: () => { shown = t.name; scroll.scrollTop = 0; draw(); } }, t.kind === "solid" && t.picture ? h("img", { src: address(t, "picture"), alt: "", loading: "lazy" }) : h("span", { class: "other-sign" }, icon(s.sign)), h("span", { class: "clip" }, t.prompt || s.name), h("span", { class: "faint small" }, t.seconds_long ? long(t.seconds_long) : `${t.mb} MB`)))); }
    const key4 = JSON.stringify(view.things.map((t) => t.prompt));
    if (key4 !== asideKey) { asideKey = key4; const said = [...new Set(view.things.map((t) => t.prompt).filter(Boolean))].slice(0, 30); aside.replaceChildren(h("h2", { class: "slot-title" }, "Used before"), ...(said.length ? said.map((p) => h("button", { class: "slot-row", title: p, onclick: () => { side = "music"; text.value = words = p; draw(); text.focus(); } }, h("span", { class: "clip" }, p))) : [h("p", { class: "faint small" }, "Descriptions you used will be here, to use again.")])); }
  };
  const secret = state.private && h("div", { class: "line small" }, icon("eyeoff"), "Private mode is for Chat and Image. What you make here is saved on this PC.");
  const scroll = h("div", { class: "easel-scroll" }, h("div", { class: "easel-inner" }, heading, switcher, secret || "", box, queue, now), shelf), room = h("section", { class: "easel-room other-room" }, bar, scroll);
  const file = (list) => [...list].find((f) => f.type.startsWith("image/"));
  room.addEventListener("dragover", (event) => { if ([...event.dataTransfer.types].includes("Files")) event.preventDefault(); });
  room.addEventListener("drop", (event) => { const f = file(event.dataTransfer.files); if (f) { event.preventDefault(); side = "solid"; take(f); } });
  room.addEventListener("paste", (event) => { const f = file(event.clipboardData.files); if (f) { event.preventDefault(); side = "solid"; take(f); } });
  opened?.it.done(); opened = null; draw(); fetchAll(); post("makers", { do: "look" }).then((found) => { if (found) { load = { doing: found.doing, problem: found.problem }; draw(); } });
  return Object.assign(room, { side: aside });
}
