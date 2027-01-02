// Plain words for states and events.
import { h } from "./util.js";
import { state } from "./state.js";

// The names and colours of models come from the settings of this computer. None is written here
export const modelName = (key) => state.models[key]?.name || key;
export const modelTag = (key, text = modelName(key), kind = "") => h("span", { class: `model ${kind}`, vars: { "--dot": `var(--tone${Math.max(0, Object.keys(state.models).indexOf(key)) % 5})` } }, text);
export const JOB = {
  understanding: ["Reading your request", "live"], asking: ["Waiting for your answers", "warn"], planning: ["Making the plan", "live"], approval: ["Waiting for you to approve the plan", "warn"],
  working: ["Working", "live"], finishing: ["Final check", "live"], paused: ["Paused", "warn"], waiting: ["Needs you", "bad"], stopped: ["Stopped", "warn"], finished: ["Finished", "good"], failed: ["Did not work", "bad"], closed: ["Closed", ""],
};
export const BUSY = ["understanding", "planning", "working", "finishing"];
export const OPEN = [...BUSY, "asking", "approval", "paused", "waiting", "stopped"];
export const STEP = { draft: "Draft", ready: "Ready", queued: "Waiting", running: "Working", testing: "Testing", passed: "Done", failed: "Failed", skipped: "Skipped", replanning: "Re-planning" };
export const PHASE = { tests: "Writing tests", audit: "Checking the tests", code: "Writing code", review: "Reading the code", look: "Looking at the page", replan: "Re-planning", write: "Writing", image: "Making a picture", done: "Done" };
export const ROLE = {
  understand: "reading your request", filter_question: "deciding which questions to ask", plan: "making the plan", split: "splitting a big step", refine: "making names and checks exact", check_plan: "looking for mistakes in the plan", review_plan: "reviewing the plan", write_tests: "writing tests",
  audit_tests: "checking the tests", code: "writing code", review_code: "looking for bugs in the code", write: "writing a document", look: "looking at the page", look_check: "checking a complaint about the page", fix_shared: "repairing the tests", replan: "finding another way", judge: "judging a disputed test", judge_test: "checking whether a test is wrong", answer: "answering a question",
  choose_files: "choosing which files to read", describe_files: "describing the files for the notes", judge_old_test: "checking why an old test fails",
  message: "reading your message", image_prompt: "describing a picture", image_check: "checking a picture", make_image: "drawing a picture", final_check: "comparing the result with your request", progress: "writing itself a note",
};

const count = (d) => `${d.passed} of ${d.total} passed`;
// kind: [group, icon, tone, text]
export function describe(event) {
  const d = event.data;
  switch (event.kind) {
    case "user": return ["chat", "chat", "", d.about ? `${d.about} ${d.text}` : d.text];
    case "say": return ["chat", "chat", "", d.text];
    case "questions": return ["chat", "chat", "", `Asked you ${d.questions?.length === 1 ? "a question" : "some questions"}`];
    case "question_filtered": return ["models", "brain", "", d.asked ? `Worth asking: ${d.question}` : `Decided without asking: ${d.default || d.question}`];
    case "surveyed": return ["files", "file", "good", d.text];
    case "old_test": return ["tests", "flask", "warn", d.outdated ? `Your old test “${d.test}” expected the old behaviour, so it was ${d.corrected ? "updated" : "left alone"}: ${d.reason}` : `The change broke your old test “${d.test}”. It has to be fixed: ${d.reason}`];
    case "plan_ready": return ["plan", "flag", "", `The plan is ready, with ${d.steps} steps`];
    case "approved": return ["plan", "check", "good", "You approved the plan"];
    case "plan_edit": return ["plan", "pencil", "", d.text];
    case "plan_review": return ["plan", "flag", d.verdict === "approve" ? "good" : "warn", `The plan was reviewed: ${d.verdict}`];
    case "split": return ["plan", "flag", "", `Split “${d.title}” into ${d.into?.length} smaller steps`];
    case "model_call": return ["models", "brain", "", `${modelName(d.model)}: ${ROLE[d.role] || d.role} (${d.tokens} tokens, ${d.seconds} s)`];
    case "step_started": return ["steps", "play", "", `${PHASE[d.phase] || d.phase}: ${d.title}`];
    case "attempt": return ["steps", "play", "", `Try ${d.number}${d.limit ? ` of ${d.limit}` : ""}`];
    case "attempt_failed": return ["steps", "cross", "bad", `Try ${d.number} did not work: ${(d.error || "").split("\n")[0]}`];
    case "step_passed": return ["steps", "check", "good", `Done: ${d.title}`];
    case "step_failed": return ["steps", "cross", "bad", `Gave up on: ${d.title}`];
    case "step_skipped": return ["steps", "alert", "warn", `Skipped: ${d.title}, because “${d.because}” did not work`];
    case "replanned": return ["plan", "flag", "warn", `New approach: ${d.cause}`];
    case "tests_written": return ["tests", "flask", "", `Tests written: ${d.file}`];
    case "plan_checked": return ["plan", "flag", d.problems.length ? "warn" : "good", d.problems.length ? `The check found mistakes in the plan: ${d.problems.join(" ")}` : "The check found nothing wrong with the plan"];
    case "tests_checked": return ["tests", "flask", d.verdict === "ok" ? "good" : "warn", d.verdict === "ok" ? "The check found nothing wrong with the tests" : "The check found problems in the tests"];
    case "tests_run": { const early = d.when === "before the code exists" || d.when === "before the change", now = d.when === "before the change" ? "with the old code" : "before the code exists"; return ["tests", "flask", d.ok !== early ? "good" : early ? "warn" : "bad", early ? (d.ok ? `The tests pass ${now}, so they prove nothing` : `The tests fail ${now}, as they should`) : `Tests: ${count(d)}${d.when ? ` (${d.when})` : ""}`]; }
    case "breakages": return ["tests", "flask", d.missed?.length > d.caught?.length ? "warn" : "good", `Broke the code on purpose ${(d.caught?.length || 0) + (d.missed?.length || 0)} times. The tests noticed ${d.caught?.length || 0}`];
    case "tests_improved": return ["tests", "flask", "", d.kept ? "The tests were made stricter" : "Kept the old tests"];
    case "judged": return ["tests", "flask", "", d.right === "test" ? `The test is right: ${d.reason}` : `The test was wrong: ${d.reason}`];
    case "command": return ["commands", d.ok ? "play2" : "alert", d.ok ? "" : "warn", d.ok ? d.command : `${d.command}: ${(d.text || "").split("\n")[0]}`];
    case "blocked": return ["blocked", "shield", "bad", `Blocked: ${d.command ? d.command + ". " : ""}${d.text}`];
    case "file": return ["files", "file", "", `${d.action[0].toUpperCase()}${d.action.slice(1)} ${d.path}`];
    case "picture": return ["files", "image", "", d.kind === "screenshot" ? `Screenshot of ${d.of}` : "Made a picture"];
    case "reviewed": return ["tests", "brain", d.problems.length ? "warn" : "good", d.problems.length ? `The review of the code found: ${d.problems.map((p) => p.wrong).join(" ")}` : "The review of the code found no bugs"];
    case "looked": return ["tests", "image", d.verdict === "ok" ? "good" : "warn", d.verdict === "ok" ? (d.blind ? "The page was measured and used. No model of this job can look at it" : "The page looks right") : `The look of the page needs changes: ${(d.problems || []).join("; ")}`];
    case "web": return ["web", "globe", "", d.search ? `Searched the web: ${d.search}` : `Read ${d.address}`];
    case "snapshot": return ["files", "flag", "", `Save point: ${d.label}`];
    case "undo": return ["files", "back", "warn", `You undid changes to ${d.changes?.length} files`];
    case "halt": return ["steps", d.state === "waiting" ? "alert" : "pause", d.state === "waiting" ? "bad" : "warn", d.text];
    case "warning": return ["steps", "alert", "warn", d.text];
    case "note": return ["steps", "dot", "", d.text];
    case "report": return ["chat", "flag", "good", "Final report"];
    default: return ["steps", "dot", "", event.kind];
  }
}
export const GROUPS = { all: "Everything", steps: "Steps", plan: "Plan", commands: "Commands", files: "Files", tests: "Tests", models: "Models", web: "Web", blocked: "Blocked" };
