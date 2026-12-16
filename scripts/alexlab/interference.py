"""Compare renders of each request against unchanged renders of the same scene.

The small region is the intended target. A wider region creates a guard band.
Pixels outside that band can still include the woman, a different pose, a shadow
or someone else's clothing. They are an inspection aid, not a person count.
Never aggregate over seeds or assign a realism score.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import cv2 as cv
import numpy as np

from measure import read,stages
from region_trial import DIMS,rects
from runner import check_name

# Every test can be compared to the unedited One Take baseline. The first
# two rows of each comparison are identical when the lab paths reproduce.
MATCH={"OE":{"full":"full","early":"early","small":"small","late":"late"},
       "OW":{"full":"full","target":"full","alone":"full","subject":"full",
             "target_small":"small","subject_small":"small"},
       "OF":{"early":"early"}}


def region(scene,margin):
    mask=np.zeros(DIMS[::-1],np.uint8)
    for x,y,w,h in rects(scene,False,margin):
        mask[y:y+h,x:x+w]=1
    return mask.astype(bool).repeat(8,axis=0).repeat(8,axis=1)


def colour(frame,scene):
    # A narrow, saturated hue interval. These are colour screens, not masks
    # for real clothing. The restriction reduces skin and warm wood responses.
    if scene not in ("beach","stairs"):
        raise ValueError("Check colour target")
    h,s,v=cv.split(cv.cvtColor(frame,cv.COLOR_BGR2HSV))
    hue=(h<8)|(h>=171) if scene=="beach" else (h>=102)&(h<128)
    return hue&(s>=130)&(v>=55)


def summary(scene,a,b):
    if (a.shape!=(1360,1088,3) or b.shape!=a.shape or
            a.dtype!=np.uint8 or b.dtype!=np.uint8):
        raise ValueError("Use full-size 1088 × 1360 native RGB outputs")
    target=region(scene,0)
    outer=~region(scene,5)
    delta=cv.absdiff(a,b).astype(np.float32).mean(2)
    raw=(delta>0)
    # Downsample each complete image *before* taking the difference so
    # that high-frequency texture contributes less. Omit boundary patches.
    small=[im.reshape(34,40,34,32,3).mean(axis=(1,3)) for im in (a,b)]
    low=np.abs(small[0]-small[1]).mean(2)
    data={}
    for name,m in [("target",target),("far",outer)]:
        tile=m.reshape(34,40,34,32).all(axis=(1,3))
        if not tile.any() or not m.any():
            raise ValueError("Missing complete tiles")
        data.update({name+"_percent":round(100*float(m.mean()),2),
                     name+"_mae":round(float(delta[m].mean()),3),
                     name+"_tile_n":int(tile.sum()),
                     name+"_tile_mae":round(float(low[tile].mean()),3),
                     name+"_changed_pct":round(100*float(raw[m].mean()),3)})
    if scene!="plaza":
        for key,frame in (("blank",a),("request",b)):
            picked=colour(frame,scene)
            for name,zone in (("target",target),("far",outer)):
                data[name+"_"+key+"_hue_pct"]=round(100*float(picked[zone].mean()),3)
                # Largest connected component, as an area of the whole frame.
                n,_,stats,_=cv.connectedComponentsWithStats((zone&picked).astype(np.uint8))
                size=int(stats[1:,cv.CC_STAT_AREA].max()) if n>1 else 0
                data[name+"_"+key+"_largest_ppm"]=round(1e6*size/picked.size)
    return data


def inventory(root,batch):
    data={}
    for path,row in stages(root,check_name(batch)):
        if row["stage"]!="scene":
            continue
        key=(row["scene"],int(row["seed"]),row["variant"])
        if key in data:
            raise ValueError(f"Duplicated scene {key}")
        data[key]=path
    if not data:
        raise ValueError(f"No data in {batch}")
    return data


def report(root,batches):
    blank=inventory(root,"OH")
    for batch in batches:
        for (scene,seed,label),path in sorted(inventory(root,batch).items()):
            frame=read(path)
            base=MATCH.get(batch,{}).get(label)
            for comp in dict.fromkeys(["full",base]):
                if not comp:
                    continue
                truth=blank[scene,seed,comp]
                common=dict(batch=batch,scene=scene,seed=seed,variant=label,blank=comp,
                            matched=int(comp==base))
                yield dict(common,**summary(scene,read(truth),frame))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+",choices=["OE","OW","OF","LM","LPK"])
    parser.add_argument("--out",type=Path,required=True)
    opt=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(report(opt.lab,opt.batches))
    names=list(dict.fromkeys(k for row in rows for k in row))
    with opt.out.open("w",newline="") as file:
        w=csv.DictWriter(file,fieldnames=names)
        w.writeheader()
        w.writerows(rows)
    print(len(rows),"pairs,",sum(r["matched"] for r in rows),"with matched resolution in both phases")


if __name__=="__main__":
    main()
