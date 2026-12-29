// Pool: eight-ball against the fox. Nobody there? Then it plays by itself and clears the table.
import { any, between, disc, sparks, ball, light, scores } from "./toybox.js";
import { banner, face } from "./card_toys.js";
import { sfx } from "./sound.js";

const clamp = (v, low, high) => Math.max(low, Math.min(high, v)), SERIF = '"Sitka Text", Constantia, Georgia, serif', GOLD = "#dcc79a", CREAM = "#f3ecdc";
const PAINT = ["#e9bd3a", "#3a72c9", "#d9503f", "#7453ab", "#df8230", "#3a8f55", "#96392c", "#25231f"], IVORY = "#f1ecdf";
/** 1 to 7 are full, 9 to 15 have a stripe. */
export const kindOf = (n) => (n === 8 ? "eight" : n < 8 ? "full" : "half");
/**
 * What a shot means. who: 0 or 1, kinds: what each of the two plays (null: not decided yet), rest: how many of their own were left before it,
 * first: the ball that the white one touched first (0: none), potted: what fell, white: the white one fell too, opening: the first shot of a game.
 */
export function judge({ who, kinds, rest, first, potted, white = false, opening = false }) {
  const own = kinds[who], need = own && (rest ? own : "eight"), others = potted.filter((n) => n !== 8);
  const foul = white ? "The white ball fell in" : !first ? "No ball was touched" : (need ? kindOf(first) !== need : !opening && first === 8) ? "Wrong ball first" : "";
  if (potted.includes(8)) return opening ? { rack: true, foul: "", kinds, again: true, won: -1 } : { foul, kinds, again: false, won: need === "eight" && !foul ? who : 1 - who };
  let now = kinds; if (!own && !opening && !foul && others.length) { const mine = kindOf(others[0]), theirs = mine === "full" ? "half" : "full"; now = who ? [theirs, mine] : [mine, theirs]; }
  return { foul, kinds: now, again: !foul && others.some((n) => !now[who] || kindOf(n) === now[who]), won: -1 };
}

export function poolToy(w, tall) {
  const L = Math.min(w * 0.9, tall * 1.6), H = L / 2, r = L * 0.0165, hole = r * 2.05, edge = r * 3, z = clamp(L * 0.024, 12, 24), bits = sparks(), record = scores("pool");
  const holes = [-1, 0, 1].flatMap((x) => [-1, 1].map((y) => [x * L / 2, y * (H / 2 + (x ? 0 : r * 0.5))])), WHO = ["You", "Fox"];
  let balls, cue, wait = 0, shot = null, opening = true, shots = 0, done = 0, mine = false, turn = 0, kinds = [null, null], hand = false, pull = null, watch = null, won = -1, wins = 0, best = false, starts = 1, note = null, last = null;
  function rack() {
    cue = { x: -L * 0.25, y: 0, vx: 0, vy: 0, cue: true, n: 0 }; balls = [cue]; const order = [1, 9, 2, 10, 8, 3, 11, 4, 12, 5, 13, 6, 14, 7, 15]; let k = 0;
    for (let c = 0; c < 5; c++) for (let i = 0; i <= c; i++) balls.push({ x: L * 0.2 + c * r * 1.76, y: (i - c / 2) * r * 2.03, vx: 0, vy: 0, n: order[k++], roll: between(0, 6) });
    opening = true; shots = 0; wait = -0.4; shot = null; done = 0; kinds = [null, null]; hand = false; pull = null; watch = null; won = -1; best = false;
  }
  rack();
  const tell = (text, colour = CREAM) => { note = { text, colour, life: 2.2 }; }, left = (who) => balls.filter((b) => b.n && kindOf(b.n) === kinds[who]).length;
  /** The balls that the one whose turn it is may touch first. */
  const goals = () => { const all = balls.filter((b) => b !== cue); if (!mine) return all; const own = kinds[turn]; if (!own) return all.filter((b) => b.n !== 8); const list = all.filter((b) => kindOf(b.n) === own); return list.length ? list : all.filter((b) => b.n === 8); };
  const clear = (ax, ay, bx, by, skip) => balls.every((b) => { if (skip.includes(b)) return true; const dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy || 1, t = clamp(((b.x - ax) * dx + (b.y - ay) * dy) / l, 0, 1); return Math.hypot(b.x - ax - dx * t, b.y - ay - dy * t) > r * 1.98; });
  /** The best shot from a place, or null. */
  function look(x0 = cue.x, y0 = cue.y) {
    let found = null;
    for (const b of goals()) for (const [hx, hy] of holes) {
      const dx = hx * 0.985 - b.x, dy = hy * 0.985 - b.y, far = Math.hypot(dx, dy), gx = b.x - dx / far * r * 2, gy = b.y - dy / far * r * 2, cx = gx - x0, cy = gy - y0, near = Math.hypot(cx, cy) || 1, cut = (cx * dx + cy * dy) / near / far;
      if (cut < 0.18 || Math.abs(gx) > L / 2 - r || Math.abs(gy) > H / 2 - r || (!hx && Math.abs(dy) < Math.abs(dx) * 0.7) || !clear(b.x, b.y, hx, hy, [b, cue]) || !clear(x0, y0, gx, gy, [b, cue])) continue;
      const worth = cut * 1.6 - far / L - near / L * 0.6; if (!found || worth > found.worth) found = { worth, a: Math.atan2(cy, cx), power: clamp(Math.sqrt(2 * L * 0.42 * (far / cut ** 2 + near)) * 1.22, L * 0.6, L * 1.9) };
    }
    return found;
  }
  function think() {
    if (opening) return { a: Math.atan2(between(-0.3, 0.3) * r, 1), power: L * 2.9 };
    const miss = mine ? (Math.random() + Math.random() + Math.random() - 1.5) * Math.max(0.025, 0.11 - wins * 0.014) : 0, found = look(); if (found) return { ...found, a: found.a + miss };      // the fox begins easy, and aims better after every game that the person has won
    const all = goals(), open = all.filter((b) => clear(cue.x, cue.y, b.x, b.y, [b, cue])), b = any(open.length ? open : all); return { a: Math.atan2(b.y - cue.y, b.x - cue.x) + between(-0.03, 0.03), power: L * 1.3 };
  }
  const free = (x, y) => Math.abs(x) <= L / 2 - r && Math.abs(y) <= H / 2 - r && balls.every((b) => b === cue || Math.hypot(b.x - x, b.y - y) > r * 2.05);
  const put = (x, y) => { cue.x = x; cue.y = y; };
  /** The nearest free place: along rings around it. */
  function near(x, y) { x = clamp(x, -L / 2 + r, L / 2 - r); y = clamp(y, -H / 2 + r, H / 2 - r); for (let d = 0; d < L; d += r * 0.7) for (let k = 0; k < 16; k++) { const a = k * Math.PI / 8, p = [x + Math.cos(a) * d, y + Math.sin(a) * d]; if (free(...p)) return p; } return [x, y]; }
  /** All balls lie still again: what did the shot mean? */
  function settle() {
    const said = judge(watch), was = turn; watch = null; opening = false;
    if (said.rack) { rack(); tell("The black one fell first: once more"); return; }
    if (!kinds[0] && said.kinds[0]) tell(`You play the ${said.kinds[0] === "full" ? "full ones" : "striped ones"}`, GOLD); kinds = said.kinds; if (said.foul) tell(said.foul, "#eeb59a");
    if (said.won >= 0) { won = said.won; done = 0.01; if (won === 0) { wins++; best = record.offer(wins); sfx.party(); for (let k = 0; k < 4; k++) bits.add(between(-0.3, 0.3) * L, 0, PAINT[k], 16, tall * 0.7); } else { wins = 0; sfx.thud(0.5); } return; }
    if (!said.again) turn = 1 - was; hand = Boolean(said.foul); wait = turn ? -0.7 : 0;
  }
  function own() { mine = true; starts = 1 - starts; turn = starts; note = null; rack(); if (turn) wait = -1; }
  const still = () => !balls.some((b) => b.vx || b.vy), yours = () => mine && !turn && !shot && !watch && !done && still();
  /** Where a white ball that goes this way touches something first: how far, and which ball. */
  function ray(a) {
    const c = Math.cos(a), s = Math.sin(a); let far = Math.min(c ? ((c > 0 ? 1 : -1) * (L / 2 - r) - cue.x) / c : 1e9, s ? ((s > 0 ? 1 : -1) * (H / 2 - r) - cue.y) / s : 1e9), hit = null;
    for (const b of balls) if (b !== cue) { const dx = b.x - cue.x, dy = b.y - cue.y, t = dx * c + dy * s, d = Math.abs(dx * s - dy * c); if (t > 0 && d < r * 2) { const at = t - Math.sqrt(4 * r * r - d * d); if (at < far) { far = Math.max(0, at); hit = b; } } }
    return [far, hit];
  }
  function strike(a, power) { cue.vx = Math.cos(a) * power; cue.vy = Math.sin(a) * power; sfx.clack(0.5); shots++; if (mine) watch = { who: turn, kinds, rest: kinds[turn] ? left(turn) : 0, first: 0, potted: [], white: false, opening }; else opening = false; }
  function fall(b, [x, y]) {
    b.gone = true; b.vx = b.vy = 0; bits.add(x, y, b.cue ? "#fff" : PAINT[(b.n - 1) % 8], 16, tall * 0.4); sfx.thud(0.45); if (!b.cue) sfx.chime(16 - balls.length, 0.3, 0.05); if (watch) { if (b.cue) watch.white = true; else watch.potted.push(b.n); }
  }
  function move(h) {
    for (const b of balls) {
      if (b.gone) continue; const v = Math.hypot(b.vx, b.vy); if (v < L * 0.008) b.vx = b.vy = 0; else { const k = Math.max(0, v - (L * 0.42 + v * 0.12) * h) / v; b.vx *= k; b.vy *= k; }
      b.x += b.vx * h; b.y += b.vy * h; b.roll = (b.roll || 0) + v * h / r; const pocket = holes.find(([x, y]) => Math.hypot(b.x - x, b.y - y) < hole); if (pocket) { fall(b, pocket); continue; }
      const open = holes.some(([x, y]) => Math.hypot(b.x - x, b.y - y) < hole * 1.45);
      if (!open && Math.abs(b.x) > L / 2 - r) { b.x = Math.sign(b.x) * (L / 2 - r); b.vx *= -0.8; sfx.tock(0, Math.min(0.25, v / L * 0.2)); } if (!open && Math.abs(b.y) > H / 2 - r) { b.y = Math.sign(b.y) * (H / 2 - r); b.vy *= -0.8; sfx.tock(0, Math.min(0.25, v / L * 0.2)); }
      if (Math.abs(b.x) > L * 0.55 || Math.abs(b.y) > H * 0.6) fall(b, [b.x, b.y]);
    }
    for (let i = 0; i < balls.length; i++) for (let k = i + 1; k < balls.length; k++) {
      const a = balls[i], b = balls[k]; if (a.gone || b.gone) continue; const dx = b.x - a.x, dy = b.y - a.y, far = Math.hypot(dx, dy); if (far >= r * 2 || !far) continue; if (a === cue && watch && !watch.first) watch.first = b.n;
      const nx = dx / far, ny = dy / far, o = r - far / 2, hit = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny; a.x -= nx * o; a.y -= ny * o; b.x += nx * o; b.y += ny * o; if (hit < 0) { const j = hit * 0.97; a.vx += nx * j; a.vy += ny * j; b.vx -= nx * j; b.vy -= ny * j; sfx.clack(Math.min(0.6, -hit / L * 0.5)); }
    }
  }
  function paintBall(pen, x, y, n, roll = 0, size = r) {
    ball(pen, x, y, size, !n || n > 8 ? IVORY : PAINT[n - 1]); if (!n) return;
    if (n > 8) { pen.save(); pen.beginPath(); pen.arc(x, y, size, 0, 7); pen.clip(); pen.translate(x, y); pen.rotate(roll * 0.3); pen.fillStyle = PAINT[n - 9]; pen.fillRect(-size, -size * 0.5, size * 2, size); pen.rotate(-roll * 0.3); pen.drawImage(light(), -size, -size, size * 2, size * 2); pen.restore(); }
    const s = Math.sin(roll) * size * 0.22; pen.fillStyle = IVORY; disc(pen, x + s, y + s * 0.5, size * 0.4); if (size > 8) { pen.fillStyle = "#25231f"; pen.font = `700 ${size * 0.52}px ${SERIF}`; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillText(String(n), x + s, y + s * 0.5 + size * 0.03); }
  }
  function stick(pen, a, back) {
    const c = Math.cos(a), s = Math.sin(a); pen.lineCap = "round";
    for (const [from, to, wide, colour] of [[0, L * 0.4, r * 0.55, "#caa06a"], [L * 0.24, L * 0.4, r * 0.75, "#5a2f1c"], [0, r * 0.5, r * 0.5, "#4a9be0"]]) { pen.strokeStyle = colour; pen.lineWidth = wide; pen.beginPath(); pen.moveTo(cue.x - c * (back + from), cue.y - s * (back + from)); pen.lineTo(cue.x - c * (back + to), cue.y - s * (back + to)); pen.stroke(); }
  }
  /** The names on the upper rail, each with the balls that are still to do. */
  function names(pen) {
    const y = -H / 2 - edge * 0.56, size = Math.max(10, r * 1.5);
    for (const who of [0, 1]) {
      const side = who ? 1 : -1, x = side * (L / 2 - r * 3.4), on = !done && turn === who; if (who) face(pen, "Fox", x, y, r * 1.35, on ? 0.7 : 0); pen.font = `700 ${size}px ${SERIF}`; pen.textAlign = who ? "right" : "left"; pen.textBaseline = "middle"; pen.fillStyle = on ? "#ffe3a3" : "rgb(243 236 220 / .6)"; pen.fillText(WHO[who], x - side * r * (who ? 1.9 : -0.6), y + 1); if (!kinds[who]) continue;
      const list = balls.filter((b) => b.n && kindOf(b.n) === kinds[who]).map((b) => b.n).sort((a, b) => a - b); (list.length ? list : [8]).forEach((n, k) => paintBall(pen, x - side * (r * (who ? 5.8 : 3.4) + k * r * 1.95), y, n, 0, r * 0.86));
    }
  }
  return {
    now: () => ({ mine, turn, kinds, hand, won, wins, yours: yours(), opening, shots, over: done, at: [cue.x, cue.y], balls: balls.filter((b) => b.n).map((b) => [b.n, b.x, b.y]), good: goals().map((b) => b.n), size: [L, H, r], note: note?.text || "", best: still() && !done ? look() : null }),
    frame(pen, dt, { mouse }) {
      if (note && (note.life -= dt) < 0) note = null; if (mouse) last = mouse;
      if (watch && still()) settle();
      const moving = !still(); if (!moving && !shot && !done && !watch && (!mine || turn)) {
        wait += dt; if (hand && wait > -0.3) { let good = null; for (let k = 0; k < 50; k++) { const p = [between(-0.48, 0.48) * L, between(-0.46, 0.46) * H]; if (!free(...p)) continue; const f = look(...p); if (f && (!good || f.worth > good.worth)) good = { ...f, p }; } put(...(good?.p || near(-L * 0.25, 0))); hand = false; sfx.tick(1, 0.2); }
        if (wait > 0.25) { shot = { ...think(), t: 0, pull: 7 }; wait = 0; }
      }
      if (hand && yours() && last) put(...near(last.x, last.y));
      if (pull) { if (!yours()) pull = null; else { if (mouse) pull.f = clamp(((pull.x - mouse.x) * Math.cos(pull.a) + (pull.y - mouse.y) * Math.sin(pull.a)) / (L * 0.26), 0, 1); if (mouse && !mouse.down) { if (pull.f > 0.03) shot = { a: pull.a, power: L * (0.22 + 2.7 * pull.f ** 1.25), t: 0.75, pull: pull.f * 14 }; pull = null; } } }
      if (shot) { shot.t += dt * 1.7; if (shot.t >= 1) { strike(shot.a, shot.power); shot = null; } }
      if (moving || cue.vx || cue.vy) for (let q = 0; q < 6; q++) move(dt / 6);
      if (balls.some((b) => b.gone)) { if (cue.gone) { cue.gone = false; put(...near(-L * 0.25, 0)); } balls = balls.filter((b) => !b.gone); }
      if (!mine) { if (balls.length === 1 && !done) { done = 0.01; sfx.party(); } if ((done && done > 2.4) || shots > 70) rack(); } if (done) done += dt;
      // ------------------------------------------------ the picture
      pen.fillStyle = "#0004"; pen.beginPath(); pen.roundRect(-L / 2 - edge, -H / 2 - edge + r * 0.5, L + edge * 2, H + edge * 2, edge); pen.fill(); const wood = pen.createLinearGradient(0, -H / 2 - edge, 0, H / 2 + edge); wood.addColorStop(0, "#81502f"); wood.addColorStop(1, "#5d3720"); pen.fillStyle = wood; pen.beginPath(); pen.roundRect(-L / 2 - edge, -H / 2 - edge, L + edge * 2, H + edge * 2, edge); pen.fill();
      pen.fillStyle = "#235f47"; pen.fillRect(-L / 2 - r * 0.7, -H / 2 - r * 0.7, L + r * 1.4, H + r * 1.4); const felt = pen.createRadialGradient(0, -H * 0.1, 0, 0, 0, L * 0.6); felt.addColorStop(0, "#3c9671"); felt.addColorStop(1, "#2b7757"); pen.fillStyle = felt; pen.fillRect(-L / 2, -H / 2, L, H); pen.fillStyle = "#12110f"; for (const [x, y] of holes) disc(pen, x, y, hole * 0.98);
      if (mine) names(pen);
      const goodOnes = yours() && kinds[0] ? goals() : []; pen.strokeStyle = "rgb(255 240 200 / .5)"; pen.lineWidth = Math.max(1, r * 0.13); for (const b of goodOnes) { pen.beginPath(); pen.arc(b.x, b.y, r * 1.28, 0, 7); pen.stroke(); }
      pen.fillStyle = "#00000038"; for (const b of balls) disc(pen, b.x + r * 0.25, b.y + r * 0.4, r); for (const b of balls) paintBall(pen, b.x, b.y, b.n, b.roll);
      if (hand && yours()) { pen.strokeStyle = GOLD; pen.lineWidth = 2; pen.beginPath(); pen.arc(cue.x, cue.y, r * 1.7, 0, 7); pen.stroke(); }
      const aim = shot ? shot.a : pull ? pull.a : yours() && !hand && last && Math.hypot(last.x - cue.x, last.y - cue.y) > r ? Math.atan2(last.y - cue.y, last.x - cue.x) : null;
      if (aim !== null) {
        const c = Math.cos(aim), s = Math.sin(aim), [far, hit] = ray(aim), gx = cue.x + c * far, gy = cue.y + s * far; pen.setLineDash([4, 6]); pen.strokeStyle = "#ffffff80"; pen.lineWidth = 1.5; pen.beginPath(); pen.moveTo(cue.x + c * r * 1.4, cue.y + s * r * 1.4); pen.lineTo(gx, gy); pen.stroke(); pen.setLineDash([]);
        if (mine && !turn) { pen.beginPath(); pen.arc(gx, gy, r, 0, 7); pen.stroke(); if (hit) { const ax = (hit.x - gx) / (r * 2), ay = (hit.y - gy) / (r * 2), wrong = kinds[0] && !goals().includes(hit); pen.strokeStyle = wrong ? "#ff9f86" : "#fff2c8"; pen.lineWidth = 2; pen.beginPath(); pen.moveTo(hit.x + ax * r * 1.2, hit.y + ay * r * 1.2); pen.lineTo(hit.x + ax * r * 5, hit.y + ay * r * 5); pen.stroke(); } }
        stick(pen, aim, r * 1.5 + (shot ? (shot.t < 0.75 ? Math.sin(shot.t / 0.75 * 1.57) : (1 - shot.t) / 0.25) * r * shot.pull : pull ? pull.f * r * 14 : 0));
      }
      bits.draw(pen, dt); const low = H / 2 + edge * 0.56, small = Math.max(10.5, r * 1.35), say = (text) => { pen.font = `600 ${small}px ${SERIF}`; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillStyle = "rgb(243 236 220 / .85)"; pen.fillText(text, L * 0.25, low); };
      if (!mine) say("Click to play against the fox"); else if (yours()) say(hand ? "Put the white ball anywhere" : pull ? "Let go to shoot" : "Point, hold, pull back, let go"); else if (turn && !done) say("The fox's turn"); if (mine && record.best) { pen.textAlign = "center"; pen.fillStyle = "rgb(243 236 220 / .55)"; pen.fillText(`Best: ${record.best} in a row`, -L * 0.25, low); }
      if (mine && done) banner(pen, won ? "The fox wins. Click to play again" : best ? `You win. ${wins} in a row, your best. Click for the next` : wins > 1 ? `You win. ${wins} in a row. Click for the next` : "You win. Click for the next", 0, 0, z * 1.15, won ? CREAM : GOLD); else if (note) { pen.globalAlpha = Math.min(1, note.life * 2.5); banner(pen, note.text, 0, -H * 0.36, z, note.colour); pen.globalAlpha = 1; }
    },
    poke(x, y) {
      last = { x, y }; if (!mine) { own(); return; } if (done) { if (done > 0.8) own(); return; } if (!yours()) return;
      if (hand) { put(...near(x, y)); hand = false; sfx.tick(1, 0.2); return; }
      pull = { x, y, a: Math.atan2(y - cue.y, x - cue.x), f: 0 };
    },
    /** The right button takes a shot back that has not been let go. */
    second() { pull = null; },
  };
}
