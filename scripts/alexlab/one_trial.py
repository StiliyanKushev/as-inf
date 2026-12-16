"""Run the browser-exported One Take workflow locally under the study cap."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

import one_take
from edit_target import REQUEST
from experiment import SCENES
from recipes import camera_words
from runner import Session,check_name,sha
from scene_pairs import SEEDS
from take_trial import CROPS

MODES=("disabled","blank","edit")
SEED=13042024


def checked_export(data,scene):
    got=deepcopy(data)
    expected=one_take.graph(image=SCENES.get(scene,one_take.EMPTY))
    for n in got.values():
        n.pop("_meta",None)
    view=got["66"]["inputs"].pop("rgthree_comparer",None)
    if view and ([x.get("name") for x in view["images"]]!=["A","B"] or
                 any(x.get("url") for x in view["images"])):
        raise ValueError("Use a fresh comparison widget")
    crop=got["1"]["inputs"]
    for k in CROPS:
        if type(crop[k]) not in (int,float) or not 0<=crop[k]<=1:
            raise ValueError("Invalid reference crop")
        expected["1"]["inputs"][k]=crop[k]
    if any(crop[k]<=0 or crop[k]+crop[p]>1.000001
           for k,p in (("crop_w","crop_x"),("crop_h","crop_y"))):
        raise ValueError("Reference crop is out of bounds")
    if expected!=got:
        bad=sorted(k for k in set(expected)|set(got) if expected.get(k)!=got.get(k))
        raise ValueError(f"Check browser against generator at {bad}")
    return got


def plan(root,lab):
    for scene in (*SCENES,"generic"):
        exported=lab/"meta"/f"export-one-{scene}.json"
        data=json.loads(exported.read_text())
        g=checked_export(data,scene)
        ref=root/"input"/g["1"]["inputs"]["image"]
        portrait=root/"input"/g["25"]["inputs"]["image"]
        if not portrait.is_file() or portrait.is_symlink() or (
                scene!="generic" and (not ref.is_file() or ref.is_symlink())):
            raise FileNotFoundError("Check local input files before running the browser trial")
        for mode in MODES:
            job=deepcopy(g)
            job["4"]["inputs"]["value"]=mode!="disabled"
            job["5"]["inputs"]["value"]=SEED
            if mode=="edit":
                job["2"]["inputs"]["request"]=REQUEST[scene]
            label="bakery" if scene=="generic" else scene
            name=f"{label}-{SEED}-{mode}"
            stages={"scene":["60",0],"post":["62",0]}
            if scene!="generic":
                stages["source"]=["14",0]
                stages["depth"]=["16",0]
            args=dict(scene=label,seed=SEED,variant=mode,suite="one_take",
                      source_scene=scene,portrait_sha256=sha(portrait) if mode!="disabled" else None,
                      photo_hash=sha(ref) if scene!="generic" else None,export_sha256=sha(exported),
                      request=job["2"]["inputs"]["request"],width=1088)
            yield name,job,stages,args


def selfies(root,lab,use_alex):
    exported=lab/"meta"/"export-one-generic.json"
    g=checked_export(json.loads(exported.read_text()),"generic")
    portrait=root/"input"/g["25"]["inputs"]["image"]
    if not portrait.is_file() or portrait.is_symlink():
        raise FileNotFoundError("Check local synthetic portrait")
    for seed in SEEDS:
        for variant,words in camera_words("bakery"):
            job=deepcopy(g)
            job["4"]["inputs"]["value"]=use_alex
            job["5"]["inputs"]["value"]=seed
            job["2"]["inputs"]["request"]=words
            name=f"bakery-{seed}-{variant}"
            args=dict(scene="bakery",seed=seed,variant=variant,suite="one_selfie",width=1088,
                      source_scene="generic",portrait_sha256=sha(portrait) if use_alex else None,
                      export_sha256=sha(exported),request=words)
            yield name,job,{"scene":["60",0],"post":["62",0]},args


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=["replay","selfie","control"],default="replay")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    limit=12 if args.suite=="replay" else 18
    jobs=list(plan(args.root,lab) if limit==12 else selfies(args.root,lab,args.suite=="selfie"))
    if len(jobs)!=limit or len({j[0] for j in jobs})!=limit:
        raise ValueError("Check browser batch")
    if args.dry_run:
        for name,_,stages,p in jobs:
            print(name,len(stages),p["source_scene"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,limit,5100,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for job in jobs:
        session.run(*job)


if __name__=="__main__":
    main()
