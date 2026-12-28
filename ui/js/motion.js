// Things that come and go do it gradually: what leaves shrinks and fades, and what comes grows in its place.
const still = matchMedia("(prefers-reduced-motion: reduce)"), leaving = new Map();
const EASE = "cubic-bezier(.3, .7, .2, 1)";

/** The size that a node takes in its list, with the gap to the next one. sideways: in a row that wraps, such as the wall of pictures. */
function shape(node, sideways) {
  const style = getComputedStyle(node), list = getComputedStyle(node.parentNode), gap = parseFloat(sideways ? list.columnGap : list.rowGap) || 0;
  return sideways
    ? [{ width: `${node.offsetWidth}px`, minWidth: 0, maxWidth: `${node.offsetWidth}px`, flex: "0 0 auto", marginRight: "0px", opacity: 1, overflow: "hidden" }, { width: "0px", minWidth: 0, maxWidth: "0px", flex: "0 0 auto", marginRight: `${-gap}px`, opacity: 0, overflow: "hidden" }]
    : [{ height: `${node.offsetHeight}px`, minHeight: 0, paddingTop: style.paddingTop, paddingBottom: style.paddingBottom, marginBottom: style.marginBottom, opacity: 1, overflow: "hidden" },
      { height: "0px", minHeight: 0, paddingTop: "0px", paddingBottom: "0px", marginBottom: `${-gap}px`, opacity: 0, overflow: "hidden" }];
}

/** Shrinks a node to nothing and takes it out. Ends when that is done. */
export async function leave(node, { sideways = false, time = 320 } = {}) {
  if (!node?.isConnected) return;
  if (still.matches || document.hidden || !node.offsetHeight) return node.remove();
  const [full, none] = shape(node, sideways), move = node.animate([full, none], { duration: time, easing: EASE, fill: "forwards" });
  leaving.set(node, move);
  node.inert = true;
  try { await move.finished; } catch { return; }                 // it is needed again
  if (leaving.get(node) !== move) return;
  leaving.delete(node);
  node.remove();
  node.inert = false;
  move.cancel();                                                 // some nodes are used again later
}

/** Grows a node from nothing. A picture first has to be there, or its size is not known. */
export async function enter(node, { sideways = false, time = 420 } = {}) {
  if (still.matches || document.hidden || !node.isConnected) return;
  const image = node.querySelector("img");
  if (image && !image.complete) {
    const wait = node.animate([{ height: "0px", minHeight: 0, opacity: 0, overflow: "hidden" }, { height: "0px", minHeight: 0, opacity: 0, overflow: "hidden" }], { duration: 1500, fill: "forwards" });
    await Promise.race([image.decode().catch(() => {}), wait.finished.catch(() => {})]);
    wait.cancel();
  }
  if (!node.isConnected || leaving.has(node) || !node.offsetHeight) return;
  const [full, none] = shape(node, sideways);
  node.animate([none, full], { duration: time, easing: EASE });
}

const nameOf = (node) => node.dataset?.id || "";
/** Like replaceChildren, for nodes with a data-id. What is not in the new list any more shrinks away where it was, and what is new grows. calm: at once, for another list altogether.
 *  Many changes together are another list too. */
export function swap(parent, next, { calm = false, sideways = false } = {}) {
  const old = [...parent.children].filter((n) => !leaving.has(n) || next.includes(n)), names = new Set(next.map(nameOf)), had = new Set(old.map(nameOf));
  const gone = old.filter((n) => nameOf(n) && !names.has(nameOf(n))), fresh = next.filter((n) => nameOf(n) && !had.has(nameOf(n)));
  for (const node of next) if (leaving.has(node)) { const move = leaving.get(node); leaving.delete(node); node.inert = false; move.cancel(); }
  if (calm || still.matches || document.hidden || !parent.isConnected || !old.length || gone.length + fresh.length > 8) return parent.replaceChildren(...next);
  const going = [...parent.children].filter((n) => gone.includes(n) || leaving.has(n)), spots = going.map((n) => { let before = n.previousElementSibling; while (before && going.includes(before)) before = before.previousElementSibling; return [before && nameOf(before), [...parent.children].indexOf(n)]; });
  const scroll = parent.scrollTop;
  // Only what is new or moved is touched: a node that is taken out and put back would lose its place, and its animation would begin again
  const wanted = [...next];
  for (let i = going.length - 1; i >= 0; i--) { const [name, place] = spots[i], at = name ? wanted.findIndex((n) => nameOf(n) === name) + 1 : Math.min(place, wanted.length); wanted.splice(at, 0, going[i]); }
  for (const node of [...parent.children]) if (!wanted.includes(node)) node.remove();
  wanted.forEach((node, i) => { if (parent.children[i] !== node) parent.insertBefore(node, parent.children[i] || null); });
  parent.scrollTop = scroll;
  for (const node of gone) leave(node, { sideways });
  for (const node of fresh) enter(node, { sideways });
}
