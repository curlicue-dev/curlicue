// Daily totals, and nothing else: a day, what was counted, and how many. No addresses, no cookies, nobody is recognised.
const LINE = "INSERT INTO totals (day, what, n) VALUES (?1, ?2, 1) ON CONFLICT (day, what) DO UPDATE SET n = n + 1";
export const today = (now = Date.now()) => new Date(now).toISOString().slice(0, 10);

/** One more of this today. A counter that fails must never stop a page or a phone. */
export async function count(env, what) {
  try { await env.TOTALS?.prepare(LINE).bind(today(), what).run(); } catch { /* then this one is missing */ }
}

const PAGES = { "/": "home", "/ai": "ai", "/privacy": "privacy" }, ROBOT = /bot|crawl|spider|slurp|preview|fetch|curl|wget|python|headless|monitor|scan|externalhit|-user\b/i;

/** What a visit to the website counts as, or "" when it is not one: pictures, pages that are not there, robots, and a page that a browser only loads ahead. */
export function visit(request, path, status, type) {
  if (request.method !== "GET" || !(status === 200 || status === 304 || path === "/download") || request.headers.get("Sec-Purpose") || ROBOT.test(request.headers.get("User-Agent") || "bot")) return "";
  if (path === "/download") return "download button";
  return (status === 304 || /^text\/html/.test(type || "")) && PAGES[path] ? `page ${PAGES[path]}` : "";
}

/** A phone came to its room. kept: what the room remembers, { born, used }. A room is new for 15 minutes: the code on the screen has one too, and it is no phone.
 *  Gives what to count and what to remember. */
export function phoneCame(kept, now = Date.now()) {
  const day = today(now);
  if (kept.born && now - kept.born < 15 * 60000 || kept.used === day) return { counts: [], keep: null };
  return { counts: [...(kept.used ? [] : ["phone linked"]), "phone used"], keep: day };
}
