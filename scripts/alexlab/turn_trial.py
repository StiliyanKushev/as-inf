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
from recipes import node

ODDS={
    "native":("off",1.),"zero":("every",1.),"all2":("every",2.),
    "early2":("first",2.),"late2":("later",2.),"early_half":("first",.5),
}


def patch_odds(g,key):
    window,ratio=ODDS[key]
    if g["34"]["inputs"]["model"]!=["10",0] or g["32"]["inputs"]["steps"]!=4:
        raise ValueError("Check Klein routing")
    if window!="off":
        g["153"]=node("ASInfKleinOdds",model=["10",0],sigmas=["32",0],
                      window=window,ratio=ratio)
        g["34"]["inputs"]["model"]=["153",0]

SCENES={
    "bakery":("TB","alex","She wears a teal sweater, jeans, white sneakers and clear "
             "eyeglasses in dark frames, and carries a paper bag and a brown purse."),
    "plaza":("TB","alex","She wears a white ribbed crop top, white trousers, a brown belt, "
             "beige sneakers and round dark sunglasses, and carries a beige handbag with a chain strap."),
    "bus":("L","cfg","She wears a blue jacket and black trousers. Her mouth is slightly open "
           "in a smile as she looks over her shoulder while stepping onto the bus."),
}
MOUTH={
    "bakery":"Her lips are slightly parted. A narrow gap shows a sliver of upper teeth.",
    "plaza":"Her lips touch. The corners of her mouth lift very slightly.",
    "bus":"The upper row of teeth shows in a small sideways smile. Her lower lip almost touches them.",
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


def variants(scene,side,suite):
    prompt=ORIGINAL+" "+SCENES[scene][2]
    aimed=prompt+" "+cue(side)
    if suite=="turn":
        return (("visible","front",prompt),("nose","front",aimed))
    if suite=="expression":
        stated=aimed+" "+MOUTH[scene]
        return (("lips","front",stated),("lips_smile","smile",stated))
    if suite=="odds":
        return tuple((key,"front",aimed) for key in ODDS)
    raise ValueError("Check trial name")


def plan(lab,root,seeds,scenes,suite="turn",only=None):
    for scene in scenes:
        batch,variant,_=SCENES[scene]
        img=reuse(root,batch,scene,FIXED,variant,lab=lab)
        side,observation=get_direction(lab,img)
        if side!={"bus":"right","bakery":"left","plaza":"left"}[scene]:
            raise ValueError("Unexpected coarse direction for "+scene)
        for seed in seeds:
            for label,portrait,prompt in variants(scene,side,suite):
                if only and label not in only:
                    continue
                g,stages=finish(img,portrait,prompt,seed)
                if suite=="odds":
                    patch_odds(g,label)
                who=root/"input"/("persona_"+PORTRAITS[portrait]+".png")
                assert g["105"]["inputs"]["image"]==who.name
                params=dict(seed=seed,variant=label,suite=suite,scene=scene,portrait=portrait,
                            origin=f"{batch}/{scene}-{FIXED}-{variant}",side=side,angles=observation,
                            images={p.name:sha(p) for p in (img,who)})
                if suite=="odds":
                    params.update(window=ODDS[label][0],ratio=ODDS[label][1])
                yield f"{scene}-{seed}-{label}",g,stages,params


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True)
    p.add_argument("--suite",choices=["turn","expression","odds"],default="turn")
    p.add_argument("--only",nargs="+",choices=tuple(ODDS),help="Only for the odds study")
    p.add_argument("--scenes",choices=list(SCENES),nargs="+",default=list(SCENES))
    p.add_argument("--seeds",type=int,nargs="+",choices=SEEDS,default=SEEDS)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if args.only and args.suite!="odds":
        p.error("--only is for the odds study")
    cases=list(plan(lab,args.root,args.seeds,args.scenes,args.suite,args.only))
    if (check_name(args.batch) in ("TB","L") or (args.suite=="expression" and args.batch=="TG")
            or len(set(c[0] for c in cases))!=len(cases)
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
