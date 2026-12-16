"""Run Alex Light on matched first renders that differ in background timing.

For each of three locations, compare five steps throughout with the three/five
visitor intervention. Hold the identity edit words constant within one pair.
In a second pair let the normal Alex Light captioner inspect each new frame.
Save both head masks and both native results to audit spill outside each edit.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adjacent_finish import make as adjacent
from finish_identity import FRONT, ROOT
from light_ui import graph as light
from recipes import node
from runner import Session, check_name, prune, sha, stage_graph
from scene_release import SCENES, TRIALS, jobs as originals
from stage_inputs import reuse

PLAN={"MHR":"MR","MHX":"MX","MHN":"MN","MHS":"MS"}
VERSIONS=("close","visitors")
WORDS=("short","auto")
STAGES={"scene":["100",0],"identity":["60",0],"texture":["92",0],
        "mask":["323",0],"outline":["324",0],"portrait":["319",0],
        "off":["320",0],"final":["93",0],"post":["98",0]}
EXTRA=("321",)


def make(scene,path,words):
    if words not in WORDS or scene not in SCENES or path.suffix!=".png":
        raise ValueError("Check scene, file and mode")
    # Keep both face sampler seeds fixed across scenes and across repeats.
    g=light(comparer=False)
    g["100"]=node("LoadImage",image=path.name)
    if words=="short":
        fixed,_=adjacent(scene,path,texture="z15")
        g["232"]=node("PrimitiveStringMultiline",value=fixed["13"]["inputs"]["text"])
    g["323"]=node("MaskToImage",mask=["93",1])
    g["324"]=node("MaskToImage",mask=["319",1])
    return prune(g,[*EXTRA,*(k for k,_ in STAGES.values())])


def jobs(lab,root,batch):
    parent=PLAN[batch]
    seed=TRIALS[parent][0]
    portrait=root/"input"/f"persona_{FRONT}.png"
    digest=sha(ROOT/"assets"/"persona_refs"/portrait.name)
    if portrait.is_symlink() or sha(portrait)!=digest:
        raise ValueError("Check neutral portrait")
    for original,base,stages,params in originals(root,parent):
        scene,version=params["scene"],params["variant"]
        if version not in VERSIONS:
            continue
        path=reuse(root,parent,scene,seed,version,lab=lab)
        folder=lab/parent/original
        actual=json.loads((folder/"result.json").read_text())
        prior,_=stage_graph(base,f"{lab.name}/{parent}/{original}",stages)
        if (actual["params"]!=params or actual["case"]!=original or
                json.loads((folder/"prompt.json").read_text())!=prior):
            raise ValueError("Check the first scene and sampling graph")
        for words in WORDS:
            variant=version+"_"+words
            g=make(scene,path,words)
            meta=dict(scene=scene,seed=seed,variant=variant,suite="crowd_finish",
                      origin=f"{parent}/{original}",scene_hash=sha(path),width=1024,
                      images={path.name:sha(path),portrait.name:digest},portrait_sha256=digest,
                      identity_seed=g["30"]["inputs"]["noise_seed"],
                      texture_seed=g["69"]["inputs"]["seed"])
            yield f"{scene}-{seed}-{variant}",g,STAGES,meta,EXTRA


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=PLAN)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(lab,args.root,args.batch))
    if len(tasks)!=12 or len({t[0] for t in tasks})!=12:
        p.error("Expected 12 unique cases")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["scene_hash"][:10])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,12,4600,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run with node caching disabled")
    for task in tasks:
        session.run(*task)


if __name__=="__main__":
    main()
