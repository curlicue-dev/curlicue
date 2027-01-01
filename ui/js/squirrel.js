// The squirrel of Curlicue, drawn in one line that starts as the curl of its tail. The logo, the greeting and the waiting animation are the same drawing at another moment.
import { svg } from "./util.js";

const clamp = (v) => Math.max(0, Math.min(1, v)), ease = (v) => { v = clamp(v); return v * v * (3 - 2 * v); };
const cubic = (a, b, c, d) => Array.from({ length: 31 }, (_, i) => { const t = i / 30, s = 1 - t; return [0, 1].map((k) => s * s * s * a[k] + 3 * s * s * t * b[k] + 3 * s * t * t * c[k] + t * t * t * d[k]); });
const chain = (parts) => parts.flatMap((p, i) => (i ? p.slice(1) : p));
// A curl from the middle outwards, and joined curves from a flat list: a start, then six numbers for each
const curl = (cx, cy, R, r0, turns) => Array.from({ length: 121 }, (_, i) => { const v = i / 120, a = (180 + (1 - v) * turns * 360) * Math.PI / 180, r = r0 + (R - r0) * v; return [cx + Math.cos(a) * r, cy + Math.sin(a) * r]; });
const bend = (from, ...n) => { const out = []; for (let i = 0; i < n.length; i += 6) { out.push(cubic(from, [n[i], n[i + 1]], [n[i + 2], n[i + 3]], [n[i + 4], n[i + 5]])); from = [n[i + 4], n[i + 5]]; } return chain(out); };
const path = (points) => `M${points.map((p) => p.map((v) => v.toFixed(2)).join(" ")).join("L")}`;

const BODY = [bend([40, 68], 40, 54, 48, 44, 60, 41, 59, 35, 59, 30, 61, 25, 65, 28, 68, 31, 70, 35, 78, 37, 85, 43, 87, 49, 85, 54, 78, 55, 73, 55, 70, 64, 71, 76, 62, 86), bend([66, 66], 71, 69, 76, 68, 80, 65)];
const back = (tight) => chain([curl(31, 36, 20, tight ? 6 : 3, tight ? 1.1 : 1.6), bend([11, 36], 11, 62, 18, 86, 42, 86, 52, 86, 60, 86, 70, 86)]);
// how: thickness of the line, size of the eye and of the nut. Below 36 dots only the tail and a solid body are left
const FULL = { lines: [back(false), ...BODY], width: 6.2, eye: [73, 44, 4], nut: [85, 63, 5.6] };
const SMALL = { lines: [back(true), ...BODY], width: 9, eye: [73, 44, 5.2], nut: [85, 63, 7] };
// The body is filled along the same outline as the big one, so that it still has its ear, nose and arm. The eye is a hole, for every ground.
const TINY = { lines: [chain([curl(27, 35, 19, 7, 0.95), bend([8, 35], 8, 64, 16, 87, 42, 87, 50, 87, 56, 87, 62, 87)])], width: 9, nut: [85, 64, 6.5],
  solid: `${path(chain([BODY[0], [[62, 86], [44, 86], [40, 68]]]))}ZM68.7 45a5.3 5.3 0 1 0 10.6 0a5.3 5.3 0 1 0 -10.6 0Z`, arm: path(BODY[1]) };
export const LOGO = FULL;                                         // for a canvas, see little_toys.js
const shapeFor = (size) => (size < 36 ? TINY : size < 50 ? SMALL : FULL);

const LOOP = 4000, still = matchMedia("(prefers-reduced-motion: reduce)");
const moving = new Set();
let running = false, last = 0;
function frame(time) {
  for (const one of moving) if (!one.node.isConnected) { one.set(); moving.delete(one); }
  running = moving.size > 0 && !document.hidden;
  if (!running) return;
  requestAnimationFrame(frame);
  if (time - last < 24) return;                                  // 40 pictures a second are plenty for a line
  last = time;
  for (const one of moving) one.tick(time);
}
const start = () => { if (!running && moving.size && !document.hidden) { running = true; requestAnimationFrame(frame); } };
document.addEventListener("visibilitychange", start);

/** A squirrel of this many dots. play() draws it over and over, with a rest of so many rounds in between, once() draws it and stops, toss() throws the nut, rest() goes back to the logo, at() shows one moment. */
export function squirrel(size, name = "squirrel") {
  const how = shapeFor(size), stroke = { fill: "none", stroke: "var(--mark)", "stroke-width": how.width, "stroke-linecap": "round", "stroke-linejoin": "round", pathLength: 1 };
  const lines = how.lines.map((points) => svg("path", { d: path(points), ...stroke })), solid = how.solid && svg("g", {}, svg("path", { d: how.solid, fill: "var(--mark)", "fill-rule": "evenodd", stroke: "var(--mark)", "stroke-width": 3, "stroke-linejoin": "round" }), svg("path", { d: how.arm, fill: "none", stroke: "var(--mark)", "stroke-width": 6, "stroke-linecap": "round" }), svg("circle", { cx: how.nut[0], cy: how.nut[1], r: how.nut[2], fill: "var(--mark)" }));
  const dot = ([x, y, r], fill) => svg("circle", { cx: x, cy: y, r, fill: `var(${fill})` });
  const eye = how.eye && dot(how.eye, "--mark-eye"), nut = how.eye && dot(how.nut, "--mark-eye");
  const node = svg("svg", { viewBox: "0 0 100 100", width: size, height: size, class: name, "aria-hidden": "true" }, ...lines, ...[solid, eye, nut].filter(Boolean));
  const show = (line, from, to) => {
    line.style.visibility = to - from < 0.004 ? "hidden" : "";
    if (from <= 0 && to >= 1) { line.removeAttribute("stroke-dasharray"); line.removeAttribute("stroke-dashoffset"); return; }
    line.setAttribute("stroke-dasharray", `${(to - from).toFixed(4)} 2`); line.setAttribute("stroke-dashoffset", (-from).toFixed(4));
  };
  /** t from 0 to 1 is one round of the animation. Without t it is the finished logo. */
  function set(t) {
    const done = t === undefined, from = done ? 0 : ease((t - 0.8) / 0.2), side = done || t > 0.8 ? 1 : ease((t - 0.36) / 0.12), seen = done ? 1 : clamp((t - 0.46) / 0.04) * clamp((0.84 - t) / 0.04);
    show(lines[0], from, done ? 1 : ease(t / 0.4));
    if (solid) solid.setAttribute("opacity", done ? 1 : (side * clamp((1 - t) / 0.12)).toFixed(2));
    if (!eye) return;
    for (const line of lines.slice(1)) show(line, from, side);
    const up = !done && t > 0.56 && t < 0.74 ? Math.sin(Math.PI * (t - 0.56) / 0.18) : 0;
    eye.setAttribute("opacity", seen); nut.setAttribute("opacity", seen);
    eye.setAttribute("transform", `translate(${up ? 1 : 0} ${(-2 * up).toFixed(2)})`); nut.setAttribute("transform", `translate(0 ${(-26 * up).toFixed(2)})`);
  }
  let begun = 0, part = null, round = 1, idle = false;
  const one = { node, set, tick(time) {
    begun ||= time;
    const t = (time - begun) / LOOP;
    if (!part) { const at = t % round; if (at < 1) { idle = false; return set(at); } if (!idle) { idle = true; set(); } return; }
    if (part[0] + t < part[1]) return set(part[0] + t);
    set(); moving.delete(one);
  } };
  const go = (piece) => { if (still.matches) return; begun = 0; part = piece; moving.add(one); requestAnimationFrame(start); };
  return Object.assign(node, { play(rest = 0) { round = 1 + rest; if (!moving.has(one) || part) go(null); }, once() { go([0, 0.76]); }, toss() { if (!moving.has(one)) go([0.55, 0.76]); }, rest() { moving.delete(one); set(); }, at: set });
}
