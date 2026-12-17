"""Audit camera styles under identical captions and ground changes in prior frames."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from camera_style import SETS, SEED, jobs
from check_ordinary import geometry
from check_take import check_pixels
from edge_width import diagnostic, summary
from measure import Locations, read, stages
from runner import stage_graph
from take_colour import describe


def changes(a,b):
    if a.shape!=b.shape or a.dtype!=np.uint8 or b.dtype!=a.dtype:
        raise ValueError("Check shape and depth")
    diff=cv.absdiff(a,b)
    return dict(mean=round(float(diff.mean()),4),
                over32=round(float((diff.max(axis=2)>32).mean()*100),3))


def arm_crossing(frame, cutoff):
    """Top of the bright arm on dark material near the left edge, KCB leaves only."""
    if frame.shape != (1280,1024,3) or frame.dtype != np.uint8 or cutoff not in (110,130):
        raise ValueError("Check leaves scan")
    values = cv.cvtColor(frame[640:1160,10:19],cv.COLOR_BGR2GRAY)
    bright, = np.nonzero(np.median(values,axis=1) > cutoff)
    if (len(bright) < 20 or len(bright) > 85 or bright[0] == 0
            or bright[-1] == len(values)-1 or np.any(np.diff(bright) != 1)):
        return ""
    return int(640 + bright[0])


def stats(frame,detector):
    edge=summary(diagnostic(frame),"both","all")
    return dict(**geometry(frame,detector),**describe(frame),
                edge_count=edge["count"],edge_cells=edge["cells"],edge_width=edge["width"])


def verify(lab,batch,detector):
    index={}
    for path,meta in stages(lab,batch):
        index.setdefault(meta["case"],{})[meta["stage"]]=path
    plan=list(jobs(lab/"local",batch))
    if len(plan)!=18 or set(index)!={t[0] for t in plan}:
        raise ValueError("Check complete batch")
    prior,label=("MR","close") if batch=="KCA" else ("WJ","written4")
    baseline={row["scene"]:p for p,row in stages(lab,prior)
              if row["stage"]=="scene" and row["variant"]==label and row["seed"]==SEED}
    if set(baseline)!=set(SETS[batch]):
        raise ValueError("Check prior frames")
    sources={}
    matched={}
    for name,g,s,params in plan:
        folder=lab/batch/name
        api,_=stage_graph(g,f"{lab.name}/{batch}/{name}",s)
        if (set(index[name])!=set(s) or json.loads((folder/"prompt.json").read_text())!=api or
                json.loads((folder/"result.json").read_text())["params"]!=params):
            raise ValueError(f"Different parameters or graph for {name}")
        scene=params["scene"]
        variant=params["variant"]
        original=read(index[name]["source"])
        if not np.array_equal(sources.setdefault(scene,original),original):
            raise ValueError("Input crop changed")
        frame=read(index[name]["scene"])
        if frame.shape!=(1280,1024,3):
            raise ValueError("Check native dimensions")
        check_pixels(frame,frame,read(index[name]["post"]))
        if variant=="base":
            # Use the newly generated reference as the within-batch baseline.
            matched[scene]=frame
            compare=read(baseline[scene])
            reference=prior+"/"+label
        else:
            compare=matched[scene]
            reference=batch+"/base"
        yield dict(batch=batch,scene=scene,variant=variant,reference=reference,
                   arm110=arm_crossing(frame,110) if scene=="leaves" else "",
                   arm130=arm_crossing(frame,130) if scene=="leaves" else "",
                   **changes(compare,frame),**stats(frame,detector))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--batch",choices=SETS,required=True)
    p.add_argument("--out",type=Path,help="Use a fresh CSV path when repeating the check")
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=list(verify(args.lab.resolve(),args.batch,Locations(args.lab/"tools")))
    fields=list(dict.fromkeys(k for row in rows for k in row))
    target=args.out or args.lab/("camera-"+args.batch+".csv")
    with target.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"cases.",sum("head_x" in r for r in rows),"with a clear lead.")
