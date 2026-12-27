// @about Bounce: 2D bouncing-ball simulations to watch. Rings with gates, arenas, weapons, trails and sparks. No other library needed.
// Everything is plain data: change ball.vx, ring.spin or weapon.damage whenever you like. All angles are in radians, speeds in pixels a second.
(function (root) {
  "use strict";
  const TAU = Math.PI * 2, STEP = 1 / 240;
  const wrap = (a) => { a = (a + Math.PI) % TAU; return (a < 0 ? a + TAU : a) - Math.PI; };

  // Numbers that look random but are the same for the same seed, so a good run can be shown again.
  function randomFrom(seed) {
    let s = seed >>> 0;
    return () => { s = (s + 0x6d2b79f5) >>> 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }

  // The point of a line piece that is closest to (x, y).
  function closest(x, y, a) {
    const dx = a.x2 - a.x1, dy = a.y2 - a.y1, long = dx * dx + dy * dy;
    const t = long ? Math.max(0, Math.min(1, ((x - a.x1) * dx + (y - a.y1) * dy) / long)) : 0;
    return { x: a.x1 + dx * t, y: a.y1 + dy * t };
  }

  // Do two line pieces cross?
  function cross(a, b) {
    const side = (l, x, y) => (l.x2 - l.x1) * (y - l.y1) - (l.y2 - l.y1) * (x - l.x1);
    return side(a, b.x1, b.y1) * side(a, b.x2, b.y2) < 0 && side(b, a.x1, a.y1) * side(b, a.x2, a.y2) < 0;
  }

  class World {
    constructor(options = {}) {
      Object.assign(this, { width: 720, height: 720, gravity: 0, bounce: 1, background: "#0b0d17", trails: true, sparks: true, seed: 1, maxSpeed: 1600, camera: { x: 0, y: 0 } }, options);
      this.balls = []; this.rings = []; this.walls = []; this.particles = [];
      this.time = 0; this.left = 0; this.listeners = {}; this.nextId = 1;
      this.random = randomFrom(this.seed);
      this.looks = randomFrom(this.seed + 99);       // sparks have their own numbers, so switching them off changes nothing else
    }

    // Calls run(...) when something happens: "hit" (ball, ball), "wall" (ball, wall), "ring" (ball, ring), "escape" (ball, ring), "strike" (owner, target, damage), "clash" (owner, owner), "out" (ball, by),
    // and for your own rules and pictures: "tick" (seconds) in every tiny step, "draw" (ctx) behind the balls
    on(name, run) { (this.listeners[name] ||= []).push(run); return this; }
    tell(name, ...what) { for (const run of this.listeners[name] || []) run(...what); }

    addBall(options = {}) {
      const ball = { id: this.nextId++, x: this.width / 2, y: this.height / 2, vx: 0, vy: 0, radius: 14, color: "#ffd166", name: "", mass: 0, speed: 0, health: 0, weapon: null, trail: [], flash: 0, age: 0, ...options };
      ball.mass ||= ball.radius * ball.radius;
      ball.fullHealth = ball.health;
      if (ball.weapon) ball.weapon = { kind: "sword", angle: 0, spin: 4, length: 46, width: 7, damage: 5, push: 180, color: "#e8ecff", rest: 0, every: 0, wait: 0, shotSpeed: 420, ...ball.weapon };
      this.balls.push(ball);
      return ball;
    }

    // A ring with an opening. gap is how wide the opening is, angle where its middle points, spin how fast it turns.
    addRing(options = {}) {
      const ring = { id: this.nextId++, x: this.width / 2, y: this.height / 2, radius: 250, thickness: 8, gap: 0.6, angle: -Math.PI / 2, spin: 0.8, color: "#4cc9f0", flash: 0, inside: new Set(), ...options };
      if (ring.radius > Math.max(this.width, this.height) / 2 && !this.told) { this.told = true; console.warn(`Bounce: a ring with radius ${ring.radius} does not fit in a world of ${this.width} by ${this.height}, so a part of it cannot be seen. Make the rings smaller.`); }
      this.rings.push(ring);
      return ring;
    }

    addWall(x1, y1, x2, y2, options = {}) {
      const wall = { id: this.nextId++, x1, y1, x2, y2, thickness: 6, color: "#8d99ae", flash: 0, ...options };
      this.walls.push(wall);
      return wall;
    }

    // A round post that never moves. With spin, a wall turns around its middle like a propeller: addWall(x1, y1, x2, y2, { spin: 2 }).
    addPeg(x, y, radius = 8, options = {}) { return this.addWall(x, y, x, y, { thickness: radius * 2, peg: true, ...options }); }

    // Four walls around a rectangle.
    addBox(left, top, right, bottom, options = {}) {
      return [[left, top, right, top], [right, top, right, bottom], [right, bottom, left, bottom], [left, bottom, left, top]].map((w) => this.addWall(...w, options));
    }

    remove(thing) {
      for (const list of [this.balls, this.rings, this.walls]) { const i = list.indexOf(thing); if (i >= 0) list.splice(i, 1); }
      for (const ring of this.rings) ring.inside.delete(thing);
    }

    burst(x, y, color, number = 14, speed = 220) {
      if (!this.sparks) return;
      for (let i = 0; i < number && this.particles.length < 500; i++) {
        const a = this.looks() * TAU, v = speed * (0.3 + this.looks());
        this.particles.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 0.35 + this.looks() * 0.5, size: 1.5 + this.looks() * 2.5, color });
      }
    }

    // A ring that breaks into sparks and is gone.
    shatter(ring) {
      for (let i = 0; i < 48; i++) { const a = (i / 48) * TAU; this.burst(ring.x + Math.cos(a) * ring.radius, ring.y + Math.sin(a) * ring.radius, ring.color, 2, 160); }
      this.remove(ring);
    }

    // Moves time on. Always works in the same tiny steps, so nothing slips through a wall and a run can be repeated exactly.
    step(seconds) {
      this.left += Math.min(seconds, 60);              // run() keeps its own steps small
      while (this.left >= STEP - 1e-9) { this.left -= STEP; this.tick(STEP); }
    }

    tick(dt) {
      this.time += dt;
      for (const ring of this.rings) { ring.angle = wrap(ring.angle + ring.spin * dt); ring.flash = Math.max(0, ring.flash - dt * 4); }
      for (const wall of this.walls) {
        wall.flash = Math.max(0, wall.flash - dt * 4);
        if (!wall.spin) continue;
        const mx = (wall.x1 + wall.x2) / 2, my = (wall.y1 + wall.y2) / 2, c = Math.cos(wall.spin * dt), s = Math.sin(wall.spin * dt), dx = wall.x2 - mx, dy = wall.y2 - my;
        wall.x2 = mx + dx * c - dy * s; wall.y2 = my + dx * s + dy * c; wall.x1 = 2 * mx - wall.x2; wall.y1 = 2 * my - wall.y2;
      }
      for (const b of [...this.balls]) {
        b.age += dt; b.flash = Math.max(0, b.flash - dt * 4);
        if (b.life && b.age > b.life) { this.remove(b); continue; }
        const vy = b.vy;
        b.vy += (b.floats ? 0 : this.gravity) * dt;
        if (b.speed) {                                // this ball never gets slower or faster in the long run
          const now = Math.hypot(b.vx, b.vy) || 1, want = now + (b.speed - now) * Math.min(1, dt * 3);
          b.vx *= want / now; b.vy *= want / now;
        }
        this.limit(b);
        b.x += b.vx * dt; b.y += (b.floats || b.speed ? b.vy : (vy + b.vy) / 2) * dt;
        for (const ring of [...this.rings]) this.touchRing(b, ring);
        for (const wall of this.walls) {
          const p = closest(b.x, b.y, wall), turn = wall.spin || 0;
          if (this.bounceOff(b, p, wall.thickness / 2, -(p.y - (wall.y1 + wall.y2) / 2) * turn, (p.x - (wall.x1 + wall.x2) / 2) * turn)) { wall.flash = 1; this.tell("wall", b, wall); if (b.shot) this.remove(b); }
        }
      }
      for (let i = 0; i < this.balls.length; i++) for (let j = i + 1; j < this.balls.length; j++) this.touchBalls(this.balls[i], this.balls[j]);
      this.fight(dt);
      this.tell("tick", dt);
      for (const p of this.particles) { p.life -= dt; p.x += p.vx * dt; p.y += p.vy * dt; p.vx *= 1 - 2 * dt; p.vy = p.vy * (1 - 2 * dt) + this.gravity * 0.4 * dt; }
      this.particles = this.particles.filter((p) => p.life > 0);
    }

    limit(b) {
      const now = Math.hypot(b.vx, b.vy), most = Math.min(this.maxSpeed, b.radius / STEP);      // at most its own radius in one step
      if (now > most) { b.vx *= most / now; b.vy *= most / now; }
    }

    // Pushes a ball away from a point of something solid that moves with (sx, sy). True if it really hit.
    bounceOff(b, p, half, sx, sy) {
      let nx = b.x - p.x, ny = b.y - p.y;
      const far = Math.hypot(nx, ny), deep = b.radius + half - far;
      if (deep <= 0 || !far) return false;
      nx /= far; ny /= far;
      b.x += nx * deep; b.y += ny * deep;
      const into = (b.vx - sx) * nx + (b.vy - sy) * ny;
      if (into >= 0) return false;
      const lifted = b.floats || b.speed ? 0 : -2 * this.gravity * ny * deep;                      // being pushed up out of a floor must not add energy
      const keep = Math.sqrt(Math.max(0, into * into + lifted));
      b.vx -= into * nx - keep * this.bounce * nx; b.vy -= into * ny - keep * this.bounce * ny;
      this.limit(b);
      return true;
    }

    touchRing(b, ring) {
      const dx = b.x - ring.x, dy = b.y - ring.y, far = Math.hypot(dx, dy), reach = b.radius + ring.thickness / 2;
      if (far < ring.radius) ring.inside.add(b);
      else if (far > ring.radius + reach && ring.inside.delete(b)) { this.tell("escape", b, ring); return; }
      if (Math.abs(far - ring.radius) > reach) return;
      let a = Math.atan2(dy, dx);
      const off = wrap(a - ring.angle);
      if (Math.abs(off) < ring.gap / 2) a = ring.angle + (off < 0 ? -1 : 1) * ring.gap / 2;       // in the opening only the two ends can be hit
      const p = { x: ring.x + Math.cos(a) * ring.radius, y: ring.y + Math.sin(a) * ring.radius };
      if (this.bounceOff(b, p, ring.thickness / 2, -(p.y - ring.y) * ring.spin, (p.x - ring.x) * ring.spin)) { ring.flash = 1; this.tell("ring", b, ring); if (b.shot) this.remove(b); }
    }

    touchBalls(a, b) {
      if (!a || !b || a.ghost || b.ghost) return;
      let nx = b.x - a.x, ny = b.y - a.y;
      const far = Math.hypot(nx, ny) || 0.001, deep = a.radius + b.radius - far;
      if (deep <= 0) return;
      if (a.shot || b.shot) {
        const [shot, target] = a.shot ? [a, b] : [b, a];
        if (target.shot || shot.owner === target) return;
        this.remove(shot);
        this.strike(shot.owner, target, shot.damage, shot.vx, shot.vy, shot.push);
        return;
      }
      nx /= far; ny /= far;
      const all = a.mass + b.mass, into = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny;
      a.x -= nx * deep * b.mass / all; a.y -= ny * deep * b.mass / all;
      b.x += nx * deep * a.mass / all; b.y += ny * deep * a.mass / all;
      if (into >= 0) return;
      const push = (1 + this.bounce) * into / all;
      a.vx += push * b.mass * nx; a.vy += push * b.mass * ny; b.vx -= push * a.mass * nx; b.vy -= push * a.mass * ny;
      this.limit(a); this.limit(b);
      this.tell("hit", a, b);
    }

    // Where a ball's weapon is now, as a line.
    blade(b) {
      const c = Math.cos(b.weapon.angle), s = Math.sin(b.weapon.angle);
      return { x1: b.x + c * b.radius, y1: b.y + s * b.radius, x2: b.x + c * (b.radius + b.weapon.length), y2: b.y + s * (b.radius + b.weapon.length) };
    }

    fight(dt) {
      const armed = this.balls.filter((b) => b.weapon);
      for (const b of armed) {
        const w = b.weapon;
        w.angle = wrap(w.angle + w.spin * dt); w.rest = Math.max(0, w.rest - dt);
        if (w.every && (w.wait += dt) >= w.every) {
          w.wait = 0;
          const line = this.blade(b), c = Math.cos(w.angle), s = Math.sin(w.angle);
          this.addBall({ x: line.x2, y: line.y2, vx: c * w.shotSpeed, vy: s * w.shotSpeed, radius: 5, color: w.color, shot: true, floats: true, owner: b, damage: w.damage, push: w.push, life: 4 });
        }
      }
      for (let i = 0; i < armed.length; i++) for (let j = i + 1; j < armed.length; j++) {
        const a = armed[i], b = armed[j];
        if (a.weapon.every || b.weapon.every || a.weapon.rest || b.weapon.rest || !cross(this.blade(a), this.blade(b))) continue;
        for (const c of [a, b]) { c.weapon.spin *= -1; c.weapon.rest = 0.15; }
        const m = this.blade(a);
        this.burst((m.x1 + m.x2) / 2, (m.y1 + m.y2) / 2, "#ffffff", 8, 160);
        this.tell("clash", a, b);
      }
      for (const b of armed) {
        if (b.weapon.every || b.weapon.rest || !this.balls.includes(b)) continue;
        const line = this.blade(b);
        for (const target of [...this.balls]) {
          if (target === b || target.shot || !target.fullHealth) continue;
          const p = closest(target.x, target.y, line);
          if (Math.hypot(target.x - p.x, target.y - p.y) > target.radius + b.weapon.width / 2) continue;
          b.weapon.rest = 0.3; b.weapon.spin *= -1;
          this.strike(b, target, b.weapon.damage, target.x - b.x, target.y - b.y, b.weapon.push);
          break;
        }
      }
    }

    strike(owner, target, damage, dx, dy, push = 0) {
      const far = Math.hypot(dx, dy) || 1;
      target.vx += dx / far * push; target.vy += dy / far * push; target.flash = 1;
      this.limit(target);
      this.burst(target.x, target.y, target.color, 12);
      if (!target.fullHealth) return;
      target.health = Math.max(0, target.health - damage);
      this.tell("strike", owner, target, damage);
      if (target.health <= 0 && this.balls.includes(target)) { this.burst(target.x, target.y, target.color, 60, 380); this.remove(target); this.tell("out", target, owner); }
    }

    draw(ctx) {
      ctx.save();
      ctx.fillStyle = this.background; ctx.fillRect(0, 0, this.width, this.height);
      ctx.translate(-this.camera.x, -this.camera.y);
      ctx.lineCap = "round";
      this.tell("draw", ctx);
      for (const wall of this.walls) {
        if (wall.peg) { ctx.fillStyle = wall.flash > 0.5 ? "#ffffff" : wall.color; ctx.beginPath(); ctx.arc(wall.x1, wall.y1, wall.thickness / 2, 0, TAU); ctx.fill(); continue; }
        ctx.strokeStyle = wall.flash > 0.5 ? "#ffffff" : wall.color; ctx.lineWidth = wall.thickness; ctx.beginPath(); ctx.moveTo(wall.x1, wall.y1); ctx.lineTo(wall.x2, wall.y2); ctx.stroke();
      }
      for (const ring of this.rings) {
        ctx.strokeStyle = ring.color; ctx.lineWidth = ring.thickness; ctx.shadowColor = ring.color; ctx.shadowBlur = 6 + 18 * ring.flash;
        ctx.beginPath(); ctx.arc(ring.x, ring.y, ring.radius, ring.angle + ring.gap / 2, ring.angle + TAU - ring.gap / 2); ctx.stroke();
      }
      ctx.shadowBlur = 0;
      for (const b of this.balls) {
        if (this.trails) {
          b.trail.push([b.x, b.y]); if (b.trail.length > 22) b.trail.shift();
          b.trail.forEach(([x, y], i) => { const k = (i + 1) / b.trail.length; ctx.globalAlpha = k * 0.28; ctx.fillStyle = b.color; ctx.beginPath(); ctx.arc(x, y, b.radius * (0.3 + 0.7 * k), 0, TAU); ctx.fill(); });
          ctx.globalAlpha = 1;
        }
        if (b.weapon) this.drawWeapon(ctx, b);
        ctx.fillStyle = b.flash > 0.5 ? "#ffffff" : b.color; ctx.beginPath(); ctx.arc(b.x, b.y, b.radius, 0, TAU); ctx.fill();
        if (b.fullHealth) { ctx.fillStyle = "#10121c"; ctx.font = `700 ${Math.round(b.radius * 0.8)}px system-ui, sans-serif`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(Math.ceil(b.health), b.x, b.y + 1); }
      }
      for (const p of this.particles) { ctx.globalAlpha = Math.min(1, p.life * 2); ctx.fillStyle = p.color; ctx.beginPath(); ctx.arc(p.x, p.y, p.size, 0, TAU); ctx.fill(); }
      ctx.restore();
    }

    drawWeapon(ctx, b) {
      const w = b.weapon, l = w.length, t = w.width;
      ctx.save();
      ctx.translate(b.x, b.y); ctx.rotate(w.angle); ctx.translate(b.radius, 0);
      ctx.fillStyle = ctx.strokeStyle = w.color; ctx.lineWidth = Math.max(2, t * 0.45);
      ctx.beginPath();
      if (w.kind === "hammer") { ctx.fillRect(0, -t * 0.25, l - t, t * 0.5); ctx.fillRect(l - t * 1.6, -t * 1.5, t * 1.6, t * 3); }
      else if (w.kind === "spear") { ctx.fillRect(0, -t * 0.2, l - t * 2, t * 0.4); ctx.moveTo(l - t * 2.4, -t); ctx.lineTo(l, 0); ctx.lineTo(l - t * 2.4, t); ctx.fill(); }
      else if (w.kind === "bow") { ctx.arc(0, 0, l, -0.9, 0.9); ctx.lineTo(Math.cos(0.9) * l, -Math.sin(0.9) * l); ctx.stroke(); }
      else { ctx.fillStyle = "#b08968"; ctx.fillRect(0, -t * 0.4, 8, t * 0.8); ctx.fillRect(8, -t, 4, t * 2); ctx.fillStyle = w.color; ctx.moveTo(12, -t / 2); ctx.lineTo(l - t, -t / 2); ctx.lineTo(l, 0); ctx.lineTo(l - t, t / 2); ctx.lineTo(12, t / 2); ctx.fill(); }
      ctx.restore();
    }

    // Shows the world on a canvas, over and over. each(seconds) runs before every picture. Set world.paused or world.pace (2 = twice as fast).
    run(canvas, each = () => {}) {
      const sharp = this.sharp || 1.5;                // a 720 wide world makes a picture of 1080
      canvas.width = Math.round(this.width * sharp); canvas.height = Math.round(this.height * sharp);
      fit(canvas, this.width, this.height);
      const ctx = canvas.getContext("2d");
      ctx.scale(sharp, sharp);
      let before = performance.now();
      this.stopped = false;
      const frame = (now) => {
        if (this.stopped) return;
        const seconds = Math.min(0.05, (now - before) / 1000) * (this.pace ?? 1);
        before = now;
        if (!this.paused) this.step(seconds);
        this.draw(ctx);
        each(seconds, ctx);
        requestAnimationFrame(frame);
      };
      requestAnimationFrame(frame);
      return this;
    }

    stop() { this.stopped = true; }
  }

  // Shows the whole picture in the window. :where() weighs nothing, so any size in the page's own CSS wins.
  function fit(canvas, width, height) {
    canvas.dataset.bounce = `${width}x${height}`;
    if (document.getElementById("bounce-fit")) return;
    const style = document.createElement("style");
    style.id = "bounce-fit";
    style.textContent = `:where(canvas[data-bounce="${width}x${height}"]) { width: min(${width}px, 96vw, ${(80 * width / height).toFixed(2)}vh); height: auto; }`;
    document.head.prepend(style);
  }

  // A short soft note, made in code. Silent until the page has been clicked, because browsers want that, and when Bounce.muted is true.
  let audio = null, out = null, tape = null, playing = 0;
  function sound() {
    if (!audio) { audio = new AudioContext(); out = audio.createGain(); out.connect(audio.destination); }
    if (audio.state === "suspended") audio.resume();
    return audio;
  }
  function note(pitch = 440, seconds = 0.12, volume = 0.15) {
    if (Bounce.muted || playing > 12 || !(navigator.userActivation?.hasBeenActive ?? true)) return;
    sound();
    const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime;
    o.type = "triangle"; o.frequency.value = pitch;
    g.gain.setValueAtTime(volume, t); g.gain.exponentialRampToValueAtTime(0.001, t + seconds);
    o.connect(g).connect(out); o.start(t); o.stop(t + seconds);
    playing++; o.onended = () => playing--;
  }

  // Step 0, 1, 2 ... of a scale that always sounds nice.
  const scale = (step, base = 220) => base * 2 ** (Math.floor(step / 5) + [0, 2, 4, 7, 9][((step % 5) + 5) % 5] / 12);

  // Films a canvas with its sound. Call it from a click. Returns { stop }, and stop() gives the finished film as a Blob; its type says mp4 or webm.
  function record(canvas, fps = 60) {
    sound();
    tape ||= audio.createMediaStreamDestination();
    out.connect(tape);
    const stream = canvas.captureStream(fps);
    for (const track of tape.stream.getAudioTracks()) stream.addTrack(track.clone());
    const type = ["video/mp4;codecs=avc1.640033,mp4a.40.2", "video/mp4;codecs=avc1.42E01E,mp4a.40.2", "video/webm;codecs=vp9,opus", "video/webm"].find((t) => MediaRecorder.isTypeSupported(t));
    const camera = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: 10_000_000 }), parts = [];
    camera.ondataavailable = (e) => e.data.size && parts.push(e.data);
    camera.start(1000);
    return { stop: () => new Promise((done) => { camera.onstop = () => { stream.getTracks().forEach((t) => t.stop()); out.disconnect(tape); done(new Blob(parts, { type: type.split(";")[0] })); }; camera.stop(); }) };
  }

  const Bounce = { World, note, scale, record, muted: false, STEP };
  root.Bounce = Bounce;
})(typeof window === "undefined" ? globalThis : window);
