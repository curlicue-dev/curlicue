// Links the place of a person to an address for mail, without an account: a code goes there, and who types it in has shown that it is theirs.
// Kept is only a keyed hash of the address, never the address. The link gives back nothing that is locked: for that it takes the key, which only the PCs have.
// Switched off as long as the two secrets CODE_MAIL_KEY and CODE_SALT are not there. Then the app shows nothing of it either.
const GOOD = 10 * 60 * 1000, TRIES = 5, DAY = 24 * 3600 * 1000, FOR_ONE = 5, FOR_ALL = 90;
const say = (status, words) => new Response(words, { status }), ADDRESS = /^[^\s@<>",;:\\()[\]]{1,64}@[a-z0-9-]+(\.[a-z0-9-]+)+$/;

export const codesOn = (env) => Boolean(env.CODE_MAIL_KEY && env.CODE_SALT);

async function keyed(env, text) {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.CODE_SALT), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return [...new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(text)))].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** Six digits, each as likely as the others. */
function digits() {
  for (;;) { const [n] = crypto.getRandomValues(new Uint32Array(1)); if (n < 4_294_000_000) return String(n % 1_000_000).padStart(6, "0"); }
}

/** Called by the vault, after it has checked that the PC belongs to it. known: what the vault knows about itself. */
export async function link(request, env, storage, known) {
  if (!codesOn(env)) return say(404, "Nothing here.");
  if (request.method === "DELETE") { const { email, ...rest } = await storage.get("about"); await storage.put("about", rest); await storage.delete("code"); return Response.json({ email: false }); }
  if (request.method !== "POST") return say(405, "Not like that.");
  const said = await request.json().catch(() => null);
  if (typeof said?.email === "string") {
    const address = said.email.trim().toLowerCase(); if (address.length > 200 || !ADDRESS.test(address)) return say(400, "That is no address.");
    const email = await keyed(env, `address ${address}`), code = digits();
    // the same limit for a place, for an address and for everybody: nobody can fill a stranger's mailbox from here
    for (const [who, most] of [[`codes:${known.id}`, FOR_ONE], [`codes:${email}`, FOR_ONE], ["codes:all", FOR_ALL]]) if (!(await env.REGISTER.getByName(who).may(most, DAY))) return say(423, "Too many codes.");      // 429 and 5xx mean "no connection" to the app
    await storage.put("code", { email, code: await keyed(env, `code ${known.id} ${code}`), until: Date.now() + GOOD, tries: 0 });
    const sent = await fetch(env.CODE_MAIL_URL || "https://api.resend.com/emails", { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${env.CODE_MAIL_KEY}` },
      body: JSON.stringify({ from: "Curlicue <code@curlicue.dev>", to: [address], subject: "Your code for Curlicue", text: `Your code is ${code}\n\nType it in under Settings, Sync. It is good for ten minutes.\nIf you did not ask for it, you can ignore this mail: nothing was linked.` }) }).catch(() => null);
    if (!sent?.ok) { await storage.delete("code"); return say(424, "The mail did not go out."); }
    return Response.json({ sent: true });
  }
  if (typeof said?.code === "string") {
    const asked = await storage.get("code"); if (!asked || asked.until < Date.now() || asked.tries >= TRIES) { await storage.delete("code"); return say(410, "That code is over."); }
    await storage.put("code", { ...asked, tries: asked.tries + 1 });        // counted before it is compared
    if (await keyed(env, `code ${known.id} ${said.code.replace(/\D/g, "")}`) !== asked.code) return say(403, "That is not the code.");
    await storage.delete("code"); await storage.put("about", { ...await storage.get("about"), email: asked.email }); return Response.json({ email: true });
  }
  return say(400, "Not like that.");
}
