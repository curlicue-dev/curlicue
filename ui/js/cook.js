// Cooking: a recipe over the whole Chat panel, one step at a time. What is done here is also done on the card in the chat.
import { h, icon } from "./util.js";
import { inline } from "./markdown.js";

/** closed(): the panel is free again. */
export function kitchen({ closed }) {
  let r = null, at = 0, awake = null, watch = 0;
  const title = h("h2", { class: "clip" }), marks = h("div", { class: "cook-marks" }), body = h("div", { class: "cook-body" }), where = h("footer", { class: "small muted" });
  const arrow = (side, run) => h("button", { class: `cook-arrow ${side}`, onclick: run }), back = arrow("prev", () => go(at - 1)), next = arrow("next", forward);
  const node = h("section", { class: "cook", role: "dialog", "aria-label": "Cooking", hidden: true }, marks, h("header", {}, icon("pot"), title, h("button", { class: "quiet", onclick: () => close() }, icon("cross"), "Back to chat")), h("div", { class: "cook-middle" }, back, body, next), where);
  const first = () => (r.goods.length ? -1 : 0), last = () => r.steps.length;
  node.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.stopPropagation(); close(); }
    if (event.key === "ArrowRight") forward();
    if (event.key === "ArrowLeft") go(at - 1);
  });
  /** Going on means that this step is done. */
  function forward() { if (at >= last()) return close(); if (at >= 0 && !r.s.done.includes(at)) r.flip("done", at); go(at + 1); }
  function go(to) { at = Math.max(first(), Math.min(last(), to)); draw(); }
  function draw(still = false) {
    if (!r) return;
    const { s, goods, steps } = r, line = (i) => h("li", {}, h("label", { class: s.have.includes(i) ? "done" : "" }, h("input", { type: "checkbox", checked: s.have.includes(i), onchange: () => { r.flip("have", i); draw(true); } }), r.good(i)), r.swap(i));
    title.textContent = r.title;
    marks.replaceChildren(...steps.map((_, i) => h("button", { class: `${s.done.includes(i) ? "done" : ""} ${i === at ? "now" : ""}`, title: `Step ${i + 1}`, "aria-label": `Go to step ${i + 1}`, "aria-current": i === at ? "step" : null, onclick: () => go(i) })));
    const page = at < 0 ? [h("p", { class: "cook-count" }, `For ${s.serves}`), h("h1", {}, "Get these ready"), h("ul", { class: "cook-goods" }, goods.map((_, i) => line(i)))]
      : at >= last() ? [h("h1", {}, "Done. Enjoy your meal"), ...r.tips.map((t) => h("p", { class: "muted" }, inline(`Tip: ${t}`)))]
      : [h("p", { class: "cook-count num" }, `Step ${at + 1} of ${steps.length}`), h("div", { class: `cook-step ${steps[at][1].length > 130 ? "long" : ""}` }, inline(steps[at][1])), r.used(at).length > 0 && h("div", { class: "cook-used" }, r.used(at).map((i) => h("span", {}, r.good(i)))), r.timer(at)];
    body.replaceChildren(h("div", { class: `cook-page ${still ? "" : "fresh"}` }, page));
    const ahead = at >= last() ? "Close" : at === last() - 1 ? "Finish" : "Next";
    back.disabled = at <= first(); back.replaceChildren(icon("prev"), h("span", {}, "Back")); back.title = "The step before (left arrow)";
    next.replaceChildren(icon(at >= last() - 1 ? "check" : "next"), h("span", {}, ahead)); next.title = at >= last() ? "Back to chat" : "Done, go on (right arrow)";
    where.textContent = at >= 0 && at < last() - 1 ? `Then: ${r.plain(at + 1)}` : "";
  }
  /** The screen stays on while you cook. */
  async function light() { try { if (r && !document.hidden) { const lock = await navigator.wakeLock.request("screen"); if (r) awake = lock; else lock.release(); } } catch { /* then it goes off as usual */ } }
  document.addEventListener("visibilitychange", () => { if (r) light(); });
  function close() { if (!r) return; r = null; clearInterval(watch); node.hidden = true; body.replaceChildren(); awake?.release(); awake = null; for (const other of node.parentNode?.children || []) other.inert = false; if (node.isConnected) closed?.(); }
  return {
    node, close, get open() { return Boolean(r); },
    /** step: where to begin. Without it, at the first one that is not done. */
    start(recipe, step) {
      r = recipe;
      const todo = r.steps.findIndex((_, i) => !r.s.done.includes(i));
      at = step ?? (!r.s.done.length || todo < 0 ? first() : todo);
      for (const other of node.parentNode.children) other.inert = other !== node;
      node.hidden = false; draw(); next.focus({ preventScroll: true }); light();
      clearInterval(watch); watch = setInterval(() => { if (!node.isConnected) close(); }, 3000);      // another section was opened: the screen may go off again
    },
  };
}
