"""Verify the room trial and compare detail inside the same two image boxes.

Residual strength covers both texture and noise. The first render trials can
change the content of each area. The cream blanket must never count as a
successful dog. Pixel isolation is checked on the actual native RGB outputs.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from edge_width import sample
from measure import read, stages
from room_detail import BORDER, END, HEIGHT, INPUTS, PLAN, SEED, VERSIONS, WIDTH, X, Y
from solo_trial import FOCUS, ROOM, SEEDS

WINDOWS={"right":(390,315,470,457),"cushion":(350,348,390,452),
         "far":(319,51,463,256),"face":(145,68,228,175)}


def measures(image,width):
    """Match the 676-pixel crop or evaluate the delivered size at 1080."""
    h,w=image.shape[:2]
    if w*5!=4*h:
        raise ValueError("Check aspect ratio")
    if w!=width:
        image=cv.resize(image,(width,width*5//4),
                        interpolation=cv.INTER_AREA if w>width else cv.INTER_LANCZOS4)
    grey=cv.cvtColor(image,cv.COLOR_BGR2GRAY).astype(np.float32)
    for name,box in WINDOWS.items():
        x,y,u,v=(round(i*width/471) for i in box)
        crop=grey[y:v,x:u]
        edges=sample(crop)
        e=edges[edges[:,5]>32,4]
        r=crop-cv.GaussianBlur(crop,(5,5),.85)
        yield dict(width=width,area=name,edges=len(e),
                   transition_px=round(float(np.median(e)),3) if len(e) else "",
                   residual=round(float(np.abs(r).mean()),3),
                   p05=round(float(np.quantile(crop,.05)),2),
                   p95=round(float(np.quantile(crop,.95)),2),
                   high_clip=round(float((crop>=254).mean()),6))


def verify(before,proposal,mask,after):
    if any(im.shape!=(HEIGHT,WIDTH,3) or im.dtype!=np.uint8
           for im in (before,proposal,mask,after)):
        raise ValueError("Wrong size or precision")
    area=np.zeros((HEIGHT,WIDTH),bool)
    area[Y-BORDER:END+BORDER,X-BORDER:]=True
    if mask[~area].any() or not np.array_equal(before[~area],after[~area]):
        raise ValueError("Change outside the prescribed area")
    # MaskToImage saves the filtered float mask as an 8-bit PNG. The core
    # can land a fraction below one and SaveImage truncates that to 254.
    # Accept at most that single level here. The exterior must remain exact.
    if not np.all(mask[Y+BORDER:END-BORDER,X+BORDER:]>=254):
        raise ValueError("Incomplete interior")
    if not np.all(mask==mask[:,:,0,None]):
        raise ValueError("Mask is not neutral")
    weight=mask.astype(np.float32)/255
    pred=proposal*weight+before*(1-weight)
    error=float(np.abs(pred-after).max())
    if error>2.01:
        raise ValueError("Check the masked composite")
    delta=cv.absdiff(before,after)
    if not delta.any():
        raise ValueError("Empty edit")
    return dict(max_exterior=int(delta[~area].max()),interior_mae=round(float(delta[area].mean()),3),
                max_rounding=round(error,3))


def cases(lab,batch):
    data={}
    for path,m in stages(lab,batch):
        key=(m["scene"],m["seed"],m["variant"])
        data.setdefault(key,{})[m["stage"]]=path
    return data


def audit(lab,batch):
    data=cases(lab,batch)
    if batch=="WD":
        order=[("sofa",s,k+"_"+v) for s in SEEDS for v in FOCUS for k in ROOM]
    else:
        order=[(k,SEED,v) for k in INPUTS for v in PLAN]
    if set(order)!=set(data):
        raise ValueError("Incomplete or unexpected case list")
    prior=cases(lab,"WJ")
    source=read(prior["sofa",SEED,"written4"]["source"])
    yield from summarize("WJ","sofa",SEED,"written4","source",source,{})
    saved={"WJ":prior}
    for scene,seed,v in order:
        row=data[scene,seed,v]
        first=read(row["scene"])
        if batch=="WD":
            if not np.array_equal(source,read(row["source"])):
                raise ValueError("The inspiration changed")
            yield from summarize(batch,scene,seed,v,"scene",first,{})
            continue
        b,label=INPUTS[scene]
        if b not in saved:
            saved[b]=cases(lab,b)
        if not np.array_equal(first,read(saved[b]["sofa",SEED,label]["final"])):
            raise ValueError("The background edit used a different source")
        if v==PLAN[0]:
            yield from summarize(batch,scene,seed,"original","scene",first,{})
        final=read(row["final"])
        check=verify(first,read(row["texture"]),read(row["mask"]),final)
        post=read(row["post"])
        if post.shape!=(1350,1080,3):
            raise ValueError("Wrong posting size")
        yield from summarize(batch,scene,seed,v,"final",final,check,post)


def summarize(batch,scene,seed,variant,stage,image,check,post=None):
    info=dict(batch=batch,scene=scene,seed=seed,variant=variant,stage=stage,
              max_exterior="",interior_mae="",max_rounding="")
    info.update(check)
    for size in (676,1080):
        use_post=post is not None and size==1080
        for row in measures(post if use_post else image,size):
            yield {**info,**row,"stage":"post" if use_post else stage}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batch",choices=("WD",*VERSIONS))
    p.add_argument("--out",type=Path,required=True)
    opt=p.parse_args()
    cv.setNumThreads(2)
    rows=list(audit(opt.lab,opt.batch))
    with opt.out.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(opt.batch,len(rows),"rows")
