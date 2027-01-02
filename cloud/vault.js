// Keeps the chats of one person for their PCs. Everything arrives locked, names too, with a key that only the PCs have.
// live: passes locked pieces from one PC of this person to another while both are there, and keeps nothing of them.
// What the server sees: how many things there are, how big, when they changed, and the internet address that asks.
// Vault: one for each person. Register: counts them, so that the space is not used up by strangers.
import { DurableObject } from "cloudflare:workers";
import { codesOn, link } from "./codes.js";

const FULL = 10 * 1024 * 1024, ONE = 1_900_000, ONCE = 8_000_000, THINGS = 5000, VAULTS = 400, FORGET = 180 * 24 * 3600 * 1000, PAIRING = 10 * 60 * 1000, PCS = 6, PIECE = 1_000_000;
const hash = async (text) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text)))].map((b) => b.toString(16).padStart(2, "0")).join("");
const no = (status, words) => new Response(words, { status }), NAME = /^[0-9a-f]{32}$/;

export async function vault(request, env, path) {
  const at = path.match(/^\/(vault|pair)\/([0-9a-f]{32})(?:\/(get|put|live|email))?$/);
  if (!at || request.headers.has("Origin")) return no(404, "Nothing here.");                   // no web page has any business here
  const ip = request.headers.get("CF-Connecting-IP") || "";
  if (env.VISITS && !(await env.VISITS.limit({ key: ip })).success) return no(429, "Too often. Wait a minute.");
  if (at[1] === "pair" && env.LIMIT && !(await env.LIMIT.limit({ key: ip })).success) return no(429, "Too often. Wait a minute.");
  if (Number(request.headers.get("Content-Length") || 0) > ONCE + 1_000_000) return no(413, "Too much at once.");
  return env.VAULTS.getByName(`${at[1]}:${at[2]}`).fetch(request);
}

export class Vault extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env); this.sql = ctx.storage.sql;
    this.table(); ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));     // answered without waking up
  }
  table() { this.sql.exec("CREATE TABLE IF NOT EXISTS things (name TEXT PRIMARY KEY, rev INTEGER NOT NULL, data BLOB NOT NULL)"); }

  async fetch(request) {
    const url = new URL(request.url), [, kind, id, what] = url.pathname.split("/"), { storage } = this.ctx;
    if (kind === "pair") return this.pair(request);
    const pass = (request.headers.get("Authorization") || "").replace(/^Bearer /, "") || (what === "live" ? (request.headers.get("Sec-WebSocket-Protocol") || "").split(",").map((s) => s.trim())[1] || "" : "");
    if (!/^[\w-]{43}$/.test(pass)) return no(401, "No pass.");
    const mine = await hash(pass); let known = await storage.get("about");
    if (known && known.pass !== mine) return no(403, "That is not yours.");
    if (known?.closed) return no(410, "This was closed.");
    if (!known) {
      if (what !== "put") return no(404, "Nothing here yet.");
      if (!(await this.env.REGISTER.getByName("all").take(id))) return no(507, "There is no room for more people just now.");
      known = { pass: mine, id, rev: 0, used: 0, seen: 0 }; await storage.put("about", known);
    }
    if (Date.now() - known.seen > 24 * 3600 * 1000) { known.seen = Date.now(); await storage.put("about", known); await storage.setAlarm(Date.now() + FORGET); }
    if (what === "live") return this.join(request);
    if (what === "email") return link(request, this.env, storage, known);
    if (request.method === "DELETE" && !what) return this.shut(known);
    if (request.method === "GET" && !what) return Response.json({ rev: known.rev, used: known.used, full: FULL, ...(codesOn(this.env) && { email: Boolean(known.email) }), things: this.sql.exec("SELECT name, rev, length(data) AS size FROM things").toArray().map((t) => [t.name, t.rev, t.size]) });
    if (request.method === "POST" && what === "get") return this.give(await request.json().catch(() => null));
    if (request.method === "POST" && what === "put") return this.take(Number(url.searchParams.get("base")), new Uint8Array(await request.arrayBuffer()));
    return no(405, "Not like that.");
  }

  /** A PC that wants to hear the others. */
  join(request) {
    if (request.headers.get("Upgrade") !== "websocket") return no(426, "This address is for the app.");
    if (this.ctx.getWebSockets().length >= PCS) return no(429, "Too many PCs.");
    const [theirs, ours] = Object.values(new WebSocketPair()); this.ctx.acceptWebSocket(ours); this.count();
    return new Response(null, { status: 101, webSocket: theirs, headers: { "Sec-WebSocket-Protocol": "curlicue.v1" } });
  }
  /** Each PC hears how many others there are. */
  count(left) {
    const here = this.ctx.getWebSockets().filter((s) => s !== left && s.readyState === 1);
    for (const s of here) try { s.send(JSON.stringify({ others: here.length - 1 })); } catch { /* it has just gone */ }
  }
  webSocketMessage(socket, message) {
    if (typeof message === "string") return;                       // only what is locked is passed on
    if (message.byteLength > PIECE) return socket.close(1009, "Too big");
    for (const other of this.ctx.getWebSockets()) if (other !== socket) try { other.send(message); } catch { /* it has just gone */ }
  }
  webSocketClose(socket) { this.count(socket); }
  webSocketError(socket) { this.count(socket); }

  /** Several things in one answer: for each its name, its length in four bytes, and what it is. What does not fit any more is asked for again. */
  give(names) {
    if (!Array.isArray(names) || names.length > THINGS || !names.every((n) => typeof n === "string" && NAME.test(n))) return no(400, "Which ones?");
    const out = []; let size = 0;
    for (const name of names) {
      const [found] = this.sql.exec("SELECT data FROM things WHERE name = ?", name).toArray(); if (!found) continue;
      const data = new Uint8Array(found.data); if (size && size + data.length > ONCE) break;
      const head = new Uint8Array(36); head.set(new TextEncoder().encode(name)); new DataView(head.buffer).setUint32(32, data.length); out.push(head, data); size += data.length;
    }
    return new Response(new Blob(out));
  }

  /** All of it or nothing, and only on top of what the PC has seen. The body: the length of the list in four bytes, the list { put: [[name, size]], drop: [name] }, and then the things. */
  async take(base, body) {
    const known = await this.ctx.storage.get("about");             // only now: another PC may have been faster while this one was still sending
    if (!known || known.closed) return no(410, "This was closed.");
    if (base !== known.rev) return no(409, "Somebody else was faster.");
    let list, at; try { const size = new DataView(body.buffer).getUint32(0); at = 4 + size; list = JSON.parse(new TextDecoder().decode(body.subarray(4, at))); } catch { return no(400, "Not like that."); }
    const { put, drop } = list || {}, good = (n) => typeof n === "string" && NAME.test(n);
    if (!Array.isArray(put) || !Array.isArray(drop) || !drop.every(good) || !put.every((p) => Array.isArray(p) && good(p[0]) && Number.isInteger(p[1]) && p[1] > 0 && p[1] <= ONE) || put.reduce((sum, p) => sum + p[1], at) !== body.length) return no(400, "Not like that.");
    const rev = known.rev + 1; let used = known.used;
    try { this.ctx.storage.transactionSync(() => {
      for (const name of drop) this.sql.exec("DELETE FROM things WHERE name = ?", name);
      for (const [name, size] of put) { this.sql.exec("INSERT OR REPLACE INTO things (name, rev, data) VALUES (?, ?, ?)", name, rev, body.slice(at, at + size)); at += size; }
      const now = this.sql.exec("SELECT COUNT(*) AS n, COALESCE(SUM(length(data)), 0) AS size FROM things").one();
      if (now.size > known.used && (now.size > FULL || now.n > THINGS)) throw new Error("full");
      used = now.size;
    }); } catch (error) { if (error.message === "full") return no(413, "It is full."); throw error; }
    await this.ctx.storage.put("about", { ...known, rev, used });
    return Response.json({ rev, used, full: FULL });
  }

  /** Everything goes. A mark stays for a while, so that the other PCs stop too, and do not fill it again. */
  async shut(known) {
    this.sql.exec("DELETE FROM things"); await this.ctx.storage.delete("code"); await this.ctx.storage.put("about", { pass: known.pass, closed: true });
    for (const s of this.ctx.getWebSockets()) s.close(4000, "Closed");
    await this.env.REGISTER.getByName("all").leave(known.id); await this.ctx.storage.setAlarm(Date.now() + FORGET);
    return Response.json({ closed: true });
  }

  /** A second PC gets the key from the first one: locked with a code that a person types in. It is here for ten minutes, and can be fetched once. */
  async pair(request) {
    const { storage } = this.ctx;
    if (request.method === "POST") {
      const data = await request.text(); if (!/^[\w-]{20,400}$/.test(data)) return no(400, "Not like that.");
      if (await storage.get("pair")) return no(409, "In use.");
      await storage.put("pair", { data, until: Date.now() + PAIRING }); await storage.setAlarm(Date.now() + PAIRING); return Response.json({ until: PAIRING / 1000 });
    }
    const found = await storage.get("pair"); await storage.deleteAll();
    return found && found.until > Date.now() ? new Response(found.data) : no(404, "Nothing here.");
  }

  async alarm() {
    const known = await this.ctx.storage.get("about");
    if (known && !known.closed) await this.env.REGISTER.getByName("all").leave(known.id);
    await this.ctx.storage.deleteAll(); this.table();
  }
}

export class Register extends DurableObject {
  constructor(ctx, env) { super(ctx, env); ctx.storage.sql.exec("CREATE TABLE IF NOT EXISTS vaults (id TEXT PRIMARY KEY)"); }
  take(id) {
    const { sql } = this.ctx.storage; if (sql.exec("SELECT COUNT(*) AS n FROM vaults").one().n >= VAULTS) return false;
    sql.exec("INSERT OR IGNORE INTO vaults (id) VALUES (?)", id); return true;
  }
  /** Counts one more, if there were not too many in this time. Then it forgets by itself. */
  async may(most, time) {
    const { storage } = this.ctx, now = Date.now(), before = ((await storage.get("times")) || []).filter((t) => t > now - time); if (before.length >= most) return false;
    await storage.put("times", [...before, now]); await storage.setAlarm(now + time); return true;
  }
  async alarm() { await this.ctx.storage.delete("times"); }
  leave(id) { this.ctx.storage.sql.exec("DELETE FROM vaults WHERE id = ?", id); }
}
