"""Adapt Sogni's two-camera comparison to the Krea Turbo reference stage.

Six settings per photograph. Only model weights change, with no trigger or
caption change. The late variant changes the model connection on the final
three or four text-only steps. Save both output stages and the original crops.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from assets import TABLE, check
from recipes import asset, node
from reference_holdout import SCENES as NEW, make as newer
from runner import Session, check_name, prune, sha, stage_graph
from scene_release import SCENES as EARLY, make as earlier, TRIALS

SETS={"KCA":EARLY,"KCB":NEW}
# Phone, DSLR, whether to apply only after the reference phase
OPTIONS={"base":(0.,0.,False), "phone12":(1.2,0.,False),
         "phone16":(1.6,0.,False), "canon":(0.,1.,False),
         "pair":(1.6,1.,False), "tail":(1.6,0.,True)}
STAGES={"source":["200",0],"scene":["100",0],"post":["229",0]}
SEED=TRIALS["MR"][0]


def control(scene):
    if scene in EARLY:
        return earlier("MR",scene,"close")
    if scene in NEW:
        g=newer(scene,"written",4,seed=SEED)
        g["229"]=node("ImageScale",image=["100",0],width=1080,height=1350,
                      upscale_method="lanczos",crop="disabled")
        return prune(g,[n for n,_ in STAGES.values()])
    raise ValueError("Check scene")


def make(scene,option):
    g=control(scene)
    phone,canon,tail=OPTIONS[option]
    model=["210",0]
    if (g["216"]["inputs"]["model"]!=model or g["224"]["inputs"]["model"]!=model
            or g["216"]["inputs"]["lora_name"]!=asset("general")):
        raise ValueError("Base model path changed")
    for k,item,strength in [("760","krea_lenovo",phone),("761","krea_canon",canon)]:
        if strength:
            if k in g:
                raise ValueError("Node number in use")
            g[k]=node("LoraLoaderModelOnly",model=model,lora_name=asset(item),
                      strength_model=strength)
            model=[k,0]
    if not tail:
        g["216"]["inputs"]["model"]=model
    g["224"]["inputs"]["model"]=model
    return g


def jobs(root,batch):
    for scene in SETS[batch]:
        graph=control(scene)
        f=root/"input"/graph["200"]["inputs"]["image"]
        if not f.is_file() or f.is_symlink() or f.resolve().parent!=root/"input":
            raise ValueError("Check "+scene)
        digest=sha(f)
        steps=graph["203"]["inputs"]["reference_steps"]
        for opt,(phone,canon,tail) in OPTIONS.items():
            params=dict(scene=scene,seed=SEED,variant=opt,suite="camera_style",
                        photo_hash=digest,phone=phone,canon=canon,tail=tail,width=1024,
                        reference_steps=steps)
            yield f"{scene}-{SEED}-{opt}",make(scene,opt),STAGES,params


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--batch",required=True,choices=SETS)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--cooldown",type=int,default=55)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new folder")
    for key in ("krea_lenovo","krea_canon"):
        check(lab/"scratch/models"/TABLE[key]["destination"],TABLE[key])
    tasks=list(jobs(args.root.resolve(),args.batch))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        raise ValueError("Incomplete test")
    for name,g,out,params in tasks:
        stage_graph(g,name,out)
        print(name,params["reference_steps"],params["phone"],params["canon"])
    if not args.dry_run:
        engine=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in engine.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run with node caching disabled")
        for task in tasks:
            engine.run(*task)
