"""Keep a close scene while asking the background for a different moment.

Both predictions use an aligned reference with the same description, seed,
noise and coordinates. One keeps it for five steps. The other drops it early.
At the end of step five, combine the two *latent* states using a binary mask.
All final steps hear only the text. One VAE decode. No shifted positions,
gradients, per-pixel photo blend, geometry model or identity edit.

Study only. Regions are hand-chosen rectangles for three known source photos.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from aligned_portrait import PHOTOS, SCENES, graph
from recipes import ADJACENT, NEXT, MOMENT, node
from runner import Session, check_name, prune, sha, stage_graph

TRIALS={
    "MR":(27012026,3,NEXT), "MS":(27012026,2,NEXT),
    "MX":(13042024,3,MOMENT), "MN":(31102025,3,MOMENT),
}
W,H=128,160
LATE=5
STAGES={"scene":["100",0],"post":["229",0]}
VARIANTS=("close","free","split","subject","margin","visitors")

# Intervals in hundredths of the source frame, left/top/right/bottom.
# Deliberately coarse and declared before seeing any new images.
PERSON={
    "beach":((48,20,68,45),(35,41,71,81),(63,41,81,62),(32,76,62,100)),
    "stairs":((43,25,61,45),(39,40,61,73),(29,51,48,59),(32,67,58,100)),
    "plaza":((24,3,44,28),(22,18,53,56),(4,34,32,49),(21,46,57,99)),
}
MOVE={
    "beach":((0,24,44,46),(69,22,100,44),(85,40,100,61)),
    "stairs":((17,1,44,26),(91,42,100,59)),
    "plaza":((0,23,21,34),(55,22,100,40)),
}


def cells(scene,label):
    """Grid cells to keep on the longer branch or remove on the shorter one."""
    if scene not in SCENES or label not in ("subject","margin","visitors"):
        raise ValueError("Check region")
    bounds=(MOVE if label=="visitors" else PERSON)[scene]
    pad=5 if label=="margin" else 0
    for l,t,r,b in bounds:
        x=max(0,round(W*(l-pad)/100))
        y=max(0,round(H*(t-pad)/100))
        w=min(W,round(W*(r+pad)/100))-x
        h=min(H,round(H*(b+pad)/100))-y
        if w<=0 or h<=0:
            raise ValueError("Empty region")
        yield (x,y,w,h)


def region(g,scene,label):
    moves=label=="visitors"
    g["750"]=node("SolidMask",value=float(moves),width=W,height=H)
    last=["750",0]
    for i,(x,y,w,h) in enumerate(cells(scene,label)):
        key=str(751+2*i)
        dest=str(752+2*i)
        g[key]=node("SolidMask",value=1.,width=w,height=h)
        g[dest]=node("MaskComposite",destination=last,source=[key,0],
                     operation="subtract" if moves else "add",x=x,y=y)
        last=[dest,0]
    return last


def make(batch,scene,variant):
    if batch not in TRIALS or scene not in SCENES or variant not in VARIANTS:
        raise ValueError("Unknown combination")
    seed,early,ending=TRIALS[batch]
    g=graph(PHOTOS[scene],seed,early if variant=="free" else LATE,
            "text",words=ADJACENT[scene]+ending,width=W*8)
    if variant in ("free","close"):
        return g
    # Short branch, e.g. [0,3) photo and [3,5) text.
    g["740"]=deepcopy(g["223"])
    g["740"]["inputs"]["end_at_step"]=early
    g["741"]=deepcopy(g["224"])
    g["741"]["inputs"].update(start_at_step=early,end_at_step=LATE,latent_image=["740",0],
                              return_with_leftover_noise="enable")
    if variant=="split":
        # Identical logical time as free, with the extra sampler boundary.
        joined=["741",0]
    else:
        mask=region(g,scene,variant)
        g["742"]=node("LatentCompositeMasked",destination=["741",0],source=["223",0],
                      x=0,y=0,resize_source=False,mask=mask)
        joined=["742",0]
    g["224"]["inputs"]["latent_image"]=joined
    return prune(g,[n for n,_ in STAGES.values()])


def jobs(root,batch):
    seed,early,ending=TRIALS[batch]
    for scene in SCENES:
        photo=root/"input"/PHOTOS[scene]
        if photo.is_symlink() or not photo.is_file():
            raise ValueError("Check inputs")
        digest=sha(photo)
        for label in VARIANTS:
            g=make(batch,scene,label)
            params=dict(scene=scene,seed=seed,variant=label,suite="scene_release",
                        early=early,late=LATE,width=W*8,photo_hash=digest,clause=ending)
            yield f"{scene}-{seed}-{label}",g,STAGES,params


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=TRIALS)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(args.root,args.batch))
    if len({x[0] for x in tasks})!=18 or len(tasks)!=18:
        p.error("Check case count")
    if args.dry_run:
        for name,g,stages,params in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run this trial with node caching disabled")
        for task in tasks:
            session.run(*task)
