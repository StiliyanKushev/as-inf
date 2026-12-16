"""Audit manually selected stretches of a cast shadow on one surface.

No automatic shadow inference. Walk the estimated line, crossing it on
actual rows or columns, rescale distances by the cosine of the local
slope, and retain the distribution of crossings. Per-row results along a
single boundary are correlated. Never pool them as separate photographs.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from phone_check import read_phone
from phone_files import records, target, verified
from runner import sha


def resize(bgr,long_side=1350):
    """Match the long side of the submitted image. Avoid a crop and a second resize."""
    h,w=bgr.shape[:2]
    if max(h,w)==long_side:
        return bgr
    size=tuple(round(n*long_side/max(h,w)) for n in (w,h))
    return np.asarray(Image.fromarray(bgr).resize(size,Image.Resampling.LANCZOS))


def read(lab,source):
    if "phone" in source:
        rec,=[e for e in records(shadows=True) if e["id"]==source["phone"]]
        path=verified(target(lab/"library/comparisons",rec),rec)
        pixels=read_phone(path)[0]
    else:
        path=lab/source["file"]
        if path.is_symlink() or not path.resolve().is_relative_to(lab.resolve()):
            raise ValueError("Check file path")
        if sha(path)!=source["sha256"]:
            raise ValueError(f"Different shot in {source['file']}")
        with Image.open(path) as im:
            if im.mode!="RGB" or im.format!="PNG":
                raise ValueError("Check SDR input")
            pixels=np.asarray(im)[:,:,::-1].copy()
    img=resize(pixels)
    if list(img.shape[1::-1])!=source["size"]:
        raise ValueError("Image dimensions or orientation changed")
    return img,sha(path)


def section(strip,slant):
    """One dark-to-bright line. Subpixel crossing nearest the central rise."""
    if strip.ndim!=2 or strip.shape[1]!=3 or len(strip)%2!=1 or len(strip)<25:
        raise ValueError("Use odd-length BGR samples")
    gray=strip @ np.array([.114,.587,.299])
    mid=len(strip)//2
    n=max(5,int(mid*.35))
    lo,hi=np.median(gray[:n]),np.median(gray[-n:])
    gap=hi-lo
    if gap<25:
        return "weak",None
    # Pixel activity across the two plateaus can mimic multiple light transitions.
    mad=max(np.median(np.abs(gray[:n]-lo)),np.median(np.abs(gray[-n:]-hi)))
    if mad>gap*.10:
        return "texture",None
    y=(gray-lo)/gap
    if np.min(np.diff(y))<-.24:
        return "reversal",None
    def crosses(t):
        jj=np.flatnonzero((y[:-1]<t)&(y[1:]>=t))
        return jj+(t-y[jj])/(y[jj+1]-y[jj])
    half=crosses(.5)
    if len(half)!=1 or abs(half[0]-mid)>mid*.52:
        return "centre",None
    marks=[]
    for level in (.2,.3,.7,.8):
        pts=crosses(level)
        pts=pts[pts<half[0]] if level<.5 else pts[pts>half[0]]
        if not len(pts):
            return "shoulders",None
        marks.append(pts.max() if level<.5 else pts.min())
    a,b,c,d=marks
    if a<n-1 or d>len(gray)-n:
        return "spill",None
    # A perspective crop cannot recover the physical width of the penumbra.
    # Work in display code values and pixels normal to the annotated edge.
    slope=np.max(np.diff(gray)[n-1:-n+1])*slant
    dark,lit=np.median(strip[:n],axis=0),np.median(strip[-n:],axis=0)
    # Omit colour ratios for very dim or clipped red/blue. Positive values mean
    # relatively more blue in shade. This is post-ISP, not spectral irradiance.
    br=None
    if min(*dark[::2],*lit[::2])>=12 and max(*dark[::2],*lit[::2])<=245:
        br=np.log2((dark[0]/dark[2])/(lit[0]/lit[2]))
    return "",dict(dark=lo,sun=hi,gap=gap,peak=slope,relative_peak=slope/gap,
                   inner=(c-b)/slant,outer=(d-a)/slant,shade_blue=br,
                   shoulder_mad=mad,offset=float(half[0]-mid)/slant)


def along(bgr,xy,brighter,radius=18):
    """The brighter direction is one of left, right, up or down."""
    if brighter not in ("left","right","up","down") or radius<12 or len(xy)!=4:
        raise ValueError("Check orientation and extent")
    x,y,a,b=xy
    if brighter in ("left","right"):
        x,y,a,b=y,x,b,a
    else:
        bgr=bgr.transpose((1,0,2))
    if x>a:
        x,y,a,b=a,b,x,y
    if a-x<14 or abs(b-y)>a-x:
        raise ValueError("Use the longer axis to specify the trace")
    width,height=bgr.shape[:2]
    if x<0 or a>=width or min(y,b)<radius or max(y,b)+radius>=height:
        raise ValueError("Out-of-bounds scan")
    tangent=(b-y)/(a-x)
    slant=np.hypot(1.,tangent)
    sign=1 if brighter in ("right","down") else -1
    offsets=sign*np.arange(-radius,radius+1)
    for u in range(x,a+1):
        centre=round(y+tangent*(u-x))
        yield section(bgr[u,centre+offsets],slant)


def summarise(bgr,trace):
    label,xy,light,*extra=trace
    observations=list(along(bgr,xy,light,*extra))
    n=len(observations)
    kept=[d for reason,d in observations if not reason]
    state="ok" if len(kept)>=max(12,.6*n) else "skip"
    out=dict(part=label,status=state,n=n,usable=len(kept))
    for k in ("weak","texture","reversal","centre","shoulders","spill"):
        out[k]=sum(reason==k for reason,_ in observations)
    for k in ("dark","sun","gap","peak","relative_peak","inner","outer","shade_blue",
              "shoulder_mad","offset"):
        v=[p[k] for p in kept if p[k] is not None]
        if k=="shade_blue":
            out["colour_n"]=len(v)
        if state=="skip" or len(v)<max(10,.5*len(kept)):
            continue
        out[k]=round(float(np.median(v)),4)
        if k in ("inner","outer","relative_peak"):
            out[k+"_25"],out[k+"_75"]=np.round(np.percentile(v,[25,75]),4)
    return out


def evaluate(lab,source):
    for case in source:
        img,digest=read(lab,case)
        for t in case["traces"]:
            yield dict(source=case["label"],sha256=digest,**summarise(img,t))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--traces",type=Path,default=Path(__file__).with_name("shade_lines.json"))
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(evaluate(args.lab,json.loads(args.traces.read_text())))
    if not rows or len(set((x["source"],x["part"]) for x in rows))!=len(rows):
        raise ValueError("Missing or repeated traces")
    with args.out.open("x",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    print(len(rows),"traces,",sum(r["status"]!="ok" for r in rows),"unscored")


if __name__=="__main__":
    main()
