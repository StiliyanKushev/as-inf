"""Coarse, paired colour and exposure errors from a whole reference photograph.

No geometric registration. If the scene moves the score changes. Lower numbers
can also result from copying. Use alongside, never instead of, visual checks.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import read, stages
from prepare_depth import FIXED, SCENES


def cells(frame, columns):
    if (frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8
            or frame.shape[0]*4 != frame.shape[1]*5):
        raise ValueError("Expected an 8-bit 4 by 5 photograph")
    # Use the same grid at every source resolution. Compute Lab before
    # averaging, avoiding the channel bias of means in encoded RGB.
    scaled = cv.resize(frame, (640, 800), interpolation=cv.INTER_AREA)
    lab = cv.cvtColor(scaled.astype(np.float32)/255, cv.COLOR_BGR2LAB)
    return cv.resize(lab, (columns, columns*5//4), interpolation=cv.INTER_AREA)


def compare(original, render):
    if original.shape != render.shape or original.shape[-1] != 3:
        raise ValueError("Mismatched Lab cells")
    l, a, b = np.moveaxis(render-original, -1, 0)
    return {k:round(float(v), 4) for k,v in dict(
        lightness_abs=np.abs(l).mean(), chroma_plane_distance=np.hypot(a,b).mean(),
        lightness_p90=np.percentile(np.abs(l),90), lightness_bias=l.mean(),
        red_bias=a.mean(), yellow_bias=b.mean()).items()}


def build(lab, batches, columns):
    inputs = {r["scene"]:cells(read(f),columns) for f,r in stages(lab,"A")
              if r["stage"]=="source" and r["variant"]=="control" and r["seed"]==FIXED}
    if set(inputs) != set(SCENES):
        raise ValueError("Check original source scenes")
    for batch in batches:
        for path,row in stages(lab,batch):
            if row["stage"]!="scene" or row["scene"] not in inputs:
                continue
            original=inputs[row["scene"]]
            render=cells(read(path),columns)
            yield dict(batch=batch,case=row["case"],scene=row["scene"],seed=row["seed"],
                       variant=row["variant"],cols=columns,**compare(original,render))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--columns",choices=(4,8,16),type=int,default=8)
    parser.add_argument("--out",type=Path,required=True)
    opt=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(build(opt.lab,opt.batches,opt.columns))
    if not rows:
        raise ValueError("No matching cases")
    with opt.out.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"paired scenes")


if __name__=="__main__":
    main()
