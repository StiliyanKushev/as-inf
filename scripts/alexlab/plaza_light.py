"""Audit one plaza sequence at a common scale. Use only on the inspected framing.

The source is the actual 4:5 crop supplied to Krea, rescaled by node 13. The
shifted render requires different coordinates. Widths are image-space estimates,
not an optical model. Correlated transects along one edge are not replicates.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from finish import SCENE_INPUT, FIXED
from measure import read, stages
from runner import sha

SOURCE="82d8bd4070a62311f920984b03ccd2ef441a68a62f4098ff61763d41fa1bdf07"
# Cornflower-blue sky, white knit and trousers, shoulder, canal, pavement,
# alternating blue and ivory tiles. Coordinates are centres and half-sizes.
REGIONS = [{"sky":[156,50,40,18],"knit":[368,471,44,28],"pants":[329,814,26,34],"shin":[354,1036,11,16],"shoulder":[491,371,15,12],"water":[662,840,18,26],"stone":[252,1201,34,16],"blue":[34,551,24,17]},
           {"sky":[446,50,40,18],"knit":[660,471,44,28],"pants":[620,814,26,34],"shin":[643,1036,11,16],"shoulder":[776,371,15,12],"water":[945,840,18,26],"stone":[528,1201,34,16],"blue":[292,551,24,17]}]
CHECKS = [
    ("A","control","source"), ("A","control","scene"),
    ("A","control","identity"), ("A","control","grade"), ("A","control","final"),
    ("K","second_crop","identity"), ("Z","z33","roundtrip"),
    ("Z","z15","final"), ("Z","z33","final"),
]


def standard(bgr):
    h,w=bgr.shape[:2]
    if h*4!=w*5:
        raise ValueError("Check aspect ratio")
    return cv.resize(bgr,(1088,1360),interpolation=cv.INTER_AREA) if w!=1088 else bgr


def transition(values, lo=.20, hi=.80):
    """Distance between crossings on a smoothed dark-to-light profile.

    Use separated bands for the plateaus. Find the first upward crossing of
    each level within the edge, with subpixel interpolation. Return no width
    for a weak or incorrectly framed transition.
    """
    u=np.asarray(values,dtype=float)
    a,b=np.median(u[:7]),np.median(u[-7:])
    if b-a<10:
        return np.nan
    y=(u-a)/(b-a)
    def cross(t):
        jj=np.flatnonzero((y[5:-6]<t)&(y[6:-5]>=t))+5
        if not len(jj):
            return np.nan
        j=jj[0]
        return j+(t-y[j])/(y[j+1]-y[j])
    width=cross(hi)-cross(lo)
    return width if width>0 else np.nan


def shadow(img,source=False,*,adjacent=False):
    """One diagonal shadow cast between the shoes, with no railing or shoe pixels."""
    h,w=img.shape[:2]
    if w*5!=h*4 or w not in (1080,1088):
        raise ValueError("Check shadow sampling scale")
    yprime=cv.cvtColor(img,cv.COLOR_BGR2GRAY).astype(np.float32)
    # Vertical transects across an edge with a local slope of about 0.73.
    # Scale the line location, but never resize the posting file a second
    # time. Sample actual pixel columns and whole one-row increments.
    scale=w/1088.
    if source and adjacent:
        raise ValueError("Choose one framing")
    # The second take has a different angle. Avoid the grout lines beside
    # this part of the edge. The endpoints were selected on the untreated PNG.
    xs=(np.arange(501,540,dtype=np.float32) if adjacent else
        np.arange(793,832,dtype=np.float32)-(279 if source else 0))
    xs=np.rint((xs+.5)*scale-.5)
    dy=np.arange(-20,21,dtype=np.float32)
    ref_x=(xs+.5)/scale-.5+(279 if source else 0)
    slope=.64 if adjacent else .73
    ys=((1216.5+slope*(ref_x-500)) if adjacent else
        (1152.5+slope*(ref_x-724)+(8 if source else 0)))*scale-.5
    grid_x,grid_y=np.broadcast_arrays(xs[:,None],ys[:,None]+dy)
    yy=cv.remap(yprime,grid_x,grid_y,cv.INTER_LINEAR)
    sm=cv.GaussianBlur(yy,(3,1),sigmaX=.66)
    width=np.array([transition(p) for p in sm])/np.hypot(1,slope)
    valid=np.isfinite(width)
    if valid.sum()<len(xs)*.65:
        raise ValueError("Too few valid transects. Inspect the patch.")
    low,high=np.median(yy[:,:7]),np.median(yy[:,-7:])
    q1,q2,q3=np.nanpercentile(width,[25,50,75])
    # Pre-smoothing code-value slope measures the tight centre of a transition.
    # The shoulders can have the same 20-80 width while its centre is steeper.
    peak=np.median(np.max(np.diff(yy[:,12:29],axis=1),axis=1))
    inner=np.nanmedian([transition(p,.3,.7) for p in yy])/np.hypot(1,slope)
    return dict(dark_y=low,sun_y=high,difference=high-low,
                edge20_80_px=q2,edge25=q1,edge75=q3,n=valid.sum(),
                peak_vertical_slope=peak,inner30_70_px=inner)


def stats(img,source=False):
    lab = cv.cvtColor(img.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    regions={}
    for name,(x,y,hw,hh) in REGIONS[int(not source)].items():
        patch=lab[y-hh:y+hh,x-hw:x+hw]
        L,a,b=np.median(patch,axis=(0,1))
        regions[name]=dict(L=L,a=a,b=b,contrast_L=np.ptp(np.percentile(patch[...,0],[5,95])))
    return regions


def load(lab,checks=CHECKS):
    paths={}
    for batch in sorted({k[0] for k in checks}):
        for file,row in stages(lab,batch):
            if row["scene"]=="plaza" and row["seed"]==FIXED:
                paths[batch,row["variant"],row["stage"]]=file
    if sha(paths["A","control","source"])!=SOURCE or sha(paths["A","control","scene"])!=SCENE_INPUT["plaza"]:
        raise ValueError("Different source. Patch positions are invalid.")
    for key in checks:
        yield "/".join(key),standard(read(paths[key])),key==("A","control","source")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    rows=[]
    for label,img,source in load(args.lab):
        sample=stats(img,source)
        summary=shadow(img,source)
        print(label,"  ".join(f"{r} {x['b']:+.1f}" for r,x in sample.items()),
              " | "," ".join(f"{k} {v:.1f}" for k,v in summary.items()))
        for region,info in sample.items():
            rows.append(dict(frame=label,region=region,
                             **{k:round(float(v),3) for k,v in info.items()}))
        rows.append(dict(frame=label,region="shoe_shadow",
                         **{k:round(float(v),3) for k,v in summary.items()}))
    with args.out.open("w",newline="") as out:
        wr=csv.DictWriter(out,fieldnames=list(rows[0])+list(summary))
        wr.writeheader()
        wr.writerows(rows)


if __name__=="__main__":
    main()
