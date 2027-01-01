// The line of the page: one long line of light that is a squirrel at first, and bends into something else for each part of the page.
// Every dot keeps its place along the line, so a shape does not dissolve into the next one: the line itself moves there.
import { LOGO } from "./squirrel.js";

const TAU = Math.PI * 2, still = matchMedia("(prefers-reduced-motion: reduce)");
const arc = (cx, cy, r, from, to, n = 60, ry = r) => Array.from({ length: n + 1 }, (_, i) => { const a = from + (to - from) * i / n; return [cx + Math.cos(a) * r, cy + Math.sin(a) * ry]; });
const spiral = (cx, cy, r0, r1, turns, start = 0, n = 200) => Array.from({ length: n + 1 }, (_, i) => { const v = i / n, a = start + v * turns * TAU, r = r0 + (r1 - r0) * v; return [cx + Math.cos(a) * r, cy + Math.sin(a) * r]; });
const box = (x, y, w, h, r) => [...arc(x + w - r, y + r, r, -TAU / 4, 0, 10), ...arc(x + w - r, y + h - r, r, 0, TAU / 4, 10), ...arc(x + r, y + h - r, r, TAU / 4, TAU / 2, 10), ...arc(x + r, y + r, r, TAU / 2, TAU * 3 / 4, 10), [x + w - r, y]];
const logo = (lines) => lines.map((l) => l.map(([x, y]) => [(x - 48) / 90, (y - 50) / 90]));

// Each shape: lines of points, y downwards, about one unit high. fat: how far the dots stray from the line. solid: filled discs [x, y, r]
const SHAPES = {
  squirrel: { lines: logo(LOGO.lines), solid: [LOGO.eye, LOGO.nut].map(([x, y, r]) => [(x - 48) / 90, (y - 50) / 90, r / 90]), fat: 0.0085, alive: [5, 4] },
  tracks: { lines: Array.from({ length: 15 }, (_, k) => Array.from({ length: 90 }, (_, i) => { const x = -2.6 + 5.2 * i / 89; return [x, (k - 7) * 0.092]; })), fat: 0.0022, flow: 1 },
  house: { lines: [[...spiral(0.36, -0.66, 0.012, 0.085, 1.6, 0, 70), [0.27, -0.55], [0.27, -0.36]], [[-0.62, 0.02], [0, -0.52], [0.62, 0.02]], [[-0.46, -0.1], [-0.46, 0.46], [0.46, 0.46], [0.46, -0.1]], [[-0.11, 0.46], [-0.11, 0.14], ...arc(0, 0.14, 0.11, Math.PI, TAU, 20), [0.11, 0.46]], spiral(0, -0.17, 0.01, 0.085, 2.1)], fat: 0.0075 },
  galaxy: { lines: [spiral(0, 0, 0.03, 0.75, 3.2, 0, 400), spiral(0, 0, 0.03, 0.75, 3.2, Math.PI, 400)], fat: 0.03, turns: () => 3 },
  curl: { lines: [[...Array.from({ length: 281 }, (_, i) => { const v = i / 280, a = TAU * (0.25 - 2.6 * (1 - v)), r = 0.015 + 0.385 * v ** 0.86; return [-0.34 - Math.cos(a) * r, -0.04 + Math.sin(a) * r]; }), ...Array.from({ length: 80 }, (_, i) => { const v = (i + 1) / 80; return [-0.34 + v * 1.25, 0.36 - 0.2 * v * v * (3 - 2 * v) + 0.05 * Math.sin(v * v * TAU)]; })]], fat: 0.0065 },
  card: { lines: [box(-0.78, -0.32, 1.5, 0.6, 0.05), ...[-0.4, 0.3].flatMap((x) => [arc(x, -0.02, 0.235, 0, TAU), arc(x, -0.02, 0.05, 0, TAU, 24), ...Array.from({ length: 9 }, (_, k) => Array.from({ length: 14 }, (_, i) => { const v = i / 13, a = k / 9 * TAU + v * 0.75, r = 0.055 + v * 0.165; return [x + Math.cos(a) * r, -0.02 + Math.sin(a) * r]; }))]), [[-0.84, -0.42], [-0.84, 0.42]], [[-0.5, 0.28], [-0.5, 0.36], [0.28, 0.36], [0.28, 0.28]], ...Array.from({ length: 16 }, (_, i) => [[-0.47 + i * 0.048, 0.29], [-0.47 + i * 0.048, 0.35]])], fat: 0.0055, turns: (k) => (k > 0 && k < 12 ? 1 : k > 11 && k < 23 ? 2 : 0) },
  phone: { lines: [box(-0.29, -0.6, 0.58, 1.2, 0.085), [[-0.07, -0.55], [0.07, -0.55]], box(-0.02, -0.4, 0.25, 0.12, 0.045), box(-0.23, -0.2, 0.36, 0.3, 0.045), ...[-0.13, -0.05, 0.03].map((y, i) => [[-0.19, y], [i === 2 ? -0.02 : 0.09, y]]), box(-0.23, 0.42, 0.46, 0.1, 0.05), spiral(0.17, 0.47, 0.004, 0.028, 1.5)], fat: 0.005 },
  padlock: { lines: [box(-0.4, -0.08, 0.8, 0.62, 0.09), [[-0.26, -0.08], [-0.26, -0.3], ...arc(0, -0.3, 0.26, Math.PI, TAU, 50), [0.26, -0.08]], [[-0.18, -0.08], [-0.18, -0.3], ...arc(0, -0.3, 0.18, Math.PI, TAU, 40), [0.18, -0.08]], spiral(0, 0.18, 0.01, 0.1, 2.1), [[0, 0.28], [0, 0.4]]], fat: 0.007 },
  word0: { lines: [] }, word1: { lines: [] },
  rings: { lines: [0.17, 0.28, 0.39, 0.5, 0.61].map((r, i) => arc(0, 0, r, i * 1.3 + 0.7, i * 1.3 + 0.7 + TAU * 0.84, 120)), solid: [[0.04, 0.06, 0.045], [-0.07, -0.03, 0.04]], fat: 0.009, turns: () => 3 },
};
/** A word as dots, spread over its letters and in their order from left to right, so that one word flows into the next. At most `across` wide and `tall` high. */
function letters(word, n, across, tall) {
  const paper = document.createElement("canvas"), pen = paper.getContext("2d", { willReadFrequently: true }), face = '600 200px ui-serif, "New York", Constantia, Georgia, serif'; pen.font = face;
  const w = paper.width = Math.max(40, Math.ceil(pen.measureText(word).width) + 40), high = paper.height = 300; pen.font = face; pen.textBaseline = "alphabetic"; pen.fillText(word, 20, 205);
  const seen = pen.getImageData(0, 0, w, high).data, ink = []; for (let x = 0; x < w; x++) for (let y = 0; y < high; y++) if (seen[(y * w + x) * 4 + 3] > 110) ink.push(x * high + y);
  const out = new Float32Array(n * 4); if (!ink.length) return out;
  const scale = Math.min(across / w, tall / 200), picked = new Uint32Array(n).map(() => ink[Math.floor(Math.random() * ink.length)]).sort();
  picked.forEach((at, i) => { const far = Math.random() < 0.05 ? 9 : 1; out.set([(Math.floor(at / high) + Math.random() - w / 2 + gauss() * far) * scale, -(at % high + Math.random() - 140 + gauss() * far) * scale, gauss() * 0.02 * far, Math.random() * 0.3 + (far > 1 ? 0.6 : 0)], i * 4); });
  return out;
}
const gauss = () => (Math.random() + Math.random() + Math.random() + Math.random() - 2) * 1.2;
/** n dots along a shape: x, y, z, and where they stand between the two colours. */
function dots({ lines, solid = [], fat, turns = () => 0, alive = [] }, n) {
  const out = new Float32Array(n * 4), pieces = []; let whole = 0;
  for (const [which, line] of lines.entries()) for (let i = 1; i < line.length; i++) { const [a, b] = [line[i - 1], line[i]], long = Math.hypot(b[0] - a[0], b[1] - a[1]); if (long) { pieces.push([whole, long, a, b, turns(which) * 2]); whole += long; } }
  const filled = solid.length ? Math.floor(n * 0.035) : 0, along = n - filled * solid.length; let k = 0;
  for (let i = 0; i < along; i++) {
    const at = (i + Math.random()) / along * whole; while (k < pieces.length - 1 && pieces[k][0] + pieces[k][1] < at) k++;
    const [start, long, a, b, turn] = pieces[k], v = Math.max(0, Math.min(1, (at - start) / long)), stray = Math.random() < 0.09 ? 4.5 : 1;
    out.set([a[0] + (b[0] - a[0]) * v + gauss() * fat * stray, -(a[1] + (b[1] - a[1]) * v + gauss() * fat * stray), gauss() * (0.02 + fat * 2.4) * stray, turn + (stray > 1 ? 0.75 : Math.random() * 0.3)], i * 4);
  }
  solid.forEach(([x, y, r], s) => { for (let i = 0; i < filled; i++) { const a = Math.random() * TAU, far = Math.sqrt(Math.random()) * r; out.set([x + Math.cos(a) * far, -(y + Math.sin(a) * far), gauss() * 0.02, (alive[s] || 0) * 2 + Math.random() * 0.12], (along + s * filled + i) * 4); } });
  return out;
}

const VERTEX = `#version 300 es
layout(location=0) in vec4 a; layout(location=1) in vec4 b; layout(location=2) in vec4 r;
uniform vec4 uA, uB; uniform vec2 uFlow, uTilt, uMouse; uniform vec3 uBang[8]; uniform float uDust, uToss, uBlink, uRun, uSpin, uMix, uTime, uDraw, uN, uWide, uPx, uGlow, uPush, uBurst; out float light; out float tone;
vec3 place(vec4 s, vec4 how, float flow) {
  vec3 p = s.xyz; float kind = floor(s.w * .5); if (kind > 4.5) p.y = -.0667 * -1. + (p.y - .0667) * uBlink; else if (kind > 3.5) { vec2 mid = vec2(.4111, -.1444), q = p.xy - mid; float k = cos(uToss * 6.283), l = sin(uToss * 6.283); p.xy = mid + vec2(q.x * k - q.y * l, q.x * l + q.y * k); p.y += uToss * (1. - uToss) * 1.5; } else if (kind > .5) { vec2 mid = kind < 1.5 ? vec2(-.4, .02) : kind < 2.5 ? vec2(.3, .02) : vec2(0.), q = p.xy - mid; float far = length(q), by = kind < 2.5 ? -uSpin : uTime * (.16 + .1 * sin(floor(far / .11 + .5) * 2.4)) * (mod(floor(far / .11 + .5), 2.) < .5 ? 1. : -1.); if (kind > 2.5 && flow < -.5) by = -uTime * .09; float k = cos(by), l = sin(by); p.xy = mid + vec2(q.x * k - q.y * l, q.x * l + q.y * k); }
  if (flow > .5) { float row = floor(s.y / .092 + .5), run = .5 + fract(sin(row * 12.9) * 437.5) * 1.3; float group = fract(r.y * 9.) * 5.2; p.x = mod(group - r.w * r.w * .62 + uRun * run, 5.2) - 2.6; p.y += sin(p.x * 2.1 + row * .7) * .05; }
  float c = cos(uTilt.x), d = sin(uTilt.x); p.xz = vec2(p.x * c + p.z * d, p.z * c - p.x * d); c = cos(uTilt.y); d = sin(uTilt.y); p.yz = vec2(p.y * c - p.z * d, p.z * c + p.y * d);
  return p * how.z + vec3(how.xy, 0.);
}
void main() {
  float id = float(gl_VertexID) / uN, late = r.x * .4, f = smoothstep(late, late + .6, uMix), mid = sin(f * 3.14159);
  vec3 p = mix(place(a, uA, uFlow.x), place(b, uB, uFlow.y), f);
  float turn = uTime * .5 + r.y * 6.283;
  p += vec3(sin(id * 21. + turn), cos(id * 17. + turn * .8), sin(id * 13. + turn)) * mid * (.1 + r.z * .16);
  p += vec3(sin(turn * 1.3), cos(turn * 1.1 + r.z * 5.), sin(turn)) * .0045;
  float lens = 1. / (1. - p.z * .55); p.xy *= mix(1., lens, .6);
  vec2 away = p.xy - uMouse; float near = exp(-dot(away, away) * 26.); p.xy += normalize(away + 1e-4) * near * uPush * (.05 + r.w * .16);
  p.xy += (r.yz - .5) * uBurst * (1. + r.w * 3.);
  vec2 thrown = vec2(0.); for (int i = 0; i < 8; i++) if (uBang[i].z < 2.4) { vec2 from = p.xy - uBang[i].xy; float wave = length(from) - uBang[i].z * 1.7, hit = exp(-wave * wave * 34.) * exp(-uBang[i].z * 1.5); thrown += normalize(from + 1e-4) * hit * (.1 + r.w * .34); }
  p.xy += thrown;
  float dust = smoothstep(r.x * .45, r.x * .45 + .55, uDust), swirl = p.x * 2.6 + p.y * 3.4 + r.y * 2.2 + uTime * .9;
  p.xy = mix(p.xy, vec2((r.y * 2. - 1.) * uWide * 1.06, fract(r.z * 7.3 + r.w * 3.1) * 2.12 - 1.06) + vec2(sin(turn * 1.7), cos(turn * 1.4)) * .03, dust) + vec2(cos(swirl), sin(swirl)) * sin(dust * 3.14159) * (.1 + r.w * .22);
  float head = exp(-abs(id - uDraw) * 60.) * step(uDraw, .999), seen = 1. - smoothstep(uDraw - .004, uDraw + .001, id);
  gl_Position = vec4(p.x / uWide, p.y, 0., 1.);
  gl_PointSize = uPx * (.55 + r.w * r.w * 1.9) * lens * (1. + head * 1.6 + near * uPush * .8);
  light = uGlow * mix(mix(uA.w, uB.w, f), .85, dust) * seen * (.32 + r.z * .5) * (.72 + .28 * sin(turn * 2.4)) * (1. + head * 3. + near * uPush); tone = mix(mod(a.w, 2.), mod(b.w, 2.), f) + near * uPush * .5;
}`;
const FRAGMENT = `#version 300 es
precision mediump float; in float light; in float tone; uniform vec3 uWarm, uCool; out vec4 colour;
void main() { vec2 q = gl_PointCoord * 2. - 1.; float d = dot(q, q); if (d > 1.) discard; float k = exp(-d * 3.4) * light; colour = vec4(mix(uWarm, uCool, clamp(tone, 0., 1.)) * k, k); }`;

/** canvas: behind the page. parts: elements with data-line (the shape), data-at="x y size light" and, for narrow windows, data-narrow. Returns false when the browser cannot do it. */
export function line(canvas, parts) {
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: false, premultipliedAlpha: true, powerPreference: "low-power" }); if (!gl) return false;
  const made = [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]].map(([kind, code]) => { const s = gl.createShader(kind); gl.shaderSource(s, code); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; });
  const program = gl.createProgram(); made.forEach((s) => gl.attachShader(program, s)); gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program)); gl.useProgram(program);
  const at = new Proxy({}, { get: (own, name) => (own[name] ??= gl.getUniformLocation(program, name)) });
  const most = innerWidth < 760 ? 20000 : 52000; let n = most;
  // The dots of a shape are mixed within short stretches, so that fewer of them still draw the whole line
  const buffer = (data) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); return b; };
  const shapes = {}, shape = (name) => (shapes[name] ??= buffer(name.startsWith("word") ? letters("hello", most, 1.72 * wide, 0.62) : dots(SHAPES[name], most)));
  const chance = new Float32Array(most * 4).map(() => Math.random()), random = buffer(chance);
  gl.enableVertexAttribArray(0); gl.enableVertexAttribArray(1); gl.enableVertexAttribArray(2); gl.bindBuffer(gl.ARRAY_BUFFER, random); gl.vertexAttribPointer(2, 4, gl.FLOAT, false, 0, 0);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR); gl.uniform3f(at.uWarm, 0.96, 0.86, 0.66); gl.uniform3f(at.uCool, 0.52, 0.68, 0.84);
  let ran = 0, pull = 1, pulling = 1, spin = 0, rush = 3, bangs = Array.from({ length: 8 }, () => [0, 0, 9]), dust = 0, blown = false, stops = [], wide = 1, slow = 0, last = 0, begun = 0, now = 0, whole = 0, burst = 0, scrolled = scrollY; const mouse = { x: 9, y: 9, tx: 9, ty: 9, push: 0, on: false }, tilt = [0, 0];
  function measure() {
    const sharp = Math.min(devicePixelRatio || 1, 2), w = innerWidth, high = canvas.clientHeight || innerHeight; canvas.width = w * sharp; canvas.height = high * sharp; gl.viewport(0, 0, canvas.width, canvas.height); wide = w / high;
    gl.uniform1f(at.uWide, wide); gl.uniform1f(at.uPx, Math.max(1.5, high / 1000 * 2.5) * sharp * (w < 760 ? 0.95 : 1));
    const narrow = w < 900;
    stops = parts.filter((part) => part.getClientRects().length).map((part) => {      /* some parts are not shown at every level of detail */ const box = part.getBoundingClientRect(), [x, y, size, glow] = ((narrow && part.dataset.narrow) || part.dataset.at).split(" ").map(Number); return { part, name: part.dataset.line, mid: box.top + scrollY + Math.min(box.height, high * 1.6) / 2, how: [x * wide, y, size, glow], flow: SHAPES[part.dataset.line].flow || (part.dataset.line === "galaxy" ? -1 : 0) }; });
  }
  function frame(time) {
    if (document.hidden) { last = 0; return; }
    requestAnimationFrame(frame);
    const dt = last ? Math.min(0.05, (time - last) / 1000) : 0.016; if (last && time - last > 26 && time - begun > 4000) { if (++slow > 50 && n > 9000) { n = Math.floor(n * 0.7); slow = 0; } } else slow = Math.max(0, slow - 0.5);
    last = time; begun ||= time; now += dt; draw(Math.min(1, (time - begun) / 2600), dt);
  }
  const swaps = new Map(), swapped = (stop, s) => ({ ...stop, name: s.name, flow: SHAPES[s.name].flow || 0, how: [s.how[0] * wide, ...s.how.slice(1)] }), other = (stop) => { const s = swaps.get(stop.part); return s && s.at > 0.5 ? swapped(stop, s) : stop; };
  function draw(drawn, dt) {
    const middle = scrollY + innerHeight / 2; let i = 0; while (i < stops.length - 2 && stops[i + 1].mid < middle) i++;
    let a = other(stops[i]), b = other(stops[i + 1] || stops[i]); const v = Math.max(0, Math.min(1, (middle - a.mid) / (b.mid - a.mid || 1))), swap = swaps.get(stops[i].part); let mix = Math.max(0, Math.min(1, (v - 0.28) / 0.44));
    for (const s of swaps.values()) s.at = Math.max(0, Math.min(1, s.at + (s.on ? dt : -dt) / (s.quick || 1.5)));
    if (swap && swap.at > 0 && swap.at < 1 && mix < 0.02) { a = stops[i]; b = swapped(stops[i], swap); mix = swap.at; }
    const ease = 1 - Math.exp(-dt * 7); mouse.x += (mouse.tx - mouse.x) * ease; mouse.y += (mouse.ty - mouse.y) * ease; mouse.push += ((mouse.on ? 1 : 0) - mouse.push) * ease; burst *= Math.exp(-dt * 3.2);
    const aim = mouse.on ? [mouse.tx / wide * 0.32, mouse.ty * 0.2] : [Math.sin(now * 0.35) * 0.16, Math.sin(now * 0.27) * 0.06]; tilt[0] += (aim[0] - tilt[0]) * ease * 0.5; tilt[1] += (aim[1] - tilt[1]) * ease * 0.5;
    const ends = drawn * drawn * (3 - 2 * drawn);
    gl.bindBuffer(gl.ARRAY_BUFFER, shape(a.name)); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0); gl.bindBuffer(gl.ARRAY_BUFFER, shape(b.name)); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 0, 0);
    gl.uniform4f(at.uA, ...a.how); gl.uniform4f(at.uB, ...b.how); gl.uniform2f(at.uFlow, a.flow, b.flow); gl.uniform2f(at.uTilt, ...tilt); gl.uniform2f(at.uMouse, mouse.x, mouse.y);
    pull += (pulling - pull) * Math.min(1, dt * 6); ran += dt * pull; gl.uniform1f(at.uRun, ran); { if (drawn < 1) whole = now; const v = (now - whole + 3.4) % 5.2, t = Math.max(0, Math.min(1, (v - 4) / 1.05)), k = now % 3.7; gl.uniform1f(at.uToss, drawn < 1 ? 0 : t);      /* the first throw begins 0.6 s after the line is whole, and never in the middle */ gl.uniform1f(at.uBlink, k < 0.16 ? 0.12 : 1); } spin = (spin + dt * rush) % (Math.PI * 200); for (const one of bangs) one[2] += dt; dust = Math.max(0, Math.min(1, dust + (blown ? dt / 0.4 : -dt / 1.3))); gl.uniform1f(at.uSpin, spin); gl.uniform3fv(at.uBang, bangs.flat()); gl.uniform1f(at.uDust, dust); gl.uniform1f(at.uMix, mix); gl.uniform1f(at.uTime, now); gl.uniform1f(at.uDraw, ends >= 1 ? 1.1 : ends); gl.uniform1f(at.uN, most); gl.uniform1f(at.uPush, mouse.push); gl.uniform1f(at.uBurst, burst); gl.uniform1f(at.uGlow, 0.95 * Math.min(1.7, Math.sqrt(most / n)));
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    if (n >= most) gl.drawArrays(gl.POINTS, 0, most); else for (let k = 0, piece = 256, part = Math.ceil(256 * n / most); k < most; k += piece) gl.drawArrays(gl.POINTS, k, Math.min(part, most - k));
  }
  const point = (x, y) => { mouse.tx = (x / innerWidth * 2 - 1) * wide; mouse.ty = 1 - y / (canvas.clientHeight || innerHeight) * 2; if (!mouse.on) { mouse.x = mouse.tx; mouse.y = mouse.ty; } mouse.on = true; };
  measure(); addEventListener("resize", () => { measure(); if (still.matches) draw(1, 0); }); new ResizeObserver(measure).observe(document.body);
  // The words of a part: the one that is not seen gets the new letters, and then they change places
  let next = null, on = false; const put = (name, word) => { if (shapes[name]) gl.deleteBuffer(shapes[name]); shapes[name] = buffer(letters(word, most, 1.72 * wide, 0.62)); };
  function write(part, word) {
    const s = swaps.get(part), stop = stops.find((one) => one.part === part); if (!stop) return;
    if (s && s.at > 0 && s.at < 1) { if (!next) setTimeout(function look() { const now = swaps.get(part); if (now.at > 0 && now.at < 1) return setTimeout(look, 80); const word = next; next = null; write(part, word); }, 80); next = word; return; }
    on = !on; put(on ? "word1" : "word0", word); swaps.set(part, { at: on ? 0 : 1, name: "word1", how: [stop.how[0] / wide, ...stop.how.slice(1)], on, quick: 0.85 });
  }
  if (still.matches) { const paint = () => draw(1, 0); paint(); addEventListener("scroll", () => requestAnimationFrame(paint), { passive: true }); return { burst() {}, dust() {}, swap() {}, rush() {}, flow() {}, count: most, write(part, word) { put("word0", word); paint(); } }; }
  addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") point(e.clientX, e.clientY); }, { passive: true }); document.documentElement.addEventListener("pointerleave", () => { mouse.on = false; });
  addEventListener("touchmove", (e) => { point(e.touches[0].clientX, e.touches[0].clientY); }, { passive: true }); addEventListener("touchend", () => { mouse.on = false; });
  addEventListener("pointerdown", (e) => { if (e.target.closest("a, button, input, summary, canvas, pre")) return; bangs.pop(); bangs.unshift([(e.clientX / innerWidth * 2 - 1) * wide, 1 - e.clientY / (canvas.clientHeight || innerHeight) * 2, 0]);      /* the oldest makes room */ }, { passive: true });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { last = 0; requestAnimationFrame(frame); } });
  canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); canvas.hidden = true; });
  requestAnimationFrame(frame);
  return { write, burst(strong = 0.5) { burst = strong; }, /** Blows all dots over the window, and lets them gather again. */ dust(on) { blown = on; }, /** Bends the shape of a part into another one, and back. */ swap(part, name, how, on) { swaps.set(part, { at: 0, ...swaps.get(part), name, how, on }); }, rush(v) { rush = v; }, flow(on) { pulling = on ? 1 : 0.015; }, get count() { return n; } };
}
