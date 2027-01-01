// What the tools of Chat look like: recipes, study cards, charts, live sums, checklists and code that can run.
// The model writes a block of plain lines, and here they become something to use. Everything is added as text, so nothing in a reply can run by itself.
import { h, icon, svg, toast } from "./util.js";
import { on, post, state } from "./state.js";
import { copy, inline } from "./markdown.js";
import { placeMap } from "./places.js";
import { diagram, slices } from "./diagram.js";
import { forgetTimers, timer } from "./timers.js";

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
export function forget() { for (const key of [...live.keys()]) if (key.startsWith("p")) live.delete(key); for (const key of [...kept.keys()]) if (key.startsWith("p")) kept.delete(key); for (const key of [...redraw.keys()]) if (key.startsWith("p")) redraw.delete(key); forgetTimers(); }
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
const COMMON = /^(large|small|medium|fresh|ground|chopped|sliced|diced|minced|grated|dried|whole|extra|virgin|cooked|unsalted|salted|plain|optional|taste|with|into|from|boneless|skinless|light|dark|sweet)$/;
/** Which ingredients a step uses, by their names: the last word of each ("garlic" of "cloves of garlic"), or a word that no other ingredient has. */
export function usedIn(step, names) {
  const split = (text) => (text.toLowerCase().match(/\p{L}+/gu) || []).filter((w) => !COMMON.test(w)), said = (w) => new RegExp(`(?<!\\p{L})${w.replace(/(?<=o|sh|ch|x|ss)es$|(?<!s)s$/, "")}(es|s)?(?!\\p{L})`, "iu").test(step);
  const words = names.map((name) => { const bare = name.replace(/\(.*?\)/g, ""), front = split(bare.split(",")[0]); return front.length ? front : split(bare); });      // "boneless, skinless chicken thighs" has its name after the comma
  const alone = (w, i) => !words.some((other, k) => k !== i && other.includes(w));
  return names.map((_, i) => i).filter((i) => words[i].some((w, n) => alone(w, i) && w.length > (n === words[i].length - 1 ? 2 : 3) && said(w)));      // "pepper" alone does not say which pepper
}
export function swapWords(good, title, people) { return `I don't have ${good} for “${title}”. What can I use instead? Say in a line which swap is best and what it changes, then write the whole recipe again with it, for ${people}.`; }
const redraw = new Map();                                        // the card of each recipe that was drawn last, for what is done in the cooking view
/** Opens the cooking view of a recipe that is on the page, at a step. False if it is not there. */
export function cookAt(id, step) { return redraw.get(id)?.begin(step) || false; }
/** "1 | cup | water" is one bar too many: a measure belongs to the amount, and anything else to the name. */
export function good(line) {
  const [amount, name] = split(line), [first, ...rest] = name.split("|").map((x) => x.trim()).filter(Boolean);
  if (!rest.length) return [amount, first || ""];
  return /^(m?g|kg|m?l|[cd]l|oz|lbs?|cups?|tbsps?|tsps?|tablespoons?|teaspoons?|pinch(es)?|cans?|tins?|cloves?|slices?|handfuls?|pieces?|bunch(es)?|packs?|packets?)\.?$/i.test(first) ? [`${amount} ${first}`.trim(), rest.join(", ")] : [amount, [first, ...rest].join(", ")];
}
let asking = false;
/** Whether a model already worked out the amounts for the wanted number of people, although the app does that: then they fit what was said in the chat only when they are turned back. */
export function already(amounts, base, wanted, said) {
  if (base === wanted) return false;
  const known = new Set((said.match(/\d+(?:\.\d+)?/g) || []).map(Number)), hits = (by) => amounts.filter((a) => { const n = /\d+(?:\.\d+)?/.exec(scaled(a, by)); return n && known.has(Number(n[0])); }).length;
  return hits(base / wanted) > hits(1);
}
function recipe(source, busy, { say, cook, chat, before } = {}) {
  const all = pairs(source), one = (name) => plain(all.find(([k]) => k === name)?.[1] || ""), many = (...names) => all.filter(([k]) => names.includes(k)).map(([, v]) => split(plain(v)));
  const goods = all.filter(([k]) => k === "ingredient" || k === "ingredients").map(([, v]) => good(plain(v))), steps = many("step", "steps"), tips = all.filter(([k]) => k === "tip" || k === "tips").map(([, v]) => v), title = one("title") || "Recipe";
  if (!goods.length && !steps.length) return null;
  const given = Math.max(1, parseInt(one("serves") || one("servings"), 10) || 2), wanted = Math.min(99, parseInt(one("wanted"), 10) || given), base = already(goods.map(([a]) => a), given, wanted, before?.() || "") ? wanted : given, m = memory(source, () => ({ serves: wanted, have: [], done: [] })), s = m.all, body = h("div", { class: "recipe" });
  const id = `${state.private ? "p" : "c"}${mark(source)}`, amount = (i) => scaled(goods[i][0], s.serves / base);
  const line = (i) => h("span", {}, goods[i][0] && h("b", { class: "num" }, `${amount(i)} `), goods[i][1]);
  const clock = (i, words) => { const long = parseFloat(steps[i][0]); return long > 0 && long < 1000 && timer(`${id}${i}`, long, steps[i][1].slice(0, 60), title, words?.(long), { id, step: i, chat: chat?.() }); };
  /** Asks the model what to use in place of an ingredient. */
  const swap = (i) => !busy && say && h("button", { class: "small quiet swap", title: `I don't have ${goods[i][1]}: ask what to use instead`, onclick: async () => {
    if (asking) return;
    asking = true;
    try { if (await say(swapWords([amount(i), goods[i][1]].filter(Boolean).join(" "), title, s.serves))) cook?.(null); } finally { asking = false; }
  } }, "Substitute");
  const begin = (step) => cook({ title, goods, steps, tips, s, good: line, swap, flip: (list, i) => redraw.get(id)?.flip(list, i), used: (i) => usedIn(steps[i][1], goods.map(([, n]) => n)), plain: (i) => steps[i][1], timer: (i) => clock(i, (long) => `Start ${long} min timer`) }, step);
  const flip = (list, i) => { s[list] = s[list].includes(i) ? s[list].filter((x) => x !== i) : [...s[list], i]; m.save(); draw(); };
  const people = (by) => { s.serves = Math.min(99, Math.max(1, s.serves + by)); m.save(); draw(); };
  function draw() {
    body.replaceChildren(h("div", { class: "row small muted" }, h("span", { class: "row stepper" }, h("button", { class: "icon small", "aria-label": "Fewer people", disabled: s.serves < 2, onclick: () => people(-1) }, "−"), h("b", { class: "num" }, `Serves ${s.serves}`), h("button", { class: "icon small", "aria-label": "More people", onclick: () => people(1) }, "+")), one("time") && h("span", {}, one("time")), s.serves !== base && h("button", { class: "quiet small", onclick: () => { s.serves = base; m.save(); draw(); } }, "Back to the original"), !busy && cook && steps.length > 0 && h("button", { class: "small main cook-start", onclick: () => begin() }, icon("pot"), s.done.length > 0 && s.done.length < steps.length ? "Carry on cooking" : "Start cooking")),
      h("div", { class: "recipe-parts" }, goods.length > 0 && h("ul", { class: "goods" }, goods.map((_, i) => h("li", {}, h("label", { class: s.have.includes(i) ? "done" : "" }, h("input", { type: "checkbox", checked: s.have.includes(i), onchange: () => flip("have", i) }), line(i)), swap(i)))),
        steps.length > 0 && h("ol", { class: "steps" }, steps.map(([, text], i) => h("li", { class: s.done.includes(i) ? "done" : "" }, h("button", { class: "step-mark num", "aria-pressed": String(s.done.includes(i)), "aria-label": `Step ${i + 1} is done`, onclick: () => flip("done", i) }, s.done.includes(i) ? icon("check") : i + 1), h("div", {}, inline(text)), clock(i))))),
      ...tips.map((t) => h("p", { class: "small muted" }, inline(`Tip: ${t}`))), busy ? h("div", { class: "faint small typing" }, "Writing it down") : "");
  }
  if (!busy) redraw.set(id, { flip, begin: (step) => { if (!body.isConnected || !steps[step]) return false; begin(step); return true; } });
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
function flash(source, busy, { say } = {}) {
  const title = plain(pairs(source).find(([k]) => k === "title")?.[1] || "") || "Flash cards", cards = source.split("\n").filter((l) => l.includes("|") && !/^\s*title\s*:/i.test(l) && !/^[\s|:-]+$/.test(l)).map((l) => split(l.replace(/^\s*[-•|]\s*/, "").replace(/\|\s*$/, ""))).filter(([a, b]) => a && b);
  if (!cards.length) return null;
  const m = memory(source, () => ({ turned: false, line: null, known: 0, swapped: false })), s = m.all;
  const line = () => (s.line && s.line.every((i) => i < cards.length) && !busy ? s.line : cards.map((_, i) => i));
  const face = h("span"), side = h("span", { class: "faint small" }), card = h("button", { class: "flash-card", title: "Turn it over", onclick: () => turn() }, face, side), count = h("span", { class: "grow muted num" });
  const later = h("button", { class: "small", title: "It comes again (left arrow)", onclick: () => answer(false) }, "Again later"), knew = h("button", { class: "small main", title: "Right arrow", onclick: () => answer(true) }, "I knew it");
  const over = h("div", { class: "flash-over" }, h("p", {}, `You know all ${cards.length}.`), h("div", { class: "row" }, h("button", { class: "small", onclick: () => go({ line: null, known: 0, turned: false }) }, icon("again"), "Start again"),
    say && h("button", { class: "small main", onclick: () => say(`Make a quiz from the flash cards “${title}”, with a question about each of these:\n${cards.map(([a, b]) => `${a} = ${b}`).join("\n")}`) }, icon("brain"), "Quiz me on these")));
  const bar = h("div", { class: "bar slim" }, h("i")), row = h("div", { class: "row small" }, count, later, knew), body = h("div", { class: "flash" }, card, over, bar, row);
  const go = (change) => { Object.assign(s, change); m.save(); draw(); };
  const move = (from) => { if (!matchMedia("(prefers-reduced-motion: reduce)").matches) card.animate?.([{ transform: from, opacity: 0.3 }, { transform: "none", opacity: 1 }], { duration: 230, easing: "cubic-bezier(.2, .8, .2, 1)" }); };
  function turn() { go({ turned: !s.turned }); move("perspective(700px) rotateX(-75deg)"); }
  function answer(yes) { const now = line(), rest = now.slice(1); go({ line: yes ? rest : [...rest, now[0]], known: s.known + (yes ? 1 : 0), turned: false }); move(`translateX(${yes ? -30 : 30}px)`); if (!card.hidden) card.focus({ preventScroll: true }); }      // what you did not know comes again
  body.addEventListener("keydown", (event) => { const yes = { ArrowRight: true, ArrowLeft: false }[event.key]; if (yes === undefined || busy || card.hidden) return; event.preventDefault(); if (s.turned) answer(yes); else turn(); });
  function shuffle() { const all = [...line()]; for (let i = all.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [all[i], all[j]] = [all[j], all[i]]; } go({ line: all, turned: false }); move("scale(.94)"); }
  function draw() {
    const now = line(), it = cards[now[0]], back = s.turned !== Boolean(s.swapped);
    card.hidden = row.hidden = !it; over.hidden = Boolean(it);
    if (it) { face.replaceChildren(...[inline(it[back ? 1 : 0])].flat()); side.textContent = s.turned ? "Did you know it?" : "Press to turn"; card.classList.toggle("turned", s.turned); }
    later.hidden = knew.hidden = !s.turned || busy;
    count.textContent = busy ? `${cards.length} so far` : `${now.length} left`; bar.style.setProperty("--part", (cards.length - now.length) / cards.length);
  }
  draw();
  return frame("flash", "brain", title, body, busy ? [] : [small("dice", "Shuffle", shuffle), small("again", "Show the other side first", () => { go({ swapped: !s.swapped, turned: false }); move("scale(.94)"); })]);
}

// ---------------------------------------------------------------- checklists
function checklist(source, busy) {
  const title = plain(pairs(source).find(([k]) => k === "title")?.[1] || "") || "Checklist", rows = [];
  for (const line of source.split("\n")) {
    const group = /^\s*#+\s*(.+)$/.exec(line), item = /^\s*(?:[-*•]\s*)?\[([ xX]?)\]\s*(.+)$/.exec(line);
    if (group) rows.push({ group: plain(group[1]) });
    else if (item) { const at = item[2].indexOf("|"); rows.push({ text: at < 0 ? item[2] : item[2].slice(0, at).trim(), more: at < 0 ? "" : item[2].slice(at + 1).trim(), start: /x/i.test(item[1]) }); }
  }
  if (!rows.some((r) => r.text)) return null;
  // mine: what you added yourself. Its numbers go on after those of the list
  const m = memory(source, () => ({ done: rows.flatMap((r, i) => (r.start ? [i] : [])), mine: [], less: false })), s = m.all, body = h("div", { class: "todo" }), bar = h("div", { class: "bar slim" }, h("i")), count = h("span", { class: "faint small num grow" });
  const less = h("button", { class: "small quiet", onclick: () => { s.less = !s.less; m.save(); refresh(); } }), none = h("button", { class: "small quiet", onclick: () => { s.done = []; m.save(); draw(); } }, "Untick all");
  const box = h("input", { type: "text", placeholder: "Add something", "aria-label": "Add something to this list", maxlength: 200, onkeydown: (event) => { if (event.key !== "Enter" || event.isComposing || !box.value.trim()) return; s.mine = [...s.mine, box.value.trim()]; box.value = ""; m.save(); draw(); box.focus(); } });
  const every = () => [...rows, ...s.mine.map((text) => ({ text, more: "", own: true }))];
  const lines = new Map();
  function flip(i) { s.done = s.done.includes(i) ? s.done.filter((x) => x !== i) : [...s.done, i]; m.save(); refresh(); }
  function drop(i) { const at = i - rows.length; s.mine = s.mine.filter((_, k) => k !== at); s.done = s.done.filter((x) => x !== i).map((x) => (x > i ? x - 1 : x)); m.save(); draw(); }
  /** What a tick changes, without building the list again. */
  function refresh() {
    const all = lines.size, done = [...lines.keys()].filter((i) => s.done.includes(i)).length;
    for (const [i, node] of lines) { const on = s.done.includes(i); node.classList.toggle("done", on); node.querySelector("input").checked = on; node.hidden = s.less && on; }
    bar.style.setProperty("--part", done / all); count.textContent = busy ? "Writing more" : done === all ? "All done" : `${done} of ${all} done`;
    less.hidden = none.hidden = busy || !done; less.textContent = s.less ? "Show what is done" : "Hide what is done";
  }
  function draw() {
    lines.clear();
    const nodes = every().map((r, i) => {
      if (r.group) return h("h4", {}, r.group);
      const node = h("label", {}, h("input", { type: "checkbox", onchange: () => flip(i) }), h("span", { class: "grow" }, inline(r.text), r.more && h("span", { class: "faint small" }, " ", inline(r.more))), r.own && h("button", { class: "icon quiet", title: "Remove", "aria-label": `Remove ${r.text}`, onclick: (event) => { event.preventDefault(); drop(i); } }, icon("cross")));
      lines.set(i, node);
      return node;
    });
    body.replaceChildren(...nodes, ...(busy ? [] : [h("div", { class: "todo-add" }, icon("plus"), box)]), bar, h("div", { class: "row" }, count, less, none));
    refresh();
  }
  draw();
  return frame("list", "choose", title, body, [small("copy", "Copy", () => copy(every().map((r, i) => (r.group ? `\n## ${r.group}` : `- [${s.done.includes(i) ? "x" : " "}] ${r.text}${r.more ? ` (${r.more})` : ""}`)).join("\n").trim()))]);
}

// ---------------------------------------------------------------- live sums. A small calculator of its own: nothing that a model writes is run as code
const DOES = { min: Math.min, max: Math.max, round: (n, d = 0) => Math.round(n * 10 ** d) / 10 ** d, sqrt: Math.sqrt, abs: Math.abs, floor: Math.floor, ceil: Math.ceil, sum: (...all) => all.reduce((a, b) => a + b, 0), pow: (a, b) => a ** b, ln: Math.log, log: Math.log, log10: Math.log10, average: (...all) => all.reduce((a, b) => a + b, 0) / all.length };
/** Interest: small models get these formulas wrong, so they only have to name them. The rate is always per year. [which of the numbers is the rate, the formula with the rate as a part of 1] */
const MONEY = {
  grow: [1, (start, r, years) => start * (1 + r) ** years],
  save: [1, (monthly, r, years) => { const m = r / 12, n = Math.round(years * 12); return m ? monthly * ((1 + m) ** n - 1) / m : monthly * n; }],      // paid in at the end of each month
  pay: [1, (loan, r, years) => { const m = r / 12, n = Math.round(years * 12); return m ? loan * m / (1 - (1 + m) ** -n) : loan / n; }],
  until: [2, (start, goal, r) => Math.log(goal / start) / Math.log(1 + r)],
};
/** Works out a formula. value(name) answers what another line is worth, part(name) whether that is a part of 1 already, such as 0.05 for 5%. Throws when it is not understood. */
export function work(text, names, value, part = () => false) {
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
    if (call && Object.hasOwn(MONEY, call[1])) {
      const [at, does] = MONEY[call[1]], all = []; i += call[0].length;
      do { gap(); const from = i, a = sum(), words = source.slice(from, i).trim(); all.push(all.length === at && !(/%$|\/\s*100\)*$/.test(words) || part(words.toLowerCase())) ? a / 100 : a); } while (eat(","));
      if (!eat(")") || all.length !== 3) wrong(); return does(...all);
    }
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
/** Some models write the result, or "(4%)", where the unit belongs. */
const unitOf = (text) => { const unit = plain(text); return /^[$€£¥]?[\d.,\s]+[%$€£¥]?$|^\(.*\)$/.test(unit) ? "" : unit; };
export function lines(source) {
  const now = new Map(), many = new Map();                       // {a name: what it is called from here on}, {a name: how often it was given}
  const all = source.replace(/(?<=\w)_+(?=\w)/g, " ").split("\n").map((l) => /^\s*(?:[-*•]\s+)?([^=|#]+?)\s*=\s*(.+)$/.exec(l) || /^()\s*([a-z]+\d*\(.+\)\s*(?:\|.*)?)$/.exec(l)).filter(Boolean).map((m) => {
    const at = m[2].indexOf("|"), named = plain(m[1]) || "Result", low = named.toLowerCase(), nth = (many.get(low) || 0) + 1; let rule = plain(at < 0 ? m[2] : m[2].slice(0, at));
    for (const [old, fresh] of now) if (rule.toLowerCase().includes(old)) rule = rule.replace(new RegExp(`(?<!\\w)${old.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\w)`, "gi"), () => fresh);
    const fixed = /^[$€£]?\s*(-?[\d,]*\.?\d+)\s*(%?)$/.exec(rule), name = nth > 1 ? `${named} (${nth})` : named; many.set(low, nth); if (nth > 1) now.set(low, name);
    return { name, rule, unit: at < 0 ? fixed?.[2] || (/^[$€£]/.exec(rule)?.[0] ?? "") : unitOf(m[2].slice(at + 1)), number: fixed ? Number(fixed[1].replace(/,/g, "")) : null, hundred: fixed?.[2] === "%" };
  });
  // "rent after 2 years = grow(rent, rate, years)" and the same for 3 and 4: small models write that, and every line would show the same year
  const year = (r) => /^(grow|save)\((.+),\s*[a-z][\w ]*\)$/i.exec(r.rule) && /(?:^|\D)(\d+)\D*$/.exec(r.name), shape = (r) => `${r.rule}|${r.name.replace(/\d+(\D*)$/, "#").replace(/s$/, "")}`;
  for (const r of all) if (year(r) && all.some((o) => o !== r && year(o) && shape(o) === shape(r) && year(o)[1] !== year(r)[1])) r.years = year(r)[1];
  for (const r of all) if (r.years) { r.rule = r.rule.replace(/,[^,]*\)$/, `, ${r.years})`); delete r.years; }
  return all;
}
/** What every line is worth: {name: number, or an Error}. given: numbers that the user changed. */
export function worth(rows, given = {}) {
  const by = new Map(rows.map((r) => [r.name.toLowerCase(), r])), out = new Map(), going = new Set();
  const value = (name) => {
    if (out.has(name)) { const v = out.get(name); if (v instanceof Error) throw v; return v; }
    const r = by.get(name);
    if (going.has(name)) throw new Error("This goes round in a circle");
    going.add(name);
    try { const v = r.number !== null ? (given[name] ?? r.number) / (r.hundred ? 100 : 1) : work(r.rule, by.keys(), value, (n) => { const o = by.get(n); return Boolean(o && (o.hundred || (o.unit !== "%" && o.number !== null && Math.abs(o.number) < 0.3))); }); out.set(name, v); return v; } catch (error) { out.set(name, error); throw error; } finally { going.delete(name); }
  };
  for (const name of by.keys()) try { value(name); } catch { /* it is told beside the line */ }
  return out;
}
function sums(source, busy, { say } = {}) {
  const rows = lines(source), title = plain(pairs(source).find(([k]) => k === "title")?.[1] || "") || "Sums";
  if (!rows.length) return null;
  const m = memory(source, () => ({ given: {} })), s = m.all, outs = new Map(), back = h("button", { class: "quiet small", onclick: () => { s.given = {}; m.save(); for (const [name, box] of boxes) box.value = rows.find((r) => r.name.toLowerCase() === name).number; show(); } }, "Back to the original"), boxes = new Map();
  const show = () => { const now = worth(rows, s.given); for (const [name, [node, r]] of outs) { const v = now.get(name); node.textContent = v instanceof Error ? (busy ? "…" : v.message) : said(v, r.unit); node.classList.toggle("faint", v instanceof Error); } const other = Object.keys(s.given).length; back.hidden = ask.hidden = !other; for (const [name, box] of boxes) { const r = rows.find((x) => x.name.toLowerCase() === name), is = s.given[name] !== undefined; box.classList.toggle("changed", is); was.get(name).textContent = is ? `was ${said(r.number, r.hundred ? "" : r.unit)}` : ""; } };
  const was = new Map(), results = () => { const now = worth(rows, s.given); return rows.map((r) => { const v = now.get(r.name.toLowerCase()); return `${r.name}: ${v instanceof Error ? "?" : said(r.hundred ? v * 100 : v, r.unit)}`; }).join("\n"); };
  const ask = h("button", { class: "small", onclick: () => say(`I changed the numbers in “${title}”:\n${Object.keys(s.given).map((name) => { const r = rows.find((x) => x.name.toLowerCase() === name); return `- ${r.name}: from ${r.number} to ${s.given[name]}${r.hundred ? "%" : r.unit ? ` ${r.unit}` : ""}`; }).join("\n")}\n\nThe app now works out:\n${results()}\n\nWhat does that change, in short?`) }, "Ask about my numbers");
  const body = h("div", { class: "sums" }, rows.map((r) => {
    const name = r.name.toLowerCase();
    if (r.number === null) { const node = h("b", { class: "num" }); outs.set(name, [node, r]); return h("div", { class: "sum out", title: `= ${r.rule}` }, h("span", {}, r.name), node); }
    const box = h("input", { type: "number", step: "any", value: s.given[name] ?? r.number, "aria-label": r.name, oninput: () => { if (box.value === "" || !Number.isFinite(box.valueAsNumber)) return; if (box.valueAsNumber === r.number) delete s.given[name]; else s.given[name] = box.valueAsNumber; m.save(); show(); } });
    boxes.set(name, box);
    was.set(name, h("span", { class: "faint small num" }));
    return h("label", { class: "sum" }, h("span", {}, r.name), h("span", { class: "row" }, was.get(name), money.test(r.unit) && h("span", { class: "muted" }, r.unit[0]), box, h("span", { class: "muted small unit" }, r.hundred ? "%" : money.test(r.unit) ? r.unit.slice(1) : r.unit)));
  }));
  show();
  return frame("sums", "sums", title, h("div", { class: "sums-box" }, body, h("div", { class: "row" }, say && !busy && ask, back)), [small("copy", "Copy the results", () => copy(results()))]);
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
  const p = plot(source), m = memory(source, () => ({ type: "" }));
  if (m.all.type && p.type !== "share") p.type = m.all.type;
  if (!p.labels.length || !p.series.length) return null;
  if (busy) return frame("chart", "chart", p.title, h("div", { class: "faint small typing" }, "Collecting the numbers"));
  const more = p.series.length - 8, series = p.series.slice(0, 8), count = Math.min(p.labels.length, Math.max(...series.map((s) => s.values.length))), labels = p.labels.slice(0, count), full = (n) => (n === null || n === undefined ? "–" : said(n, p.unit));
  const table = h("details", { class: "small" }, h("summary", {}, "Numbers"), h("div", { class: "table" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, ""), p.series.map((s) => h("th", { class: "right" }, s.name)))), h("tbody", {}, labels.map((l, i) => h("tr", {}, h("td", {}, l), p.series.map((s) => h("td", { class: "right num" }, full(s.values[i]))))))))), tone = (i) => `var(--plot${i + 1})`;
  const legend = series.length > 1 && h("div", { class: "legend small" }, series.map((s, i) => h("span", {}, h("i", { vars: { background: tone(i) } }), s.name)));
  const cells = [["", ...p.series.map((s) => s.name)], ...labels.map((l, i) => [l, ...p.series.map((s) => s.values[i] ?? "")])], tools = [small("copy", "Copy the numbers, for a spreadsheet", () => copy(cells.map((r) => r.join("\t")).join("\n")))];
  if (p.type !== "share" && count > 1) tools.unshift(small(p.type === "line" ? "chart" : "line", p.type === "line" ? "Show it as bars" : "Show it as a line", (event) => { m.all.type = p.type === "line" ? "bar" : "line"; m.save(); event.currentTarget.closest(".tool-card").replaceWith(chart(source, busy)); }));
  if (p.type === "share") {
    const values = labels.map((_, i) => Math.max(0, series[0].values[i] || 0)), total = values.reduce((a, b) => a + b, 0) || 1, top = Math.max(...values), rows = labels.map((l, i) => [l, values[i]]).sort((a, b) => b[1] - a[1]);
    return frame("chart", "chart", p.title, h("div", { class: "plot" }, h("div", { class: "shares" }, rows.map(([l, v]) => h("div", { class: "share", title: full(v) }, h("span", { class: "clip" }, l), h("span", { class: "share-bar" }, h("i", { vars: { width: `${v / top * 100}%` } })), h("span", { class: "num" }, `${(v / total * 100).toFixed(v / total < 0.1 ? 1 : 0)}%`)))), table), tools);
  }
  const slim = innerWidth < 560, W = slim ? 360 : 660, H = slim ? 230 : 270, left = 52, right = 14, topY = 12, low = H - 28, flat = series.flatMap((s) => s.values.slice(0, count).filter((v) => v !== null)), line = p.type === "line";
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
  return frame("chart", "chart", p.title, h("div", { class: "plot" }, p.unit && h("div", { class: "faint small" }, p.unit), box, legend, near && h("div", { class: "faint small" }, "The scale does not start at zero."), more > 0 && h("div", { class: "faint small" }, `${more} more in the table.`), table), tools);
}

// ---------------------------------------------------------------- maps
function map(source, busy) {
  const all = pairs(source), title = plain(all.find(([k]) => k === "title")?.[1] || "") || "Map";
  // "Name, town, country | a few words": the name before the first comma is what the pin is called
  const places = all.filter(([k]) => /^(place|location|pin|stop)s?$/.test(k)).slice(0, 25).map(([, v]) => { const [where, ...note] = plain(v).split("|").map((x) => x.trim()); return { where, name: /^-?\d/.test(where) ? note[0] || where : where.split(",")[0], note: note.join(" · ") }; }).filter((p) => p.where);
  if (!places.length) return null;
  for (let i = places.length - 1; i > 0; i--) if (places.findIndex((p) => p.name.toLowerCase() === places[i].name.toLowerCase()) < i) places.splice(i, 1);      // small models name a place twice
  if (busy) return frame("map", "place", title, h("ol", { class: "map-list small" }, places.map((p) => h("li", {}, h("b", {}, p.name), " ", p.note))));
  return frame("map", "place", title, placeMap(`${state.private ? "p" : "c"}${place.at}:${place.n++}:${mark(source)}`, places));
}

// ---------------------------------------------------------------- code that can run
const ran = new Map(), typing = new Map(), missed = [];
on("code", (message) => { const show = typing.get(message.id); if (show) return show(message); missed.push(message); if (missed.length > 20) missed.shift(); });      // the first words may be quicker than the answer that it runs
/** A bar below a Python block: Run, and what came out. tell(text) puts the result in the message box. */
export function runner(code, tell) {
  const key = mark(code), out = h("div", { class: "ran" }), button = h("button", { class: "small", onclick: go }, icon("play"), "Run");
  function show() {
    const r = ran.get(key); if (!r) return;
    out.replaceChildren(h("pre", { class: r.good ? "" : "bad" }, r.output || (r.good ? "It printed nothing." : "It stopped without a message.")), h("div", { class: "row small faint" }, h("span", { class: "grow" }, r.stopped ? `Stopped: ${r.stopped}` : `${r.good ? "Done" : "It ended with an error"} in ${r.seconds} s`), h("button", { class: "small quiet", onclick: () => tell(`${r.good ? "The program printed" : "The program failed"}:\n\`\`\`\n${r.output.slice(0, 6000)}\n\`\`\``, !r.good) }, r.good ? "Send the result" : "Ask it to fix this")));
  }
  const ready = () => { button.disabled = false; button.replaceChildren(icon("play"), "Run"); };
  /** It asks for something: what it prints comes while it runs, and below that is a line to type in. */
  function talkTo(id) {
    const said = h("pre", {}, ""), line = h("input", { type: "text", class: "grow", "aria-label": "Type here for the program", placeholder: "Type here, then Enter", autocomplete: "off", spellcheck: "false" });
    const form = h("form", { class: "row", onsubmit: (event) => { event.preventDefault(); const text = line.value; line.value = ""; post("code-type", { id, text }); } }, line, h("button", { class: "small", type: "submit" }, "Enter"), h("button", { class: "small quiet", type: "button", onclick: () => post("code-type", { id }) }, icon("stop"), "Stop"));
    out.replaceChildren(said, form); line.focus({ preventScroll: true });
    typing.set(id, (message) => {
      if (message.done) { typing.delete(id); ran.set(key, message); ready(); return show(); }
      said.textContent = message.output; said.scrollTop = said.scrollHeight;
    });
    for (const early of missed.splice(0)) if (early.id === id) typing.get(id)?.(early);
  }
  async function go() { button.disabled = true; button.replaceChildren(icon("play"), "Running…"); const r = await post("run-code", { code }); if (r?.live) return talkTo(r.live); if (r) { ran.set(key, r); show(); } ready(); }
  show();
  return h("div", { class: "run" }, h("div", { class: "row" }, button), out);
}

/** A diagram in the Mermaid language, which most models know without being told. */
function mermaid(source, busy, more) {
  if (busy) return frame("diagram", "tools", "Diagram", h("div", { class: "faint small typing" }, "Drawing it"));
  const pie = slices(source); if (pie) return chart(pie, busy, more);
  const made = diagram(source); if (!made) return null;
  const code = h("pre", { class: "dia-code", hidden: true }, h("code", {}, source.trim()));
  return frame("diagram", "tools", made.title, h("div", {}, h("div", { class: "dia", tabindex: "0", role: "group", "aria-label": made.title }, made.drawn), code), [small("code", "Show the code", () => { code.hidden = !code.hidden; }), small("copy", "Copy the code", () => copy(source.trim()))]);
}

const KINDS = { recipe, quiz, cards: flash, checklist, sums, chart, map, mermaid };
/** The card for a block, or null when it is another kind of block or cannot be read: then it is shown as it is. busy: it is still being written. */
export function card(kind, source, busy = false, more = {}) {
  const make = Object.hasOwn(KINDS, kind) && KINDS[kind];
  if (!make) return null;
  try { return make(source, busy, more) || (busy ? h("div", { class: "faint small typing" }, "Preparing it") : null); } catch (error) { console.error(error); return null; }
}
