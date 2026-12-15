"""Vary only the eyewear sentence of the Klein finish at a fixed first take."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from combined_ui import graph_for
from experiment import SEEDS
from finish import FIXED
from recipes import node
from runner import Session,sha,check_name
from stage_inputs import reuse

WEAR="Keep the dark sunglasses covering both eyes as in image 1."
STYLES=("replay","omit","explicit")


def delta(caption,style):
    """Retain the complete generated caption except the explicit eyewear description."""
    if style=="replay":
        return caption
    if style not in STYLES:
        raise ValueError(style)
    text=re.sub(r"(?i)(?:, and| and|,| with)? (?:a pair of )?(?:black |large |dark |oversized |black-framed |stylish )*sunglasses\b","",caption)
    if "glasses" in text.lower():
        raise ValueError("Check wording before matching the control")
    if style=="explicit":
        return text.strip()+" "+WEAR
    return text


def plan(lab,root,origins,scenes,seeds):
    for origin in origins:
        for scene in scenes:
            path=lab/check_name(origin)/f"{scene}-{FIXED}-alex"/"result.json"
            record=json.loads(path.read_text())
            img=reuse(root,origin,scene,FIXED,"alex",lab=lab)
            t=record["text"]["241"][0]
            options={}
            for style in STYLES:
                instruction=delta(t,style)
                # Reuse a matching prompt at another conceptual endpoint once.
                options.setdefault(instruction,[]).append(style)
            for seed in seeds:
                for prompt,labels in options.items():
                    label=origin.lower()+"_"+"_".join(labels)
                    g=graph_for("generic",without_z=True)
                    g["100"]=node("LoadImage",image=img.name)
                    g["30"]["inputs"]["noise_seed"]=seed
                    g["13"]["inputs"]["text"]=prompt
                    stages=dict(scene=["100",0],identity=["60",0],mask=["96",0],final=["93",0],post=["94",0])
                    files=[img,root/"input"/g["105"]["inputs"]["image"]]
                    params=dict(seed=seed,variant=label,suite="eyewear_wording",scene=scene,
                                conditions=labels,origin=record["case"],source=origin,
                                images={p.name:sha(p) for p in files})
                    yield f"{scene}-{seed}-{label}",g,stages,params


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True)
    p.add_argument("--origins",nargs="+",default=["TB"])
    p.add_argument("--scenes",choices=("beach","plaza"),nargs="+",default=["beach","plaza"])
    p.add_argument("--seeds",type=int,choices=SEEDS,nargs="+",default=SEEDS)
    p.add_argument("--limit",type=int,default=18)
    p.add_argument("--seconds",type=int,default=2800)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    cases=list(plan(lab,args.root,args.origins,args.scenes,args.seeds))
    if args.batch in args.origins or len(set(c[0] for c in cases))!=len(cases) or not 1<=len(cases)<=args.limit:
        p.error("Use a new label and select one to the configured case limit, no repeats")
    if args.dry_run:
        for label,g,_,meta in cases:
            if meta["seed"]==args.seeds[0]:
                print(label,g["13"]["inputs"]["text"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,args.limit,
                    args.seconds,cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
