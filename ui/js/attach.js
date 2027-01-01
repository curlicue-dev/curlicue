// Files that go with a message. Pictures are made smaller, everything else becomes text. All of it happens on this computer.
import { base64, pdf } from "./pdf.js";
import { post } from "./state.js";
import { wav } from "./voice.js";

const TEXTS = /\.(txt|md|csv|tsv|json|jsonl|xml|ya?ml|toml|ini|cfg|log|py|pyw|js|mjs|ts|tsx|jsx|css|java|kt|c|h|cpp|hpp|cs|go|rs|rb|php|sh|bat|ps1|sql|r|lua|swift|tex|srt|vtt|svg)$/i;
const SOUNDS = /\.(mp3|m4a|wav|ogg|oga|opus|flac|aac|webm|mp4|mov|m4v)$/i;
const BIGGEST = 30 * 2 ** 20;                        // bytes of a document
export const PICTURES = 8;

/** Makes a picture small enough to send and for the model to read. */
async function shrink(blob) {
  const picture = await createImageBitmap(blob), scale = Math.min(1, 1024 / Math.max(picture.width, picture.height));
  const canvas = new OffscreenCanvas(Math.max(1, Math.round(picture.width * scale)), Math.max(1, Math.round(picture.height * scale))), pen = canvas.getContext("2d");
  pen.fillStyle = "#fff"; pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
  return `data:image/jpeg;base64,${await base64(await canvas.convertToBlob({ type: "image/jpeg", quality: 0.85 }))}`;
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
    if (!hears) throw new Error("Sound needs the speech model. Press the microphone to get it, then add the file again.");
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
