"""Step 3: the written rule. Joins the land cover of step 1 with the own look of step 2 -> kind of change per 120 m cell.

    python -m pipelines.space.change_map COVER_FOLDER INDEX_FOLDER OUT.npz

Kinds: 1 bare or built ground, 2 new water, 3 lost trees. 0 = no lasting change found (that is not a proof that nothing changed)."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
from scipy import ndimage
from .change_grid import N, blocks, inside

RULE = {"share": 60, "green_now": 0.40, "green_after": 0.50, "red": 0.025, "swir": 0.027, "sand": 0.30, "dark": 0.12, "wet": 0.1,
        "water_share": 50, "water_now": 0.6, "tree_share": 65, "tree_before": 0.50, "tree_now": 0.42, "tree_drop": 0.12, "tree_sand": 0.22, "cells": 3}


def against_around(a, w=21):
    """Difference to the mean of the land around (2.5 km): takes out season, haze and sun, which change whole landscapes at once."""
    ok = np.isfinite(a).astype(np.float32); mean = lambda x: ndimage.uniform_filter(x, w, mode="constant")
    return a - mean(np.nan_to_num(a).astype(np.float32)) / np.maximum(mean(ok), 1e-3)


def step(before, now):
    """Smallest difference between any year before and any year now; 0 if the years overlap or one is missing."""
    up = np.fmin.reduce(now) - np.fmax.reduce(before); down = np.fmin.reduce(before) - np.fmax.reduce(now)
    return np.where(np.isfinite(sum(before) + sum(now)), np.maximum(np.maximum(up, down), 0), 0)


def rule(c: dict, s: dict, r=RULE) -> np.ndarray:
    """c: shares per cell from the land cover (0 to 100), s: values of the seasons. A missing value is never a change."""
    with np.errstate(invalid="ignore"):
        two = lambda n, y: [s[n + t] for t in y]; OLD, NEW = ("2018", "2019"), ("2025", "2026")
        jump = lambda n: step([against_around(a) for a in two(n, OLD)], [against_around(a) for a in two(n, NEW)])
        dry = np.maximum.reduce(two("wetp", OLD + NEW)) < r["wet"]
        bare = ((c["bare"] >= r["share"]) & dry & (np.maximum(*two("top", NEW)) < r["green_now"]) & (s["mida2025"] < r["green_after"]) & (np.minimum(*two("swir", OLD)) >= r["dark"])
                & (np.maximum(*two("red", NEW)) < r["sand"]) & ((jump("red") >= r["red"]) | (jump("swir") >= r["swir"])))
        water = (c["water"] >= r["water_share"]) & (np.minimum(*two("wetp", NEW)) >= r["water_now"]) & (np.maximum(*two("wetp", OLD)) <= r["wet"])
        before = np.minimum(*two("mid", OLD)); now = np.maximum(*two("mid", NEW))
        trees = (c["trees"] >= r["tree_share"]) & (before >= r["tree_before"]) & (now < r["tree_now"]) & (np.minimum(before - now, jump("mid")) >= r["tree_drop"]) & (np.maximum(*two("red", NEW)) < r["tree_sand"])
    return np.select([water, bare, trees], [2, 1, 3], 0).astype(np.uint8)


def patches(k: np.ndarray, least=RULE["cells"]) -> np.ndarray:
    """Drops groups of fewer than `least` cells of one kind (neighbours also across corners)."""
    out = np.zeros_like(k)
    for kind in (1, 2, 3):
        lab, n = ndimage.label(k == kind, np.ones((3, 3)))
        size = np.bincount(lab.ravel(), minlength=n + 1); size[0] = 0
        out[size[lab] >= least] = kind
    return out


def together(folder, names=None):
    """All blocks of a folder as one big array per name, and the block number of the corner (row 0 is north)."""
    b = blocks(); x0, y0 = min(x for x, _ in b), min(y for _, y in b); w, h = max(x for x, _ in b) - x0 + 1, max(y for _, y in b) - y0 + 1
    out = {}
    for x, y in b:
        with np.load(Path(folder) / f"{x}_{y}.npz") as z:
            for k in names or z.files:
                a = z[k]
                if a.ndim != 2: continue
                if k not in out: out[k] = np.full((h * N, w * N), np.nan if a.dtype.kind == "f" else 0, a.dtype)
                r = (h - 1 - (y - y0)) * N; c = (x - x0) * N
                out[k][r:r + N, c:c + N] = a
    return out, (x0, y0, w, h)


def land(at):
    x0, y0, w, h = at; out = np.zeros((h * N, w * N), bool)
    for x, y in blocks(): out[(h - 1 - (y - y0)) * N:(h - (y - y0)) * N, (x - x0) * N:(x - x0 + 1) * N] = inside(x, y)
    return out


if __name__ == "__main__":
    c, at = together(sys.argv[1]); s, _ = together(sys.argv[2])
    k = patches(np.where(land(at), rule(c, s), 0))
    np.savez_compressed(sys.argv[3], k=k, at=np.array(at))
    for i, name in enumerate(("", "bare or built", "new water", "lost trees")):
        if i: print(name, int((k == i).sum()), "cells", round((k == i).sum() * .0144, 1), "km2", ndimage.label(k == i, np.ones((3, 3)))[1], "patches")
