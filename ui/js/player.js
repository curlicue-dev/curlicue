// Our own controls for a video: pause, a slider, the sound, and a small player that stays on top of every section.
// The browser's own picture-in-picture is off: its window has the address of this computer as the title, and nobody can change that.
import { h, icon } from "./util.js";

const kept = (name) => { try { return localStorage.getItem(`video-${name}`); } catch { return null; } }, keep = (name, value) => { try { localStorage.setItem(`video-${name}`, value); } catch { /* it is only a habit */ } };
const two = (n) => String(n).padStart(2, "0"), time = (s) => (s < 60 && s % 1 ? `0:${two(Math.floor(s))}` : `${Math.floor(s / 60)}:${two(Math.floor(s % 60))}`);
let small = null;                                                // the small player that is open

/** src: the address of the video. title: what it is called. bigger: what the button for a bigger view does, if there is one. */
export function player({ src, title = "Video", bigger = null, top = true, at = 0, paused = false }) {
  const video = h("video", { src, playsinline: true, tabindex: "-1", "aria-label": title });
  Object.assign(video, { loop: true, muted: kept("sound") !== "1", disablePictureInPicture: true, autoplay: !paused });
  const button = (sign, label, act) => { const b = h("button", { type: "button", class: "icon", title: label, "aria-label": label, onclick: act }, icon(sign)); b.say = (s, l) => { b.replaceChildren(icon(s)); b.title = l; b.setAttribute("aria-label", l); }; return b; };
  const toggle = () => { if (video.paused) video.play().catch(() => {}); else video.pause(); };
  const play = button("pause", "Pause", toggle), sound = button("mute", "Sound on", () => { video.muted = !video.muted; keep("sound", video.muted ? "0" : "1"); });
  const slider = h("input", { type: "range", min: 0, max: 1000, step: 1, value: 0, "aria-label": "Where in the video" }), clock = h("span", { class: "num small" });
  const length = () => (Number.isFinite(video.duration) ? video.duration : 0);
  let holding = false, frame = 0, looking = false;
  const show = () => {
    const all = length();
    if (!holding) slider.value = all ? Math.round(video.currentTime / all * 1000) : 0;
    slider.style.setProperty("--part", slider.value / 1000);
    slider.setAttribute("aria-valuetext", `${time(video.currentTime)} of ${time(all)}`);
    clock.textContent = `${time(video.currentTime)} / ${time(all)}`;
  };
  const run = () => { show(); frame = video.isConnected && !video.paused ? requestAnimationFrame(run) : 0; };
  slider.addEventListener("input", () => { holding = true; if (length()) video.currentTime = Math.min(slider.value / 1000 * length(), length() - 0.01); show(); });
  slider.addEventListener("change", () => { holding = false; });
  slider.addEventListener("keydown", (event) => event.stopPropagation());      // the arrow keys move in the video, not to the next picture
  video.addEventListener("click", toggle);
  video.addEventListener("play", () => { play.say("pause", "Pause"); if (!frame) run(); });
  video.addEventListener("pause", () => { play.say("play", "Play"); show(); });
  video.addEventListener("volumechange", () => sound.say(video.muted ? "mute" : "speaker", video.muted ? "Sound on" : "Sound off"));
  video.addEventListener("loadedmetadata", () => { if (at) video.currentTime = at; else if (!Number.isFinite(video.duration)) { looking = true; video.currentTime = 1e7; } show(); });      // some files do not say how long they are, until one has been at the end
  video.addEventListener("durationchange", () => { if (looking && length()) { looking = false; video.currentTime = 0; } show(); });
  video.addEventListener("seeked", show);
  sound.say(video.muted ? "mute" : "speaker", video.muted ? "Sound on" : "Sound off");
  const lift = () => { const where = video.currentTime, still = video.paused; video.pause(); float({ src, title, at: where, paused: still }); };
  return Object.assign(h("div", { class: "player" }, video, h("div", { class: "player-bar", onclick: (event) => event.stopPropagation() }, play, slider, clock, sound, top && button("float", "Keep it on top while you do something else", lift), bigger && button("full", "See it bigger", bigger))), { video });
}

/** A small player in the corner. It stays while you go to other sections, and can be moved. */
export function float(options) {
  small?.remove();
  const view = player({ ...options, top: false }), name = h("span", { class: "clip grow" }, options.title);
  const head = h("div", { class: "row float-head" }, name, h("button", { type: "button", class: "icon quiet", title: "Close", "aria-label": "Close the small player", onclick: () => { view.video.pause(); box.remove(); small = null; } }, icon("cross")));
  const box = small = h("div", { class: "float", role: "dialog", "aria-label": `Small player: ${options.title}` }, head, view);
  head.addEventListener("pointerdown", (event) => {
    if (event.target.closest("button")) return;
    const r = box.getBoundingClientRect(), [dx, dy] = [event.clientX - r.left, event.clientY - r.top];
    const move = (e) => { box.style.left = `${Math.max(0, Math.min(innerWidth - r.width, e.clientX - dx))}px`; box.style.top = `${Math.max(0, Math.min(innerHeight - r.height, e.clientY - dy))}px`; box.style.right = box.style.bottom = "auto"; };
    head.setPointerCapture(event.pointerId);
    head.addEventListener("pointermove", move);
    head.addEventListener("pointerup", () => head.removeEventListener("pointermove", move), { once: true });
  });
  document.body.append(box);
}
/** Private mode ends, or the video was deleted. */
export function land(src = "") { if (small && (!src || small.querySelector("video").getAttribute("src") === src)) { small.querySelector("video").pause(); small.remove(); small = null; } }
