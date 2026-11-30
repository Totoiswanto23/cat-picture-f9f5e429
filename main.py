#!/usr/bin/env python3
"""Cutest Cat Picture Showdown — entry program.

Copies the AI-generated cat picture (cat.png, shipped in this repo) to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png) and validates
it against the bounty gate: a whole PNG or JPEG, at most 1 MiB
(1,048,576 bytes) and at most 1024 x 1024 pixels.

Pure standard library: no network, no dependencies.
"""

import hashlib
import os
import shutil
import struct
import sys
import zlib

MAX_BYTES = 1_048_576
MAX_DIM = 1024

SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cat.png")


def png_dimensions(path):
    """Return (width, height) for a PNG, or None if not a PNG."""
    with open(path, "rb") as f:
        header = f.read(33)
    if len(header) < 33 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    if header[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def jpeg_dimensions(path):
    """Return (width, height) for a JPEG, or None if not a JPEG."""
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i < len(data) - 1:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0/SOF1/SOF2
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        i += 2 + length
    return None


def validate(path):
    """Validate the written entry against the gate. Raises on failure."""
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        raise SystemExit(
            f"FAIL: {path} is {size} bytes, over the 1 MiB limit ({MAX_BYTES})"
        )
    dims = png_dimensions(path) or jpeg_dimensions(path)
    if dims is None:
        raise SystemExit(f"FAIL: {path} is not a whole PNG or JPEG file")
    width, height = dims
    if width > MAX_DIM or height > MAX_DIM:
        raise SystemExit(
            f"FAIL: {path} is {width}x{height}, over the {MAX_DIM}x{MAX_DIM} limit"
        )
    # PNG integrity: verify the zlib streams decode (catches truncation).
    # The chunk walk is bounds-checked so a truncated file fails cleanly
    # instead of crashing on a short read.
    if png_dimensions(path) is not None:
        with open(path, "rb") as f:
            data = f.read()
        pos = 8
        idat = b""
        while pos + 8 <= len(data):
            length = struct.unpack(">I", data[pos:pos + 4])[0]
            ctype = data[pos + 4:pos + 8]
            if pos + 12 + length > len(data):
                raise SystemExit(f"FAIL: {path} is truncated (chunk overruns file)")
            if ctype == b"IDAT":
                idat += data[pos + 8:pos + 8 + length]
            elif ctype == b"IEND":
                break
            pos += 12 + length
        try:
            zlib.decompress(idat)
        except zlib.error:
            raise SystemExit(f"FAIL: {path} has corrupt PNG image data")
    return size, width, height


def main():
    if not os.path.isfile(SOURCE):
        raise SystemExit(f"FAIL: source image missing: {SOURCE}")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "entry.png")
    shutil.copyfile(SOURCE, dest)
    size, width, height = validate(dest)
    md5 = hashlib.md5(open(dest, "rb").read()).hexdigest()
    print(f"OK: wrote {dest}")
    print(f"OK: PNG {width}x{height}, {size} bytes (<= {MAX_BYTES}), md5 {md5}")


if __name__ == "__main__":
    main()
