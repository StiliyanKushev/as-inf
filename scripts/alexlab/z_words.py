"""Vary only Z text and denoise after replaying identical Klein inputs.

An empty positive prompt still goes through Z's text encoder. The paired
control uses the one-word string from Light. Both are CFG 1, same sampler
noise, and same seed. No use of the original inspiration in this experiment.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from finish_identity import SEEDS, jobs as identity_jobs
from runner import Session, check_name, stage_graph

TRIALS={"WZP":("WL",SEEDS[0]),"WZN":("WG",SEEDS[1])}
TEXT={"word":"realism","empty":""}
DENOISE={"10":.10,"15":.15,"20":.20}


def phrase(g,kind,step):
    if kind not in TEXT or step not in DENOISE:
        raise ValueError("Check Z prompt and strength")
    if (g["67"]["class_type"]!="CLIPTextEncode" or g["67"]["inputs"]!={"clip":["62",0],"text":"realism"}
        or g["71"]["inputs"]!={"clip":["62",0],"text":""}
        or g["69"]["class_type"]!="KSampler"
        or g["69"]["inputs"]!={"model":["70",0],"seed":SEEDS[0],"cfg":1.,"steps":5,
                                "denoise":.15,"sampler_name":"dpmpp_2m_sde","scheduler":"beta",
                                "positive":["67",0],"negative":["71",0],"latent_image":["80",0]}):
        raise ValueError("Check Light replay")
    out=deepcopy(g)
    out["67"]["inputs"]["text"]=TEXT[kind]
    out["69"]["inputs"]["denoise"]=DENOISE[step]
    return out


def jobs(lab,root,batch):
    parent,seed=TRIALS[batch]
    for _,g,stages,params,extra in identity_jobs(lab,root,parent):
        if params["variant"]!="mild":
            continue
        if params["seed"]!=seed or params["texture_seed"]!=SEEDS[0]:
            raise ValueError("Check edit and finish seeds")
        for level,d in DENOISE.items():
            for kind,prompt in TEXT.items():
                variant=kind+level
                graph=phrase(g,kind,level)
                record=dict(params,suite="z_words",variant=variant,denoise=d,texture_prompt=prompt)
                yield f'{params["scene"]}-{seed}-{variant}',graph,stages,record,extra


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True,choices=TRIALS)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    plan=list(jobs(lab,args.root,args.batch))
    if len(plan)!=18 or len({job[0] for job in plan})!=18:
        raise ValueError("Expected three groups of six")
    if args.dry_run:
        for name,g,stages,params,extra in plan:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["identity_hash"][:12])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run this trial with node caching disabled")
    for job in plan:
        session.run(*job)


if __name__=="__main__":
    main()
