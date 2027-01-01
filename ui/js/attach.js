// Files that go with a message. Pictures are made smaller, everything else becomes text. All of it happens on this computer.
import { base64, pdf } from "./pdf.js";
import { post } from "./state.js";
import { pack, parts } from "./voice.js";

const TEXTS = /\.(txt|md|csv|tsv|json|jsonl|xml|ya?ml|toml|ini|cfg|log|py|pyw|js|mjs|ts|tsx|jsx|css|java|kt|c|h|cpp|hpp|cs|go|rs|rb|php|sh|bat|ps1|sql|r|lua|swift|tex|srt|vtt|svg)$/i;
const SOUNDS = /\.(mp3|m4a|wav|ogg|oga|opus|flac|aac|webm|mp4|mov|m4v)$/i;
const BIGGEST = 30 * 2 ** 20;                        // bytes of a document
export const PICTURES = 8;
const LONGEST = 2 * 3600;                            // seconds of a recording
export const clock = (s) => `${s >= 3600 ? `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, "0")}` : Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** What is said in a recording, a paragraph for every half minute with its time in front. */
async function listen(file, name, tell, wanted) {
  tell("Opening the recording");
  let sound; const begun = performance.now(), lines = [];
  try { sound = await parts(file, LONGEST); } catch (error) { throw new Error(error.message === "long" ? `${name} is too long. Two hours is the most.` : `${name} has no sound that can be read.`); }
  for (const [n, [from, samples]] of sound.parts.entries()) {
    const left = n ? (performance.now() - begun) / 1000 / from * (sound.seconds - from) : 0;
    tell(sound.parts.length < 2 ? "Listening to it" : `Listening, ${Math.round(from / 60)} of ${Math.round(sound.seconds / 60)} minutes${left > 50 ? `, about ${Math.round(left / 60)} min left` : ""}`);
    const heard = await post("talk-voice", { sound: pack(samples()), times: true });
    if (!heard || !wanted()) return "";
    for (const [second, words] of heard.lines) { const last = lines.at(-1); if (last && from + second - last[0] < 30) last[1] += ` ${words}`; else lines.push([from + second, words]); }
  }
  if (!lines.length) throw new Error(`No words were heard in ${name}.`);
  return `What is said in this recording of ${clock(sound.seconds)}, with the time each part begins at:\n${lines.map(([at, words]) => `[${clock(at)}] ${words}`).join("\n")}`;
}

/** Makes a picture small enough to send and for the model to read. */
async function shrink(blob) {
  const picture = await createImageBitmap(blob), scale = Math.min(1, 1024 / Math.max(picture.width, picture.height));
  const canvas = new OffscreenCanvas(Math.max(1, Math.round(picture.width * scale)), Math.max(1, Math.round(picture.height * scale))), pen = canvas.getContext("2d");
  pen.fillStyle = "#fff"; pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(picture, 0, 0, canvas.width, canvas.height);
  return `data:image/jpeg;base64,${await base64(await canvas.convertToBlob({ type: "image/jpeg", quality: 0.85 }))}`;
}

/** Reads one file: {images, file: {name, text, note}}. letters and pictures: how much still fits. Throws an Error that can be shown. */
export async function attach(file, { letters, pictures, tell, hears, wanted = () => true }) {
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
    text = await listen(file, name, tell, wanted);
    if (!text) return { images: [] };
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
