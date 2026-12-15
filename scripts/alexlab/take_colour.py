"""Describe palette changes on the second takes, without scoring quality.

These are whole-frame distributions. Content, darkness, contrast and the area
of each colour all matter. Never interpret them as changes to a specific garment.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import stages, read


def describe(frame):
    if frame.shape[1]*5 != frame.shape[0]*4:
        raise ValueError("Expected a 4 by 5 portrait")
    rgb=cv.resize(frame,(640,800),interpolation=cv.INTER_AREA)[:,:,::-1].astype(np.float32)/255
    lab=cv.cvtColor(rgb, cv.COLOR_RGB2LAB)
    L,a,b=cv.split(lab)
    C=np.hypot(a,b)
    spread=rgb.max(axis=2)-rgb.min(axis=2)
    p10,p50,p90=np.percentile(L,[10,50,90])
    lit=(L>18)&(L<88)
    if lit.sum()<5000:
        raise ValueError("Insufficient midtones")
    return {k:round(float(v),3) for k,v in dict(
        median_L=p50, dark_L=p10, light_L=p90, contrast=p90-p10,
        median_C=np.median(C), C75=np.percentile(C,75), strong_C=np.percentile(C,90),
        mid_C=np.median(C[lit]), strong_mid_C=np.percentile(C[lit],90),
        median_b=np.median(b), median_RGB_spread=np.median(spread)*255,
        near_black_pct=(L<5).mean()*100, near_white_pct=(L>95).mean()*100,
    ).items()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=[]
    for batch in args.batches:
        for path,r in stages(args.lab,batch):
            if batch=="A":
                if r["stage"]!="source" or r["variant"]!="control" or r["seed"]!=27012026:
                    continue
            elif r["stage"] not in ("scene","final"):
                continue
            rows.append(dict(**r,**describe(read(path)),path=str(path.relative_to(args.lab))))
    if not rows:
        raise ValueError("No matching frames")
    with args.out.open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("Verified",len(rows),"frames")


if __name__=="__main__":
    main()
