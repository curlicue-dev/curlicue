// The water that data centres use, as water that rises. The numbers are those of Berkeley Lab (2024), joined by straight lines. After 2028 nobody has a number: there the line only bends as much again as it did in 2023, and the page says so.
const still = matchMedia("(prefers-reduced-motion: reduce)"), SEEN = [[2014, 21.2], [2023, 66]], HIGH = 124, TOP = 196, END = 2030.4, DAY = 3, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
/** Millions of people who can live on it for a year, with 3 litres a day to drink and in food: the upper end of what the Sphere handbook gives for survival. */
const people = (billions) => Math.floor(billions * 1000 / (DAY * 365));
/** progress: gives 0 to 1, how far the water has risen. The last piece has the angle that one sees: what the second has more than the first, once more. */
export function thirst(canvas, progress) {
  const pen = canvas.getContext("2d"); let w = 0, high = 0, small = false, part = still.matches ? 1 : 0, seen = false, last = 0, drops = [], pokes = [];
  const pad = () => Math.max(20, w * 0.04, (w - 1240) / 2), floor = () => high - (small ? 74 : 84), px = (year) => pad() + (year - 2014) / (END - 2014) * (w - pad() * 2), py = (v) => floor() - v / TOP * (floor() - 26);
  const tilt = (a, b, low, top) => Math.atan2(py(low) - py(top), px(b) - px(a)), bend = () => { const first = tilt(2014, 2023, 21.2, 66), second = tilt(2023, 2028, 66, HIGH); return Math.min(1.5, second + (second - first)); };
  /** Billions of litres in a year. Before the years it stays level. For 2028 it is the most that is expected, as the words beside it say. */
  const at = (year) => year <= 2014 ? 21.2 : year <= 2023 ? 21.2 + (year - 2014) / 9 * 44.8 : year <= 2028 ? 66 + (year - 2023) / 5 * (HIGH - 66) : HIGH + Math.tan(bend()) * (px(year) - px(2028)) * TOP / (floor() - 26);
  const yearAt = (x) => 2014 + (x - pad()) / (w - pad() * 2) * (END - 2014), upto = () => 2014 + part * (yearAt(w + 4) - 2014);
  const wave = (x, t) => still.matches ? 0 : Math.sin(x * 0.013 + t * 1.3) * 2.6 + Math.sin(x * 0.031 - t * 1.9) * 1.5 + pokes.reduce((sum, p) => { const far = Math.abs(x - p.x), age = t - p.t; return sum + Math.exp(-Math.abs(far - age * 150) / 26) * Math.exp(-age * 1.5) * Math.cos((far - age * 150) * 0.09) * 15; }, 0);
  function surface(t) { const out = [], to = upto(), last = yearAt(w + 4); for (let x = 0; x <= w + 4; x += 4) { const year = clamp(yearAt(x), 2014, last), v = at(Math.min(year, to)); out.push([x, py(v * clamp(part * 5, 0, 1)) + wave(x, t)]); } return out; }
  function fill(line, colour) { pen.beginPath(); pen.moveTo(0, floor()); for (const [x, y] of line) pen.lineTo(x, y); pen.lineTo(w, floor()); pen.closePath(); pen.fillStyle = colour; pen.fill(); }
  function words(x, y, big, about, side = "center") { pen.textAlign = side; pen.fillStyle = "#f4efe4"; pen.font = `500 ${small ? 24 : 38}px Constantia, Georgia, serif`; pen.fillText(big, x, y); pen.fillStyle = "#c4bcab"; pen.font = `${small ? 13 : 16}px "Segoe UI", system-ui, sans-serif`; pen.fillText(about, x, y + (small ? 19 : 25)); }
  function draw(t) {
    pen.clearRect(0, 0, w, high); const F = floor(), top = surface(t), deep = pen.createLinearGradient(0, 26, 0, F);
    deep.addColorStop(0, "rgb(150 190 222 / .95)"); deep.addColorStop(1, "rgb(58 98 134 / .85)"); fill(top, deep);
    // from the last known year on it is only expected: the water gets thinner
    pen.save(); pen.globalCompositeOperation = "destination-out"; const thin = pen.createLinearGradient(px(2023), 0, px(2028), 0); thin.addColorStop(0, "rgb(0 0 0 / 0)"); thin.addColorStop(1, "rgb(0 0 0 / .32)"); pen.fillStyle = thin; pen.fillRect(px(2023), 0, w - px(2023), F); pen.restore();
    pen.lineWidth = 2; pen.strokeStyle = "#cfe2f2"; pen.beginPath(); top.filter(([x]) => x <= px(2023) + 2).forEach(([x, y], i) => i ? pen.lineTo(x, y) : pen.moveTo(x, y)); pen.stroke();
    if (upto() > 2023) { pen.setLineDash([7, 7]); pen.strokeStyle = "#cfe2f2"; pen.beginPath(); top.filter(([x]) => x >= px(2023)).forEach(([x, y], i) => i ? pen.lineTo(x, y) : pen.moveTo(x, y)); pen.stroke(); pen.setLineDash([]); }
    for (const d of drops) { pen.fillStyle = `rgb(207 226 242 / ${clamp(d.life, 0, 0.6)})`; pen.beginPath(); pen.arc(d.x, d.y, d.r, 0, 7); pen.fill(); }
    pen.textAlign = "left"; pen.fillStyle = "#c4bcab"; pen.font = `${small ? 14 : 17}px "Segoe UI", system-ui, sans-serif`; pen.fillText(small ? "Water for US data centres," : "Water that data centres in the US use, in billions of litres a year", pad(), 24); if (small) pen.fillText("billions of litres a year", pad(), 44);
    // before the first and after the last year there are no numbers: the water fades
    pen.save(); pen.globalCompositeOperation = "destination-out"; for (const [from, to] of [[px(2029), w + (w - px(2029)) * 0.25], [px(2014) - 6, 0]]) { const fade = pen.createLinearGradient(from, 0, to, 0); fade.addColorStop(0, "rgb(0 0 0 / 0)"); fade.addColorStop(1, "#000"); pen.fillStyle = fade; pen.fillRect(Math.min(from, to), 0, Math.abs(to - from), F); } pen.restore();
    // what is known, with its year
    for (const [year, v] of SEEN) {
      const show = clamp((upto() - year) * 1.2 + (year === 2014 ? 0.4 : 0), 0, 1); if (!show) continue; const first = year === 2014, x = px(year), y = py(v) + wave(x, t), up = first ? (small ? 96 : 118) : small ? 42 : 62;
      pen.globalAlpha = show; if (first) { pen.fillStyle = "rgb(244 239 228 / .35)"; pen.fillRect(x - 0.5, y - up + 34, 1, up - 34); } pen.fillStyle = "#f4efe4"; pen.beginPath(); pen.arc(x, y, 5, 0, 7); pen.fill();
      words(first ? x : x + 8, py(v) - up, `${Math.round(v)} billion${small ? "" : " litres"}`, small ? `litres in ${year}` : `in ${year}: drinking water for ${people(v)} million people`, first ? "left" : "right");
    }
    const end = clamp((upto() - 2028) * 1.6, 0, 1); if (end) { pen.globalAlpha = end; pen.fillStyle = "#f4efe4"; pen.beginPath(); pen.arc(px(2028), py(HIGH) + wave(px(2028), t), 5, 0, 7); pen.fill(); words(small ? px(2026) : px(2028) + 8, small ? py(119) : py(HIGH) - 62, small ? "124 billion" : "up to 124 billion litres", small ? "at most, in 2028" : `expected in 2028: for ${people(HIGH)} million people`, "right");
      if (!small) { pen.textAlign = "right"; pen.fillStyle = "#f4efe4"; pen.font = '15px "Segoe UI", system-ui, sans-serif'; pen.fillText("After 2028: no forecast,", w - pad(), F - 42); pen.fillText("just the same bend again", w - pad(), F - 21); } }
    pen.globalAlpha = 1; pen.fillStyle = "#161411"; pen.fillRect(0, F, w, high - F); pen.fillStyle = "#e6d6b4"; pen.fillRect(0, F, w * clamp(part * 1.6, 0, 1), 3);
    pen.textAlign = "left"; pen.font = `500 ${small ? 20 : 27}px Constantia, Georgia, serif`; pen.fillText("0", pad(), F + (small ? 32 : 42)); pen.fillStyle = "#c4bcab"; pen.font = `${small ? 14 : 17}px "Segoe UI", system-ui, sans-serif`; pen.fillText("litres of cooling water for your answers, on your own PC", pad() + (small ? 17 : 25), F + (small ? 31 : 41));
  }
  function frame(now) {
    const wait = (now - last) / 1000 || 0.016, dt = Math.min(0.05, wait), t = now / 1000; last = now; part += (progress() - part) * Math.min(1, wait * 9); pokes = pokes.filter((p) => t - p.t < 3.5);
    if (Math.random() < dt * 9) { const x = Math.random() * w; drops.push({ x, y: floor(), r: 1 + Math.random() * 2.6, life: 0.6 }); }
    drops = drops.filter((d) => { d.y -= dt * (22 + d.r * 14); d.x += Math.sin(d.y * 0.06) * 0.3; const year = clamp(yearAt(d.x), 2014, upto()); if (d.y < py(at(year)) + 12) d.life -= dt * 4; return d.life > 0; });
    draw(t); if (seen && !document.hidden) requestAnimationFrame(frame);
  }
  function size() { const box = canvas.getBoundingClientRect(), sharp = Math.min(devicePixelRatio || 1, 2); w = box.width; high = box.height; small = w < 700; canvas.width = w * sharp; canvas.height = high * sharp; pen.setTransform(sharp, 0, 0, sharp, 0, 0); draw(last / 1000); }
  const go = () => { if (seen && !still.matches && !document.hidden) requestAnimationFrame(frame); };
  new ResizeObserver(size).observe(canvas); new IntersectionObserver(([e]) => { const was = seen; seen = e.isIntersecting; if (seen && !was) go(); }, { threshold: 0.35 }).observe(canvas); document.addEventListener("visibilitychange", go);
  canvas.addEventListener("pointermove", (e) => { const t = performance.now() / 1000; if (!pokes.length || t - pokes.at(-1).t > 0.35) pokes.push({ x: e.offsetX, t }); if (pokes.length > 6) pokes.shift(); });
}
