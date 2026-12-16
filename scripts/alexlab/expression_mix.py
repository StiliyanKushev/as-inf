"""Interpolate two Klein predictions while editing the same Krea frame.

One branch repeats the gentle smile. The other adds a cue about visibility
of teeth. Both branches use the *same* two reference latents and start at
the same x_t on every Euler step. The ordinary CFG scale is one. The new
weight is on a difference of denoiser outputs, never on decoded pixels.
"""
from __future__ import annotations

import argparse
import copy
from pathlib import Path

from finish_cues import GESTURE, jobs as cue_jobs
from recipes import node
from runner import Session, check_name, prune, stage_graph

# Preserve word order through the common prefix. Keep the final prompt of
# each control on file, including the text that appears in both branches.
WORDS={
    "barely":"Her lips are just barely apart, the very edge of her front teeth visible.",
    "sliver":"A sliver of white shows at the centre of her almost closed lips.",
    "relaxed":"Her eyes and cheeks relax. Her upper teeth just peek through.",
    "parted":"Her lips part a little in the middle.",
}
SCALES={"zero":0., "quarter":.25, "half":.5, "high":.75, "all":1.}


def guidance(original, variant):
    """Preserve the scene, portrait, sampling path, seed, and final editor."""
    g=copy.deepcopy(original)
    if g["34"]["class_type"]!="CFGGuider" or g["34"]["inputs"]!={
            "model":["10",0],"positive":["108",0],"negative":["109",0],"cfg":1.}:
        raise ValueError("Check original CFG")
    prompt=g["232"]["inputs"]["value"]
    if not prompt.endswith(" Keep her gentle smile."):
        raise ValueError("Missing smile instruction")
    if variant in WORDS:
        g["232"]["inputs"]["value"]=prompt+" "+WORDS[variant]
        return g
    if variant not in SCALES:
        raise ValueError("Unknown mix")
    g["871"]=node("CLIPTextEncode",clip=["11",0],text=prompt+" "+GESTURE["sunset"])
    g["872"]=node("ReferenceLatent",conditioning=["871",0],latent=["102",0])
    g["873"]=node("ReferenceLatent",conditioning=["872",0],latent=["107",0])
    g["34"]=node("DualCFGGuider",model=["10",0],cond1=["873",0],cond2=["108",0],
                 negative=["109",0],cfg_conds=SCALES[variant],
                 cfg_cond2_negative=1.,style="regular")
    return g


def jobs(lab, root):
    for _,g,stages,params,extra in cue_jobs(lab,root,"WQE"):
        if (params["scene"],params["variant"])!=("sunset","plain"):
            continue
        for variant in (*SCALES,*WORDS):
            graph=prune(guidance(g,variant),[*extra,*(n for n,_ in stages.values())])
            seed=params["seed"]
            record=dict(params,suite="expression_mix",variant=variant,weight=SCALES.get(variant),
                        main_prompt=graph["232"]["inputs"]["value"],
                        second_prompt=graph["871"]["inputs"]["text"] if "871" in graph else None)
            yield f"sunset-{seed}-{variant}",graph,stages,record,extra


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=["WQM"])
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(lab,args.root))
    if len({x[0] for x in tasks})!=18 or len(tasks)!=18:
        p.error("Missing pairs")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["weight"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run this trial with node caching disabled")
    for task in tasks:
        session.run(*task)


if __name__=="__main__":
    main()
