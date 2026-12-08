"""Read an All-in-One WP Migration (.wpress) archive.

Usage:
    python3 -I tools/migrate/wpress.py ARCHIVE OUTDIR [PREFIX ...]

Extracts entries whose path starts with one of the prefixes (all entries if
none are given) into OUTDIR. Refuses paths that would escape OUTDIR.
"""

import os
import sys

HEADER = 4377


def _field(buf, start, length):
    return buf[start:start + length].split(b"\0", 1)[0].decode("utf-8")


def entries(path):
    """Yield (relative_path, size, offset_of_data) for every file."""
    with open(path, "rb") as f:
        while True:
            head = f.read(HEADER)
            if len(head) < HEADER:
                return
            name = _field(head, 0, 255)
            if not name:
                return
            size = int(_field(head, 255, 14))
            prefix = _field(head, 281, 4088)
            rel = name if prefix in ("", ".") else prefix + "/" + name
            yield rel, size, f.tell()
            f.seek(size, os.SEEK_CUR)


def extract(path, outdir, prefixes=()):
    outdir = os.path.realpath(outdir)
    count = 0
    with open(path, "rb") as src:
        for rel, size, offset in entries(path):
            if prefixes and not rel.startswith(tuple(prefixes)):
                continue
            dest = os.path.realpath(os.path.join(outdir, rel))
            if not dest.startswith(outdir + os.sep):
                raise ValueError(f"unsafe path in archive: {rel!r}")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            src.seek(offset)
            with open(dest, "wb") as out:
                left = size
                while left:
                    chunk = src.read(min(left, 1 << 20))
                    out.write(chunk)
                    left -= len(chunk)
            count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    n = extract(sys.argv[1], sys.argv[2], sys.argv[3:])
    print(f"extracted {n} files")
