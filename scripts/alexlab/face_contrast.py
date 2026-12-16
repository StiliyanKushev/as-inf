"""Light and detail on a single foreground face in local, clothed synthetic shots.

Adapted from Cho et al. https://arxiv.org/abs/2610.26517 §§5 and F.1.
This uses different detection and segmentation. Absolute values are not
comparable to their data. No matching, embeddings, grading or face edits.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from eyewear import WEIGHTS, crop, fraction, parser, segments
from measure import Locations, ROOT, comparable_faces, read, stages
from runner import check_name, sha

STANDARD=(585,820)  # width, height
WINDOWS=(16,32,64,128,256)
STAGES={"scene","final","identity","post","texture","grade"}
SKIN=(1,10)
FACE=(1,2,3,4,5,6,10,11,12,13)
EYES=(4,5)


def square_mean(layer,n):
    return cv.boxFilter(layer,cv.CV_64F,(n,n),borderType=cv.BORDER_REFLECT_101)


def overall(light,face):
    """Mean of the five local coefficients of variation, sampled inside face."""
    if not np.any(face):
        return None
    x=np.asarray(light,np.float64)
    xx=x*x
    ratios=[]
    for n in WINDOWS:
        mu=square_mean(x,n)
        var=np.maximum(square_mean(xx,n)-mu**2,0.)
        ratios.append(np.mean((np.sqrt(var)/(mu+1e-6))[face]))
    return float(np.mean(ratios))


def eyes(light,mask):
    """Otsu dark/bright split on the combined eye area. Missing if flat."""
    values=light[mask].astype(np.float64)
    if values.size<32:
        return None
    codes=np.uint8(np.rint(values.clip(0,1)*255))
    threshold,_=cv.threshold(codes,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)
    high=codes>threshold
    if not high.any() or high.all():
        return None
    return float(values[high].mean()-values[~high].mean())


def micro(light,skin):
    """Mean of log DoG energy after compression and outer decile removal."""
    if np.count_nonzero(skin)<256:
        return None
    value=np.log(np.asarray(light,np.float64)+1e-6)
    def smooth(k):
        return cv.GaussianBlur(value,(0,0),k/np.sqrt(2.))
    diff=smooth(1)-smooth(3)
    response=np.maximum(square_mean(diff*diff,11),0.)[skin]**.3
    lo,hi=np.percentile(response,[10,90])
    return float(np.mean(response[(response>=lo)&(response<=hi)]))


def semantic(patch,origin,box,labels):
    """Bring the parsed square back to the tight detected box before scoring."""
    left,top,size=origin
    x,y,w,h=[int(np.rint(v)) for v in box[:4]]
    if min(w,h)<1 or patch.shape[:2]!=(size,size):
        raise ValueError("Invalid frame")
    x-=left
    y-=top
    if x<0 or y<0 or x+w>size or y+h>size:
        raise ValueError("Detector box outside parser crop")
    full=cv.resize(labels,(size,size),interpolation=cv.INTER_NEAREST)
    return patch[y:y+h,x:x+w],full[y:y+h,x:x+w]


def extract(bgr,labels):
    """Two scales reduce the risk of misreading an enlargement as fine detail."""
    if labels.shape!=bgr.shape[:2] or min(labels.shape)<32:
        raise ValueError("Expected registered face masks and sufficient resolution")
    lab=cv.cvtColor(bgr.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    native_light=lab[:,:,0]/100.
    # A conservative inner mask keeps the native reading away from hair
    # and high-contrast eye and lip edges. Do not mix it with the fixed grid.
    safe=cv.erode(np.uint8(np.isin(labels,SKIN)),np.ones((13,13),np.uint8),iterations=1,
                  borderType=cv.BORDER_CONSTANT,borderValue=0).astype(bool)
    natural=micro(native_light,safe)
    photo=cv.resize(bgr,STANDARD,interpolation=cv.INTER_LINEAR)
    parsed=cv.resize(labels,STANDARD,interpolation=cv.INTER_NEAREST)
    face=np.isin(parsed,FACE)
    skin=np.isin(parsed,SKIN)
    area=np.isin(parsed,EYES)
    light=cv.cvtColor(photo.astype(np.float32)/255,cv.COLOR_BGR2LAB)[:,:,0]/100.
    # Small slivers of frames and occluded eyes should never be treated as iris contrast.
    cover=np.mean(labels==6)
    left,right=[int(np.sum(labels==i)) for i in EYES]
    ok=cover<.01 and min(left,right)>=12 and min(labels.shape)>=90
    region=lab[safe]
    return {"skin_cover":float(skin.mean()),"inner_pixels":int(safe.sum()),
            "glasses_box":float(cover),"eye_pixels":left+right,
            "overall":overall(light,face),"eyes":eyes(light,area) if ok else None,
            "micro":micro(light,skin),"micro_native":natural,
            **{"skin_"+k:float(np.median(region[:,i])) if len(region)>=256 else None
               for i,k in enumerate(("L","a","b"))}}


def inspect(bgr,locator,nets):
    boxes=locator.prominent(bgr)
    n=comparable_faces(boxes)
    if n!=1:
        return {"status":"multiple" if n>1 else "none"}
    box=boxes[0]
    x,y,w,h=[int(np.rint(v)) for v in box[:4]]
    size=dict(w=w,h=h,w_ratio=round(w/bgr.shape[1],5),box=f"{x},{y},{w},{h}")
    if x<0 or y<0 or x+w>bgr.shape[1] or y+h>bgr.shape[0] or min(w,h)<48:
        return dict(status="clipped_or_small",**size)
    patch,origin=crop(bgr,box)
    masks={k:segments(net,patch) for k,net in nets.items()}
    desc={}
    frames=[]
    for key,mask in masks.items():
        area=fraction(mask,origin,box)
        frames.append(area)
        desc[key+"_frame"]=round(area,6)
    for key,mask in masks.items():
        photo,parsed=semantic(patch,origin,box,mask)
        scores=extract(photo,parsed)
        if max(frames)>.01:
            scores["eyes"]=None
        if scores["skin_cover"]<.20:
            return dict(status="mask",**size)
        for k,r in scores.items():
            desc[key+"_"+k]=round(float(r),6) if r is not None else None
    return dict(status="small" if min(w,h)<100 else "ok",**size,**desc)


def training():
    base=ROOT/"training/datasets/vexa_person"
    table={}
    for line in (ROOT/"training/dataset-manifest.sha256").read_text().splitlines():
        digest,name=line.split(None,1)
        table[name]=digest
    files=sorted(base.glob("*.png"))
    if len(files)!=30:
        raise ValueError("Check original 30 training samples")
    for p in files:
        desc=p.with_suffix(".txt")
        for path in (p,desc):
            if path.is_symlink() or sha(path)!=table[str(path.relative_to(ROOT))]:
                raise ValueError("Training file mismatch")
        frame=desc.read_text().split(",")[1].strip()
        yield p,dict(batch="training",case=p.stem,variant=frame,scene="dataset",stage="training")


def inventory(lab,batch,want):
    if batch=="training":
        yield from training()
        return
    for p,r in stages(lab,check_name(batch)):
        if r["stage"] in want:
            yield p,r


def main():
    parser_=argparse.ArgumentParser(description=__doc__)
    parser_.add_argument("lab",type=Path)
    parser_.add_argument("batches",nargs="+")
    parser_.add_argument("--stages",nargs="+",choices=sorted(STAGES),default=["scene"])
    parser_.add_argument("--out",type=Path,required=True)
    opt=parser_.parse_args()
    cv.setNumThreads(2)
    loc=Locations(opt.lab/"tools")
    nets={k:parser(opt.lab/"scratch/masks",k) for k in WEIGHTS}
    rows=[]
    for batch in opt.batches:
        for path,meta in inventory(opt.lab,batch,set(opt.stages)):
            rows.append({**meta,**inspect(read(path),loc,nets)})
    if not rows:
        raise ValueError("No matching outputs")
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"files",sum(r["status"]=="ok" for r in rows),"at least 100 px")


if __name__=="__main__":
    main()
