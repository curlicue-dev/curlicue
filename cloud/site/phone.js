// Curlicue on the phone: the chats of the own PC. Everything is locked and unlocked here, with the key from the link. The server only passes it on.
import { h, icon, onFrame, toast } from "./js/util.js";
import { markdown } from "./js/markdown.js";
import { squirrel } from "./js/squirrel.js";
import { gallery } from "./pictures.js";
import { bells } from "./bell.js";

const text = new TextEncoder(), words = new TextDecoder(), NAME = "curlicue.v1";
const letters = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const read = (name) => { try { return localStorage.getItem(name); } catch { return null; } }, keep = (name, value) => { try { localStorage.setItem(name, value); } catch { /* then only until the page is closed */ } };

// The link holds the key. The home screen of a phone keeps the whole address, so it stays there.
const given = /[#&]k=([\w-]{43})(?!\w)/.exec(location.hash)?.[1];
if (given) keep("key", given); else if (read("key")) history.replaceState(null, "", `#k=${read("key")}`);
let secret = given || read("key"), removed = false;
const device = /iPhone/.test(navigator.userAgent) ? "iPhone" : /iPad/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1) ? "iPad" : /Android/.test(navigator.userAgent) ? "Android phone" : "Browser";      // the name in the list on the PC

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
  if (typeof d.pc === "boolean") { const back = d.pc && !state.pc; state.pc = d.pc; if (back) { heard = 0; say("hello", { device }); } draw(); }
}
async function open(data) {
  const all = new Uint8Array(data); let d;
  try { d = JSON.parse(words.decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: all.slice(0, 12) }, keys.into, all.slice(12)))); } catch { return; }      // not from the own PC
  if (d.t === "removed") {                                         // the PC wants this phone no more: the key goes, and the address with it
    secret = null; removed = true; state.talks = state.chat = null; state.id = null; state.list = true; state.pictures = false; looks.clear(); try { localStorage.removeItem("key"); } catch { /* it was not kept */ }
    history.replaceState(null, "", location.pathname); bell.off(); const was = socket; socket = null; was.onclose = null; was.close(); state.line = false; state.pc = null; draw(); return;
  }
  if (d.boot !== boot) { if (d.t !== "state") return; boot = d.boot; heard = 0; if (state.id) say("open", { id: state.id }); if (state.pictures) { paint.lost(); say("pictures"); } }
  if (d.n <= heard) return; heard = d.n;
  if (d.phone && d.phone !== me) return;
  if (paint.hear(d)) return;
  if (d.t === "work") { state.work = d.work; if (state.list && !state.pictures) draw(); return; }
  if (d.t === "state") { bell.sender(d.sender); state.work = d.work || []; state.talks = d.talks; state.models = d.models; state.files = Boolean(d.files); paint.models(d.painters); if (state.pictures && !paint.ready) state.pictures = false; if (!state.models.some((m) => m.key === model)) model = state.models[0]?.key || ""; draw(); }
  else if (d.t === "sent") { waits = null; papers = []; if (pictures.length) { sent = { id: d.id, pictures }; pictures = []; } if (state.id === "" || state.id === d.id) { state.id = d.id; input.value = ""; grow(); } draw(); }
  else if (d.t === "chat" && d.id === state.id) {
    if (sent?.id === d.id) { const at = d.entries.findLastIndex((e) => e.who === "you"); if (d.entries[at]?.pictures === sent.pictures.length) { sent.pictures.forEach((data, i) => looks.set(`${at + d.cut}/${i}`, photo(data))); sent = null; } }
    state.chat = d; draw();
  }
  else if (d.t === "picture" && d.id === state.id) { if (d.data) looks.set(`${d.at}/${d.number}`, photo(d.data)); else toast("This picture is too big to send. It is on your PC."); draw(); }
  else if (d.t === "live" && d.id === state.id && state.chat) {
    const last = state.chat.entries.at(-1); if (!last || last.who === "you") return; if (last.text.length < d.at) return say("open", { id: d.id });
    last.text = last.text.slice(0, d.at) + d.text; state.chat.status = d.status; state.chat.working = true; soon();
  } else if (d.t === "problem") { waits = null; paint.failed(); toast(d.text); draw(); }
}
// A phone that slept has a dead line without knowing it
setInterval(() => { if (document.hidden || !socket || socket.readyState !== 1) return; if (Date.now() - alive > 50000) { socket.close(); return; } if (Date.now() - alive > 25000) socket.send("ping"); }, 5000);
const again = () => { if (document.hidden || !secret) return; if (!socket || socket.readyState > 1) { tries = 0; connect(); } else if (socket.readyState === 1) { socket.send("ping"); const asked = Date.now(), was = socket; setTimeout(() => { if (was === socket && alive < asked) { was.onclose = null; was.close(); socket = null; state.line = false; connect(); } }, 2500); } };
document.addEventListener("visibilitychange", () => { if (boot) say(document.hidden ? "away" : "back"); again(); }); addEventListener("online", again); addEventListener("pageshow", again);

// ---------------------------------------------------------------- what is seen
let pictures = [], sent = null; const looks = new Map();             // pictures to send, those just sent, and those that are shown
let waits = null;                                                // what was sent and not answered for yet
const app = document.getElementById("app"), input = h("textarea", { rows: 1, placeholder: "Ask anything…", "aria-label": "Your message", enterkeyhint: "enter" });
const grow = () => { input.style.height = "auto"; input.style.height = `${input.scrollHeight}px`; };
input.addEventListener("input", () => { grow(); buttons(); });
const head = h("header"), main = h("main"), foot = h("footer"), choice = h("select", { "aria-label": "Model", onchange: () => { model = choice.value; keep("model", model); buttons(); } });
let papers = [], reading = "";                                   // documents to send: [{name, text or data, note}], and what is being read
const DOCUMENTS = ".pdf,.txt,.md,.csv,.docx,.xlsx,.pptx,.odt,.rtf,.html,.eml,.json", MOST = 850000;      // bytes in one message
const weight = (text) => new TextEncoder().encode(text).length, free = () => MOST - papers.reduce((all, p) => all + p.size, 0) - pictures.reduce((all, p) => all + p.length, 0);
const file = h("input", { type: "file", multiple: true, hidden: true, onchange: async () => {
  const chosen = [...file.files], sees = state.models.find((m) => m.key === model)?.sees; file.value = "";
  for (const one of chosen) try {
    if (one.type.startsWith("image/")) { if (!sees) toast("This model cannot see pictures."); else if (pictures.length < 3) pictures.push(await smaller(one)); else toast("Three pictures fit in a message."); }
    else if (papers.length > 2) toast("Three files fit in a message.");
    else await paper(one, sees);
  } catch (error) { toast(error.told || (one.type.startsWith("image/") ? "That picture cannot be used." : `${one.name} cannot be read on this phone. Try it on your PC.`)); }
  reading = ""; buttons();
} });
/** A PDF is read here, so that only its words travel. Anything else goes to the PC as it is, which knows how to read it. */
async function paper(one, sees) {
  const no = (text) => { throw Object.assign(new Error(text), { told: text }); }; let row;
  if (/\.pdf$/i.test(one.name) || one.type === "application/pdf") {
    const { pdf } = await import("./js/pdf.js"); let got;
    try { got = await pdf(one, 380000, sees ? Math.min(3, 3 - pictures.length) : 0, (text) => { reading = text; buttons(); }, 1100); } catch (error) { if (/password|damaged|is a scan/.test(error.message)) no(error.message); throw error; }
    for (const data of got.images) if (data.length < free()) pictures.push(data);
    if (got.file) row = { name: one.name, text: got.file.text, note: got.file.note };
  } else {
    if (one.size > MOST * 0.7) no(`${one.name} is too big for the phone. Add it on your PC.`);
    const { base64 } = await import("./js/pdf.js"); row = { name: one.name, data: await base64(one), note: "" };
  }
  if (row) { row.size = weight(row.text || row.data); if (row.size > free()) no(`${one.name} is too big for the phone. Add it on your PC.`); papers.push(row); }
}
const photo = (data) => h("img", { src: data, alt: "A picture", class: "photo" });
/** A photo of a phone has far more points than a model looks at, so it is made smaller before it leaves the phone. That also drops the place where it was taken. */
async function smaller(one) {
  const whole = await createImageBitmap(one), paper = document.createElement("canvas"), pen = paper.getContext("2d");
  for (let side = 1536, good = 0.86; ; side *= 0.8, good -= 0.05) {
    const scale = Math.min(1, side / Math.max(whole.width, whole.height)); paper.width = Math.max(1, Math.round(whole.width * scale)); paper.height = Math.max(1, Math.round(whole.height * scale));
    pen.fillStyle = "#fff"; pen.fillRect(0, 0, paper.width, paper.height); pen.drawImage(whole, 0, 0, paper.width, paper.height);
    const data = paper.toDataURL("image/jpeg", good); if (data.length < 290000 || side < 300) return data;
  }
}
const add = h("button", { class: "plain round", "aria-label": "Add a picture", onclick: () => file.click() }), strip = h("div", { class: "strip" });
const think = h("button", { class: "plain think", onclick: () => { thinking = !thinking; keep("think", thinking ? "1" : "0"); buttons(); } }, icon("brain"), "Think"), go = h("button", { class: "main round" });
const box = h("div", { class: "box" }, strip, input, file, h("div", { class: "row" }, add, h("div", { class: "grow" }, choice), think, go)); foot.append(box);
app.append(head, main, foot);
main.addEventListener("scroll", () => { bottom = main.scrollHeight - main.scrollTop - main.clientHeight < 80; });
const working = () => Boolean(state.chat?.working), ready = () => state.line && state.pc && boot;

function send() {
  const words = input.value.trim(), empty = !words && !pictures.length && !papers.length;
  if (reading) return;
  if (working() && empty) return say("stop");
  if (empty || waits || !ready() || !model) return;
  waits = letters(crypto.getRandomValues(new Uint8Array(6))); const mine = waits; bottom = true; buttons();
  say("send", { id: state.id || "", text: words, model, thinking: thinking && Boolean(state.models.find((m) => m.key === model)?.thinks), key: waits, ...(pictures.length ? { pictures } : {}), ...(papers.length ? { files: papers.map(({ name, text, data }) => (text ? { name, text } : { name, data })) } : {}) });
  setTimeout(() => { if (waits === mine) { waits = null; toast("No answer from your PC. Your words are still here."); buttons(); } }, pictures.length || papers.length ? 60000 : 15000);
}
go.addEventListener("click", send);
function buttons() {
  const empty = !input.value.trim() && !pictures.length && !papers.length, stop = working() && empty; go.replaceChildren(icon(stop ? "stop" : "send")); go.setAttribute("aria-label", stop ? "Stop" : "Send"); go.disabled = !ready() || Boolean(reading) || Boolean(waits) || (!stop && (empty || !model));
  const sees = state.models.find((m) => m.key === model)?.sees, looks_like = state.files ? "clip" : "image";      // an older Curlicue on the PC takes only pictures
  add.hidden = !sees && !state.files; add.disabled = Boolean(waits || reading); file.accept = [sees && "image/*", state.files && DOCUMENTS].filter(Boolean).join(",");
  if (add.dataset.is !== looks_like) { add.dataset.is = looks_like; add.setAttribute("aria-label", state.files ? "Add a picture or a document" : "Add a picture"); add.replaceChildren(icon(looks_like)); }
  strip.replaceChildren(...pictures.map((data, i) => h("button", { class: "plain", "aria-label": "Take this picture out", disabled: Boolean(waits), onclick: () => { pictures.splice(i, 1); buttons(); } }, photo(data), icon("cross"))), ...papers.map((p, i) => h("button", { class: "paper", "aria-label": `Take ${p.name} out`, disabled: Boolean(waits), onclick: () => { papers.splice(i, 1); buttons(); } }, icon("file"), h("span", {}, p.name), p.note && h("small", {}, p.note), icon("cross"))), ...(reading ? [h("span", { class: "faint" }, reading)] : []));
  think.hidden = !state.models.find((m) => m.key === model)?.thinks; think.setAttribute("aria-pressed", String(thinking));
  const key = JSON.stringify(state.models); if (choice.dataset.key !== key) { choice.dataset.key = key; choice.replaceChildren(...state.models.map((m) => h("option", { value: m.key }, m.name))); } choice.value = model; choice.hidden = !state.models.length;
}
const show = (id) => { state.id = id; state.list = id === null; state.chat = null; looks.clear(); bottom = true; if (id !== null) say("open", { id }); draw(); };
const when = (t) => { const d = new Date(t * 1000), same = d.toDateString() === new Date().toDateString(); return same ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString([], { day: "numeric", month: "short" }); };
const middle = (title, ...rest) => { const s = squirrel(74); s.play?.(1); return h("div", { class: "middle" }, s, h("h2", {}, title), ...rest); };

function entry(e, last, at) {
  if (e.who === "you") return h("div", { class: "mine" }, e.pictures ? h("div", { class: "photos" }, Array.from({ length: e.pictures }, (_, i) => looks.get(`${at}/${i}`) || (state.models.some((m) => "sees" in m) ? h("button", { class: "faint", onclick: () => say("look", { id: state.id, at, number: i }) }, icon("image"), "Show the picture") : h("span", { class: "faint" }, "A picture")))) : null, e.files ? h("div", { class: "faint" }, e.files.join(", ")) : null, e.text);
  return h("div", {}, e.text ? h("div", { class: "prose" }, markdown(e.text)) : null, last && working() && !e.text ? h("div", { class: "busy" }, state.chat.status || "Thinking") : null, e.read ? h("p", { class: "faint" }, e.read.whole ? "Read the whole file, part by part" : `${e.read.read ? "Read" : "Looked up"} ${e.read.parts} of ${e.read.of} ${e.read.read ? "parts of" : "passages in"} the file`) : null, e.note ? h("p", { class: "faint" }, e.note) : null);
}
const PLACES = { chat: "Chat", image: "Image", agent: "Agent", models: "Models", tasks: "Task", computer: "Computer", coder: "Code" };
/** What the PC is busy with, above the chats. */
const atWork = () => h("div", { class: "work", hidden: !state.work?.length }, (state.work || []).map((w) => h("div", {}, h("div", { class: "row" }, h("b", {}, w.title), h("span", { class: "faint" }, w.waits ? "Waiting" : w.part ? `${Math.round(w.part * 100)}%` : "")), h("div", { class: "faint" }, [PLACES[w.to], !w.waits && w.status].filter(Boolean).join(" · ")), !w.waits && h("div", { class: `bar ${w.part ? "" : "open"}`, vars: { "--part": w.part || 0.3 } }, h("i")))));
const turn = (to) => { if (state.pictures === to) return; state.pictures = to; shown = ""; if (to) say("pictures"); draw(); };
let shown = "";
function draw() {
  const off = !state.line ? "Connecting" : state.pc === false ? "PC is off" : state.pc && boot ? "Your PC" : "Connecting";
  head.replaceChildren(...[!state.list && h("button", { class: "plain round", "aria-label": "All chats", onclick: () => show(null) }, icon("prev")), state.list && paint.ready ? h("div", { class: "tabs", role: "group", "aria-label": "Section" }, [["Chats", false], ["Pictures", true]].map(([name, to]) => h("button", { "aria-pressed": String(Boolean(state.pictures) === to), onclick: () => turn(to) }, name))) : h("h1", {}, state.list ? "Curlicue" : state.chat?.title || (state.id ? state.talks?.find((t) => t.id === state.id)?.title : "New chat") || ""), h("span", { class: `where ${ready() ? "on" : state.pc === false ? "off" : ""}` }, off), state.list && !state.pictures && bell.button(), state.list && !state.pictures && h("button", { class: "plain round", "aria-label": "New chat", onclick: () => show("") }, icon("plus"))].filter(Boolean));
  const own = state.list && state.pictures; foot.hidden = !secret || (state.list && !own); if (foot.firstChild !== (own ? paint.foot : box)) foot.replaceChildren(own ? paint.foot : box); if (own) paint.buttons(); else buttons();
  const lost = refused || !secret ? "link" : state.pc === false && !state.talks ? "off" : !state.talks ? "wait" : "", key = JSON.stringify([lost, state.list, state.id, state.list && state.talks, !state.list && state.chat && state.chat.entries.length]);
  if (lost || state.list || !state.chat || key !== shown) {
    const before = state.list ? main.scrollTop : 0;
    if (lost) main.replaceChildren(lost === "link" ? middle(removed ? "This phone was removed" : secret ? "This link has ended" : "Hello", h("p", {}, "On your PC, open Curlicue, then Settings, Phone. Point the camera of this phone at the code there.")) : lost === "off" ? middle("Your PC is off", h("p", {}, "Turn it on and open Curlicue. This page connects by itself.")) : shown === key ? main.firstChild : middle("One moment", h("p", {}, "Looking for your PC.")));
    else if (own) { const page = paint.page(); if (main.firstChild !== page) main.replaceChildren(page); }
    else if (state.list) { main.replaceChildren(atWork(), state.talks.length ? h("div", { class: "talks" }, state.talks.map((t) => h("button", { onclick: () => show(t.id) }, h("b", {}, t.title || "Chat"), h("span", {}, t.state === "running" ? "Answering…" : t.state === "queued" ? "Waiting" : when(t.updated))))) : middle("No chats yet", h("button", { class: "main", onclick: () => show("") }, icon("plus"), "New chat"))); main.scrollTop = before; }
    else if (!state.chat) main.replaceChildren(state.id === "" ? middle("What is on your mind?") : h("p", { class: "busy" }, "Fetching the chat"));
    shown = key; if (lost || state.list || !state.chat) return;
  }
  const c = state.chat, list = c.entries.map((e, i) => entry(e, i === c.entries.length - 1, i + c.cut)); if (c.cut) list.unshift(h("p", { class: "faint" }, "The beginning of this long chat is only on your PC.")); for (const w of c.waiting || []) list.push(h("div", { class: "mine waiting" }, w));
  main.replaceChildren(h("div", { class: "chat", role: "log" }, list)); if (bottom) main.scrollTop = main.scrollHeight;
}
const soon = onFrame(draw);

const bell = bells(say, () => draw());
const paint = gallery(say, () => { if (state.list && state.pictures) draw(); });
draw();
if (secret) connect();
