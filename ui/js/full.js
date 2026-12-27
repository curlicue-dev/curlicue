// Full screen, like F11: no window bar and no taskbar. In the Toys section only the toy is left.
import { h, icon } from "./util.js";

export const isFull = () => Boolean(document.fullscreenElement);
export function fullScreen() { (isFull() ? document.exitFullscreen() : document.documentElement.requestFullscreen({ navigationUI: "hide" })).catch(() => { /* the browser said no: then it stays as it is */ }); }
export const fullButton = (words) => h("button", { class: words ? "to-full" : "icon quiet to-full", title: "Full screen (F11)", "aria-label": "Full screen", onclick: fullScreen }, icon("full"), words);

let resting = 0;
const awake = () => { document.documentElement.classList.remove("resting"); clearTimeout(resting); if (isFull()) resting = setTimeout(() => document.documentElement.classList.add("resting"), 2500); };
document.addEventListener("keydown", (event) => { if (event.key === "F11" && !event.repeat) { event.preventDefault(); fullScreen(); } });
document.addEventListener("fullscreenchange", () => { document.documentElement.classList.toggle("whole-screen", isFull()); awake(); });
document.addEventListener("pointermove", awake);
