// The endless fractal is counted here, beside the page, a few rows at a time and on several processors at once. It sends back a place on the ring of colours for every dot.
import { rows } from "./fractal.js";
onmessage = ({ data }) => { const out = rows(data); postMessage({ id: data.id, from: data.from, out }, [out.buffer]); };
