"""Fixed regions on ONE generated stairwell image. Audit patches visually before inference.

The lines in the 1088 x 1360 reference frame assume a preserved pose. A shifted face,
sleeve or hand invalidates the corresponding region. No landmarks or face matching.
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

# Centres and radii verified on A, K and Z before running the exposure trials.
# Hand is the region of the upper fingers by the rail. Wall contains no direct light.
PATCHES = {"cheek":(827,469,9,7), "forehead":(809,423,10,7),
           "shoulder":(855,580,8,7), "hand":(650,747,17,7), "wall":(936,360,10,10)}


def sample(bgr):
    h,w=bgr.shape[:2]
    if w*5!=h*4:
        raise ValueError("The fixed regions require a 4 by 5 portrait")
    result={}
    for name,(x,y,rx,ry) in PATCHES.items():
        # Use the native pixels so a resize cannot hide clipped highlights.
        xx,yy=x*w/1088,y*h/1360
        rw,rh=rx*w/1088,ry*h/1360
        a,b,c,d=int(xx-rw),int(xx+rw)+1,int(yy-rh),int(yy+rh)+1
        Y,X=np.mgrid[c:d,a:b]
        mask=((X-xx)/rw)**2+((Y-yy)/rh)**2<=1
        pixels=bgr[c:d,a:b][mask]
        if len(pixels)<20:
            raise ValueError("Image too small")
        lab=cv.cvtColor(pixels[None].astype(np.float32)/255,cv.COLOR_BGR2LAB)[0]
        result[name]=np.array([*np.median(lab,axis=0), np.percentile(lab[:,0],95),
                               (pixels.max(axis=1)>=254).mean()*100,
                               (pixels.min(axis=1)>=250).mean()*100])
    return result


def compare(row, ref):
    for name,stats in row.items():
        dL,da,db=(stats-ref[name])[:3]
        yield dict(region=name,median_L=stats[0],median_a=stats[1],median_b=stats[2],
                   L95=stats[3],one_channel_near_clip_pct=stats[4],white_pct=stats[5],
                   delta_L=dL,delta_a=da,delta_b=db,
                   change_vs_shoulder=dL-(row["shoulder"][0]-ref["shoulder"][0]))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--reference",type=Path)
    args=parser.parse_args()
    base=args.reference or args.lab / "A" / f"stairs-{FIXED}-control" / "scene_00001_.png"
    if sha(base)!=SCENE_INPUT["stairs"]:
        raise ValueError("This diagnostic is specific to one archived stair scene")
    ref=sample(read(base))
    result=[]
    def add(data, info):
        for numbers in compare(data,ref):
            result.append({**info,**{k:round(float(v),3) if k!="region" else v for k,v in numbers.items()}})
    add(ref,dict(batch="A",seed=FIXED,variant="control",stage="scene"))
    for batch in args.batches:
        for path,case in stages(args.lab,batch):
            if case["scene"]!="stairs" or case["stage"] not in ("identity","final"):
                continue
            if (batch=="K" and not case["variant"].startswith("second_")) or (
                    batch=="M" and case["variant"] not in ("finish","blank_negative","community","reversed")):
                continue
            add(sample(read(path)),{k:case[k] for k in ("batch","seed","variant","stage")})
    out=args.lab / args.out
    with out.open("w",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)
    print("Fixed regions",len(PATCHES),"Frames",len(result)//len(PATCHES),out)


if __name__=="__main__":
    main()
