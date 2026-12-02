// Peek & Reach -- entrypoint.
// Copies the bundled entry.png next to this file into the output directory
// after checking that it really is a PNG within the size limits.
import { copyFileSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const MAX_BYTES = 1048576;
const MAX_EDGE = 1024;
const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];

function fail(message: string): never {
  console.error(`entry check failed: ${message}`);
  process.exit(1);
}

const here = dirname(fileURLToPath(import.meta.url));
const sourcePath = join(here, "entry.png");
const outDir = process.env.OUTPUT_DIR ?? "/output";
const targetPath = join(outDir, "entry.png");

let bytes: Buffer;
try {
  bytes = readFileSync(sourcePath);
} catch {
  fail(`cannot read ${sourcePath}`);
}

if (bytes.length > MAX_BYTES) {
  fail(`entry.png is ${bytes.length} bytes, over the ${MAX_BYTES} byte limit`);
}
if (bytes.length < 33) {
  fail(`entry.png is only ${bytes.length} bytes, too small to hold a PNG header`);
}
for (let i = 0; i < PNG_SIGNATURE.length; i++) {
  if (bytes[i] !== PNG_SIGNATURE[i]) {
    fail("entry.png does not start with the PNG signature");
  }
}
const ihdrType = bytes.toString("ascii", 12, 16);
if (ihdrType !== "IHDR") {
  fail(`first PNG chunk is ${ihdrType}, expected IHDR`);
}
const width = bytes.readUInt32BE(16);
const height = bytes.readUInt32BE(20);
if (width < 1 || width > MAX_EDGE) {
  fail(`PNG width ${width} is outside 1..${MAX_EDGE}`);
}
if (height < 1 || height > MAX_EDGE) {
  fail(`PNG height ${height} is outside 1..${MAX_EDGE}`);
}
const bitDepth = bytes[24];
const colorType = bytes[25];
if (![1, 2, 4, 8, 16].includes(bitDepth)) {
  fail(`PNG bit depth ${bitDepth} is not a legal PNG value`);
}
if (![0, 2, 3, 4, 6].includes(colorType)) {
  fail(`PNG color type ${colorType} is not a legal PNG value`);
}
const tail = bytes.toString("ascii", bytes.length - 8, bytes.length - 4);
if (tail !== "IEND") {
  fail("entry.png does not end with an IEND chunk, so the file looks truncated");
}

mkdirSync(outDir, { recursive: true });
copyFileSync(sourcePath, targetPath);

const written = statSync(targetPath).size;
if (written !== bytes.length) {
  fail(`copied file is ${written} bytes, source is ${bytes.length} bytes`);
}
console.log(`wrote ${targetPath} (${width}x${height}, ${written} bytes)`);
