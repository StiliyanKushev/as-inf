"""Replay the non-depth reference recipe on scenes not used for tuning.

Each case saves the source crop, the new Krea frame, the raw Klein and Z
renders and both composites. The latter only ever see the regenerated
scene. Supply your own private PNG files under the three indicated names.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from latent_trial import PORTRAIT
from prepare_depth import FIXED
from recipes import MOMENT, node
from runner import Session, check_name, prune, sha, stage_graph
from take_ui import graph

NOTES={
    "sunset":(
        "An ordinary phone photo of an adult woman on an empty beach at sunset. She is on "
        "the right with her back to her friend, glancing back over her shoulder with a "
        "slight smile. Wide brim straw sunhat with a dark band, green beach top, loose "
        "green striped shirt around her arms and olive trousers. Dark sand, a flat line "
        "of calm sea, a softly graded peach and pink sky. The brim shades her face.",
        "Keep her slight smile and backward glance over one shoulder. Keep her wide brim "
        "straw hat, the shade under it and her beach clothes as in image 1."),
    "leaves":(
        "An ordinary flash photo of an adult woman sitting on a red swing seat on a black "
        "metal frame. Black cap, black strapless top, high waisted black trousers and a "
        "watch. One arm reaches to the side, the other elbow is bent over the rail. "
        "She looks to the side, lips parted a little. Warm frontal phone flash, dark walls "
        "and brilliant red leaves on the branches all around her in the dim interior.",
        "Keep the black cap, dark outfit, sideways gaze and slightly parted lips. Keep the "
        "warm frontal flash and the red light on the side of her hair as in image 1."),
    "sofa":(
        "An ordinary phone photo of an adult woman in a matching bright green ribbed "
        "sweater and loose trousers, sitting on a grey sofa. One knee is up close to "
        "the phone. Both hands in long green sleeves are lifted to the neck of her "
        "sweater, eyes closed. A little white dog on a dark green cushion at the right. "
        "Part of a red white and blue flag on the wall at upper left. Uneven warm room light.",
        "Keep her eyes shut, relaxed mouth and the position of her hands under her chin. "
        "Keep the bright green sleeves and sweater in image 1."),
}
SCENES=tuple(NOTES)
MODES=("written","auto")
VISITORS=" Other visitors stand in new positions."
STAGES={"source":["200",0],"scene":["100",0],"identity":["60",0],
        "texture":["92",0],"off":["320",0],"final":["234",0],"post":["94",0]}


def source_name(scene):
    if scene not in SCENES:
        raise ValueError("Check scene")
    return f"alexlab_check_{scene}.png"


def make(scene,mode,cut,seed=FIXED,*,visitors=False):
    if mode not in MODES or cut not in (3,4,5,6):
        raise ValueError("Unknown holdout settings")
    words,detail=NOTES[scene]
    manual=mode=="written"
    if not MOMENT.endswith(VISITORS):
        raise ValueError("Check the original crowd instruction")
    suffix=MOMENT if visitors else MOMENT.removesuffix(VISITORS)
    if visitors and not manual:
        raise ValueError("The crowd comparison requires the written prompt")
    g=graph(image=source_name(scene),width=1024,steps=cut,seed=seed,
            request=words+suffix if manual else "",mode="manual" if manual else "new take",
            details=detail if manual else "",auto=not manual,texture=True,
            use_identity=True,comparer=False)
    # The phone crop centres each 4:5 box. Shift it up on the taller indoor
    # file so the top of the head and the background above it stay visible.
    if scene=="sofa":
        g["200"]["inputs"]["crop_h"]=.832
    # Removing a legacy, unused widget also allows the stock aligned patch.
    del g["217"]["inputs"]["ref_blend_width"]
    # These three switches have fixed values for this study. Making the
    # selected links explicit avoids repeating all three samplers when
    # ComfyUI's --cache-none resolves a previously unrequested lazy branch.
    g["227"]["inputs"]["samples"]=["224",0]
    g["234"]["inputs"]["image"]=["93",0]
    g["93"]["inputs"]["edited"]=["92",0]
    if not manual:
        # A lazy caption from the already saved scene can regenerate it.
        # Both inputs here are required in every automatic case.
        g["232"]=node("StringConcatenate",string_a=(
            "Use the woman's face and hair from image 2 for the foreground woman in image 1. "
            "Keep her stance, expression, clothing, accessories and the light from image 1."),
            string_b=["231",0],delimiter=" ")
    g["319"]=node("ASInfKeepScene",**{**g["93"]["inputs"],"edited":["60",0]})
    g["320"]=node("ImageScale",**{**g["98"]["inputs"],"image":["319",0]})
    g["321"]=node("PreviewAny",source=["232",0])
    return prune(g,["222","321",*(n for n,_ in STAGES.values())])


def jobs(root,seed,cuts,modes,*,visitors=False):
    if not 0<=seed<2**64:
        raise ValueError("Check seed")
    portrait=root/"input"/PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        raise ValueError("Check identity file")
    for mode in modes:
        for cut in cuts:
            for scene in SCENES:
                image=root/"input"/source_name(scene)
                if image.is_symlink() or not image.is_file():
                    raise ValueError(f"Check {image.name}")
                label=f"{'crowd' if visitors else mode}{cut}"
                g=make(scene,mode,cut,seed,visitors=visitors)
                params=dict(scene=scene,seed=seed,variant=label,suite="holdout",width=1024,
                            scene_steps=cut,portrait_sha256=sha(portrait),photo_hash=sha(image),
                            move_visitors=visitors)
                yield f"{scene}-{seed}-{label}",g,STAGES,params,["222","321"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--seed",type=int,default=FIXED)
    parser.add_argument("--cuts",type=int,nargs="+",default=[4,5],choices=(3,4,5,6))
    parser.add_argument("--modes",nargs="+",default=MODES,choices=MODES)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--visitors",action="store_true",help="Repeat written trials with the extra crowd sentence")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks=list(jobs(args.root,args.seed,args.cuts,args.modes,visitors=args.visitors))
    if len({t[0] for t in tasks})!=len(tasks) or not 1<=len(tasks)<=18:
        parser.error("Check batch length or repeated cases")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["photo_hash"][:10])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,7800,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run this trial with node caching disabled")
    for job in tasks:
        session.run(*job)


if __name__=="__main__":
    main()
