"""Inspect five decoders on each fixed Krea sample.

One exact period-two check for flat regions. Report the same quantities on
native pixels and an independently resized posting copy. Neither the presence
nor the absence of a two-pixel pattern is a realism or authenticity measure.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from measure import read, stages
from phone_check import read_phone, portrait
from phone_files import records, target, verified

BRANCHES=("scene","wan","hd","real","fix")


def parity(y,side=32):
    """Estimate a phase-locked two-pixel component, in 8-bit levels.

    Interior tiles, even origin and even pitch. Apply a symmetric second
    difference before averaging adjacent phases to suppress constant offsets
    and linear ramps. A checkerboard of mean +/- 1 gives 1 in the xy channel.
    """
    if y.ndim!=2 or min(y.shape)<2*side or side<8 or side%2:
        raise ValueError("Check tile size and input shape")
    y=y.astype(np.float32)
    h,w=y.shape
    m,n=(h-4)//side,(w-4)//side
    def tiles(a):
        return a[2:2+side*m,2:2+side*n].reshape(m,side,n,side).transpose(0,2,1,3)
    # Select low-detail patches by dispersion after suppressing pixel alternation.
    lo=np.array([.25,.5,.25],np.float32)
    hi=np.array([-.25,.5,-.25],np.float32)
    smooth=tiles(cv.sepFilter2D(y,-1,lo,lo))
    levels=smooth.mean((2,3))
    spread=smooth.std((2,3))
    flat=(levels>24)&(levels<231)&(spread<6)
    count=int(flat.sum())
    values=dict(tiles=int(m*n),flat=count)
    sign=(1-2*(np.arange(side)%2)).astype(np.float32)
    for k,hx,hy,f in (("x",hi,lo,sign[None,:]),("y",lo,hi,sign[:,None]),("xy",hi,hi,sign[:,None]*sign[None,:])):
        t=tiles(cv.sepFilter2D(y,-1,hx,hy))
        response=(t*f).mean((2,3))
        v=response[flat]
        values[k+"_signed"]=float(np.mean(v)) if count else np.nan
        values[k+"_median_abs"]=float(np.median(abs(v))) if count else np.nan
        values[k+"_p90_abs"]=float(np.percentile(abs(v),90)) if count else np.nan
    return values


def post(im):
    h,w=im.shape[:2]
    if h*4!=w*5:
        raise ValueError("Require the original 4:5 crop")
    return np.array(Image.fromarray(im[:,:,::-1]).resize((1080,1350),Image.Resampling.LANCZOS))[:,:,::-1]


def summary(im):
    y=cv.cvtColor(im.astype(np.float32),cv.COLOR_BGR2GRAY)
    row=parity(y)
    row.update(width=im.shape[1],height=im.shape[0],Y=float(y.mean()),black_pct=100*float((y<5).mean()),
               white_pct=100*float((y>250).mean()),contrast=float(np.std(y)),
               small=float(np.abs(y-cv.GaussianBlur(y,(7,7),1.)).mean()))
    for name,i in [("blue",0),("red",2)]:
        other=parity(im[:,:,i].astype(np.float32)-y+128)
        row.update({name+"_"+k:v for k,v in other.items() if k.endswith("_signed")})
    return row


def verify(lab,batch):
    cases={}
    for path,row in stages(lab,batch):
        k=(row["scene"],int(row["seed"]),row["variant"])
        cases.setdefault(k,{})[row["stage"]]=path
    baseline={}
    for old in ("J2","J3"):
        for path,row in stages(lab,old):
            if row["stage"]=="scene":
                baseline[row["scene"],int(row["seed"]),row["variant"]]=path
    for (scene,seed,var),files in cases.items():
        if set(files)!=set(BRANCHES):
            raise ValueError("Missing or unexpected output")
        base=read(files["scene"])
        if not np.array_equal(base,read(baseline[scene,seed,var])):
            raise ValueError(f"{scene} {seed} reference decoder differs from the original render")
        for stage in BRANCHES:
            img=read(files[stage])
            if img.shape!=base.shape:
                raise ValueError("Dissimilar grids")
            change=np.abs(img.astype(np.float32)-base)
            for view,frame in (("native",img),("post",post(img))):
                yield dict(scene=scene,seed=seed,variant=var,batch=batch,stage=stage,view=view,
                           mean_delta_native=float(change.mean()),**summary(frame))


def controls(directory):
    for item in records():
        path=verified(target(directory,item),item)
        frame=portrait(read_phone(path)[0])
        for view,img in (("native",frame),("post",post(frame))):
            yield dict(scene=item["scene"],seed="",variant=item["id"],batch="phone",stage="srgb",view=view,
                       mean_delta_native="",**summary(img))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--batch",default="VD")
    parser.add_argument("--phones",type=Path)
    parser.add_argument("--controls-only",action="store_true")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    if args.controls_only and not args.phones:
        parser.error("Choose the local phone directory")
    rows=[] if args.controls_only else list(verify(args.lab,args.batch))
    if args.phones:
        rows.extend(controls(args.phones))
    with args.out.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Decoder audit",len(rows),"rows")


if __name__=="__main__":
    main()
