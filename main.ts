// Big Eyes v4 -- entrypoint.
//
// The kitten picture was rendered at build time and committed next to this
// file as entry.png. At grading time this program only inspects that PNG
// (walking its chunks so a truncated or mislabelled file fails loudly) and
// copies it into the output directory. No subprocesses, no image work here.

import { copyFileSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const BYTE_LIMIT = 1048576; // 1 MiB intake cap
const EDGE_LIMIT = 1024; // widest/tallest side the intake accepts
const SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
const LEGAL_BIT_DEPTHS = new Set([1, 2, 4, 8, 16]);
const LEGAL_COLOR_TYPES = new Set([0, 2, 3, 4, 6]);

function die(reason: string): never {
  console.error(`entry.png rejected: ${reason}`);
  process.exit(1);
}

// PNG chunk CRCs use the standard CRC-32 (IEEE) polynomial; verify every
// chunk so silent corruption in the committed picture cannot slip through.
const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(bytes: Buffer, start: number, end: number): number {
  let crc = 0xffffffff;
  for (let i = start; i < end; i++) {
    crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

type PngInfo = { width: number; height: number; chunkTypes: string[] };

function inspectPng(bytes: Buffer): PngInfo {
  if (bytes.length < SIGNATURE.length + 8) {
    die(`file is ${bytes.length} bytes, too short for a PNG`);
  }
  for (let i = 0; i < SIGNATURE.length; i++) {
    if (bytes[i] !== SIGNATURE[i]) die("missing PNG signature");
  }

  const chunkTypes: string[] = [];
  let width = 0;
  let height = 0;
  let offset = SIGNATURE.length;

  while (offset < bytes.length) {
    if (offset + 8 > bytes.length) die("chunk header runs past end of file");
    const dataLength = bytes.readUInt32BE(offset);
    const type = bytes.toString("ascii", offset + 4, offset + 8);
    const dataStart = offset + 8;
    const dataEnd = dataStart + dataLength;
    if (dataEnd + 4 > bytes.length) die(`chunk ${type} overruns the file`);
    const storedCrc = bytes.readUInt32BE(dataEnd);
    if (crc32(bytes, offset + 4, dataEnd) !== storedCrc) {
      die(`chunk ${type} fails its CRC check`);
    }
    chunkTypes.push(type);

    if (chunkTypes.length === 1 && type !== "IHDR") {
      die(`first chunk is ${type}, a PNG must open with IHDR`);
    }
    if (type === "IHDR") {
      if (dataLength !== 13) die(`IHDR holds ${dataLength} bytes, expected 13`);
      width = bytes.readUInt32BE(dataStart);
      height = bytes.readUInt32BE(dataStart + 4);
      const bitDepth = bytes[dataStart + 8];
      const colorType = bytes[dataStart + 9];
      if (!LEGAL_BIT_DEPTHS.has(bitDepth)) die(`illegal bit depth ${bitDepth}`);
      if (!LEGAL_COLOR_TYPES.has(colorType)) die(`illegal color type ${colorType}`);
    }
    offset = dataEnd + 4; // skip chunk data plus its CRC field
  }

  if (width < 1 || width > EDGE_LIMIT) die(`width ${width} outside 1..${EDGE_LIMIT}`);
  if (height < 1 || height > EDGE_LIMIT) die(`height ${height} outside 1..${EDGE_LIMIT}`);
  if (!chunkTypes.includes("IDAT")) die("no IDAT chunk, the picture has no pixel data");
  if (chunkTypes[chunkTypes.length - 1] !== "IEND") {
    die(`last chunk is ${chunkTypes[chunkTypes.length - 1]}, a PNG must end with IEND`);
  }
  if (offset !== bytes.length) die("trailing bytes after the final chunk");
  return { width, height, chunkTypes };
}

const here = dirname(fileURLToPath(import.meta.url));
const sourcePath = join(here, "entry.png");
const outDir = process.env.OUTPUT_DIR ?? "/output";
const targetPath = join(outDir, "entry.png");

let bytes: Buffer;
try {
  bytes = readFileSync(sourcePath);
} catch {
  die(`cannot read ${sourcePath}`);
}
if (bytes.length > BYTE_LIMIT) {
  die(`${bytes.length} bytes is over the ${BYTE_LIMIT} byte cap`);
}

const info = inspectPng(bytes);

mkdirSync(outDir, { recursive: true });
copyFileSync(sourcePath, targetPath);
if (statSync(targetPath).size !== bytes.length) {
  die("copied file size does not match the source");
}
console.log(
  `entry.png ${info.width}x${info.height} ${bytes.length} bytes, ` +
    `${info.chunkTypes.length} chunks verified -> ${targetPath}`,
);
