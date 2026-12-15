"""Measure how much geometry alone can tell us about the direction of a generated head.

Only synthetic first takes enter this test. Never apply this to bystanders or
try to read gaze through sunglasses. Horizontal offset is a unitless cue.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

from measure import stages,read


def direction(record):
    """Conservative coarse cue. The cutoffs were explored on the first offline set."""
    dx=record["dx"]
    if (record["n"]<4 or record["pixels"]<54 or not .17<=abs(dx)<=.8
            or record["mirror_gap"]>.10 or not .35<=record["fraction"]<=.78):
        return ""
    if record["dxmax"]<-.1:
        return "left"
    if record["dxmin"]>.1:
        return "right"
    return ""


def offset(points):
    """X displacement from the eye-to-mouth midline in units of eye separation.

    The y fraction locates the nose between eyes and mouth. It is not a tilt
    angle. An eye on the left side in the photograph comes first in YuNet.
    """
    left,right,nose,m0,m1=np.asarray(points,dtype=np.float64).reshape(5,2)
    if not np.isfinite(points).all():
        raise ValueError("Invalid landmarks")
    width=np.linalg.norm(right-left)
    if width<5.0 or left[0]>=right[0]:
        raise ValueError("Eye separation too small or inverted")
    center=(left+right)*.5
    x_axis=(right-left)/width
    y_axis=np.array([-x_axis[1],x_axis[0]])
    mouth=(m0+m1)*.5
    rise=(mouth-center)@y_axis
    if rise<.4*width:
        raise ValueError("Mouth and eyes too close")
    frac=(nose-center)@y_axis/rise
    return (nose-center-frac*(mouth-center))@x_axis/width, frac


def inspect(bgr,locator):
    # Reuse the same prominent-face and ambiguity rules as composition.
    x,y,bw,bh=locator.locate(bgr)
    h,w=bgr.shape[:2]
    records=[]
    for width in (544,704,896):
        size=width,round(h*width/w)
        locator.det.setInputSize(size)
        small=cv.resize(bgr,size,interpolation=cv.INTER_AREA if width<w else cv.INTER_LINEAR)
        for flipped in (False,True):
            _,faces=locator.det.detect(cv.flip(small,1) if flipped else small)
            if faces is None:
                continue
            hits=[]
            for face in faces:
                xx,yy,fw,fh=face[:4]*(w/width)
                xc=xx+fw/2
                if flipped:
                    xc=w-xc
                error=np.hypot((xc-x)/bw,(yy+fh/2-y)/bh)
                if error<.32 and .62<=fh/bh<=1.60:
                    hits.append(face)
            if len(hits)!=1:
                continue
            try:
                dx,ratio=offset(hits[0][4:14].reshape(5,2))
            except ValueError:
                continue
            records.append(((-dx if flipped else dx),ratio,flipped))
    if not records:
        raise ValueError("No matching landmarks")
    a=np.asarray(records,dtype=float)
    dx=a[:,0]
    flipped=a[:,2]>0
    gap=abs(np.median(dx[flipped])-np.median(dx[~flipped])) if flipped.any() and (~flipped).any() else 1.
    return {"n":len(dx),"pixels":round(bh),"dx":round(float(np.median(dx)),4),
            "dxmin":round(float(dx.min()),4),"dxmax":round(float(dx.max()),4),
            "fraction":round(float(np.median(a[:,1])),4),"mirror_gap":round(float(gap),4)}


def run(lab,motion,models):
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    locator=Foreground(models)
    with motion.open() as stream:
        observations={(r["batch"],r["case"]):r for r in csv.DictReader(stream)
                      if r["stage"]=="scene"}
    seen=set()
    for b in dict.fromkeys(k[0] for k in observations):
        from runner import check_name
        for path,row in stages(lab,check_name(b)):
            if row["stage"]!="scene":
                continue
            label=(b,row["case"])
            im=read(path)
            key=hashlib.sha256(im.tobytes()).hexdigest()
            if key in seen:
                continue
            seen.add(key)
            rec=observations[label]
            out={k:rec[k] for k in ("batch","case","scene","turn","tilt","roll","angle_span","status")}
            out["sha"]=key
            try:
                out.update(inspect(im,locator))
                out["direction"]=direction(out)
            except ValueError as exc:
                out["skip"]=str(exc)
            yield out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("motion",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--models",type=Path)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=list(run(args.lab,args.motion,args.models or args.lab/"scratch/models/alexlab"))
    if not rows:
        raise ValueError("Missing scene data")
    with args.out.open("w",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    print(len(rows),"unique scenes,",sum("dx" in r and r["status"]=="ok" for r in rows),"measured")

if __name__=="__main__":
    main()
