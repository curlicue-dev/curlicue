// The chess player thinks here, beside the page, so that the picture never stops.
import { LEVELS, setUp, think } from "./chess.js";
onmessage = ({ data }) => { const g = Object.assign(setUp(), data.game); g.b = Int8Array.from(data.game.b); postMessage({ id: data.id, move: think(g, LEVELS[data.level]) }); };
