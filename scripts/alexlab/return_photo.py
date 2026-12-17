"""An 8-step Krea 2 adaptation of bounded text-only editing intervals.

The original conditioning-switching work used 50-step base Klein and BAGEL.
These tests use the aligned Krea 2 edit adapter and the ordinary Turbo model
at CFG 1. Lock sampler boundaries even in the continuous controls. No spatial
masks, token shifts, image interpolation, new identity or changed noise.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from aligned_portrait import graph, PHOTOS, SCENES
from edit_target import DESIRED, REQUEST
from experiment import SEEDS
from recipes import ADJACENT, MOMENT, node
from runner import Session, check_name, prune, sha, stage_graph

TRIALS={
    "MI":(SEEDS[0],True), "MI2":(SEEDS[1],True), "MI3":(SEEDS[2],True),
    "MU":(SEEDS[0],False), "MU2":(SEEDS[1],False), "MU3":(SEEDS[2],False),
}
# All variants pause after two, three and five steps even where the role
# stays constant. I and C use the photo with instruction or caption. T uses
# the *same* target caption as C, with no photo and no edit adapter.
CUTS=(0,2,3,5,8)
PATTERNS={
    "instruction":"IIII","caption":"CCCC","stop":"CCCT",
    "return":"CTCC","switch":"ITII","long":"CTTC",
}
STAGES={"scene":["100",0],"post":["229",0]}
RETAKE=("Take another phone photo a moment later from almost the same spot. "
        "Keep her pose, framing, clothing, accessories, expression, colours and focus. "
        "Allow small movements of hands and hair. Other visitors stand in new positions.")


def words(scene,editing):
    if scene not in SCENES or type(editing) is not bool:
        raise ValueError("Check scene and task")
    if editing:
        return REQUEST[scene]+" Keep everything else as in the photo.",DESIRED[scene]
    return RETAKE,ADJACENT[scene]+MOMENT


def schedule(scene,seed,instruction,caption,pattern):
    if len(pattern)!=len(CUTS)-1 or set(pattern)-set("ICT"):
        raise ValueError("Check conditioning schedule")
    g=graph(PHOTOS[scene],seed,5,"text",words=caption,width=1024)
    # These are literal, logged inputs. No generated description or lazy
    # switch can vary between otherwise matched cases.
    g["202"]=node("PrimitiveStringMultiline",value=caption)
    g["711"]=deepcopy(g["218"])
    g["711"]["inputs"]["prompt"]=instruction
    edit,text=deepcopy(g["223"]),deepcopy(g["224"])
    del g["223"],g["224"]
    last=["215",0]
    for i,role in enumerate(pattern):
        k=str(720+i)
        g[k]=deepcopy(text if role=="T" else edit)
        a=g[k]["inputs"]
        if role=="I":
            a["positive"]=["711",0]
        a.update(start_at_step=CUTS[i],end_at_step=CUTS[i+1],
                 add_noise="disable" if i else "enable",
                 return_with_leftover_noise="disable" if CUTS[i+1]==8 else "enable",
                 latent_image=last)
        last=[k,0]
    g["227"]["inputs"]["samples"]=last
    return prune(g,[n for n,_ in STAGES.values()])


def make(batch,scene,variant):
    seed,editing=TRIALS[batch]
    return schedule(scene,seed,*words(scene,editing),PATTERNS[variant])


def jobs(root,batch):
    seed,editing=TRIALS[batch]
    for scene in SCENES:
        f=root/"input"/PHOTOS[scene]
        if f.is_symlink() or not f.is_file():
            raise ValueError("Check input")
        digest=sha(f)
        for label,pattern in PATTERNS.items():
            params=dict(scene=scene,seed=seed,variant=label,suite="return_photo",
                        editing=editing,pattern=pattern,cuts=list(CUTS),
                        width=1024,photo_hash=digest)
            yield f"{scene}-{seed}-{label}",make(batch,scene,label),STAGES,params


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
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        p.error("Expected 18 unique cases")
    if args.dry_run:
        for name,g,stages,params in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api),params["pattern"],params["photo_hash"][:10])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run with caching disabled")
        for task in tasks:
            session.run(*task)
