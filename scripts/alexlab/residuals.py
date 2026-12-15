"""Small structures after posting, measured on the same smooth patches.

There is no clean exposure of any scene. The differences include real texture,
rounding, scaling, codec and model artifacts. Use them as inspection signals
only. Public photographs never enter an editor, generator or face model.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from decoder_check import post, jpeg
from measure import read, stages
from phone_check import read_phone, portrait
from phone_files import records, target, verified
from runner import check_name

SIDE=24
BANDS={"shadow":(12,84),"mid":(84,171),"high":(171,244),"all":(12,244)}
DEFAULT=("scene","final","wan","hd","real","fix")


def tiles(frame):
    h,w=frame.shape[:2]
    h-=h%SIDE
    w-=w%SIDE
    if not h or not w:
        raise ValueError(f"Image must contain at least one {SIDE} square")
    return (frame[:h,:w].reshape(h//SIDE,SIDE,w//SIDE,SIDE,*frame.shape[2:])
            .swapaxes(1,2).reshape(-1,SIDE,SIDE,*frame.shape[2:]))


def planes(frame):
    if frame.ndim!=3 or frame.shape[2]!=3 or frame.dtype!=np.uint8:
        raise ValueError("Expected 8 bit BGR")
    b,g,r=np.moveaxis(frame.astype(np.float32),2,0)
    y=.299*r+.587*g+.114*b
    return y,(b-y)*.564,(r-y)*.713


def flat(ys):
    """Fixed smoothness cut on low frequencies, completely before any treatment.

    A 6 by 6 grid of 4-pixel block averages retains gradients but suppresses
    short period differences. Remove a plane fit and check its slope too.
    """
    sub=ys.reshape(-1,6,4,6,4).mean(axis=(2,4))
    avg=sub.mean(axis=(1,2))
    t=np.arange(6,dtype=np.float32)-2.5
    scale=6*(t*t).sum()
    delta=sub-avg[:,None,None]
    bx=(delta*t[None,None,:]).sum(axis=(1,2))/scale
    by=(delta*t[None,:,None]).sum(axis=(1,2))/scale
    err=delta-bx[:,None,None]*t[None,None,:]-by[:,None,None]*t[None,:,None]
    return avg,np.sqrt((err**2).mean(axis=(1,2))),5*(abs(bx)+abs(by))


def select(frame,limit=.95):
    y,u,v=planes(frame)
    level,err,span=flat(tiles(y))
    # Reject colour boundaries with little luminance contrast too.
    mask=(err<=limit)&(span<=9)
    for plane in (u,v):
        _,err,span=flat(tiles(plane))
        mask&=(err<=limit)&(span<=9)
    return {key:np.flatnonzero(mask&(level>=lo)&(level<hi))
            for key,(lo,hi) in BANDS.items()}


def diff(y,lag):
    """First differences at two orientations, accounting for a linear ramp."""
    x=y[:,:,lag:]-y[:,:,:-lag]
    z=y[:,lag:,:]-y[:,:-lag,:]
    return np.sqrt(.25*(x.var(axis=(1,2))+z.var(axis=(1,2))))


def diagonal(y):
    # A local energy related to the HH subband. Dividing by 2 gives the
    # standard deviation of independent Gaussian noise in an ideal flat area.
    q=y[:,1:,:]-y[:,:-1,:]
    return ((q[:,:,1:]-q[:,:,:-1])*.5).std(axis=(1,2))


def measures(yt,ut,vt):
    d1=diff(yt,1)
    d2=diff(yt,2)
    d4=diff(yt,4)
    hh=diagonal(yt)
    c=np.sqrt(.5*(diff(ut,1)**2+diff(vt,1)**2))
    return dict(y1=d1,y2=d2,y4=d4,hh=hh,c1=c,
                # The medians of both components also appear individually.
                # Zero-valued patches are left out of ratios explicitly.
                ratio12=np.divide(d1,d2,out=np.full_like(d1,np.nan),where=d2>.04),
                ratio14=np.divide(d1,d4,out=np.full_like(d1,np.nan),where=d4>.04))


def summarize(frame,selection,minimum=10):
    if minimum<1:
        raise ValueError("Need at least one tile")
    y,u,v=map(tiles,planes(frame))
    use=selection["all"]
    if not len(use):
        return
    stats=measures(y[use],u[use],v[use])
    for key,ids in selection.items():
        where=np.isin(use,ids)
        if int(where.sum())!=len(ids):
            raise ValueError("Expected exposure bins to be subsets of all")
        meta=dict(band=key,tiles=len(ids),share=round(len(ids)/len(y),6))
        for k,raw in stats.items():
            selected=raw[where&np.isfinite(raw)]
            meta[k]=round(float(np.median(selected)),6) if len(selected)>=minimum else ""
        for k in ("y1","c1"):
            meta[k+"_p90"]=round(float(np.quantile(stats[k][where],.9)),6) if len(ids)>=minimum else ""
        yield meta


def compare(frame,group,limit=.95,qualities=(90,)):
    if frame.shape!=(1350,1080,3):
        raise ValueError("Use the posting dimensions for all comparisons")
    selected=select(frame,limit)
    for quality in (None,*qualities):
        after=frame if quality is None else jpeg(frame,quality)
        stats=list(summarize(after,selected))
        if not stats:
            stats=[dict(band="all",tiles=0,share=0.)]
        for row in stats:
            yield {**group,"view":"post" if quality is None else "q"+str(quality),**row}


def photos(directory,check_iso=False):
    for case in records(check_iso):
        path=verified(target(directory,case),case)
        with Image.open(path) as raw:
            data=raw.getexif().get_ifd(34665)
            iso=data.get(34855,"")
            flash=data.get(37385)
            exposure=data.get(33434)
        if check_iso and (case["iso"]!=iso or not iso or flash is None or bool(flash&1)):
            raise ValueError(f"Unexpected exposure metadata for {case['id']}")
        managed=read_phone(path)[0]
        yield dict(batch="phone",scene=case["scene"],case=case["id"],variant=case["model"],
                   seed="",stage="srgb",iso=iso,flash="" if flash is None else bool(flash&1),
                   milliseconds="" if exposure is None else round(float(exposure)*1000,3)),post(portrait(managed))


def trials(lab,batches,wanted=DEFAULT):
    for batch in batches:
        # A first take is sometimes saved again during alternative finishes.
        seen=set()
        for path,row in stages(lab,check_name(batch)):
            if row["stage"] not in wanted:
                continue
            frame=read(path)
            if frame.shape[0]*4!=frame.shape[1]*5 or frame.shape[1]<960:
                continue
            token=(row["stage"],hashlib.sha256(frame).digest())
            if token in seen:
                continue
            seen.add(token)
            yield {k:v for k,v in row.items() if k!="seconds"},post(frame)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="*")
    parser.add_argument("--phones",type=Path)
    parser.add_argument("--check-iso",action="store_true")
    parser.add_argument("--stages",nargs="+",default=DEFAULT)
    parser.add_argument("--flat",type=float,default=.95)
    parser.add_argument("--quality",nargs="+",type=int,default=[90])
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if not .25<=args.flat<=4 or any(not 60<=q<=100 for q in args.quality):
        parser.error("Flat limit must be .25 to 4, quality must be 60 to 100")
    cv.setNumThreads(2)
    rows=[]
    if args.check_iso and not args.phones:
        parser.error("--check-iso requires --phones")
    for group in (photos(args.phones,args.check_iso) if args.phones else (),trials(args.lab,args.batches,args.stages)):
        for fields,im in group:
            rows.extend(compare(im,fields,args.flat,args.quality))
    if not rows:
        parser.error("Supply phone directory or completed batches")
    with args.out.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(sum(r['band']=="all" and r["view"]=="post" for r in rows),"images",len(rows),"rows",
          sum(r["tiles"]<10 and r["band"]=="all" and r["view"]=="post" for r in rows),
          "with fewer than ten suitable tiles")


if __name__=="__main__":
    main()
