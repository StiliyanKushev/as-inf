"""Paired colour controls on fixed scene and identity outputs, without new sampling.

Use a separate ComfyUI session in CPU mode. Every trial starts at the same saved
8-bit PNG. The reference is the cropped inspiration saved during batch A.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from experiment import SEEDS, SCENES
from recipes import node
from runner import Session, sha, stage_graph
from stage_inputs import reuse

GRADE_REVISION = "9ef7f1cd747f542d4201297ef86d43e79493bad8"
TREATMENTS = ("neutral", "sat120", "lab35", "cg35", "palette", "cg100")


def graph(base, ref, variant):
    g = {
        "10":node("LoadImage",image=base),
        "11":node("LoadImage",image=ref),
    }
    out=["10",0]
    if variant=="sat120":
        g["30"]=node("ASInfSaturationAdjust",image=out,enabled=True,saturation=1.2)
        out=["30",0]
    elif variant=="lab35":
        g["30"]=node("ColorTransfer",image_target=out,image_ref=["11",0],method="reinhard_lab",
                     source_stats="per_frame",strength=.35)
        out=["30",0]
    elif variant in ("palette","cg35","cg100"):
        colour_only=variant=="palette"
        g["30"]=node("ChromaGradeColorMatch",TARGET_IMAGE=out,COLOR_REFERENCE=["11",0],
                     mode="quality", strength=.35 if variant=="cg35" else 1.,
                     white_balance=0. if colour_only else 1.,
                     tonal_transfer=0. if colour_only else 1., palette_transfer=1.,
                     skin_protection=.5,detail_preservation=.5,saturation=1.)
        out=["30",0]
    elif variant!="neutral":
        raise KeyError(variant)
    return g, {"final":out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18321")
    parser.add_argument("--batch", required=True)
    parser.add_argument("--scenes", choices=list(SCENES), nargs="+", default=list(SCENES))
    parser.add_argument("--only", choices=TREATMENTS, nargs="+", default=TREATMENTS)
    parser.add_argument("--seed", type=int, default=SEEDS[0])
    parser.add_argument("--stage", choices=("final","scene"), default="final")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    cases=[]
    if args.batch in ("J2","JA","J5","A"):
        parser.error("Choose a separate output batch")
    for scene in args.scenes:
        staircase = scene=="stairs"
        batch = "JA" if staircase else "J5"
        variation = f"step{4 if staircase else 5}_short_z33"
        path = reuse(args.root,batch,scene,args.seed,variation,args.stage,lab=lab)
        original = reuse(args.root,"A",scene,SEEDS[0],"control","source",lab=lab)
        for key in args.only:
            g,stages=graph(path.name,original.name,key)
            params=dict(suite="colour",scene=scene,variant=key,seed=args.seed,
                        origin=f"{batch}/{scene}-{args.seed}-{variation}",
                        input_stage=args.stage, node_revision=GRADE_REVISION,
                        images={p.name:sha(p) for p in (path,original)})
            cases.append((f"{scene}-{args.seed}-{key}",g,stages,params))
    if len(cases)!=len({p[0] for p in cases}) or not 1<=len(cases)<=18:
        parser.error("Empty, duplicate or oversized batch")
    if args.dry_run:
        for name,g,stages,_ in cases:
            print(name,len(stage_graph(g,name,stages)[0]))
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
