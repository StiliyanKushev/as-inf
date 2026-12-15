"""Cross the direction of a generated head with the presence of a physical cue.

Three synthetic first takes include two left turns and a right turn. The wording
omits any previously predicted side to avoid asking for both in the same prompt.
It deliberately includes the observed frame style in all conditions.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from experiment import SEEDS
from finish import FIXED,ORIGINAL
from runner import Session,check_name,sha
from stage_inputs import reuse
from pose_trial import finish,PORTRAITS

SCENES={
    "bakery":("TB","alex","She wears a teal sweater, jeans, white sneakers and clear "
             "eyeglasses in dark frames, and carries a paper bag and a brown purse."),
    "plaza":("TB","alex","She wears a white ribbed crop top, white trousers, a brown belt, "
             "beige sneakers and round dark sunglasses, and carries a beige handbag with a chain strap."),
    "bus":("L","cfg","She wears a blue jacket and black trousers. Her mouth is slightly open "
           "in a smile as she looks over her shoulder while stepping onto the bus."),
}


def cue(side):
    if side not in ("left","right"):
        raise ValueError("Check unsupported direction")
    return f"Her nose points toward the {side} edge of the picture."


def get_direction(lab,img):
    import cv2 as cv
    from direction import inspect,direction
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    cv.setNumThreads(2)
    loc=Foreground(lab/"scratch/models/alexlab")
    record=inspect(cv.imread(str(img)),loc)
    return direction(record),record


def plan(lab,root,seeds,scenes):
    for scene in scenes:
        batch,variant,description=SCENES[scene]
        img=reuse(root,batch,scene,FIXED,variant,lab=lab)
        side,observation=get_direction(lab,img)
        if side!={"bus":"right","bakery":"left","plaza":"left"}[scene]:
            raise ValueError("Unexpected coarse direction for "+scene)
        text=ORIGINAL+" "+description
        for seed in seeds:
            for label,prompt in (("visible",text),("nose",text+" "+cue(side))):
                g,stages=finish(img,"front",prompt,seed)
                who=root/"input"/("persona_"+PORTRAITS["front"]+".png")
                assert g["105"]["inputs"]["image"]==who.name
                params=dict(seed=seed,variant=label,suite="turn",scene=scene,portrait="front",
                            origin=f"{batch}/{scene}-{FIXED}-{variant}",side=side,angles=observation,
                            images={p.name:sha(p) for p in (img,who)})
                yield f"{scene}-{seed}-{label}",g,stages,params


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True)
    p.add_argument("--scenes",choices=list(SCENES),nargs="+",default=list(SCENES))
    p.add_argument("--seeds",type=int,nargs="+",choices=SEEDS,default=SEEDS)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    cases=list(plan(lab,args.root,args.seeds,args.scenes))
    if (check_name(args.batch) in ("TB","L") or len(set(c[0] for c in cases))!=len(cases)
            or not 1<=len(cases)<=18):
        p.error("Check batch and seed list")
    if args.dry_run:
        for label,g,_,meta in cases:
            if meta["seed"]==args.seeds[0]:
                print(label,meta["side"],g["13"]["inputs"]["text"][-68:])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,3900,cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
