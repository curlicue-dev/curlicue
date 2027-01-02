// "Find my best model": one question, one suggestion, and then it does everything by itself.
import { h, icon, onFrame, size, speedWords, toast } from "./util.js";
import { get, on, post, simple, state } from "./state.js";
import { chatWith } from "./talk.js";
import { lookAtShare, lookForChip, shareCard } from "./share.js";
import { copy } from "./markdown.js";

const GOALS = [["all", "chat", "A bit of everything", "Questions, writing, ideas"], ["code", "code", "Writing code", "Programs and web pages"], ["small", "fast", "Quick answers", "Fast, and still good"], ["pictures", "image", "Making pictures", "It draws what you describe"]];
const WAITS = { busy: "It goes on when nothing else runs.", away: "It goes on by itself when you are away from the computer for two minutes.", power: "It goes on when the computer is plugged in.", online: "No connection just now. It tries again by itself." };
let now = { state: "off" }, load = {}, looked = false, watching = new Set();
const redraw = onFrame(() => { watching = new Set([...watching].filter((draw) => draw() !== false)); });
export const finding = () => now;
export async function lookAtFinder() { try { now = await get("finder"); } catch { /* the next message brings it */ } looked = true; redraw(); }
lookAtShare().then(() => redraw());
setTimeout(() => lookForChip().then(redraw), 4000);                            // after everything that the start needs
on("finder", (message) => {
  const over = now.state === "on" && message.state === "done";
  now = message;
  if (over) toast("Curlicue found out what is best for this computer.");
  redraw();
});
on("engines", (message) => { now = { ...now, engine: message.doing }; redraw(); if (!message.doing) lookForChip().then(redraw); });      // a program that has just come can be asked for the first time
on("shop", (message) => { if (message.load) { load = message.load; redraw(); } });

/** How long it still takes. Nobody knows that to the minute, so it does not look like it. */
export const lasts = (seconds) => {
  const min = seconds / 60, near = Math.max(1, min < 10 ? Math.round(min) : min < 60 ? Math.round(min / 5) * 5 : Math.round(min / 10) * 10), hours = Math.floor(near / 60), rest = near % 60;
  return `about ${[hours && `${hours} h`, (rest || !hours) && `${rest} min`].filter(Boolean).join(" ")}`;
};
/** How fast, in words that need no explaining. */
export const pace = (speed) => speed >= 25 ? "Answers faster than you can read" : speed >= 10 ? "Answers about as fast as you read" : speed >= 5 ? "Answers a little slower than you read" : "Answers slowly";
const faster = (r) => r?.plain > 1.05 ? `${r.plain.toFixed(1).replace(/\.0$/, "")} times as fast as without any settings` : r?.gain > 1.05 ? `${r.gain.toFixed(1).replace(/\.0$/, "")} times as fast as when it arrived` : "It was already as fast as it gets here";
/** Is there a private repository of their own? Only that gets the answers of the tests. */
const own = () => Boolean(state.sync?.address && !state.sync.locked);
const named = (key) => now.models.find((m) => m.key === key)?.name || "";

/** The result as text, to send to somebody. It leaves this computer only when you paste it somewhere. */
function resultText() {
  const g = state.gauges, own = g?.gpu_own ? `, ${size(g.gpu_total * 2 ** 20)} on the graphics card` : "", jobs = { chat: "chatting", code: "writing code", quick: "speed" };
  return [`Curlicue ${state.settings.news || ""}: the best model here`.replace(" :", ":"), g && `Memory: ${size(g.ram_total * 2 ** 20)}${own}`, `Asked for: ${GOALS.find(([key]) => key === now.goal)?.[2] || now.goal}`, ...Object.entries(jobs).map(([key, what]) => now.chosen[key] && `Best for ${what}: ${named(now.chosen[key])}`), "",
    ...now.models.map((m) => { const r = now.found[m.key]; return m.failed ? `${m.name}: ${m.big ? "too big to run" : "did not run well"}` : `${m.name}: ${[r?.speed && `${Math.round(r.rates?.now || r.speed)} tokens a second`, r?.plain ? `${r.plain}x as fast as plain llama.cpp` : r?.gain && `${r.gain}x as fast as when it arrived`, r?.of && `${r.right} of ${r.of} right`, r?.knows != null && `knowledge ${Math.round(r.knows * 100)}%`, r?.solved != null && `coding ${Math.round(r.solved * 100)}%`].filter(Boolean).join(", ")}`; })].filter((line) => line || line === "").join("\n");
}

/** others: draws the full list, for "Show others". chat(key): opens the chat. begun(): something is on its way. */
export function finderPanel({ others, pictures, chat = (key) => state.unlinked ? post("open-again") : chatWith(key), begun = () => {}, closed = () => false }) {
  const box = h("section", { class: "finder", "aria-live": "polite" });
  let there = false, opened = false, goal = "", offer = null, problem = "", listed = false, seen = "", helpers = true, send = true, second = false, build = false, asking = false, brought = false, chosen = new Set();
  const act = (what, more) => async () => { const made = await post("finder", { do: what, ...more }); if (made) { now = made; redraw(); } return made; };
  async function choose(which) {
    goal = which; offer = null; listed = false; problem = ""; draw(true);
    if (which === "pictures") return;
    try { offer = await get("finder-offer", { goal: which }); chosen = new Set(offer.here.filter((m) => m.chosen).map((m) => m.key)); } catch (error) { problem = error.message; }
    draw(true);
  }
  const again = () => now.last && h("button", { class: "quiet", title: "The last comparison, as it was", onclick: async () => { if (await act("back")()) { goal = ""; asking = false; draw(true); } } }, icon("back"), "Back to the last result");
  const another = async () => { if (await act("forget")()) toast("The result is put aside, and nothing is lost.", async () => { if (await act("back")()) { goal = ""; draw(true); } }, "Bring it back"); };
  const begin = (fetch) => async () => { if (await act("start", { goal, get: fetch, keys: [...chosen], helpers, send: send && own(), strata: second && Boolean(theirs().length), build: build && Boolean(offer.engine) })()) { goal = ""; offer = null; begun(); draw(true); } };

  /** The models that Strata could help with: too big for the graphics card, and made of parts that can be shared out. */
  const theirs = () => { const s = offer?.strata; return s ? [...(s.pick && offer.pick ? [offer.pick.name] : []), ...offer.here.filter((m) => chosen.has(m.key) && s.for.includes(m.key)).map((m) => m.name)] : []; };
  const helping = () => h("label", { class: "row small muted" }, h("input", { type: "checkbox", checked: helpers, onchange: (event) => { helpers = event.target.checked; } }), h("span", {}, "Look on Hugging Face for a helper for each: a small file that guesses ahead. With one, a model can be much faster."));
  /** Other programs to compare with. Few people need them, so they start off, and in Simple they are folded. */
  function engines() {
    const e = offer.engine, rows = [
      e && h("label", { class: "row small muted" }, h("input", { type: "checkbox", checked: build, onchange: (event) => { build = event.target.checked; } }), h("span", {}, simple() ? "Also try the version made for my graphics card. It can be faster, or not. " : `Also try llama.cpp with ${e.name}, the build made for your graphics card, against the usual one. `,
        e.here ? "It is here already." : `It comes from ${simple() ? "its makers" : "the makers of llama.cpp"} on GitHub, up to ${e.megabytes} MB. If it is not faster here, it is removed again.`)),
      theirs().length > 0 && h("label", { class: "row small muted" }, h("input", { type: "checkbox", checked: second, onchange: (event) => { second = event.target.checked; } }), h("span", {}, simple()
          ? `Also try ${theirs().join(", ")} with Strata, another program that runs models. It can be faster, or not. ` : `Also run ${theirs().join(", ")} with Strata, a second engine for models that are too big for the graphics card, and compare speed and answers. `,
          offer.strata.here ? "It is here already. Its first start can take long." : `It is free and comes from its makers on GitHub: ${offer.strata.megabytes} MB now, and ${offer.strata.engine} at the first start. You can remove it again under Models.`))];
    const some = rows.some(Boolean), help = simple() && chosen.size > 0;
    if (!some && !help) return null;
    const inside = [help && helping(), some && h("p", { class: "small" }, "If you don't know what these mean, leave them unchecked."), rows];
    return simple() ? h("details", { class: "more-engines" }, h("summary", { class: "small" }, "More options"), inside) : h("div", { class: "more-engines" }, inside);
  }
  function question() {
    if (closed() && !opened) return [h("div", { class: "row wrap" }, h("div", { class: "grow" }, h("h2", {}, "Which model is best here?"), h("p", { class: "muted small" }, "Curlicue can find out by itself, and make it as fast as it gets.")), again(), h("button", { class: "main", onclick: () => { opened = true; draw(true); } }, icon("fast"), "Find my best model"))];
    const more = shareCard(() => draw(true));                    // first of all, because it decides which models fit
    if (more) return more;
    if (simple() && !asking) { if (looked && (state.settings.picked || !document.querySelector(".tour"))) setTimeout(() => { if (!goal && now.state === "off") choose("all"); }); return [h("span", { class: "checking muted", role: "status" }, h("i"), "Looking at your computer")]; }      // one thing less to decide. Only the two cards of the first start are waited for: whoever came before them, or closed them, goes on
    return [h("h2", {}, "What do you want it for?"), h("p", { class: "muted" }, "Curlicue looks at your computer and finds the model that suits it. A model is the part that thinks. It stays on your computer."),
      h("div", { class: "goals" }, GOALS.map(([key, sign, name, about]) => h("button", { class: "goal", onclick: () => choose(key) }, icon(sign), h("b", {}, name), h("span", { class: "small muted" }, about)))), again()];
  }
  function suggestion() {
    const back = h("button", { class: "quiet", onclick: () => { goal = ""; asking = true; draw(true); } }, simple() && !asking ? "I want something else" : [icon("back"), "Back"]);
    if (goal === "pictures") return [h("div", { class: "row" }, h("h2", { class: "grow" }, "To make pictures"), back), pictures()];
    if (problem) return [h("div", { class: "line warn" }, icon("alert"), problem), h("div", { class: "row" }, h("button", { onclick: () => choose(goal) }, "Try again"), back)];
    if (!offer) return [h("span", { class: "checking muted", role: "status" }, h("i"), "Looking at your computer")];
    const short = offer.pick ? offer.pick.bytes + 3 * 2 ** 30 - offer.free : 0;      // 3 GB of the disk stay free, or Windows itself gets into trouble
    const p = offer.pick, all = offer.here, have = all.filter((m) => chosen.has(m.key)), twin = offer.twin;
    return [
      h("div", { class: "row" }, h("h2", { class: "grow" }, p ? "This one suits your computer" : all.length > 1 ? "You have good ones already" : "You have the right one already"), back),
      p && h("article", { class: "first-card best" }, h("h3", {}, p.name), h("p", {}, `${p.about}.`),
        p.fits_here !== "good" && h("div", { class: "line warn small" }, icon("alert"), p.shared ? "A part of it runs in the computer's memory, so it is slower than others. It writes the best code." : p.fits_here === "big" ? "This computer has little memory, so it will answer slowly." : "It only just fits, so close big programs while you use it."),
        h("p", { class: "small faint num" }, `${size(p.bytes)} to download, once. ${size(offer.free)} of your disk is free.`, offer.fetch_program && " The program that runs it comes along, about 30 MB."),
        h("p", { class: "small" }, `Everything together takes ${lasts(offer.minutes * 60)}, depending on your connection. You can pause it, and it goes on where it was if anything breaks off.`)),
      short > 0 && h("div", { class: "line warn small" }, icon("alert"), h("span", { class: "grow" }, `The disk is too full for it. Free about ${size(short)} first: empty the recycle bin, or remove a big game or some videos.`), h("button", { class: "small", onclick: () => post("open-storage") }, "Show what is big"), h("button", { class: "small", onclick: () => choose(goal) }, "Look again")),
      p && short <= 0 && offer.better && h("div", { class: "line small" }, icon("alert"), h("span", { class: "grow" }, `Your computer could run a better one, ${offer.better.name}, but the disk is too full for it. Free about ${size(offer.better.wants)} first if you want that one, or go on with this.`), h("button", { class: "small", onclick: () => post("open-storage") }, "Show what is big"), h("button", { class: "small", onclick: () => choose(goal) }, "Look again")),
      p && twin && h("div", { class: "line warn small" }, icon("alert"), h("span", { class: "grow" }, twin.how === "loose" ? `You seem to have this one on your disk already: ${twin.name}. Then nothing has to be downloaded.` : `You have ${twin.name} already, but that size is too big to run well here. This one is smaller.`),
        twin.how === "loose" && h("button", { class: "small", onclick: async () => { if (await post("shop-link", { path: twin.path })) { brought = true; choose(goal); } } }, "Use the one I have")),
      offer.elsewhere?.length > 0 && h("div", { class: "loose" }, h("p", { class: "small" }, `You have ${offer.elsewhere.length > 1 ? "models" : "a model"} from ${[...new Set(offer.elsewhere.map((f) => f.from))].join(" and ")} already. Curlicue can use ${offer.elsewhere.length > 1 ? "them" : "it"} too, without another download.`),
        offer.elsewhere.map((f) => h("div", { class: "size-row" }, h("span", { class: "grow break small" }, f.name), h("span", { class: "num small faint" }, size(f.mb * 2 ** 20)), h("button", { class: "small", onclick: async (event) => { event.target.disabled = true; if (await post("shop-link", { path: f.path })) { brought = true; choose(goal); } else event.target.disabled = false; } }, "Use it")))),
      all.length > 1 && h("div", {}, h("p", { class: "small muted" }, "Choose which to compare. Each takes 10 to 30 minutes, and the slow part waits until you are away."), h("div", { class: "row wrap", role: "group", "aria-label": "Models to compare" }, all.map((m) => h("button", { class: "chip", "aria-pressed": String(chosen.has(m.key)), onclick: () => { if (!chosen.delete(m.key)) chosen.add(m.key); draw(true); } }, m.name, m.over && h("span", { class: "faint" }, " (big)")))), all.some((m) => m.over) && h("p", { class: "small faint" }, "(big): larger than the graphics memory. Some of these are still quick, others are slow.")),
      all.length < 2 && have.length > 0 && h("p", { class: "muted" }, p && brought ? `${have.map((m) => m.name).join(", ")} is ready to use.` : p ? `It is compared with what you have: ${have.map((m) => m.name).join(", ")}.` : have.length > 1 ? `Curlicue finds out which is best for what: ${have.map((m) => m.name).join(", ")}.` : `Curlicue makes ${have[0].name} as fast as it can be here.`),
      !simple() && have.length > 0 && helping(),
      engines(),
      have.length + (p ? 1 : 0) > 1 && own() && h("label", { class: "row small muted" }, h("input", { type: "checkbox", checked: send, onchange: (event) => { send = event.target.checked; } }), h("span", {}, "Put everything they answer and write in the test into my private repository, so I can read it later.")),
      !offer.program && h("div", { class: "line warn" }, icon("alert"), "The program that runs models is missing. Run the installer again while you are online."),
      h("div", { class: "row wrap" }, brought && p && have.length > 0 ? [h("button", { class: "main", disabled: !offer.program, onclick: begin(false) }, icon("fast"), have.length > 1 ? "Start with mine" : `Start with ${have[0].name}`), h("button", { disabled: !offer.program || short > 0, onclick: begin(true) }, "Get the suggested one too")]
        : [h("button", { class: "main", disabled: !offer.program || short > 0 || !(p || have.length), onclick: begin(Boolean(p)) }, icon(p ? "save" : "fast"), p ? simple() ? "Set it up" : "Get this one" : have.length > 1 ? "Compare them" : "Make it fast"),
          p && have.length > 0 && h("button", { disabled: !offer.program, onclick: begin(false) }, have.length > 1 ? "Only compare what I have" : "Only use what I have")],
        others && (!simple() || asking) && h("button", { class: "quiet", "aria-expanded": String(listed), onclick: () => { listed = !listed; draw(true); } }, listed ? "Hide the others" : "Show others"), again()),
      listed && others()];
  }
  /** What to do about the computer meanwhile, in one or two sentences. */
  function advice() {
    if (now.step === "get" || now.engine) return "You can use the computer meanwhile. If you close Curlicue, it goes on when you open it again.";
    if (now.waits === "away") return `Next it is made faster. That measures the speed, so nobody should use the computer then. Press Do it now if you can leave it alone for ${lasts(now.left)}. Or just carry on: it starts by itself when you are away for two minutes.`;
    if (now.waits) return WAITS[now.waits];
    if (now.step === "check") return "It is being tried out. This takes a minute or two.";
    return now.now ? "Please leave the computer alone until this is done, or press Pause if you need it. Other work makes the results wrong." : "It works because you are away. When you come back it stops, and goes on later by itself.";
  }
  function working() {
    const item = now.models.find((m) => m.steps.some((s) => s.state === "now")) || now.models.find((m) => !m.failed && m.steps.some((s) => s.state !== "done")), usable = now.models.find((m) => m.usable), getting = now.step === "get" && ["running", "checking"].includes(load.state);
    const inner = getting && load.total ? load.done / load.total : 0, left = getting && load.speed ? (load.total - load.done) / load.speed : 0, stopped = now.state === "stopped";
    const kinds = ["get", "check", "guess", "tune", "strata", "know", "code"].filter((id) => now.models.some((m) => m.steps.some((s) => s.id === id)));      // a column for each, so that the steps of all stand in line
    return [
      h("div", { class: "row" }, h("h2", { class: "grow" }, stopped ? now.problem ? "It could not go on" : "Paused" : usable && !["", "away"].includes(now.waits) ? "You can start. The rest happens by itself" : usable && !now.waits ? "Making it faster" : usable ? "You can start. The rest happens by itself" : "Getting your model ready"), !stopped && h("button", { class: "quiet", onclick: act("stop") }, icon("pause"), "Pause")),
      h("div", { class: "bar", role: "progressbar", "aria-label": "Everything together", "aria-valuenow": Math.round((now.part + now.weight * inner) * 100), "aria-valuemin": 0, "aria-valuemax": 100, vars: { "--part": now.part + now.weight * inner } }, h("i")),
      h("div", { class: "find-rows", vars: { "--steps": kinds.length } }, now.models.map((m) => h("div", { class: "find-row" }, h("b", { class: "break" }, m.name), m.failed ? h("span", { class: "small muted" }, m.big ? "Too big to run here, so it is left out" : "Does not run well here, so it is left out") : h("span", { class: "small find-steps" }, m.steps.map((s) => h("span", { class: s.state, title: m.before?.includes(s.id) ? "From an earlier test, which still holds" : null, vars: { "--at": kinds.indexOf(s.id) + 1 } }, s.state === "done" ? icon("check") : h("i"), s.name)))))),
      !stopped && now.left > 0 && h("p", { class: "small muted num" }, `${now.waits ? `Then ${lasts(now.left)} of work` : `${lasts(now.left).replace(/^a/, "A")} left`}${now.sure || now.models.length < 2 ? "." : ". A first guess: it gets more exact after the first model."}`),
      now.models.filter((m) => m.missed).map((m) => h("p", { class: "small muted" }, `${m.name} without Strata: ${m.missed}`)),
      now.engine && !stopped && h("p", { class: "small faint num" }, `${now.engine.kind === "vulkan" ? "The program that runs models" : "The version for your graphics card"}: ${now.engine.doing.toLowerCase()}, ${Math.round(now.engine.part * 100)}%`),
      now.build_problem && h("p", { class: "small muted" }, `Without the version for your graphics card: ${now.build_problem}`),
      getting && !stopped && h("p", { class: "small faint num" }, load.total ? [`${size(load.done)} of ${size(load.total)}`, !simple() && left && (left > 90 ? `about ${Math.round(left / 60)} min left` : `about ${Math.max(1, Math.round(left))} s left`)].filter(Boolean).join(" · ") : "Starting the download"),
      stopped ? h("div", { class: `line ${now.problem ? "warn" : ""} small` }, icon(now.problem ? "alert" : "pause"), now.problem ? `${now.problem} What is done is kept. Press Go on to try again.` : "What is done is kept, also if you close Curlicue. Press Go on when you like.") : h("div", { class: "line small" }, icon(now.now && !now.waits && now.step !== "get" ? "alert" : "clock"), h("span", {}, advice())),
      h("div", { class: "row wrap" }, usable && h("button", { class: "main", onclick: () => chat(usable.key) }, icon("chat"), "Start chatting"), stopped && h("button", { class: usable ? "" : "main", onclick: act("go_on") }, icon("play"), "Go on"),
        !stopped && ["away", "power"].includes(now.waits) && h("button", { onclick: act("hurry") }, icon("fast"), "Do it now"), stopped && h("button", { class: "quiet", onclick: act("forget") }, "Start over"))];
  }
  const copying = () => h("button", { class: "quiet", onclick: () => copy(resultText()) }, icon("copy"), "Copy result");
  function everyone() {
    const part = (v) => v == null ? "–" : `${Math.round(v * 100)}%`, rows = now.models.map((m) => [m, now.found[m.key]]).filter(([m, r]) => r && !(m.failed && m.big)), big = now.models.filter((m) => m.big);
    return h("details", { class: "compare" }, h("summary", {}, "All results"), h("div", { class: "table-box" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Model"), ["Knowledge", "Programs solved", "Speed"].map((name) => h("th", { class: "num" }, name)))),
      h("tbody", {}, rows.map(([m, r]) => h("tr", {}, h("td", {}, m.name), h("td", { class: "num" }, part(r.knows)), h("td", { class: "num" }, r.asked ? `${r.programs} of ${r.asked}` : "–"), h("td", { class: "num" }, simple() ? `${Math.max(1, Math.round((r.rates?.now || r.speed) / 1.3))} words a second` : `${Math.round(r.rates?.now || r.speed)} tokens a second`))), big.map((m) => h("tr", {}, h("td", {}, m.name), h("td", { colspan: 3 }, "Too big to run here")))))), simple() && copying());
  }
  function result() {
    const { chat: talk, code, quick } = now.chosen, one = new Set([talk, code, quick]).size === 1, jobs = one ? [[talk, "For everything"]] : [[talk, "For chatting"], [code, "For writing code"], [quick, "For speed"]];
    return [h("h2", {}, "This is best on your computer"),
      h("div", { class: "firsts" }, jobs.map(([key, what]) => { const r = now.found[key]; return h("article", { class: "first-card" }, h("span", { class: "small muted" }, what), h("h3", {}, named(key)), h("p", { class: "find-speed num" }, speedWords(r?.rates, simple()) || null), h("p", { class: "small" }, `${pace(r?.speed || 0)}.`),
        r?.tuned && h("p", { class: "small find-gain" }, Math.max(r.gain || 0, r.plain || 0) > 1.05 && icon("fast"), `${faster(r)}.`), h("div", { class: "row card-foot" }, h("button", { class: key === talk ? "main" : "", onclick: () => chat(key) }, icon("chat"), "Chat"))); })),
      !one && h("p", { class: "small faint" }, simple() ? "Each one had to answer questions and write small programs on this computer. When two were nearly equal, the faster one was chosen." : "Found with 54 questions and up to 16 programs that they had to write on this computer. The programs get harder one by one. A model gets two tries at each, and stops at the first that it cannot solve. Right at once counts twice as much. When two are nearly equal, the faster one is chosen. For speed, only models with good answers count."),
      now.build === "slower" && h("p", { class: "small faint" }, "The version of the program for your graphics card was tried too. It was not faster here, so it is gone again."),
      (now.models.length > 1 || simple()) && everyone(),
      h("div", { class: "row wrap" }, !one && h("button", { onclick: async () => { if (await act("use")()) { localStorage.setItem("talk-model", talk); localStorage.setItem("coder-model", code); toast("Chat and Code use these now."); } } }, icon("check"), "Use these everywhere"), !simple() && copying(), own() && h("button", { class: "quiet", title: "Everything the models answered in this test, into your own private repository.", onclick: async (e) => { const b = e.currentTarget; b.disabled = true; const done = await post("send-answers"); b.disabled = false; if (done) toast(done.sent ? "The full answers are in your private repository." : "No connection just now. They go along with the next sync."); } }, icon("send"), "Send full answers to my sync"), h("button", { class: "quiet", onclick: another }, "Look for another"))];
  }
  function draw(forced) {
    if (!box.isConnected && there) return false;                 // the page was left
    there = there || box.isConnected;
    const next = JSON.stringify([now, looked, simple(), goal, load.state, load.done, state.unlinked, closed()]);
    if (!forced && next === seen) return true;
    const focus = seen && box.contains(document.activeElement) ? document.activeElement.textContent : "";
    seen = next;
    box.replaceChildren(...(goal ? suggestion() : now.state === "off" ? question() : now.state === "done" ? result() : working()).flat(Infinity).filter(Boolean));
    if (focus) [...box.querySelectorAll("button")].find((b) => b.textContent === focus)?.focus({ preventScroll: true });
    return true;
  }
  draw(true);
  watching.add(draw);
  lookAtFinder();
  return Object.assign(box, { redraw: () => draw(true) });
}
