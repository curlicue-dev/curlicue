// How the toys are sorted in the Toys section: groups, favourites, and a search that also knows other words for a toy.
import { state } from "./state.js";
import { TOYS } from "./toys.js";

export const GROUPS = {
  Games: "portal clicker slingshot golf guard blackjack poker lastleaf match hands chess patience dice run pinball pegshooter laser coins tetris sandtetris snake bricks space swing hole katamari pegs pool stack merge slice marblerace fight dungeon",
  Puzzles: "hedgehogs curllion pins curldle mahjong cupboard parking cube maze life opening unwrap border guess",
  Physics: "oval rings marbles trampoline dominoes cradle pendulums chaos chain press jelly cloth gears magnet ferro",
  Calm: "tiles fractal corner boat clocks snow rain mirror gold zen lava pond tree swirl water sand wrap popcorn fireworks spiro",
  Music: "loop hop walls marimba harp plate",
  Living: "pet garden creature octopus flock slime foodweb",
  Worlds: "airport train planets planetmaker galaxy pipes",
  "Learning & sorting": "flap cars sort race pie puzzle words",
};
// Other words that somebody may look for
const ALSO = {
  loop: "drum machine beat maker sequencer music grid tune song",
  clicker: "idle incremental cookie tycoon squirrel helpers upgrade",
  oval: "ellipse focus foci whispering gallery waves balls bounce maths",
  pet: "tamagotchi virtual pet acorn feed animal", garden: "plants pots flowers water grow seeds windowsill",
  curllion: "krillion rare answers quiz trivia questions words", tiles: "tessellation tessellating escher pattern hexagons interlocking",
  portal: "portals puzzle cube ball physics rooms teleport", slingshot: "angry birds crows catapult throw tower blocks", pins: "pull the pin lava water nuts rescue",
  golf: "putt ball course hole windmill crazy golf", guard: "tower defence defense td waves beetles forest",
  curldle: "word letters guess five spelling", mahjong: "tiles solitaire shanghai pairs match chinese", cupboard: "organise sort shelf drag kitchen put away calm",
  blackjack: "21 twenty one cards casino dealer chips", poker: "texas holdem cards casino chips bluff", lastleaf: "crazy eights uno cards colours numbers leaves",
  match: "three in a row gems candy swap puzzle acorn leaf berry", hands: "rock paper scissors roshambo", fractal: "mandelbrot zoom infinite maths",
  hedgehogs: "minesweeper mines bombs flags numbers logic leaves garden",
  mirror: "glass pattern colours symmetry gems",
  boat: "steamboat captain wheel old cartoon film ship", run: "platform jump squirrel forest",
  patience: "solitaire klondike cards windows cascade", dice: "die throw roll random number yahtzee",
  chess: "board king queen checkmate", corner: "dvd logo screensaver bounce television", laser: "beam mirror light bounce reflect", pinball: "arcade flipper machine", pegshooter: "peg balls bucket cannon",
  coins: "arcade money gold machine penny",
  rain: "window drops water weather night fog glass city",
  snow: "snowflake ice winter frost crystal",
  clocks: "clock time watch hands",
  gold: "kintsugi vase pot pottery break shatter smash",
  plate: "chladni sand vibration cymatics sound",
  katamari: "katamari damacy roll", hole: "hole.io city", swing: "stickman hook rope", parking: "unblock me rush hour cars parking lot escape", foodweb: "bacteria mould train tokyo network", airport: "planes atc tower", magnet: "paperclips metal", ferro: "ferrofluid spikes",
  opening: "doors layers open", unwrap: "presents gifts wrapping", flap: "flappy bird ai learn", cars: "ai learn race track", guess: "prediction ai", pegs: "plinko pachinko", cube: "rubik", space: "invaders", bricks: "breakout arkanoid", merge: "suika 2048 melon", slice: "fruit ninja", wrap: "bubbles pop",
  hop: "song ball notes", walls: "song ball notes diagonal", fight: "balls weapons battle", press: "crush clone multiply", life: "conway cells", pendulums: "waves", chaos: "double pendulum", galaxy: "stars space black hole", planets: "stars space orbit gravity", swirl: "ink fluid", creature: "dots", train: "landscape", dungeon: "hero roguelike", rings: "escape balls",
};
const read = (key, usual) => { try { return JSON.parse(localStorage.getItem(key)) ?? usual; } catch { return usual; } }, keep = (key, value) => { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* then only until the page is closed */ } };
const byName = (a, b) => TOYS[a].name.localeCompare(TOYS[b].name), sorted = {};
for (const [group, list] of Object.entries(GROUPS)) sorted[group] = list.split(" ").filter((n) => TOYS[n]).sort(byName);
const placed = new Set(Object.values(sorted).flat());
export const homeless = Object.keys(TOYS).filter((n) => !placed.has(n));       // a new toy that nobody sorted yet still shows up
if (homeless.length) sorted.Other = homeless.sort(byName);

let loved = read("toys-loved", []).filter((n) => TOYS[n]);
export const isLoved = (name) => loved.includes(name);
export function love(name) { loved = isLoved(name) ? loved.filter((n) => n !== name) : [...loved, name]; keep("toys-loved", loved); }
/** New: it came with this series of versions. since is the first one that had it, so 1.16 stands for 1.16.0, 1.16.1 and so on. */
export const isNew = (name) => Boolean(TOYS[name].since) && TOYS[name].since === String(state.version || "").split(".").slice(0, 2).join(".");
const fresh = () => Object.keys(TOYS).filter(isNew).sort(byName);
export const groups = () => ["All", ...(fresh().length ? ["New"] : []), "Favourites", ...Object.keys(sorted)];
export const inGroup = (group) => (group === "All" ? Object.keys(TOYS).sort(byName) : group === "New" ? fresh() : group === "Favourites" ? [...loved].sort(byName) : sorted[group] || []);
export const groupOf = (name) => Object.keys(sorted).find((g) => sorted[g].includes(name));
export const lastGroup = () => { const g = read("toys-group", "All"); return groups().includes(g) ? g : "All"; };
export const keepGroup = (group) => keep("toys-group", group);
/** The best matches first: the name begins with it, a word in it does, or it stands anywhere. */
export function find(text) {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  const worth = (n) => { const name = TOYS[n].name.toLowerCase(), all = `${name} ${ALSO[n] || ""} ${groupOf(n).toLowerCase()}`, more = `${all} ${TOYS[n].hint.toLowerCase()}`; let sum = 0; for (const w of words) { const v = name.startsWith(w) ? 4 : ` ${all}`.includes(` ${w}`) ? 3 : all.includes(w) ? 2 : ` ${more}`.includes(` ${w}`) ? 1 : 0; if (!v) return 0; sum += v; } return sum; };
  return Object.keys(TOYS).map((n) => [n, worth(n)]).filter(([, v]) => v).sort((a, b) => b[1] - a[1] || byName(a[0], b[0])).map(([n]) => n);
}
