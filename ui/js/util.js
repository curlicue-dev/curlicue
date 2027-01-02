// Small helpers. Text from models and files is only ever added as plain text, never as HTML.
import { leave } from "./motion.js";

export function h(tag, options = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(options || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "vars") for (const [name, v] of Object.entries(value)) node.style.setProperty(name, v);
    else if (["value", "checked", "disabled", "hidden"].includes(key)) node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

const NS = "http://www.w3.org/2000/svg";
export function svg(tag, attributes = {}, ...children) {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const PATHS = {
  clock: "M12 7.5V12l3 2M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16",
  pot: "M5 10h14v6a4 4 0 01-4 4H9a4 4 0 01-4-4zM3 12h2M19 12h2M9 7c0-1.500 1.500-1.500 1.500-3M13.500 7c0-1.500 1.500-1.500 1.500-3", chart: "M4 20h16M7 20v-7M12 20V5M17 20v-10", sums: "M5 4h14v16H5zM8.500 8h7M8.500 12h.01M12 12h.01M15.500 12h.01M8.500 16h.01M12 16h.01M15.500 16h.01", aim: "M12 4v4M12 16v4M4 12h4M16 12h4M12 12v.01", page: "M4 5h16v14H4zM4 9h16M7 7v.01M9.500 7v.01", tools: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  cloud: "M7 18.500a4 4 0 01-.5-7.970 5.500 5.500 0 0110.700-1.030A4.500 4.500 0 0117 18.500zM9.500 13.800l1.900 1.900 3.400-3.600", cloudup: "M7 18.500a4 4 0 01-.5-7.970 5.500 5.500 0 0110.700-1.030A4.500 4.500 0 0117 18.500zM12 16v-4.500M10 13.300l2-2 2 2", pc: "M4 5h16v11H4zM9 20h6M12 16v4", choose: "M4 6.500l1.500 1.500L8 5M4 13l1.500 1.500L8 11.500M4 19.500L5.500 21 8 18M12 6.500h8M12 13h8M12 19.500h8",
  eyeoff: "M4 4l16 16M10 5.200A9.500 9.500 0 0112 5c5 0 8.500 4.500 9.500 7a13 13 0 01-2.700 3.800M6.300 6.800A13 13 0 002.500 12c1 2.500 4.500 7 9.500 7a9.300 9.300 0 004.700-1.300M9.900 9.900a3 3 0 004.200 4.200",
  panel: "M4 5h16v14H4zM10 5v14", hammer: "M13.500 7.500L4 17l3 3 9.500-9.500M11 5l3-1 7 7-2.500 2.500-2-2-1 1-4.500-4.500z", ball: "M3 19c1.500-8 4.500-8 6.500 0 1.200-5 3.300-5 4.500 0M18 8.500A2.700 2.700 0 1018 3a2.700 2.700 0 000 5.500z",
  files: "M3.500 18V6.500h6l2 2.500h9v9z", copy: "M9 9h11v11H9zM5 15H4V4h11v1", columns: "M4 5h7v14H4zM13 5h7v14h-7z", code: "M8.500 7L3.500 12l5 5M15.500 7l5 5-5 5", again: "M20 11a8 8 0 10-2.300 6.300M20 5v6h-6", lock: "M6 11h12v9H6zM8.500 11V8a3.500 3.500 0 017 0v3", pin: "M9 4h6l-1 6 3 3H7l3-3zM12 13v7", split: "M6 4v16M6 9c8 0 11-1 11-5M17 4v.01M6 20v.01", dice: "M5 4h14a1 1 0 011 1v14a1 1 0 01-1 1H5a1 1 0 01-1-1V5a1 1 0 011-1zM8.500 8.500v.01M15.500 8.500v.01M12 12v.01M8.500 15.500v.01M15.500 15.500v.01", fast: "M4 6l8 6-8 6zM12 6l8 6-8 6z", mute: "M4 9.500v5h4l5 4v-13l-5 4zM17 9.500l5 5M22 9.500l-5 5", speaker: "M4 9.500v5h4l5 4v-13l-5 4zM16.500 9a4.500 4.500 0 010 6", clip: "M19 11l-7.500 7.500a4 4 0 01-6-6L13 5a2.700 2.700 0 014 4l-7.500 7.500a1.200 1.200 0 01-2-2L14 8", save: "M12 4v11M7 11l5 5 5-5M5 20h14", down2: "M6 9l6 6 6-6", star: "M12 4l2.500 5.200 5.700.800-4.100 4 1 5.700-5.100-2.700-5.100 2.700 1-5.700-4.100-4 5.700-.800z", left: "M14.500 6l-6 6 6 6", right: "M9.500 6l6 6-6 6",
  place: "M12 21c-4-5-6.500-8-6.500-11.500a6.500 6.500 0 0113 0C18.500 13 16 16 12 21zM12 7a2.500 2.500 0 100 5 2.500 2.500 0 000-5z", plug: "M9 3v5M15 3v5M6 8h12v3a6 6 0 01-12 0zM12 17v4",
  mute: "M4 9.500v5h4l5 4v-13l-5 4zM16.500 9.500l5 5M21.500 9.500l-5 5", float: "M4 5h16v14H4zM12 12h6v5h-6z",
  prev: "M15 5l-7 7 7 7", next: "M9 5l7 7-7 7",
  music: "M9 18V5l11-2v13M9 18a2.800 2.800 0 11-5.600 0A2.800 2.800 0 019 18zM20 16a2.800 2.800 0 11-5.600 0 2.800 2.800 0 015.600 0z", other: "M4 4h7v7H4zM16.500 4l4 7h-8zM7.500 13.500a3.500 3.500 0 100 7 3.500 3.500 0 000-7zM13 14h7v6.500h-7z",
  full: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  shrink: "M4 14h6v6M20 10h-6V4M10 14l-7 7M14 10l7-7",
  globe: "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
  bell: "M6 16.500V11a6 6 0 0112 0v5.500l1.500 2h-15zM10 21h4", mic: "M12 3a3 3 0 00-3 3v5a3 3 0 006 0V6a3 3 0 00-3-3zM6 11a6 6 0 0012 0M12 17v4", note: "M6 3h12v18l-6-4-6 4z",
  fire: "M12 3c1 4 5 5.5 5 10.5a5 5 0 01-10 0c0-2 1-3.2 2-4 .2 1.6 1 2.3 1.7 2.5C10.300 9 10.500 6 12 3z",
  check: "M4 12.5l5 5L20 6.5", cross: "M6 6l12 12M18 6L6 18", pause: "M8 5v14M16 5v14", play: "M7 4.5v15l12-7.5z", stop: "M6 6h12v12H6z",
  send: "M12 19V5M5.5 11.5L12 5l6.5 6.5", sun: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.4 1.4M17.6 17.6L19 19M19 5l-1.4 1.4M6.4 17.6L5 19",
  moon: "M20 14.5A8.5 8.5 0 119.5 4a7 7 0 0010.5 10.5z", gear: "M4 7h9M17 7h3M4 17h3M11 17h9M15 4.5v5M9 14.5v5", box: "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9",
  spark: "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16v4M17 18h4M5 4v3M3.5 5.5h3",
  file: "M6 3h8l4 4v14H6zM14 3v4h4", play2: "M4 5h16v14H4zM10 9v6l5-3z", flask: "M9 3h6M10 3v6L5 19a1.5 1.5 0 001.4 2h11.2A1.5 1.5 0 0019 19l-5-10V3",
  phone: "M6 3h3.5l2 5-2.5 2a12 12 0 005 5l2-2.5 5 2V18a3 3 0 01-3 3A15 15 0 013 6a3 3 0 013-3z", screen: "M3 4h18v12H3zM8 20h8M12 16v4", alert: "M12 4l9 16H3zM12 10v4M12 17v.5", chat: "M4 5h16v11H9l-5 4z", brain: "M12 4a4 4 0 00-7 3 4 4 0 00-1 6 4 4 0 005 6 3 3 0 003 1zM12 4a4 4 0 017 3 4 4 0 011 6 4 4 0 01-5 6 3 3 0 01-3 1z",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", flag: "M5 21V4h13l-3 4.5L18 13H5", back: "M9 6L4 11l5 5M4 11h10a6 6 0 010 12", pencil: "M4 20l1-4L16 5l3 3L8 19z", plus: "M12 5v14M5 12h14",
  bin: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13", up: "M12 19V6M6 12l6-6 6 6", down: "M12 5v13M6 12l6 6 6-6", home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z", image: "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15 9v.01", globe: "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18", dot: "M12 11v2", line: "M4 4v16h16M7 15l4-5 3 3 5-7", clock: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2",
};
export const icon = (name) => svg("svg", { viewBox: "0 0 24 24", class: "i", "aria-hidden": "true" }, svg("path", { d: PATHS[name] || PATHS.dot }));

export const clock = (time) => new Date(time * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
export const gigabytes = (mb) => (mb / 1024).toFixed(1) + " GB";
export function size(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
  return bytes < 1048576000 ? `${(bytes / 1048576).toFixed(1)} MB` : `${(bytes / 1073741824).toFixed(1)} GB`;
}
export function ago(time) {
  const minutes = Math.round((Date.now() / 1000 - time) / 60);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  return minutes < 1440 ? `${Math.round(minutes / 60)} h ago` : new Date(time * 1000).toLocaleDateString();
}
export const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** A short message. With undo it gets a button that takes back what was just done. label: another word for the button. */
/** A note that goes by itself. What comes back takes it away at once. */
export function toast(text, undo, label = "Undo") {
  const node = h("div", { class: "toast" }, text, undo && h("button", { class: "small", onclick: () => { leave(node); undo(); } }, label));
  document.getElementById("toasts").append(node);
  setTimeout(() => leave(node), undo ? 10000 : 5200);
  return () => node.isConnected && leave(node);
}

export function diffView(text) {
  return h("pre", {}, text.split("\n").map((line) => h("span", { class: line.startsWith("+") ? "add" : line.startsWith("-") ? "cut" : line.startsWith("@@") ? "at" : "" }, line || " ", line[0] === "+" || line[0] === "-" || line.startsWith("@@") ? "" : "\n")));
}

// Runs at most once per drawn frame, and not at all while the window is hidden.
export function onFrame(run) {
  let waiting = false;
  return () => {
    if (waiting) return;
    waiting = true;
    const go = () => { waiting = false; run(); };
    if (document.hidden) document.addEventListener("visibilitychange", go, { once: true });
    else requestAnimationFrame(go);
  };
}

/** How fast a model is, as it is set now and with nothing set: {now, plain} in tokens a second, over new text, thinking and changed text. Two that are nearly the same are one. easy: in words, for people who do not count tokens (a word is about 1.3 of them). */
export function speedWords(speed, easy, brief = false) {
  if (!speed?.now) return "";
  const n = (v) => Math.max(1, Math.round(easy ? v / 1.3 : v)), unit = easy ? "words a second" : "tokens/s";
  return !brief && speed.plain && Math.abs(speed.now / speed.plain - 1) > 0.05 ? `${n(speed.now)} ${unit} optimised, ${n(speed.plain)} not optimised` : `${n(speed.now)} ${unit}`;
}
