// Curlicue on the phone: the chats of the own PC. Everything is locked and unlocked here, with the key from the link. The server only passes it on.
import { h, icon, onFrame, toast } from "./js/util.js";
import { inPlace } from "./js/cards.js";
import { answer, ask, line as connect_to, state as shared, tell } from "./js/state.js";
import { squirrel } from "./js/squirrel.js";
import { gallery } from "./pictures.js";
import { bells } from "./bell.js";
import { flip, sheet, toolbox } from "./tools.js";
import { guard } from "./guard.js";

const text = new TextEncoder(), words = new TextDecoder(), NAME = "curlicue.v1";
const letters = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const read = (name) => { try { return localStorage.getItem(name); } catch { return null; } }, keep = (name, value) => { try { localStorage.setItem(name, value); } catch { /* then only until the page is closed */ } };

// The link holds the key. The home screen of an iPhone keeps only the address, so it stays there. Everywhere else it goes out of sight, as soon as the phone has it.
const given = /[#&]k=([\w-]{43})(?!\w)/.exec(location.hash)?.[1];
const apple = /iPhone|iPad/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
function hold(key) { keep("key", key); const at = apple || read("key") !== key ? `#k=${key}` : location.pathname; if (location.hash || apple) history.replaceState(null, "", at); }
if (given || read("key")) hold(given || read("key"));
let secret = given || read("key"), removed = "", knocks = false;      // knocks: it has the code, and waits until somebody at the PC lets it in
const device = /iPhone/.test(navigator.userAgent) ? "iPhone" : /iPad/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1) ? "iPad" : /Android/.test(navigator.userAgent) ? "Android phone" : "Browser";      // the name in the list on the PC

const me = letters(crypto.getRandomValues(new Uint8Array(12)));
let keys = null, socket = null, boot = "", number = 0, heard = 0, tries = 0, timer = null, alive = 0, refused = false;
const state = { pc: null, line: false, talks: null, models: [], id: null, chat: null, list: true, room: "chats" };        // id: the open chat, "" is a new one. room: chats, pictures or toys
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
    socket = null; state.line = false; state.pc = null; knocks = false; refused = !opened && navigator.onLine && ++tries > 2; draw();
    if (!document.hidden) timer = setTimeout(connect, Math.min(15000, 700 * 2 ** Math.min(tries, 5)));
  };
}
function told(data) {
  if (data === "pong") return;
  let d; try { d = JSON.parse(data); } catch { return; }
  if (typeof d.pc === "boolean") { const back = d.pc && !state.pc; state.pc = d.pc; if (back) greet(); draw(); }
}
/** A key pair of this page alone. The PC locks the new key with it, so that nobody else who saw the code can read it. */
let half = null, sign = "";
async function pair() {
  if (!half) { const made = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, false, ["deriveBits"]); half ||= { own: made.privateKey, pub: new Uint8Array(await crypto.subtle.exportKey("raw", made.publicKey)) }; }
  const sum = new DataView(await crypto.subtle.digest("SHA-256", half.pub)); sign = String(sum.getUint32(0) % 10000).padStart(4, "0"); return half;
}
async function unseal(d) {
  const them = await crypto.subtle.importKey("raw", bytes(d.pub), { name: "ECDH", namedCurve: "P-256" }, false, []), base = await crypto.subtle.importKey("raw", await crypto.subtle.deriveBits({ name: "ECDH", public: them }, half.own, 256), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const key = await crypto.subtle.importKey("raw", await crypto.subtle.sign("HMAC", base, text.encode("curlicue for this page alone")), "AES-GCM", false, ["decrypt"]), all = bytes(d.sealed);
  return letters(new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: all.slice(0, 12) }, key, all.slice(12))));
}
/** Says hello until the PC answers. One alone can get lost, when the PC is just making its own line anew: the server says all the while that it is there. */
let greeting = null;
function greet(wait = 2000) { clearTimeout(greeting); heard = 0; pair().then((p) => say("hello", { device, pub: letters(p.pub) })).catch(() => say("hello", { device })); greeting = setTimeout(() => { if (state.pc && socket?.readyState === 1) greet(Math.min(15000, wait * 1.6)); }, wait); }
async function open(data) {
  const all = new Uint8Array(data); let d;
  try { d = JSON.parse(words.decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: all.slice(0, 12) }, keys.into, all.slice(12)))); } catch { return; }      // not from the own PC
  if (d.phone && d.phone !== me) return;
  if (d.t === "wait") { knocks = true; draw(); return; }
  if (d.t === "moved") {                                           // it is in, and gets a key that was never on a screen
    let key = d.key; if (d.sealed) try { key = await unseal(d); } catch { return; }
    secret = key; hold(secret); keys = null; boot = ""; heard = 0; knocks = false; clearTimeout(greeting); const was = socket; socket = null; was.onclose = null; was.close(); state.line = false; state.pc = null; tries = 0; draw(); connect(); return;
  }
  if (d.t === "removed") {                                         // the PC wants this phone no more: the key goes, and the address with it
    secret = null; removed = d.refused ? "Your PC did not let this phone in" : "This phone was removed"; knocks = false; clearTimeout(greeting); pin.open(); state.talks = state.chat = null; state.id = null; state.list = true; state.room = "chats"; looks.clear(); try { localStorage.removeItem("key"); } catch { /* it was not kept */ }
    history.replaceState(null, "", location.pathname); bell.off(); const was = socket; socket = null; was.onclose = null; was.close(); state.line = false; state.pc = null; draw(); return;
  }
  if (d.boot !== boot) { if (d.t !== "state" && d.t !== "locked") return; boot = d.boot; heard = 0; if (state.id) say("open", { id: state.id }); if (state.room === "pictures") { paint.lost(); say("pictures"); } }
  if (d.n <= heard) return; heard = d.n; if (d.t === "state" || d.t === "locked") clearTimeout(greeting);
  if (d.t === "locked") { hide(); pin.ask(d); draw(); return; }
  if (d.t === "answer") return answer(d);
  if (d.t === "code") return tell("code", d.code);
  if (paint.hear(d)) return;
  if (d.t === "work") { state.work = d.work; if (state.list && state.room === "chats") draw(); return; }
  if (d.t === "state") { const was = pin.locked; pin.open(); if ("pin" in d) pin.has(d.pin, d.face); if (was) { if (state.id) say("open", { id: state.id }); if (state.room === "pictures") say("pictures"); } bell.sender(d.sender); state.work = d.work || []; state.talks = d.talks; state.models = d.models; state.files = Boolean(d.files); kit.known(d.tools); wound(); paint.models(d.painters, d.movers); if (state.room === "pictures" && !paint.ready) state.room = "chats"; if (!state.models.some((m) => m.key === model)) model = state.models[0]?.key || ""; draw(); }
  else if (d.t === "sent") { unsure = null; const own = waits?.own; settle(true); if (own) { papers = []; if (pictures.length) { sent = { id: d.id, pictures }; pictures = []; } } if (state.id === "" || state.id === d.id) { state.id = shared.chat = d.id; if (own) { input.value = ""; grow(); } } draw(); }
  else if (d.t === "chat" && d.id === state.id) {
    if (sent?.id === d.id) { const at = d.entries.findLastIndex((e) => e.who === "you"); if (d.entries[at]?.pictures === sent.pictures.length) { sent.pictures.forEach((data, i) => looks.set(`${at + d.cut}/${i}`, photo(data))); sent = null; } }
    state.chat = d; draw();
  }
  else if (d.t === "picture" && d.id === state.id) { if (d.data) looks.set(`${d.at}/${d.number}`, photo(d.data)); else toast("This picture is too big to send. It is on your PC."); draw(); }
  else if (d.t === "live" && d.id === state.id && state.chat) {
    const last = state.chat.entries.at(-1); if (!last || last.who === "you") return; if (last.text.length < d.at) return say("open", { id: d.id });
    last.text = last.text.slice(0, d.at) + d.text; state.chat.status = d.status; state.chat.working = true; soon();
  } else if (d.t === "problem") { settle(false); paint.failed(); toast(d.text); draw(); }
}
/** Nothing of the chats stays on the screen while the PIN is asked for. What was being written stays in its box, out of sight. */
function hide() { state.talks = state.chat = null; state.work = []; shown = ""; looks.clear(); document.querySelectorAll("dialog").forEach((d) => d.close()); }
// A phone that slept has a dead line without knowing it
setInterval(() => { if (document.hidden || !socket || socket.readyState !== 1) return; if (Date.now() - alive > 50000) { socket.close(); return; } if (Date.now() - alive > 25000) socket.send("ping"); }, 5000);
const again = () => { if (document.hidden || !secret) return; if (!socket || socket.readyState > 1) { tries = 0; connect(); } else if (socket.readyState === 1) { socket.send("ping"); const asked = Date.now(), was = socket; setTimeout(() => { if (was === socket && alive < asked) { was.onclose = null; was.close(); socket = null; state.line = false; connect(); } }, 2500); } };
let left = 0;
document.addEventListener("visibilitychange", () => { if (document.hidden && !boot && socket) { const was = socket; socket = null; was.onclose = null; was.close(); state.line = false; state.pc = null; knocks = false; clearTimeout(greeting); }      // a page that waits behind another one, as the preview of a camera does, must not count as a second phone
  if (document.hidden) left = Date.now(); else if (pin.on && !pin.locked && Date.now() - left > 300000) { hide(); pin.ask({ wait: true }); draw(); } if (boot) say(document.hidden ? "away" : "back"); again(); }); addEventListener("online", again); addEventListener("pageshow", again);

// ---------------------------------------------------------------- what is seen
let pictures = [], sent = null; const looks = new Map();             // pictures to send, those just sent, and those that are shown
let unsure = null;                                               // the last message that got no answer: { key, what }. Sent again it keeps its key, so that the PC does not take it twice
let waits = null;                                                // what was sent and not answered for yet: { key, own, done }. own: it came from the message box
const settle = (good) => { const was = waits; waits = null; was?.done(good); };
let wound = () => { wound = () => {}; tell("reload"); }; setTimeout(() => wound(), 4000);      // timers of recipes that were running go on, best when the PC can hear of them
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
const think = h("button", { class: "plain think", "aria-label": "Think", onclick: () => { thinking = !thinking; keep("think", thinking ? "1" : "0"); buttons(); } }, icon("brain"), h("span", {}, "Think")), go = h("button", { class: "main round" });
const kit = toolbox({ say: (text) => deliver(text), put: (text) => { input.value = [input.value.trim(), text].filter(Boolean).join("\n\n"); grow(); buttons(); input.focus(); }, chat: () => state.chat || { entries: [] }, changed: () => buttons() });
const box = h("div", { class: "box" }, strip, input, file, h("div", { class: "row" }, add, kit.button, h("div", { class: "grow" }, choice), think, go)); foot.append(box);
app.append(head, main, foot);
main.addEventListener("scroll", () => { bottom = main.scrollHeight - main.scrollTop - main.clientHeight < 80; });
const working = () => Boolean(state.chat?.working), ready = () => state.line && state.pc && boot && !knocks && !pin.locked;

function send() {
  const words = input.value.trim(), empty = !words && !pictures.length && !papers.length;
  if (reading) return;
  if (working() && empty) return say("stop");
  if (!empty) deliver(words, true);
}
/** Sends a message: from the box, with what was added there, or from a card such as a quiz. Says whether the PC has it. */
function deliver(words, own = false) {
  if (waits || !ready() || !model) { if (!own) toast(waits ? "One moment, the last message is still on its way." : "Your PC cannot be reached just now."); return Promise.resolve(false); }
  const what = JSON.stringify([state.id || "", words, own ? pictures.length : 0, own ? papers.map((p) => p.name) : []]), key = unsure?.what === what ? unsure.key : letters(crypto.getRandomValues(new Uint8Array(6))), heavy = own && (pictures.length || papers.length); let done; const good = new Promise((ok) => { done = ok; }), mine = waits = { key, own, done }; bottom = true; buttons();
  say("send", { id: state.id || "", text: words, model, thinking: thinking && Boolean(state.models.find((m) => m.key === model)?.thinks), key, ...kit.order(), ...(own && pictures.length ? { pictures } : {}), ...(own && papers.length ? { files: papers.map(({ name, text, data }) => (text ? { name, text } : { name, data })) } : {}) });
  setTimeout(() => { if (waits === mine) { unsure = { key, what }; settle(false); toast(own ? "No answer from your PC. Your words are still here." : "No answer from your PC. Try it once more."); buttons(); } }, heavy ? 60000 : 15000);
  return good;
}
go.addEventListener("click", send);
function buttons() {
  const empty = !input.value.trim() && !pictures.length && !papers.length, stop = working() && empty; go.replaceChildren(icon(stop ? "stop" : "send")); go.setAttribute("aria-label", stop ? "Stop" : "Send"); go.disabled = !ready() || Boolean(reading) || Boolean(waits) || (!stop && (empty || !model));
  const sees = state.models.find((m) => m.key === model)?.sees, looks_like = state.files ? "clip" : "image";      // an older Curlicue on the PC takes only pictures
  add.hidden = !sees && !state.files; add.disabled = Boolean(waits || reading); file.accept = [sees && "image/*", state.files && DOCUMENTS].filter(Boolean).join(",");
  if (add.dataset.is !== looks_like) { add.dataset.is = looks_like; add.setAttribute("aria-label", state.files ? "Add a picture or a document" : "Add a picture"); add.replaceChildren(icon(looks_like)); }
  strip.replaceChildren(...pictures.map((data, i) => h("button", { class: "plain", "aria-label": "Take this picture out", disabled: Boolean(waits), onclick: () => { pictures.splice(i, 1); buttons(); } }, photo(data), icon("cross"))), ...papers.map((p, i) => h("button", { class: "paper", "aria-label": `Take ${p.name} out`, disabled: Boolean(waits), onclick: () => { papers.splice(i, 1); buttons(); } }, icon("file"), h("span", {}, p.name), p.note && h("small", {}, p.note), icon("cross"))), ...(reading ? [h("span", { class: "faint" }, reading)] : []));
  kit.buttons(); think.hidden = !state.models.find((m) => m.key === model)?.thinks; think.setAttribute("aria-pressed", String(thinking));
  const key = JSON.stringify(state.models); if (choice.dataset.key !== key) { choice.dataset.key = key; choice.replaceChildren(...state.models.map((m) => h("option", { value: m.key }, m.name))); } choice.value = model; choice.hidden = !state.models.length;
}
const show = (id) => { state.id = id; shared.chat = id || ""; state.list = id === null; state.chat = null; looks.clear(); kit.fresh(); kit.leave(); bottom = true; if (id !== null) say("open", { id }); draw(); };
const when = (t) => { const d = new Date(t * 1000), same = d.toDateString() === new Date().toDateString(); return same ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : d.toLocaleDateString([], { day: "numeric", month: "short" }); };
const middle = (title, ...rest) => { const s = squirrel(74); s.play?.(1); return h("div", { class: "middle" }, s, h("h2", {}, title), ...rest); };

function entry(e, last, at) {
  const result = e.who === "you" && kit.result(e.text); if (result) return result;
  if (e.who === "you") return h("div", { class: "mine" }, e.pictures ? h("div", { class: "photos" }, Array.from({ length: e.pictures }, (_, i) => looks.get(`${at}/${i}`) || (state.models.some((m) => "sees" in m) ? h("button", { class: "faint", onclick: () => say("look", { id: state.id, at, number: i }) }, icon("image"), "Show the picture") : h("span", { class: "faint" }, "A picture")))) : null, e.files ? h("div", { class: "faint" }, e.files.join(", ")) : null, e.text);
  return h("div", {}, kit.searched(e.search), e.text ? kit.prose(e.text, at, last && working(), e.search?.sources) : null, last && working() && !e.text ? h("div", { class: "busy" }, state.chat.status || "Thinking") : null, e.read ? h("p", { class: "faint" }, e.read.whole ? "Read the whole file, part by part" : `${e.read.read ? "Read" : "Looked up"} ${e.read.parts} of ${e.read.of} ${e.read.read ? "parts of" : "passages in"} the file`) : null, e.note ? h("p", { class: "faint" }, e.note) : null);
}
const PLACES = { chat: "Chat", image: "Image", agent: "Agent", models: "Models", tasks: "Task", computer: "Computer", coder: "Code" };
/** What the PC is busy with, above the chats. */
const atWork = () => h("div", { class: "work", hidden: !state.work?.length }, (state.work || []).map((w) => h("div", {}, h("div", { class: "row" }, h("b", {}, w.title), h("span", { class: "faint" }, w.waits ? "Waiting" : w.part ? `${Math.round(w.part * 100)}%` : "")), h("div", { class: "faint" }, [PLACES[w.to], !w.waits && w.status].filter(Boolean).join(" · ")), !w.waits && h("div", { class: `bar ${w.part ? "" : "open"}`, vars: { "--part": w.part || 0.3 } }, h("i")))));
const turn = (to) => { if (state.room === to) return; state.room = to; shown = ""; if (to === "pictures") say("pictures"); draw(); };
// The toys are fetched only when somebody opens them, and never when they are switched off
let playful = read("toys") !== "0", shelf = null;
const rooms = () => [["chats", "Chats", "chat"], paint.ready && ["pictures", "Pictures", "image"], playful && ["toys", "Toys", "ball"]].filter(Boolean);
function toys() {
  if (shelf) return shelf;
  shelf = middle("One moment", h("p", {}, "Fetching the toys. That is once about a megabyte."));
  import("./toyroom.js").then(({ toyShelf }) => { shelf = toyShelf(); draw(); }).catch(() => { shelf = middle("The toys could not be fetched", h("button", { onclick: () => location.reload() }, icon("again"), "Try again")); draw(); });
  return shelf;
}
const options = () => sheet("This phone", (again) => [
  flip("bell", "Messages", bell.trouble || "Your phone tells you when an answer, a picture or a timer is ready", bell.on, async () => { if (bell.trouble) return toast(bell.trouble); await bell.press(); again(); }),
  flip("ball", "Toys", "Small games and things to play with. Off: they are not shown and not loaded", playful, () => { playful = !playful; keep("toys", playful ? "1" : "0"); if (!playful) { shelf = null; if (state.room === "toys") turn("chats"); } draw(); again(); }),
  ...(ready() ? pin.rows(again) : []),
  h("p", { class: "faint" }, "To take this phone out, open Settings, Phone on your PC.")]);
const nav = h("nav", { class: "tabs", "aria-label": "Sections" }); app.append(nav);
let shown = "";
function draw() {
  const off = !state.line ? "Connecting" : state.pc === false ? "PC is off" : knocks ? "Waiting" : pin.locked ? "Locked" : state.pc && boot ? "Your PC" : "Connecting";
  head.replaceChildren(...[!state.list && h("button", { class: "plain round", "aria-label": "All chats", onclick: () => show(null) }, icon("prev")), h("h1", {}, state.list ? "Curlicue" : state.chat?.title || (state.id ? state.talks?.find((t) => t.id === state.id)?.title : "New chat") || ""), h("span", { class: `where ${ready() ? "on" : state.pc === false ? "off" : ""}` }, off), state.list && secret && h("button", { class: "plain round", "aria-label": "This phone", onclick: options }, icon("gear")), state.list && state.room === "chats" && !pin.locked && !knocks && h("button", { class: "plain round", "aria-label": "New chat", onclick: () => show("") }, icon("plus"))].filter(Boolean));
  const all = rooms(); nav.hidden = !secret || !state.list || all.length < 2; nav.replaceChildren(...all.map(([to, name, sign]) => h("button", { "aria-pressed": String(state.room === to), onclick: () => turn(to) }, icon(sign), name)));
  const own = state.list && state.room === "pictures", play = state.list && state.room === "toys" && secret; foot.hidden = !secret || pin.locked || knocks || (state.list && !own); if (foot.firstChild !== (own ? paint.foot : box)) foot.replaceChildren(own ? paint.foot : box); if (own) paint.buttons(); else buttons();
  const lost = play ? "" : refused || !secret ? "link" : pin.locked ? "pin" : knocks ? "knock" : state.pc === false && !state.talks ? "off" : !state.talks ? "wait" : "", key = JSON.stringify([lost, state.list, state.id, state.room, state.list && state.talks, !state.list && state.chat && state.chat.entries.length]);
  if (lost || state.list || !state.chat || key !== shown) {
    const before = state.list ? main.scrollTop : 0;
    if (lost === "pin") { const page = pin.page(); if (main.firstChild !== page) main.replaceChildren(page); }
    else if (lost) main.replaceChildren(lost === "knock" ? middle("Almost in", h("p", {}, "Press “Let it in” on your PC. Curlicue asks there, on the page with the code."), sign && h("p", { class: "faint" }, `If it shows more than one phone, this one is ${sign}.`)) : lost === "link" ? middle(removed || (secret ? "This link has ended" : "Hello"), h("p", {}, "On your PC, open Curlicue, then Settings, Phone. Point the camera of this phone at the code there.")) : lost === "off" ? middle("Your PC is off", h("p", {}, "Turn it on and open Curlicue. This page connects by itself.")) : shown === key ? main.firstChild : middle("One moment", h("p", {}, "Looking for your PC.")));
    else if (play) { const page = toys(); if (main.firstChild !== page) main.replaceChildren(page); }
    else if (own) { const page = paint.page(); if (main.firstChild !== page) main.replaceChildren(page); }
    else if (state.list) { main.replaceChildren(atWork(), state.talks.length ? h("div", { class: "talks" }, state.talks.map((t) => h("button", { onclick: () => show(t.id) }, h("b", {}, t.title || "Chat"), h("span", {}, t.state === "running" ? "Answering…" : t.state === "queued" ? "Waiting" : when(t.updated))))) : middle("No chats yet", h("button", { class: "main", onclick: () => show("") }, icon("plus"), "New chat"))); main.scrollTop = before; }
    else if (!state.chat) main.replaceChildren(state.id === "" ? middle("What is on your mind?") : h("p", { class: "busy" }, "Fetching the chat"));
    shown = key; if (lost || state.list || !state.chat) return;
  }
  messages(); if (bottom) main.scrollTop = main.scrollHeight;
}
/** Only what is different is drawn again: a card that somebody uses, a map or a running program must stay as it is while the rest changes. */
let log = null; const rows = new Map();
function messages() {
  const c = state.chat, list = [];
  if (log?.dataset.id !== c.id) { log = h("div", { class: "chat", role: "log", "data-id": c.id }); rows.clear(); }
  const put = (name, key, make) => { let row = rows.get(name); if (row?.key !== key) { const fresh = make(); rows.set(name, row = { key, node: row ? inPlace(row.node, fresh) : fresh }); } list.push(row.node); };
  if (c.cut) put("cut", "", () => h("p", { class: "faint" }, "The beginning of this long chat is only on your PC."));
  c.entries.forEach((e, i) => { const at = i + c.cut, last = i === c.entries.length - 1, now = last && working(); put(at, JSON.stringify([e, now, now && !e.text && c.status, state.models.some((m) => "sees" in m), kit.mark(), Array.from({ length: e.pictures || 0 }, (_, k) => looks.has(`${at}/${k}`))]), () => entry(e, last, at)); });
  (c.waiting || []).forEach((w, i) => put(`w${i}`, w, () => kit.result(w) || h("div", { class: "mine waiting" }, w)));
  for (const node of [...log.children]) if (!list.includes(node)) node.remove();
  list.forEach((node, i) => { if (log.children[i] !== node) log.insertBefore(node, log.children[i] || null); });
  if (main.firstChild !== log) main.replaceChildren(log);
}
const soon = onFrame(draw);

const pin = guard(say, { draw: () => draw(), pc: (what, more) => ask(what, more) });
const bell = bells(say, () => draw());
const paint = gallery(say, () => { if (state.list && state.room === "pictures") draw(); }, smaller);
connect_to({ say, ready });
const dark = matchMedia("(prefers-color-scheme: dark)"), dress = () => { document.documentElement.dataset.theme = dark.matches ? "dark" : "light"; }; dress(); dark.addEventListener("change", dress);
draw();
if (secret) connect();
