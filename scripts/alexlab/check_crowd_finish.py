"""Audit the two native Alex Light combinations and the posted copies."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from check_release import regions
from check_take import check_pixels
from crowd_finish import PLAN, jobs as crowd
from crowd_eyewear import BATCH, jobs as eyewear
from measure import read, stages
from runner import stage_graph


def pixels(images,scene):
    values={}
    crowd=regions(scene)["visitors"]
    for tag,native,post,mask in (("klein","portrait","off","outline"),
                                 ("light","final","post","mask")):
        m=images[mask]
        row=check_pixels(images["scene"],images[native],images[post],m)
        if m.shape[:2]!=crowd.shape:
            raise ValueError("Check region shape")
        values[tag+"_edited"]=row["changed_native"]
        values[tag+"_protected"]=row["protected_pct"]
        values[tag+"_visitor_mask"]=int(np.count_nonzero(m[:,:,0][crowd]))
        values[tag+"_visitor_changed"]=int(np.any(
            images["scene"][crowd]!=images[native][crowd],axis=1).sum())
    return values


def audit(lab,root,batch):
    records=defaultdict(dict)
    for path,meta in stages(lab,batch):
        records[meta["case"]][meta["stage"]]=path
    jobs,count=(eyewear,16) if batch==BATCH else (crowd,12)
    plan=list(jobs(lab,root,batch))
    if len(plan)!=count or set(records)!={r[0] for r in plan}:
        raise ValueError("Check trial inventory")
    for case,g,expected,params,extra in plan:
        folder=lab/batch/case
        record=json.loads((folder/"result.json").read_text())
        actual,_=stage_graph(g,f"{lab.name}/{batch}/{case}",expected,extra)
        if (record["case"]!=case or set(records[case])!=set(expected)
                or params!=record["params"] or
                actual!=json.loads((folder/"prompt.json").read_text())):
            raise ValueError("Check source, workflow and stages")
        prompt,=record["text"]["321"]
        if not prompt.strip() or (g["232"]["class_type"]=="PrimitiveStringMultiline" and
                prompt!=g["232"]["inputs"]["value"]):
            raise ValueError("Wrong identity prompt")
        images={k:read(p) for k,p in records[case].items()}
        if not np.array_equal(images["scene"],read(root/"input"/g["100"]["inputs"]["image"])):
            raise ValueError("Source frame changed")
        yield dict(batch=batch,case=case,scene=params["scene"],variant=params["variant"],
                   seconds=record["seconds"],prompt=prompt,**pixels(images,params["scene"]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--batch",required=True,choices=(*PLAN,BATCH))
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=list(audit(args.lab,args.root,args.batch))
    with args.out.open("x") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(2*len(rows),"native masks and corresponding posts verified")
