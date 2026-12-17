"""Trace identity drift across the *generated* subject in second takes.

Compare only the fictional Alex character to the six persona candidates held
out from all inputs and training. Never use any original inspiration pixels.
Differences on the same features with the same crop and alignment are our
check against a face detector that changes its mind between two close inputs.
The raw numbers are similarities in a particular representation, with no
pass threshold. User judgements are separate. No embeddings are exported.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import Portrait, ROOT, comparable_faces, read, stages

VIEWS = ("scene","identity","texture","off","final","post")
BATCHES = ("WP", "WJ", "WG", "WL", "WZ", "WZR", "WZS",
           "WTH", "WTO", "WTN", "WTI", "WTR", "WQ", "WQE", "WQS", "WQM",
           "WZP", "WZN", "WZM", "MHR", "MHX", "MHN", "MHS", "MGL", "XP", "XPC")


def on_grid(box, original, target):
    """Rescale all five landmarks and the box, preserving the confidence."""
    if abs(target[1]/target[0] - original[1]/original[0]) > 1e-5:
        raise ValueError("Check geometry before comparing stages")
    out = np.asarray(box, np.float32).copy()
    out[:14:2] *= target[1]/original[1]
    out[1:14:2] *= target[0]/original[0]
    return out


def describe(p, image, box):
    feature = p.rec.feature(p.rec.alignCrop(image,box)).flatten().copy()
    norm = float(np.linalg.norm(feature))
    if not norm or not np.isfinite(norm):
        raise ValueError("Invalid feature vector")
    feature /= norm
    front = p.refs["front_neutral"]
    reserve = float(np.median([feature @ f for f in p.reserve]))
    return dict(front=round(float(feature @ front),5), reserve=round(reserve,5))


def audit(p, batch, case, files):
    if any(v not in files for v in VIEWS):
        raise ValueError(f"{batch}/{case} lacks a stage")
    images = {v:read(files[v]) for v in VIEWS}
    boxes = {v:p.prominent(x) for v,x in images.items()}
    multi = any(comparable_faces(x) != 1 for x in boxes.values())
    if not multi:
        ref=images["identity"].shape[:2]
        locked={v:on_grid(boxes["identity"][0],ref,x.shape[:2]) for v,x in images.items()}
    for name in VIEWS:
        row=dict(batch=batch,case=case,stage=name,subjects=comparable_faces(boxes[name]))
        # Exclude the whole series if one frame is ambiguous.
        if not multi:
            box=boxes[name][0]
            ratio=np.linalg.norm(box[4:8]-locked[name][4:8])/max(1.,box[2])
            row.update(rect=",".join(map(str,np.rint(box[:4]).astype(int))),
                       eye_change=round(float(ratio),5))
            for prefix,x in (("free",box),("fixed",locked[name])):
                for k,v in describe(p,images[name],x).items():
                    row[prefix+"_"+k]=v
        yield row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+",choices=BATCHES)
    parser.add_argument("--reserve",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    p=Portrait(args.lab/"tools",ROOT/"assets/persona_refs",args.reserve)
    output=[]
    for batch in args.batches:
        cases=defaultdict(dict)
        for path,meta in stages(args.lab,batch):
            if meta["stage"] in VIEWS:
                cases[meta["case"]][meta["stage"]]=path
        for case,files in cases.items():
            output.extend(audit(p,batch,case,files))
    fields=list(dict.fromkeys(k for row in output for k in row))
    with args.out.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows(output)
    print(len(output),"stages,",sum("rect" in row for row in output),"with an unambiguous lead subject")


if __name__=="__main__":
    main()
