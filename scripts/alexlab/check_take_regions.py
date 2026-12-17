"""Measure where a Take Two rerun moves pixels, independent of slider files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageChops

from check_light_pixels import saved


def changes(a,b,region):
    # Work in the stored sRGB code values, without subtracting unsigned integers.
    if a.size!=b.size or a.mode!=b.mode or a.mode!="RGB":
        raise ValueError("Check equal RGB images")
    diff=np.asarray(ImageChops.difference(a,b))
    if region.shape!=diff.shape[:2] or region.dtype!=np.bool_ or not region.any():
        raise ValueError("Check selection shape and contents")
    values=diff[region]
    return {"pixels":len(values),"mae":round(float(values.mean()),4),
            "large":round(100*float((values.max(axis=1)>32).mean()),4)}


def zones(selected):
    from torch import from_numpy
    import torch.nn.functional as F
    if selected.dtype!=np.bool_ or selected.ndim!=2:
        raise ValueError("Check binary mask")
    border=F.max_pool2d(from_numpy(selected)[None].float(),9,1,4)[0].bool().numpy()
    return {"selected":selected,"four_cell_rim":border & ~selected,"rest":~border}


def measure(core,replay):
    import torch
    import importlib.util
    path=Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_regions/__init__.py"
    spec=importlib.util.spec_from_file_location("areas",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    names=("marked","skip","unmarked")
    def documents(suffix):
        return {k:json.loads((replay/(k+suffix)).read_text()) for k in names}
    api=documents(".api.json")
    results=documents(".run.json")
    for k,target in (("skip","739"),("unmarked","200")):
        if api[k].keys()!=api["marked"].keys() or {
                j for j,node in api["marked"].items() if api[k][j]!=node}!={target}:
            raise ValueError("Unexpected change in workflow")
    def load_ref(name):
        fields=api[name]["200"]["inputs"]
        filename=fields["image"].removesuffix(" [input]")
        start=(core/"input").resolve(strict=True)
        p=start/filename
        if p.name!=filename or p.is_symlink() or not p.resolve(strict=True).is_relative_to(start):
            raise ValueError("Invalid source")
        im=Image.open(p)
        w,h=im.size
        x,y,dx,dy=[round(fields["crop_"+axis]*n) for axis,n in zip("xywh",(w,h,w,h))]
        if not (dx*5==dy*4 and 0<=x<x+dx<=w and 0<=y<y+dy<=h):
            raise ValueError("Invalid crop")
        return im.crop((x,y,x+dx,y+dy)).convert("RGBA")
    mark=load_ref("marked")
    original=load_ref("unmarked")
    if (mark.size!=original.size or original.getchannel("A").getextrema()!=(255,255) or
        ImageChops.difference(mark.convert("RGB"),original.convert("RGB")).getbbox()):
        raise ValueError("Expected identical crops differing only in alpha")
    painted=1-torch.from_numpy(np.array(mark.getchannel("A"))).float()[None]/255.
    active,step,keep,note=module.SceneRegions().prepare(painted,True,5,1024,1280,2)
    if not active or step!=3 or note!=results["marked"]["steps"]:
        raise ValueError("Replayed mask does not match the saved run")
    masks=zones(keep[0].numpy()==0)
    out={"selected_cells":int(masks["selected"].sum()),"pairs":{}}
    for ref,other in (("skip","marked"),("skip","unmarked")):
        a,b=results[ref],results[other]
        row={"same_scene_text":a["text"][0]==b["text"][0],
             "same_alex_text":a["text"][1]==b["text"][1]}
        for key in ("scene","portrait","light"):
            aa,bb=[saved(core,d[key],"output") for d in (a,b)]
            row[key]={}
            for location,binary in masks.items():
                pixels=Image.fromarray(binary).resize(aa.size,Image.Resampling.NEAREST)
                row[key][location]=changes(aa,bb,np.asarray(pixels))
        out["pairs"][other]=row
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core",required=True,type=Path)
    p.add_argument("--replay",required=True,type=Path)
    args=p.parse_args()
    print(json.dumps(measure(args.core,args.replay),indent=2))
