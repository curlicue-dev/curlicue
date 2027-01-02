// Problem reports. Somebody read one in the app, pressed Send, and it comes here. It is kept for 90 days and told to us by mail. No address of the sender is written down.
const DAY = 86400000, KEPT = 90, LONGEST = 20000, A_DAY = 300, MAILS = 50;
const say = (status, words) => Response.json(words, { status, headers: { "Cache-Control": "no-store" } });

export async function takeReport(request, env, now = Date.now()) {
  if (request.method !== "POST") return say(405, { error: "Reports are sent by the app." });
  if (!/^application\/json/.test(request.headers.get("Content-Type") || "")) return say(415, { error: "That is not a report." });      // no other website can send one from a visitor's browser
  if (Number(request.headers.get("Content-Length") || 0) > LONGEST * 4) return say(413, { error: "The report is too long." });
  if (env.REPORTS && !(await env.REPORTS.limit({ key: request.headers.get("CF-Connecting-IP") || "" })).success) return say(429, { error: "Too many reports at once. Wait a minute." });
  let text = "", version = "";
  try { const d = await request.json(); text = typeof d.text === "string" ? d.text.trim() : ""; version = /^\d+\.\d+\.\d+$/.test(d.version) ? d.version : "?"; } catch { /* then it is empty */ }
  if (text.length < 20) return say(400, { error: "The report is empty." });
  if (text.length > LONGEST) return say(413, { error: "The report is too long." });
  let number, today;
  try {
    today = (await env.TOTALS.prepare("SELECT COUNT(*) AS n FROM reports WHERE at > ?1").bind(now - DAY).first()).n;
    if (today >= A_DAY) return say(503, { error: "Too many reports came in today. Try again tomorrow." });
    await env.TOTALS.prepare("DELETE FROM reports WHERE at < ?1").bind(now - KEPT * DAY).run();
    number = (await env.TOTALS.prepare("INSERT INTO reports (at, version, text) VALUES (?1, ?2, ?3) RETURNING id").bind(now, version, text).first()).id;
  } catch { return say(503, { error: "The report could not be kept. Try again later." }); }
  if (today < MAILS && env.MAIL && env.REPORTS_TO) await tell(env);
  return say(200, { number });
}

/** Mails every report that was not mailed yet, the oldest first. FOUND: a report came in while the mail was not set up, and nobody was ever told. */
async function tell(env) {
  let waiting = [];
  try { waiting = (await env.TOTALS.prepare("SELECT id, version, text FROM reports WHERE mailed = 0 ORDER BY id LIMIT 10").all()).results; } catch { return; }
  for (const { id, version, text } of waiting) {
    try { await env.MAIL.send({ to: env.REPORTS_TO, from: { email: "reports@curlicue.dev", name: "Curlicue reports" }, subject: `Report ${id}, version ${version}`, text }); await env.TOTALS.prepare("UPDATE reports SET mailed = 1 WHERE id = ?1").bind(id).run(); } catch { return; }      // it is kept, and the next report takes it along
  }
}
