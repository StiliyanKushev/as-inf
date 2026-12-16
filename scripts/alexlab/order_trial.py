"""Check if interleaving photo sizes changes a repeated depth render.

Use after replay_trial.py on the same machine. Run only on a fresh isolated
server, with normal node reuse for the warm trial or --cache-none for cold.
The script never unloads another session or changes a server flag.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from depth_trial import make
from edit_target import CAPS
from experiment import SCENES as PHOTOS
from prepare_depth import FIXED, SCENES, verify
from replay_trial import KEYS, TRACE, trace
from runner import Session, check_name, sha, stage_graph


def order(sequence):
    if sequence=="sweep":
        return [(s,v) for s in SCENES for v in CAPS]
    if sequence=="alternate":
        return [(s,v) for s in SCENES for v in ("source","text_only")]
    if sequence=="photos":
        return [(s,"source") for s in SCENES]
    raise ValueError(sequence)


def build(scene, label, depth):
    g=make(scene,FIXED,label,depth,width=1088,suite="resolution")
    # Keep text-only dead branches pruned as in the original order.
    stages={"scene":["37",0]}
    extra=[]
    if label!="text_only":
        trace(g,["1",0],["16",0],["17",1],["17",0],["30",0],["36",0],["37",0])
        extra=[TRACE]
    return g,stages,extra


def hashes(record):
    r=json.loads(record["text"][TRACE][0])
    if set(r)!=set(KEYS):
        raise ValueError("Missing or unexpected tensor")
    return r


def differences(record,baseline):
    old=hashes(baseline)
    new=hashes(record)
    return [k for k in KEYS if old[k]!=new[k]]


def check_graph(original, current):
    def core(graph):
        if graph["801"]["class_type"]!="SaveImage":
            raise ValueError("Expected a single scene")
        return {k:v for k,v in graph.items() if k!=TRACE and k!="801"}
    if core(original)!=core(current) or (
            original["801"]["inputs"]["images"]!=current["801"]["inputs"]["images"]):
        raise ValueError("Order trial differs from the original render graph")


def record(folder):
    data=json.loads((folder/"result.json").read_text())
    output=data["files"]["scene"]
    if data["status"]!="success" or sha(folder/output["file"])!=output["sha256"]:
        raise ValueError(f"Unverified scene for {folder.name}")
    return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--sequence",choices=("sweep","alternate","photos"),default="sweep")
    parser.add_argument("--cold",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--report",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    out=lab/check_name(args.batch)
    if not args.report and (out.is_symlink() or out.exists()):
        parser.error("Use a fresh batch for a single uninterrupted session")
    jobs=[]
    maps={s:verify(args.root,lab,s) for s in SCENES}
    for scene,label in order(args.sequence):
        _,depth,control=maps[scene]
        image=args.root/"input"/PHOTOS[scene]
        if image.is_symlink() or not image.is_file():
            raise ValueError("Check scene input")
        name=f"{scene}-{FIXED}-{label}"
        g,stages,extra=build(scene,label,depth)
        api,_=stage_graph(g,name,stages,extra)
        path=lab/"DR"/name
        original=json.loads((path/"prompt.json").read_text())
        previous=record(path)
        check_graph(original,api)
        params=dict(scene=scene,seed=FIXED,variant=label,suite="order_"+args.sequence,
                    width=1088,photo_hash=sha(image),map_hash=control["map"],cold=args.cold)
        if (previous["params"]["photo_hash"]!=params["photo_hash"]
                or previous["params"]["control"]["map"]!=params["map_hash"]):
            raise ValueError("Different input file")
        jobs.append((name,g,stages,params,extra))
    if args.dry_run:
        print("Matched",len(jobs),"render graphs, maps and photographs")
        return
    if not args.report:
        instance=Session(args.base_url,lab.parent,lab.name,args.batch,len(jobs),4700,
                         cooldown=args.cooldown)
        info=instance.request("/system_stats")
        if ("--cache-none" in info["system"]["argv"])!=args.cold:
            raise RuntimeError("Cache setting mismatch")
        if instance.request("/history?max_items=1"):
            raise RuntimeError("Begin with an empty isolated server history")
        for job in jobs:
            instance.run(*job)
    for name,g,stages,params,extra in jobs:
        case=record(out/name)
        if case["params"]!=params or (args.cold and case["cached"]):
            raise RuntimeError("Different parameters or cache setting")
        if params["variant"]=="source":
            baseline=record(lab/"RH"/f"{params['scene']}-{FIXED}-disk")
            changed=differences(case,baseline)
            print(name,"reuse",case["cached"],"changed",changed or "none")


if __name__=="__main__":
    main()
