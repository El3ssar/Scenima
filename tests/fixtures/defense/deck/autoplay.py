"""Videos that start by themselves. Keynote has no command for it, so it is written in the file (while it is closed): the
build "start movie" of a page has a field that says whether it waits for a press.

A .key file is a zip; its Index/*.iwa hold protobuf messages compressed with snappy (only literals are written here).
"""
from __future__ import annotations

import os
import struct
import zipfile
from pathlib import Path

SHOW, NODE, SLIDE, BUILD_CHUNK = 2, 4, 5, 153       # message types
AUTOMATIC = 5                                       # field of a build chunk


def _varint(b, p):
    r = s = 0
    while True:
        x = b[p]
        p, r, s = p + 1, r | (x & 127) << s, s + 7
        if x < 128:
            return r, p


def _to_varint(n):
    o = bytearray()
    while True:
        x, n = n & 127, n >> 7
        o.append(x | (128 if n else 0))
        if not n:
            return bytes(o)


def _unpack(d: bytes) -> bytearray:
    out, i = bytearray(), 0
    while i < len(d):
        n = int.from_bytes(d[i + 1:i + 4], "little")
        c, i = d[i + 4:i + 4 + n], i + 4 + n
        _, p = _varint(c, 0)
        o = bytearray()
        while p < len(c):
            t, p = c[p], p + 1
            if t & 3 == 0:
                size = t >> 2
                if size >= 60:
                    k = size - 59
                    size, p = int.from_bytes(c[p:p + k], "little"), p + k
                o += c[p:p + size + 1]
                p += size + 1
                continue
            if t & 3 == 1:
                size, back, p = ((t >> 2) & 7) + 4, (t >> 5) << 8 | c[p], p + 1
            else:
                k = 2 if t & 3 == 2 else 4
                size, back, p = (t >> 2) + 1, int.from_bytes(c[p:p + k], "little"), p + k
            for _ in range(size):
                o.append(o[-back])
        out += o
    return out


def _pack(raw: bytes) -> bytes:
    out = b""
    for k in range(0, len(raw), 65536):
        c = bytes(raw[k:k + 65536])
        body = _to_varint(len(c)) + bytes([61 << 2]) + (len(c) - 1).to_bytes(2, "little") + c
        out += b"\0" + len(body).to_bytes(3, "little") + body
    return out


def _fields(b, p=0, end=None):
    """(field, value, where the value starts) of a message."""
    end = len(b) if end is None else end
    while p < end:
        k, p = _varint(b, p)
        kind, at = k & 7, p
        if kind == 0:
            v, p = _varint(b, p)
        elif kind == 2:
            n, at = _varint(b, p)
            v, p = bytes(b[at:at + n]), at + n
        else:
            n = 8 if kind == 1 else 4
            v, p = bytes(b[p:p + n]), p + n
        yield k >> 3, v, at


def _one(b, field):
    return next((v for f, v, _ in _fields(b) if f == field), None)


def _messages(b):
    """(id, type, start, end) of everything in an unpacked iwa file."""
    p = 0
    while p < len(b):
        n, p = _varint(b, p)
        head, p = bytes(b[p:p + n]), p + n
        for f, v, _ in _fields(head):
            if f == 2:
                size = _one(v, 3)
                yield _one(head, 1), _one(v, 1), p, p + size
                p += size


def _pages(z: zipfile.ZipFile) -> list[int]:
    """Id of the slide of every page, in order."""
    b = _unpack(z.read("Index/Document.iwa"))
    ref = lambda v: _one(v, 1)
    nodes, order = {}, []
    for i, t, a, e in _messages(b):
        if t == NODE:
            nodes[i] = ref(_one(b[a:e], 2))
        elif t == SHOW:
            order = [ref(v) for f, v, _ in _fields(_one(b[a:e], 3)) if f == 2]
    return [nodes[i] for i in order]


def read(key: Path) -> dict[int, bool]:
    """Page number -> whether its video starts by itself (pages with a video only)."""
    return _walk(key)


def write(key: Path, pages: set[int], waiting: dict[int, set] | None = None) -> None:
    """The videos of these pages (from 1) start by themselves, those of the others wait for a press. waiting: page ->
    (x, y) of videos of a self-starting page that wait for a press all the same (their builds must come after the
    others). The file must be closed."""
    _walk(key, pages, waiting or {})
    if {n for n, on in read(key).items() if on} != pages:
        raise RuntimeError(f"{key.name}: the videos of pages {sorted(pages)} could not be set to start by themselves")


def _place(b, msgs, chunk):
    """(x, y) of the drawable that a build chunk starts: chunk -> build -> drawable -> geometry -> position."""
    ref = lambda v: _varint(v, 1)[0]
    build = msgs[ref(_one(b[msgs[chunk][0]:msgs[chunk][1]], 1))]
    drawable = msgs[ref(_one(b[build[0]:build[1]], 1))]
    d = bytes(b[drawable[0]:drawable[1]])
    pos = _one(_one(_one(d, 1), 1), 1)
    return tuple(round(struct.unpack("<f", _one(pos, k))[0]) for k in (1, 2))


def _walk(key: Path, pages: set[int] | None = None, waiting: dict | None = None) -> dict[int, bool]:
    out, new = {}, key.with_suffix(".new")
    with zipfile.ZipFile(key) as z:
        number = {i: n for n, i in enumerate(_pages(z), 1)}
        files = {}
        for e in z.infolist():
            if not e.filename.startswith("Index/Slide"):
                continue
            b = _unpack(z.read(e))
            found = list(_messages(b))
            n = next((number[i] for i, t, *_ in found if t == SLIDE and i in number), None)
            msgs = {i: (a, end) for i, _, a, end in found}
            for i, t, a, end in found:
                if t != BUILD_CHUNK or n is None:
                    continue
                wait = (waiting or {}).get(n) and _place(b, msgs, i) in waiting[n]
                for f, v, at in _fields(b, a, end):
                    if f == AUTOMATIC:
                        out[n] = out.get(n, False) or bool(v)
                        want = n in (pages or ()) and not wait
                        if pages is not None and v in (0, 1) and bool(v) != want:
                            b[at] = int(want)
                            files[e.filename] = b
        if files:
            with zipfile.ZipFile(new, "w", zipfile.ZIP_STORED) as y:
                for e in z.infolist():
                    y.writestr(e, _pack(files[e.filename]) if e.filename in files else z.read(e))
    if files:
        os.replace(new, key)
    return out
