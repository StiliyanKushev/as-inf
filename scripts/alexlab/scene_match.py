"""Inspect scene structure through local edge matches on the side bands only.

This intentionally ignores the centre of the composition. This is a conservative
flag for near-verbatim reuse, not a measure of resemblance or of picture quality.
Scale, perspective and lighting changes may lower the match count. Repeated
architectural elements and fences can raise it even without copying. A cell can
contain part of a person. There is no face detection or identification.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from collections import Counter

import cv2 as cv
import numpy as np
from measure import read, stages
from repeats import normalized

SIZE=48


def band_locations(h,w):
    for y in range(16,h-SIZE,SIZE):
        for x in (8,56,104,w-152,w-104,w-56):
            yield x,y


def match(generated, source):
    src=normalized(source)
    gen=normalized(generated)
    if src.shape!=gen.shape:
        raise ValueError(f"Different aspect ratios {gen.shape} and {src.shape}")
    h,w=src.shape
    # Search within a 64-px vertical excursion. This finds translated structures,
    # including position-shifted edits, without lining up the whole source image.
    data=[]
    for x,y in band_locations(h,w):
        t=gen[y:y+SIZE,x:x+SIZE]
        if t.std()<3.2:
            continue
        top=max(0,y-64)
        band=src[top:y+SIZE+64,:]
        corr=cv.matchTemplate(band,t,cv.TM_CCOEFF_NORMED)
        _,score,_,(sx,sy)=cv.minMaxLoc(corr)
        data.append((x,y,x-sx,y-(sy+top),float(score)))
    hits=[r for r in data if r[4]>=.70]
    near=[r for r in hits if abs(r[2])<=4 and abs(r[3])<=4]
    bins=Counter((dx+i,dy+j) for _,_,dx,dy,_ in hits for i in range(-3,4) for j in range(-3,4))
    if hits:
        (mx,my),n=bins.most_common(1)[0]
        cluster=[a for a in hits if abs(a[2]-mx)<=3 and abs(a[3]-my)<=3]
        dx,dy=np.rint(np.median(np.array(cluster)[:,2:4],axis=0)).astype(int)
    else:
        dx=dy=n=0
    return dict(searchable=len(data),source_tiles=len(hits),direct_tiles=len(near),
                source_cluster=n,source_dx=int(dx),source_dy=int(dy),
                peak=round(max((a[4] for a in data),default=0.),4),
                median=round(float(np.median([a[4] for a in data])),4) if data else 0.)


def reference_files(lab,batch):
    """Return each case's own input if several different scene sets exist."""
    if batch in ("GZ","GZ2","KCA","KCB","KCC","KCD"):
        return "case",{r["case"]:file for file,r in stages(lab,batch)
                       if r["stage"]=="source"}
    if batch in ("XP","XPC"):
        return "case",{r["case"]:file for file,r in stages(lab,batch)
                       if r["stage"]=="scene"}
    fixed=("WP","WI","WN","WG","WL","FH","FR","FW","FX","WLH","WLN","WLO","WZ","WZR","WZS","WTH","WTO","WTN","WTI","WTR","WDX","WDZ","WQ","WQE","WQS","WQM","WZP","WZN","WZM","LS","LSA","LSF","LSC","LSD","LSE","LSG","LSH","LSJ")
    if batch in ("JM","WH","WJ","WK","WC","WD",*fixed):
        # These edits hold a generated frame fixed throughout the trial.
        use="scene" if batch in fixed else "source"
        return "case",{r["case"]:file for file,r in stages(lab,batch)
                        if r["stage"]==use}
    return "scene",{r["scene"]:file for file,r in stages(lab,"A")
                    if r["stage"]=="source" and r["variant"]=="control"}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batch",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--stages",nargs="+",default=["scene","identity","final"])
    parser.add_argument("--scenes",nargs="+")
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=[]
    for batch in args.batch:
        index,refs=reference_files(args.lab,batch)
        default=None if index=="case" else ["beach","plaza","stairs"]
        allowed=args.scenes or default
        for image,r in stages(args.lab,batch):
            if r["stage"] not in args.stages or (allowed and r["scene"] not in allowed):
                continue
            source=refs[r[index]]
            if image==source:
                continue
            ref=read(source)
            rows.append(dict(**r,**match(read(image),ref),path=str(image.relative_to(args.lab))))
    if not rows:
        raise SystemExit("No entries selected")
    with args.out.open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Checked {len(rows)} files")


if __name__=="__main__":
    main()
