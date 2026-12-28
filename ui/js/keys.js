// The window is an app: keys and menus that belong to a browser do nothing here. The developer tools are switched off in main.py too.
import { h, toast } from "./util.js";

const ALONE = new Set(["F1", "F7", "F12"]), CTRL = new Set("nthjupsod"), CTRL_SHIFT = new Set("ijcnobmsykuea");
export function browserKey(event) {
  if (event.altKey) return !event.ctrlKey && ["f", "e"].includes(event.key.toLowerCase());       // these open the menu of the browser. Ctrl+Alt types letters on many keyboards
  if (event.ctrlKey) return (event.shiftKey ? CTRL_SHIFT : CTRL).has(event.key.toLowerCase());
  return ALONE.has(event.key);
}
document.addEventListener("keydown", (event) => { if (browserKey(event)) event.preventDefault(); }, true);

let menu = null;
const shut = () => { menu?.remove(); menu = null; };
/** Right click: only “Copy”, if something is selected. Text fields keep the usual menu, for pasting and spelling. */
document.addEventListener("contextmenu", (event) => {
  shut();
  if (event.target.closest?.("input, textarea, [contenteditable=true]")) return;
  event.preventDefault();
  const words = String(getSelection());
  if (!words.trim()) return;
  menu = h("div", { class: "copy-menu", role: "menu" }, h("button", { class: "small quiet", role: "menuitem", onclick: async () => { shut(); try { await navigator.clipboard.writeText(words); } catch { toast("That could not be copied."); } } }, "Copy"));
  document.body.append(menu);
  menu.style.left = `${Math.min(event.clientX, innerWidth - menu.offsetWidth - 8)}px`; menu.style.top = `${Math.min(event.clientY, innerHeight - menu.offsetHeight - 8)}px`;
});
document.addEventListener("pointerdown", (event) => { if (menu && !menu.contains(event.target)) shut(); }, true);
document.addEventListener("keydown", (event) => { if (event.key === "Escape") shut(); });
window.addEventListener("blur", shut); document.addEventListener("scroll", shut, true);
