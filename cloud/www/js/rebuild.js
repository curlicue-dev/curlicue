// The page takes itself apart and builds itself again. What stays travels to its new place, the rest flies off, and what is new comes in piece by piece.
// The browser does it with pictures of the pieces (view transitions), so the page itself is finished at once and can be used or changed again at any time.
const PIECES = "#main :is(h1, h2, h3, p, pre, img, canvas, video, button, figure, article, details, table, li, .tabs, .chat, .lane, .storm)";
const names = new WeakMap(); let number = 0, current = null;
const some = (from, to) => from + Math.random() * (to - from);
const call = (node) => { if (!names.has(node)) names.set(node, `piece-${++number}`); return names.get(node); };

/** What can be seen now, from top to bottom. A card counts as one piece, with all that is in it. */
function seen() {
  const found = [], most = innerWidth < 700 ? 14 : 26;
  for (const node of document.querySelectorAll(PIECES)) {
    if (found.length === most) break;
    if (found.at(-1)?.contains(node)) continue;
    const box = node.getBoundingClientRect();
    if (box.width > 1 && box.height > 1 && box.bottom > 0 && box.top < innerHeight) found.push(node);
  }
  return found;
}

/** change: puts the other page in place. Answers the transition, which can be skipped. */
export function rebuild(change) {
  for (const node of current?.named || []) node.style.viewTransitionName = "";
  const mine = current = { named: new Set() }, give = (list) => { for (const node of list) { node.style.viewTransitionName = call(node); mine.named.add(node); } };
  const before = seen(), played = []; let after = []; give(before);
  const moving = document.startViewTransition(() => {
    change(); if (current !== mine) return;
    after = seen(); give(after);
    for (const node of before) if (!after.includes(node)) { node.style.viewTransitionName = ""; mine.named.delete(node); }
  });
  moving.ready.then(() => {
    const play = (part, node, frames, timing) => played.push(document.documentElement.animate(frames, { fill: "both", pseudoElement: `::view-transition-${part}(${call(node)})`, ...timing }));
    const apart = (far) => `translate(${some(-far, far)}px, ${some(-far * 0.7, far * 0.7)}px) rotate(${some(-14, 14)}deg) scale(${some(0.5, 0.8)})`, far = Math.min(190, innerWidth * 0.24);
    before.filter((n) => !after.includes(n)).forEach((node, i) => play("old", node, { opacity: [1, 0], transform: ["none", apart(far)] }, { duration: 300, delay: Math.min(i * 16, 130), easing: "cubic-bezier(.5,0,.9,.5)" }));
    after.filter((n) => !before.includes(n)).forEach((node, i) => play("new", node, { opacity: [0, 1, 1], transform: [apart(far), "none"] }, { duration: 540, delay: 150 + Math.min(i * 34, 260), easing: "cubic-bezier(.2,1.35,.4,1)" }));
    // what stays comes apart too, and lands in its new place. Big cards less far than single lines
    after.filter((n) => before.includes(n)).forEach((node, i) => {
      const big = node.offsetWidth * node.offsetHeight > 60000 ? 0.45 : 1, delay = Math.min(i * 24, 220), way = `translate(${some(-far, far) * big}px, ${some(-far, far) * 0.8 * big}px) rotate(${some(-11, 11) * big}deg) scale(${1 - 0.22 * big})`;
      play("image-pair", node, [{ transform: "none", easing: "cubic-bezier(.4,0,.5,1)" }, { transform: way, offset: 0.4, easing: "cubic-bezier(.3,1.3,.45,1)" }, { transform: "none" }], { duration: 740, delay });
    });
  }, () => { /* the slider was already moved on */ });
  moving.finished.finally(() => { for (const one of played) one.cancel();      // or the browser keeps them, and they meddle with the next change
    if (current !== mine) return; for (const node of mine.named) node.style.viewTransitionName = ""; current = null; });
  return moving;
}
