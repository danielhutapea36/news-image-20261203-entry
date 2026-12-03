#!/usr/bin/env python3
"""Write the 3 December 2026 world-news front page to the output folder.

The image itself (entry.png, 1024x1024, drawn at build time) ships in this
repository. This program only copies it, byte for byte, so the two harness
runs always produce identical output. It also validates the PNG structure
(signature, header, chunk checksums, end marker) before and after the copy.

Usage:
    python3 main.py [--out-dir DIR] [--verify-only]

The output directory defaults to $MAKEFUN_OUTPUT_DIR, else ./out.
Exit 0 on success, 1 on bad arguments, 2 on an invalid PNG, 3 on a
failed write.
"""
import hashlib
import os
import struct
import sys
import zlib

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SOURCE_NAME = "entry.png"
TARGET_NAME = "entry.png"


def source_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(here, SOURCE_NAME)


def read_source():
    path = source_path()
    with open(path, "rb") as handle:
        return handle.read()


def check_png(data):
    """Return (width, height) if data is a whole, well-formed PNG."""
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        raise ValueError("not a PNG file (bad signature)")
    pos = 8
    width = height = None
    seen_iend = False
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        end = pos + 12 + length
        if end > len(data):
            raise ValueError("truncated chunk %r" % kind.decode("latin1"))
        body = data[pos + 8:pos + 8 + length]
        stored_crc = struct.unpack(">I", data[pos + 8 + length:end])[0]
        actual_crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise ValueError("bad CRC in chunk %r" % kind.decode("latin1"))
        if kind == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
        if kind == b"IEND":
            seen_iend = True
            if end != len(data):
                raise ValueError("trailing bytes after IEND")
            break
        pos = end
    if width is None:
        raise ValueError("missing IHDR chunk")
    if not seen_iend:
        raise ValueError("missing IEND chunk")
    return width, height


def parse_args(argv):
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "out"
    verify_only = False
    index = 1
    while index < len(argv):
        arg = argv[index]
        if arg == "--verify-only":
            verify_only = True
            index += 1
        elif arg == "--out-dir":
            if index + 1 >= len(argv):
                raise ValueError("--out-dir needs a directory")
            out_dir = argv[index + 1]
            index += 2
        elif arg.startswith("--out-dir="):
            out_dir = arg.split("=", 1)[1]
            index += 1
        else:
            raise ValueError("unknown argument: %s" % arg)
    return out_dir, verify_only


def main(argv):
    try:
        out_dir, verify_only = parse_args(argv)
    except ValueError as exc:
        print("main.py: %s" % exc, file=sys.stderr)
        return 1
    try:
        data = read_source()
    except OSError as exc:
        print("main.py: cannot read %s: %s" % (SOURCE_NAME, exc),
              file=sys.stderr)
        return 3
    try:
        width, height = check_png(data)
    except ValueError as exc:
        print("main.py: invalid %s: %s" % (SOURCE_NAME, exc), file=sys.stderr)
        return 2
    digest = hashlib.sha256(data).hexdigest()
    print("%s: %dx%d, %d bytes, sha256 %s"
          % (SOURCE_NAME, width, height, len(data), digest))
    if verify_only:
        return 0
    try:
        os.makedirs(out_dir, exist_ok=True)
        target = os.path.join(out_dir, TARGET_NAME)
        with open(target, "wb") as handle:
            handle.write(data)
        with open(target, "rb") as handle:
            written = handle.read()
    except OSError as exc:
        print("main.py: cannot write output: %s" % exc, file=sys.stderr)
        return 3
    if written != data:
        print("main.py: written bytes differ from source", file=sys.stderr)
        return 3
    try:
        check_png(written)
    except ValueError as exc:
        print("main.py: written file failed validation: %s" % exc,
              file=sys.stderr)
        return 3
    print("wrote %s (%d bytes)" % (target, len(written)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
