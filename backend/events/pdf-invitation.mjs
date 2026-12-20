import { PDFiumLibrary } from "@hyzyla/pdfium";
import { PNG } from "pngjs";
import { HttpError } from "../shared/http.mjs";
import { invitationTextLimit, visionImageLimit } from "./media-extraction.mjs";

const pageLimit = 20;
const scanLimit = 4;
const renderDimension = 1440;
let libraryPromise;

function unreadable(message) {
  return new HttpError(422, "INVITATION_UNREADABLE", message);
}

async function renderPage(page) {
  const { originalWidth, originalHeight } = page.getOriginalSize();
  const longestSide = Math.max(originalWidth, originalHeight);
  if (!Number.isFinite(longestSide) || Math.min(originalWidth, originalHeight) < 1) {
    throw unreadable("This PDF contains an unsupported page size.");
  }

  for (const dimension of [renderDimension, 1024]) {
    const { width, height, data } = await page.render({
      scale: dimension / longestSide, renderFormFields: false, transparent: false,
    });
    const image = PNG.sync.write({ width, height, data: Buffer.from(data) }, { colorType: 2 });
    if (image.length <= visionImageLimit) return image;
  }
  throw unreadable("A scanned page is too detailed. Export a smaller PDF or upload its invitation image.");
}

function library() {
  libraryPromise ??= PDFiumLibrary.init().catch((error) => {
    libraryPromise = undefined;
    throw error;
  });
  return libraryPromise;
}

export async function readPdf(bytes, readImage) {
  const parser = await library();
  let document;
  try {
    document = await parser.loadDocument(bytes);
  } catch {
    throw unreadable("This PDF could not be opened. Upload an unencrypted, readable PDF.");
  }

  try {
    const pages = document.getPageCount();
    if (!pages || pages > pageLimit) throw unreadable("Use a PDF with 1 to 20 pages.");
    const parts = [];
    let total = 0;
    let scanned = 0;
    // Identify scan pages before sending any page to the external provider.
    for (let index = 0; index < pages; index++) {
      const page = document.getPage(index);
      try {
        const text = page.getText().trim();
        const hasText = /[\p{L}\p{N}]/u.test(text);
        if (!hasText && ++scanned > scanLimit) {
          throw unreadable("Use a PDF with at most four scanned pages.");
        }
        parts.push(hasText ? text : null);
        total += hasText ? text.length + 1 : 0;
        if (total > invitationTextLimit) throw unreadable("The PDF contains too much text. Upload only the invitation pages.");
      } finally {
        page.close();
      }
    }

    for (const [index, part] of parts.entries()) {
      if (part !== null) continue;
      const page = document.getPage(index);
      let image;
      try {
        image = await renderPage(page);
      } finally {
        page.close();
      }
      parts[index] = (await readImage(image)).trim();
      total += parts[index].length + 1;
      if (total > invitationTextLimit) throw unreadable("The PDF contains too much text. Upload only the invitation pages.");
    }
    return parts.filter(Boolean).join("\n");
  } catch (error) {
    if (error instanceof HttpError) throw error;
    throw unreadable("This PDF could not be processed. Upload an unencrypted, readable PDF.");
  } finally {
    document.destroy();
  }
}
