#!/usr/bin/env python3
"""Build-time picture prep for the kitten entry (not run at grading time).

The kitten portrait was generated at build time as a 1600x1600 PNG. This
script turns that raw render into the committed entry.png: it downscales
to 896x896 with a Lanczos filter and writes an optimized truecolor PNG.
896 is the largest square size whose optimized truecolor PNG stays under
the 1 MiB intake cap without palette quantization, so the fur gradients
and eye detail survive intact. main.ts only validates and copies the
result; nothing here runs during grading.

Usage: python3 gen.py <raw-render.png> [entry.png]
"""

import os
import sys

from PIL import Image

TARGET_EDGE = 896
BYTE_LIMIT = 1048576


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: gen.py <raw-render.png> [entry.png]")
    raw_path = sys.argv[1]
    out_path = sys.argv[2] if len(sys.argv) > 2 else "entry.png"

    image = Image.open(raw_path).convert("RGB")
    if image.width != image.height:
        side = min(image.width, image.height)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))
    image = image.resize((TARGET_EDGE, TARGET_EDGE), Image.LANCZOS)
    image.save(out_path, optimize=True, compress_level=9)

    size = os.path.getsize(out_path)
    if size > BYTE_LIMIT:
        sys.exit(f"{out_path} is {size} bytes, over the {BYTE_LIMIT} byte cap")
    print(f"wrote {out_path}: {TARGET_EDGE}x{TARGET_EDGE}, {size} bytes")


if __name__ == "__main__":
    main()
