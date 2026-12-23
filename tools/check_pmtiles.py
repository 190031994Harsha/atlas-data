"""A small reader for PMTiles version 3 and vector tiles, for the checks only (no packages needed)."""
from __future__ import annotations
import gzip, json, math, struct
from pathlib import Path
from typing import Iterator


def varint(b: bytes, i: int) -> tuple[int, int]:
    x = s = 0
    while True:
        c = b[i]; i += 1
        x |= (c & 127) << s
        if c < 128:
            return x, i
        s += 7


def tile_xyz(tid: int) -> tuple[int, int, int]:
    z = acc = 0
    while acc + 4 ** z <= tid:
        acc += 4 ** z; z += 1
    t, x, y, s = tid - acc, 0, 0, 1
    while s < 1 << z:
        rx = 1 & (t // 2); ry = 1 & (t ^ rx)
        if ry == 0:
            if rx == 1:
                x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        x += s * rx; y += s * ry; t //= 4; s *= 2
    return z, x, y


class Archive:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.f = self.path.open("rb")
        h = self.f.read(127)
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise ValueError("not a PMTiles 3 file")
        (self.root_at, self.root_len, self.meta_at, self.meta_len, self.leaf_at, self.leaf_len, self.data_at, self.data_len,
         self.addressed, self.entries, self.contents) = struct.unpack("<11Q", h[8:96])
        self.clustered, self.inner, self.packing, self.type, self.minzoom, self.maxzoom = h[96:102]
        self.bounds = [v / 1e7 for v in struct.unpack("<4i", h[102:118])]
        self.bytes = self.path.stat().st_size

    def _get(self, at: int, n: int) -> bytes:
        self.f.seek(at)
        b = self.f.read(n)
        if len(b) != n:
            raise ValueError("file is cut off")
        return b

    def _open(self, raw: bytes, how: int) -> bytes:
        if how in (0, 1):
            return raw
        if how == 2:
            return gzip.decompress(raw)
        raise ValueError(f"unknown packing {how}")

    def meta(self) -> dict:
        return json.loads(self._open(self._get(self.meta_at, self.meta_len), self.inner) or b"{}")

    def _dir(self, at: int, n: int) -> list[tuple[int, int, int, int]]:
        b = self._open(self._get(at, n), self.inner)
        count, i = varint(b, 0)
        cols = []
        for _ in range(4):
            col = []
            for _ in range(count):
                v, i = varint(b, i); col.append(v)
            cols.append(col)
        out, tid = [], 0
        for k in range(count):
            tid += cols[0][k]
            at = cols[3][k] - 1 if cols[3][k] else out[-1][3] + out[-1][2]
            out.append((tid, cols[1][k], cols[2][k], at))
        return out

    def index(self) -> list[tuple[int, int, int, int]]:
        """(tile id, run, length, offset) of every entry."""
        done, todo = [], [(self.root_at, self.root_len)]
        while todo:
            for tid, run, n, at in self._dir(*todo.pop()):
                if run:
                    done.append((tid, run, n, at))
                else:
                    todo.append((self.leaf_at + at, n))
        return sorted(done)

    def tile(self, at: int, n: int) -> bytes:
        return self._open(self._get(self.data_at + at, n), self.packing)


def fields(b: bytes, i: int = 0, end: int | None = None) -> Iterator[tuple[int, int, object]]:
    end = len(b) if end is None else end
    while i < end:
        key, i = varint(b, i)
        no, wire = key >> 3, key & 7
        if wire == 0:
            v, i = varint(b, i)
        elif wire == 2:
            n, i = varint(b, i); v = b[i:i + n]; i += n
        elif wire == 5:
            v = b[i:i + 4]; i += 4
        elif wire == 1:
            v = b[i:i + 8]; i += 8
        else:
            raise ValueError("broken tile")
        yield no, wire, v


def value(b: bytes):
    for no, _, v in fields(b):
        if no == 1: return v.decode("utf-8", "replace")
        if no == 2: return struct.unpack("<f", v)[0]
        if no == 3: return struct.unpack("<d", v)[0]
        if no in (4, 5): return v
        if no == 6: return (v >> 1) ^ -(v & 1)
        if no == 7: return bool(v)
    return None


def packed(b: bytes) -> list[int]:
    out, i = [], 0
    while i < len(b):
        v, i = varint(b, i); out.append(v)
    return out


class Layer:
    def __init__(self, raw: bytes):
        self.name, self.extent, self.keys, self.values, self._features = "", 4096, [], [], []
        for no, _, v in fields(raw):
            if no == 1: self.name = v.decode()
            elif no == 2: self._features.append(v)
            elif no == 3: self.keys.append(v.decode("utf-8", "replace"))
            elif no == 4: self.values.append(value(v))
            elif no == 5: self.extent = v

    def __len__(self) -> int:
        return len(self._features)

    def features(self, shape: bool = True) -> Iterator[tuple[dict, int, list[list[tuple[int, int]]]]]:
        """(attributes, 1 point 2 line 3 area, parts in tile units)"""
        for raw in self._features:
            tags, kind, geo = {}, 0, b""
            for no, _, v in fields(raw):
                if no == 2:
                    p = packed(v); tags = {self.keys[p[i]]: self.values[p[i + 1]] for i in range(0, len(p) - 1, 2)}
                elif no == 3: kind = v
                elif no == 4: geo = v
            yield tags, kind, (parts(packed(geo)) if shape else [])


def parts(g: list[int]) -> list[list[tuple[int, int]]]:
    out, cur, x, y, i = [], [], 0, 0, 0
    while i < len(g):
        cmd, n = g[i] & 7, g[i] >> 3; i += 1
        if cmd == 7:
            if cur: cur.append(cur[0])
            continue
        for _ in range(n):
            x += (g[i] >> 1) ^ -(g[i] & 1); y += (g[i + 1] >> 1) ^ -(g[i + 1] & 1); i += 2
            if cmd == 1:
                cur = []; out.append(cur)
            cur.append((x, y))
    return out


def layers(tile: bytes) -> list[Layer]:
    return [Layer(v) for no, _, v in fields(tile) if no == 3]


def lonlat(z: int, x: int, y: int, px: float, py: float, extent: int) -> tuple[float, float]:
    n = 1 << z
    u, v = (x + px / extent) / n, (y + py / extent) / n
    return u * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v))))


def tile_box(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    w, n = lonlat(z, x, y, 0, 0, 1); e, s = lonlat(z, x, y, 1, 1, 1)
    return w, s, e, n
