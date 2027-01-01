// @about Play: the boring half of a small 2D canvas game. Loop, keys, mouse, start and game-over screens, saved best score, sounds, sparks. No other library needed.
(function (root) {
  "use strict";
  const NAMES = { ArrowLeft: "left", ArrowRight: "right", ArrowUp: "up", ArrowDown: "down", " ": "space", Spacebar: "space", Enter: "enter", Escape: "escape", Shift: "shift" };
  const nameOf = (key) => NAMES[key] || String(key).toLowerCase();
  const WASD = { a: "left", d: "right", w: "up", s: "down" };
  const SOUNDS = {                                     // kind of wave, start and end pitch, seconds
    click: ["square", 420, 420, 0.04], coin: ["square", 880, 1320, 0.12], jump: ["square", 260, 620, 0.15], hit: ["sawtooth", 220, 60, 0.18],
    shoot: ["sawtooth", 900, 200, 0.12], win: ["triangle", 520, 1560, 0.5], lose: ["triangle", 400, 90, 0.6],
  };
  let audio = null;

  function sound(kind) {
    const [wave, from, to, long] = SOUNDS[kind] || SOUNDS.click;
    if (Play.muted) return;
    try {
      audio ||= new (root.AudioContext || root.webkitAudioContext)();
      if (audio.state === "suspended") audio.resume().catch(() => {});
      const tone = audio.createOscillator(), volume = audio.createGain(), now = audio.currentTime;
      tone.type = wave;
      tone.frequency.setValueAtTime(from, now);
      tone.frequency.exponentialRampToValueAtTime(to, now + long);
      volume.gain.setValueAtTime(0.12, now);
      volume.gain.exponentialRampToValueAtTime(0.001, now + long);
      tone.connect(volume).connect(audio.destination);
      tone.start(now);
      tone.stop(now + long);
    } catch { /* no sound on this computer: the game goes on */ }
  }

  // Things are circles { x, y, r } around their middle, or boxes { x, y, w, h } from their top left corner.
  function touch(a, b) {
    if (a.r !== undefined && b.r !== undefined) return Math.hypot(a.x - b.x, a.y - b.y) < a.r + b.r;
    if (a.r !== undefined) return touch(b, a);
    if (b.r !== undefined) return Math.hypot(b.x - Math.max(a.x, Math.min(b.x, a.x + a.w)), b.y - Math.max(a.y, Math.min(b.y, a.y + a.h))) < b.r;
    return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  }

  class Game {
    constructor(options = {}) {
      Object.assign(this, { width: 800, height: 560, title: "My game", help: "", name: "", background: "#10131f", color: "#f4f6ff", board: true, start() {}, update() {}, draw() {}, press() {}, tap() {} }, options);
      this.name ||= this.title;
      this.state = "ready";                            // ready, playing, paused, over
      this.score = 0; this.time = 0; this.won = false; this.newBest = false;
      this.held = new Set(); this.sparks = []; this.shaking = 0;
      this.mouse = { x: this.width / 2, y: this.height / 2, down: false };
      this.best = this.load("best", 0);
      this.canvas = this.ctx = null;
    }

    // ---- saving, for this game only
    load(key, otherwise = null) {
      try { const text = localStorage.getItem(`play:${this.name}:${key}`); return text === null ? otherwise : JSON.parse(text); } catch { return otherwise; }
    }
    save(key, value) { try { localStorage.setItem(`play:${this.name}:${key}`, JSON.stringify(value)); } catch { /* private window */ } }

    // ---- the course of a game
    begin() {
      this.state = "playing";
      this.score = 0; this.time = 0; this.won = false; this.newBest = false; this.sparks = []; this.shaking = 0;
      this.start(this);
    }
    end(won = false) {
      if (this.state !== "playing") return;
      this.state = "over";
      this.won = won;
      this.newBest = this.score > this.best;
      if (this.newBest) this.save("best", this.best = this.score);
      sound(won ? "win" : "lose");
    }
    pause() { this.state = this.state === "playing" ? "paused" : this.state === "paused" ? "playing" : this.state; }

    // Moves time on. The page does this by itself; a test calls step(0.1) as often as it likes.
    step(seconds) {
      for (let left = Math.min(seconds, 60); left > 1e-9 && this.state === "playing"; left -= 1 / 60) {
        const dt = Math.min(left, 1 / 60);
        this.time += dt;
        this.update(this, dt);
        for (const s of this.sparks) { s.x += s.vx * dt; s.y += s.vy * dt; s.vy += 500 * dt; s.life -= dt; }
        this.sparks = this.sparks.filter((s) => s.life > 0);
        this.shaking = Math.max(0, this.shaking - dt * 30);
      }
    }

    // ---- input
    key(name) { return this.held.has(name) || Object.entries(WASD).some(([k, n]) => n === name && this.held.has(k)); }
    keyDown(key, again = false) {
      const name = nameOf(key);
      this.held.add(name);
      if (again) return;
      if (name === "m") Play.muted = !Play.muted;
      else if (name === "p" || name === "escape") this.pause();
      else if (this.state === "ready" || this.state === "over") { if (name === "space" || name === "enter") { this.begin(); sound("click"); } }
      else if (this.state === "playing") this.press(this, WASD[name] || name);
    }
    point(x, y) {
      this.mouse.x = x; this.mouse.y = y;
      if (this.state === "playing") this.tap(this, x, y);
      else if (this.state === "paused") this.pause();
      else if (this.state === "ready" || performance.now() - (this.endedAt || 0) > 500) { this.begin(); sound("click"); }      // not by accident, right after losing
    }

    // ---- things to show
    burst(x, y, color = "#ffd166", number = 16) {
      for (let i = 0; i < number; i++) { const a = Math.random() * 7, v = 60 + Math.random() * 220; this.sparks.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 80, life: 0.3 + Math.random() * 0.5, color }); }
    }
    shake(size = 10) { this.shaking = Math.max(this.shaking, size); }
    text(words, x, y, size = 24, color = this.color, align = "center") {
      this.ctx.font = `600 ${size}px system-ui, sans-serif`; this.ctx.textAlign = align; this.ctx.textBaseline = "middle"; this.ctx.fillStyle = color;
      this.ctx.fillText(words, x, y);
    }
    paint() {
      const c = this.ctx, w = this.width, h = this.height;
      c.save();
      c.fillStyle = this.background;
      c.fillRect(0, 0, w, h);
      if (this.shaking) c.translate((Math.random() - 0.5) * this.shaking, (Math.random() - 0.5) * this.shaking);
      if (this.state !== "ready") {
        c.save(); this.draw(this, c); c.restore();
        for (const s of this.sparks) { c.globalAlpha = Math.min(1, s.life * 3); c.fillStyle = s.color; c.fillRect(s.x - 2, s.y - 2, 4, 4); }
        c.globalAlpha = 1;
        if (this.board) this.text(`Score ${this.score}`, 16, 24, 20, this.color, "left");      // board: false when the page shows its own
        if (this.board) this.text(`Best ${Math.max(this.best, this.score)}`, w - 16, 24, 20, this.color, "right");
      }
      if (this.state !== "playing") {
        c.fillStyle = "rgba(8, 10, 20, 0.72)";
        c.fillRect(-20, -20, w + 40, h + 40);
        const over = this.state === "over";
        this.text(over ? (this.won ? "You win!" : "Game over") : this.state === "paused" ? "Paused" : this.title, w / 2, h * 0.36, 52);
        this.text(over ? `Score ${this.score}${this.newBest ? "   New best!" : `   Best ${this.best}`}` : this.help, w / 2, h * 0.5, 22);
        this.text(this.state === "paused" ? "Press P to go on" : `Press Space or click to ${over ? "play again" : "start"}`, w / 2, h * 0.62, 20, "#ffd166");
        if (!over) this.text("P: pause   M: sound on or off", w / 2, h * 0.7, 15, "#9aa3c0");
      }
      c.restore();
    }

    // Shows the game on a canvas and starts listening. Without a canvas, one is added to the page.
    run(canvas) {
      if (document.readyState === "loading" && !(typeof canvas === "string" ? document.querySelector(canvas) : canvas)) {      // the script stands above the canvas
        document.addEventListener("DOMContentLoaded", () => this.run(canvas), { once: true });
        return this;
      }
      Play.last = this;                                // so that a finished game can be played by the app
      this.canvas = (typeof canvas === "string" ? document.querySelector(canvas) : canvas) || document.body.appendChild(document.createElement("canvas"));
      const sharp = Math.min(2, root.devicePixelRatio || 1);
      this.canvas.width = this.width * sharp; this.canvas.height = this.height * sharp;
      Object.assign(this.canvas.style, { width: `min(${this.width}px, 100%, ${(85 * this.width / this.height).toFixed(2)}vh)`, aspectRatio: `${this.width} / ${this.height}`, height: "auto", touchAction: "none" });
      this.ctx = this.canvas.getContext("2d");
      this.ctx.scale(sharp, sharp);
      const place = (e) => { const box = this.canvas.getBoundingClientRect(); return [((e.clientX - box.left) / box.width) * this.width, ((e.clientY - box.top) / box.height) * this.height]; };
      const typing = (e) => /^(INPUT|TEXTAREA|SELECT)$/.test(e.target?.tagName || "");
      document.addEventListener("keydown", (e) => { if (typing(e)) return; if (/^(Arrow| $)/.test(e.key)) e.preventDefault(); this.keyDown(e.key, e.repeat); });
      document.addEventListener("keyup", (e) => this.held.delete(nameOf(e.key)));
      root.addEventListener("blur", () => { this.held.clear(); this.mouse.down = false; if (this.state === "playing") this.pause(); });
      this.canvas.addEventListener("pointermove", (e) => { [this.mouse.x, this.mouse.y] = place(e); });
      this.canvas.addEventListener("pointerdown", (e) => { this.mouse.down = true; this.point(...place(e)); });
      root.addEventListener("pointerup", () => { this.mouse.down = false; });
      let last = performance.now(), was = this.state;
      const frame = (now) => {
        this.step(Math.min(0.25, (now - last) / 1000));
        last = now;
        if (this.state === "over" && was !== "over") this.endedAt = now;
        was = this.state;
        this.paint();
        requestAnimationFrame(frame);
      };
      this.paint();
      requestAnimationFrame(frame);
      return this;
    }
  }

  const Play = root.Play = {
    Game, touch, sound, muted: false, last: null,
    random: (from, to) => from + Math.random() * (to - from),                      // any number
    whole: (from, to) => Math.floor(from + Math.random() * (to - from + 1)),       // a whole number, both ends included
    pick: (list) => list[Math.floor(Math.random() * list.length)],
    shuffle: (list) => { const l = [...list]; for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; } return l; },
    clamp: (value, low, high) => Math.max(low, Math.min(high, value)),
  };
})(typeof window === "undefined" ? globalThis : window);
