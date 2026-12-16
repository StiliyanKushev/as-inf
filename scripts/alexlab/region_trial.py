"""Local changes *during* a One Take sampling run.

All paths start from a common noise draw. No source pixels, reference
latents, decoded faces or retouched pixels are pasted into the result.
Combine coarse latent predictions before the final five Euler steps.
Test controls explicitly. This is a lab protocol, not a general detector.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from experiment import SCENES
from one_trial import SEED,checked_export
from recipes import node
from runner import Session,check_name,sha
from scene_detail import change

# Fixed in the 4:5 scene coordinate system before comparing the two paths.
# Coordinates use percent of frame, LTRB. The union follows the broad pose,
# not the silhouette of a particular generated image.
BOXES={
    "beach":((41,45,66,74),(39,67,61,89),(63,43,76,53),
             (73,47,83,60),(64,56,77,64)),
    "stairs":((44,40,59,73),(31,52,47,58)),
    "plaza":((26,11,38,19),),
}
HEAD={"beach":((49,22,66,43),),
      "stairs":((44,25,57,41),),
      "plaza":((25,6,43,24),)}
DIMS=(136,170)
LEVEL={"zero":0.0,"half":0.5,"all":1.0}
EDIT=("zero","all","half","small","room","delay")
PERSON=("zero","all","half","small","room","reverse")
OPTIONS={"change":EDIT,"face":PERSON,"keep":EDIT}


def rects(scene,face,margin):
    if scene not in SCENES or type(margin) is not int or not 0<=margin<=10:
        raise ValueError("Check scene or requested margin")
    w,h=DIMS
    boxes=(HEAD if face else BOXES)[scene]
    for x0,y0,x1,y1 in boxes:
        x=max(0,round(w*(x0-margin)/100))
        y=max(0,round(h*(y0-margin)/100))
        x1=min(w,round(w*(x1+margin)/100))
        y1=min(h,round(h*(y1+margin)/100))
        if not (0<=x<x1<=w and 0<=y<y1<=h):
            raise ValueError("Mask has no interior")
        yield x,y,x1-x,y1-y


def mask_nodes(g,scene,suite,label):
    # This mask already matches the latent grid. No interpolation across an
    # edge, no background padding and no spatial change to the positional grid.
    value=LEVEL.get(label,float(label=="reverse"))
    g["159"]=node("SolidMask",value=value,width=DIMS[0],height=DIMS[1])
    mask=["159",0]
    if label not in LEVEL:
        for i,(x,y,w,h) in enumerate(rects(scene,suite=="face",5 if label=="room" else 0)):
            key=str(160+2*i)
            result=str(161+2*i)
            g[key]=node("SolidMask",value=1.,width=w,height=h)
            g[result]=node("MaskComposite",destination=mask,source=[key,0],
                           x=x,y=y,operation="subtract" if label=="reverse" else "add")
            mask=[result,0]
    return mask


def fork(g,scene,suite,label):
    if suite not in OPTIONS or label not in OPTIONS[suite] or scene not in SCENES:
        raise ValueError("Check case selection")
    g=change(g,scene,"hair","full")
    if (g["3"]["inputs"]!={"reference_steps":3,"size":"1088 × 1360"} or
        g["36"]["inputs"]["steps"]!=8 or g["721"]["inputs"]["end_at_step"]!=["3",0]):
        raise ValueError("Test requires a three-step opening and 1088 × 1360")
    g["180"]=deepcopy(g["721"])
    if suite=="face":
        # At time 2 branch for one Euler step, with A continuing the scene
        # and B starting Alex. All conditions then start Alex from time 3.
        # The extremes should resemble RZ both3 and both2 respectively.
        g["180"]["inputs"]["end_at_step"]=2
        g["721"]["inputs"].update(start_at_step=2,add_noise="disable",latent_image=["180",0])
        g["181"]=deepcopy(g["36"])
        g["181"]["inputs"].update(start_at_step=2,end_at_step=3,latent_image=["180",0],
                                  return_with_leftover_noise="enable")
    else:
        # Keep the second prompt constant. The change suite asks for the
        # alteration in both phases. Keep uses a neutral late instruction.
        changed=change(g,scene,"resolution","early")
        g["182"]=changed["2"]
        g["183"]=changed["30"]
        g["183"]["inputs"]["prompt"]=["182",0]
        if suite=="change":
            g["34"]["inputs"]["prompt"]=["182",1]
        if label=="delay":
            g["180"]["inputs"]["end_at_step"]=1
            g["721"]["inputs"].update(start_at_step=1,add_noise="disable",latent_image=["180",0])
        else:
            del g["180"]
        g["181"]=deepcopy(g["721"])
        g["181"]["inputs"]["positive"]=["183",0]
    mask=mask_nodes(g,scene,suite,label)
    g["184"]=node("LatentCompositeMasked",destination=["721",0],source=["181",0],
                  x=0,y=0,resize_source=False,mask=mask)
    g["36"]["inputs"]["latent_image"]=["184",0]
    return g


def jobs(lab,root,suite):
    for scene,filename in SCENES.items():
        export=lab/"meta"/f"export-one-{scene}.json"
        g=checked_export(json.loads(export.read_text()),scene)
        for label in OPTIONS[suite]:
            trial=fork(g,scene,suite,label)
            name=f"{scene}-{SEED}-{label}"
            args=dict(scene=scene,seed=SEED,variant=label,suite=f"region_{suite}",width=1088,
                      export_sha256=sha(export),photo_sha256=sha(root/"input"/filename),
                      portrait_sha256=sha(root/"input"/trial["25"]["inputs"]["image"]),
                      base_step=2 if suite=="face" else int(label=="delay"),
                      merge_step=3,region_dims=DIMS)
            yield name,trial,{"scene":["60",0]},args


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=OPTIONS.keys(),required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    batch=list(jobs(lab,args.root,args.suite))
    if len(batch)!=18 or len({j[0] for j in batch})!=18:
        raise ValueError("Check batch length")
    if args.dry_run:
        for name,_,stages,p in batch:
            print(name,len(stages),p["base_step"],p["merge_step"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5600,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for job in batch:
        session.run(*job)


if __name__=="__main__":
    main()
