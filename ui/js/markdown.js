// Turns a model's Markdown into page elements. Text is only ever added as text, so nothing in a reply can run.
import { h, toast } from "./util.js";

const SIGNS = { times: "×", cdot: "·", div: "÷", pm: "±", mp: "∓", le: "≤", leq: "≤", ge: "≥", geq: "≥", ne: "≠", neq: "≠", approx: "≈", equiv: "≡", sim: "∼", propto: "∝", infty: "∞", to: "→", rightarrow: "→", longrightarrow: "⟶", leftarrow: "←", leftrightarrow: "↔", Rightarrow: "⇒", implies: "⇒", Leftrightarrow: "⇔", iff: "⇔", uparrow: "↑", downarrow: "↓", mapsto: "↦", sum: "∑", prod: "∏", int: "∫", partial: "∂", nabla: "∇", in: "∈", notin: "∉", subset: "⊂", subseteq: "⊆", cup: "∪", cap: "∩", emptyset: "∅", forall: "∀", exists: "∃", neg: "¬", land: "∧", lor: "∨", ldots: "…", dots: "…", cdots: "⋯", degree: "°", circ: "∘", quad: "  ", qquad: "    ", alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ε", varepsilon: "ε", zeta: "ζ", eta: "η", theta: "θ", iota: "ι", kappa: "κ", lambda: "λ", mu: "μ", nu: "ν", xi: "ξ", pi: "π", rho: "ρ", sigma: "σ", tau: "τ", phi: "φ", varphi: "φ", chi: "χ", psi: "ψ", omega: "ω", Gamma: "Γ", Delta: "Δ", Theta: "Θ", Lambda: "Λ", Xi: "Ξ", Pi: "Π", Sigma: "Σ", Phi: "Φ", Psi: "Ψ", Omega: "Ω" };
/** Simple formulas: signs, powers, indexes, fractions and roots. What it does not know stays as it was written. */
function formula(source) {
  let i = 0;
  const part = () => {                                           // one letter, one command or one group in braces
    if (source[i] === "{") { i++; const inside = run("}"); i++; return inside; }
    if (source[i] !== "\\") return [source[i++] ?? ""];
    const name = /^\\([a-zA-Z]+|[\s\S]?)/.exec(source.slice(i))[1]; i += name.length + 1;
    if (/^[dt]?frac$/.test(name)) { const top = part(), low = part(); return [h("span", { class: "frac" }, h("span", {}, top), h("span", {}, low))]; }
    if (name === "sqrt") return ["√", h("span", { class: "root" }, part())];
    if (/^(text|mathrm|mathbf|textbf|mathit|operatorname|boxed)$/.test(name)) return [h(/bf|boxed/.test(name) ? "strong" : "span", { class: "upright" }, part())];
    if (/^(left|right|displaystyle|big|Big|bigg|Bigg|limits)$/.test(name)) return [];
    if (/^[,;:! ]$/.test(name)) return [name === "!" ? "" : " "];
    return [SIGNS[name] ?? (/^[a-zA-Z]{2,}$/.test(name) ? (/^(sin|cos|tan|log|ln|exp|min|max|lim|det|gcd|mod)$/.test(name) ? h("span", { class: "upright" }, name) : `\\${name}`) : name)];
  };
  const run = (end) => { const out = []; while (i < source.length && source[i] !== end) { if (source[i] === "^" || source[i] === "_") { const tag = source[i++] === "^" ? "sup" : "sub"; out.push(h(tag, {}, part())); } else out.push(...part()); } return out; };
  return run(null);
}

const INLINE = /(`+)([\s\S]+?)\1|\$\$([^$]+)\$\$|\\\(([\s\S]+?)\\\)|\$(?![\s\d][^$]*\s\$)([^\s$](?:[^$\n]*[^\s$])?)\$(?!\d)|\*\*\*([^*]+)\*\*\*|\*\*([\s\S]+?)\*\*|__([^_]+?)__|(?<![\w*])\*([^*\s](?:[^*]*[^*\s])?)\*(?![\w*])|~~([^~]+)~~|\[([^\]]+)\]\((https?:\/\/(?:[^\s()]|\([^\s()]*\))+)(?:\s+"[^"]*")?\)|<(https?:\/\/[^\s<>]+)>|(https?:\/\/(?:[^\s<>()"'`*\]]|\([^\s()]*\))*(?:[^\s<>()"'`*\].,;:!?]|\([^\s()]*\)))/;      // the last one is an address by itself: the full stop after it belongs to the sentence
export function inline(text) {
  const out = [];
  while (text) {
    const m = INLINE.exec(text);
    if (!m) { out.push(text); break; }
    if (m.index) out.push(text.slice(0, m.index));
    if (m[2] !== undefined) out.push(h("code", {}, m[2].trim() || m[2]));
    else if (m[3] ?? m[4]) out.push(h("span", { class: "math" }, formula(m[3] ?? m[4])));
    else if (m[5]) out.push(/[\\^_={}]|^[a-zA-Z]$/.test(m[5]) ? h("span", { class: "math" }, formula(m[5])) : m[0]);      // "$5 or $6" is money
    else if (m[6]) out.push(h("strong", {}, h("em", {}, inline(m[6]))));
    else if (m[7] ?? m[8]) out.push(h("strong", {}, inline(m[7] ?? m[8])));
    else if (m[9]) out.push(h("em", {}, inline(m[9])));
    else if (m[10]) out.push(h("s", {}, inline(m[10])));
    else { const to = m[12] ?? m[13] ?? m[14]; out.push(h("a", { href: to, title: to, target: "_blank", rel: "noreferrer noopener" }, m[11] ?? to)); }
    text = text.slice(m.index + m[0].length);
  }
  return out;
}

export async function copy(text) {
  try { await navigator.clipboard.writeText(text); toast("Copied."); return true; } catch { toast("Copying did not work. Select the text instead."); return false; }
}

const TOKENS = /(\/\*[\s\S]*?\*\/|\/\/[^\n]*|(?<![\w"'&])#(?![0-9a-fA-F]{3,8}\b)[^\n]*|<!--[\s\S]*?-->)|("""[\s\S]*?"""|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|\b(\d[\w.]*)\b|\b(and|as|assert|async|await|break|case|catch|class|const|continue|def|del|do|elif|else|except|export|extends|false|False|finally|fn|for|from|function|if|import|in|int|is|lambda|let|new|None|not|null|or|pass|print|public|private|raise|return|select|self|static|struct|switch|this|throw|true|True|try|type|undefined|var|void|while|with|yield)\b/g;
/** Colours comments, strings, numbers and common words. Close enough for every usual language. */
function colour(code, language) {
  if (/^(text|txt|plain|markdown|md)?$/i.test(language || "") || code.length > 60000) return code;
  const out = [];
  let at = 0;
  for (const m of code.matchAll(TOKENS)) {
    if (m[1]?.startsWith("//") && code[m.index - 1] === ":") continue;      // an address
    out.push(code.slice(at, m.index), h("span", { class: m[1] ? "c-note" : m[2] ? "c-text" : m[3] ? "c-number" : "c-word" }, m[0]));
    at = m.index + m[0].length;
  }
  return [...out, code.slice(at)];
}

const FENCE = /^\s*(```+|~~~+)\s*([\w+#.-]*)/, LIST = /^(\s*)([-*+]|\d+[.)])\s+(.*)/;
const cells = (row) => row.trim().replace(/^\||(?<!\\)\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));

function list(lines, start) {
  const base = LIST.exec(lines[start])[1].length, ordered = /\d/.test(LIST.exec(lines[start])[2]);
  const items = [];
  let i = start;
  while (i < lines.length) {
    const m = LIST.exec(lines[i]);
    if (m && m[1].length > base + 1 && items.length) { const [node, next] = list(lines, i); items.at(-1).append(node); i = next; continue; }
    if (m && m[1].length < base) break;
    if (m) {
      if (/\d/.test(m[2]) !== ordered) break;
      const box = /^\[([ xX])\]\s+(.*)/.exec(m[3]); items.push(box ? h("li", { class: "task" }, h("span", { class: "tick" }, box[1] === " " ? "☐" : "☑"), " ", inline(box[2])) : h("li", {}, inline(m[3])));
    } else if (lines[i].trim() && /^\s/.test(lines[i]) && items.length) items.at(-1).append(" ", ...inline(lines[i].trim()));
    else if (!lines[i].trim() && LIST.test(lines[i + 1] || "")) { /* a gap between two items */ }
    else break;
    i++;
  }
  return [h(ordered ? "ol" : "ul", ordered ? { start: parseInt(LIST.exec(lines[start])[2], 10) } : {}, items), i];
}

/** Some models write a block for every question. Those that follow each other, with at most a heading or a short line between them, are one quiz. */
export function oneQuiz(text) {
  if ((text.match(/^```quiz\b/gm) || []).length < 2) return text;
  return text.replace(/\n```[ \t]*\n(?:[ \t]*\n)*(?:(?!```)[^\n]{1,80}\n(?:[ \t]*\n)*)?```quiz[^\n]*\n(?:[ \t]*title:[^\n]*\n)?/g, "\n")
    .replace(/(```quiz[^\n]*\n[ \t]*title:)[ \t]*(?:question|q)[ \t]*\d+[^\n]*/gi, "$1 Quiz");
}

const GLUED = /^(.*[^\s`~>])[ \t]*(```+)(html|svg|xml|css|js|javascript|python|py|json|bash|sh|sql|text|recipe|quiz|cards|chart|sums|checklist|map|pages?)[ \t]*$/i;
/** Models often begin a block right behind a sentence, end it right behind the code, or call a page "pages". Without this the whole page is shown as text. */
export function tidy(text) {
  const out = []; let open = "";
  for (let line of text.replace(/\r/g, "").split("\n")) {
    if (open) {
      const begins = line.trim().startsWith(open), rest = begins ? line.trim().slice(open.length).replace(/^[`~]+/, "").trim() : "";
      const end = !begins && line.trimEnd().endsWith(open) && line.split(open).length === 2;
      if (begins) { out.push(...(/\s/.test(rest) ? [open, "", rest] : [line])); open = ""; }
      else if (end) { out.push(line.trimEnd().slice(0, -open.length), open); open = ""; }
      else out.push(line);
      continue;
    }
    const glued = GLUED.exec(line);
    if (glued) { out.push(glued[1], ""); line = glued[2] + glued[3]; }
    line = line.replace(/^([ \t]*```+)pages?[ \t]*$/i, "$1html");
    open = FENCE.exec(line)?.[1] || "";
    if (open && line.trim().slice(open.length).includes(open)) open = "";      // begun and ended in one line
    out.push(line);
  }
  return out.join("\n");
}

/** Makes the numbers of an answer, such as [1], links to the pages that were found. What stands in code stays as it is. */
export function cite(node, sources) {
  if (!sources?.length) return node;
  const walk = document.createTreeWalker(node, NodeFilter.SHOW_TEXT), texts = [];
  while (walk.nextNode()) if (/\[\d{1,2}\]/.test(walk.currentNode.data) && !walk.currentNode.parentElement.closest("pre, code, a, button")) texts.push(walk.currentNode);
  for (const text of texts) text.replaceWith(...text.data.split(/(\[\d{1,2}\])/).map((part) => {
    const n = /^\[(\d{1,2})\]$/.exec(part)?.[1], from = n && sources[n - 1];
    return from && /^https?:\/\//.test(from.address) ? h("a", { class: "cite", href: from.address, title: from.title, "aria-label": `Source ${n}: ${from.title}`, target: "_blank", rel: "noreferrer noopener" }, n) : part;
  }));
  return node;
}

/** blocks(kind, code, busy) may answer something else to show for a fenced block; under(kind, code) something to put below it. busy: its end is not written yet. */
export function markdown(text, blocks, under) {
  const lines = oneQuiz(tidy(text)).split("\n"), out = [];
  for (let i = 0; i < lines.length;) {
    const line = lines[i], fence = FENCE.exec(line);
    if (fence) {
      const code = [];
      for (i++; i < lines.length && !lines[i].trim().startsWith(fence[1]); i++) code.push(lines[i]);
      const busy = i >= lines.length; i++;
      const whole = code.join("\n"), other = blocks?.((fence[2] || "").toLowerCase(), whole, busy);
      if (other) { out.push(other); continue; }
      out.push(h("figure", { class: "code" }, h("figcaption", {}, h("span", {}, fence[2] || "text"), h("button", { class: "quiet small", onclick: () => copy(whole) }, "Copy")), h("pre", {}, colour(whole, fence[2])), under?.((fence[2] || "").toLowerCase(), whole, busy)));
      continue;
    }
    if (!line.trim()) { i++; continue; }
    const head = /^(#{1,6})\s+(.*?)\s*#*$/.exec(line);
    if (head) { out.push(h(head[1].length < 3 ? "h2" : "h3", {}, inline(head[2]))); i++; continue; }
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { out.push(h("hr")); i++; continue; }
    if (line.includes("|") && /^\s*\|?\s*:?-+.*\|?/.test(lines[i + 1] || "") && /^[\s|:-]+$/.test(lines[i + 1])) {
      const rows = [];
      const top = cells(line), side = cells(lines[i + 1]).map((c) => (/^:-+:$/.test(c) ? "center" : /-:$/.test(c) ? "right" : "")), lean = (n) => (side[n] ? { class: side[n] } : {});
      for (i += 2; i < lines.length && lines[i].includes("|"); i++) rows.push(cells(lines[i]));
      out.push(h("div", { class: "table" }, h("table", {}, h("thead", {}, h("tr", {}, top.map((c, n) => h("th", lean(n), inline(c))))), h("tbody", {}, rows.map((r) => h("tr", {}, top.map((_, n) => h("td", lean(n), (r[n] || "").split(/<br\s*\/?>/i).flatMap((x, k) => (k ? [h("br"), ...inline(x)] : inline(x)))))))))));
      continue;
    }
    const big = /^\s*(\$\$|\\\[)/.exec(line);
    if (big) {                                                   // a formula on its own lines
      const shut = big[1] === "$$" ? "$$" : "\\]", all = [line.trim().slice(2)]; let end = all[0].indexOf(shut), k = i;
      while (end < 0 && ++k < lines.length && k < i + 40) { all.push(lines[k]); end = all.join("\n").indexOf(shut); }
      if (end >= 0) { out.push(h("div", { class: "math wide" }, formula(all.join("\n").slice(0, end).replace(/\s*\n\s*/g, " ").trim()))); i = k + 1; continue; }
    }
    if (/^\s*>/.test(line)) {
      const quote = [];
      for (; i < lines.length && /^\s*>/.test(lines[i]); i++) quote.push(lines[i].replace(/^\s*>\s?/, ""));
      out.push(h("blockquote", {}, markdown(quote.join("\n"), blocks, under)));
      continue;
    }
    if (LIST.test(line)) { const [node, next] = list(lines, i); out.push(node); i = Math.max(next, i + 1); continue; }
    const words = [];
    do { words.push(lines[i++]); } while (i < lines.length && lines[i].trim() && !/^\s*(\$\$|\\\[)/.test(lines[i]) && !FENCE.test(lines[i]) && !LIST.test(lines[i]) && !/^(#{1,6}\s|\s*>)/.test(lines[i]) && !(lines[i].includes("|") && /^[\s|:-]+$/.test(lines[i + 1] || "") && (lines[i + 1] || "").includes("-")));
    out.push(h("p", {}, words.flatMap((w, n) => (n ? [h("br"), ...inline(w)] : inline(w)))));
  }
  return out;
}
