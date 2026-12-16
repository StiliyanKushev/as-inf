"""Give the aligned edit and the portrait adapter different parts of ONE render.

The first steps reproduce the New Take opening. Only the remaining steps can
see the portrait. The same seed, Euler schedule, model weights, latent and
decoder are used in each pair. The text-only tail is the control for the new
identity patch. No geometry model, splice, repaint or second decode.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from bridge_trial import JOINT, LATE, apply_portrait
from experiment import SCENES as PHOTOS
from latent_trial import PORTRAIT
from prepare_depth import FIXED, SCENES
from recipes import ADJACENT, NEXT, VISION_BRIEF, asset, node
from reid_trial import NODE_BLOB
from runner import Session, check_name, prune, sha, stage_graph
from take_ui import initial

VARIANTS = tuple(f"{name}{cut}" for cut in (4,5) for name in ("text","alex","pair"))
SOURCES = ("written", "short", "describe")


def route(g, branch, line):
    """Reuse the two-image adapter without duplicating any upstream nodes."""
    if branch=="text":
        return
    if branch not in ("alex","pair"):
        raise ValueError("Check portrait branch")
    data={}
    inputs=apply_portrait(data,["210",0],line,branch=="pair")
    # bridge_trial references the controls from the older graph by number.
    remap={"1":"200","11":"211","12":"212"}
    if data.keys() & g.keys() or data.keys() & remap.keys():
        raise ValueError("Adapter node collision")
    for item in data.values():
        for v in item["inputs"].values():
            if isinstance(v,list) and v[0] in remap:
                v[0]=remap[v[0]]
    g.update(data)
    g["224"]["inputs"].update(inputs)


def graph(image, seed, cut, branch, *, words=None, mode="manual",
          late=None, encoder="krea_text", width=1024, portrait=PORTRAIT):
    if encoder not in ("krea_text","krea_text_bf16"):
        raise ValueError("Check text encoder")
    if mode=="manual" and not words:
        raise ValueError("Missing manual scene instruction")
    g=initial(image,seed=seed,steps=cut,width=width,request=words or "",mode=mode)
    g["211"]["inputs"]["clip_name"]=asset(encoder)
    # This input only exists on the historical experimental fork. The
    # position here is always aligned. Remove it for the original plugin.
    del g["217"]["inputs"]["ref_blend_width"]
    if late is None:
        late=JOINT if branch=="pair" else LATE
    route(g,branch,late)
    if branch!="text":
        g["25"]["inputs"]["image"]=portrait
    g["227"]["inputs"]["samples"]=["224",0]
    g["229"]=node("ImageScale",image=["100",0],width=1080,height=1350,
                  upscale_method="lanczos",crop="disabled")
    return prune(g,["100","229"])


def make(scene, label, seed=FIXED, suite="written", encoder="krea_text", width=1024):
    if scene not in SCENES or label not in VARIANTS or suite not in SOURCES:
        raise ValueError("Unknown combination")
    branch=label[:-1]
    words={"written":ADJACENT[scene]+NEXT,"short":VISION_BRIEF,"describe":""}[suite]
    late=None
    if suite=="written":
        late=("Show the adult woman from Picture 1 in this scene. "+words)
    return graph(PHOTOS[scene],seed,int(label[-1]),branch,words=words,late=late,
                 mode="new take" if suite=="describe" else "manual",encoder=encoder,width=width)


def jobs(root, suite, seed, encoder, width):
    portrait=root/"input"/PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        raise ValueError("Check the original synthetic portrait")
    for scene in SCENES:
        photo=root/"input"/PHOTOS[scene]
        if photo.is_symlink() or not photo.is_file():
            raise ValueError("Check scene")
        for label in VARIANTS:
            g=make(scene,label,seed,suite,encoder,width)
            name=f"{scene}-{seed}-{label}"
            stages={"scene":["100",0],"post":["229",0]}
            params=dict(scene=scene,seed=seed,variant=label,suite=f"aligned_{suite}",
                        encoder=encoder,width=width,scene_steps=int(label[-1]),
                        portrait_sha256=sha(portrait) if "25" in g else None,
                        photo_hash=sha(photo),node_blob=NODE_BLOB if "25" in g else None)
            yield name,g,stages,params


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=SOURCES,default="written")
    parser.add_argument("--encoder",choices=("krea_text","krea_text_bf16"),default="krea_text")
    parser.add_argument("--seed",type=int,default=FIXED)
    parser.add_argument("--width",type=int,choices=(1024,1088),default=1024)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if not 0<=args.seed<2**64 or (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch and a valid seed")
    tasks=list(jobs(args.root,args.suite,args.seed,args.encoder,args.width))
    if len(tasks)!=18 or len({job[0] for job in tasks})!=18:
        raise ValueError("Unexpected job count")
    if args.dry_run:
        for name,g,stages,p in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api),p["scene_steps"],"25" in api)
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,6200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Compare the patches with node caching disabled")
    for job in tasks:
        session.run(*job)


if __name__=="__main__":
    main()
