// The picture to start from, in the Image section: pick, drop or paste one, and paint over the part that may change.
import { h, icon, toast } from "./util.js";

const TYPES = /^image\/(png|jpeg|webp|gif|bmp|avif)$/;
const read = (file) => new Promise((done, bad) => { const r = new FileReader(); r.onload = () => done(r.result); r.onerror = bad; r.readAsDataURL(file); });
const load = (address) => new Promise((done, bad) => { const image = new Image(); image.onload = () => done(image); image.onerror = bad; image.src = address; });

/** changed(): something about it is different now. shaped(kind): which shape is nearest to the new picture. */
export function starter({ changed, shaped }) {
  let image = null, strokes = [], brush = 0.09, wide = 1, can = false, painting = null;
  const chooser = h("input", { type: "file", accept: "image/*", hidden: true, onchange: () => { take(chooser.files[0]); chooser.value = ""; } });
  const under = h("canvas", {}), over = h("canvas", { class: "mask" }), words = h("span", { class: "grow small muted" });
  const sizes = h("div", { class: "segments", role: "group", "aria-label": "Brush" }, [[0.04, "Fine"], [0.09, "Medium"], [0.18, "Broad"]].map(([size, name]) => h("button", { class: "small", onclick: () => { brush = size; draw(); }, "data-size": size }, name)));
  const undo = h("button", { class: "small quiet", onclick: () => { strokes.pop(); draw(); } }, icon("again"), "Undo"), clean = h("button", { class: "small quiet", onclick: () => { strokes = []; draw(); } }, "Change all of it");
  const drop = h("button", { class: "start-drop", onclick: () => chooser.click() }, icon("image"), h("b", {}, "Choose a picture"), h("span", { class: "small muted" }, "or drop or paste one here"));
  const board = h("div", { class: "start-board" }, h("div", { class: "start-canvas" }, under, over), h("div", { class: "row wrap" }, words, sizes, undo, clean, h("button", { class: "small", onclick: () => chooser.click() }, "Another picture"), h("button", { class: "icon quiet", "aria-label": "Take the picture away", title: "Take the picture away", onclick: () => { image = null; strokes = []; draw(); changed(); } }, icon("cross"))));
  const node = h("div", { class: "start", hidden: true }, chooser, drop, board);

  async function take(file) { if (!file) return; if (!TYPES.test(file.type)) return toast("Pick a picture: PNG, JPG or WebP."); if (file.size > 60e6) return toast("That picture is too big."); await use(await read(file)); }
  /** address: a data: address, or one of the app itself. */
  async function use(address) {
    try { image = await load(address); } catch { return toast("That picture cannot be opened."); }
    strokes = []; delete node.dataset.key;                     // the same shape as the picture before it has to be drawn all the same
    const ratio = image.naturalWidth / image.naturalHeight; shaped(ratio > 1.18 ? "wide" : ratio < 0.85 ? "tall" : "square"); changed();
  }
  /** Fills the whole canvas with the picture: what sticks out at the edges is cut off, nothing is stretched. */
  function cover(canvas, w, hgt) {
    canvas.width = w; canvas.height = hgt;
    const by = Math.max(w / image.naturalWidth, hgt / image.naturalHeight), iw = image.naturalWidth * by, ih = image.naturalHeight * by, pen = canvas.getContext("2d");
    pen.fillStyle = "#fff"; pen.fillRect(0, 0, w, hgt); pen.imageSmoothingQuality = "high"; pen.drawImage(image, (w - iw) / 2, (hgt - ih) / 2, iw, ih);
  }
  function paint(canvas, w, hgt, colour, grow = 0) {
    const pen = canvas.getContext("2d"); pen.strokeStyle = pen.fillStyle = colour; pen.lineCap = pen.lineJoin = "round";
    for (const s of strokes) { pen.lineWidth = s.size * w + grow; pen.beginPath(); s.points.forEach(([x, y], i) => (i ? pen.lineTo(x * w, y * hgt) : pen.moveTo(x * w, y * hgt))); if (s.points.length === 1) pen.lineTo(s.points[0][0] * w + 0.1, s.points[0][1] * hgt); pen.stroke(); }
  }
  const tint = () => { over.width = under.width; over.height = under.height; paint(over, over.width, over.height, getComputedStyle(node).getPropertyValue("--accent")); };
  function draw() {
    drop.hidden = Boolean(image); board.hidden = !image;
    if (!image) return;
    const long = 760; cover(under, Math.round(wide >= 1 ? long : long * wide), Math.round(wide >= 1 ? long / wide : long)); tint();
    sizes.hidden = !can; undo.hidden = clean.hidden = !can || !strokes.length; over.classList.toggle("off", !can);
    for (const b of sizes.children) b.setAttribute("aria-pressed", String(Number(b.dataset.size) === brush));
    words.textContent = !can ? "" : strokes.length ? "Only the painted part changes." : "Paint over a part to change only that.";
  }
  const at = (event) => { const r = over.getBoundingClientRect(); return [(event.clientX - r.left) / r.width, (event.clientY - r.top) / r.height]; };
  over.addEventListener("pointerdown", (event) => { if (!can || event.button) return; over.setPointerCapture(event.pointerId); painting = { size: brush, points: [at(event)] }; strokes.push(painting); tint(); });
  over.addEventListener("pointermove", (event) => { if (painting) { painting.points.push(at(event)); tint(); } });
  for (const name of ["pointerup", "pointercancel"]) over.addEventListener(name, () => { if (painting) { painting = null; draw(); } });

  return {
    node, take, use,
    get has() { return Boolean(image); },
    /** ratio: width by height of what is made. masks: may the user paint? */
    show(on, ratio, masks) { const key = `${ratio} ${masks}`; node.hidden = !on; if (on && (node.dataset.key !== key || !image || board.hidden)) { node.dataset.key = key; if (wide !== ratio) strokes = []; wide = ratio; can = masks; draw(); } },
    /** What a model looks at that improves the words: the picture and, when something was painted, one that shows what may change: that part inside a red line, the rest paler. */
    seen([w, hgt]) {
      if (!image) return {};
      const by = Math.min(1, 1024 / Math.max(w, hgt)), fresh = () => { const c = document.createElement("canvas"); cover(c, Math.round(w * by), Math.round(hgt * by)); return c; };
      const plain = fresh(), out = { photo: plain.toDataURL("image/png") };
      if (!can || !strokes.length) return out;
      const mark = fresh(), pen = mark.getContext("2d"), layer = (grow, colour) => { const c = document.createElement("canvas"); c.width = plain.width; c.height = plain.height; paint(c, c.width, c.height, colour, grow); return c; };
      pen.fillStyle = "#fff"; pen.fillRect(0, 0, mark.width, mark.height); pen.globalAlpha = 0.6; pen.drawImage(plain, 0, 0); pen.globalAlpha = 1;      // MEASURED: with a grey and dark rest, a model described the whole picture as grey and dark
     
      pen.drawImage(layer(Math.max(6, plain.width / 90), "#f00"), 0, 0);
      const part = layer(0, "#fff"), over = part.getContext("2d"); over.globalCompositeOperation = "source-in"; over.drawImage(plain, 0, 0);
      pen.drawImage(part, 0, 0);
      return { ...out, marked: mark.toDataURL("image/png") };
    },
    clear() { image = null; strokes = []; draw(); },
    /** What the server gets: the picture in the right size and, when something was painted, what may change in white. */
    get([w, hgt]) {
      if (!image) return {};
      const canvas = document.createElement("canvas"); cover(canvas, w, hgt);
      const out = { start: canvas.toDataURL("image/png") };
      if (can && strokes.length) { const pen = canvas.getContext("2d"); pen.fillStyle = "#000"; pen.fillRect(0, 0, w, hgt); paint(canvas, w, hgt, "#fff"); out.mask = canvas.toDataURL("image/png"); }
      return out;
    },
  };
}
