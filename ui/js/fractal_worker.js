// The endless fractal is counted here, beside the page, a few rows at a time and on several processors at once.
import { strip } from "./fractal.js";
onmessage = ({ data }) => { const out = strip(data); postMessage({ id: data.id, from: data.from, out }, [out.buffer]); };
