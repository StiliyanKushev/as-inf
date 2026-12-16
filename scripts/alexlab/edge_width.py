"""Measure isolated edges at a fixed viewing size.

A broad transition need not be out of focus. It may be a shadow, a soft
material, motion, compression, or a distant object seen through haze.
Selection favours isolated steps and misses very broad ones. Always inspect
the counts, the viewing crops and the primary subject's size alongside widths.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import read,stages
from phone_check import portrait,read_phone
from phone_files import records,target,verified

POSITIONS=np.arange(-6.,6.01,.25,dtype=np.float32)


def span(values,level):
    """Location of a fractional contrast crossing in a monotone row."""
    i=np.clip((values<level).sum(axis=1),1,len(POSITIONS)-1)
    r=np.arange(len(i))
    f=np.clip((level-values[r,i-1])/np.maximum(values[r,i]-values[r,i-1],1e-6),0,1)
    return POSITIONS[i-1]+f*.25


def inspect_profiles(profiles):
    """Get contrast and 15-85% width. Require a centred rise with two flat ends."""
    if profiles.ndim!=2 or profiles.shape[1]!=len(POSITIONS):
        raise ValueError("Check number of sample positions")
    left=profiles[:,:6]
    right=profiles[:,-6:]
    low=np.median(left,axis=1)
    jump=np.median(right,axis=1)-low
    # Ignore the very weakest transitions. Flat walls are not measurable.
    good=(jump>=32)&(jump<=210)
    good&=np.maximum(np.ptp(left,axis=1),np.ptp(right,axis=1))<.10*jump+3
    normal=(profiles-low[:,None])/np.maximum(jump,1)[:,None]
    mono=np.maximum.accumulate(normal,axis=1)
    good&=(mono-normal).max(axis=1)<.12
    good&=np.abs(span(mono,.5))<=1.35
    width=span(mono,.85)-span(mono,.15)
    return good,width,jump


def positions(y):
    """Sample candidate gradient peaks in the direction of their local normals."""
    if y.ndim!=2 or min(y.shape)<32:
        raise ValueError("Expected a grayscale frame")
    y=y.astype(np.float32)
    a=cv.GaussianBlur(y,(7,7),1.)
    dx=cv.Sobel(a,cv.CV_32F,1,0,scale=.125)
    dy=cv.Sobel(a,cv.CV_32F,0,1,scale=.125)
    mag=cv.magnitude(dx,dy)
    yy,xx=np.nonzero(mag>4.)
    valid=(xx>7)&(yy>7)&(xx<y.shape[1]-8)&(yy<y.shape[0]-8)
    yy,xx=yy[valid],xx[valid]
    for i in range(0,len(xx),16000):
        x,z=xx[i:i+16000],yy[i:i+16000]
        m=mag[z,x]
        nx=dx[z,x]/m
        nz=dy[z,x]/m
        x,z=x.astype(np.float32),z.astype(np.float32)
        # One sample across the edge. Repeated samples along it are dependent.
        peak=(m>cv.remap(mag,x-nx,z-nz,cv.INTER_LINEAR).ravel())
        peak&=(m>=cv.remap(mag,x+nx,z+nz,cv.INTER_LINEAR).ravel())
        if not peak.any():
            continue
        x,z,nx,nz=(v[peak] for v in (x,z,nx,nz))
        curves=cv.remap(y,x[:,None]+nx[:,None]*POSITIONS,
                        z[:,None]+nz[:,None]*POSITIONS,cv.INTER_LINEAR)
        good,width,jump=inspect_profiles(curves)
        if good.any():
            yield np.column_stack((x,z,nx,nz,width,jump))[good]


def sample(y):
    return np.concatenate([np.empty((0,6),np.float32),*positions(y)],axis=0)


def summary(samples,side,band):
    if side not in ("left","right","both") or band not in ("low","medium","high","all"):
        raise ValueError("Check edge strata")
    x,y,nx,nz,w,jump=samples.T
    valid=(y>=72)&(y<816)
    left,right=x<195,x>=765
    valid&={"left":left,"right":right,"both":left|right}[side]
    valid&={"all":jump>=32,"low":jump<64,"medium":(jump>=64)&(jump<120),"high":jump>=120}[band]
    # Require at least four 32 px squares as well as a raw sample count.
    def metrics(keep):
        count=int(keep.sum())
        cells=len(set((x[keep]//32+30*(y[keep]//32)).tolist()))
        if cells<4 or count<40:
            return count,cells,"","",""
        return (count,cells,*np.round(np.percentile(w[keep],[25,50,75]),3))
    n,k,p25,p50,p75=metrics(valid)
    near_x,near_y=np.abs(nx)>=.8661,np.abs(nz)>=.8661
    return dict(side=side,contrast=band,count=n,cells=k,p25=p25,width=p50,p75=p75,
                horizontal_normal=metrics(valid&near_x)[3],vertical_normal=metrics(valid&near_y)[3])


def diagnostic(frame):
    h,w=frame.shape[:2]
    if w<960 or 4*h!=5*w:
        raise ValueError(f"Expected a 4:5 image at least 960 pixels wide. Got {w}x{h}")
    reduced=cv.resize(frame,(960,1200),interpolation=cv.INTER_AREA)
    y=cv.cvtColor(reduced,cv.COLOR_BGR2GRAY)
    return sample(y)


def cases(lab,batches,select,phones):
    if phones:
        for alt in (False,True):
            for r in records(alt):
                frame=read_phone(verified(target(phones,r),r))[0]
                yield (dict(batch="phone2" if alt else "phone",case=r["id"],variant=r["model"],
                            scene=r["scene"],seed="",stage="srgb"),portrait(frame))
    for batch in batches:
        for p,r in stages(lab,batch):
            if r["stage"] not in select or (batch=="A" and r["variant"]!="control"):
                continue
            frame=read(p)
            h,w=frame.shape[:2]
            if w>=960 and w*5==h*4:
                yield ({k:v for k,v in r.items() if k!="seconds"},frame)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batches",nargs="*")
    p.add_argument("--phones",type=Path)
    p.add_argument("--stages",nargs="+",default=["scene","source"])
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=[]
    for flags,frame in cases(args.lab,args.batches,args.stages,args.phones):
        samples=diagnostic(frame)
        for side in ("left","right","both"):
            for band in ("all","low","medium","high"):
                rows.append(dict(**flags,**summary(samples,side,band)))
        del samples,frame
    if not rows:
        raise ValueError("No matching frames")
    with args.out.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Checked {len(rows)//12} frames")


if __name__=="__main__":
    main()
