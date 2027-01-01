// The website: files, one address that always leads to the newest download, and a door while the site is not public yet.
import { takeReport } from "./reports.js";
import { count, visit } from "./count.js";
const HOME = "https://github.com/curlicue-dev/curlicue/releases", LONG = 14 * 24 * 3600;
const text = new TextEncoder(), hex = (data) => [...new Uint8Array(data)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sign = async (secret, words) => hex(await crypto.subtle.sign("HMAC", await crypto.subtle.importKey("raw", text.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]), text.encode(words)));

const door = (wrong) => new Response(`<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Curlicue</title><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><meta name="theme-color" content="#161411"><style>
*{box-sizing:border-box}body{margin:0;min-height:100svh;display:grid;place-content:center;justify-items:center;gap:26px;padding:24px;background:#161411;color:#f4efe4;font:17px/1.5 "Segoe UI",-apple-system,system-ui,sans-serif;text-align:center}
svg{width:min(270px,60vw);overflow:visible}path{fill:none;stroke:#e6d6b4;stroke-width:5.4;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:1;animation:draw 2.4s cubic-bezier(.5,0,.2,1) both}path+path{animation-delay:1.3s;animation-duration:1.3s}circle{fill:#e6d6b4;animation:pop .5s 2.5s cubic-bezier(.2,1.8,.4,1) both;transform-box:fill-box;transform-origin:center}
@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}@keyframes pop{from{transform:scale(0)}}@keyframes no{25%{translate:-9px 0}50%{translate:8px 0}75%{translate:-4px 0}}
h1{font:500 34px/1.15 ui-serif,"New York",Constantia,Georgia,serif;margin:0}form{display:flex;gap:10px;width:min(360px,86vw)}form.no{animation:no .35s}input{flex:1;min-width:0;height:52px;border:1px solid #4a443a;background:#211e1a;color:inherit;border-radius:14px;padding:0 18px;font:inherit}button{height:52px;border:0;border-radius:14px;padding:0 22px;background:#e6d6b4;color:#221b0d;font:600 17px/1 inherit;font-family:inherit;cursor:pointer}:focus-visible{outline:3px solid #8fb2cf;outline-offset:3px}p{margin:0;color:#c4bcab;min-height:1.5em}@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style></head><body>
<svg viewBox="4 10 90 82" role="img" aria-label="A squirrel, drawn in one line"><path pathLength="1" d="M34 36C34 33 29 33 28 37C27 42 34 45 39 41C45 36 42 25 31 25C20 25 17 37 22 46C28 57 45 55 50 42C54 28 45 16 31 16C17 16 11 27 11 42C11 64 20 86 42 86L70 86"/><path pathLength="1" d="M40 68C40 54 48 44 60 41C59 35 59 30 61 25C65 28 68 31 70 35C78 37 85 43 87 49C85 54 78 55 73 55C70 64 71 76 62 86M66 66C71 69 76 68 80 65"/><circle cx="73" cy="44" r="3.6"/><circle cx="85" cy="63" r="5.2"/></svg>
<h1>Not open yet.</h1><form method="post" action="/door"${wrong ? ' class="no"' : ""}><input name="word" type="password" autocomplete="current-password" aria-label="Password" placeholder="Password" autofocus required><button>Open</button></form><p role="status">${wrong || ""}</p></body></html>`,
  { status: wrong ? 403 : 401, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store, no-transform", "X-Robots-Tag": "noindex", "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'" } });

/** Lets in whoever knows the word. It is a secret of the Worker, never in this code. While the door is on and there is no word, nobody gets in. */
async function guard(request, env, at) {
  if (at.pathname === "/door" && request.method === "POST") {
    if (env.LIMIT && !(await env.LIMIT.limit({ key: request.headers.get("CF-Connecting-IP") || "" })).success) return door("Too many tries. Wait a minute.");
    const said = String((await request.formData().catch(() => new FormData())).get("word") || "").trim();
    if (!env.PASSWORD || await sign(env.PASSWORD, `word ${said}`) !== await sign(env.PASSWORD, `word ${env.PASSWORD}`)) return door("That is not the word.");
    const until = Math.floor(Date.now() / 1000) + LONG;
    return new Response(null, { status: 303, headers: { Location: "/", "Cache-Control": "no-store", "Set-Cookie": `door=${until}.${await sign(env.PASSWORD, `door ${until}`)}; Path=/; Max-Age=${LONG}; Secure; HttpOnly; SameSite=Lax` } });
  }
  const [, until, proof] = /(?:^|; )door=(\d+)\.([0-9a-f]{64})/.exec(request.headers.get("Cookie") || "") || [];
  return env.PASSWORD && until > Date.now() / 1000 && proof === await sign(env.PASSWORD, `door ${until}`) ? null : door("");
}

/** An iPhone asks for a film in pieces, and plays nothing if it gets the whole. */
export async function part(request, found) {
  const [, from, to] = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get("Range") || "") || [], headers = new Headers(found.headers); headers.set("Accept-Ranges", "bytes");
  if (found.status !== 200 || (!from && !to)) return new Response(found.body, { status: found.status, headers });
  const all = await found.arrayBuffer(), size = all.byteLength, first = from ? +from : Math.max(0, size - +to), last = from && to ? Math.min(+to, size - 1) : size - 1;
  if (first > last) return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${size}` } });
  headers.set("Content-Range", `bytes ${first}-${last}/${size}`); headers.set("Content-Length", String(last - first + 1));
  return new Response(all.slice(first, last + 1), { status: 206, headers });
}

export default {
  async fetch(request, env, ctx) {
    const at = new URL(request.url), answer = await this.answer(request, env, at);
    const seen = visit(request, at.pathname, answer.status, answer.headers.get("Content-Type")); if (seen && env.DOOR === "open") ctx.waitUntil(count(env, seen));
    return answer;
  },

  async answer(request, env, at) {
    if (at.hostname.startsWith("www.")) { at.hostname = at.hostname.slice(4); return Response.redirect(at.href, 301); }
    if (at.pathname === "/report") return takeReport(request, env);
    if (env.DOOR !== "open") { const stopped = await guard(request, env, at); if (stopped) return stopped; }
    if (at.pathname !== "/download") {
      const found = await env.ASSETS.fetch(request);
      if (/^video\//.test(found.headers.get("Content-Type") || "")) return part(request, found);
      if (!/^text\/html/.test(found.headers.get("Content-Type") || "")) return found;
      const page = new Response(found.body, found); page.headers.set("Cache-Control", "no-cache, no-transform");      // or Cloudflare puts its visitor counter into the page
      return page;
    }
    let version = "";
    try {
      const said = await fetch(`${HOME}/latest`, { redirect: "manual", cf: { cacheTtl: 300, cacheEverything: true }, headers: { "User-Agent": "curlicue-site" } });
      version = /\/tag\/v?(\d+\.\d+\.\d+)$/.exec(said.headers.get("Location") || "")?.[1] || "";
    } catch { /* then the page of the releases, which works by hand */ }
    return new Response(null, { status: 302, headers: { Location: version ? `${HOME}/latest/download/Curlicue-${version}-windows.zip` : `${HOME}/latest`, "Cache-Control": "no-store" } });
  },
};
