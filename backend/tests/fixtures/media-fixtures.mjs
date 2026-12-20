import { PNG } from "pngjs";

export function invitationPng() {
  const png = new PNG({ width: 16, height: 12 });
  png.data.fill(255);
  return PNG.sync.write(png);
}

export function invitationPdf(pages) {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Count " + pages.length + " /Kids [" + pages.map((_, index) => (4 + index * 2) + " 0 R").join(" ") + "] >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
  ];
  for (const [index, text] of pages.entries()) {
    const objectId = 4 + index * 2;
    objects.push("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 180] /Resources << /Font << /F1 3 0 R >> >> /Contents " + (objectId + 1) + " 0 R >>");
    const content = text === null
      ? "q 40 0 0 40 40 80 cm BI /W 2 /H 2 /BPC 8 /CS /G ID \x00\xff\xff\x00 EI Q"
      : "BT /F1 14 Tf 30 130 Td (" + text + ") Tj ET";
    objects.push("<< /Length " + content.length + " >>\nstream\n" + content + "\nendstream");
  }
  let file = "%PDF-1.7\n";
  const offsets = [0];
  for (const [index, value] of objects.entries()) {
    offsets.push(file.length);
    file += (index + 1) + " 0 obj\n" + value + "\nendobj\n";
  }
  const start = file.length;
  file += "xref\n0 " + offsets.length + "\n0000000000 65535 f \n";
  for (const offset of offsets.slice(1)) file += String(offset).padStart(10, "0") + " 00000 n \n";
  file += "trailer\n<< /Size " + offsets.length + " /Root 1 0 R >>\nstartxref\n" + start + "\n%%EOF\n";
  return Buffer.from(file, "latin1");
}

export function invitationWav() {
  const sampleCount = 1600;
  const audio = Buffer.alloc(44 + sampleCount * 2);
  audio.write("RIFF");
  audio.writeUInt32LE(audio.length - 8, 4);
  audio.write("WAVEfmt ", 8);
  audio.writeUInt32LE(16, 16);
  audio.writeUInt16LE(1, 20);
  audio.writeUInt16LE(1, 22);
  audio.writeUInt32LE(16_000, 24);
  audio.writeUInt32LE(32_000, 28);
  audio.writeUInt16LE(2, 32);
  audio.writeUInt16LE(16, 34);
  audio.write("data", 36);
  audio.writeUInt32LE(sampleCount * 2, 40);
  return audio;
}
