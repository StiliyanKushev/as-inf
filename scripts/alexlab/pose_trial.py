"""Vary only the synthetic portrait and pose words on the fixed TX plaza edit."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from combined_ui import graph_for
from experiment import SEEDS
from finish import FIXED,ORIGINAL
from recipes import node
from runner import Session,sha,check_name
from stage_inputs import reuse
from visible_details import WEAR

# Side and tilt are independent. Distinguish viewer's left from the person's.
TURN=("Her nose points down toward the left edge of the photo. Her chin is lowered. "
      "She looks at the ground on the left through round dark sunglasses.")
PORTRAITS={"front":"front_neutral","oblique":"three_quarter_left",
           "profile":"profile_left","smile":"front_smile"}
VARIANTS=(
    ("front","auto"),
    ("front","turn"),
    ("oblique","explicit"),
    ("oblique","turn"),
    ("profile","explicit"),
    ("profile","turn"),
)
LABELS=("TB","TX","TQ")


def treatments(original,cropped):
    if not original.startswith(ORIGINAL) or "glasses" in original.lower():
        raise ValueError("Check plaza control")
    if not cropped.strip() or "sunglasses" not in cropped.lower():
        raise ValueError("Check head description")
    return {"explicit":original+" "+WEAR,"turn":original+" "+TURN,"auto":original+" "+cropped}


def finish(img,portrait,text,seed):
    g=graph_for("generic",without_z=True)
    g["100"]=node("LoadImage",image=img.name)
    g["105"]["inputs"]["image"]=f"persona_{PORTRAITS[portrait]}.png"
    g["30"]["inputs"]["noise_seed"]=seed
    g["13"]["inputs"]["text"]=text
    stages=dict(scene=["100",0],identity=["60",0],mask=["96",0],final=["93",0],post=["94",0])
    return g,stages


def plan(lab,root,seeds):
    frame=f"plaza-{FIXED}-alex"
    scene=json.loads((lab/"TB"/frame/"result.json").read_text())
    img=reuse(root,"TB","plaza",FIXED,"alex",lab=lab)
    probe=json.loads((lab/"meta/captions/TQ"/f"TB-{frame}"/"result.json").read_text())
    assert probe["params"]["image_sha"]==sha(img)
    words=treatments(scene["text"]["241"][0],probe["text"][probe["params"]["outputs"]["describe"]][0])
    for seed in seeds:
        control=json.loads((lab/"TX"/f"plaza-{seed}-tb_explicit"/"prompt.json").read_text())
        if words["explicit"]!=control["13"]["inputs"]["text"]:
            raise ValueError("Control wording has changed")
        for portrait,wording in VARIANTS:
            label=portrait+"_"+wording
            g,stages=finish(img,portrait,words[wording],seed)
            files=[img,root/"input"/g["105"]["inputs"]["image"]]
            params=dict(seed=seed,variant=label,suite="plaza_pose",scene="plaza",
                        portrait=portrait,instruction=wording,origin=frame,
                        images={p.name:sha(p) for p in files})
            yield f"plaza-{seed}-{label}",g,stages,params


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True)
    p.add_argument("--seeds",type=int,nargs="+",choices=SEEDS,default=SEEDS)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    cases=list(plan(lab,args.root,args.seeds))
    if (check_name(args.batch) in LABELS or len(set(c[0] for c in cases))!=len(cases)
            or not 1<=len(cases)<=18):
        p.error("Check batch and seed list")
    if args.dry_run:
        for label,g,_,meta in cases:
            if meta["seed"]==args.seeds[0]:
                print(label,g["105"]["inputs"]["image"],g["13"]["inputs"]["text"][-93:])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,3700,cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
