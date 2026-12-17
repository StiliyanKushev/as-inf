"""Change only the exposure of the Alex input to Klein.

For each of three already stored Krea scenes, compare the original front
portrait with half or a quarter as much linear light. Both seeds get the
same scene, text, portrait crop, VAE, sampler schedule and Z setting.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from finish_cues import jobs as fixed_scenes
from recipes import node
from runner import check_name, Session, stage_graph

TRIALS={"XP":("native","half","quarter"),"XPC":("native","roundtrip","half")}
FACTOR={"roundtrip":0.0,"half":0.5,"quarter":0.75}


def adjust(g,variant):
    graph=deepcopy(g)
    if graph["107"]["inputs"]["pixels"]!=["106",0] or graph["106"]["inputs"]!=dict(
            image=["105",0],width=640,height=640,x=192,y=16):
        raise ValueError("Check portrait crop")
    if variant=="native":
        return graph
    if variant not in FACTOR or any(k in graph for k in ("751","752","753","754")):
        raise ValueError("Check experimental nodes")
    graph["751"]=node("ImageColorSpace",image=["106",0],source="sRGB",destination="linear")
    graph["752"]=node("EmptyImage",width=640,height=640,batch_size=1,color=0)
    graph["753"]=node("ImageBlend",image1=["751",0],image2=["752",0],blend_mode="normal",
                      blend_factor=FACTOR[variant])
    graph["754"]=node("ImageColorSpace",image=["753",0],source="linear",destination="sRGB")
    graph["107"]["inputs"]["pixels"]=["754",0]
    return graph


def jobs(lab,root,batch):
    for parent,g,outputs,params,extras in fixed_scenes(lab,root,"WQ"):
        if params["variant"]!="plain":
            continue
        for variant in TRIALS[batch]:
            name=parent.removesuffix("-plain")+"-"+variant
            data=dict(params,suite="portrait_exposure",variant=variant,control="WQ/"+parent,
                      reference_light=1.-FACTOR.get(variant,0.))
            yield name,adjust(g,variant),outputs,data,extras


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--batch",required=True,choices=TRIALS)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new folder")
    tasks=list(jobs(lab,args.root,args.batch))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        raise ValueError("Check cases")
    for name,g,out,params,extras in tasks:
        stage_graph(g,f"{lab.name}/{args.batch}/{name}",out,extras)
        print(name,params["reference_light"])
    if not args.dry_run:
        engine=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in engine.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Disable caching before this experiment")
        for task in tasks:
            engine.run(*task)
