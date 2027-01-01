// Pictures and videos on the phone: those of the own PC, and new ones. The PC makes them, and sends small copies. A video comes in pieces.
import { h, icon, toast } from "./js/util.js";

const SHAPES = { square: "Square", tall: "Upright", wide: "Wide" };

const isFilm = (p) => p.name.endsWith(".webm"), plays = () => Boolean(document.createElement("video").canPlayType('video/webm; codecs="vp8"'));

/** say: asks the PC. again: draws the page anew. smaller: makes a photo small enough to send. */
export function gallery(say, again, smaller) {
  const small = new Map(), asked = new Set(); let view = null, painters = [], waits = false, painter = "", shape = "square", open = null, movers = [], mover = "", film = false, seconds = 0, start = "";
  const words = h("textarea", { rows: 1, placeholder: "Describe a picture…", "aria-label": "Describe a picture", oninput: () => { words.style.height = "auto"; words.style.height = `${words.scrollHeight}px`; buttons(); } });
  const MOST = 2000, long = () => words.value.trim().replace(/\s+/g, " ").length, counted = h("div", { class: "counted", role: "status", hidden: true });      // the PC takes no more
  const pick = h("select", { "aria-label": "Model", onchange: () => { if (film) { mover = pick.value; choices(); } else painter = pick.value; buttons(); } }), form = h("select", { "aria-label": "Shape", onchange: () => { shape = form.value; } }, Object.entries(SHAPES).map(([key, name]) => h("option", { value: key }, name)));
  const kind = () => movers.find((m) => m.key === mover) || {}, lines = () => Boolean(view?.queued);      // an older Curlicue on the PC has no line to wait in
  const go = h("button", { class: "main round", onclick: () => {
    if (view?.working && !lines()) return say("halt");
    waits = mine = true; buttons(); say("make", { prompt: words.value.trim(), model: film ? mover : painter, shape, ...(film ? { makes: "video", seconds, start } : {}) }); setTimeout(() => { waits = false; buttons(); }, 8000);
  } });
  const halt = h("button", { class: "round", hidden: true, "aria-label": "Stop", onclick: () => say("halt") }, icon("stop"));
  const long_ = h("select", { "aria-label": "Length", hidden: true, onchange: () => { seconds = Number(long_.value); } });
  const file = h("input", { type: "file", accept: "image/*", hidden: true, onchange: async () => { const one = file.files[0]; file.value = ""; if (!one) return; try { start = await smaller(one); } catch { toast("That picture cannot be used."); } choices(); buttons(); } });
  const first = h("button", { class: "plain first", hidden: true, onclick: () => { if (start) { start = ""; choices(); buttons(); } else file.click(); } });
  const both = h("div", { class: "both", role: "group", "aria-label": "What to make", hidden: true }, [["Picture", false], ["Video", true]].map(([name, value]) => h("button", { class: "plain", onclick: () => { film = value; choices(); buttons(); } }, name)));
  const foot = h("div", { class: "box" }, both, words, counted, first, file, h("div", { class: "row" }, form, long_, h("div", { class: "grow" }, pick), halt, go));
  /** What can be chosen: a video has a length, and may begin with a photo. */
  function choices() {
    if (!movers.length) film = false; else if (!painters.length) film = true;
    if (!painters.some((p) => p.key === painter)) painter = painters[0]?.key || "";
    if (!movers.some((m) => m.key === mover)) mover = movers[0]?.key || "";
    both.hidden = !painters.length || !movers.length; [...both.children].forEach((b, i) => b.setAttribute("aria-pressed", String(film === Boolean(i))));
    pick.replaceChildren(...(film ? movers : painters).map((p) => h("option", { value: p.key }, p.name))); pick.value = film ? mover : painter;
    const able = kind().seconds || []; if (!able.includes(seconds)) seconds = able[0] || 0;
    long_.hidden = !film || able.length < 2; long_.replaceChildren(...able.map((n) => h("option", { value: n }, `${n} s`))); long_.value = seconds;
    const from = film && kind().begins !== "words"; if (!from) start = "";
    first.hidden = !from; first.replaceChildren(...(start ? [h("img", { src: start, alt: "" }), h("span", {}, "Begins with this photo"), icon("cross")] : [icon("image"), h("span", {}, kind().begins === "picture" ? "Choose the photo it begins with" : "Begin with a photo, if you like")]));
    words.placeholder = film ? "Describe what happens…" : "Describe a picture…"; words.setAttribute("aria-label", film ? "Describe a video" : "Describe a picture");
  }
  const making = h("div", { class: "tile making" }, h("div", { class: "busy" }), h("div", { class: "bar" }, h("i"))), grid = h("div", { class: "tiles" }); let shown = "";
  function buttons() { const stop = view?.working && !lines(); halt.hidden = !(view?.working && lines()); go.replaceChildren(icon(stop ? "stop" : "send")); go.setAttribute("aria-label", stop ? "Stop" : view?.working ? "Queue it" : "Make it"); const n = long(); go.disabled = waits || (!stop && (n < 3 || n > MOST || !(film ? mover : painter) || (film && kind().begins === "picture" && !start))); counted.hidden = !n; counted.classList.toggle("over", n > MOST); counted.textContent = `${n.toLocaleString("en")} of ${MOST.toLocaleString("en")} characters${n > MOST ? ". Make it shorter" : ""}`; }

  // Only what is on the screen is fetched
  const eye = new IntersectionObserver((seen) => { for (const e of seen) if (e.isIntersecting) { const name = e.target.dataset.name; if (!small.has(name) && !asked.has(name)) { asked.add(name); say("see", { name }); } } }, { rootMargin: "120px" });
  const tiles = new Map(); let known = "", mine = false;      // mine: these words were sent, and nothing was heard of it yet
  function tile(p) {
    let t = tiles.get(p.name);
    if (!t) { t = h("button", { class: "tile", "data-name": p.name, "aria-label": p.prompt || (isFilm(p) ? "A video" : "A picture"), onclick: () => (isFilm(p) ? watch(p) : look(p)) }, isFilm(p) && h("span", { class: "plays" }, icon("play"))); tiles.set(p.name, t); eye.observe(t); }
    if (small.get(p.name) && !t.querySelector("img")) t.prepend(h("img", { src: small.get(p.name), alt: "" }));
    return t;
  }
  function look(p) {
    const img = h("img", { src: small.get(p.name) || "", alt: p.prompt || "A picture" }), before = document.activeElement;
    const close = () => { open = null; sheet.remove(); before?.focus?.(); }, save = h("button", { class: "main", disabled: true, onclick: () => share(p, img.src) }, icon("save"), "Save");
    const sheet = h("div", { class: "viewer", role: "dialog", "aria-modal": "true", "aria-label": "Picture", onkeydown: (e) => { if (e.key === "Escape") close(); } }, h("div", { class: "row" }, h("button", { class: "plain round", "aria-label": "Close", onclick: close }, icon("cross")), h("div", { class: "grow" }), p.prompt && h("button", { onclick: () => { words.value = p.prompt; words.dispatchEvent(new Event("input")); close(); } }, "Use its words"), save), h("div", { class: "whole" }, img), p.prompt && h("p", { class: "faint" }, p.prompt));
    open = { name: p.name, show: (data) => { img.src = data; save.disabled = false; } }; document.body.append(sheet); sheet.querySelector("button").focus(); say("see", { name: p.name, big: true });
  }
  /** Fetches the video piece by piece, and plays it. */
  function watch(p) {
    const before = document.activeElement, still = small.get(p.name), told = h("p", { class: "faint", role: "status" }), place = h("div", { class: "whole" }, still ? h("img", { src: still, alt: p.prompt || "A video" }) : null);
    const pieces = []; let got = 0, address = "", ready = null, timer = 0;
    const close = () => { open = null; clearTimeout(timer); if (address) URL.revokeObjectURL(address); sheet.remove(); before?.focus?.(); }, save = h("button", { class: "main", disabled: true, onclick: () => pass(ready) }, icon("save"), "Save");
    const sheet = h("div", { class: "viewer", role: "dialog", "aria-modal": "true", "aria-label": "Video", onkeydown: (e) => { if (e.key === "Escape") close(); } }, h("div", { class: "row" }, h("button", { class: "plain round", "aria-label": "Close", onclick: close }, icon("cross")), h("div", { class: "grow" }), p.prompt && h("button", { onclick: () => { if (movers.length) film = true; choices(); words.value = p.prompt; words.dispatchEvent(new Event("input")); close(); } }, "Use its words"), save), place, h("div", {}, told, p.prompt && h("p", { class: "faint" }, p.prompt)));
    const ask = () => { say("film", { name: p.name, at: got }); clearTimeout(timer); timer = setTimeout(() => { told.textContent = "The PC does not answer. Close this and try it again."; }, 20000); };
    open = { name: p.name, film: (d) => {
      if (d.at !== got) return; const bytes = Uint8Array.from(atob(d.data), (c) => c.charCodeAt(0)); pieces.push(bytes); got += bytes.length;
      if (got < d.size && bytes.length) { told.textContent = `Fetching the video, ${Math.round(got / d.size * 100)}%`; return ask(); }
      clearTimeout(timer); ready = new File(pieces, p.name, { type: "video/webm" }); save.disabled = false;
      if (!plays()) { told.textContent = "This phone cannot play this kind of video. You can save it, or see it on your PC."; return; }
      told.textContent = ""; address = URL.createObjectURL(ready);
      const video = h("video", { src: address, poster: still || "", controls: true, loop: true, playsinline: true, "aria-label": p.prompt || "A video" }); video.muted = true; video.onerror = () => { told.textContent = "This phone cannot play it. You can save it, or see it on your PC."; if (still) place.replaceChildren(h("img", { src: still, alt: "" })); };
      place.replaceChildren(video); video.play().catch(() => {});
    }, failed: () => { clearTimeout(timer); told.textContent = "That did not work."; } };
    told.textContent = "Fetching the video"; document.body.append(sheet); sheet.querySelector("button").focus(); ask();
  }
  const share = (p, data) => pass(new File([Uint8Array.from(atob(data.split(",")[1]), (c) => c.charCodeAt(0))], `${p.name.replace(/\.\w+$/, "")}.jpg`, { type: "image/jpeg" }));
  async function pass(file) {
    if (navigator.canShare?.({ files: [file] })) try { return await navigator.share({ files: [file] }); } catch (error) { if (error.name === "AbortError") return; }
    const href = URL.createObjectURL(file), link = h("a", { href, download: file.name }); document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(href), 60000);
  }

  return {
    foot, buttons,
    get ready() { return painters.length + movers.length > 0; },
    models(list, moving) { const key = JSON.stringify([list, moving]); if (key === known) return; known = key; painters = list || []; movers = moving || []; choices(); },
    /** What the PC said. true: it was about pictures. */
    hear(d) {
      if (d.t === "pictures" || d.t === "painting") {
        const was = view?.working; view = { ...view, ...d }; waits = false;
        if (mine && view.working) { mine = false; words.value = ""; words.style.height = "auto"; start = ""; choices(); }
        if (d.t === "pictures") for (const [name, t] of tiles) if (!d.list.some((p) => p.name === name)) { eye.unobserve(t); tiles.delete(name); small.delete(name); asked.delete(name); }
        if (view.problem && was && !view.working) toast(view.problem); again(); return true;
      }
      if (d.t === "seen") { if (d.big) { if (open?.name === d.name) open.show(d.data); } else { small.set(d.name, d.data); const t = tiles.get(d.name); if (t && d.data && !t.querySelector("img")) t.prepend(h("img", { src: d.data, alt: "" })); } return true; }
      if (d.t === "film") { if (open?.name === d.name) open.film?.(d); return true; }
      return false;
    },
    failed() { waits = mine = false; open?.failed?.(); buttons(); }, lost() { asked.clear(); for (const name of small.keys()) asked.add(name); },
    /** Always the same grid, so that pictures do not blink while a new one is made. */
    page() {
      if (!view?.list) return h("p", { class: "busy" }, "Fetching your pictures");
      const part = view.steps ? view.step / view.steps : 0, key = JSON.stringify([view.working, view.queued, view.list.map((p) => p.name)]);
      if (key !== shown) { shown = key; grid.replaceChildren(...[view.working && making, ...(view.queued || []).map((q) => h("div", { class: "tile making later" }, h("span", { class: "faint" }, "Waiting"), h("span", {}, q.prompt), h("button", { class: "plain round", "aria-label": `Take out: ${q.prompt}`, onclick: () => say("unqueue", { key: q.key }) }, icon("cross")))), ...view.list.map(tile), !view.list.length && !view.working && h("p", { class: "faint" }, "Nothing here yet. Describe a picture below.")].filter(Boolean)); }
      making.firstChild.textContent = view.status === "Finishing" ? "Putting it together" : view.step ? `${Math.round(part * 100)}%` : view.status || "Starting"; making.lastChild.style.setProperty("--part", part);
      return grid;
    },
  };
}
