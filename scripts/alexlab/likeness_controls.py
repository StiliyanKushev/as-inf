"""Sensitivity of the synthetic character check to colour, scale and crop.

All operations are on transient 112 px feature inputs or the supplied
synthetic portraits. No modified photos or vectors are written. No scores
for the original inspiration or any real people. Report all conditions.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from collections import defaultdict
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import Portrait, ROOT, comparable_faces, read, stages
from stage_faces import on_grid

METHODS=("base","grey","contrast","inner","lowpass","inner_lowpass")
WIDTHS=(48,72,96,128,160,192)
SOURCE=("WP","WJ","WL","WG","WZ","WZR","WZS","WTH","WTO","WTN","WTI","WTR","WQ","WQE","WQS","WQM","WZP","WZN","WZM","XP","XPC")


def transform(sample,method):
    """Same transform for the anchor, reserve and probes."""
    if sample.shape!=(112,112,3) or sample.dtype!=np.uint8 or method not in METHODS:
        raise ValueError("Check aligned crop or transform")
    if method=="base":
        return sample
    grey=cv.cvtColor(sample,cv.COLOR_BGR2GRAY).astype(np.float32)
    y,x=np.ogrid[:112,:112]
    # The normalized OpenCV template places eyes near (38,52) and (74,52).
    distance=np.hypot((x-56)/35,(y-63)/44)
    if method!="grey":
        core=grey[distance<.92]
        sd=core.std()
        if sd<2.:
            raise ValueError("Insufficient contrast")
        grey=128.+(grey-core.mean())*32./sd
    if "lowpass" in method:
        grey=cv.GaussianBlur(grey,(0,0),1.5)
    if "inner" in method:
        grey=128.+(grey-128.)*np.clip((1.22-distance)/.30,0.,1.)
    return np.repeat(np.rint(grey).clip(0,255).astype(np.uint8)[:,:,None],3,axis=2)


def views(p,im,box):
    aligned=p.rec.alignCrop(im,box)
    return encode(p,aligned)


def encode(p,aligned):
    result=[]
    for method in METHODS:
        y=p.rec.feature(transform(aligned,method)).flatten().copy()
        n=float(np.linalg.norm(y))
        if not np.isfinite(n) or n<=0:
            raise ValueError("Bad features")
        result.append(y/n)
    return np.stack(result)


def matched(p,im):
    found=p.prominent(im)
    if comparable_faces(found)!=1:
        raise ValueError("Missing or ambiguous lead")
    return found[0]


def metric(v,refs):
    return np.median((v*refs).sum(axis=-1),axis=0)


def scales(p,refs):
    for path in sorted((ROOT/"assets/persona_refs").glob("persona_*.png")):
        x=read(path)
        box=matched(p,x)
        for width in (0,*WIDTHS):
            y=x
            if width:
                side=round(x.shape[1]*width/box[2])
                y=cv.resize(x,(side,side),interpolation=cv.INTER_AREA)
            scores=metric(views(p,y,on_grid(box,x.shape,y.shape)),refs)
            for name,v in zip(METHODS,scores,strict=True):
                yield dict(portrait=path.stem,width=width,method=name,reserve=round(float(v),5))


def probes(p,lab,names,refs):
    used=set()
    for b in names:
        if b not in SOURCE:
            raise ValueError("Unrecognised trial")
        group=defaultdict(dict)
        for path,row in stages(lab,b):
            if row["stage"] in ("off","identity","post"):
                group[row["case"]][row["stage"]]=path
        for label,files in group.items():
            first,left,right=(read(files[t]) for t in ("identity","off","post"))
            if left.shape!=right.shape:
                raise ValueError("Unmatched resolutions")
            origin=matched(p,first)
            for frame in (left,right):
                actual=matched(p,frame)
                predicted=on_grid(origin,first.shape,frame.shape)
                if np.linalg.norm(actual[:2]-predicted[:2])>.4*origin[2]:
                    raise ValueError("Check the lead face")
            key=hashlib.sha256(left.tobytes()+right.tobytes()).hexdigest()
            if key in used:
                continue
            used.add(key)
            box=on_grid(origin,first.shape,left.shape)
            views_left=views(p,left,box)
            views_right=views(p,right,box)
            l,r=metric(views_left,refs),metric(views_right,refs)
            agreement=(views_left*views_right).sum(axis=1)
            for name,x,y,z in zip(METHODS,l,r,agreement,strict=True):
                yield dict(batch=b,case=label,method=name,before=round(float(x),5),after=round(float(y),5),
                           delta=round(float(y-x),5),pair=round(float(z),5))


def write(rows,dest):
    rows=list(rows)
    if not rows:
        raise ValueError("No complete rows")
    with dest.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(dest.name,len(rows))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+",choices=SOURCE)
    parser.add_argument("--reserve",type=Path,required=True)
    parser.add_argument("--scales",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    p=Portrait(args.lab/"tools",ROOT/"assets/persona_refs",args.reserve)
    refs=[]
    for path in sorted(args.reserve.glob("*.png")):
        a=read(path)
        refs.append(views(p,a,matched(p,a)))
    refs=np.stack(refs)
    if not np.allclose(refs[:,0],p.reserve,atol=.00001):
        raise ValueError("Check baseline alignment")
    if args.scales:
        write(scales(p,refs),args.scales)
    write(probes(p,args.lab,args.batches,refs),args.out)


if __name__=="__main__":
    main()
