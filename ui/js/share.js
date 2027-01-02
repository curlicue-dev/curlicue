// A chip that shares the computer's memory may use only a part of it. Where the maker lets you raise that, this says so and shows how.
import { h, icon, size, toast } from "./util.js";
import { get, post, simple, state } from "./state.js";
import { showSheet } from "./sheets.js";

let open = false, seen, asked, blind = null;                                                 // what the computer could gain, or null. Undefined: nobody has looked yet
export const lookAtShare = () => asked ||= get("share").then((found) => { seen = found.advice; }, () => { seen = null; });
export const lookForChip = () => get("share", { blind: 1 }).then((found) => { blind = found.blind; }, () => { /* then nothing is said */ });
/** No graphics chip to be found: the processor does everything, and somebody has to say why it is so slow. */
export const blindBanner = () => blind && h("div", { class: "banner warn" }, icon("alert"), h("div", { class: "grow" }, h("b", {}, "Models run on the processor, which is slow."), h("div", { class: "small" }, `Curlicue finds no graphics chip that it can use. ${blind.maker ? `Mostly a new driver from ${blind.maker} helps.` : "Mostly the driver is missing. Look in Windows Update, under Advanced options, Optional updates."} Then restart the computer.`)),
  blind.page && h("a", { class: "button", href: blind.page, target: "_blank", rel: "noreferrer" }, "Get the driver"));

const mb = (n) => size(n * 2 ** 20), NS = "http://www.w3.org/2000/svg";
const s = (tag, set = {}, ...inside) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(set)) e.setAttribute(k, v); e.append(...inside.flat(Infinity).filter(Boolean)); return e; };
const text = (x, y, words, cls = "", more = {}) => s("text", { x, y, class: cls, ...more }, words);
const press = (x, y, number) => s("g", { class: "here" }, s("circle", { cx: x, cy: y, r: 11 }), text(x, y + 4.5, String(number), "", { "text-anchor": "middle" }));
/** A drawn window: a simple picture of what you will see, with numbers where to press. */
const drawing = (about, ...inside) => s("svg", { viewBox: "0 0 420 210", class: "how-picture", role: "img", "aria-label": about }, s("rect", { x: 1, y: 1, width: 418, height: 208, rx: 9, class: "frame" }), ...inside);
const slider = (y, part) => [s("rect", { x: 138, y, width: 250, height: 5, rx: 2.5, class: "track" }), s("rect", { x: 138, y, width: 250 * part, height: 5, rx: 2.5, class: "fill" }), s("circle", { cx: 138 + 250 * part, cy: y + 2.5, r: 8, class: "knob" })];
const side = (names, on) => [s("line", { x1: 116, y1: 1, x2: 116, y2: 209, class: "edge" }), names.map((name, i) => [i === on && s("rect", { x: 8, y: 34 + i * 32, width: 100, height: 26, rx: 6, class: "on" }), text(18, 51 + i * 32, name, i === on ? "strong" : "faint")])];

const restart = () => drawing("The Start menu with the power button and Restart", s("rect", { x: 1, y: 176, width: 418, height: 33, class: "on" }), s("g", { class: "fill" }, [0, 1].flatMap((a) => [0, 1].map((b) => s("rect", { x: 196 + a * 9, y: 184 + b * 9, width: 7.5, height: 7.5, rx: 1 })))), press(228, 192, 1),
  s("rect", { x: 96, y: 22, width: 228, height: 144, rx: 8, class: "frame" }), s("path", { d: "M300 140v7M295.500 143a6.500 6.500 0 109 0", class: "sign" }), press(275, 146, 2),
  s("rect", { x: 196, y: 52, width: 116, height: 70, rx: 7, class: "track" }), text(210, 76, "Shut down", "faint"), text(210, 106, "Restart", "strong"), press(294, 102, 3));

const INTEL = (a) => [
  ["Open Intel Graphics Software", a.program ? "Press the button, or find it in the Start menu." : "It is not on this computer yet. Get it from Intel first, then come back here.", opener(a, "Intel Graphics Software"),
    drawing("Intel Graphics Software with Graphics chosen on the left, and the General part open", side(["Home", "Graphics", "Display"], 1), press(98, 79, 1), text(138, 40, "Graphics", "big"), text(138, 72, "General", "strong"), s("line", { x1: 138, y1: 79, x2: 184, y2: 79, class: "under" }), press(202, 67, 2), [104, 138, 172].map((y) => s("rect", { x: 138, y, width: 250, height: 22, rx: 5, class: "on" }))), "Choose Graphics on the left, then General."],
  [`Set the memory limit to ${a.to}%`, "Switch on Shared GPU/NPU Memory Override. Then pull Memory Limit to the right.", null,
    drawing(`The switch Shared GPU/NPU Memory Override is on, and Memory Limit stands at ${a.to} percent`, text(138 - 110, 50, "Shared GPU/NPU Memory Override", "strong"), s("rect", { x: 346, y: 36, width: 38, height: 20, rx: 10, class: "fill" }), s("circle", { cx: 374, cy: 46, r: 7, class: "dot" }), press(328, 46, 1), text(28, 108, "Memory Limit", "strong"), text(384, 108, `${a.to}%`, "big", { "text-anchor": "end" }), slider(134, a.to / 100), press(138 + 250 * a.to / 100, 164, 2)),
    `Don't go higher than ${a.to}%: Windows and your other programs need the rest.`],
];
const AMD = (a) => [
  ["Open AMD Software", a.program ? "Press the button, or press the right mouse button on your desktop and choose AMD Software." : "It is not on this computer yet. Get it from AMD first, then come back here.", opener(a, "AMD Software"),
    drawing("AMD Software with Performance chosen at the top, and Tuning below it", text(24, 34, "Home", "faint"), text(92, 34, "Gaming", "faint"), s("rect", { x: 152, y: 16, width: 104, height: 27, rx: 6, class: "on" }), text(162, 34, "Performance", "strong"), press(272, 30, 1), text(24, 78, "Metrics", "faint"), text(92, 78, "Tuning", "strong"), s("line", { x1: 92, y1: 85, x2: 132, y2: 85, class: "under" }), press(152, 73, 2), [104, 138, 172].map((y) => s("rect", { x: 24, y, width: 372, height: 22, rx: 5, class: "on" }))), "Choose Performance at the top, then Tuning."],
  [`Give the graphics ${a.aside} GB`, "Find Variable Graphics Memory and choose Custom. Then choose the amount.", null,
    drawing(`Variable Graphics Memory is set to Custom, and Dedicated Graphics Memory to ${a.aside} GB`, text(28, 52, "Variable Graphics Memory", "strong"), s("rect", { x: 262, y: 34, width: 126, height: 28, rx: 6, class: "track" }), text(274, 53, "Custom"), press(244, 48, 1), text(28, 122, "Dedicated Graphics Memory", "strong"), s("rect", { x: 262, y: 104, width: 126, height: 28, rx: 6, class: "track" }), text(274, 123, `${a.aside} GB`), press(244, 118, 2)),
    "Some versions have no Custom there. Then choose Medium."],
];
function opener(a, name) {
  if (!a.program) return h("a", { class: "button", href: a.page, target: "_blank", rel: "noreferrer" }, `Get ${name}`);
  return h("button", { onclick: async () => { const done = await post("share", {}); if (done && !done.opened) toast(`Open ${name} from the Start menu.`); } }, `Open ${name}`);
}

/** The steps, one below the other, each with its picture. */
function guide() {
  const a = seen, steps = [...(a.maker === "intel" ? INTEL : AMD)(a), ["Restart the computer", "The change counts after that. Curlicue then sees the new limit by itself.", null, restart(), "Start, the power button, Restart."]];
  return [h("p", { class: "muted" }, `Now models can use ${mb(a.room)} of this computer's memory. After this it is about ${mb(a.gets)}. Programs still get what models don't use, and you can set it back any time.`),
    a.old && h("div", { class: "line warn small" }, icon("alert"), h("span", { class: "grow" }, "The graphics driver here is too old for this. Update it first. "), h("a", { href: a.page, target: "_blank", rel: "noreferrer" }, "Update it")),
    h("ol", { class: "how" }, steps.map(([name, words, button, picture, below], i) => h("li", {}, h("h3", {}, `${i + 1}. ${name}`), h("p", { class: "small" }, words), button, picture, h("p", { class: "small muted" }, below)))),
    h("p", { class: "small faint" }, "The pictures are drawings, so your window can look a little different. If you can't find the setting, your computer may not offer it. Curlicue works without it too.")];
}
export const showHow = () => showSheet("Give models more memory", guide(), true);

/** Before the first model is chosen. null when there is nothing to gain, or when somebody did not want to hear about it. */
export function shareCard(after) {
  if (!seen || state.settings?.share_told) return null;
  const skip = async () => { state.settings.share_told = true; await post("settings", { share_told: true }); after(); };
  if (open) return [h("h2", {}, "Give models more memory"), guide(), h("div", { class: "row wrap" }, h("button", { onclick: skip }, "Go on without it"), h("button", { class: "quiet", onclick: () => { open = false; after(); } }, icon("back"), "Back"))].flat();
  return [h("h2", {}, "Your computer can give models more memory"),
    h("p", {}, simple() ? "With more of it, models run faster and bigger ones fit. It is one setting and a restart, about five minutes." : `The graphics chip may use ${seen.now}% of the memory, ${mb(seen.room)}. Raised to ${seen.to}% it is about ${mb(seen.gets)}, so bigger models fit on it and run faster. It takes one setting and a restart.`),
    h("div", { class: "row wrap" }, h("button", { class: "main", onclick: () => { open = true; after(); } }, icon("fast"), "Show me how"), h("button", { onclick: skip }, "I don't mind, just let me try the models")),
    h("p", { class: "small faint" }, "You can do it later as well: it stays under Models.")];
}
/** The quiet way back to it, under Models. */
export const shareLink = () => seen && h("button", { class: "quiet small", onclick: showHow }, icon("fast"), `Give models more memory: ${mb(seen.room)} now, about ${mb(seen.gets)} possible`);
