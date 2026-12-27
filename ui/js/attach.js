// Files that go with a message. Pictures are made smaller, everything else becomes text. All of it happens on this computer.
import { post } from "./state.js";
import { wav } from "./voice.js";

const TEXTS = /\.(txt|md|csv|tsv|json|jsonl|xml|ya?ml|toml|ini|cfg|log|py|pyw|js|mjs|ts|tsx|jsx|css|java|kt|c|h|cpp|hpp|cs|go|rs|rb|php|sh|bat|ps1|sql|r|lua|swift|tex|srt|vtt|svg)$/i;
const SOUNDS = /\.(mp3|m4a|wav|ogg|oga|opus|flac|aac|webm|mp4|mov|m4v)$/i;
const BIGGEST = 30 * 2 ** 20, SCANS = 6;             // bytes of a document, and pages of a scan that go along as pictures
export const PICTURES = 8;

async function base64(blob) {
  const url = await new Promise((done, failed) => { const reader = new FileReader(); reader.onload = () => done(reader.result); reader.onerror = failed; reader.readAsDataURL(blob); });
  return url.slice(url.indexOf(",") + 1);
}

/** Makes a picture small enough to send and for the model to read. */
async function shrink(blob) {
  const picture = await createImageBitmap(blob), scale = Math.min(1, 1024 / Math.max(picture.width, picture.height));
  const canvas = new OffscreenCanvas(Math.max(1, Math.round(picture.width * scale)), Math.max(1, Math.round(picture.height * scale))), pen = canvas.getContext("2d");
  pen.fillStyle = "#fff"; pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
  return `data:image/jpeg;base64,${await base64(await canvas.convertToBlob({ type: "image/jpeg", quality: 0.85 }))}`;
}

/** The words of a page, with a new line where the PDF has one. */
function pageText(content) {
  let out = "", low = null;
  for (const item of content.items) {
    if (item.str === undefined) continue;
    const y = item.transform[5], tall = Math.abs(item.transform[3]) || item.height || 10;
    if (low !== null && out && !out.endsWith("\n") && Math.abs(y - low) > tall * 1.7) out += "\n";
    out += item.str + (item.hasEOL ? "\n" : "");
    if (item.str.trim()) low = y;
  }
  return out.replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}

let library = null;
async function pdf(file, letters, pictures, tell) {
  library ||= await import("/pdf/pdf.js");
  library.GlobalWorkerOptions.workerSrc = "/pdf/pdf.worker.js";
  const task = library.getDocument({ data: await file.arrayBuffer(), useWasm: false, wasmUrl: "/pdf/", disableFontFace: true, enableXfa: false, stopAtErrors: false });
  let doc;
  try { doc = await task.promise; } catch (error) { throw new Error(error.name === "PasswordException" ? `${file.name} has a password. Save a copy without one first.` : `${file.name} cannot be read. It may be damaged.`); }
  try {
    const parts = [], scans = [];
    let size = 0, empty = 0, read = 0;
    for (let n = 1; n <= doc.numPages && size < letters; n++) {
      if (n % 10 === 1) tell(`Reading page ${n} of ${doc.numPages}`);
      const page = await doc.getPage(n), text = pageText(await page.getTextContent());
      if (text.length < 15) { empty++; if (scans.length < Math.min(SCANS, pictures)) scans.push(n); }
      const part = `[Page ${n}]\n${text}\n`;
      if (parts.length && size + part.length > letters) break;
      parts.push(part.slice(0, letters)); size += part.length; read = n;
      page.cleanup();
    }
    const images = [], scanned = empty > read / 2;
    if (scanned) for (const n of scans) {
      tell(`Page ${n} is a scan, so it goes along as a picture`);
      const page = await doc.getPage(n), plain = page.getViewport({ scale: 1 }), view = page.getViewport({ scale: 1400 / Math.max(plain.width, plain.height) });
      const canvas = new OffscreenCanvas(Math.round(view.width), Math.round(view.height));
      await page.render({ canvas: null, canvasContext: canvas.getContext("2d"), viewport: view, background: "#fff" }).promise;
      images.push(`data:image/jpeg;base64,${await base64(await canvas.convertToBlob({ type: "image/jpeg", quality: 0.8 }))}`);
      page.cleanup();
    }
    const words = parts.join("\n"), some = empty < read;
    if (!some && !images.length) throw new Error(`${file.name} is a scan, and there is no room for more pictures in this message.`);
    const note = scanned ? `a scan, ${images.length} of ${doc.numPages} pages as pictures` : read < doc.numPages ? `the first ${read} of ${doc.numPages} pages` : `${doc.numPages} page${doc.numPages > 1 ? "s" : ""}`;
    return { images, file: some || !images.length ? { name: file.name, text: read < doc.numPages ? `${words}\n[Only the first ${read} of ${doc.numPages} pages fit.]` : words, note } : null, note };
  } finally { task.destroy(); }
}

/** Reads one file: {images, file: {name, text, note}}. letters and pictures: how much still fits. Throws an Error that can be shown. */
export async function attach(file, { letters, pictures, tell, hears }) {
  const name = file.name || "file", isText = TEXTS.test(name) || (file.type.startsWith("text/") && !/\.(html?|rtf)$/i.test(name));
  if (file.type.startsWith("image/") && file.type !== "image/svg+xml") {
    if (pictures < 1) throw new Error(`${PICTURES} pictures fit in a message.`);
    try { return { images: [await shrink(file)] }; } catch { throw new Error(`${name} cannot be opened. Save it as PNG or JPG.`); }
  }
  if (letters < 200) throw new Error("There is no room for more in this chat with this model.");
  if (/\.pdf$/i.test(name) || file.type === "application/pdf") return pdf(file, letters, pictures, tell);
  let text;
  if (SOUNDS.test(name)) {
    if (!hears) throw new Error("Sound needs the speech model, and that is not on this computer.");
    tell("Listening to it");
    let sound;
    try { sound = await wav(file, 1200); } catch (error) { throw new Error(error.message === "long" ? `${name} is too long. Twenty minutes is the most.` : `${name} has no sound that can be read.`); }
    const heard = await post("talk-voice", { sound });
    if (!heard) return { images: [] };
    text = `What is said in this recording:\n${heard.text}`;
  } else if (isText) text = await file.text();
  else {
    if (file.size > BIGGEST) throw new Error(`${name} is too big. ${BIGGEST / 2 ** 20} MB is the most.`);
    tell("Reading it");
    const answer = await post("read-file", { name, data: await base64(file) });
    if (!answer) return { images: [] };                          // the reason was shown already
    text = answer.text;
  }
  const cut = text.length > letters;
  return { images: [], file: { name, text: cut ? `${text.slice(0, letters)}\n[Only the first part of this file fits.]` : text, note: cut ? `the first ${Math.max(1, Math.round(100 * letters / text.length))}%` : "" } };
}
