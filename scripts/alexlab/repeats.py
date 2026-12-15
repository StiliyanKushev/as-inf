"""Flag candidate horizontal echoes in the image. No face detection or recognition.

A fixed-width analysis copy gives comparable search distances. Each sufficiently
textured tile is compared to tiles well to its right using centred correlation
of gradients. Count *distinct cells* agreeing on the same displacement.
Architecture, vertical slats and patterns can yield valid matches. Always check
the two image regions before calling a match a rendering defect.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from pathlib import Path

import cv2 as cv
import numpy as np
from measure import archive, read, stages


def normalized(bgr, width=640):
    w=width
    h=round(bgr.shape[0]*w/bgr.shape[1])
    g=cv.cvtColor(bgr,cv.COLOR_BGR2GRAY) if bgr.ndim==3 else bgr
    g=cv.resize(g,(w,h),interpolation=cv.INTER_AREA)
    g=cv.GaussianBlur(g,(3,3),.65).astype(np.float32)
    # Vertical and horizontal contours. Fine sensor noise alone carries little weight.
    return g-cv.GaussianBlur(g,(0,0),2.6)


def hits(image, minimum=.58, size=48):
    h,w=image.shape
    for y in range(0,h-size+1,size):
        for x in range(0,w-size-round(w*.16),size):
            tile=image[y:y+size,x:x+size]
            if tile.std()<3.2:
                continue
            left=x+round(w*.16)
            top=max(0,y-size//2)
            band=image[top:y+size+size//2,left:]
            r=cv.matchTemplate(band,tile,cv.TM_CCOEFF_NORMED)
            _,score,_,(sx,sy)=cv.minMaxLoc(r)
            if score >= minimum:
                yield (left+sx-x,top+sy-y,x,y,round(score,4))


def check(bgr):
    candidates=list(hits(normalized(bgr)))
    if not candidates:
        return dict(offset_x=0,offset_y=0,match_tiles=0,hits=0,y_span=0,x_span=0,best=0,example="")
    # Vote in a +/- 3px neighbourhood. Each tile can vote only once per peak.
    bins=Counter((x+i,y+j) for x,y,*_ in candidates for i in range(-3,4) for j in range(-3,4))
    (dx,dy),n=bins.most_common(1)[0]
    group=[a for a in candidates if abs(a[0]-dx)<=3 and abs(a[1]-dy)<=3]
    assert len(group)==n
    mx,my=np.rint(np.median(np.array(group)[:,:2],axis=0)).astype(int)
    xs=[a[2] for a in group]
    ys=[a[3] for a in group]
    a,b,p,q,conf=max(group,key=lambda x:x[4])
    return dict(offset_x=int(mx),offset_y=int(my),match_tiles=n,hits=len(candidates),
                y_span=max(ys)-min(ys)+48,x_span=max(xs)-min(xs)+48,best=conf,
                example=f"{p},{q} + {a},{b}")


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
        items=archive(args.lab/"archive") if batch=="archive" else stages(args.lab,batch)
        for file,row in items:
            if row["stage"] not in args.stages or args.scenes and row["scene"] not in args.scenes:
                continue
            rows.append(dict(**row,**check(read(file)),path=str(file.relative_to(args.lab))))
    if not rows:
        raise SystemExit("No entries selected")
    with args.out.open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        w.writerows(rows)
    print(f"Checked {len(rows)} files. Candidate count by matching tile count",Counter(r["match_tiles"] for r in rows))


if __name__=="__main__":
    main()
