// Voice input. The recording goes to the speech model on this computer, never over the internet.
import { h, icon, toast } from "./util.js";
import { post } from "./state.js";

/** Why the microphone cannot be heard, in words. FOUND: one that another program held counted as missing. */
export const deaf = (error) => error.name === "NotAllowedError" ? "The microphone is not allowed. Allow it when the window asks, or in Windows: Privacy, Microphone."
  : error.name === "NotReadableError" ? "Another program is using the microphone. Close it there, then try again." : "No microphone was found. Plug one in, then try again.";

/** 16,000 samples a second, one channel, as a WAV file in base64. */
export async function wav(blob, longest = Infinity) {
  const context = new OfflineAudioContext(1, 1, 16000), sound = await context.decodeAudioData(await blob.arrayBuffer());
  if (sound.duration > longest) throw new Error("long");
  const maker = new OfflineAudioContext(1, Math.max(1, Math.ceil(sound.duration * 16000)), 16000), source = maker.createBufferSource();
  source.buffer = sound; source.connect(maker.destination); source.start();
  return pack((await maker.startRendering()).getChannelData(0));
}

/** A long recording in parts of about five minutes, each cut where it is quiet, so that no word is torn: {seconds, parts: [[the second it begins at, samples()]]}. */
export async function parts(blob, longest) {
  const sound = await new OfflineAudioContext(1, 1, 16000).decodeAudioData(await blob.arrayBuffer());
  if (sound.duration > longest) throw new Error("long");
  const channels = Array.from({ length: sound.numberOfChannels }, (_, n) => sound.getChannelData(n)), all = sound.length, list = [];
  const cut = (from, to) => { const out = new Float32Array(to - from); for (const c of channels) for (let i = from; i < to; i++) out[i - from] += c[i] / channels.length; return out; };
  for (let from = 0; from < all;) {
    let to = Math.min(all, from + 300 * 16000);
    if (to < all) { let least = Infinity, best = to; for (let at = to - 15 * 16000; at + 3200 <= to; at += 1600) { let loud = 0; for (let i = at; i < at + 3200; i += 4) loud += Math.abs(channels[0][i]); if (loud < least) { least = loud; best = at + 1600; } } to = best; }
    const begin = from, end = to; list.push([begin / 16000, () => cut(begin, end)]); from = to;
  }
  return { seconds: sound.duration, parts: list };
}

/** The same from what is already 16,000 samples a second. */
export function pack(samples) {
  const bytes = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const word = (at, text) => [...text].forEach((c, i) => bytes.setUint8(at + i, c.charCodeAt(0)));
  word(0, "RIFF"); bytes.setUint32(4, 36 + samples.length * 2, true); word(8, "WAVEfmt "); bytes.setUint32(16, 16, true); bytes.setUint16(20, 1, true); bytes.setUint16(22, 1, true);
  bytes.setUint32(24, 16000, true); bytes.setUint32(28, 32000, true); bytes.setUint16(32, 2, true); bytes.setUint16(34, 16, true); word(36, "data"); bytes.setUint32(40, samples.length * 2, true);
  samples.forEach((s, i) => bytes.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 32767, true));
  const raw = new Uint8Array(bytes.buffer);
  let text = "";
  for (let i = 0; i < raw.length; i += 32768) text += String.fromCharCode(...raw.subarray(i, i + 32768));
  return btoa(text);
}

const WORDS = 240, LONGEST = 2 * 3600;              // seconds: up to here the words go into the box, and then it is a recording, for two hours at most

/** A microphone button: press to talk, press again to put the words in the box. missing() does something else first, and answers true, when nothing here understands speech yet.
 * long: {tick(seconds or 0 at the end), done(file, seconds)} for a place that also takes a whole meeting. Without it, it ends after four minutes. */
export function recorder(onWords, onStart = () => {}, missing = () => false, long = null) {
  let recording = null, starting = false;
  const node = h("button", { class: "icon quiet mic", title: "Talk instead of typing", "aria-label": "Talk instead of typing", onclick: press }, icon("mic"));
  async function press() {
    if (recording) return recording.stop();
    if (starting || node.classList.contains("busy") || missing()) return;
    starting = true;
    let sound;
    try { sound = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, noiseSuppression: true, echoCancellation: true } }); }
    catch (error) { return toast(deaf(error)); }
    finally { starting = false; }
    const pieces = [], context = new AudioContext(), meter = context.createAnalyser(), levels = new Uint8Array(meter.fftSize);
    context.createMediaStreamSource(sound).connect(meter);
    recording = new MediaRecorder(sound, { audioBitsPerSecond: 48000 });
    const begun = performance.now(), past = () => (performance.now() - begun) / 1000;
    const clock = setInterval(() => {                            // not with the picture below: that stands still while the window is small
      if (!recording) return;
      if (!node.isConnected || past() > (long ? LONGEST : WORDS)) return recording.stop();
      long?.tick(past());
    }, 1000);
    const watch = () => {
      if (!recording) return;
      if (!node.isConnected) return recording.stop();            // another section was opened
      meter.getByteTimeDomainData(levels);
      node.style.setProperty("--loud", Math.min(1, Math.max(...levels.map((v) => Math.abs(v - 128))) / 70));
      requestAnimationFrame(watch);
    };
    recording.ondataavailable = (event) => pieces.push(event.data);
    recording.onstop = async () => {
      const seconds = past();
      clearInterval(clock);
      recording = null;
      sound.getTracks().forEach((track) => track.stop());
      context.close();
      node.classList.remove("on");
      long?.tick(0);
      if (long && (seconds > WORDS || seconds > 60 && !node.isConnected)) {      // somebody who went to another section keeps what was said
        const day = new Date(), name = `Recording ${day.toLocaleDateString("en-GB", { day: "numeric", month: "long" })} ${String(day.getHours()).padStart(2, "0")}.${String(day.getMinutes()).padStart(2, "0")}.webm`;
        return long.done(new File(pieces, name, { type: "audio/webm" }), seconds);
      }
      if (!node.isConnected) return;
      node.classList.add("busy");
      try {
        const done = await post("talk-voice", { sound: await wav(new Blob(pieces)) });
        if (done) done.text ? onWords(done.text) : toast("I heard no words.");
      } catch { toast("That recording was too short."); }
      node.classList.remove("busy");
    };
    recording.start(5000);
    onStart();
    node.classList.add("on");
    watch();
  }
  return { node };
}
