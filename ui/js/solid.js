// Shows a 3D model (a .glb file) that can be turned with the mouse. Only what our own models hold: triangles, one picture for the colours, and how rough or metallic it is.
import { h } from "./util.js";

const SIZES = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array }, PARTS = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

/** Takes a .glb apart. Throws an Error with a sentence when it is none, or a broken one. */
export function unpack(buffer) {
  const view = new DataView(buffer), broken = () => new Error("This 3D model cannot be read."); if (buffer.byteLength < 20 || view.getUint32(0, true) !== 0x46546c67) throw broken();
  let at = 12, json = null, bin = null; while (at + 8 <= buffer.byteLength) { const long = view.getUint32(at, true), kind = view.getUint32(at + 4, true); if (at + 8 + long > buffer.byteLength) throw broken(); if (kind === 0x4e4f534a) json = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, at + 8, long))); else if (kind === 0x004e4942) bin = at + 8; at += 8 + long; }
  if (!json || bin === null) throw broken();
  const read = (number) => {
    const a = json.accessors?.[number], b = json.bufferViews?.[a?.bufferView]; if (!a || !b || !SIZES[a.componentType]) throw broken(); const Kind = SIZES[a.componentType], n = PARTS[a.type], from = bin + (b.byteOffset || 0) + (a.byteOffset || 0), step = b.byteStride || n * Kind.BYTES_PER_ELEMENT, out = new Kind(a.count * n);
    if (from + step * (a.count - 1) + n * Kind.BYTES_PER_ELEMENT > buffer.byteLength) throw broken();
    if (step === n * Kind.BYTES_PER_ELEMENT) out.set(new Kind(buffer.slice(from, from + out.byteLength))); else for (let i = 0; i < a.count; i++) out.set(new Kind(buffer.slice(from + i * step, from + i * step + n * Kind.BYTES_PER_ELEMENT)), i * n);
    return out;
  };
  const picture = (texture) => { const image = json.images?.[json.textures?.[texture?.index]?.extensions?.EXT_texture_webp?.source ?? json.textures?.[texture?.index]?.source], b = json.bufferViews?.[image?.bufferView]; return b ? new Blob([new Uint8Array(buffer, bin + (b.byteOffset || 0), b.byteLength)], { type: image.mimeType || "image/png" }) : null; };
  return (json.meshes || []).flatMap((mesh) => mesh.primitives).map((p) => {
    const place = read(p.attributes.POSITION), index = p.indices === undefined ? Uint32Array.from({ length: place.length / 3 }, (_, i) => i) : Uint32Array.from(read(p.indices)), skin = json.materials?.[p.material]?.pbrMetallicRoughness || {};
    let normal = p.attributes.NORMAL === undefined ? null : read(p.attributes.NORMAL);
    if (!normal) { normal = new Float32Array(place.length); for (let i = 0; i < index.length; i += 3) { const [a, b, c] = [index[i] * 3, index[i + 1] * 3, index[i + 2] * 3], u = [0, 1, 2].map((k) => place[b + k] - place[a + k]), v = [0, 1, 2].map((k) => place[c + k] - place[a + k]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; for (const q of [a, b, c]) for (let k = 0; k < 3; k++) normal[q + k] += n[k]; } }
    return { place, normal, spot: p.attributes.TEXCOORD_0 === undefined ? null : read(p.attributes.TEXCOORD_0), index, colour: skin.baseColorFactor || [1, 1, 1, 1], paint: picture(skin.baseColorTexture), rough: picture(skin.metallicRoughnessTexture) };
  });
}

const VERTEX = `#version 300 es
in vec3 place, normal; in vec2 spot; uniform mat4 turn, eye; out vec3 n, p; out vec2 t;
void main() { vec4 w = turn * vec4(place, 1.); p = w.xyz; n = mat3(turn) * normal; t = spot; gl_Position = eye * w; }`;
const FRAGMENT = `#version 300 es
precision highp float; in vec3 n, p; in vec2 t; uniform sampler2D paint, rough; uniform vec4 colour; uniform float painted, from; out vec4 o;
vec3 line(vec3 c) { return pow(c, vec3(2.2)); }
void main() {
  vec3 N = normalize(n), V = normalize(vec3(0., 0., from) - p); if (dot(N, V) < 0.) N = -N;
  vec3 base = painted > .5 ? line(texture(paint, t).rgb) * colour.rgb : colour.rgb; vec3 m = painted > .5 ? texture(rough, t).rgb : vec3(1., .8, 0.); float r = clamp(m.g, .08, 1.), metal = m.b;
  vec3 F0 = mix(vec3(.04), base, metal), body = base * (1. - metal), sum = body * mix(vec3(.17, .15, .14), vec3(.5, .54, .6), N.y * .5 + .5) + F0 * mix(.25, .8, N.y * .5 + .5) * (1. - r * .6);
  vec3 L[3]; L[0] = normalize(vec3(.6, .9, .8)); L[1] = normalize(vec3(-.9, .2, .5)); L[2] = normalize(vec3(.1, .5, -1.)); vec3 C[3]; C[0] = vec3(2.1, 2., 1.85); C[1] = vec3(.55, .62, .75); C[2] = vec3(.8, .75, .7);
  for (int i = 0; i < 3; i++) { vec3 H = normalize(L[i] + V); float d = max(dot(N, L[i]), 0.), h = max(dot(N, H), 0.), a = r * r, q = h * h * (a * a - 1.) + 1.; vec3 F = F0 + (1. - F0) * pow(1. - max(dot(H, V), 0.), 5.); sum += C[i] * d * (body * .9 + F * a * a / (4. * q * q * max(.15, dot(N, V)))); }
  sum = sum / (1. + sum * .28); o = vec4(pow(sum, vec3(1. / 2.2)), 1.);
}`;
const mult = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };

/** A box with the model in it. Drag turns it, the wheel goes nearer, a double click puts it back. It turns by itself until somebody takes hold of it. */
export function solid(address, { label = "3D model" } = {}) {
  const canvas = h("canvas", { class: "solid-view", tabindex: "0", role: "img", "aria-label": `${label}. Drag to turn it` }), note = h("p", { class: "solid-note faint small", role: "status" }, "Opening…"), node = h("div", { class: "solid-box" }, canvas, note);
  let gl = null, parts = [], size = 1, middle = [0, 0, 0], yaw = 0.6, pitch = 0.25, near = 1, held = null, alone = !matchMedia("(prefers-reduced-motion: reduce)").matches, due = 0, last = 0, seen = false, ended = false; const made = { triangles: 0, painted: false, ready: false, trouble: "" };
  const fail = (words) => { made.trouble = words; note.textContent = words; note.hidden = false; };
  async function texture(blob, flat) { const t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); if (!blob) { gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(flat)); return t; } const image = await createImageBitmap(blob, { colorSpaceConversion: "none", premultiplyAlpha: "none" }); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image); image.close(); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); return t; }
  async function open() {
    gl = canvas.getContext("webgl2", { antialias: true, alpha: true, preserveDrawingBuffer: true }); if (!gl) return fail("This computer cannot show 3D here. The file itself is fine: open it with another program.");
    const answer = await fetch(address); if (!answer.ok) return fail("This 3D model is gone."); const meshes = unpack(await answer.arrayBuffer()); if (ended) return undefined;
    const program = gl.createProgram(); for (const [kind, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) { const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(program, s); } gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return fail("This graphics chip cannot show it. The file itself is fine."); gl.useProgram(program);
    const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity]; for (const m of meshes) for (let i = 0; i < m.place.length; i++) { const k = i % 3; low[k] = Math.min(low[k], m.place[i]); high[k] = Math.max(high[k], m.place[i]); } middle = low.map((v, k) => (v + high[k]) / 2); size = Math.hypot(...low.map((v, k) => high[k] - v)) / 2 || 1;
    for (const m of meshes) {
      const vao = gl.createVertexArray(); gl.bindVertexArray(vao); for (const [name, data, n] of [["place", m.place, 3], ["normal", m.normal, 3], ["spot", m.spot, 2]]) { const spot = gl.getAttribLocation(program, name); if (spot < 0 || !data) continue; gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); gl.enableVertexAttribArray(spot); gl.vertexAttribPointer(spot, n, data instanceof Float32Array ? gl.FLOAT : data instanceof Uint16Array ? gl.UNSIGNED_SHORT : gl.UNSIGNED_BYTE, !(data instanceof Float32Array), 0, 0); }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, m.index, gl.STATIC_DRAW); const painted = Boolean(m.paint && m.spot); parts.push({ vao, n: m.index.length, colour: m.colour, painted, paint: await texture(m.paint, [255, 255, 255, 255]), rough: await texture(m.rough, [255, 200, 0, 255]) }); made.triangles += m.index.length / 3; made.painted ||= painted;
    }
    if (ended) return undefined; parts.program = program; made.ready = true; note.hidden = true; return wake();
  }
  function paint() {
    const ratio = Math.min(devicePixelRatio || 1, 2), w = Math.round(canvas.clientWidth * ratio), t = Math.round(canvas.clientHeight * ratio); if (!w || !t) return; if (canvas.width !== w || canvas.height !== t) { canvas.width = w; canvas.height = t; }
    const s = 1 / size, [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)], from = 3.1 * near, f = 1 / Math.tan(0.36) * Math.min(1, w / t), at = (n) => gl.getUniformLocation(parts.program, n);
    const shift = new Float32Array([s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, ...middle.map((v) => -v * s), 1]), around = new Float32Array([cy, 0, -sy, 0, 0, 1, 0, 0, sy, 0, cy, 0, 0, 0, 0, 1]), over = new Float32Array([1, 0, 0, 0, 0, cp, sp, 0, 0, -sp, cp, 0, 0, 0, 0, 1]), turn = mult(over, mult(around, shift));
    const close = Math.max(0.02, from - 1.3), far = from + 1.3, eye = mult(new Float32Array([f * t / w, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + close) / (close - far), -1, 0, 0, 2 * far * close / (close - far), 0]), new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, -from, 1]));
    gl.viewport(0, 0, w, t); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.uniformMatrix4fv(at("turn"), false, turn); gl.uniformMatrix4fv(at("eye"), false, eye); gl.uniform1f(at("from"), from); gl.uniform1i(at("paint"), 0); gl.uniform1i(at("rough"), 1);
    for (const p of parts) { gl.bindVertexArray(p.vao); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, p.paint); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, p.rough); gl.uniform4fv(at("colour"), p.colour); gl.uniform1f(at("painted"), p.painted ? 1 : 0); gl.drawElements(gl.TRIANGLES, p.n, gl.UNSIGNED_INT, 0); }
  }
  function loop(time) { due = 0; if (!node.isConnected && seen) return done(); seen ||= node.isConnected; const dt = Math.min(0.05, (time - last) / 1000 || 0); last = time; if (alone && !document.hidden) yaw += dt * 0.5; paint(); if (alone) wake(); return undefined; }
  const wake = () => { if (!due && made.ready && !ended) due = requestAnimationFrame(loop); };
  /** The graphics chip only keeps a few of these: this one gives its place back. */
  function done() { if (ended) return; ended = true; cancelAnimationFrame(due); watch.disconnect(); gl?.getExtension("WEBGL_lose_context")?.loseContext(); parts = []; }
  const watch = new ResizeObserver(wake); watch.observe(canvas);
  canvas.addEventListener("pointerdown", (e) => { held = [e.clientX, e.clientY]; alone = false; canvas.setPointerCapture(e.pointerId); }); canvas.addEventListener("pointerup", () => { held = null; }); canvas.addEventListener("pointercancel", () => { held = null; });
  const move = (x, y) => { yaw += x; pitch = Math.max(-1.5, Math.min(1.5, pitch + y)); alone = false; wake(); };
  canvas.addEventListener("pointermove", (e) => { if (!held) return; move((e.clientX - held[0]) * 0.01, (e.clientY - held[1]) * 0.01); held = [e.clientX, e.clientY]; });
  canvas.addEventListener("wheel", (e) => { e.preventDefault(); near = Math.max(0.35, Math.min(2.5, near * Math.exp(e.deltaY * 0.001))); wake(); }, { passive: false });
  canvas.addEventListener("dblclick", () => { yaw = 0.6; pitch = 0.25; near = 1; wake(); });
  canvas.addEventListener("keydown", (e) => { const by = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, -0.15], ArrowDown: [0, 0.15] }[e.key]; if (by) { e.preventDefault(); move(...by); } });
  open().catch((error) => fail(error.message || "This 3D model cannot be read."));
  return { node, now: () => ({ ...made, yaw, pitch, near, alone, ended }), done };
}
