// A tiny test framework that the harness adds to a page. Tests are plain scripts:
//   test("snake grows", () => { assertEqual(snake.length, 4); });
(() => {
  const browser = new Set(Object.getOwnPropertyNames(window)), tests = [];
  let opened = null;                                  // the page after reopen()
  try { localStorage.clear(); } catch { /* not allowed here */ }      // what another test file stored
  const show = (v) => { try { return typeof v === "string" ? JSON.stringify(v) : (JSON.stringify(v) ?? String(v)); } catch { return String(v); } };
  const same = (a, b) => {
    if (Object.is(a, b)) return true;
    // MEASURED: link.href was compared with "lib/look.css", but a browser answers with the whole address, so no code could pass
    if (typeof a === "string" && typeof b === "string" && b && a.startsWith(`${location.origin}/`) && !/^[a-z]+:/i.test(b)) return a.slice(location.origin.length + 1) === b.replace(/^\.?\//, "");
    if (Number.isFinite(a) && Number.isFinite(b)) return Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));      // 379.99999999999955 is 380: adding up fractions is never exact
    if (typeof a !== "object" || typeof b !== "object" || !a || !b) return false;
    if (Array.isArray(a) !== Array.isArray(b)) return false;
    const set = (v) => Object.prototype.toString.call(v) === "[object Set]";      // also one of a page that was opened again
    if (set(a) && set(b)) return a.size === b.size && [...a].every((x) => b.has(x));
    const ka = Object.keys(a), kb = Object.keys(b);
    return ka.length === kb.length && ka.every((k) => Object.hasOwn(b, k) && same(a[k], b[k]));
  };
  const fail = (message) => { throw new Error(message); };
  // Checks of values do not stop the test: the ones after it run too, and all their real values are reported. Whoever has to find the mistake then need not work them out.
  let wrong = [], right = 0, stopped = new Set();
  // MEASURED: an email field without novalidate cost 15 minutes. The browser stopped the form itself, the code never ran, and the text of the test before was still there.
  const watch = (page) => page.addEventListener("invalid", (e) => { const f = e.target; stopped.add(`${f.id ? "#" + f.id : f.name ? `[name=${f.name}]` : f.localName} ("${f.validationMessage}")`); }, true);
  const line = (error) => /([\w.-]+\.js):(\d+)/.exec((error && error.stack || "").replace(/framework\.js:\d+/g, ""));
  // MEASURED: a small model called Number.isInfinity and wrote the same again three times. So the error says what there is instead.
  const invented = (text) => {
    const [, thing, name] = /^(?:window\.)?([A-Z]\w*|console|document|window|localStorage)\.(\w+) is not a function/.exec(text) || []; if (!thing || !browser.has(thing) && thing !== "window" || name in Object(window[thing])) return "";
    const all = new Set(); for (let o = window[thing]; o && o !== Object.prototype && o !== Function.prototype; o = Object.getPrototypeOf(o)) for (const n of Object.getOwnPropertyNames(o)) try { if (typeof window[thing][n] === "function") all.add(n); } catch { /* cannot be read */ }
    const pairs = (w) => new Set([...w.toLowerCase()].slice(1).map((c, i) => w[i].toLowerCase() + c)), mine = pairs(name), like = (n) => { const other = pairs(n); return [...mine].filter((p) => other.has(p)).length * 2 / (mine.size + other.size || 1); };
    const near = [...all].map((n) => [like(n), n]).filter(([v]) => v > 0.3).sort((a, b) => b[0] - a[0]).slice(0, 4).map(([, n]) => `${thing}.${n}`);
    return `. There is no ${thing}.${name} in JavaScript${near.length ? `. There is ${near.join(", ")}` : ""}`;
  };
  const check = (good, message) => { if (good) right += 1; else if (wrong.length < 6) wrong.push(new Error(message())); };
  const CODES = { " ": "Space", Enter: "Enter", Escape: "Escape", ArrowUp: "ArrowUp", ArrowDown: "ArrowDown", ArrowLeft: "ArrowLeft", ArrowRight: "ArrowRight" };
  const NUMBERS = { " ": 32, Enter: 13, Escape: 27, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40 };
  // A key goes down now, and the answer lets it go. FOUND by a real job: both came in the same instant, so a game that moves in each frame while a key is down never saw it,
  // no code could pass, and 24 minutes went into that. So a page that listens for the end of a key gets it a few frames later, when the next key comes, or at the end of the test.
  const press = (key) => {
    const { document, KeyboardEvent } = opened || window;
    const options = { key, code: CODES[key] || (/^[a-z]$/i.test(key) ? "Key" + key.toUpperCase() : key), keyCode: NUMBERS[key] || key.toUpperCase().charCodeAt(0), bubbles: true, cancelable: true };
    const target = document.activeElement && document.activeElement !== document.body ? document.activeElement : document.body;
    target.dispatchEvent(new KeyboardEvent("keydown", options));
    return () => { (target.isConnected ? target : document.body).dispatchEvent(new KeyboardEvent("keyup", options)); };
  };
  let held = null, ends = false;
  const release = () => { const up = held; held = null; if (up) up(); };
  const listen = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (kind, ...rest) { if (kind === "keyup" && (!this || this === window || this === document || this === document.body)) ends = true; return listen.call(this ?? window, kind, ...rest); };
  const holds = () => ends || window.onkeyup || document.onkeyup || document.body.onkeyup;
  // FOUND twice: a test gave click() the element itself and not its name, and the judge was asked three times
  const element = (which) => { if (which && which.nodeType === 1) return which; const found = (opened || window).document.querySelector(which); if (!found) fail(`nothing on the page matches ${which}`); return found; };
  // Touch and pointer events as a browser sends them: all to the element where the finger came down. False if the page wants no click afterwards
  const finger = (start, way) => {
    const view = opened || window, centre = (e) => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; };
    let click = true, at = centre(start);
    const send = (kind, pointer) => {
      const [clientX, clientY] = at, last = kind === "end", options = { bubbles: true, cancelable: true, composed: true, view };
      start.dispatchEvent(new view.PointerEvent("pointer" + pointer, { ...options, clientX, clientY, pointerId: 2, pointerType: "touch", isPrimary: true, buttons: last ? 0 : 1 }));
      const one = new view.Touch({ identifier: 1, target: start, clientX, clientY, pageX: clientX + view.scrollX, pageY: clientY + view.scrollY, screenX: clientX, screenY: clientY });
      if (!start.dispatchEvent(new view.TouchEvent("touch" + kind, { ...options, touches: last ? [] : [one], targetTouches: last ? [] : [one], changedTouches: [one] })) && kind !== "move") click = false;
    };
    send("start", "down");
    if (way.length > 1) { const [x, y] = at, [tx, ty] = centre(way[1]); for (const part of [0.1, 0.5, 1]) { at = [x + (tx - x) * part, y + (ty - y) * part]; send("move", "move"); } }
    send("end", "up");
    return click;
  };
  const own = new Set(["test", "assert", "assertContains", "assertEqual", "assertNotEqual", "assertClose", "assertNot", "assertTrue", "assertFalse", "assertThrows", "wait", "pressKey", "holdKey", "click", "dragTo", "touch", "tap", "reopen", "document", "location", "localStorage"]);
  Object.assign(window, {
    test: (name, run) => tests.push({ name: String(name), run }),
    assert: (value, message) => { if (!value) fail(message || "expected something true, got " + show(value)); },
    assertContains: (whole, part, message) => { check(whole.includes(part), () => `${message ? message + ": " : ""}expected ${show(part)} in ${show(whole)}`); },
    assertEqual: (actual, expected, message) => { check(same(actual, expected), () => `${message ? message + ": " : ""}expected ${show(expected)}, got ${show(actual)}`); },
    assertNotEqual: (actual, other, message) => { check(!same(actual, other), () => `${message ? message + ": " : ""}did not expect ${show(actual)}`); },
    assertClose: (actual, expected, within = 1e-6, message) => { check(Math.abs(actual - expected) <= within, () => `${message ? message + ": " : ""}expected about ${expected}, got ${actual}`); },
    // names that models use from other test tools
    assertNot: (value, message) => { if (value) fail(message || `expected something false, got ${show(value)}`); },
    assertTrue: (value, message) => { if (!value) fail(message || `expected something true, got ${show(value)}`); },
    assertFalse: (value, message) => { if (value) fail(message || `expected something false, got ${show(value)}`); },
    assertThrows: (run, message) => { let threw = false; try { run(); } catch { threw = true; } if (!threw) fail(message || "expected an error, but there was none"); },
    wait: (ms) => new Promise((done) => setTimeout(done, ms)),
    pressKey: (key) => {
      release();                                      // the key before is let go first
      const up = press(key);
      if (!holds()) return up();
      // Frames are counted and not only time: on a busy computer 60 ms went by without a single one, and the game saw nothing again
      const mine = held = up, view = opened || window, begun = performance.now(); let frames = 0;
      const end = () => { clearTimeout(latest); if (held === mine) release(); }, latest = setTimeout(end, 1000);
      const frame = () => { if (held !== mine) return; if (++frames > 2 && performance.now() - begun >= 60) end(); else view.requestAnimationFrame(frame); };
      view.requestAnimationFrame(frame);
    },
    holdKey: async (key, ms = 200) => { release(); const up = press(key); held = up; await new Promise((done) => setTimeout(done, ms)); if (held === up) release(); },
    click: (selector) => { const found = element(selector); found.click(); return found; },
    // What a browser does when somebody drags one thing onto another. FOUND: a test called the page's own function for it, and passed, while real dragging did nothing
    dragTo: (from, to) => {
      const view = opened || window, start = element(from), end = element(to);
      const spot = (e) => { const r = e.getBoundingClientRect(); return { bubbles: true, cancelable: true, composed: true, view, clientX: r.x + r.width / 2, clientY: r.y + r.height / 2 }; };
      const held = start.closest('[draggable="true"]');
      if (held) {
        const dataTransfer = new view.DataTransfer(), send = (e, kind, at) => e.dispatchEvent(new view.DragEvent(kind, { ...spot(at), dataTransfer }));
        if (!send(held, "dragstart", start)) return;
        send(end, "dragenter", end);
        if (send(end, "dragover", end)) { send(held, "dragend", end); fail(`nothing can be dropped on ${typeof to === "string" ? to : end.id ? "#" + end.id : end.tagName.toLowerCase()}: its dragover event has to call preventDefault()`); }
        send(end, "drop", end); send(held, "dragend", end);
      } else {
        const both = (e, kind, at, buttons) => { e.dispatchEvent(new view.PointerEvent("pointer" + kind, { ...spot(at), buttons, pointerId: 1, isPrimary: true })); e.dispatchEvent(new view.MouseEvent("mouse" + kind, { ...spot(at), buttons })); };
        both(start, "down", start, 1); both(start, "move", start, 1); both(end, "move", end, 1); both(end, "up", end, 0);
      }
    },
    // A finger. MEASURED: a test made a Touch without a place, no code could pass it, and after 14 minutes the program had a branch for events that no finger makes
    touch: (from, to) => { const [start, end] = [element(from), element(to)]; finger(start, [start, end]); },
    // A finger that does not move. The browser then clicks whatever is under it NOW. FOUND: the end of the touch drew the board anew, and a tap on one card's bin deleted the next card
    tap: (which) => {
      const view = opened || window, start = element(which); start.scrollIntoView({ block: "center", inline: "nearest", behavior: "instant" });
      const r = start.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
      if (!finger(start, [start])) return;
      const now = view.document.elementFromPoint(x, y) || (start.isConnected ? start : null); if (!now) return;
      const spot = { bubbles: true, cancelable: true, composed: true, view, clientX: x, clientY: y, detail: 1 };
      for (const kind of ["mousedown", "mouseup"]) now.dispatchEvent(new view.MouseEvent(kind, spot));
      now.dispatchEvent(new view.MouseEvent("click", spot));
    },
    // The page as somebody sees it who closes it and opens it again: a second copy that shares only what was stored. Without this, tests put a value in localStorage
    // of a page that was open already and wanted it to appear, and one coder rewired localStorage to please such a test.
    reopen: async () => {
      if (!window.__harness.page) fail("reopen() only works in a test that starts with // page:");
      const frame = document.createElement("iframe");
      Object.assign(frame.style, { position: "fixed", left: "-9999px", top: "0", width: innerWidth + "px", height: innerHeight + "px", border: "0" });
      const ready = new Promise((yes, no) => { frame.onload = yes; setTimeout(() => no(new Error("the page did not open again within 3 seconds")), 3000); });
      frame.src = window.__harness.page;
      document.body.append(frame);
      await ready;
      await new Promise((done) => setTimeout(done, 50));
      opened = frame.contentWindow;
      watch(opened);
      return opened;
    },
  });
  // MEASURED: a small model wrote page.document in every test without opening the page again, so that none could pass. It means the page that is open.
  Object.defineProperty(window, "page", { configurable: true, get: () => opened || window, set: (value) => Object.defineProperty(window, "page", { value, writable: true, configurable: true }) });
  window.__harness = {
    done: false, results: [], loadErrors: [],
    // Bare names in a test after reopen(): those of the new page, also its let, const and class. Never the test's own names, or the browser's.
    inside(mine) {
      const page = opened, theirs = new Set(["document", "window", "location"]);
      const has = (name) => {
        if (typeof name !== "string" || mine.includes(name) || !/^[A-Za-z_$][\w$]*$/.test(name)) return false;
        if (theirs.has(name)) return true;
        try { return !own.has(name) && !browser.has(name) && page.eval(`typeof ${name}`) !== "undefined"; } catch { return false; }
      };
      return new Proxy({}, { has: (_, name) => has(name), get: (_, name) => (name === Symbol.unscopables ? undefined : name === "window" ? page : typeof name === "string" ? page.eval(name) : page[name]),
        set: (_, name, value) => { page.eval(`(value) => { ${name} = value; }`)(value); return true; } });
    },
    // What modules export is made reachable by its bare name, so tests need no import. The page and the tests share the same modules.
    async reach(paths) {
      for (const path of paths) {
        try {
          const module = await import(path);
          for (const name of Object.keys(module)) if (name !== "default" && !own.has(name)) { own.add(name); Object.defineProperty(window, name, { get: () => module[name], configurable: true }); }
          if (module.default && module.default.name && !own.has(module.default.name)) { own.add(module.default.name); Object.defineProperty(window, module.default.name, { get: () => module.default, configurable: true }); }
        } catch (error) { this.loadErrors.push(`${path}: ${error && error.message || error}`); }
      }
    },
    async run() {
      if (!tests.length) this.results.push({ name: "the test file", ok: false, error: "it defines no tests. " + this.loadErrors.join(" | ") });
      const only = new URLSearchParams(location.search).get("only");      // one test by itself, on a page that no other test has touched
      for (const [turn, { name, run }] of tests.entries()) {
        if (only !== null && turn !== Number(only)) continue;
        let timer;
        const before = turn && only === null ? document.body?.innerText || "" : "";      // all tests of a file share one page
        try { localStorage.clear(); } catch { /* not allowed here */ }      // FOUND twice: what one test had stored was counted by the next, and minutes went into code that was right
        wrong = []; right = 0; opened = null; stopped = new Set();
        try {
          await Promise.race([Promise.resolve().then(run), new Promise((_, no) => { timer = setTimeout(() => no(new Error("took longer than 5 seconds")), 5000); })]);
        } catch (error) { wrong.push(error); } finally { clearTimeout(timer); try { release(); } catch (error) { wrong.push(error); } }
        const [first, ...more] = wrong.map((error) => { const at = line(error); const text = String(error && error.message || error); return text + invented(text) + (at ? ` (${at[1]} line ${at[2]})` : ""); });
        if (first === undefined) { this.results.push({ name, ok: true }); continue; }
        // MEASURED: "Required" was the message of the test before. Coder and judge looked for 15 minutes for the code that had written it.
        const old = [...new Set(wrong.map((e) => /got "([^"]{3,80})/.exec(String(e && e.message))?.[1]).filter((text) => text && before.includes(text)))];
        this.results.push({ name, ok: false, error: first + more.map((m) => `\n  Also in this test: ${m}`).join("") + (right ? `\n  ${right} other ${right === 1 ? "check was" : "checks were"} right` : "")
          + (old.length ? `\n  ${old.map((text) => JSON.stringify(text)).join(", ")} was on the page before this test began, left by an earlier test. So the code may have shown nothing at all this time.` : "")
          + (stopped.size ? `\n  The browser stopped the form itself, because these fields are not valid: ${[...stopped].slice(0, 4).join(", ")}. No submit event came, so the code that checks the form never ran. If the page checks it with its own messages, the form needs novalidate.` : "") });
      }
      this.done = true;
    },
  };
  watch(window);
  window.addEventListener("error", (e) => window.__harness.loadErrors.push(`${e.message || "could not load " + (e.target && (e.target.src || e.target.href))}`), true);
})();
