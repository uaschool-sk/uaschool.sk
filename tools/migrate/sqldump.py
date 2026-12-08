"""Read rows from a MySQL dump and decode PHP-serialized values.

Only what the migration needs: INSERT statements with literal values, and
PHP serialize() output for arrays, strings, ints, floats, bools and null.
"""

import re

_ESCAPES = {"0": "\0", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a",
            "b": "\b", "\\": "\\", "'": "'", '"': '"'}


def _values(s, i):
    """Parse one (v1, v2, ...) tuple starting at s[i] == '('."""
    assert s[i] == "("
    i += 1
    row = []
    while True:
        while s[i] in " \n":
            i += 1
        if s[i] == "'":
            i += 1
            buf = []
            while True:
                c = s[i]
                if c == "\\":
                    buf.append(_ESCAPES.get(s[i + 1], s[i + 1]))
                    i += 2
                elif c == "'":
                    if s[i + 1] == "'":
                        buf.append("'")
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    buf.append(c)
                    i += 1
            row.append("".join(buf))
        else:
            m = re.compile(r"[^,)]*").match(s, i)
            tok = m.group().strip()
            row.append(None if tok == "NULL" else tok)
            i = m.end()
        while s[i] in " \n":
            i += 1
        if s[i] == ",":
            i += 1
        elif s[i] == ")":
            return row, i + 1


def rows(sql, table):
    """Yield every row inserted into `table` (name without prefix)."""
    head = f"INSERT INTO `SERVMASK_PREFIX_{table}` VALUES "
    pos = 0
    while True:
        pos = sql.find(head, pos)
        if pos < 0:
            return
        i = pos + len(head)
        while True:
            row, i = _values(sql, i)
            yield row
            while sql[i] in " \n":
                i += 1
            if sql[i] == ",":
                i += 1
                while sql[i] in " \n":
                    i += 1
                continue
            break
        pos = i


def options(sql):
    return {r[1]: r[2] for r in rows(sql, "options")}


def unserialize(text):
    """Decode PHP serialize() output. Lengths count UTF-8 bytes."""
    data = text.encode("utf-8")
    value, _ = _unser(data, 0)
    return value


def _unser(d, i):
    t = d[i:i + 1]
    if t == b"N":
        return None, i + 2
    if t in (b"b", b"i", b"d"):
        end = d.index(b";", i)
        raw = d[i + 2:end].decode()
        val = {b"b": lambda x: x == "1", b"i": int, b"d": float}[t](raw)
        return val, end + 1
    if t == b"s":
        colon = d.index(b":", i + 2)
        n = int(d[i + 2:colon])
        start = colon + 2
        return d[start:start + n].decode("utf-8"), start + n + 2
    if t == b"a":
        colon = d.index(b":", i + 2)
        n = int(d[i + 2:colon])
        i = colon + 2
        out = {}
        for _ in range(n):
            k, i = _unser(d, i)
            v, i = _unser(d, i)
            out[k] = v
        return out, i + 1
    raise ValueError(f"unsupported PHP type {t!r} at {i}")
