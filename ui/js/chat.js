// The conversation: your request, questions, progress and the final report.
import { h, icon, onFrame, plural } from "./util.js";
import { on, post, state, tell } from "./state.js";
import { markdown } from "./markdown.js";
import { BUSY, describe } from "./words.js";

const LINES = ["surveyed", "old_test", "approved", "plan_edit", "plan_review", "split", "step_passed", "step_failed", "step_skipped", "replanned", "halt", "warning", "note", "undo"];

function questionCard(questions) {
  const inputs = questions.map((q) => h("input", { type: "text", placeholder: q.default }));
  return h("form", { class: "card fresh", onsubmit: (event) => { event.preventDefault(); post("answer", { answers: Object.fromEntries(inputs.map((input, i) => [i, input.value])) }); } },
    h("h3", {}, questions.length === 1 ? "One question first" : "A few questions first"),
    questions.map((q, i) => h("label", {}, h("span", {}, q.question), inputs[i], q.why && h("span", { class: "faint small" }, q.why))),
    h("div", { class: "row" }, h("button", { class: "main" }, "Continue"), h("span", { class: "faint small" }, "Leave a box empty to use the grey suggestion.")));
}

function planCard(steps) {
  const waiting = state.job.state === "approval";
  return h("div", { class: "card" }, h("h3", {}, `The plan has ${plural(steps, "step")}`),
    waiting && h("p", { class: "muted" }, "Check the map and the assumptions. To change something, click a step, or write what you want below."),
    waiting && h("div", { class: "row" }, h("button", { class: "main", onclick: () => post("approve") }, "Approve"), h("button", { onclick: () => post("redo-plan", {}) }, "Make a different plan")));
}

function reportCard(r) {
  const list = (title, items) => items?.length > 0 && h("div", {}, h("b", {}, title), h("ul", {}, items.map((i) => h("li", {}, typeof i === "string" ? i : `${i.title}: ${i.why}`))));
  const changed = (r.old_tests || state.job?.existing) && r.changes ? r.changes.map((c) => `${c.path} ${c.action}${c.action === "changed" ? ` (+${c.added} −${c.removed})` : ""}`) : [];
  return h("div", { class: "card" }, h("h3", {}, "Report"), h("p", {}, r.summary), list("Works", r.works), list("Files", changed.slice(0, 12)), list("Missing", r.missing), list("Failed or skipped", r.failed), list("Worth knowing", r.warnings),
    h("p", { class: "muted small" }, [r.tests ? `${r.tests.passed} of ${r.tests.total} tests passed.` : r.old_tests ? "No new tests." : "No automatic tests.", r.old_tests ? `${r.old_tests.passed} of ${r.old_tests.total} tests from before pass${r.old_tests.updated ? ` (${r.old_tests.updated} updated to the new behaviour)` : ""}.` : "", `Took ${plural(r.minutes, "minute")}.`].filter(Boolean).join(" ")),
    h("div", { class: "row wrap" }, h("button", { onclick: () => tell("show-tab", "files") }, icon("file"), "See the files"), h("button", { onclick: () => tell("show-tab", "gallery") }, icon("image"), "Pictures")),
    h("p", { class: "faint small mono break" }, r.folder));
}

function entry(event) {
  const d = event.data;
  if (event.kind === "user") return h("div", { class: "bubble you" }, d.about && h("div", { class: "about" }, d.about), d.text);
  if (event.kind === "say") return h("div", { class: "bubble prose" }, markdown(d.text || ""));
  if (event.kind === "plan_ready") return planCard(d.steps);
  if (event.kind === "report") return reportCard(d);
  if (!LINES.includes(event.kind)) return null;
  const [, sign, tone, text] = describe(event);
  return h("div", { class: `line ${tone}` }, icon(sign), h("span", { class: "break" }, text));
}

export function chat() {
  const list = h("div", { class: "chat", role: "log" });
  const input = h("textarea", { rows: 1, placeholder: "Say something about this job…", "aria-label": "Message" });
  const send = async () => {
    const text = input.value.trim();
    if (text && (await post("message", { text }))) input.value = "";
  };
  input.addEventListener("keydown", (event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); send(); } });
  let asked = null;

  function draw() {
    if (!list.isConnected && list.childElementCount) return;
    const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight < 90 || !list.childElementCount;
    const rows = state.events.filter((e) => ["user", "say", "plan_ready", "report", ...LINES].includes(e.kind)).slice(-150);
    const questions = state.job?.state === "asking" ? state.job.questions : null;
    const key = questions && JSON.stringify(questions);
    if (!questions) asked = null; else if (!asked || asked.key !== key) asked = { key, node: questionCard(questions) };   // keep what is being typed
    input.placeholder = ["finished", "failed"].includes(state.job?.state) ? "Ask for a change to this project…" : "Say something about this job…";
    const waiting = state.job?.messages?.length > 0 && BUSY.includes(state.job.state) && h("div", { class: "faint small" }, "Your message will be read before the next step.");
    list.replaceChildren(...rows.map(entry).filter(Boolean), ...[asked?.node, waiting].filter(Boolean));
    if (atEnd) list.scrollTop = list.scrollHeight;
  }
  const refresh = onFrame(draw);
  chat.refresh = refresh;
  draw();
  requestAnimationFrame(() => { list.scrollTop = list.scrollHeight; });
  return h("section", { class: "column" }, list, h("div", { class: "chat-box" }, input, h("button", { class: "main icon", "aria-label": "Send", onclick: send }, icon("send"))));
}
const CHAT_KINDS = new Set(["user", "say", "plan_ready", "report", ...LINES]);
on("event", (event) => CHAT_KINDS.has(event.kind) && chat.refresh?.());
on("job", (before) => (before !== state.job.state || state.job.messages?.length) && chat.refresh?.());
