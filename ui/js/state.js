// Everything the page knows, and the live connection to the harness.
import { toast } from "./util.js";

export const state = {
  token: "", planning: false, job: null, jobs: [], steps: [], events: [], queue: [], settings: {}, models: {}, latest: {}, gauges: null, speeds: [],
  stream: { thinking: "", reply: "" }, tab: "map", picked: null, scrub: null, online: true, environments: [], projectsFolder: "",
  private: false, holds: false,                                  // private mode, and whether something is in it
};
/** The short view: no Agent, and nothing technical. */
export const simple = () => Boolean(state.settings.simple);
/** Mistakes of the window itself, for a report. Only in memory, and none from private mode. */
export const slips = [];
const slip = (words) => { if (state.private || slips.includes(words) || /^ResizeObserver loop/.test(words)) return; slips.splice(0, Math.max(0, slips.length - 7), words); tell("slip"); };
addEventListener("error", (event) => slip(`${event.message} (${String(event.filename).split("/").at(-1)}:${event.lineno})`)); addEventListener("unhandledrejection", (event) => slip(String(event.reason?.message || event.reason).slice(0, 300)));
const listeners = {};
export const on = (kinds, run) => kinds.split(" ").forEach((kind) => (listeners[kind] ||= []).push(run));
export const tell = (kind, data) => (listeners[kind] || []).forEach((run) => run(data));

export async function get(path, query = {}) {
  const reply = await fetch(`/api/${path}?${new URLSearchParams(query)}`);
  const data = await reply.json().catch(() => ({ error: "Curlicue did not answer." }));
  if (!reply.ok) throw new Error(data.error);
  return data;
}

/** How a map gets its pieces: through the app. The page for the phone has a state.js of its own, where they come another way. */
export const pieces = { from: (address) => ({ url: `${location.origin}/api/map-piece?u=${encodeURIComponent(address)}`, credentials: "same-origin" }), ready() {} };

/** Like post, for what nobody pressed: it does not complain when it fails. */
export const ask = (path, body) => post(path, body, true);
/** quiet: true, or what is called with the problem instead of the usual note at the bottom. */
export async function post(path, body = {}, quiet = false) {
  try {
    const reply = await fetch(`/api/${path}`, { method: "POST", headers: { "Content-Type": "application/json", "X-Token": state.token }, body: JSON.stringify(body) });
    const data = await reply.json();
    if (data.slip) tell("slip");                                // a mistake of ours, and not of the user
    if (!reply.ok) throw new Error(data.error);
    return data;
  } catch (error) {
    const said = error.message === "Failed to fetch" ? "Curlicue did not answer. If this happens again, close it and open it again." : error.message;
    if (typeof quiet === "function") quiet(said); else if (!quiet) toast(said);
    return null;
  }
}

export async function load() {
  const all = await get("everything");
  Object.assign(state, { version: all.version, phone: all.phone, token: all.token, job: all.job, jobs: all.jobs, steps: all.steps, events: all.events, queue: all.queue, settings: all.settings, models: all.models, phases: all.phases, roles: all.roles, second: all.second, secondFrom: all.second_from, unlinked: all.unlinked, update: all.update, sync: all.sync,
    latest: all.latest, stream: all.stream, gauges: all.gauges,
    speeds: all.speeds.length ? all.speeds : all.events.filter((e) => e.kind === "model_call" && e.data.speed).map((e) => ({ time: e.time, speed: e.data.speed })), environments: all.environments, projectsFolder: all.projects_folder, scrub: null });
  if (all.private) state.private = state.holds = true;            // the window was opened again: what is there must not be out of sight
  document.documentElement.dataset.theme = state.settings.theme;
  tell("reload");
}

const refreshQueue = (() => {
  let timer;
  return () => { clearTimeout(timer); timer = setTimeout(async () => { try { state.queue = (await get("queue")).queue; tell("queue"); } catch { /* the next one will do */ } }, 250); };
})();

function receive(message) {
  const kind = message.type;
  if (kind === "event") {
    if (message.job !== state.job?.id || message.id <= (state.events.at(-1)?.id || 0)) return;   // already loaded
    state.events.push(message);
    if (state.events.length > 3000) state.events.splice(0, 500);
    tell("event", message);
  } else if (kind === "job") {
    const index = state.jobs.findIndex((j) => j.id === message.job.id);
    if (index >= 0) Object.assign(state.jobs[index], { title: message.job.title, state: message.job.state });
    if (message.job.id !== state.job?.id) { if (index < 0) return load(); return tell("jobs"); }
    const before = state.job.state;
    state.job = message.job;
    tell("job", before);
    if (before !== message.job.state) refreshQueue();
  } else if (kind === "step") {
    if (message.step.job !== state.job?.id) return;
    const index = state.steps.findIndex((s) => s.id === message.step.id);
    if (index >= 0) state.steps[index] = message.step; else state.steps.push(message.step);
    state.steps.sort((a, b) => a.position - b.position);
    tell("steps", message.step);
    refreshQueue();
  } else if (kind === "step-deleted") {
    state.steps = state.steps.filter((s) => s.id !== message.id);
    tell("steps");
    refreshQueue();
  } else if (kind === "queue") { state.queue = message.queue; tell("queue");
  } else if (["timer", "computer", "coder", "tasks", "other", "makers"].includes(kind)) { tell(kind, message);
  } else if (kind === "gauges") { state.gauges = message; tell("gauges");
  } else if (kind === "stream") { state.stream[message.part] = (state.stream[message.part] + message.text).slice(-20000); tell("stream");
  } else if (kind === "speed") {
    state.latest.speed = message;
    if (message.done && message.speed) state.speeds = [...state.speeds, { time: Date.now() / 1000, speed: message.speed }].slice(-120);
    tell("speed", message);
  } else if (kind === "model") {
    state.latest.model = message;
    if (message.state === "loading" && !message.progress) state.stream = { thinking: "", reply: "" };
    tell("model");
  } else if (kind === "working-on") { state.latest["working-on"] = message; state.stream = { thinking: "", reply: "" }; tell("model"); tell("stream");
  } else if (kind === "settings") { state.settings = message.settings; document.documentElement.dataset.theme = state.settings.theme; tell("settings");
  } else if (kind === "current") { load();
  } else if (kind === "pausing") { tell("pausing");
  } else if (["private", "talk", "easel", "shop", "finder", "engines", "ears", "mouth", "strata", "lend", "folders", "said", "low-memory", "code", "run", "anywhere", "jobs-waiting"].includes(kind)) { if (kind === "jobs-waiting" && message.problem) toast(message.problem); tell(kind, message);
  } else if (kind === "download") { tell("download", message);
  } else if (kind === "update") { state.update = message; tell("update");
  } else if (kind === "phone") { const { type, ...now } = message; state.phone = now; tell("phone"); } else if (kind === "sync") { state.sync = { ...state.sync, ...message, ...(message.state === "off" ? { address: "" } : {}) }; tell("sync"); if (message.changed) { tell("talk", { changed: true }); tell("easel", { changed: true }); } }
}

export function connect() {
  const source = new EventSource("/api/live");
  source.onmessage = (event) => JSON.parse(event.data).forEach(receive);
  source.onopen = () => { if (!state.online) { state.online = true; load().catch(() => {}); } tell("online"); };
  source.onerror = () => { state.online = false; tell("online"); };
}
