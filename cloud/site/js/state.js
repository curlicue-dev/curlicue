// What the shared scripts of the app ask for, on the phone. In the app itself ui/js/state.js does this; here the PC answers over the locked line.
import { toast } from "./util.js";

const hears = new Map(), open = new Map(); let way = null, count = 0;
export const state = { latest: {}, private: false, chat: "" };     // chat: the one that is open
export const on = (kind, run) => { hears.set(kind, [...(hears.get(kind) || []), run]); };
export const tell = (kind, data) => { for (const run of hears.get(kind) || []) run(data); };
/** to: { say(what, more), ready() }, the line to the PC. */
export function line(to) { way = to; }
/** The PC has answered a question. */
export function answer({ ask: which, data, problem }) { const w = open.get(which); if (!w) return; open.delete(which); clearTimeout(w.timer); if (problem) w.no(new Error(problem)); else w.yes(data); }
export function ask(what, more, seconds = 45) {
  if (!way?.ready()) return Promise.reject(new Error("Your PC cannot be reached just now."));
  const which = String(++count);
  return new Promise((yes, no) => { open.set(which, { yes, no, timer: setTimeout(() => { open.delete(which); no(new Error("No answer from your PC.")); }, seconds * 1000) }); way.say(what, { ...more, ask: which }); });
}

const WAYS = {
  "run-code": ({ code }) => ask("run", { id: state.chat, code }, 60),
  "code-type": ({ id, text }) => way.say("type", { id, text }),
  "map-find": ({ places }) => ask("find", { places }),
  "timer-set": ({ key, end }) => way.say("timer", { key, end }),
  "timer-drop": ({ key }) => way.say("timer", { key }),
};
export async function post(path, body = {}, quiet = false) {
  try { return await WAYS[path]?.(body) ?? null; } catch (error) { if (typeof quiet === "function") quiet(error.message); else if (!quiet) toast(error.message); return null; }
}
export const get = async () => null, simple = () => false;

/** The PC fetches the pieces of a map, so the map service never hears of this phone. */
export const pieces = {
  from: (address) => ({ url: `pc://${address.slice(8)}` }),
  ready(all) {
    all.addProtocol("pc", async ({ url, type }) => {
      const { piece } = await ask("piece", { address: `https://${url.slice(5)}` }), bytes = Uint8Array.from(atob(piece), (c) => c.charCodeAt(0));
      return { data: type === "json" ? JSON.parse(new TextDecoder().decode(bytes)) : type === "string" ? new TextDecoder().decode(bytes) : bytes.buffer };
    });
  },
};
