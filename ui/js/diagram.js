// Draws the diagrams that models write in the Mermaid language: flowcharts, and who sends what to whom. What it cannot read stays as code.
import { h, svg } from "./util.js";

const MOST = 80, clean = (text) => String(text ?? "").trim().replace(/^"([\s\S]*)"$/, "$1").replace(/<br\s*\/?>|\\n/gi, "\n").replace(/<[^>]+>/g, "").replace(/#quot;|&quot;/g, '"').replace(/&amp;/g, "&").replace(/\*\*|`/g, "").trim();
const SHAPES = [["[[", "]]", "box"], ["[(", ")]", "store"], ["([", "])", "pill"], ["((", "))", "circle"], ["{{", "}}", "box"], ["[/", "/]", "box"], ["[\\", "\\]", "box"], ["[", "]", "box"], ["(", ")", "round"], ["{", "}", "choice"], [">", "]", "box"]];

/** Mermaid's flowchart as {down, nodes: [{id, text, shape, group}], edges: [{from, to, text, dashed, thick, head}], groups}, or null. */
export function flow(source) {
  const lines = source.replace(/\r/g, "").split("\n").map((l) => l.replace(/%%.*$/, "").trim()).filter(Boolean), first = lines.findIndex((l) => /^(graph|flowchart)\b/i.test(l)); if (first < 0) return null;
  const way = (/^(?:graph|flowchart)\s+(TB|TD|BT|LR|RL)\b/i.exec(lines[first]) || [])[1]?.toUpperCase() || "TD", nodes = new Map(), edges = [], groups = [], within = [];
  const rest = lines[first].replace(/^(graph|flowchart)(\s+(TB|TD|BT|LR|RL)\b)?\s*;?/i, ""), todo = [rest, ...lines.slice(first + 1)].flatMap((l) => l.split(/;(?=(?:[^"]*"[^"]*")*[^"]*$)/)).map((l) => l.trim()).filter(Boolean);
  const node = (text, at) => {
    const name = /^\s*([\p{L}\p{N}_](?:[\p{L}\p{N}_.]|-(?![-.>]))*)/u.exec(text.slice(at)); if (!name) return null; at += name[0].length; const id = name[1]; let said = null, shape = null;
    for (const [open, shut, kind] of SHAPES) if (text.startsWith(open, at)) { let end; if (text[at + open.length] === '"') { const q = text.indexOf('"', at + open.length + 1); end = q < 0 ? -1 : text.indexOf(shut, q); } else end = text.indexOf(shut, at + open.length); if (end < 0) return null; said = clean(text.slice(at + open.length, end)); shape = kind; at = end + shut.length; break; }
    const more = /^:::[\w-]+/.exec(text.slice(at)); if (more) at += more[0].length;
    const had = nodes.get(id) || { id, text: id, shape: "box", group: -1 }; if (said !== null) { had.text = said || id; had.shape = shape; } if (had.group < 0 && within.length) had.group = within.at(-1); nodes.set(id, had); return [id, at];
  };
  const several = (text, at) => { const ids = []; for (;;) { const got = node(text, at); if (!got) return null; ids.push(got[0]); at = got[1]; const and = /^\s*&/.exec(text.slice(at)); if (!and) return [ids, at]; at += and[0].length; } };
  const link = (text) => {
    let m = /^\s*(<)?(?:(-{2,}(?:>|[ox](?=\s))|-{3,})|(={2,}>|={3,})|(-\.+->?))\s*(?:\|([^|]*)\|)?/.exec(text); if (m) return { size: m[0].length, thick: Boolean(m[3]), dashed: Boolean(m[4]), head: />$/.test(m[2] || m[3] || m[4]), tail: Boolean(m[1]), text: clean(m[5]) };
    m = /^\s*(--|==|-\.)\s*(\S.*?)\s*(-{2,}>?|={2,}>?|\.+->?)(?=\s|$|[\p{L}\p{N}_|])/u.exec(text); return m && { size: m[0].length, thick: m[1] === "==", dashed: m[1] === "-.", head: m[3].endsWith(">"), text: clean(m[2]) };
  };
  for (const line of todo) {
    if (/^(style|classDef|class|click|linkStyle|direction|accTitle|accDescr)\b/.test(line)) continue;
    const sub = /^subgraph\b\s*(.*)$/.exec(line); if (sub) { const named = /^\S+\s*\[(.*)\]$/.exec(sub[1]); groups.push(clean(named ? named[1] : sub[1]) || "Group"); within.push(groups.length - 1); continue; }
    if (/^end$/i.test(line)) { within.pop(); continue; }
    let got = several(line, 0); if (!got) return null; let [from, at] = got;
    while (line.slice(at).trim()) { const l = link(line.slice(at)); if (!l) return null; const to = several(line, at + l.size); if (!to) return null; for (const a of from) for (const b of to[0]) edges.push({ from: a, to: b, text: l.text, dashed: l.dashed, thick: l.thick, head: l.head, tail: Boolean(l.tail) }); [from, at] = to; }
  }
  return nodes.size && nodes.size <= MOST ? { way, down: !/LR|RL/.test(way), nodes: [...nodes.values()], edges, groups } : null;
}

const wrap = (text, most) => text.split("\n").flatMap((part) => { const out = [""]; for (const word of part.split(/\s+/)) { if (out.at(-1) && out.at(-1).length + word.length + 1 > most) out.push(word); else out[out.length - 1] = `${out.at(-1)} ${word}`.trim(); } return out; });
let pen = null;
const wide = (text, font = "14px 'Segoe UI', sans-serif") => { pen ??= document.createElement("canvas").getContext("2d"); pen.font = font; return pen.measureText(text).width; };

/** Gives every node a place, in rows along the way of the arrows. Long arrows get a waypoint in each row that they pass, so that they go around the nodes. */
export function arrange({ nodes, edges, down, way }, size) {
  const by = new Map(nodes.map((n) => [n.id, { ...n, ...size(n), real: true, out: [], into: [] }])), state = new Map(), turned = new Set();
  const next = new Map(nodes.map((n) => [n.id, []])); edges.forEach((e, i) => { if (e.from !== e.to) next.get(e.from).push(i); });
  const visit = (start) => { const stack = [[start, 0]]; state.set(start, 1); while (stack.length) { const top = stack.at(-1), list = next.get(top[0]); if (top[1] >= list.length) { state.set(top[0], 2); stack.pop(); continue; } const i = list[top[1]++], to = edges[i].to; if (state.get(to) === 1) turned.add(i); else if (!state.get(to)) { state.set(to, 1); stack.push([to, 0]); } } };
  const aimed = new Set(edges.filter((e) => e.from !== e.to).map((e) => e.to)); for (const n of [...nodes.filter((x) => !aimed.has(x.id)), ...nodes]) if (!state.get(n.id)) visit(n.id);
  const ahead = edges.map((e, i) => (turned.has(i) ? [e.to, e.from] : [e.from, e.to])), rank = new Map(nodes.map((n) => [n.id, 0]));
  for (let k = 0, moved = true; moved && k <= nodes.length; k++) { moved = false; for (const [a, b] of ahead) if (a !== b && rank.get(b) < rank.get(a) + 1) { rank.set(b, rank.get(a) + 1); moved = true; } }
  const rows = []; for (const n of by.values()) (rows[rank.get(n.id)] ??= []).push(n);
  const paths = edges.map((e, i) => {
    const [a, b] = ahead[i]; if (a === b) return [by.get(a)]; const path = [by.get(a)]; for (let r = rank.get(a) + 1; r < rank.get(b); r++) { const point = { w: 14, t: 14, out: [], into: [] }; rows[r].push(point); path.push(point); } path.push(by.get(b));
    for (let k = 1; k < path.length; k++) { path[k - 1].out.push(path[k]); path[k].into.push(path[k - 1]); } return turned.has(i) ? path.reverse() : path;
  });
  const place = () => rows.forEach((row) => row.forEach((n, i) => { n.i = i; })); place();
  const crossings = () => { let all = 0; for (const row of rows) { const pairs = row.flatMap((n) => n.out.map((o) => [n.i, o.i])); for (let a = 0; a < pairs.length; a++) for (let b = a + 1; b < pairs.length; b++) if ((pairs[a][0] - pairs[b][0]) * (pairs[a][1] - pairs[b][1]) < 0) all++; } return all; };
  let best = rows.map((r) => [...r]), least = crossings();
  for (let k = 0; k < 10 && least; k++) { const up = k % 2; for (const row of up ? [...rows].reverse() : rows) { for (const n of row) { const near = up ? n.out : n.into; n.key = near.length ? near.reduce((s, x) => s + x.i, 0) / near.length : n.i; } row.sort((a, b) => a.key - b.key || a.i - b.i); row.forEach((n, i) => { n.i = i; }); } const now = crossings(); if (now < least) { least = now; best = rows.map((r) => [...r]); } }
  best.forEach((row, r) => { rows[r] = row; }); place();
  const GAP = 26, across = (n) => (down ? n.w : n.t), along = (n) => (down ? n.t : n.w);      // w: width, t: height
  for (const row of rows) { let at = 0; for (const n of row) { n.a = at + across(n) / 2; at += across(n) + GAP; } const mid = (at - GAP) / 2; for (const n of row) n.a -= mid; }
  for (let k = 0; k < 24; k++) for (const row of k % 2 ? [...rows].reverse() : rows) {
    const want = row.map((n) => { const near = k % 2 ? n.out : n.into, all = near.length ? near : [...n.out, ...n.into]; return all.length ? all.reduce((s, x) => s + x.a, 0) / all.length : n.a; }), far = (i) => (across(row[i - 1]) + across(row[i])) / 2 + GAP;
    const left = [...want], right = [...want]; for (let i = 1; i < row.length; i++) left[i] = Math.max(left[i], left[i - 1] + far(i)); for (let i = row.length - 2; i >= 0; i--) right[i] = Math.min(right[i], right[i + 1] - far(i + 1)); row.forEach((n, i) => { n.a = (left[i] + right[i]) / 2; });
  }
  const told = rows.map((_, r) => Math.max(0, ...edges.map((e, i) => (e.text && Math.min(rank.get(e.from), rank.get(e.to)) === r ? down ? 16 * wrap(e.text, 22).length : Math.max(...wrap(e.text, 22).map((l) => wide(l, "12px 'Segoe UI', sans-serif"))) : 0))));
  let at = 0; rows.forEach((row, r) => { const deep = Math.max(...row.map(along)); for (const n of row) n.b = at + deep / 2; at += deep + 42 + told[r]; });
  const turn = /BT|RL/.test(way) ? -1 : 1, all = rows.flat(); for (const n of all) [n.x, n.y] = down ? [n.a, n.b * turn] : [n.b * turn, n.a];
  const box = [Math.min(...all.map((n) => n.x - n.w / 2)), Math.min(...all.map((n) => n.y - n.t / 2)), Math.max(...all.map((n) => n.x + n.w / 2)), Math.max(...all.map((n) => n.y + n.t / 2))];
  return { nodes: [...by.values()], paths, box, turned };
}

const lines = (words, x, y, step, more = {}) => svg("text", { x, y: y - ((words.length - 1) * step) / 2, "text-anchor": "middle", "dominant-baseline": "central", ...more }, ...words.map((w, i) => { const t = svg("tspan", { x, dy: i ? step : 0 }); t.textContent = w; return t; }));
/** Where the line from the middle of a node towards a point leaves it. */
function edgeOf(n, x, y) { const dx = x - n.x, dy = y - n.y, a = n.w / 2, b = n.t / 2; if (!dx && !dy) return [n.x, n.y]; const k = n.shape === "choice" ? 1 / (Math.abs(dx) / a + Math.abs(dy) / b) : n.shape === "circle" ? a / Math.hypot(dx, dy) : Math.min(dx ? a / Math.abs(dx) : 9e9, dy ? b / Math.abs(dy) : 9e9); return [n.x + dx * Math.min(1, k), n.y + dy * Math.min(1, k)]; }
const tip = (x, y, dx, dy) => { const l = Math.hypot(dx, dy) || 1, u = dx / l, v = dy / l; return svg("path", { class: "dia-tip", d: `M${x} ${y}L${x - u * 9 - v * 4.5} ${y - v * 9 + u * 4.5}L${x - u * 9 + v * 4.5} ${y - v * 9 - u * 4.5}Z` }); };
const canvas = (box, title, ...inside) => { const pad = 14, w = box[2] - box[0] + pad * 2, t = box[3] - box[1] + pad * 2, drawn = svg("svg", { viewBox: `${box[0] - pad} ${box[1] - pad} ${w} ${t}`, role: "img", "aria-label": title }, ...inside.flat().filter(Boolean)); drawn.style.width = `${Math.round(w)}px`; return drawn; };

function drawFlow(plan) {
  const words = new Map(plan.nodes.map((n) => [n.id, wrap(n.text, n.shape === "choice" ? 18 : 26)]));
  const size = (n) => { const w = Math.max(...words.get(n.id).map((l) => wide(l))), t = words.get(n.id).length * 18; if (n.shape === "choice") return { w: w * 1.35 + 46, t: t * 1.5 + 34 }; if (n.shape === "circle") { const d = Math.hypot(w, t) + 20; return { w: d, t: d }; } return { w: Math.max(52, w + 30), t: t + (n.shape === "store" ? 32 : 20) }; };
  const { nodes, paths, box } = arrange(plan, size), by = new Map(nodes.map((n) => [n.id, n])), down = plan.down, shapes = [], arrows = [], told = [];
  plan.edges.forEach((e, i) => {
    const path = paths[i], a = by.get(e.from), b = by.get(e.to), look = `dia-line${e.dashed ? " dashed" : ""}${e.thick ? " thick" : ""}`; let middle;
    if (a === b) { const x = a.x + a.w / 2; arrows.push(svg("path", { class: look, d: `M${x} ${a.y - 7}C${x + 34} ${a.y - 24} ${x + 34} ${a.y + 24} ${x + 3} ${a.y + 7}` }), e.head && tip(x, a.y + 6, -1, -0.45)); box[2] = Math.max(box[2], x + 30); middle = [x + 30, a.y - 22]; } else {
      const inner = path.slice(1, -1).map((p) => [p.x, p.y]), towards = inner[0] || [b.x, b.y], coming = inner.at(-1) || [a.x, a.y], straight = !inner.length && paths.some((p, k) => k !== i && plan.edges[k].from === e.to && plan.edges[k].to === e.from) ? (i % 2 ? 1 : -1) * 16 : 0, side = (p) => (down ? [p[0] + straight, p[1]] : [p[0], p[1] + straight]);
      const start = edgeOf(a, ...side(towards)), end = edgeOf(b, ...side(coming)), points = [start, ...inner, end]; let d = `M${start}`; for (let k = 1; k < points.length; k++) { const [x0, y0] = points[k - 1], [x1, y1] = points[k], m = down ? (y0 + y1) / 2 : (x0 + x1) / 2; d += down ? `C${x0} ${m} ${x1} ${m} ${x1} ${y1}` : `C${m} ${y0} ${m} ${y1} ${x1} ${y1}`; }
      arrows.push(svg("path", { class: look, d })); if (e.head) { const q = points.at(-2); arrows.push(down ? tip(...end, (end[0] - q[0]) * 0.15, end[1] - q[1]) : tip(...end, end[0] - q[0], (end[1] - q[1]) * 0.15)); } if (e.tail) { const q = points[1]; arrows.push(down ? tip(...start, (start[0] - q[0]) * 0.15, start[1] - q[1]) : tip(...start, start[0] - q[0], (start[1] - q[1]) * 0.15)); } const p = points[0], q = points[1]; middle = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
    }
    if (e.text) { const said = wrap(e.text, 22), w = Math.max(...said.map((l) => wide(l, "12px 'Segoe UI', sans-serif"))) + 10, t = said.length * 16 + 2; told.push(svg("rect", { class: "dia-under", x: middle[0] - w / 2, y: middle[1] - t / 2, width: w, height: t, rx: 5 }), lines(said, ...middle, 16, { class: "dia-said" })); box[0] = Math.min(box[0], middle[0] - w / 2); box[2] = Math.max(box[2], middle[0] + w / 2); }
  });
  for (const n of nodes) {
    const x = n.x - n.w / 2, y = n.y - n.t / 2, tint = { class: n.group >= 0 ? `dia-node grouped g${n.group % 6 + 1}` : "dia-node" };
    shapes.push(n.shape === "choice" ? svg("path", { ...tint, d: `M${n.x} ${y}L${x + n.w} ${n.y}L${n.x} ${y + n.t}L${x} ${n.y}Z` }) : n.shape === "circle" ? svg("circle", { ...tint, cx: n.x, cy: n.y, r: n.w / 2 }) : n.shape === "store" ? svg("path", { ...tint, d: `M${x} ${y + 7}a${n.w / 2} 7 0 0 1 ${n.w} 0v${n.t - 14}a${n.w / 2} 7 0 0 1 ${-n.w} 0zM${x} ${y + 7}a${n.w / 2} 7 0 0 0 ${n.w} 0` }) : svg("rect", { ...tint, x, y, width: n.w, height: n.t, rx: n.shape === "pill" ? n.t / 2 : n.shape === "round" ? 14 : 7 }), lines(words.get(n.id), n.x, n.y + (n.shape === "store" ? 5 : 0), 18, { class: "dia-text" }));
  }
  const title = `A diagram with ${nodes.length} parts: ${nodes.slice(0, 12).map((n) => n.text.replace(/\n/g, " ")).join(", ")}`;
  return [canvas(box, title, arrows, shapes, told), plan.groups.length > 0 && h("div", { class: "legend small" }, plan.groups.map((g, i) => h("span", {}, h("i", { class: `g${i % 6 + 1}` }), g)))];
}

/** Who sends what to whom, as {who: [{id, name}], rows: [...]}, or null. */
export function talks(source) {
  const all = source.replace(/\r/g, "").split("\n").map((l) => l.replace(/%%.*$/, "").trim()).filter(Boolean), first = all.findIndex((l) => /^sequenceDiagram\b/.test(l)); if (first < 0) return null;
  const who = new Map(), rows = [], add = (id) => { const key = id.trim(); if (!who.has(key)) who.set(key, { id: key, name: key }); return key; }; let title = "";
  for (const line of all.slice(first + 1)) {
    let m; if ((m = /^(?:create\s+)?(?:participant|actor)\s+(.+?)(?:\s+as\s+(.+))?$/i.exec(line))) { const id = add(m[1]); if (m[2]) who.get(id).name = clean(m[2]); } else if ((m = /^(.+?)\s*(--?)(>>|>|x|\))\s*[+-]?\s*([^:]+?)\s*(?::\s*(.*))?$/.exec(line))) rows.push({ from: add(m[1]), to: add(m[4]), dashed: m[2] === "--", text: clean(m[5]) });
    else if ((m = /^note\s+(?:over|left of|right of)\s+([^:]+):\s*(.*)$/i.exec(line))) rows.push({ note: clean(m[2]), over: m[1].split(",").map(add) }); else if ((m = /^(loop|alt|opt|else|par|and|critical|break)\b\s*(.*)$/i.exec(line))) rows.push({ part: m[1].toLowerCase(), text: clean(m[2]) }); else if ((m = /^title:?\s+(.+)$/i.exec(line))) title = clean(m[1]); else if (/^(end|rect\b|autonumber|activate|deactivate|destroy|box\b)/i.test(line)) { if (/^end$/i.test(line)) rows.push({ shut: true }); } else return null;
  }
  return rows.some((r) => r.from) && who.size <= 12 && rows.length <= 120 ? { who: [...who.values()], rows, title } : null;
}

function drawTalks(plan) {
  const names = plan.who.map((w) => wrap(w.name, 18)), place = new Map(), step = 15, small = "12px 'Segoe UI', sans-serif", wides = names.map((n) => Math.max(70, Math.max(...n.map((l) => wide(l))) + 28)), at = new Map(plan.who.map((w, i) => [w.id, i])), gaps = plan.who.slice(1).map((_, i) => (wides[i] + wides[i + 1]) / 2 + 30);
  for (const r of plan.rows) if (r.from) { const a = at.get(r.from), b = at.get(r.to); if (Math.abs(a - b) === 1) gaps[Math.min(a, b)] = Math.max(gaps[Math.min(a, b)], Math.min(230, wide(r.text, small) + 34)); }
  let x = 0; plan.who.forEach((w, i) => { place.set(w.id, x); x += gaps[i] || 0; }); const top = Math.max(...names.map((n) => n.length)) * 18 + 20, end = place.get(plan.who.at(-1).id), out = [], box = [-wides[0] / 2, -top / 2, end + wides.at(-1) / 2, 0]; let y = top / 2 + 16, deep = 0;
  for (const r of plan.rows) {
    if (r.shut) { deep = Math.max(0, deep - 1); y += 8; continue; }
    if (r.part) { const branch = /^(else|and)$/.test(r.part); if (!branch) deep++; y += 14; out.push(svg("path", { class: "dia-part", d: `M${box[0]} ${y}H${box[2]}` }), Object.assign(svg("text", { class: "dia-said", x: box[0] + 4, y: y + 15 }), { textContent: `${{ loop: "Again", alt: "If", opt: "Perhaps", else: "Otherwise", par: "At the same time", and: "and", critical: "Important", break: "Stop if" }[r.part]}${r.text ? `: ${r.text}` : ""}` })); y += 24; continue; }
    if (r.note !== undefined) { const xs = r.over.map((w) => place.get(w)), mid = (Math.min(...xs) + Math.max(...xs)) / 2, said = wrap(r.note, 30), w = Math.max(Math.max(...said.map((l) => wide(l, small))) + 18, Math.max(...xs) - Math.min(...xs) + 40), t = said.length * step + 10; y += 8; out.push(svg("rect", { class: "dia-note", x: mid - w / 2, y, width: w, height: t, rx: 6 }), lines(said, mid, y + t / 2, step, { class: "dia-said" })); box[0] = Math.min(box[0], mid - w / 2); box[2] = Math.max(box[2], mid + w / 2); y += t + 6; continue; }
    const a = place.get(r.from), b = place.get(r.to), own = a === b, room = own ? 150 : Math.max(120, Math.abs(a - b) - 24), said = r.text ? wrap(r.text, Math.max(12, Math.floor(room / 6.3))) : [], look = `dia-line${r.dashed ? " dashed" : ""}`; y += said.length * step + 12;
    if (own) { const w = Math.max(0, ...said.map((l) => wide(l, small))); out.push(svg("path", { class: look, d: `M${a} ${y - 8}h26v16h-23` }), tip(a + 1, y + 8, -1, 0), said.length && lines(said, a + 34 + w / 2, y, step, { class: "dia-said" })); box[2] = Math.max(box[2], a + 40 + w); y += 10; } else out.push(svg("path", { class: look, d: `M${a} ${y}H${b}` }), tip(b, y, b - a, 0), said.length && lines(said, (a + b) / 2, y - 7 - (said.length * step) / 2, step, { class: "dia-said" }));
    y += 12;
  }
  y += 14; box[3] = y; const posts = plan.who.flatMap((w, i) => [svg("path", { class: "dia-post", d: `M${place.get(w.id)} ${top / 2}V${y}` }), svg("rect", { class: "dia-node", x: place.get(w.id) - wides[i] / 2, y: -top / 2, width: wides[i], height: top, rx: 9 }), lines(names[i], place.get(w.id), 0, 18, { class: "dia-text" })]);
  return [canvas(box, `Who sends what to whom: ${plan.who.map((w) => w.name).join(", ")}`, posts, out)];
}

/** {title, drawn} for a diagram that can be read, or null. */
export function diagram(source) {
  const named = /^---\s*\n[\s\S]*?\btitle:\s*(.+)[\s\S]*?\n---\s*\n/.exec(source), text = source.replace(/^---\s*\n[\s\S]*?\n---\s*\n/, ""), chart = flow(text), said = chart ? null : talks(text); if (!chart && !said) return null;
  return { title: clean(named?.[1]) || said?.title || (chart ? "Diagram" : "Who says what"), drawn: chart ? drawFlow(chart) : drawTalks(said) };
}
/** Mermaid's pie in the words of our own chart, or "". */
export function slices(source) {
  const title = /^\s*pie\b(?:\s+showData)?(?:\s+title\s+(.+))?/im.exec(source); if (!title || !/^\s*pie\b/i.test(source)) return ""; const rows = [...source.matchAll(/^\s*"([^"]+)"\s*:\s*([\d.]+)\s*$/gm)]; if (!rows.length) return "";
  const later = /^\s*title\s+(.+)$/im.exec(source); return `title: ${(title[1] || later?.[1] || "Shares").trim()}\ntype: share\nlabels: ${rows.map((r) => r[1].replace(/,/g, " ")).join(", ")}\nValue: ${rows.map((r) => r[2]).join(", ")}`;
}
