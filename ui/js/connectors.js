// Connectors: tools of other services and programs (MCP) that a model may use in Chat. Added here, switched on in the Tools menu of a chat.
import { h, icon, toast } from "./util.js";
import { get, on, post } from "./state.js";
import { showSheet } from "./sheets.js";

let refresh = null;
on("connectors", () => refresh?.());
const SAID = { new: "Connecting…", ready: "", "sign-in": "Sign in to use it", problem: "" };

export function connectorSheet() {
  let view = null, adding = false, busy = "", program = false, problem = "", typed = {}; const open = new Set();
  const list = h("div", { class: "connector-list" }), form = h("div"), more = h("div");
  const box = showSheet("Connectors", [h("p", { class: "muted small" }, "A connector gives the model tools of another service or program, through MCP. Switch it on under Tools in a chat. You are asked before a tool is used."), list, form, more], true).box;
  const field = (name, options) => h("input", { type: "text", "aria-label": name, autocomplete: "off", spellcheck: "false", ...options });
  async function look() { if (!box.isConnected) { refresh = null; return; } try { view = await get("connectors"); } catch (error) { return list.replaceChildren(h("div", { class: "line warn small" }, error.message)); } drawList(); drawMore(); }
  async function add(what, name) {
    busy = name; problem = ""; drawForm(); drawMore();
    const made = await post("connector-add", what, (said) => { problem = said; adding = true; });
    busy = ""; if (made) { adding = false; typed = {}; const now = await get("connectors").catch(() => null), one = now?.connectors.find((c) => c.key === made.key); if (one?.state === "ready") toast(`${one.name} is connected. Switch it on under Tools in a chat.`); else if (one?.state === "sign-in" && what.start) post("connector-sign-in", { key: made.key }); }
    drawForm(); look();
  }
  function one(c) {
    const act = (path, body = {}) => async (event) => { event.currentTarget.disabled = true; await post(path, { key: c.key, ...body }); look(); };
    const state = c.signing ? "Finish signing in, in your browser" : c.problem || SAID[c.state] || `${c.tools.filter((t) => t.on).length} of ${c.tools.length} tools on · about ${c.cost.toLocaleString("en")} tokens of a chat`;
    return h("article", { class: "connector" }, h("div", { class: "row" }, icon("plug"), h("b", { class: "grow clip" }, c.name), c.state === "ready" ? h("span", { class: "pill good" }, "Connected") : h("span", { class: "pill" }, c.state === "problem" ? "Not working" : c.state === "new" ? "Connecting" : "Sign in")),
      h("div", { class: "faint small clip", title: c.address || c.command }, c.address || c.command), h("div", { class: `small break ${c.state === "problem" ? "bad-text" : "muted"}` }, state),
      c.tools.length > 0 && h("details", { class: "small", open: open.has(c.key), ontoggle: (e) => { e.currentTarget.open ? open.add(c.key) : open.delete(c.key); } }, h("summary", {}, "Tools"), c.tools.map((t) => h("div", { class: "connector-tool" },
        h("div", {}, h("b", {}, t.title), h("div", { class: "faint" }, t.about.split("\n")[0].slice(0, 160))), h("label", { class: "row", title: "Off: you are asked each time" }, h("input", { type: "checkbox", checked: t.always, onchange: act("connector-tool", { tool: t.name, always: !t.always }) }), "Never ask"),
        h("input", { type: "checkbox", role: "switch", class: "switch", checked: t.on, "aria-label": t.title, onchange: act("connector-tool", { tool: t.name, on: !t.on }) })))),
      h("div", { class: "row wrap" }, c.state === "sign-in" && c.address && h("button", { class: "main small", onclick: act("connector-sign-in") }, c.signing ? "Open the browser again" : "Sign in"), h("button", { class: "small", onclick: (event) => { event.currentTarget.textContent = "Connecting…"; act("connector-check")(event); } }, "Connect again"),
        h("button", { class: "quiet small", onclick: (event) => { const b = event.currentTarget; if (b.dataset.sure) return act("connector-remove")({ currentTarget: b }); b.dataset.sure = "1"; b.textContent = "Remove it? Press again"; } }, "Remove")));
  }
  function drawList() { list.replaceChildren(...(view.connectors.length ? view.connectors.map(one) : [h("div", { class: "empty" }, "None yet.")])); }
  function drawForm() {
    if (busy) return form.replaceChildren(h("div", { class: "line small typing" }, `Connecting to ${busy}`));
    if (!adding) return form.replaceChildren(h("button", { class: "main", onclick: () => { adding = true; drawForm(); } }, icon("plus"), "Add your own"));
    const name = field("Name", { placeholder: "My connector" }), address = field("Address", { placeholder: "https://example.com/mcp" }), command = field("Program", { placeholder: "npx -y some-mcp-server" });
    const token = h("input", { type: "password", "aria-label": "Key", placeholder: "Leave empty if it has none, or if you sign in", autocomplete: "off" }), header = field("Header", { placeholder: "Authorization: Bearer" }), env = h("textarea", { rows: 2, "aria-label": "Settings", placeholder: "API_KEY=…", spellcheck: "false" });
    for (const [key, box] of Object.entries({ name, address, command, token, header, env })) { box.value = typed[key] || ""; box.addEventListener("input", () => { typed[key] = box.value; }); }      // a mistake must not cost what was typed
    const go = () => { const what = program ? { name: name.value, command: command.value, env: Object.fromEntries(env.value.split("\n").map((l) => l.trim()).filter((l) => l.includes("=")).map((l) => [l.slice(0, l.indexOf("=")).trim(), l.slice(l.indexOf("=") + 1).trim()])) } : { name: name.value, address: address.value, token: token.value, header: header.value.trim().replace(/^Authorization:?( Bearer)?$/i, "") }; add({ ...what, start: true }, name.value || "it"); };
    form.replaceChildren(h("form", { class: "connector-form", onsubmit: (event) => { event.preventDefault(); go(); } },
      h("div", { class: "segments", role: "group", "aria-label": "What it is" }, [[false, "On the web"], [true, "A program on this computer"]].map(([k, text]) => h("button", { type: "button", "aria-pressed": String(k === program), onclick: () => { program = k; problem = ""; drawForm(); } }, text))),
      h("label", {}, "Name", name), program ? [h("label", {}, "Program, as you would type it in a terminal", command), h("label", {}, "Settings it needs, one on each line", env), h("div", { class: "line warn small" }, icon("alert"), "It runs with your own rights, like any program you start. Only add what you trust.")]
        : [h("label", {}, "Address", address), h("label", {}, "Key", token), h("details", { class: "small" }, h("summary", {}, "The key goes in another header"), h("label", {}, "Name of the header", header))],
      problem && h("div", { class: "line warn small", role: "alert" }, icon("alert"), problem),
      h("div", { class: "row" }, h("button", { class: "main", type: "submit" }, "Connect"), h("button", { class: "quiet", type: "button", onclick: () => { adding = false; problem = ""; typed = {}; drawForm(); } }, "Cancel"))));
    (problem && !program ? address : name).focus();
  }
  function drawMore() {
    if (!view?.suggested.length) return more.replaceChildren();
    more.replaceChildren(h("h3", {}, "Ready to add"), h("div", { class: "connector-more" }, view.suggested.map((s) => h("button", { class: "connector-new", disabled: Boolean(busy), onclick: () => add({ name: s.name, address: s.address, start: true }, s.name) }, h("b", {}, s.name), h("span", { class: "muted small" }, s.about), h("span", { class: "faint small" }, s.sign_in ? "Opens your browser to sign in" : "Free, without an account")))));
  }
  refresh = look; drawForm(); look();
}
