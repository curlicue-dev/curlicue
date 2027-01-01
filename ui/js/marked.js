// Mark a passage in an answer, and a small button offers to ask about it.
import { h, icon } from "./util.js";

/** list: where the answers are. ask(words): puts the passage into the message box. */
export function askAbout(list, ask) {
  let button = null;
  const gone = () => { button?.remove(); button = null; };
  list.addEventListener("pointerup", () => setTimeout(() => {      // the mark is only there after the button is up
    gone(); const marked = getSelection(), words = String(marked).replace(/\s*\n\s*/g, "\n").trim();
    if (!list.isConnected || !marked.rangeCount || words.length < 2 || words.length > 4000) return;
    const at = [marked.anchorNode, marked.focusNode].map((n) => (n?.nodeType === 1 ? n : n?.parentElement)?.closest(".answer .prose")); if (!at[0] || at[0] !== at[1] || !list.contains(at[0])) return;
    const r = marked.getRangeAt(0).getBoundingClientRect(); if (!r.width) return;
    button = h("button", { class: "small ask-about", onpointerdown: (event) => event.preventDefault(), onclick: () => { gone(); marked.removeAllRanges(); ask(words); } }, icon("chat"), "Ask about this");
    document.body.append(button);
    button.style.left = `${Math.max(8, Math.min(r.left + r.width / 2 - button.offsetWidth / 2, innerWidth - button.offsetWidth - 8))}px`;
    const above = r.top - button.offsetHeight - 8; button.style.top = `${above > 8 ? above : Math.min(r.bottom + 8, innerHeight - button.offsetHeight - 8)}px`;
  }));
  document.addEventListener("pointerdown", (event) => { if (button && !button.contains(event.target)) gone(); }, true);
  document.addEventListener("keydown", gone); document.addEventListener("scroll", gone, true); addEventListener("hashchange", gone);
}
