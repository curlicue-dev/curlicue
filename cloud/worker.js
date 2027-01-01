// The small server of Curlicue. It does two things, and can read neither.
// Room: passes messages between a phone and a PC. The key is only in the link, behind the #, which a browser never sends. What is kept: a hash of the pass, when the PC was last here, when the room began, and the last day on which a phone came.
// Vault (vault.js): keeps the locked chats of one person, so that their PCs have the same ones.
import { DurableObject } from "cloudflare:workers";
import { count, phoneCame } from "./count.js";
import { vault } from "./vault.js";
export { Vault, Register } from "./vault.js";

const PHONES = 50, BIGGEST = 1_000_000, FORGET = 90 * 24 * 3600 * 1000, NAME = "curlicue.v1";
const hash = async (text) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)))].map((b) => b.toString(16).padStart(2, "0")).join("");

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname; if (path.startsWith("/vault/") || path.startsWith("/pair/")) return vault(request, env, path);
    const at = path.match(/^\/live\/([0-9a-f]{32})\/(pc|phone)$/);
    if (!at) return new Response("Nothing here.", { status: 404 });
    if (request.headers.get("Upgrade") !== "websocket") return new Response("This address is for the app.", { status: 426 });
    if (env.LIMIT && !(await env.LIMIT.limit({ key: request.headers.get("CF-Connecting-IP") || "" })).success) return new Response("Too often. Wait a minute.", { status: 429 });
    const origin = request.headers.get("Origin");                 // a page of somebody else must not use a phone that is signed in
    if (origin && new URL(origin).host !== new URL(request.url).host) return new Response("Not from here.", { status: 403 });
    return env.ROOMS.getByName(at[1]).fetch(request);
  },
};

export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));     // answered without waking up
  }

  async fetch(request) {
    const role = new URL(request.url).pathname.endsWith("/pc") ? "pc" : "phone";
    const pass = (request.headers.get("Sec-WebSocket-Protocol") || "").split(",").map((s) => s.trim())[1] || "";
    if (!/^[\w-]{43}$/.test(pass)) return new Response("No pass.", { status: 401 });
    const known = await this.ctx.storage.get("pass"), mine = await hash(pass);
    if (known ? known !== mine : role !== "pc") return new Response("This link is not in use.", { status: 403 });
    if (role === "pc") {
      if (!known) await this.ctx.storage.put({ pass: mine, born: Date.now() });
      await this.ctx.storage.setAlarm(Date.now() + FORGET);
      for (const old of this.ctx.getWebSockets("pc")) old.close(4001, "Another copy took over");
    } else {
      const all = this.ctx.getWebSockets("phone"); for (const old of all.slice(0, Math.max(0, all.length - PHONES + 1))) old.close(4002, "Newer pages took its place");      // nobody is turned away: pages that a phone forgot go first
      const { counts, keep } = phoneCame(Object.fromEntries(await this.ctx.storage.get(["born", "used"])));
      if (keep) await this.ctx.storage.put("used", keep);
      for (const what of counts) this.ctx.waitUntil(count(this.env, what));
    }
    const [theirs, ours] = Object.values(new WebSocketPair());
    this.ctx.acceptWebSocket(ours, [role]);
    ours.serializeAttachment({ role });
    this.tell(role === "pc" ? null : ours);
    return new Response(null, { status: 101, webSocket: theirs, headers: { "Sec-WebSocket-Protocol": NAME } });
  }

  /** Each side hears whether the other one is there. */
  tell(only, left) {
    const pcs = this.ctx.getWebSockets("pc").filter((s) => s !== left && s.readyState === 1), phones = this.ctx.getWebSockets("phone").filter((s) => s !== left && s.readyState === 1);
    const say = (socket, what) => { try { socket.send(JSON.stringify(what)); } catch { /* it has just gone */ } };
    for (const s of only ? [only] : phones) say(s, { pc: pcs.length > 0 });
    for (const s of pcs) say(s, { phones: phones.length });
  }

  webSocketMessage(socket, message) {
    if (typeof message === "string") return;                       // only what is locked is passed on
    if (message.byteLength > BIGGEST) return socket.close(1009, "Too big");
    const { role } = socket.deserializeAttachment();
    for (const other of this.ctx.getWebSockets(role === "pc" ? "phone" : "pc")) try { other.send(message); } catch { /* it has just gone */ }
  }

  webSocketClose(socket) { this.tell(null, socket); }
  webSocketError(socket) { this.tell(null, socket); }

  /** Nobody's PC was here for 90 days: the room is forgotten. */
  async alarm() {
    if (this.ctx.getWebSockets("pc").length) return this.ctx.storage.setAlarm(Date.now() + FORGET);
    for (const s of this.ctx.getWebSockets()) s.close(4000, "Forgotten");
    await this.ctx.storage.deleteAll();
  }
}
