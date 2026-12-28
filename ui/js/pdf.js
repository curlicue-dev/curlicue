// Reads PDF files with PDF.js, in the window of the app and on the page for the phone. Nothing leaves the device for it.
const SCANS = 6;             // pages of a scan that go along as pictures

export async function base64(blob) {
  const url = await new Promise((done, failed) => { const reader = new FileReader(); reader.onload = () => done(reader.result); reader.onerror = failed; reader.readAsDataURL(blob); });
  return url.slice(url.indexOf(",") + 1);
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
/** {images, file: {name, text, note}} of a PDF. letters and pictures: how much fits. side: how big the pages of a scan become as pictures. */
export async function pdf(file, letters, pictures, tell, side = 1400) {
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
      const page = await doc.getPage(n), plain = page.getViewport({ scale: 1 }), view = page.getViewport({ scale: side / Math.max(plain.width, plain.height) });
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
