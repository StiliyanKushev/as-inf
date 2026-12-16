"""Paired skin diagnostics on original, same-size Klein and Z outputs.

Only reads generated frames. Does not resample pixels, detect identity or
save cropped faces. Compare the same locations, reducing masks to areas
both stages classify as skin. Hair and face motion can still move texture
between locations. A change in high-frequency energy is not a realism score.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import cv2 as cv
import numpy as np

from check_face_light import parse
from eyewear import parser
from face_contrast import SKIN, micro
from measure import Locations, comparable_faces, read, stages
from runner import check_name

LEVELS=(.8,2.,5.,12.)


def bands(light,gate):
    """Absolute brightness residuals, in L*, on original pixels."""
    if light.shape!=gate.shape or gate.dtype!=bool or gate.sum()<256:
        raise ValueError("Check same-grid mask")
    out={}
    base=light
    for i,r in enumerate(LEVELS):
        smooth=cv.GaussianBlur(light,(0,0),r)
        out["band"+str(i)]=(base-smooth)[gate]
        base=smooth
    out["coarse"]=base[gate]
    return out


def stats(a,b):
    if len(a)!=len(b) or len(a)<256:
        raise ValueError("Insufficient or unmatched common pixels")
    a,b=a.astype(np.float64),b.astype(np.float64)
    corr=float(np.corrcoef(a,b)[0,1]) if min(a.std(),b.std())>1e-6 else None
    ratio=float(b.std()/a.std()) if a.std()>1e-6 else None
    return dict(sd_before=a.std(),sd_after=b.std(),sd_ratio=ratio,corr=corr,
                bias=(b-a).mean(),mae=np.abs(b-a).mean(),
                p95_before=np.quantile(np.abs(a),.95),p95_after=np.quantile(np.abs(b),.95))


def common(labels,box,radius):
    area=np.logical_and.reduce([np.isin(m,SKIN) for m in labels]).astype(np.uint8)
    if radius<1 or radius>32:
        raise ValueError("Invalid margin")
    mask=cv.erode(area,np.ones((radius*2+1,)*2,np.uint8),iterations=1,
                  borderType=cv.BORDER_CONSTANT,borderValue=0)
    x,y,w,h=[int(np.rint(v)) for v in box[:4]]
    yy,xx=np.ogrid[:mask.shape[0],:mask.shape[1]]
    return (mask>0)&(xx>=x)&(xx<x+w)&(yy>=y)&(yy<y+h)


def paired(old,new,loc,nets):
    if old.shape!=new.shape or old.ndim!=3 or old.shape[2]!=3:
        raise ValueError("Require registered 8-bit RGB frames")
    if old.dtype!=np.uint8 or new.dtype!=np.uint8:
        raise ValueError("Check source precision")
    boxes=[loc.prominent(im) for im in (old,new)]
    if not all(comparable_faces(b)==1 for b in boxes):
        yield dict(status="ambiguous")
        return
    first,last=[b[0] for b in boxes]
    dist=np.linalg.norm((first[4:14]-last[4:14]).reshape(5,2),axis=1)
    movement=dict(mean_move_px=float(dist.mean()),max_move_px=float(dist.max()),
                  width=float(first[2]),height=float(first[3]))
    maps=[]
    for net in nets:
        maps.extend(parse(im,first,net) for im in (old,new))
    # No warping, identical context in each crop and a margin for the kernels.
    x,y,w,h=[int(np.rint(v)) for v in first[:4]]
    region=np.s_[max(0,y-54):y+h+54,max(0,x-54):x+w+54]
    light=[cv.cvtColor(im[region].astype(np.float32)/255,cv.COLOR_BGR2LAB)[:,:,0]
           for im in (old,new)]
    for margin in (6,12):
        mask=common(maps,first,margin)[region]
        base=dict(movement,margin=margin,common=int(mask.sum()))
        if mask.sum()<256:
            yield dict(base,status="small")
            continue
        a,b=[micro(l/100.,mask) for l in light]
        base.update(status="ok",before=a,after=b)
        left,right=[bands(l,mask) for l in light]
        for key in left:
            yield dict(base,band=key,**stats(left[key],right[key]))


def report(lab,batches):
    loc=Locations(lab/"tools")
    nets=[parser(lab/"scratch/masks",k) for k in ("resnet18_v2","segformer_b0")]
    for b in batches:
        pairs=defaultdict(dict)
        for file,row in stages(lab,check_name(b)):
            if row["stage"] in ("identity","texture"):
                pairs[row["case"]][row["stage"]]=file
        if not pairs:
            raise ValueError("No matching stages")
        for case,files in pairs.items():
            if set(files)!={"identity","texture"}:
                raise ValueError(f"{b}/{case} lacks a stage")
            before,after=[read(files[k]) for k in ("identity","texture")]
            for row in paired(before,after,loc,nets):
                yield dict(batch=b,case=case,**row)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batches",nargs="+")
    p.add_argument("--out",type=Path,required=True)
    opt=p.parse_args()
    cv.setNumThreads(2)
    rows=list(report(opt.lab,opt.batches))
    names=list(dict.fromkeys(k for row in rows for k in row))
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"rows across",len({(r['batch'],r['case']) for r in rows}),"pairs")
