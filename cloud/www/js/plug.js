// The cable: a real rope with a plug. Pull it out of the wall with the mouse or a finger, or press the button.
const still = matchMedia("(prefers-reduced-motion: reduce)");

/** told(on): the plug went in or came out. */
export function plug(canvas, told) {
  const pen = canvas.getContext("2d"), N = 26; let back = 0, w = 0, high = 0, rope = [], on = true, held = null, sparks = [], last = 0, seen = false, wake = 0;
  const socket = () => [w * (w < 600 ? 0.8 : 0.72), high * 0.4];
  function size() { const box = canvas.getBoundingClientRect(), sharp = Math.min(devicePixelRatio || 1, 2), first = !w; w = box.width; high = box.height; canvas.width = w * sharp; canvas.height = high * sharp; pen.setTransform(sharp, 0, 0, sharp, 0, 0); if (first) { const [sx, sy] = socket(); rope = Array.from({ length: N }, (_, i) => { const v = i / (N - 1), x = -20 + (sx + 20) * v, y = high * 0.72 + (sy - high * 0.72) * v + Math.sin(v * 3.14) * 60; return { x, y, px: x, py: y }; }); } paint(); }
  const link = () => (socket()[0] + 20) * 1.045 / (N - 1);
  function move(dt) {
    back += ((on || held ? 0 : w * (w < 600 ? 0.24 : 0.2)) - back) * Math.min(1, dt * 5); const end = rope[N - 1], [sx, sy] = socket(), g = 1500 * dt * dt;
    if (!on && !held) { const d = (rope[0].x + link() * (N - 1) * 0.95 - end.x) * Math.min(1, dt * 4); end.x += d; end.px += d; }      // it comes to lie with its pins away from the cable
    for (const [i, p] of rope.entries()) { const ground = high - (i > N - 5 ? 32 : 18); /* the plug is thicker than the cable */ const vx = (p.x - p.px) * 0.985, vy = (p.y - p.py) * 0.985; p.px = p.x; p.py = p.y; p.x += vx; p.y += vy + g; if (p.y > ground) { p.y = ground; p.px = p.x - vx * 0.6; } }
    for (let k = 0; k < 18; k++) {
      rope[0].x = -20 - back; rope[0].y = high * 0.72; if (held) { end.x += (held.x - end.x) * 0.5; end.y += (held.y - end.y) * 0.5; } else if (on) { end.x = sx; end.y = sy; }
      for (let i = 1; i < N; i++) { const a = rope[i - 1], b = rope[i], dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1, off = (d - link()) / d / 2; a.x += dx * off; a.y += dy * off; b.x -= dx * off; b.y -= dy * off; }
    }
    if (on && !held) { end.x = sx; end.y = sy; end.px = sx; end.py = sy; }
    sparks = sparks.filter((s) => (s.life -= dt * 1.7) > 0); for (const s of sparks) { s.vy += 900 * dt; s.x += s.vx * dt; s.y += s.vy * dt; }
  }
  function paint() {
    const [sx, sy] = socket(), end = rope[N - 1], before = rope[N - 3]; if (!end) return; pen.clearRect(0, 0, w, high);
    pen.fillStyle = "#26231e"; pen.strokeStyle = "#4a443a"; pen.lineWidth = 1.5; pen.beginPath(); pen.roundRect(sx - 6, sy - 58, 104, 116, 18); pen.fill(); pen.stroke();                    // the wall socket
    pen.fillStyle = "#14120f"; pen.beginPath(); pen.arc(sx + 46, sy, 36, 0, 7); pen.fill(); pen.fillStyle = "#050403"; for (const y of [-12, 12]) { pen.beginPath(); pen.arc(sx + 46, sy + y, 5, 0, 7); pen.fill(); }
    pen.fillStyle = on ? "#93bd8e" : "#5b554a"; pen.beginPath(); pen.arc(sx + 84, sy - 44, 4, 0, 7); pen.fill();
    const run = () => { pen.beginPath(); pen.moveTo(rope[0].x, rope[0].y); for (let i = 1; i < N - 1; i++) pen.quadraticCurveTo(rope[i].x, rope[i].y, (rope[i].x + rope[i + 1].x) / 2, (rope[i].y + rope[i + 1].y) / 2); pen.lineTo(end.x, end.y); };
    pen.lineCap = pen.lineJoin = "round"; pen.strokeStyle = "rgba(0,0,0,.4)"; pen.lineWidth = 13; pen.save(); pen.translate(3, 8); run(); pen.stroke(); pen.restore(); pen.strokeStyle = "#a08d69"; pen.lineWidth = 11; run(); pen.stroke(); pen.strokeStyle = "#d9c7a3"; pen.lineWidth = 5; pen.save(); pen.translate(-1, -2); run(); pen.stroke(); pen.restore();
    const plugged = on && !held, angle = plugged ? 0 : Math.atan2(end.y - before.y, end.x - before.x); pen.save(); pen.translate(end.x, end.y); pen.rotate(angle);
    pen.fillStyle = "#c9c4b8"; for (const y of [-12, 12]) pen.fillRect(plugged ? 30 : 44, y - 3, plugged ? 12 : 22, 6);
    const shade = pen.createLinearGradient(0, -26, 0, 26); shade.addColorStop(0, "#efe2c4"); shade.addColorStop(1, "#b6a37c"); pen.fillStyle = shade; pen.beginPath(); pen.moveTo(-6, -8); pen.quadraticCurveTo(8, -26, 24, -26); pen.lineTo(38, -26); pen.quadraticCurveTo(46, -26, 46, -18); pen.lineTo(46, 18); pen.quadraticCurveTo(46, 26, 38, 26); pen.lineTo(24, 26); pen.quadraticCurveTo(8, 26, -6, 8); pen.closePath(); pen.fill(); pen.restore();
    for (const s of sparks) { pen.globalAlpha = Math.max(0, s.life); pen.strokeStyle = "#ffe9bd"; pen.lineWidth = 2; pen.beginPath(); pen.moveTo(s.x, s.y); pen.lineTo(s.x - s.vx * 0.03, s.y - s.vy * 0.03); pen.stroke(); } pen.globalAlpha = 1;
  }
  function set(to) { if (to === on) return; on = to; const [sx, sy] = socket(), end = rope[N - 1]; if (!still.matches) for (let i = 0; i < (on ? 10 : 34); i++) { const a = Math.PI + (Math.random() - 0.5) * 2.4, v = 120 + Math.random() * 420; sparks.push({ x: sx + 8, y: sy, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 120, life: 0.5 + Math.random() * 0.6 }); } if (!on && !held) { end.px = end.x + 9; end.py = end.y + 3; } told(on); wake = performance.now(); if (still.matches) { end.x = on ? sx : sx * 0.55; end.y = on ? sy : high - 30; for (let i = 0; i < 90; i++) move(0.016); paint(); } }
  const spot = (e) => { const box = canvas.getBoundingClientRect(); return { x: e.clientX - box.left, y: e.clientY - box.top }; }, over = (p) => { const end = rope[N - 1]; return Math.hypot(p.x - end.x - 15, p.y - end.y) < 62; };
  canvas.addEventListener("pointerdown", (e) => { const p = spot(e); if (!over(p)) return; held = { x: p.x - 15, y: p.y }; canvas.setPointerCapture(e.pointerId); canvas.style.cursor = "grabbing"; e.preventDefault(); });
  canvas.addEventListener("pointermove", (e) => { const p = spot(e); if (!held) { canvas.style.cursor = over(p) ? "grab" : ""; return; } held = { x: p.x - 15, y: p.y }; const [sx, sy] = socket(), far = Math.hypot(held.x - sx, held.y - sy); if (on && far > 46) set(false); wake = performance.now(); });
  const drop = () => { if (!held) return; const [sx, sy] = socket(), near = Math.hypot(held.x - sx, held.y - sy) < 60; held = null; canvas.style.cursor = ""; if (near) set(true); wake = performance.now(); };
  canvas.addEventListener("pointerup", drop); canvas.addEventListener("pointercancel", drop); canvas.addEventListener("touchstart", (e) => { const b = canvas.getBoundingClientRect(), t = e.touches[0]; if (over({ x: t.clientX - b.left, y: t.clientY - b.top })) e.preventDefault(); }, { passive: false });
  function frame(time) { if (!seen || document.hidden) { last = 0; return; } requestAnimationFrame(frame); const dt = last ? Math.min(0.03, (time - last) / 1000) : 0.016; last = time; const steps = Math.max(1, Math.round(dt / 0.008)); for (let i = 0; i < steps; i++) move(dt / steps); paint(); }
  new ResizeObserver(size).observe(canvas); if (!still.matches) { new IntersectionObserver(([e]) => { const was = seen; seen = e.isIntersecting; if (seen && !was) requestAnimationFrame(frame); }).observe(canvas); document.addEventListener("visibilitychange", () => { if (!document.hidden && seen) { last = 0; requestAnimationFrame(frame); } }); }
  return { set, get on() { return on; } };
}
