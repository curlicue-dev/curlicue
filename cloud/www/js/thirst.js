// The water that cools the data centres of the world, as water that rises. Both numbers are those of Rystad Energy (2026): 2025, and 2030 if no water is saved. Between them and after them the line grows at one steady rate.
const still = matchMedia("(prefers-reduced-motion: reduce)"), FIRST = 2025, LOW = 222, NEXT = 2030, HIGH = 644, TOP = 900, END = 2031.3, DAY = 3, clamp = (v, a, b) => Math.max(a, Math.min(b, v));
/** Millions of people who can live on it for a year, with 3 litres a day to drink and in food: the upper end of what the Sphere handbook gives for survival. */
const people = (billions) => Math.floor(billions * 100 / (DAY * 365)) * 10;
/** progress: gives 0 to 1, how far the water has risen. The last piece has the angle that one sees: what the second has more than the first, once more. */
export function thirst(canvas, progress) {
  const pen = canvas.getContext("2d"); let w = 0, high = 0, small = false, part = still.matches ? 1 : 0, seen = false, last = 0, drops = [], pokes = [];
  const pad = () => Math.max(20, w * 0.04, (w - 1240) / 2), floor = () => high - (small ? 98 : 116), px = (year) => pad() + (year - FIRST) / (END - FIRST) * (w - pad() * 2), py = (v) => floor() - v / TOP * (floor() - 26);
  /** Billions of litres in a year. Before the first year it stays level. */
  const at = (year) => LOW * (HIGH / LOW) ** (Math.max(0, year - FIRST) / (NEXT - FIRST));
  const yearAt = (x) => FIRST + (x - pad()) / (w - pad() * 2) * (END - FIRST), upto = () => FIRST + part * (yearAt(w + 4) - FIRST);
  const wave = (x, t) => still.matches ? 0 : Math.sin(x * 0.013 + t * 1.3) * 2.6 + Math.sin(x * 0.031 - t * 1.9) * 1.5 + pokes.reduce((sum, p) => { const far = Math.abs(x - p.x), age = t - p.t; return sum + Math.exp(-Math.abs(far - age * 150) / 26) * Math.exp(-age * 1.5) * Math.cos((far - age * 150) * 0.09) * 15; }, 0);
  function surface(t) { const out = [], to = upto(), last = yearAt(w + 4); for (let x = 0; x <= w + 4; x += 4) { const year = clamp(yearAt(x), FIRST, last), v = at(Math.min(year, to)); out.push([x, py(v * clamp(part * 5, 0, 1)) + wave(x, t)]); } return out; }
  function fill(line, colour) { pen.beginPath(); pen.moveTo(0, floor()); for (const [x, y] of line) pen.lineTo(x, y); pen.lineTo(w, floor()); pen.closePath(); pen.fillStyle = colour; pen.fill(); }
  function words(x, y, big, about, side = "center") { pen.textAlign = side; pen.fillStyle = "#f4efe4"; pen.font = `500 ${small ? 24 : 38}px Constantia, Georgia, serif`; pen.fillText(big, x, y); pen.fillStyle = "#c4bcab"; pen.font = `${small ? 13 : 16}px "Segoe UI", system-ui, sans-serif`; pen.fillText(about, x, y + (small ? 19 : 25)); }
  /** Where the reader is now: a year with its part, 2027.5 in the middle of 2027. */
  const today = () => { const d = new Date(), y = d.getFullYear(), from = new Date(y, 0, 1); return clamp(y + (d - from) / (new Date(y + 1, 0, 1) - from), FIRST, NEXT); };
  /** A buoy that floats at today. It rides on the waves, so it also rocks when somebody stirs the water. */
  function buoy(t) {
    const year = today(), x = px(year), show = clamp((upto() - year) * 4 + (year === FIRST ? 1 : 0), 0, 1); if (!show) return;
    const level = py(at(year)), y = level + wave(x, t), k = small ? 0.8 : 1.15, lean = clamp((wave(x + 9, t) - wave(x - 9, t)) / 18, -0.5, 0.5) + (still.matches ? 0 : Math.sin(t * 1.1) * 0.05);
    const body = () => {
      pen.fillStyle = "#d8583a"; pen.beginPath(); pen.moveTo(-15, -6); pen.lineTo(15, -6); pen.quadraticCurveTo(14, 11, 0, 12); pen.quadraticCurveTo(-14, 11, -15, -6); pen.fill();
      pen.beginPath(); pen.moveTo(-9, -6); pen.lineTo(-4, -30); pen.lineTo(4, -30); pen.lineTo(9, -6); pen.fill();
      pen.fillStyle = "#f4efe4"; pen.beginPath(); pen.moveTo(-7.3, -14); pen.lineTo(-5.7, -22); pen.lineTo(5.7, -22); pen.lineTo(7.3, -14); pen.fill();
      pen.fillStyle = "#ffd98a"; pen.beginPath(); pen.arc(0, -34, 4, 0, 7); pen.fill();
    };
    for (const [under, strength] of [[false, 1], [true, 0.4]]) {      // what is under the water shines through it
      pen.save(); pen.beginPath(); pen.rect(x - 60, under ? y : y - 90, 120, 90); pen.clip(); pen.globalAlpha = show * strength; pen.translate(x, y); pen.rotate(lean); pen.scale(k, k); body(); pen.restore();
    }
    pen.globalAlpha = show; pen.textAlign = "center"; pen.fillStyle = "#f4efe4"; pen.font = `600 ${small ? 13 : 16}px "Segoe UI", system-ui, sans-serif`; pen.fillText("Today", x, level + (small ? 30 : 40)); pen.globalAlpha = 1;
  }
  /** The years under the water, each with its notch. */
  function years(F) {
    const shown = clamp(part * 1.6, 0, 1) * w; pen.textAlign = "center"; pen.font = `${small ? 12 : 15}px "Segoe UI", system-ui, sans-serif`;
    for (let year = FIRST; year <= NEXT; year++) { const x = px(year), on = clamp((shown - x) / 40, 0, 1); if (!on) continue; pen.globalAlpha = on; pen.fillStyle = "#e6d6b4"; pen.fillRect(x - 1, F, 2, small ? 9 : 12); pen.fillStyle = "#c4bcab"; pen.fillText(String(year), x, F + (small ? 23 : 30)); }
    pen.globalAlpha = 1;
  }
  function draw(t) {
    pen.clearRect(0, 0, w, high); const F = floor(), top = surface(t), deep = pen.createLinearGradient(0, 26, 0, F);
    deep.addColorStop(0, "rgb(150 190 222 / .95)"); deep.addColorStop(1, "rgb(58 98 134 / .85)"); fill(top, deep);
    // from the first year on it is only expected: the water gets thinner
    pen.save(); pen.globalCompositeOperation = "destination-out"; const thin = pen.createLinearGradient(px(FIRST), 0, px(NEXT), 0); thin.addColorStop(0, "rgb(0 0 0 / 0)"); thin.addColorStop(1, "rgb(0 0 0 / .32)"); pen.fillStyle = thin; pen.fillRect(px(FIRST), 0, w - px(FIRST), F); pen.restore();
    if (upto() > FIRST) { pen.lineWidth = 2; pen.setLineDash([7, 7]); pen.strokeStyle = "#cfe2f2"; pen.beginPath(); top.filter(([x]) => x >= px(FIRST)).forEach(([x, y], i) => i ? pen.lineTo(x, y) : pen.moveTo(x, y)); pen.stroke(); pen.setLineDash([]); }
    for (const d of drops) { pen.fillStyle = `rgb(207 226 242 / ${clamp(d.life, 0, 0.6)})`; pen.beginPath(); pen.arc(d.x, d.y, d.r, 0, 7); pen.fill(); }
    pen.textAlign = "left"; pen.fillStyle = "#c4bcab"; pen.font = `${small ? 14 : 17}px "Segoe UI", system-ui, sans-serif`; pen.fillText(small ? "Water to cool data centres," : "Water that cools the data centres of the world, in billions of litres a year", pad(), 24); if (small) pen.fillText("billions of litres a year", pad(), 44);
    // before the first and after the last year there are no numbers: the water fades
    pen.save(); pen.globalCompositeOperation = "destination-out"; for (const [from, to] of [[px(2030.4), w + (w - px(2030.4)) * 0.25], [px(FIRST) - 6, 0]]) { const fade = pen.createLinearGradient(from, 0, to, 0); fade.addColorStop(0, "rgb(0 0 0 / 0)"); fade.addColorStop(1, "#000"); pen.fillStyle = fade; pen.fillRect(Math.min(from, to), 0, Math.abs(to - from), F); } pen.restore();
    // the two numbers, each with its year
    const mark = (show, year, v, x, y, side, big, about) => { if (!show) return; pen.globalAlpha = show; pen.fillStyle = "#f4efe4"; pen.beginPath(); pen.arc(px(year), py(v) + wave(px(year), t), 5, 0, 7); pen.fill(); words(x, y, big, about, side); };
    const early = clamp((upto() - FIRST) * 3 + 0.4, 0, 1), up = small ? 96 : 118; pen.globalAlpha = early; pen.fillStyle = "rgb(244 239 228 / .35)"; pen.fillRect(px(FIRST) - 0.5, py(LOW) + wave(px(FIRST), t) - up + 34, 1, up - 34);
    mark(early, FIRST, LOW, px(FIRST), py(LOW) - up, "left", small ? "222 billion" : "222 billion litres", small ? "litres in 2025" : `in 2025: drinking water for ${people(LOW)} million people`);
    mark(clamp((upto() - NEXT) * 4, 0, 1), NEXT, HIGH, small ? px(2029.3) : px(NEXT) - 6, py(HIGH) - (small ? 30 : 62), "right", small ? "644 billion" : "up to 644 billion litres", small ? "in 2030, if none is saved" : `in 2030, if no water is saved: for ${people(HIGH)} million people`);
    pen.globalAlpha = 1; buoy(t); pen.fillStyle = "#161411"; pen.fillRect(0, F, w, high - F); pen.fillStyle = "#e6d6b4"; pen.fillRect(0, F, w * clamp(part * 1.6, 0, 1), 3); years(F); pen.fillStyle = "#e6d6b4";
    pen.textAlign = "left"; pen.font = `500 ${small ? 20 : 27}px Constantia, Georgia, serif`; pen.fillText("0", pad(), F + (small ? 62 : 80)); pen.fillStyle = "#c4bcab"; pen.font = `${small ? 14 : 17}px "Segoe UI", system-ui, sans-serif`; pen.fillText("litres of cooling water for your answers, on your own PC", pad() + (small ? 17 : 25), F + (small ? 61 : 79));
  }
  function frame(now) {
    const wait = (now - last) / 1000 || 0.016, dt = Math.min(0.05, wait), t = now / 1000; last = now; part += (progress() - part) * Math.min(1, wait * 9); pokes = pokes.filter((p) => t - p.t < 3.5);
    if (Math.random() < dt * 9) { const x = Math.random() * w; drops.push({ x, y: floor(), r: 1 + Math.random() * 2.6, life: 0.6 }); }
    drops = drops.filter((d) => { d.y -= dt * (22 + d.r * 14); d.x += Math.sin(d.y * 0.06) * 0.3; const year = clamp(yearAt(d.x), FIRST, upto()); if (d.y < py(at(year)) + 12) d.life -= dt * 4; return d.life > 0; });
    draw(t); if (seen && !document.hidden) requestAnimationFrame(frame);
  }
  function size() { const box = canvas.getBoundingClientRect(), sharp = Math.min(devicePixelRatio || 1, 2); w = box.width; high = box.height; small = w < 700; canvas.width = w * sharp; canvas.height = high * sharp; pen.setTransform(sharp, 0, 0, sharp, 0, 0); draw(last / 1000); }
  const go = () => { if (seen && !still.matches && !document.hidden) requestAnimationFrame(frame); };
  new ResizeObserver(size).observe(canvas); new IntersectionObserver(([e]) => { const was = seen; seen = e.isIntersecting; if (seen && !was) go(); }, { threshold: 0.35 }).observe(canvas); document.addEventListener("visibilitychange", go);
  canvas.addEventListener("pointermove", (e) => { const t = performance.now() / 1000; if (!pokes.length || t - pokes.at(-1).t > 0.35) pokes.push({ x: e.offsetX, t }); if (pokes.length > 6) pokes.shift(); });
}
