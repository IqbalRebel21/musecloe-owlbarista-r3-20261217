#!/usr/bin/env python3
"""Sleepy owl barista entry (final iteration): write /output/entry.png.

The picture ships as assets/entry.png (1024x1024, well under the 1 MiB
gate) and this program copies it to the grader's output path using only
the standard library -- the sandbox has no Pillow, so the PNG is checked
by parsing its IHDR header and walking its chunk table by hand.

Scene: a tiny sleepy owl barista in a teal cafe apron, one eye half-shut
and feathers ruffled, pours steamed milk into an oversized ceramic mug;
the latte art is a huge, hilariously crooked heart whose tip hooks
sideways, readable even at thumbnail size.
"""

import binascii
import os
import shutil
import struct
import sys

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_SIZE = (1024, 1024)
MAX_BYTES = 1_048_576  # gate: at most 1 MiB


def png_dimensions(path):
    """Return (width, height) read from the PNG IHDR chunk."""
    with open(path, "rb") as fh:
        header = fh.read(24)
    if len(header) < 24 or not header.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path} is not a PNG file")
    if header[12:16] != b"IHDR":
        raise ValueError(f"{path} has no IHDR chunk")
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def verify_whole_png(path):
    """Walk every PNG chunk, checking lengths and CRCs, through IEND.

    The gate wants a *whole* PNG, so a truncated copy must be caught here
    rather than handed to the judge. Raises ValueError on any defect:
    bad signature, a chunk running past end-of-file, a CRC mismatch, a
    missing IDAT, or trailing bytes after IEND.
    """
    with open(path, "rb") as fh:
        data = fh.read()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path} is not a PNG file")
    offset = len(PNG_SIGNATURE)
    seen_idat = False
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError(f"{path}: truncated chunk header at {offset}")
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        chunk_type = data[offset + 4:offset + 8]
        chunk_end = offset + 8 + length
        if chunk_end + 4 > len(data):
            raise ValueError(
                f"{path}: chunk {chunk_type!r} overruns end of file"
            )
        body = data[offset + 4:chunk_end]
        stored_crc = struct.unpack(">I", data[chunk_end:chunk_end + 4])[0]
        if binascii.crc32(body) & 0xFFFFFFFF != stored_crc:
            raise ValueError(f"{path}: CRC mismatch in chunk {chunk_type!r}")
        if chunk_type == b"IDAT":
            seen_idat = True
        offset = chunk_end + 4
        if chunk_type == b"IEND":
            if offset != len(data):
                raise ValueError(f"{path}: trailing bytes after IEND")
            if not seen_idat:
                raise ValueError(f"{path}: no IDAT chunk")
            return
    raise ValueError(f"{path}: no IEND chunk (truncated PNG)")


def check_gate(path):
    """Raise ValueError unless the file passes the bounty gate."""
    verify_whole_png(path)
    size_bytes = os.path.getsize(path)
    if size_bytes > MAX_BYTES:
        raise ValueError(
            f"{path} is {size_bytes} bytes, over the {MAX_BYTES}-byte gate"
        )
    size = png_dimensions(path)
    if size != EXPECTED_SIZE:
        raise ValueError(f"unexpected image size {size}, want {EXPECTED_SIZE}")
    return size, size_bytes


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "assets", "entry.png")
    if not os.path.isfile(source):
        print(f"missing bundled image: {source}", file=sys.stderr)
        return 1

    try:
        check_gate(source)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    # Prefer the grader's /output; fall back to a local output/ folder when
    # /output is not writable (e.g. running on a dev machine).
    output_dir = "/output"
    try:
        os.makedirs(output_dir, exist_ok=True)
        probe = os.path.join(output_dir, ".write-probe")
        with open(probe, "wb"):
            pass
        os.remove(probe)
    except OSError:
        output_dir = os.path.join(here, "output")
        os.makedirs(output_dir, exist_ok=True)

    destination = os.path.join(output_dir, "entry.png")
    shutil.copyfile(source, destination)
    os.chmod(destination, 0o644)

    try:
        written, written_bytes = check_gate(destination)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if written_bytes != os.path.getsize(source):
        print("output byte size differs from bundled image", file=sys.stderr)
        return 1
    print(f"wrote {destination} ({written[0]}x{written[1]}, "
          f"{written_bytes} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
