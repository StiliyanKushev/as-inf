"""Audit selected 4:5 colour-control frames at the common review size.

Compare the same places on this single seed only. Measurements in skin regions
describe the shift in the generated image, not a goal of matching a different
person's complexion. The head crops, clothing and light can differ in the source.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import read, stages
from grades import TREATMENTS
from experiment import SEEDS

# x,y,w,h on a 422 by 528 review. Do not silently use on another pose or seed.
PATCHES = {
    "plaza": dict(top=(122,175,38,23), trousers=(111,310,25,28), sky=(49,12,39,26),
                  shoulder=(186,142,18,8), skin=(121,66,8,7)),
    "beach": dict(shoulder=(280,244,20,13), fabric=(200,316,37,32),
                  sand=(304,379,37,22), skin=(227,144,14,9), shaded=(41,425,57,38)),
    "stairs": dict(wall=(310,90,90,119), fabric=(186,314,35,35), shoulder=(224,215,8,7),
                   skin=(215,179,6,6), steps=(284,379,116,7)),
}


def colour(frame):
    h,w = frame.shape[:2]
    if h*4!=w*5:
        raise ValueError("Check pose and aspect ratio")
    lab = cv.cvtColor(cv.resize(frame,(422,528),interpolation=cv.INTER_AREA).astype(
        np.float32)/255,cv.COLOR_BGR2LAB)
    return lab


def verify(root):
    base = {r["scene"]:read(f) for batch in ("JA","J5") for f,r in stages(root,batch)
            if r["stage"]=="final" and r["seed"]==SEEDS[0] and
            ((batch=="JA" and r["scene"]=="stairs" and r["variant"]=="step4_short_z33")
             or (batch=="J5" and r["scene"]!="stairs" and r["variant"]=="step5_short_z33"))}
    inputs = {(r["scene"],"reference"):read(f) for f,r in stages(root,"A")
              if r["stage"]=="source" and r["seed"]==SEEDS[0] and r["variant"]=="control"}
    for f,r in stages(root,"CG"):
        if r["seed"]!=SEEDS[0] or r["stage"]!="final" or r["variant"] not in TREATMENTS:
            raise ValueError("The fixed patches require the original CG batch")
        inputs[r["scene"],r["variant"]]=read(f)
    for scene,boxes in PATCHES.items():
        neutral=base[scene]
        if not np.array_equal(inputs[scene,"neutral"],neutral):
            raise ValueError(f"{scene} control differs from the original output")
        for key in ("reference",*TREATMENTS):
            frame=inputs[scene,key]
            if key!="reference" and frame.shape!=neutral.shape:
                raise ValueError(f"Unexpected size in {scene}/{key}")
            lab=colour(frame)
            low=round(100*(frame<=1).any(axis=2).mean(),3)
            high=round(100*(frame>=254).any(axis=2).mean(),3)
            for name,(x,y,w,h) in boxes.items():
                if key=="reference" and name=="skin":
                    continue
                L,a,b=np.median(lab[y:y+h,x:x+w],axis=(0,1))
                yield dict(scene=scene, treatment=key, region=name, L=round(float(L),2),
                           a=round(float(a),2), b=round(float(b),2),
                           chroma=round(float(np.hypot(a,b)),2),
                           frame_low_channel_pct=low, frame_high_channel_pct=high)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(verify(args.lab))
    with args.out.open("w",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Three controls matched their source pixels.",len(rows),"region checks.")
