"""Private browser exports for Alex Shade. No personal sources are committed."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from PIL import Image

from light_replay import report, SHOT, source_name, study_crop
from plaza_timing import FIXED
from runner import graph_from_ui,save_json,sha
from shade_ui import extend,graph,workflow,WORKFLOW
from take_replay import build, MARKS

CASES=("take","alone","empty","plaza","stairs","marked","beach","edit","follow",
       "sunset","leaves","sofa")


def prepare(name,core,lab,mask=None):
    if name not in CASES:
        raise ValueError("Check replay name")
    if name in SHOT:
        photo=source_name(name)
        cam=report(lab,"WJ",name,SHOT[name])
        path=core/"input"/photo
        if path.is_symlink() or sha(path)!=cam["params"]["photo_hash"]:
            raise ValueError("Different input file for "+name)
        with Image.open(path) as im:
            box=study_crop(*im.size,.832 if name=="sofa" else 1)
        g=graph(image=photo)
        g["200"]["inputs"].update(box)
        return g
    if mask and name not in MARKS:
        raise ValueError("Select the masked case for a painted photo")
    edit=name in ("edit","follow")
    g=build("plaza" if edit else name,core,mask)
    src=g["200"]["inputs"]
    if name not in ("take","alone","empty"):
        with Image.open(core/"input"/src["image"].removesuffix(" [input]")) as im:
            src.update(study_crop(*im.size))
    if edit:
        g["202"]["inputs"].update(mode="manual",request=FIXED["remove"])
    return extend(g,last_edit=name=="edit",amount=0. if name=="empty" else .8)


def export(name,core,lab,out,mask=None):
    g=prepare(name,core,lab,mask)
    ui=workflow(g)
    if graph_from_ui(ui)!=g:
        raise ValueError("Check graph export")
    if name=="take" and json.loads((core/"user/default/workflows"/WORKFLOW).read_text())!=ui:
        raise ValueError("Installed workflow differs from builder")
    outputs=[(out/(name+".json"),ui),(out/(name+".api.json"),g)]
    if any(p.exists() or p.is_symlink() for p,_ in outputs):
        raise FileExistsError(name)
    for path,body in outputs:
        save_json(path,body)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--mask")
    p.add_argument("--case",nargs="+",choices=CASES,required=True)
    args=p.parse_args()
    for name in args.case:
        export(name,args.core,args.lab,args.out,args.mask)
