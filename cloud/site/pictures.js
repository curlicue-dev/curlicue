// Pictures on the phone: those of the own PC, and new ones. The PC makes them, and sends small copies.
import { h, icon, toast } from "./js/util.js";

const SHAPES = { square: "Square", tall: "Upright", wide: "Wide" };

/** say: asks the PC. again: draws the page anew. */
export function gallery(say, again) {
  const small = new Map(), asked = new Set(); let view = null, painters = [], waits = false, painter = "", shape = "square", open = null;
  const words = h("textarea", { rows: 1, placeholder: "Describe a picture…", "aria-label": "Describe a picture", oninput: () => { words.style.height = "auto"; words.style.height = `${words.scrollHeight}px`; buttons(); } });
  const MOST = 2000, long = () => words.value.trim().replace(/\s+/g, " ").length, counted = h("div", { class: "counted", role: "status", hidden: true });      // the PC takes no more
  const pick = h("select", { "aria-label": "Model", onchange: () => { painter = pick.value; } }), form = h("select", { "aria-label": "Shape", onchange: () => { shape = form.value; } }, Object.entries(SHAPES).map(([key, name]) => h("option", { value: key }, name)));
  const go = h("button", { class: "main round", onclick: () => {
    if (view?.working) return say("halt");
    waits = true; buttons(); say("make", { prompt: words.value.trim(), model: painter, shape }); setTimeout(() => { waits = false; buttons(); }, 8000);
  } });
  const foot = h("div", { class: "box" }, words, counted, h("div", { class: "row" }, form, h("div", { class: "grow" }, pick), go));
  const making = h("div", { class: "tile making" }, h("div", { class: "busy" }), h("div", { class: "bar" }, h("i"))), grid = h("div", { class: "tiles" }); let shown = "";
  function buttons() { const stop = view?.working; go.replaceChildren(icon(stop ? "stop" : "send")); go.setAttribute("aria-label", stop ? "Stop" : "Make it"); const n = long(); go.disabled = waits || (!stop && (n < 3 || n > MOST)); counted.hidden = !n; counted.classList.toggle("over", n > MOST); counted.textContent = `${n.toLocaleString("en")} of ${MOST.toLocaleString("en")} characters${n > MOST ? ". Make it shorter" : ""}`; }

  // Only what is on the screen is fetched
  const eye = new IntersectionObserver((seen) => { for (const e of seen) if (e.isIntersecting) { const name = e.target.dataset.name; if (!small.has(name) && !asked.has(name)) { asked.add(name); say("see", { name }); } } }, { rootMargin: "120px" });
  const tiles = new Map();
  function tile(p) {
    let t = tiles.get(p.name);
    if (!t) { t = h("button", { class: "tile", "data-name": p.name, "aria-label": p.prompt || "A picture", onclick: () => look(p) }); tiles.set(p.name, t); eye.observe(t); }
    if (small.has(p.name) && !t.firstChild) t.append(h("img", { src: small.get(p.name), alt: "" }));
    return t;
  }
  function look(p) {
    const img = h("img", { src: small.get(p.name) || "", alt: p.prompt || "A picture" }), before = document.activeElement;
    const close = () => { open = null; sheet.remove(); before?.focus?.(); }, save = h("button", { class: "main", disabled: true, onclick: () => share(p, img.src) }, icon("save"), "Save");
    const sheet = h("div", { class: "viewer", role: "dialog", "aria-modal": "true", "aria-label": "Picture", onkeydown: (e) => { if (e.key === "Escape") close(); } }, h("div", { class: "row" }, h("button", { class: "plain round", "aria-label": "Close", onclick: close }, icon("cross")), h("div", { class: "grow" }), p.prompt && h("button", { onclick: () => { words.value = p.prompt; words.dispatchEvent(new Event("input")); close(); } }, "Use its words"), save), h("div", { class: "whole" }, img), p.prompt && h("p", { class: "faint" }, p.prompt));
    open = { name: p.name, show: (data) => { img.src = data; save.disabled = false; } }; document.body.append(sheet); sheet.querySelector("button").focus(); say("see", { name: p.name, big: true });
  }
  async function share(p, data) {
    const bytes = Uint8Array.from(atob(data.split(",")[1]), (c) => c.charCodeAt(0)), file = new File([bytes], `${p.name.replace(/\.\w+$/, "")}.jpg`, { type: "image/jpeg" });
    if (navigator.canShare?.({ files: [file] })) try { return await navigator.share({ files: [file] }); } catch (error) { if (error.name === "AbortError") return; }
    const link = h("a", { href: data, download: file.name }); document.body.append(link); link.click(); link.remove();
  }

  return {
    foot, buttons,
    get ready() { return painters.length > 0; },
    models(list) { painters = list || []; if (!painters.some((p) => p.key === painter)) painter = painters[0]?.key || ""; pick.replaceChildren(...painters.map((p) => h("option", { value: p.key }, p.name))); pick.value = painter; },
    /** What the PC said. true: it was about pictures. */
    hear(d) {
      if (d.t === "pictures" || d.t === "painting") {
        const was = view?.working; view = { ...view, ...d }; waits = false;
        if (view.working && !was) { words.value = ""; words.style.height = "auto"; }
        if (d.t === "pictures") for (const [name, t] of tiles) if (!d.list.some((p) => p.name === name)) { eye.unobserve(t); tiles.delete(name); small.delete(name); asked.delete(name); }
        if (view.problem && was && !view.working) toast(view.problem); again(); return true;
      }
      if (d.t === "seen") { if (d.big) { if (open?.name === d.name) open.show(d.data); } else { small.set(d.name, d.data); const t = tiles.get(d.name); if (t && !t.firstChild) t.append(h("img", { src: d.data, alt: "" })); } return true; }
      return false;
    },
    failed() { waits = false; buttons(); }, lost() { asked.clear(); for (const name of small.keys()) asked.add(name); },
    /** Always the same grid, so that pictures do not blink while a new one is made. */
    page() {
      if (!view?.list) return h("p", { class: "busy" }, "Fetching your pictures");
      const part = view.steps ? view.step / view.steps : 0, key = JSON.stringify([view.working, view.list.map((p) => p.name)]);
      if (key !== shown) { shown = key; grid.replaceChildren(...[view.working && making, ...view.list.map(tile), !view.list.length && !view.working && h("p", { class: "faint" }, "Nothing here yet. Describe a picture below.")].filter(Boolean)); }
      making.firstChild.textContent = view.step ? `${Math.round(part * 100)}%` : view.status || "Starting"; making.lastChild.style.setProperty("--part", part);
      return grid;
    },
  };
}
