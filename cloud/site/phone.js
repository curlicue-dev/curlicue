// Curlicue on the phone: the chats of the own PC. Everything is locked and unlocked here, with the key from the link. The server only passes it on.
import { h, icon, onFrame, toast } from "./js/util.js";
import { markdown } from "./js/markdown.js";
import { squirrel } from "./js/squirrel.js";

const text = new TextEncoder(), words = new TextDecoder(), NAME = "curlicue.v1";
const letters = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const read = (name) => { try { return localStorage.getItem(name); } catch { return null; } }, keep = (name, value) => { try { localStorage.setItem(name, value); } catch { /* then only until the page is closed */ } };

// The link holds the key. The home screen of a phone keeps the whole address, so it stays there.
const given = /[#&]k=([\w-]{43})(?!\w)/.exec(location.hash)?.[1];
if (given) keep("key", given); else if (read("key")) history.replaceState(null, "", `#k=${read("key")}`);
const secret = given || read("key");

const me = letters(crypto.getRandomValues(new Uint8Array(12)));
let keys = null, socket = null, boot = "", number = 0, heard = 0, tries = 0, timer = null, alive = 0, refused = false;
const state = { pc: null, line: false, talks: null, models: [], id: null, chat: null, list: true };        // id: the open chat, "" is a new one
let model = read("model") || "", thinking = read("think") === "1", bottom = true;

async function unlock() {
  const base = await crypto.subtle.importKey("raw", bytes(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]), part = async (name) => new Uint8Array(await crypto.subtle.sign("HMAC", base, text.encode(name)));
  const lock = async (name, use) => crypto.subtle.importKey("raw", await part(name), "AES-GCM", false, [use]);
  return { room: [...await part("curlicue room")].slice(0, 16).map((b) => b.toString(16).padStart(2, "0")).join(""), pass: letters(await part("curlicue pass")), out: await lock("curlicue from the phone", "encrypt"), into: await lock("curlicue from the pc", "decrypt") };
}

let line = Promise.resolve();                                    // one after the other, so that numbers arrive in their order
function say(what, more = {}) {
  line = line.then(async () => {
    if (socket?.readyState !== 1) return;
    const nonce = crypto.getRandomValues(new Uint8Array(12)), data = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, keys.out, text.encode(JSON.stringify({ t: what, phone: me, boot, n: ++number, ...more }))));
    const all = new Uint8Array(12 + data.length); all.set(nonce); all.set(data, 12); socket.send(all);
  }).catch(() => {});
}

async function connect() {
  clearTimeout(timer); timer = null;
  if (socket && socket.readyState < 2) return;
  keys ||= await unlock();
  const mine = socket = new WebSocket(`${location.origin.replace(/^http/, "ws")}/live/${keys.room}/phone`, [NAME, keys.pass]);
  mine.binaryType = "arraybuffer"; let opened = false, order = Promise.resolve();
  mine.onopen = () => { opened = true; refused = false; tries = 0; state.line = true; alive = Date.now(); draw(); };
  mine.onmessage = ({ data }) => { alive = Date.now(); if (typeof data === "string") return told(data); order = order.then(() => open(data)).catch(() => {}); };
  mine.onclose = () => {
    if (socket !== mine) return;
    socket = null; state.line = false; state.pc = null; refused = !opened && navigator.onLine && ++tries > 2; draw();
    if (!document.hidden) timer = setTimeout(connect, Math.min(15000, 700 * 2 ** Math.min(tries, 5)));
  };
}
function told(data) {
  if (data === "pong") return;
  let d; try { d = JSON.parse(data); } catch { return; }
  if (typeof d.pc === "boolean") { const back = d.pc && !state.pc; state.pc = d.pc; if (back) { heard = 0; say("hello"); } draw(); }
}
async function open(data) {
  const all = new Uint8Array(data); let d;
  try { d = JSON.parse(words.decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: all.slice(0, 12) }, keys.into, all.slice(12)))); } catch { return; }      // not from the own PC
  if (d.boot !== boot) { if (d.t !== "state") return; boot = d.boot; heard = 0; if (state.id) say("open", { id: state.id }); }
  if (d.n <= heard) return; heard = d.n;
  if (d.phone && d.phone !== me) return;
  if (d.t === "state") { state.talks = d.talks; state.models = d.models; if (!state.models.some((m) => m.key === model)) model = state.models[0]?.key || ""; draw(); }
  else if (d.t === "sent") { waits = null; if (state.id === "" || state.id === d.id) { state.id = d.id; input.value = ""; grow(); } draw(); }
  else if (d.t === "chat" && d.id === state.id) { state.chat = d; draw(); }
  else if (d.t === "live" && d.id === state.id && state.chat) {
    const last = state.chat.entries.at(-1); if (!last || last.who === "you") return; if (last.text.length < d.at) return say("open", { id: d.id });
    last.text = last.text.slice(0, d.at) + d.text; state.chat.status = d.status; state.chat.working = true; soon();
  } else if (d.t === "problem") { waits = null; toast(d.text); draw(); }
}
// A phone that slept has a dead line without knowing it
setInterval(() => { if (document.hidden || !socket || socket.readyState !== 1) return; if (Date.now() - alive > 50000) { socket.close(); return; } if (Date.now() - alive > 25000) socket.send("ping"); }, 5000);
const again = () => { if (document.hidden || !secret) return; if (!socket || socket.readyState > 1) { tries = 0; connect(); } else if (socket.readyState === 1) { socket.send("ping"); const asked = Date.now(), was = socket; setTimeout(() => { if (was === socket && alive < asked) { was.onclose = null; was.close(); socket = null; state.line = false; connect(); } }, 2500); } };
document.addEventListener("visibilitychange", again); addEventListener("online", again); addEventListener("pageshow", again);

// ---------------------------------------------------------------- what is seen
let waits = null;                                                // what was sent and not answered for yet
const app = document.getElementById("app"), input = h("textarea", { rows: 1, placeholder: "Ask anything…", "aria-label": "Your message", enterkeyhint: "enter" });
const grow = () => { input.style.height = "auto"; input.style.height = `${input.scrollHeight}px`; };
input.addEventListener("input", () => { grow(); buttons(); });
const head = h("header"), main = h("main"), foot = h("footer"), choice = h("select", { "aria-label": "Model", onchange: () => { model = choice.value; keep("model", model); buttons(); } });
const think = h("button", { class: "plain think", onclick: () => { thinking = !thinking; keep("think", thinking ? "1" : "0"); buttons(); } }, icon("brain"), "Think"), go = h("button", { class: "main round" });
foot.append(h("div", { class: "box" }, input, h("div", { class: "row" }, h("div", { class: "grow" }, choice), think, go)));
app.append(head, main, foot);
main.addEventListener("scroll", () => { bottom = main.scrollHeight - main.scrollTop - main.clientHeight < 80; });
const working = () => Boolean(state.chat?.working), ready = () => state.line && state.pc && boot;

function send() {
  if (working() && !input.value.trim()) return say("stop");
  const words = input.value.trim(); if (!words || waits || !ready() || !model) return;
  waits = letters(crypto.getRandomValues(new Uint8Array(6))); const mine = waits; bottom = true; buttons();
  say("send", { id: state.id || "", text: words, model, thinking: thinking && Boolean(state.models.find((m) => m.key === model)?.thinks), key: waits });
  setTimeout(() => { if (waits === mine) { waits = null; toast("No answer from your PC. Your words are still here."); buttons(); } }, 15000);
}
go.addEventListener("click", send);
function buttons() {
  const stop = working() && !input.value.trim(); go.replaceChildren(icon(stop ? "stop" : "send")); go.setAttribute("aria-label", stop ? "Stop" : "Send"); go.disabled = !ready() || Boolean(waits) || (!stop && (!input.value.trim() || !model));
  think.hidden = !state.models.find((m) => m.key === model)?.thinks; think.setAttribute("aria-pressed", String(thinking));
  const key = JSON.stringify(state.models); if (choice.dataset.key !== key) { choice.dataset.key = key; choice.replaceChildren(...state.models.map((m) => h("option", { value: m.key }, m.name))); } choice.value = model; choice.hidden = !state.models.length;
}
const show = (id) => { state.id = id; state.list = id === null; state.chat = null; bottom = true; if (id !== null) say("open", { id }); draw(); };
const when = (t) => { const d = new Date(t * 1000), same = d.toDateString() === new Date().toDateString(); return same ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString([], { day: "numeric", month: "short" }); };
const middle = (title, ...rest) => { const s = squirrel(74); s.play?.(1); return h("div", { class: "middle" }, s, h("h2", {}, title), ...rest); };

function entry(e, last) {
  if (e.who === "you") return h("div", { class: "mine" }, e.pictures ? h("div", { class: "faint" }, e.pictures === 1 ? "A picture" : `${e.pictures} pictures`) : null, e.files ? h("div", { class: "faint" }, e.files.join(", ")) : null, e.text);
  return h("div", {}, e.text ? h("div", { class: "prose" }, markdown(e.text)) : null, last && working() && !e.text ? h("div", { class: "busy" }, state.chat.status || "Thinking") : null, e.note ? h("p", { class: "faint" }, e.note) : null);
}
let shown = "";
function draw() {
  const off = !state.line ? "Connecting" : state.pc === false ? "PC is off" : state.pc && boot ? "Your PC" : "Connecting";
  head.replaceChildren(...[!state.list && h("button", { class: "plain round", "aria-label": "All chats", onclick: () => show(null) }, icon("prev")), h("h1", {}, state.list ? "Curlicue" : state.chat?.title || (state.id ? state.talks?.find((t) => t.id === state.id)?.title : "New chat") || ""), h("span", { class: `where ${ready() ? "on" : state.pc === false ? "off" : ""}` }, off), state.list && h("button", { class: "plain round", "aria-label": "New chat", onclick: () => show("") }, icon("plus"))].filter(Boolean));
  foot.hidden = !secret || state.list; buttons();
  const lost = refused || !secret ? "link" : state.pc === false && !state.talks ? "off" : !state.talks ? "wait" : "", key = JSON.stringify([lost, state.list, state.id, state.list && state.talks, !state.list && state.chat && state.chat.entries.length]);
  if (lost || state.list || !state.chat || key !== shown) {
    const before = state.list ? main.scrollTop : 0;
    if (lost) main.replaceChildren(lost === "link" ? middle(secret ? "This link has ended" : "Hello", h("p", {}, "On your PC, open Curlicue, then Settings, Phone. Point the camera of this phone at the code there.")) : lost === "off" ? middle("Your PC is off", h("p", {}, "Turn it on and open Curlicue. This page connects by itself.")) : shown === key ? main.firstChild : middle("One moment", h("p", {}, "Looking for your PC.")));
    else if (state.list) { main.replaceChildren(state.talks.length ? h("div", { class: "talks" }, state.talks.map((t) => h("button", { onclick: () => show(t.id) }, h("b", {}, t.title || "Chat"), h("span", {}, t.state === "running" ? "Answering…" : t.state === "queued" ? "Waiting" : when(t.updated))))) : middle("No chats yet", h("button", { class: "main", onclick: () => show("") }, icon("plus"), "New chat"))); main.scrollTop = before; }
    else if (!state.chat) main.replaceChildren(state.id === "" ? middle("What is on your mind?") : h("p", { class: "busy" }, "Fetching the chat"));
    shown = key; if (lost || state.list || !state.chat) return;
  }
  const c = state.chat, list = c.entries.map((e, i) => entry(e, i === c.entries.length - 1)); if (c.cut) list.unshift(h("p", { class: "faint" }, "The beginning of this long chat is only on your PC.")); for (const w of c.waiting || []) list.push(h("div", { class: "mine waiting" }, w));
  main.replaceChildren(h("div", { class: "chat", role: "log" }, list)); if (bottom) main.scrollTop = main.scrollHeight;
}
const soon = onFrame(draw);

draw();
if (secret) connect();
