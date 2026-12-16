"""Report changes in hair lightness with two independent parser checkpoints.

Both hair and neighbouring skin are measured on the decoded input pixels.
The signed difference partly controls exposure, but it does not separate
hair dye from cast shadow, orientation, highlight or styling changes.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from eyewear import WEIGHTS, crop, parser, segments
from measure import Locations, comparable_faces, read, stages
from runner import sha,check_name

HAIR=17


def summarize(photo,labels,origin,box,shape):
    left,top,side=origin
    x,y,w,h=box[:4]
    if photo.shape[:2]!=(side,side) or len(labels.shape)!=2:
        raise ValueError("Check square parser region and class mask")
    if min(w,h)<1:
        raise ValueError("Invalid detection")
    # Keep the area above the lower lip. This avoids shoulders, clothing
    # and long strands near other people. Never include a reflected edge.
    grid=cv.resize(labels,(side,side),interpolation=cv.INTER_NEAREST)
    ry,rx=np.ogrid[:side,:side]
    region=((ry+top)<y+.78*h)&((ry+top)>=y-.65*h)&(abs(rx+left-x-w/2.)<.85*w)
    if not region.any():
        raise ValueError("Empty window")
    valid=(ry+top>=0)&(ry+top<shape[0])&(rx+left>=0)&(rx+left<shape[1])
    coverage=float((region&valid).sum()/region.sum())
    region&=valid
    lab=cv.cvtColor(photo.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    kernel=np.ones((5,5),np.uint8)
    def inner(which):
        return region & cv.erode((grid==which).astype(np.uint8),kernel).astype(bool)
    hair=inner(HAIR)
    skin=inner(1)
    count=int(hair.sum())
    values=dict(hair_pixels=count,skin_pixels=int(skin.sum()),coverage=round(coverage,4))
    if coverage<.9 or min(count,values["skin_pixels"])<max(100,.03*w*h):
        return values,hair
    lo,mid,hi=np.percentile(lab[:,:,0][hair],[25,50,75])
    skin_L=np.median(lab[:,:,0][skin])
    return dict(**values,hair_L=round(float(mid),3),hair_Q1=round(float(lo),3),
                hair_Q3=round(float(hi),3),skin_L=round(float(skin_L),3),
                delta=round(float(mid-skin_L),3),hair_b=round(float(np.median(lab[:,:,2][hair])),3)),hair


def inspect(bgr,loc,nets):
    boxes=loc.prominent(bgr)
    if comparable_faces(boxes)!=1:
        return {"status":"ambiguous"}
    box=boxes[0]
    x,y,w,h=box[:4]
    if min(w,h)<48:
        return {"status":"small"}
    view,origin=crop(bgr,box,2.4)
    if x<0 or y<0 or x+w>bgr.shape[1] or y+h>bgr.shape[0]:
        return {"status":"edge"}
    masks=[]
    values={}
    for key,net in nets.items():
        stats,mask=summarize(view,segments(net,view),origin,box,bgr.shape)
        masks.append(mask)
        values.update({key+"_"+k:v for k,v in stats.items()})
    iou=(masks[0]&masks[1]).sum()/max(1,(masks[0]|masks[1]).sum())
    valid=all(k+"_delta" in values for k in nets)
    return dict(status="small_area" if not valid else ("ok" if iou>=.65 else "disagreement"),
                head_w=round(float(w),2),iou=round(float(iou),3),**values)


def main():
    parser_=argparse.ArgumentParser(description=__doc__)
    parser_.add_argument("lab",type=Path)
    parser_.add_argument("batches",nargs="+")
    parser_.add_argument("--stages",nargs="+",default=["scene"])
    parser_.add_argument("--out",type=Path,required=True)
    opt=parser_.parse_args()
    cv.setNumThreads(2)
    loc=Locations(opt.lab/"tools")
    nets={k:parser(opt.lab/"scratch/masks",k) for k in WEIGHTS}
    rows=[]
    for batch in opt.batches:
        for path,meta in stages(opt.lab,check_name(batch)):
            if meta["stage"] in opt.stages:
                rows.append(dict(**meta,sha256=sha(path),**inspect(read(path),loc,nets)))
    if not rows:
        raise ValueError("No matching frames")
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"frames,",sum(r["status"]=="ok" for r in rows),"in both masks")


if __name__=="__main__":
    main()
