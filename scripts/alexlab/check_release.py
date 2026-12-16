"""Audit timing, changed areas and possible seams. Do not rank photographs."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from check_take import check_pixels
from measure import stages
from runner import stage_graph
from scene_release import H,W,TRIALS,cells,jobs,SCENES,VARIANTS


def area(scene,variant):
    mask=np.full((H,W),variant=="visitors",dtype=bool)
    for x,y,w,h in cells(scene,variant):
        mask[y:y+h,x:x+w]=variant!="visitors"
    return mask.repeat(8,axis=0).repeat(8,axis=1)


def regions(scene):
    # Evaluate fixed *interiors*, regardless of which region was given
    # more or fewer steps. Avoid the uncertain boundaries by two cells.
    keep=area(scene,"subject")
    move=~area(scene,"visitors")
    def core(m):
        return cv.erode(m.astype(np.uint8),np.ones((33,33),np.uint8))>0
    p=core(keep & ~move)
    v=core(move & ~keep)
    o=core(~(keep|move))
    if min(map(np.sum,(p,v,o)))<2048:
        raise ValueError("Check evaluation regions")
    return dict(subject=p,visitors=v,rest=o)


def margins(grey,selection):
    """Measure a possible linear jump at the joins, in output grey levels.

    Grey-level steps across a mask edge can be legitimate architecture.
    Compare with adjacent parallel edges and the same lines in the controls.
    """
    inside=[]
    outside=[]
    for image,r in ((grey,selection),(grey.T,selection.T)):
        change=np.abs(np.diff(image.astype(np.float32),axis=1))
        ys,xs=np.where(r[:,1:]!=r[:,:-1])
        valid=(xs>=16)&(xs+16<change.shape[1])
        ys,xs=ys[valid],xs[valid]
        inside.extend(change[ys,xs])
        for offset in (-16,-8,8,16):
            outside.extend(change[ys,xs+offset])
    if len(inside)<50:
        raise ValueError("No edges")
    return np.mean(inside),np.mean(outside)


def compare(case,base,masks,scene):
    rgb=cv.resize(case,(W,H),interpolation=cv.INTER_AREA)
    levels={}
    for key,other in base.items():
        small=cv.resize(other,(W,H),interpolation=cv.INTER_AREA)
        diff=cv.absdiff(rgb,small)
        for tag,mask in masks.items():
            levels[f"{tag}_{key}"]=float(diff[mask[::8,::8]].mean())
    grey=cv.cvtColor(case,cv.COLOR_RGB2GRAY)
    for name in ("subject","visitors","margin"):
        anchor,sides=margins(grey,area(scene,name))
        levels[f"{name}_edge"]=anchor
        levels[f"{name}_adjacent"]=sides
    return {k:round(float(v),4) for k,v in levels.items()}


def audit(root,lab,batch):
    records={}
    for file,r in stages(lab,batch):
        records.setdefault(r["case"],{})[r["stage"]]=file
    expected=list(jobs(root,batch))
    if {r[0] for r in expected}!=set(records):
        raise ValueError("Incomplete trial")
    versions={}
    for case,g,outputs,p in expected:
        folder=lab/batch/case
        graph,_=stage_graph(g,f"{lab.name}/{batch}/{case}",outputs)
        meta=json.loads((folder/"result.json").read_text())
        if (p!=meta["params"] or set(records[case])!=set(outputs) or
                graph!=json.loads((folder/"prompt.json").read_text())):
            raise ValueError("Check workflow or input hashes")
        versions[(p["scene"],p["variant"])]=(records[case],meta)
    def rgb(path):
        with Image.open(path) as im:
            if im.mode!="RGB" or im.format!="PNG":
                raise ValueError("Expected RGB PNG")
            return np.array(im)
    for s in SCENES:
        masks=regions(s)
        base={v:rgb(versions[(s,v)][0]["scene"]) for v in ("close","free","split")}
        for v in VARIANTS:
            files,meta=versions[(s,v)]
            img=rgb(files["scene"])
            if img.shape!=(8*H,8*W,3):
                raise ValueError("Different native grid")
            check_pixels(img,img,rgb(files["post"]))
            yield dict(batch=batch,scene=s,variant=v,case=meta["case"],seconds=meta["seconds"],
                       **compare(img,base,masks,s))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--batch",required=True,choices=TRIALS)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=list(audit(args.root,args.lab,args.batch))
    with args.out.open("x") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"verified pairs of native and post")
