// The bell: the phone says when something is done, also while this page is closed. An iPhone allows it only when the page is on the home screen.
import { h, icon, toast } from "./js/util.js";

const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

/** say: tells the PC. again: draws the page anew. */
export function bells(say, again) {
  const can = "Notification" in window && "PushManager" in window && "serviceWorker" in navigator; let key = "", now = null, busy = false;
  const same = (one) => { const a = new Uint8Array(one.options.applicationServerKey || []), b = bytes(key); return a.length === b.length && a.every((v, i) => v === b[i]); };
  /** What this phone has already. A PC with another key needs a new one. */
  async function look() {
    if (!can || Notification.permission !== "granted") return;
    const worker = await navigator.serviceWorker.getRegistration(); now = await worker?.pushManager.getSubscription() || null;
    if (now && !same(now)) { await now.unsubscribe(); now = null; } if (now) say("notify", { address: now.endpoint }); again();
  }
  async function press() {
    if (busy) return; busy = true;
    try {
      if (now) { await now.unsubscribe(); now = null; say("notify", { address: "" }); toast("You get no more messages."); return; }
      if (await Notification.requestPermission() !== "granted") return toast("Your phone does not allow messages from this page. You can change that in its settings.");
      const worker = await navigator.serviceWorker.register("/sw.js"); await navigator.serviceWorker.ready;
      now = await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes(key) }); say("notify", { address: now.endpoint }); toast("You get a message when an answer or a picture is ready.");
    } catch { toast("That did not work. Try it once more."); } finally { busy = false; again(); }
  }
  return {
    sender(k) { if (k && k !== key) { key = k; look().catch(() => {}); } },
    button: () => can && key && Notification.permission !== "denied" && h("button", { class: "plain round", "aria-label": now ? "Messages are on" : "Tell me when it is ready", "aria-pressed": String(Boolean(now)), onclick: press }, icon("bell")),
    off() { now?.unsubscribe().catch(() => {}); now = null; },
  };
}
