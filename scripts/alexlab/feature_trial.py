"""Measure where the likeness changes on the exact two posts from Light."""
from __future__ import annotations

import argparse
from pathlib import Path

from recipes import node
from runner import sha, stage_graph, Session, check_name
from stage_inputs import reuse

SEED=27012026
DEFAULT=("sunset","leaves","sofa")
EARLY=("beach","plaza","stairs")
# Separate pairs of duplicate controls make the two partitions self-checking.
PLAN={"HEA":("WL","mild",DEFAULT,("eyes","middle")),
      "HEB":("WL","mild",DEFAULT,("mouth","skin")),
      "HEC":("WL","old",DEFAULT,("eyes","middle")),
      "HED":("WL","old",DEFAULT,("mouth","skin")),
      "HEF":("WTO","plain",EARLY,("eyes","middle")),
      "HEG":("WTO","plain",EARLY,("mouth","skin"))}
STAGES={"post":["12",0],"mask":["13",0],"off":["10",0],"donor":["11",0]}


def cases(pair):
    yield "off","off",False
    yield "all","all",False
    for name in pair:
        yield name,name,False
        yield "keep_"+name,name,True


def graph(portrait,finish,region,outside):
    return {"10":node("LoadImage",image=portrait),"11":node("LoadImage",image=finish),
            "12":node("ASInfStudyFeature",portrait=["10",0],finish=["11",0],
                      region=region,outside=outside),
            "13":node("MaskToImage",mask=["12",1]),
            "14":node("PreviewAny",source=["12",2])}


def jobs(root,lab,batch):
    home=Path(__file__).resolve().parents[2]/"custom_nodes"
    checks={k:sha(home/k) for k in ("as_inf_skin_response/feature_study.py",
            "as_inf_skin_response/__init__.py","as_inf_scene_lock/face_light.py",
            "as_inf_scene_lock/keep.py")}
    b,tag,scenes,pair=PLAN[batch]
    for s in scenes:
        before,after=(reuse(root,b,s,SEED,tag,t,lab=lab) for t in ("off","post"))
        if before==after or sha(before)==sha(after):
            raise ValueError("Check distinct source stages")
        for label,region,outside in cases(pair):
            meta=dict(suite="face_region",variant=label,scene=s,seed=SEED,region=region,
                      outside=outside,origin=f"{b}/{s}-{SEED}-{tag}",code=checks,
                      portrait=sha(before),finish=sha(after))
            api=graph(before.name,after.name,region,outside)
            yield f"{s}-{SEED}-{label}",api,STAGES,meta,["14"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18323")
    p.add_argument("--batch",required=True,choices=PLAN)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(args.root,lab,args.batch))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        raise ValueError("Check job inventory")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["origin"])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
        for job in tasks:
            session.run(*job)
