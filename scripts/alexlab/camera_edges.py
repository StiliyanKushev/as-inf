"""Compare edges that survive changes in camera adapters.

Pair within each rendered scene. Hold viewing size, local contrast and
edge direction roughly fixed. Count rejected areas and both coverage
directions. Repetitions on architecture can still match by chance.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from camera_style import OPTIONS, SETS, SEED
from edge_width import sample
from measure import read, stages

VIEW = (960, 1200)
MIN_COUNT = 40
MIN_CELLS = 4


def frame_features(frame):
    h, w = frame.shape[:2]
    if w < VIEW[0] or w * 5 != h * 4 or frame.dtype != np.uint8:
        raise ValueError("Check camera frame")
    image = cv.cvtColor(cv.resize(frame, VIEW, interpolation=cv.INTER_AREA), cv.COLOR_BGR2GRAY)
    return image, sides(sample(image))


def sides(features):
    x, y = features[:, :2].T
    return features[(y >= 72) & (y < 816) & ((x < 195) | (x >= 765))]


def nearest(a, b, shape, radius, ratio):
    # Gradient peaks have integer coordinates and are distinct within one frame.
    lut = np.full(shape, -1, np.int32)
    xx, yy = b[:, :2].astype(int).T
    lut[yy, xx] = np.arange(len(b))
    x, y = a[:, :2].astype(int).T
    best = np.full(len(a), -1, np.int32)
    if not len(b):
        return best
    limit = np.cos(np.deg2rad(20))
    # Stable treatment of ties. A reverse lookup rejects many-to-one matches.
    offsets = sorted((i*i+j*j, i, j) for i in range(-radius, radius+1)
                     for j in range(-radius, radius+1) if i*i+j*j <= radius*radius)
    for _, dx, dy in offsets:
        valid = ((best < 0) & (x+dx >= 0) & (x+dx < shape[1])
                 & (y+dy >= 0) & (y+dy < shape[0]))
        ids, = np.nonzero(valid)
        if not len(ids):
            break
        matches = lut[y[ids]+dy, x[ids]+dx]
        ids, matches = ids[matches >= 0], matches[matches >= 0]
        if len(ids):
            p, q = a[ids], b[matches]
            keep = ((p[:, 2]*q[:, 2] + p[:, 3]*q[:, 3] >= limit)
                    & (p[:, 5] <= ratio*q[:, 5]) & (q[:, 5] <= ratio*p[:, 5]))
            best[ids[keep]] = matches[keep]
    return best


def neighbours(image, coords):
    tiles = np.lib.stride_tricks.sliding_window_view(image, (15, 15))
    x, y = coords[:, :2].astype(int).T
    regions = tiles[y-7, x-7].astype(np.float32)
    regions -= regions.mean(axis=(1, 2), keepdims=True)
    norm = np.sqrt(np.sum(regions**2, axis=(1, 2), keepdims=True))
    return regions / np.maximum(norm, 1.e-6)


def pairs(before, after, radius=3, ratio=1.4):
    left, a = before
    right, b = after
    if left.shape != right.shape or ratio < 1 or not 0 <= radius <= 6:
        raise ValueError("Use matching views and bounded search")
    f = nearest(a, b, left.shape, radius, ratio)
    r = nearest(b, a, right.shape, radius, ratio)
    ids, = np.nonzero(f >= 0)
    ids = ids[r[f[ids]] == ids]
    a, b = a[ids], b[f[ids]]
    # Limit temporary memory on highly textured scenes.
    keep = np.empty(len(a), bool)
    for i in range(0, len(a), 2048):
        s = slice(i, i+2048)
        keep[s] = np.sum(neighbours(left, a[s]) * neighbours(right, b[s]), axis=(1, 2)) >= .90
    return a[keep], b[keep]


def report(before, after, radius=3, ratio=1.4):
    p, q = pairs(before, after, radius, ratio)
    cell = (p[:, 0]//32 + 30*(p[:, 1]//32)).astype(int)
    used = np.unique(cell)
    base, current = len(before[1]), len(after[1])
    row = dict(radius=radius, ratio=ratio, baseline=base, candidate=current, paired=len(p),
               left=int((p[:, 0] < 195).sum()), cells=len(used),
               baseline_share=round(len(p)/base, 4) if base else "",
               candidate_share=round(len(p)/current, 4) if current else "")
    if len(p) < MIN_COUNT or len(used) < MIN_CELLS:
        return dict(row, status="sparse")
    # Use one vote per cell so a long straight post cannot dominate by length.
    def centre(values):
        return np.array([np.median(values[cell == c]) for c in used])
    delta = centre(q[:, 4] - p[:, 4])
    fields = dict(delta=np.median(delta), p25=np.percentile(delta, 25), p75=np.percentile(delta, 75),
                  old_width=np.median(centre(p[:, 4])), new_width=np.median(centre(q[:, 4])),
                  shift=np.median(centre(np.linalg.norm(p[:, :2]-q[:, :2], axis=1))),
                  contrast_change=np.median(centre(q[:, 5]-p[:, 5])))
    return dict(row, status="ok", **{k: round(float(v), 4) for k, v in fields.items()})


def audit(lab, batch, *, repeat=False):
    paths = {}
    for path, meta in stages(lab, batch):
        if meta["stage"] != "scene":
            continue
        key = meta["scene"], meta["variant"]
        if key in paths:
            raise ValueError("Duplicate scene")
        paths[key] = path
    if set(paths) != {(s,v) for s in SETS[batch] for v in OPTIONS}:
        raise ValueError("Need one complete camera batch")
    if repeat:
        prior,variant = ("MR","close") if batch=="KCA" else ("WJ","written4")
        earlier = {m["scene"]:p for p,m in stages(lab,prior) if m["stage"]=="scene"
                   and m["variant"]==variant and m["seed"]==SEED}
        if set(earlier)!=set(SETS[batch]):
            raise ValueError("Need every prior baseline")
    for scene in SETS[batch]:
        base = frame_features(read(paths[scene, "base"]))
        if repeat:
            baseline = frame_features(read(earlier[scene]))
            for r,k in ((3,1.4),(6,1.65)):
                yield dict(batch=batch, scene=scene, variant="base", prior=prior+"/"+variant,
                           **report(baseline,base,r,k))
            continue
        for v in OPTIONS:
            if v == "base":
                continue
            current = frame_features(read(paths[scene, v]))
            for r, k in ((3, 1.4), (6, 1.65)):
                yield dict(batch=batch, scene=scene, variant=v, **report(base, current, r, k))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab", type=Path)
    p.add_argument("batch", choices=SETS)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--repeat", action="store_true", help="Compare the control with the earlier run")
    args = p.parse_args()
    cv.setNumThreads(2)
    rows = list(audit(args.lab, args.batch, repeat=args.repeat))
    with args.out.open("x", newline="") as out:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "comparisons,", sum(r["status"] == "sparse" for r in rows), "sparse")
