"""Verify every pasted eye patch, including skipped and resize-only cases."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import cv2 as cv
import numpy as np

from gaze_post import jobs, PLAN
from gaze_trial import INPUTS
from measure import read, stages
from runner import stage_graph


def pixels(source,post,mask,crop):
    if (source.shape!=(1350,1080,3) or source.shape!=post.shape
            or source.shape!=mask.shape or not np.all(mask==mask[:,:,:1])):
        raise ValueError("Check images and mask")
    x,y,a=crop
    m=mask[:,:,0]>0
    if np.count_nonzero(m)!=np.count_nonzero(m[y:y+a,x:x+a]):
        raise ValueError("Mask outside original crop")
    delta=cv.absdiff(source,post).max(axis=-1)
    if np.any(delta[~m]):
        raise ValueError("Pixel changed outside eye mask")
    return dict(selected=int(m.sum()),changed=int((delta>0).sum()),
                changed32=int((delta>32).sum()),peak=int(delta.max()))


def audit(lab,root,batch):
    records={}
    for path,meta in stages(lab,batch):
        records.setdefault(meta["case"],{})[meta["stage"]]=path
    plan=list(jobs(root,lab,batch))
    if len(plan)!=18 or set(records)!={name for name,*_ in plan}:
        raise ValueError("Check gaze post inventory")
    for name,g,outputs,p,extra in plan:
        folder=lab/batch/name
        api,_=stage_graph(g,f"{lab.name}/{batch}/{name}",outputs,extra)
        result=json.loads((folder/"result.json").read_text())
        if (result["params"]!=p or set(records[name])!=set(outputs)
                or api!=json.loads((folder/"prompt.json").read_text())):
            raise ValueError("Post differs from plan")
        original=read(lab/INPUTS[p["scene"]][0])
        source,post,mask=[read(records[name][s]) for s in ("source","post","mask")]
        if not np.array_equal(source,original):
            raise ValueError("Input changed")
        row=pixels(source,post,mask,p["crop"])
        note=result["text"]["14"][0]
        if (not row["selected"])!=note.startswith("Unchanged."):
            raise ValueError("Inconsistent guard status")
        yield dict(scene=p["scene"],variant=p["variant"],seed=p["seed"],note=note,**row)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--batch",required=True,choices=PLAN)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    cv.setNumThreads(2)
    rows=list(audit(a.lab.resolve(),a.root.resolve(),a.batch))
    with a.out.open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"posts,",sum(not r["selected"] for r in rows),"skipped")
