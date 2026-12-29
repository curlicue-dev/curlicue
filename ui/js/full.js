// Full screen, like F11: no window bar and no taskbar. In the Toys section only the toy is left.
import { h, icon } from "./util.js";
import { post } from "./state.js";

const filled = matchMedia("(display-mode: fullscreen)"); let ours = false;      // our own window (window/Window.cs) tells it with an event
export const isFull = () => ours || filled.matches || Boolean(document.fullscreenElement);
/** The app presses F11 for us. When a page asks for full screen by itself, Edge puts its address across the screen. */
export async function fullScreen() {
  if (document.fullscreenElement) return document.exitFullscreen();
  if (!(await post("full-screen"))?.done) document.documentElement.requestFullscreen({ navigationUI: "hide" }).catch(() => { /* the browser said no: then it stays as it is */ });
}
export const fullButton = (words) => h("button", { class: words ? "to-full" : "icon quiet to-full", title: "Full screen (F11)", "aria-label": "Full screen", onclick: fullScreen }, icon("full"), words);

let resting = 0;
const awake = () => { document.documentElement.classList.remove("resting"); clearTimeout(resting); if (isFull()) resting = setTimeout(() => document.documentElement.classList.add("resting"), 2500); };
const changed = () => { document.documentElement.classList.toggle("whole-screen", isFull()); awake(); };
document.addEventListener("fullscreenchange", changed); filled.addEventListener("change", changed); window.addEventListener("window-full", (e) => { ours = e.detail === true; changed(); }); changed();
document.addEventListener("pointermove", awake);
