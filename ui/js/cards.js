// What the tools of Chat look like: recipes, study cards, charts, live sums, checklists and code that can run.
// The model writes a block of plain lines, and here they become something to use. Everything is added as text, so nothing in a reply can run by itself.
import { h, icon, svg, toast } from "./util.js";
import { post, state } from "./state.js";
import { copy, inline } from "./markdown.js";

// ---------------------------------------------------------------- what somebody did with a card, so that drawing it again does not lose it
const kept = new Map();
const mark = (text) => { let a = 5381, b = 52711; for (let i = 0; i < text.length; i++) { const c = text.charCodeAt(i); a = (a * 33) ^ c; b = (b * 31) ^ c; } return `${(a >>> 0).toString(36)}${(b >>> 0).toString(36)}`; };
function memory(source, start) {
  const key = `${state.private ? "p" : "c"}${mark(source)}`;
  if (!kept.has(key)) kept.set(key, { ...start(), ...(state.private ? {} : saved(key)) });
  const all = kept.get(key);
  return { all, save() { if (state.private) return; try { localStorage.setItem(`card-${key}`, JSON.stringify({ ...all, when: Date.now() })); } catch { /* then until the window is closed */ } } };
}
function saved(key) { try { return JSON.parse(localStorage.getItem(`card-${key}`)) || {}; } catch { return {}; } }
/** Nothing of private mode stays behind, and of the others only the last 200. */
export function forget() { for (const key of [...live.keys()]) if (key.startsWith("p")) live.delete(key); for (const key of [...kept.keys()]) if (key.startsWith("p")) kept.delete(key); for (const [name, clock] of clocks) if (name.startsWith("p")) { clearInterval(clock.tick); clocks.delete(name); } }
try {
  const mine = Object.keys(localStorage).filter((k) => k.startsWith("card-")).map((k) => [k, saved(k.slice(5)).when || 0]).sort((a, b) => b[1] - a[1]);
  for (const [k] of mine.slice(200)) localStorage.removeItem(k);
} catch { /* no matter */ }

// ---------------------------------------------------------------- reading the lines
const plain = (text) => text.replace(/\*\*|__|`/g, "").trim();
/** Lines such as "step: 9 | Boil it" as [["step", "9 | Boil it"], …]. Bullets and bold are forgiven. */
const pairs = (source) => source.split("\n").map((line) => /^\s*(?:[-•]\s+)?\**([a-z][\w ]{0,30}?\*?)\**\s*:\s*\**\s*(.*)$/i.exec(line)).filter(Boolean).map((m) => [m[1].toLowerCase(), m[2].trim()]);
const split = (text) => { const at = text.indexOf("|"); return at < 0 ? ["", text.trim()] : [text.slice(0, at).trim(), text.slice(at + 1).trim()]; };
const frame = (kind, sign, title, body, more = []) => h("section", { class: `tool-card tool-${kind}`, "aria-label": title || kind }, h("header", {}, icon(sign), h("h3", {}, title || kind), ...more), body);
const small = (sign, name, run) => h("button", { class: "icon quiet", title: name, "aria-label": name, onclick: run }, icon(sign));

// ---------------------------------------------------------------- recipes
const PARTS = { "½": 0.5, "⅓": 1 / 3, "⅔": 2 / 3, "¼": 0.25, "¾": 0.75, "⅕": 0.2, "⅛": 0.125 };
const NUMBER = /(\d+)\s+(\d+)\/(\d+)|(\d+)\/(\d+)|(\d+(?:[.,]\d+)?)(?:\s*([½⅓⅔¼¾⅕⅛]))?|([½⅓⅔¼¾⅕⅛])/g;
const nice = (n) => {
  if (n >= 20) return String(Math.round(n >= 100 ? n / 5 : n) * (n >= 100 ? 5 : 1));
  const whole = Math.floor(n + 0.02), rest = n - whole, part = Object.entries(PARTS).find(([, v]) => Math.abs(v - rest) < 0.03);
  return rest < 0.03 ? String(whole) : part ? `${whole || ""}${part[0]}` : String(Math.round(n * 10) / 10);
};
/** "1 1/2 cups" for twice as many people is "3 cups". Only the first amount and its range change, so "2 tins (400 g each)" keeps its 400 g. */
export function scaled(amount, times) {
  if (times === 1) return amount;
  let done = false, end = 0;
  return amount.replace(NUMBER, (all, w, t, l, ft, fl, n, extra, lone, at) => {
    const near = done && /^\s*(-|–|to)\s*$/.test(amount.slice(end, at));
    if (done && !near) return all;
    const value = w ? +w + t / l : ft ? ft / fl : lone ? PARTS[lone] : parseFloat(n.replace(",", ".")) + (extra ? PARTS[extra] : 0);
    done = true; end = at + all.length;
    return nice(value * times);
  });
}
const clocks = new Map();
const ticking = (left) => `${Math.floor(left / 60)}:${String(Math.floor(left % 60)).padStart(2, "0")}`;
function ring() {
  try {
    const sound = new AudioContext(), now = sound.currentTime;
    for (const [i, pitch] of [[0, 660], [1, 880], [2, 660], [3, 880]]) { const tone = sound.createOscillator(), loud = sound.createGain(); tone.type = "triangle"; tone.frequency.value = pitch; loud.gain.setValueAtTime(0.0001, now + i * 0.28); loud.gain.exponentialRampToValueAtTime(0.25, now + i * 0.28 + 0.02); loud.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.28 + 0.26); tone.connect(loud).connect(sound.destination); tone.start(now + i * 0.28); tone.stop(now + i * 0.28 + 0.3); }
    setTimeout(() => sound.close(), 1600);
  } catch { /* the message is still shown */ }
}
/** A button that counts down. It goes on when the card is drawn again. */
function timer(name, minutes, what) {
  const key = `${state.private ? "p" : "c"}${name}`, button = h("button", { class: "small timer num", title: `Start a timer: ${what}` });
  const show = () => { const c = clocks.get(key); button.replaceChildren(icon(c ? "stop" : "play"), c ? ticking(Math.max(0, (c.end - Date.now()) / 1000)) : `${minutes} min`); button.classList.toggle("on", Boolean(c)); };
  button.onclick = () => {
    if (clocks.has(key)) { clearInterval(clocks.get(key).tick); clocks.delete(key); return show(); }
    const clock = { end: Date.now() + minutes * 60000, show };
    clock.tick = setInterval(() => { if (Date.now() >= clock.end) { clearInterval(clock.tick); clocks.delete(key); ring(); toast(`Time is up: ${what}`); } clock.show(); }, 500);
    clocks.set(key, clock); show();
  };
  if (clocks.has(key)) clocks.get(key).show = show;
  show();
  return button;
}
function recipe(source, busy) {
  const all = pairs(source), one = (name) => plain(all.find(([k]) => k === name)?.[1] || ""), many = (...names) => all.filter(([k]) => names.includes(k)).map(([, v]) => split(plain(v)));
  const goods = many("ingredient", "ingredients"), steps = many("step", "steps"), tips = all.filter(([k]) => k === "tip" || k === "tips").map(([, v]) => v), title = one("title") || "Recipe";
  if (!goods.length && !steps.length) return null;
  const base = Math.max(1, parseInt(one("serves") || one("servings"), 10) || 2), m = memory(source, () => ({ serves: base, have: [], done: [] })), s = m.all, body = h("div", { class: "recipe" });
  const flip = (list, i) => { s[list] = s[list].includes(i) ? s[list].filter((x) => x !== i) : [...s[list], i]; m.save(); draw(); };
  const people = (by) => { s.serves = Math.min(99, Math.max(1, s.serves + by)); m.save(); draw(); };
  function draw() {
    const times = s.serves / base;
    body.replaceChildren(h("div", { class: "row small muted" }, h("span", { class: "row stepper" }, h("button", { class: "icon small", "aria-label": "Fewer people", disabled: s.serves < 2, onclick: () => people(-1) }, "−"), h("b", { class: "num" }, `Serves ${s.serves}`), h("button", { class: "icon small", "aria-label": "More people", onclick: () => people(1) }, "+")), one("time") && h("span", {}, one("time")), s.serves !== base && h("button", { class: "quiet small", onclick: () => { s.serves = base; m.save(); draw(); } }, "Back to the original")),
      h("div", { class: "recipe-parts" }, goods.length > 0 && h("ul", { class: "goods" }, goods.map(([amount, name], i) => h("li", {}, h("label", { class: s.have.includes(i) ? "done" : "" }, h("input", { type: "checkbox", checked: s.have.includes(i), onchange: () => flip("have", i) }), h("span", {}, amount && h("b", { class: "num" }, `${scaled(amount, times)} `), name))))),
        steps.length > 0 && h("ol", { class: "steps" }, steps.map(([minutes, text], i) => { const long = parseFloat(minutes); return h("li", { class: s.done.includes(i) ? "done" : "" }, h("button", { class: "step-mark num", "aria-pressed": String(s.done.includes(i)), "aria-label": `Step ${i + 1} is done`, onclick: () => flip("done", i) }, s.done.includes(i) ? icon("check") : i + 1), h("div", {}, inline(text)), long > 0 && long < 1000 && timer(`${mark(source)}${i}`, long, text.slice(0, 60))); }))),
      ...tips.map((t) => h("p", { class: "small muted" }, inline(`Tip: ${t}`))), busy ? h("div", { class: "faint small typing" }, "Writing it down") : "");
  }
  draw();
  return frame("recipe", "pot", title, body, busy ? [] : [small("copy", "Copy the shopping list", () => copy(goods.filter((_, i) => !s.have.includes(i)).map(([a, n]) => `- ${[scaled(a, s.serves / base), n].filter(Boolean).join(" ")}`).join("\n")))]);
}

// ---------------------------------------------------------------- study
/** The questions of a quiz: [{ask, answers: [{text, right}], why, doubtful}] */
function questions(all, busy) {
  const asks = [];
  for (const [key, value] of all) {
    if (key === "q" || key === "question") asks.push({ ask: value, answers: [], why: "" });
    else if (/^a ?\*?$|^answer ?\*?$/.test(key) && asks.length) asks.at(-1).answers.push({ text: value.replace(/\s*\*$/, ""), right: key.endsWith("*") || /[^*]\*$/.test(value) });
    else if (/^(right|correct|wrong)$/.test(key) && asks.length) { asks.at(-1).answers.push({ text: value, right: key !== "wrong" }); asks.at(-1).mix = true; }
    else if (key === "why" && asks.length) asks.at(-1).why = value;
  }
  const next = busy && asks.length && !asks.at(-1).why ? asks.pop() : null;      // still being written. It can be answered when all its answers are there
  for (const q of asks) if (q.mix) q.answers = q.answers.map((a) => [mark(`${q.ask}|${a.text}`), a]).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).map(([, a]) => a);      // always the same order for the same question
  // Models sometimes mark one answer and explain another
  const names = (q, a) => { const text = plain(a.text).toLowerCase(); return text.length > 2 && plain(q.why).toLowerCase().includes(text); };
  for (const q of asks) q.doubtful = q.answers.some((a) => !a.right && names(q, a)) && !q.answers.some((a) => a.right && names(q, a));
  return Object.assign(asks.filter((q) => q.answers.length > 1 && q.answers.some((a) => a.right)), { next });
}
/** What the user sends to the model at the end. */
function report(title, good, picks) {
  const won = good.filter((q, i) => q.answers[picks[i]]?.right).length;
  const line = (q, i) => { const mine = q.answers[picks[i]], right = plain(q.answers.find((a) => a.right).text); return `${i + 1}. ${plain(q.ask)}\n${!mine ? `Not answered. The quiz says ${right}.` : mine.right ? `I said ${plain(mine.text)}: right.` : `I said ${plain(mine.text)}: wrong, the quiz says ${right}.`}${q.doubtful ? " But its explanation names another answer, so check this one." : ""}`; };
  return `I finished the quiz “${title}” with ${won} of ${good.length} right.\n\n${good.map(line).join("\n\n")}\n\nTell me how I did, and explain what I got wrong.`;
}
/** The other way round: what report() wrote, as {title, won, rows, ask}, or null when a message is something else. */
export function readReport(text) {
  const [head, ...parts] = String(text || "").split("\n\n"), m = /^I finished the quiz “(.*)” with (\d+) of (\d+) right\.$/.exec(head);
  if (!m || !Number(m[3]) || parts.length < Number(m[3])) return null;
  const ask = parts.splice(Number(m[3])).join("\n\n"), rows = parts.map((p) => {
    const r = /^\d+\. (.*)\n(?:I said (.*?): (?:right\.|wrong, the quiz says (.*?)\.)|Not answered\. The quiz says (.*?)\.)( But its explanation names another answer, so check this one\.)?$/.exec(p);
    return r && { ask: r[1], mine: r[2] ?? "", right: r[3] ?? r[4] ?? r[2], state: r[2] === undefined ? "skipped" : r[3] === undefined ? "right" : "wrong", doubtful: Boolean(r[5]) };
  });
  return rows.every(Boolean) ? { title: m[1], won: Number(m[2]), rows, ask, fixed: [head, ...parts].join("\n\n") } : null;      // fixed: all but the question at the end
}
// The result that is being typed out now. It goes by the clock, so that drawing the message again does not start it over
let typed = { text: "", at: 0 };
const calm = matchMedia("(prefers-reduced-motion: reduce)");
export function typeOut(text) { typed = { text, at: performance.now() + 550 }; }
/** What somebody sent with Submit, as a card and not as the text that the model reads. null for any other message. */
export function resultCard(text) {
  const r = readReport(text);
  if (!r) return null;
  const leaves = [], write = (tag, words, options = {}) => { const shown = h("span"), rest = h("span", { class: "unwritten" }), node = h(tag, options, shown, rest); leaves.push({ node, shown, rest, words, seen: -1 }); return node; };
  const marks = r.rows.map((row) => h("i", { class: row.state }));
  const title = write("h3", r.title), rows = r.rows.map((row) => h("li", { class: row.state }, h("span", { class: "result-sign" }, icon(row.state === "right" ? "check" : row.state === "wrong" ? "cross" : "dot")),
    h("div", {}, write("div", row.ask, { class: "small muted" }), h("div", { class: "result-said" }, row.state === "skipped" ? write("span", "Not answered", { class: "muted" }) : write(row.state === "wrong" ? "s" : "b", row.mine), row.state !== "right" && write("b", row.right)), row.doubtful && write("div", "The quiz may be wrong here", { class: "small warn" }))));
  const node = h("section", { class: "result-card", "aria-label": `Your result: ${r.won} of ${r.rows.length} right` }, h("header", {}, icon("brain"), title, h("span", { class: "result-score num" }, h("b", {}, r.won), ` of ${r.rows.length}`)), h("div", { class: "result-marks", "aria-hidden": "true" }, marks), h("ol", {}, rows), r.ask && write("p", r.ask));
  const all = leaves.reduce((sum, l) => sum + l.words.length, 0), lasts = Math.min(5200, Math.max(1800, all * 14));
  /** Everything has its place from the start: what is not written yet is only invisible, so nothing moves. */
  function show(upTo) {
    let left = upTo;
    for (const l of leaves) {
      const n = Math.max(0, Math.min(l.words.length, Math.floor(left))); left -= l.words.length;
      if (n !== l.seen) { l.seen = n; l.shown.textContent = l.words.slice(0, n); l.rest.textContent = l.words.slice(n); }
      l.node.classList.toggle("writing", n > 0 && n < l.words.length);
    }
    rows.forEach((row, i) => { const on = Boolean(row.querySelector("div > div > span")?.textContent); row.classList.toggle("on", on); marks[i].classList.toggle("on", on); });
  }
  const part = () => (performance.now() - typed.at) / lasts;
  if (typed.text !== text || calm.matches || part() >= 1) show(all);
  else {
    show(Math.max(0, part()) * all);
    let was = false;
    const step = () => { if (node.isConnected) was = true; else if (was) return; const p = part(); show(Math.max(0, Math.min(1, p)) * all); if (p < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }
  return node;
}
/** A quiz stays the same piece of the page while more questions are written: made anew for every word, its buttons flicker under the mouse and lose clicks. */
const live = new Map();
let place = { at: "", n: 0 };
/** Call this before a message is drawn: which message it is. */
export function placing(at) { place = { at: `${state.private ? "p" : "c"}${at}`, n: 0 }; }
function quiz(source, busy, { say, free = true, sent } = {}) {
  const all = pairs(source), title = plain(all.find(([k]) => k === "title")?.[1] || "") || "Quiz", good = questions(all, busy);
  if (!good.length && !(busy && all.length)) return null;
  const key = `${place.at}:${place.n++}`, same = good.length ? `${title}|${good[0].ask}` : "";
  let q = live.get(key);
  if (!q || (q.same && q.same !== same) || (busy && q.done())) {
    live.delete(key);
    live.set(key, q = quizCard());
    for (const [old, { node }] of live) if (live.size > 40 && old !== key && !node.isConnected) live.delete(old);
  }
  q.same = same;
  q.update(title, good, source, busy, say, free, sent);
  return q.node.isConnected ? Object.assign(h("div", { class: "held" }), { held: q.node }) : q.node;      // it is on the page already: inPlace() leaves it there
}
function quizCard() {
  let title = "", good = [], busy = true, say = null, free = true, settled = null, s = { picks: {} }, save = () => {}, armed = false, flying = false, there = () => false;
  const sent = () => flying || (tried() > 0 && there(readReport(report(title, good, s.picks))?.fixed));      // the chat itself knows: a result that was deleted can be sent again
  // The question that is being written: its words as they come. The answers are only grey bars until all are there, because the right one is written first
  const words = h("legend"), bars = h("div", { class: "answers" }), soon = h("fieldset", { class: "soon", "aria-busy": "true" }, words, bars);
  const rows = [], list = h("div", { class: "quiz" }), told = h("span", { class: "grow muted num" });
  const submit = h("button", { class: "small main", onclick: () => { if (armed && waits()) armed = false; else if (waits()) armed = true; else return send(); paint(); } });
  const again = h("button", { class: "small", onclick: () => { s.picks = {}; armed = false; save(); paint(); } }, icon("again"), "Start again");
  const waits = () => busy || !free, tried = () => good.filter((_, i) => s.picks[i] !== undefined).length;
  async function send() {
    armed = false; flying = true; paint();
    await say(report(title, good, s.picks), true);
    flying = false; paint();
  }
  function row(q, i) {
    const signs = q.answers.map(() => h("span", { class: "sign" }));
    const buttons = q.answers.map((a, k) => h("button", { onclick: () => { if (s.picks[i] !== undefined) return; s.picks[i] = k; save(); paint(); } }, h("span", {}, inline(a.text)), signs[k]));
    const why = h("p", { class: "small muted" }), doubt = h("p", { class: "small warn" }, "The explanation names another answer than the one marked as right, so the model may have made a mistake here.");
    let shown = null;
    return { is: JSON.stringify([q.ask, q.answers]), node: h("fieldset", {}, h("legend", {}, `${i + 1}. `, inline(q.ask)), h("div", { class: "answers" }, buttons), why, doubt), paint(now) {
      const pick = s.picks[i], open = pick === undefined;
      buttons.forEach((button, k) => {
        const look = open ? "" : now.answers[k].right ? "right" : k === pick ? "wrong" : "rest";
        if (button.className === look && button.disabled === !open) return;
        button.className = look; button.disabled = !open;
        signs[k].replaceChildren(...(look === "right" ? [icon("check")] : look === "wrong" ? [icon("cross")] : []));
      });
      if (shown !== now.why) { shown = now.why; why.replaceChildren(...[inline(now.why)].flat()); }
      why.hidden = open || !now.why; doubt.hidden = open || !now.doubtful;
    } };
  }
  function paint() {
    good.forEach((q, i) => {
      if (rows[i]?.is !== JSON.stringify([q.ask, q.answers])) { const fresh = row(q, i); rows[i] ? rows[i].node.replaceWith(fresh.node) : list.append(fresh.node); rows[i] = fresh; }
      rows[i].paint(q);
    });
    rows.splice(good.length).forEach((r) => r.node.remove());
    soon.hidden = !busy || !good.next;
    if (!soon.hidden) {
      words.textContent = `${good.length + 1}. ${plain(good.next.ask)}`;
      while (bars.childElementCount > good.next.answers.length) bars.lastChild.remove();
      while (bars.childElementCount < good.next.answers.length) bars.append(h("div", { class: "bar-soon" }, h("i", { vars: { "--long": `${[46, 30, 58, 38][bars.childElementCount % 4]}%` } })));
    }
    const n = tried(), left = good.length - n, won = good.filter((q, i) => q.answers[s.picks[i]]?.right).length;
    told.textContent = busy ? `${n ? `${n} answered. ` : ""}Writing ${good.length ? "more" : "the"} questions` : armed && left ? `${left} to go, then it is submitted` : !left ? `${won} of ${good.length} right` : `${n} of ${good.length} answered`;
    const over = sent();
    submit.hidden = !say; submit.disabled = over || (!n && !armed);
    submit.textContent = over ? "Submitted" : armed && waits() ? "Submits when it is ready" : "Submit";
    submit.title = over ? "" : waits() ? "Sends your answers as soon as the quiz is written and you have answered everything" : left ? "Sends what you have answered so far" : "Sends your answers, so that the model can say how you did";
    again.hidden = !n || busy;
    if (armed && !waits() && !left) { armed = false; setTimeout(send); }      // not in the middle of drawing
  }
  const node = frame("quiz", "brain", "Quiz", h("div", { class: "quiz" }, list, soon, h("div", { class: "row small" }, told, again, submit)));
  return { node, done: () => settled !== null, update(name, next, source, writing, tell, may, inChat = () => false) {
    [good, busy, say, free, there] = [next, writing, tell, may, inChat];
    if (name !== title) { title = name; node.querySelector("h3").textContent = name; node.setAttribute("aria-label", name); }
    if (!busy && source !== settled) {                           // it is whole: from now on the answers are remembered with it
      const m = memory(source, () => ({ picks: {} }));
      if (settled === null && Object.keys(s.picks).length) Object.assign(m.all, s);
      settled = source; s = m.all; save = m.save; save();
    }
    paint();
  } };
}
/** Puts a message that was drawn anew in place of the old one, but leaves the cards that are being used where they are. Answers the node to show. */
export function inPlace(old, fresh) {
  const marks = [...fresh.querySelectorAll(".held")];
  if (!marks.length) return fresh;
  if (old && marks.every((m) => old !== m.held && old.contains(m.held))) { patch(old, fresh); return old; }
  marks.forEach((m) => m.replaceWith(m.held));
  return fresh;
}
function patch(old, fresh) {
  const plan = [...fresh.childNodes].map((n) => { const m = n.held ? n : n.querySelector?.(".held"); return [n, m && [...old.childNodes].find((c) => c.contains(m.held))]; });
  const stay = new Set(plan.map(([, c]) => c));
  for (const c of [...old.childNodes]) if (!stay.has(c)) c.remove();
  let at = old.firstChild;
  for (const [n, c] of plan) { if (!c) old.insertBefore(n, at); else { if (n.held !== c) patch(c, n); at = c.nextSibling; } }
}
function flash(source, busy) {
  const title = plain(pairs(source).find(([k]) => k === "title")?.[1] || "") || "Flash cards", cards = source.split("\n").filter((l) => l.includes("|") && !/^\s*title\s*:/i.test(l) && !/^[\s|:-]+$/.test(l)).map((l) => split(l.replace(/^\s*[-•|]\s*/, "").replace(/\|\s*$/, ""))).filter(([a, b]) => a && b);
  if (!cards.length) return null;
  const m = memory(source, () => ({ at: 0, turned: false, line: null, known: 0 })), s = m.all, body = h("div", { class: "flash" });
  const line = () => (s.line && s.line.every((i) => i < cards.length) && !busy ? s.line : cards.map((_, i) => i));
  const go = (change) => { Object.assign(s, change); m.save(); draw(); };
  const answer = (knew) => { const now = line(), rest = now.slice(1); go({ line: knew ? rest : [...rest, now[0]], known: s.known + (knew ? 1 : 0), turned: false }); };      // what you did not know comes again
  function draw() {
    const now = line(), card = cards[now[0]];
    if (!card) return body.replaceChildren(h("p", {}, `You know all ${cards.length}.`), h("div", {}, h("button", { class: "small", onclick: () => go({ line: null, known: 0, turned: false }) }, icon("again"), "Start again")));
    body.replaceChildren(h("button", { class: `flash-card ${s.turned ? "turned" : ""}`, onclick: () => go({ turned: !s.turned }), title: "Turn it over" }, h("span", {}, inline(card[s.turned ? 1 : 0])), h("span", { class: "faint small" }, s.turned ? "Back" : "Front: press to turn")),
      h("div", { class: "row small" }, h("span", { class: "grow muted num" }, busy ? `${cards.length} so far` : `${now.length} left`), s.turned && !busy && h("button", { class: "small", onclick: () => answer(false) }, "Again later"), s.turned && !busy && h("button", { class: "small main", onclick: () => answer(true) }, "I knew it")));
  }
  draw();
  return frame("flash", "brain", title, body);
}

// ---------------------------------------------------------------- checklists
function checklist(source, busy) {
  const title = plain(pairs(source).find(([k]) => k === "title")?.[1] || "") || "Checklist", rows = [];
  for (const line of source.split("\n")) {
    const group = /^\s*#+\s*(.+)$/.exec(line), item = /^\s*(?:[-*•]\s*)?\[([ xX]?)\]\s*(.+)$/.exec(line);
    if (group) rows.push({ group: plain(group[1]) });
    else if (item) { const at = item[2].indexOf("|"); rows.push({ text: at < 0 ? item[2] : item[2].slice(0, at).trim(), more: at < 0 ? "" : item[2].slice(at + 1).trim(), start: /x/i.test(item[1]) }); }
  }
  const items = rows.filter((r) => r.text);
  if (!items.length) return null;
  const m = memory(source, () => ({ done: rows.flatMap((r, i) => (r.start ? [i] : [])) })), s = m.all, body = h("div", { class: "todo" });
  function draw() {
    body.replaceChildren(...rows.map((r, i) => (r.group ? h("h4", {}, r.group) : h("label", { class: s.done.includes(i) ? "done" : "" }, h("input", { type: "checkbox", checked: s.done.includes(i), onchange: () => { s.done = s.done.includes(i) ? s.done.filter((x) => x !== i) : [...s.done, i]; m.save(); draw(); } }), h("span", {}, inline(r.text), r.more && h("span", { class: "faint small" }, " ", inline(r.more)))))),
      h("div", { class: "bar slim", vars: { "--part": s.done.length / items.length } }, h("i")), h("div", { class: "faint small num" }, busy ? "Writing more" : `${s.done.length} of ${items.length} done`));
  }
  draw();
  return frame("list", "choose", title, body, [small("copy", "Copy", () => copy(rows.map((r, i) => (r.group ? `\n## ${r.group}` : `- [${s.done.includes(i) ? "x" : " "}] ${r.text}${r.more ? ` (${r.more})` : ""}`)).join("\n").trim()))]);
}

// ---------------------------------------------------------------- live sums. A small calculator of its own: nothing that a model writes is run as code
const DOES = { min: Math.min, max: Math.max, round: (n, d = 0) => Math.round(n * 10 ** d) / 10 ** d, sqrt: Math.sqrt, abs: Math.abs, floor: Math.floor, ceil: Math.ceil, sum: (...all) => all.reduce((a, b) => a + b, 0), average: (...all) => all.reduce((a, b) => a + b, 0) / all.length };
/** Works out a formula. value(name) answers what another line is worth. Throws when it is not understood. */
export function work(text, names, value) {
  let i = 0;
  const source = text.replace(/[×·]/g, "*").replace(/÷/g, "/").replace(/[−–]/g, "-").replace(/(\d),(?=\d{3}\b)/g, "$1"), low = source.toLowerCase(), order = [...names].sort((a, b) => b.length - a.length);
  const gap = () => { while (/\s/.test(source[i] || "")) i++; }, wrong = () => { throw new Error("This line is not understood"); };
  const eat = (sign) => { gap(); if (source[i] !== sign) return false; i++; return true; };
  function sum() { let a = product(); for (;;) { if (eat("+")) a += product(); else if (eat("-")) a -= product(); else return a; } }
  function product() { let a = power(); for (;;) { gap(); if (source.startsWith("**", i)) return wrong(); if (eat("*")) a *= power(); else if (eat("/")) a /= power(); else return a; } }
  function power() { if (eat("-")) return -power(); if (eat("+")) return power(); const a = single(); gap(); if (source.startsWith("**", i)) { i += 2; return a ** power(); } return eat("^") ? a ** power() : a; }
  function single() {
    gap();
    if (eat("(")) { const a = sum(); if (!eat(")")) wrong(); return hundredth(a); }
    const name = order.find((n) => low.startsWith(n, i) && !/[\w]/.test(low[i + n.length] || ""));      // the longest first, because names have spaces: "use per 100 km"
    if (name) { i += name.length; return hundredth(value(name)); }
    const digits = /^[$€£]?\s*(\d+(?:\.\d+)?|\.\d+)/.exec(source.slice(i));
    if (digits) { i += digits[0].length; return hundredth(Number(digits[1])); }
    const call = /^([a-z]+)\s*\(/.exec(low.slice(i));
    if (call && Object.hasOwn(DOES, call[1])) { i += call[0].length; const all = []; do all.push(sum()); while (eat(",")); if (!eat(")")) wrong(); return DOES[call[1]](...all); }
    return wrong();
  }
  function hundredth(a) { gap(); if (source[i] !== "%" || /^\s*[\w(]/.test(source.slice(i + 1))) return a; i++; return a / 100; }
  const end = sum(); gap();
  if (i < source.length || !Number.isFinite(end)) wrong();
  return end;
}
const money = /^[$€£¥]/;
const said = (n, unit) => { const text = n.toLocaleString("en", money.test(unit) ? { minimumFractionDigits: Number.isInteger(n) ? 0 : 2, maximumFractionDigits: 2 } : { maximumFractionDigits: Math.abs(n) < 1 ? 4 : 2 }); return money.test(unit) ? `${n < 0 ? "−" : ""}${unit[0]}${text.replace("-", "")}${unit.slice(1)}` : `${text}${unit ? (unit === "%" ? "%" : ` ${unit}`) : ""}`; };
export function lines(source) {
  return source.split("\n").map((l) => /^\s*(?:[-*•]\s+)?([^=|#]+?)\s*=\s*(.+)$/.exec(l)).filter(Boolean).map((m) => { const at = m[2].indexOf("|"), rule = plain(at < 0 ? m[2] : m[2].slice(0, at)), fixed = /^[$€£]?\s*(-?[\d,]*\.?\d+)\s*(%?)$/.exec(rule); return { name: plain(m[1]), rule, unit: at < 0 ? fixed?.[2] || (/^[$€£]/.exec(rule)?.[0] ?? "") : plain(m[2].slice(at + 1)), number: fixed ? Number(fixed[1].replace(/,/g, "")) : null, hundred: fixed?.[2] === "%" }; });
}
/** What every line is worth: {name: number, or an Error}. given: numbers that the user changed. */
export function worth(rows, given = {}) {
  const by = new Map(rows.map((r) => [r.name.toLowerCase(), r])), out = new Map(), going = new Set();
  const value = (name) => {
    if (out.has(name)) { const v = out.get(name); if (v instanceof Error) throw v; return v; }
    const r = by.get(name);
    if (going.has(name)) throw new Error("This goes round in a circle");
    going.add(name);
    try { const v = r.number !== null ? (given[name] ?? r.number) / (r.hundred ? 100 : 1) : work(r.rule, by.keys(), value); out.set(name, v); return v; } catch (error) { out.set(name, error); throw error; } finally { going.delete(name); }
  };
  for (const name of by.keys()) try { value(name); } catch { /* it is told beside the line */ }
  return out;
}
function sums(source, busy) {
  const rows = lines(source), title = plain(pairs(source).find(([k]) => k === "title")?.[1] || "") || "Sums";
  if (!rows.length) return null;
  const m = memory(source, () => ({ given: {} })), s = m.all, outs = new Map(), back = h("button", { class: "quiet small", onclick: () => { s.given = {}; m.save(); for (const [name, box] of boxes) box.value = rows.find((r) => r.name.toLowerCase() === name).number; show(); } }, "Back to the original"), boxes = new Map();
  const show = () => { const now = worth(rows, s.given); for (const [name, [node, r]] of outs) { const v = now.get(name); node.textContent = v instanceof Error ? (busy ? "…" : v.message) : said(v, r.unit); node.classList.toggle("faint", v instanceof Error); } back.hidden = !Object.keys(s.given).length; };
  const body = h("div", { class: "sums" }, rows.map((r) => {
    const name = r.name.toLowerCase();
    if (r.number === null) { const node = h("b", { class: "num" }); outs.set(name, [node, r]); return h("div", { class: "sum out", title: `= ${r.rule}` }, h("span", {}, r.name), node); }
    const box = h("input", { type: "number", step: "any", value: s.given[name] ?? r.number, "aria-label": r.name, oninput: () => { if (box.value === "" || !Number.isFinite(box.valueAsNumber)) return; if (box.valueAsNumber === r.number) delete s.given[name]; else s.given[name] = box.valueAsNumber; m.save(); show(); } });
    boxes.set(name, box);
    return h("label", { class: "sum" }, h("span", {}, r.name), h("span", { class: "row" }, money.test(r.unit) && h("span", { class: "muted" }, r.unit[0]), box, h("span", { class: "muted small unit" }, r.hundred ? "%" : money.test(r.unit) ? r.unit.slice(1) : r.unit)));
  }));
  show();
  return frame("sums", "sums", title, h("div", { class: "sums-box" }, body, back), [small("copy", "Copy the results", () => { const now = worth(rows, s.given); copy(rows.map((r) => { const v = now.get(r.name.toLowerCase()); return `${r.name}: ${v instanceof Error ? "?" : said(r.hundred ? v * 100 : v, r.unit)}`; }).join("\n")); })]);
}

// ---------------------------------------------------------------- charts. Colours: a fixed order that people with colour blindness can tell apart, see --plot in cards.css
const steps = (low, high) => { const raw = (high - low || 1) / 4, ten = 10 ** Math.floor(Math.log10(raw)), by = [1, 2, 2.5, 5, 10].map((k) => k * ten).find((k) => k >= raw * 0.999), out = []; for (let v = Math.floor(low / by + 1e-9) * by; v < high + by * 0.999; v += by) out.push(Math.round(v / ten * 100) * ten / 100); return out; };
const short = (n) => (Math.abs(n) >= 1e6 ? `${+(n / 1e6).toFixed(1)}M` : Math.abs(n) >= 1e4 ? `${+(n / 1e3).toFixed(1)}K` : n.toLocaleString("en", { maximumFractionDigits: 2 }));
export function plot(source) {
  const all = pairs(source), one = (k) => plain(all.find(([name]) => name === k)?.[1] || ""), labels = one("labels").split(/\s*[,;]\s*/).filter(Boolean);
  const names = source.split("\n").map((l) => /^\s*(?:[-•]\s+)?([^:]+?)\s*:\s*(.+)$/.exec(l)).filter(Boolean).map((m) => [plain(m[1]), m[2]]).filter(([n]) => !/^(title|type|unit|labels|note|source)$/i.test(n));
  const series = names.map(([name, text]) => ({ name, values: (/,\s/.test(text) ? text.replace(/(\d),(?=\d{3}(?!\d))/g, "$1") : text).split(/\s*[,;]\s*/).filter((v) => v !== "").map((v) => { const n = parseFloat(v.replace(/[^\d.eE-]/g, "")); return Number.isFinite(n) ? n : null; }) })).filter((s) => s.values.some((v) => v !== null));
  return { title: one("title"), type: /share|pie|donut|doughnut/i.test(one("type")) ? "share" : /line|area/i.test(one("type")) ? "line" : "bar", unit: one("unit"), labels, series };
}
function chart(source, busy) {
  const p = plot(source);
  if (!p.labels.length || !p.series.length) return null;
  if (busy) return frame("chart", "chart", p.title, h("div", { class: "faint small typing" }, "Collecting the numbers"));
  const more = p.series.length - 8, series = p.series.slice(0, 8), count = Math.min(p.labels.length, Math.max(...series.map((s) => s.values.length))), labels = p.labels.slice(0, count), full = (n) => (n === null || n === undefined ? "–" : said(n, p.unit));
  const table = h("details", { class: "small" }, h("summary", {}, "Numbers"), h("div", { class: "table" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, ""), p.series.map((s) => h("th", { class: "right" }, s.name)))), h("tbody", {}, labels.map((l, i) => h("tr", {}, h("td", {}, l), p.series.map((s) => h("td", { class: "right num" }, full(s.values[i]))))))))), tone = (i) => `var(--plot${i + 1})`;
  const legend = series.length > 1 && h("div", { class: "legend small" }, series.map((s, i) => h("span", {}, h("i", { vars: { background: tone(i) } }), s.name)));
  if (p.type === "share") {
    const values = labels.map((_, i) => Math.max(0, series[0].values[i] || 0)), total = values.reduce((a, b) => a + b, 0) || 1, top = Math.max(...values), rows = labels.map((l, i) => [l, values[i]]).sort((a, b) => b[1] - a[1]);
    return frame("chart", "chart", p.title, h("div", { class: "plot" }, h("div", { class: "shares" }, rows.map(([l, v]) => h("div", { class: "share", title: full(v) }, h("span", { class: "clip" }, l), h("span", { class: "share-bar" }, h("i", { vars: { width: `${v / top * 100}%` } })), h("span", { class: "num" }, `${(v / total * 100).toFixed(v / total < 0.1 ? 1 : 0)}%`)))), table));
  }
  const W = 660, H = 270, left = 52, right = 14, topY = 12, low = H - 28, flat = series.flatMap((s) => s.values.slice(0, count).filter((v) => v !== null)), line = p.type === "line";
  const least = Math.min(...flat), most = Math.max(...flat), near = line && least > 0 && (most - least) < most * 0.35, marks = steps(near ? least : Math.min(0, least), Math.max(near ? most : 0, most)), a = marks[0], b = marks.at(-1), y = (v) => low - (v - a) / (b - a || 1) * (low - topY), band = (W - left - right) / count, x = (i) => left + band * (i + 0.5);
  const node = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `${p.title || "Chart"}. The numbers are in the table below it.` }), every = Math.max(1, Math.ceil(Math.max(...labels.map((l) => l.length)) * 6.6 / band)), text = (words, tx, ty, anchor) => { const t = svg("text", { x: tx, y: ty, "text-anchor": anchor }); t.textContent = words; return t; };
  for (const v of marks) node.append(svg("line", { x1: left, x2: W - right, y1: y(v), y2: y(v), class: v === 0 || (v === a && a >= 0) ? "axis" : "grid" }), text(short(v), left - 8, y(v) + 4, "end"));
  labels.forEach((l, i) => { if (i % every === 0) node.append(text(l.length > 16 && every === 1 ? `${l.slice(0, 15)}…` : l, x(i), H - 8, "middle")); });
  if (line) series.forEach((s, k) => {
    let path = "", on = false; for (let i = 0; i < count; i++) { const v = s.values[i]; if (v === null || v === undefined) { on = false; continue; } path += `${on ? "L" : "M"}${x(i)} ${y(v)}`; on = true; }
    const one = svg("path", { d: path, class: "plot-line" }); one.style.stroke = tone(k); node.append(one);
    if (count <= 14) for (let i = 0; i < count; i++) if (s.values[i] !== null && s.values[i] !== undefined) { const dot = svg("circle", { cx: x(i), cy: y(s.values[i]), r: 4, class: "plot-dot" }); dot.style.fill = tone(k); node.append(dot); }
  });
  else {
    const wide = Math.min(24, Math.max(2, band * 0.72 / series.length - 2)), group = series.length * (wide + 2) - 2, zero = y(Math.max(a, Math.min(b, 0)));
    series.forEach((s, k) => { for (let i = 0; i < count; i++) { const v = s.values[i]; if (v === null || v === undefined) continue; const x0 = x(i) - group / 2 + k * (wide + 2), to = y(v), r = Math.min(4, wide / 2, Math.abs(to - zero)), d = v >= 0 ? 1 : -1; const one = svg("path", { d: `M${x0} ${zero}V${to + r * d}Q${x0} ${to} ${x0 + r} ${to}H${x0 + wide - r}Q${x0 + wide} ${to} ${x0 + wide} ${to + r * d}V${zero}Z` }); one.style.fill = tone(k); node.append(one); if (series.length === 1 && count <= 10) node.append(text(short(v), x0 + wide / 2, v >= 0 ? to - 5 : to + 14, "middle")); } });
  }
  const hint = h("div", { class: "plot-hint small", hidden: true }), guide = svg("line", { y1: topY, y2: low, class: "axis", visibility: "hidden" }), box = h("div", { class: "plot-box" }, node, hint);
  node.append(guide);
  node.addEventListener("pointermove", (event) => { const r = node.getBoundingClientRect(), i = Math.floor(((event.clientX - r.left) / r.width * W - left) / band); if (i < 0 || i >= count) return node.dispatchEvent(new Event("pointerleave")); guide.setAttribute("x1", x(i)); guide.setAttribute("x2", x(i)); guide.setAttribute("visibility", line ? "visible" : "hidden"); hint.hidden = false; hint.replaceChildren(h("b", {}, labels[i]), ...series.map((s, k) => h("div", { class: "row" }, h("i", { vars: { background: tone(k) } }), h("span", { class: "grow" }, s.name), h("b", { class: "num" }, full(s.values[i]))))); const at = x(i) / W * r.width; hint.style.left = `${at > r.width / 2 ? at - hint.offsetWidth - 12 : at + 12}px`; });
  node.addEventListener("pointerleave", () => { hint.hidden = true; guide.setAttribute("visibility", "hidden"); });
  return frame("chart", "chart", p.title, h("div", { class: "plot" }, p.unit && h("div", { class: "faint small" }, p.unit), box, legend, near && h("div", { class: "faint small" }, "The scale does not start at zero."), more > 0 && h("div", { class: "faint small" }, `${more} more in the table.`), table));
}

// ---------------------------------------------------------------- code that can run
const ran = new Map();
/** A bar below a Python block: Run, and what came out. tell(text) puts the result in the message box. */
export function runner(code, tell) {
  const key = mark(code), out = h("div", { class: "ran" }), button = h("button", { class: "small", onclick: go }, icon("play"), "Run");
  function show() {
    const r = ran.get(key); if (!r) return;
    out.replaceChildren(h("pre", { class: r.good ? "" : "bad" }, r.output || (r.good ? "It printed nothing." : "It stopped without a message.")), h("div", { class: "row small faint" }, h("span", { class: "grow" }, r.stopped ? `Stopped: ${r.stopped}` : `${r.good ? "Done" : "It ended with an error"} in ${r.seconds} s`), h("button", { class: "small quiet", onclick: () => tell(`${r.good ? "The program printed" : "The program failed"}:\n\`\`\`\n${r.output.slice(0, 6000)}\n\`\`\``, !r.good) }, r.good ? "Send the result" : "Ask it to fix this")));
  }
  async function go() { button.disabled = true; button.replaceChildren(icon("play"), "Running…"); const r = await post("run-code", { code }); if (r) { ran.set(key, r); show(); } button.disabled = false; button.replaceChildren(icon("play"), "Run"); }
  show();
  return h("div", { class: "run" }, h("div", { class: "row" }, button), out);
}

const KINDS = { recipe, quiz, cards: flash, checklist, sums, chart };
/** The card for a block, or null when it is another kind of block or cannot be read: then it is shown as it is. busy: it is still being written. */
export function card(kind, source, busy = false, more = {}) {
  const make = Object.hasOwn(KINDS, kind) && KINDS[kind];
  if (!make) return null;
  try { return make(source, busy, more) || (busy ? h("div", { class: "faint small typing" }, "Preparing it") : null); } catch (error) { console.error(error); return null; }
}
