"""Matched scene, ground-lighting and portrait trials in the One Take graph.

These are alternate graphs, not settings changes to the saved workflows.
Use the same reference crop and portrait paths as the browser export.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from one_trial import plan
from prepare_depth import SCENES
from recipes import VISION_BRIEF
from runner import Session, check_name, prune, sha
from scene_pairs import SEEDS

# In the plaza source the ground between the shoes is lit. The dark edge
# goes from the right shoe UP and LEFT towards the railing, opposite to
# the most frequent direction in the two fresh RZ seeds.
LIGHT={
    "course":" The two short leg shadows point up and left from her shoes toward the "
             "base of the railing. Warm tile between her shoes remains in the sun.",
    "tone":" Sunlight and light from the sky both reach the ground. On the shaded "
           "parts of the floor the pale pink tile and its small marks are easy to see.",
    "both":" The two short leg shadows point up and left from her shoes toward the "
           "base of the railing. Pale pink paving remains visible in the shade.",
}
MODES={
    "ground":("scene","colour","half","break3","alex","direction"),
    "wording":("first","last","early_tone","late_tone","joint","joint_tone"),
    "weight":("weak","alex","strong"),
    "expression":("alex","smile","angle"),
    "release":("image_only","one","split_one","two","split_two","alex"),
}
BATCH={"UE":"ground","UL":"wording","UR":"weight","UV":"expression","UT":"release"}
SINGLE=("ground","wording","release")
PLAIN=("scene","colour","half","break3")
GAIN={"weak":.5,"strong":1.5}
# Left and right name the direction of the nose in the portrait file.
# These are alternative portraits with different backgrounds and clothes too.
ANGLE={"stairs":"right","plaza":"left","beach":"left"}
OUTPUTS={"scene":["60",0],"post":["62",0]}


def cases(suite):
    if suite not in MODES:
        raise ValueError("Check suite")
    for place in (("plaza",) if suite in SINGLE else SCENES):
        for seed in (SEEDS if suite in SINGLE else SEEDS[1:]):
            for tag in MODES[suite]:
                yield place,seed,tag


def change(base,scene,seed,suite,mode):
    if (scene,seed,mode) not in set(cases(suite)):
        raise ValueError("Check experimental condition")
    g=deepcopy(base)
    if (g["2"]["inputs"]["request"]!="" or g["3"]["inputs"]["reference_steps"]!=3
        or g["42"]["inputs"]["strength_model"]!=1.
        or g["25"]["inputs"]["image"]!="persona_front_neutral.png"
        or g["18"]["inputs"]["strength"]!=1.
        or g["34"]["inputs"]["prompt"]!=["2",1] or g["30"]["inputs"]["prompt"]!=["2",0]):
        raise ValueError("Use the original blank One Take export")
    g["5"]["inputs"]["value"]=seed
    tail="36"
    if mode in ("scene","colour","half"):
        tail="50"
        if mode=="colour":
            g["50"]["inputs"]["model"]=["10",0]
        if mode=="half":
            g["18"]["inputs"]["strength"]=.5
    elif mode=="break3":
        # Identical depth model, text and conditioning on both sides.
        for k in ("model","positive","negative"):
            g["36"]["inputs"][k]=g["721"]["inputs"][k].copy()
    elif mode in ("first","last","direction","early_tone","late_tone","joint","joint_tone"):
        part=("tone" if mode.endswith("_tone") else "both" if mode=="joint" else "course")
        if mode not in ("last","late_tone"):
            g["30"]["inputs"]["prompt"]=VISION_BRIEF+LIGHT[part]
        if mode not in ("first","early_tone"):
            from bridge_trial import JOINT
            g["34"]["inputs"]["prompt"]=JOINT+LIGHT[part]
    elif suite=="release":
        # Preserve the three-step opening and identical portrait from step 4.
        # Re-using the same sampler start and stop avoids a new noise draw.
        if mode=="image_only":
            g["721"]["inputs"]["model"]=["10",0]
        elif mode!="alex":
            at={"one":1,"split_one":1,"two":2,"split_two":2}[mode]
            g["731"]=deepcopy(g["721"])
            g["731"]["inputs"]["end_at_step"]=at
            rest=g["721"]["inputs"]
            rest.update(start_at_step=at,latent_image=["731",0],add_noise="disable")
            if not mode.startswith("split_"):
                rest["model"]=["10",0]
    elif mode in GAIN:
        g["42"]["inputs"]["strength_model"]=GAIN[mode]
    elif mode in ("smile","angle"):
        stem="front_smile" if mode=="smile" else "three_quarter_"+ANGLE[scene]
        g["25"]["inputs"]["image"]="persona_"+stem+".png"
    elif mode!="alex":
        raise ValueError("Missing intervention")
    g["37"]["inputs"]["samples"]=[tail,0]
    return prune(g,["62"])


def jobs(root,lab,suite):
    base={p["scene"]:(g,p) for _,g,_,p in plan(root,lab)
          if p["scene"] in SCENES and p["variant"]=="blank"}
    for scene,seed,mode in cases(suite):
        orig,source=base[scene]
        g=change(orig,scene,seed,suite,mode)
        portrait_hash=None
        if "25" in g:
            path=root/"input"/g["25"]["inputs"]["image"]
            if path.is_symlink() or not path.is_file():
                raise FileNotFoundError("Check the selected Alex portrait")
            portrait_hash=sha(path)
        fields=dict(scene=scene,seed=seed,variant=mode,suite="plaza_"+suite,
                    photo_hash=source["photo_hash"],portrait_sha256=portrait_hash,
                    export_sha256=source["export_sha256"],width=1088)
        yield f"{scene}-{seed}-{mode}",g,OUTPUTS.copy(),fields


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",choices=BATCH,required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    study=list(jobs(args.root,lab,BATCH[args.batch]))
    if len(study)!=18 or len({o[0] for o in study})!=18:
        raise ValueError("Check the list of conditions")
    if args.dry_run:
        for name,_,_,params in study:
            print(name,params["suite"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for row in study:
        session.run(*row)


if __name__=="__main__":
    main()
