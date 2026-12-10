#!/usr/bin/env python3
"""Strip EXIF/IPTC/comment segments from JPEGs (privacy + bytes).

Usage: python3 scripts/strip-exif.py [--check] [file.jpg ...]
Without arguments, every JPEG under site/ is processed in place.
--check reports metadata without writing (used by make check).

Marker walking stops at SOS (0xDA): everything after it is entropy-coded
data and must be copied verbatim, never parsed as segments.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Markers with no length prefix.
STANDALONE = {0xD8, 0xD9, 0x01} | set(range(0xD0, 0xD8))
# APP1 (Exif/XMP), APP13 (IPTC), COM (comment).
DROP = {0xE1, 0xED, 0xFE}


def strip(path, dry=False):
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"\xff\xd8"):
        return False
    out = bytearray(data[:2])
    i = 2
    changed = False
    while i < len(data) - 1:
        if data[i] != 0xFF:  # resync; not expected in valid JPEGs
            i += 1
            continue
        if data[i + 1] == 0xFF:  # fill byte
            i += 1
            continue
        marker = data[i + 1]
        if marker in STANDALONE:
            out += data[i:i + 2]
            i += 2
            continue
        if marker == 0xDA:  # start of scan: entropy data runs to EOF
            out += data[i:]
            break
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in DROP:
            changed = True
        else:
            out += data[i:i + 2 + length]
        i += 2 + length
    if not changed or dry:
        return changed
    tmp = path + ".tmp"
    with open(tmp, "wb") as handle:
        handle.write(out)
    os.replace(tmp, path)
    return True


def main():
    check = "--check" in sys.argv
    targets = [a for a in sys.argv[1:] if a != "--check"]
    if not targets:
        targets = []
        for dirpath, _dirnames, filenames in os.walk(os.path.join(ROOT, "site")):
            targets += [
                os.path.join(dirpath, name)
                for name in sorted(filenames)
                if name.lower().endswith((".jpg", ".jpeg"))
            ]
    if check:
        bad = [path for path in targets if strip(path, dry=True)]
        if bad:
            print("check: EXIF/IPTC metadata still present in: " + ", ".join(bad),
                  file=sys.stderr)
            print("check: run 'make exif' to strip it.", file=sys.stderr)
            sys.exit(1)
        print("check: no EXIF/IPTC metadata in site JPEGs.")
        return
    for path in targets:
        print(("stripped " if strip(path) else "clean    ") + path)


if __name__ == "__main__":
    main()
