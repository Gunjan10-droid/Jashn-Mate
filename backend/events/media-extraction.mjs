import { groqTranscription, groqVision } from "../shared/ai.mjs";
import { HttpError } from "../shared/http.mjs";

export const invitationTextLimit = 16_000;
export const visionImageLimit = Math.floor(2.8 * 1024 ** 2);
const maxDimension = 4096;

function unsupported(message) {
  return new HttpError(422, "INVITATION_UNREADABLE", message);
}

export function selectedMediaProvider(sourceType, env = process.env) {
  const routes = {
    image: [env.IMAGE_EXTRACTION_PROVIDER, "groq", "textract"],
    audio: [env.AUDIO_TRANSCRIPTION_PROVIDER, "groq", "transcribe"],
    pdf: [env.PDF_EXTRACTION_PROVIDER, "pdf-parser-groq-vision", "textract"],
  };
  const [configured, primary, alternative] = routes[sourceType] ?? [];
  if (configured === primary || configured === alternative) return configured;
  throw new HttpError(503, "EXTRACTION_SERVICE_UNAVAILABLE", "This invitation input method is unavailable for this deployment.");
}

function imageDimensions(bytes, extension) {
  if (extension === "png") {
    if (bytes.length >= 33 && bytes.readUInt32BE(8) === 13 && bytes.toString("ascii", 12, 16) === "IHDR") {
      return [bytes.readUInt32BE(16), bytes.readUInt32BE(20)];
    }
    return [];
  }
  const frames = new Set([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf]);
  let offset = 2;
  while (offset + 4 <= bytes.length && bytes[offset++] === 0xff) {
    while (bytes[offset] === 0xff) offset++;
    const marker = bytes[offset++];
    if ([0xda, 0xd9].includes(marker) || offset + 2 > bytes.length) break;
    const length = bytes.readUInt16BE(offset);
    if (length < 2 || offset + length > bytes.length) break;
    if (frames.has(marker) && length >= 8) {
      return [bytes.readUInt16BE(offset + 5), bytes.readUInt16BE(offset + 3)];
    }
    offset += length;
  }
  return [];
}

export async function readDirectMedia(job, bytes, ensurePending = async () => {}) {
  const visionModel = process.env.GROQ_VISION_MODEL_ID || "qwen/qwen3.8-27b";
  if (job.sourceType === "image" && job.mediaProvider === "groq") {
    if (bytes.length > visionImageLimit) {
      throw new HttpError(413, "FILE_TOO_LARGE", "Resize the invitation image to 2.8 MiB or smaller and try again.");
    }
    const [width, height] = imageDimensions(bytes, job.extension);
    if (!width || !height) throw unsupported("The invitation image is damaged. Select a readable JPG or PNG.");
    if (width > maxDimension || height > maxDimension || width * height > 12_000_000) {
      throw unsupported("Resize the invitation image to at most 4096 pixels per side and 12 megapixels.");
    }
    return groqVision(bytes, job.extension === "png" ? "image/png" : "image/jpeg", visionModel);
  }
  if (job.sourceType === "audio" && job.mediaProvider === "groq") {
    const header = bytes.subarray(0, 65_536);
    if ((job.extension === "webm" && !header.includes("A_OPUS") && !header.includes("A_VORBIS"))
        || (job.extension === "ogg" && !header.includes("OpusHead") && !header.includes("vorbis") && !header.includes("FLAC"))) {
      throw unsupported("The audio codec could not be read. Use an Opus recording, WAV, MP3, or M4A file.");
    }
    const model = process.env.GROQ_TRANSCRIPTION_MODEL_ID || "whisper-large-v3-turbo";
    return groqTranscription(bytes, job.contentType, job.extension, model);
  }
  if (job.sourceType === "pdf" && job.mediaProvider === "pdf-parser-groq-vision") {
    const { readPdf } = await import("./pdf-invitation.mjs");
    return readPdf(bytes, async (image) => {
      await ensurePending();
      return groqVision(image, "image/png", visionModel);
    });
  }
  throw new HttpError(503, "EXTRACTION_SERVICE_UNAVAILABLE", "This invitation input method is unavailable for this deployment.");
}

export const isDirectMedia = (provider) => ["groq", "pdf-parser-groq-vision"].includes(provider);
