// The PIN, and the face or finger that the phone knows. The PC asks for them and checks them (harness/phone_pin.py); this page only passes the answer on.
import { h, icon, toast } from "./js/util.js";
import { flip, sheet } from "./tools.js";

const letters = (data) => btoa(String.fromCharCode(...new Uint8Array(data))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
const apple = /iPhone|iPad|Macintosh/.test(navigator.userAgent), FACE = apple ? "Face ID or Touch ID" : "Fingerprint or face";
const field = (label, more = {}) => h("input", { type: "password", inputmode: "numeric", autocomplete: "off", maxlength: 12, placeholder: label, "aria-label": label, class: "pin", ...more });

/** say: to the PC. pc(what, more): a question that the PC answers. draw: the page anew. */
export function guard(say, { draw, pc }) {
  let locked = null, on = false, face = false, able = false, busy = false, tick = null;
  window.PublicKeyCredential?.isUserVerifyingPlatformAuthenticatorAvailable?.().then((yes) => { able = yes; }).catch(() => {});
  const code = field("PIN"), note = h("p", { role: "status" }), enter = h("button", { class: "main" }, "Open"), look = h("button", { onclick: prove }, icon("check"), `Use ${FACE}`);
  const page = h("form", { class: "middle", onsubmit: (event) => { event.preventDefault(); if (code.value.length > 3 && !enter.disabled) { busy = true; say("pin", { code: code.value }); words(); setTimeout(() => { busy = false; words(); }, 8000); } } }, h("h2", {}, "Locked"), note, code, h("div", { class: "row" }, look, enter));
  const wait = () => Math.max(0, Math.ceil(((locked?.until || 0) - Date.now()) / 1000));
  function words() {
    clearTimeout(tick); if (!locked) return; const s = wait(); enter.disabled = busy || s > 0 || locked.wait; look.hidden = !locked.face || !able;
    note.textContent = s ? `Too many wrong PINs. Try again in ${s < 90 ? `${s} seconds` : `${Math.ceil(s / 60)} minutes`}.` : locked.wrong ? `That was not it. ${locked.left} ${locked.left === 1 ? "try" : "tries"} left, then this phone is taken out.` : "Your PC asks for the PIN of this phone.";
    if (s) tick = setTimeout(words, 1000);
  }
  async function prove() {
    try {
      const { id, ask } = locked.face, got = await navigator.credentials.get({ publicKey: { challenge: bytes(ask), allowCredentials: [{ type: "public-key", id: bytes(id) }], userVerification: "required", timeout: 60000 } }), r = got.response;
      say("proof", { id: letters(got.rawId), client: letters(r.clientDataJSON), data: letters(r.authenticatorData), sign: letters(r.signature) });
    } catch { toast("That did not work. Type your PIN."); }
  }
  /** One thing after the other, and what goes wrong is said where it happened. */
  const row = (label, fields, press) => {
    const wrong = h("p", { class: "faint", role: "alert" }), go = h("button", { class: "main" }, label);
    return h("form", { class: "pins", onsubmit: async (event) => { event.preventDefault(); go.disabled = true; wrong.textContent = ""; try { await press(); } catch (error) { wrong.textContent = error.message; } go.disabled = false; } }, ...fields, wrong, go);
  };
  function change(again, off) {
    const old = field("Your PIN now"), one = field("New PIN, 4 to 12 digits"), two = field("The new PIN once more"); let box = null;
    box = sheet(off ? "Switch the PIN off" : "PIN", () => [
      !off && h("p", { class: "faint" }, "Your PC asks for it when this page opens, and when you were away for five minutes. After ten wrong ones this phone is taken out, and you let it in again at your PC. Do that too if you forget it."),
      row(off ? "Switch it off" : "Use this PIN", [on && old, !off && one, !off && two].filter(Boolean), async () => {
        if (!off && !/^\d{4,12}$/.test(one.value)) throw new Error("A PIN has 4 to 12 digits.");
        if (!off && one.value !== two.value) throw new Error("The two are not the same.");
        await pc("change", { code: off ? "" : one.value, old: old.value }); box.close(); on = !off; if (off) face = false; toast(off ? "The PIN is off." : "This phone has a PIN now."); again();
      })]);
  }
  async function faces(again) {
    try {
      if (face) { await pc("face", {}); face = false; return; }
      const user = crypto.getRandomValues(new Uint8Array(16)), made = await navigator.credentials.create({ publicKey: { challenge: crypto.getRandomValues(new Uint8Array(32)), rp: { name: "Curlicue" }, user: { id: user, name: "Curlicue", displayName: "Curlicue" }, pubKeyCredParams: [{ type: "public-key", alg: -7 }], authenticatorSelection: { authenticatorAttachment: "platform", userVerification: "required", residentKey: "discouraged" }, attestation: "none", timeout: 60000 } });
      await pc("face", { id: letters(made.rawId), key: letters(made.response.getPublicKey()) }); face = true; toast(`${FACE} opens this page now. The PIN still works too.`);
    } catch (error) { toast(error.name === "NotAllowedError" ? "Your phone did not allow that." : error.message || "That did not work."); } finally { again(); }
  }
  return {
    get locked() { return Boolean(locked); }, get on() { return on; },
    ask(d) { const fresh = !locked; locked = { ...d, until: Date.now() + (d.rest || 0) * 1000 }; on = true; busy = false; if (fresh || d.wrong) code.value = ""; words(); },
    open() { locked = null; busy = false; code.value = ""; clearTimeout(tick); },
    has(pin, one) { on = pin; face = one; },
    page: () => page,
    rows: (again) => [
      flip("lock", "PIN", on ? "Your PC asks for it when this page opens" : "So that nobody else reads your chats on this phone", on, () => change(() => { draw(); again(); }, on)),
      on && able && flip("check", FACE, "Instead of typing the PIN", face, () => faces(() => { draw(); again(); })),
      on && h("button", { class: "plain", onclick: () => change(() => { draw(); again(); }, false) }, "Change the PIN")].filter(Boolean),
  };
}
