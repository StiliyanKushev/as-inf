"""Cross the two automatic plaza captions with the glasses cue and both frames.

Use saved caption strings. Do not generate any new descriptions. The original automatic captions remain controls on their own frames.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from crowd_finish import jobs as crowd
from experiment import SEEDS
from recipes import node as build_node
from runner import Session, check_name, prune, stage_graph

BATCH="MGL"
ORIGINAL="MHR"
CLAUSE=" and sunglasses"
LAST=", looking down."


def versions(captions):
    if set(captions)!={"close","visitors"} or not all(
            isinstance(t,str) and t.endswith(LAST) for t in captions.values()):
        raise ValueError("Check automatic captions")
    bag,watch=captions["close"],captions["visitors"]
    if (bag.count(CLAUSE)!=1 or not bag.endswith("a beige bag"+CLAUSE+LAST)
            or "glasses" in watch or not watch.endswith("a beige handbag and a watch"+LAST)):
        raise ValueError("This experiment expects the two observed captions")
    return {"bag_off":bag.replace(CLAUSE,""),"bag_on":bag,
            "watch_off":watch,"watch_on":watch[:-len(LAST)]+CLAUSE+LAST}


def jobs(lab,root,batch):
    if batch!=BATCH:
        raise ValueError("Check study batch")
    frames={}
    captions={}
    for case,g,stages,params,extra in crowd(lab,root,ORIGINAL):
        if params["scene"]!="plaza" or not params["variant"].endswith("_auto"):
            continue
        key=params["variant"].split("_")[0]
        base=lab/ORIGINAL/case
        r=json.loads((base/"result.json").read_text())
        previous,_=stage_graph(g,f"{lab.name}/{ORIGINAL}/{case}",stages,extra)
        if (r["status"]!="success" or r["case"]!=case or r["params"]!=params
                or previous!=json.loads((base/"prompt.json").read_text())):
            raise ValueError("Check original automatic render")
        captions[key],=r["text"]["321"]
        frames[key]=(g,stages,params,extra,case)
    for seed in SEEDS[:2]:
        for version,(base,stages,params,extra,original) in frames.items():
            for kind,text in versions(captions).items():
                g=deepcopy(base)
                g["232"]=build_node("PrimitiveStringMultiline",value=text)
                g["30"]["inputs"]["noise_seed"]=seed
                g=prune(g,[*extra,*(v[0] for v in stages.values())])
                variant=version+"_"+kind
                meta=dict(params,suite="crowd_eyewear",identity_seed=seed,variant=variant,
                          seed=seed,first_seed=params["seed"],parent=ORIGINAL+"/"+original)
                yield f"plaza-{seed}-{variant}",g,stages,meta,extra


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=(BATCH,))
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(lab,args.root,args.batch))
    if len(tasks)!=16 or len({t[0] for t in tasks})!=16:
        p.error("Expected 16 unique cases")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["scene_hash"][:10])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,16,4800,cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run with caching disabled")
        for task in tasks:
            session.run(*task)
