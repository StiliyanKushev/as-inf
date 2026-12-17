"""New Krea scenes to validate an eyewear check. Label only the generated images."""
from __future__ import annotations

import argparse
from pathlib import Path

from runner import Session,prune
from light_replay import WRITTEN
from take_two import graph

# Use the bookshop failure for development, keeping two distinct scenes for inspection.
LOCATIONS={
    "shop":WRITTEN,
    "cart":"An ordinary phone photo of an adult woman in a grey raincoat and jeans "
           "in the queue at a food cart in a park, looking up to her left to read the "
           "price board. Trees behind her. Overcast late afternoon. Framed from the knees up.",
    "seat":"An ordinary phone photo of an adult woman in a navy sweatshirt and tan trousers "
           "next to the window on a red bus. She turns to the camera with a faint smile. "
           "Midday sun through the window lights one cheek. A close waist-up view."
}
LENSES={"open":"","clear":"She wears clear eyeglasses with a thin dark frame.",
        "dark":"She wears dark sunglasses."}
SEEDS=(27012026,13042024)


def plan():
    for scene,description in LOCATIONS.items():
        for seed in SEEDS:
            for variant,edit in LENSES.items():
                request=(description+" "+edit).strip()
                g=graph(comparer=False,request=request,seed=seed)
                g["227"]["inputs"]["samples"]=["225",0]
                g["220"]["inputs"]["text"]=request
                g=prune(g,["100"])
                opts=dict(scene=scene,seed=seed,variant=variant,request=request,
                          suite="eyewear_check",width=1024)
                yield f"{scene}-{seed}-{variant}",g,{"scene":["100",0]},opts


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",required=True,type=Path)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    cases=list(plan())
    if len(cases)!=18 or len({i[0] for i in cases})!=18:
        raise ValueError("Check count")
    if args.dry_run:
        for name,_,_,params in cases:
            print(name,params["suite"])
    else:
        s=Session(args.base_url,lab.parent,lab.name,"EY",18,5200,cooldown=args.cooldown)
        if "--cache-none" not in s.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run the research instance with --cache-none")
        for item in cases:
            s.run(*item)
