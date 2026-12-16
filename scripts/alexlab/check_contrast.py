"""Audit small adjustments separately from redetected head masks."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import cv2 as cv
import numpy as np

from check_face_light import parse, compare
from contrast_trial import CHOICES, DONORS, STAGES
from eyewear import parser
from measure import Portrait, ROOT, comparable_faces, read, stages
from stage_faces import describe


def protected(control,changed,mask,margin,native=None):
    if control.shape!=changed.shape or control.ndim!=3 or mask.ndim!=2:
        raise ValueError("Check geometry")
    # Cover resize footprints, with Lanczos at posting size. The native
    # adjustment is checked independently, with zero margin.
    # Match fit_edit's area downsample. Nearest alone can drop single-pixel
    # islands altogether, even before a dilation. Retain all protected points.
    area=cv.resize((mask>0).astype(np.float32),(native or control.shape[:2])[::-1],
                   interpolation=cv.INTER_AREA)
    scaled=(area>0).astype(np.uint8)
    if margin:
        scaled=cv.dilate(scaled,np.ones((margin*2+1,)*2,np.uint8))
    if scaled.shape!=control.shape[:2]:
        scaled=cv.resize(scaled,control.shape[:2][::-1],interpolation=cv.INTER_NEAREST)
    d=cv.absdiff(control,changed).max(axis=2)
    outside=d[scaled==0]
    return {"moved":int(np.count_nonzero(d)),"peak":int(d.max()),
            "exterior":int(np.count_nonzero(outside)),
            "peak_exterior":int(outside.max(initial=0))}


def records(lab,batch):
    cases=defaultdict(dict)
    for path,meta in stages(lab,batch):
        cases[meta["scene"],meta["variant"]][meta["stage"]]=path
    names=sorted({s for s,v in cases})
    if len(names)!=3 or set(cases)!={(s,v) for s in names for v in CHOICES}:
        raise ValueError("Incomplete batch")
    for s in names:
        ref=cases[s,"off"]
        if not np.array_equal(read(ref["off"]),read(ref["post"])):
            raise ValueError("Control post differs from the original render")
        for key in CHOICES:
            files=cases[s,key]
            if not set(STAGES)<=set(files):
                raise ValueError("Incomplete saved images")
            for stage in ("scene","identity","off"):
                if not np.array_equal(read(files[stage]),read(ref[stage])):
                    raise ValueError("Inputs differ")
            if batch!="HK" and not np.array_equal(read(files["outline"]),read(ref["outline"])):
                raise ValueError("Head mask moved")
            yield s,key,files


def inspect(lab,reserve,batches):
    cv.setNumThreads(2)
    det=Portrait(lab/"tools",ROOT/"assets/persona_refs",reserve)
    net=parser(lab/"scratch/masks","segformer_b0")
    for b in batches:
        control={}
        for s,v,f in records(lab,b):
            raw,changed,final,post=[read(f[n]) for n in ("identity","skin","final","post")]
            mask=read(f["mask"])[:,:,0]
            if v=="off":
                heads=[det.prominent(x) for x in (raw,post)]
                if any(comparable_faces(x)!=1 for x in heads):
                    raise ValueError("Ambiguous face. Review before comparing")
                face=heads[1][0]
                control=dict(labels=parse(raw,heads[0][0],net),
                             post=post,final=final,box=face,measure=describe(det,post,face))
            if b=="HKA":
                first=read(lab/"HK"/f"{s}-27012026-{v}"/"skin_00001_.png")
                if not np.array_equal(changed,first):
                    raise ValueError("Change upstream of head mask")
            d=changed.astype(np.int16)-raw.astype(np.int16)
            if np.ptp(d,axis=2).max()!=0 or abs(d).max()>10:
                raise ValueError("Invalid change to skin or chroma")
            row=dict(batch=b,scene=s,variant=v,**compare(changed,raw,mask,control["labels"]))
            if v=="off" and (row["changed"] or row["support"]):
                raise ValueError("Control was edited")
            for key,frame,margin in (("final",final,0),("post",post,4)):
                stats=protected(control[key],frame,mask,margin,final.shape[:2])
                if b!="HK" and stats["exterior"]:
                    raise ValueError(f"{b}/{s}/{v} altered the exterior at {key}")
                row.update({key+"_"+k:x for k,x in stats.items()})
            matches=describe(det,post,control["box"])
            row.update({k+"_change":round(x-control["measure"][k],5) for k,x in matches.items()})
            yield row


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batches",nargs="+",choices=DONORS)
    p.add_argument("--reserve",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    rows=list(inspect(args.lab,args.reserve,args.batches))
    names=list(dict.fromkeys(k for row in rows for k in row))
    with args.out.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"rows")
