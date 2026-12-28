// When a model runs out of RAM or VRAM: a box that offers to close the apps that use the most.
import { gigabytes, h, toast } from "./util.js";
import { on, post } from "./state.js";
import { waiting } from "./waiting.js";

const pause = (ms) => new Promise((done) => setTimeout(done, ms));
let shut = null;                                                 // closes the box that is open

function lowMemory({ model, needs, room, kind = "RAM" }) {
  shut?.();
  const before = document.activeElement, box = h("div", { class: "sheet", role: "alertdialog", "aria-modal": "true", tabindex: "-1" }), over = h("div", { class: "ask-over" }, box), wait = waiting({ small: true });
  let open = true, busy = false;
  const close = () => { if (!open) return; open = false; shut = null; over.remove(); before?.isConnected && before.focus({ preventScroll: true }); };
  shut = close;
  const show = (title, ...content) => {
    box.setAttribute("aria-label", title);
    box.replaceChildren(h("h2", {}, title), ...content.filter(Boolean));
    (box.querySelector("button.safe") || box.querySelector("button.main:not(:disabled)") || box)      // Enter must not end apps by accident
      .focus({ preventScroll: true });
  };
  const buttons = (...all) => h("div", { class: "buttons" }, all.filter(Boolean));
  const watch = (run, title) => { busy = true; show(title, wait.node); wait.update(run, { phase: "room", title: "This takes a moment" }); };
  over.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !busy) { event.stopPropagation(); return close(); }
    if (event.key !== "Tab") return;                             // the keyboard stays in the box
    const all = [...box.querySelectorAll("button, input")].filter((x) => !x.disabled && !x.hidden), end = event.shiftKey ? all[0] : all.at(-1);
    if (document.activeElement === end || document.activeElement === box) { event.preventDefault(); (event.shiftKey ? all.at(-1) : all[0])?.focus(); }
  });

  const ask = () => show(`${model} ran out of ${kind}`, h("p", {}, "Would you like me to free some up?"), buttons(h("button", { onclick: close }, "No"), h("button", { class: "main", onclick: look }, "Yes")));

  async function look() {
    watch("look", `Looking for the apps that use the most ${kind}`);
    const [found] = await Promise.all([post("memory-apps", { kind }), pause(1800)]);      // shorter would only be a flash
    busy = false;
    if (!open) return;
    if (!found) return close();
    if (!found.apps.length) return show("No big apps are open", h("p", {}, `There is nothing worth closing. ${gigabytes(found.free)} of ${kind} is free${needs ? ` and ${model} needs about ${gigabytes(needs)}` : ""}. ${needs && found.free >= needs * 0.85 ? "That may be enough now." : "A smaller model may fit, or this one with less memory for the conversation."}`), buttons(h("button", { onclick: close }, "Close"), room !== "agent" && h("button", { class: "main", onclick: () => { close(); post("memory-again", { room }); } }, "Try again")));
    const picked = new Set(found.apps.map((a) => a.key)), sum = h("p", { class: "muted small num" }), end = h("button", { class: "main", onclick: () => finish([...picked]) }, "End apps");
    const count = () => {
      const freed = found.apps.reduce((all, a) => all + (picked.has(a.key) ? a.mb : 0), 0);
      sum.textContent = `This frees about ${gigabytes(freed)}. ${gigabytes(found.free)} is free now${needs ? `, and ${model} needs about ${gigabytes(needs)}` : ""}.`;
      end.disabled = !picked.size;
    };
    count();
    show("These are the apps I recommend closing",
      h("div", { class: "app-rows" }, found.apps.map((a) => h("label", {}, h("span", { class: "clip" }, a.name), h("span", { class: "muted num" }, gigabytes(a.mb)), h("input", { type: "checkbox", checked: true, onchange: (event) => { picked[event.target.checked ? "add" : "delete"](a.key); count(); } })))),
      sum, h("p", { class: "small" }, "Save your work in them first. An app that does not close by itself in a few seconds is ended, and what was not saved is lost."),
      buttons(h("button", { class: "safe", onclick: close }, "Cancel"), end));
  }

  async function finish(keys) {
    watch("end", "Closing the apps");
    const [done] = await Promise.all([post("memory-free", { keys, kind }), pause(1200)]);
    busy = false;
    if (!done) return close();
    const left = done.left.length ? ` Still open: ${done.left.join(", ")}.` : "";
    if (needs && done.free < needs * 0.85) return show("That was not enough", h("p", {}, `${gigabytes(done.free)} is free now, and ${model} needs about ${gigabytes(needs)}.${left}`), buttons(h("button", { onclick: close }, "Close"), h("button", { class: "main", onclick: look }, "Look again")));
    close();
    if (room === "agent") return toast(`${gigabytes(done.free)} is free now.${left} The agent goes on by itself within a minute.`);
    if (await post("memory-again", { room })) toast(`${gigabytes(done.free)} is free now.${left} Opening ${model} again.`);
  }

  document.body.append(over);
  ask();
}
on("low-memory", lowMemory);
