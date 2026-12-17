"""Try to falsify the paired identity result on synthetic Alex edits.

Compare the finished portrait with and without Z on the same generated input.
No new generation, processing of source photos, saved crops or saved embeddings.
"""
import argparse
from collections import defaultdict
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from finish_adapter import FINISH, ORIGINAL, VARIANTS
from finish_identity import EDITS, REFS
from measure import Portrait, ROOT, comparable_faces, read, stages
from stage_faces import on_grid

SETS = {"WTH": (EDITS, VARIANTS), "WTO": (ORIGINAL, VARIANTS),
        "WTI": (EDITS, REFS), "WTR": (EDITS, REFS)}
ALIGNMENTS = ("fixed","free")


def compare(before, after):
    """Compare six paired cosine similarities before aggregating or choosing a view."""
    a,b = np.asarray(before,dtype=float),np.asarray(after,dtype=float)
    if a.shape != (6,) or b.shape != a.shape or not np.isfinite([a,b]).all() or np.max(np.abs([a,b])) > 1.00001:
        raise ValueError("Check six cosine scores")
    diff=b-a
    keep=np.array([np.delete(np.arange(6),i) for i in range(6)])
    without = np.median(b[keep],axis=1)-np.median(a[keep],axis=1)
    return dict(median=np.median(b)-np.median(a),nearest=b.max()-a.max(),
                mean=diff.mean(),same_best=diff[a.argmax()],
                best_changed=int(a.argmax()!=b.argmax()),
                lower=int((diff<0).sum()),higher=int((diff>0).sum()),
                least_drop=diff.max(),omissions_lower=int((without<0).sum()))


def views(p, frame, landmarks):
    v=p.rec.feature(p.rec.alignCrop(frame,landmarks)).flatten().copy()
    norm=float(np.linalg.norm(v))
    if not norm or not np.isfinite(norm):
        raise ValueError("Check Alex crop")
    v/=norm
    return np.array([v @ f for f in p.reserve])


def movements(lab,batch):
    with (lab/("motion-"+batch+".csv")).open() as f:
        rows=[r for r in csv.DictReader(f) if r["stage"]=="post"]
    if len(rows)!=18 or len({r["case"] for r in rows})!=18 or any(
            r["status"]!="ok" or r["batch"]!=batch for r in rows):
        raise ValueError("Check prior motion readings")
    return {r["case"]:r for r in rows}


def audit(lab, p, batch):
    scenes,variants=SETS[batch]
    inputs=defaultdict(dict)
    for path,meta in stages(lab,batch):
        k=meta["scene"],meta["variant"]
        if meta["stage"] in inputs[k]:
            raise ValueError("Duplicate input")
        inputs[k][meta["stage"]]=(path,meta["case"])
    if set(inputs)!={(s,v) for s in scenes for v in variants}:
        raise ValueError("Expected complete matrix")
    with (lab/("stage-faces-"+batch.lower()+".csv")).open() as f:
        old={(r["case"],r["stage"]):r for r in csv.DictReader(f) if r["batch"]==batch}
    parent=FINISH[batch]
    original={m["case"]:f for f,m in stages(lab,parent) if m["stage"]=="post"}
    before,after=movements(lab,parent),movements(lab,batch)
    for (scene,variant),paths in sorted(inputs.items()):
        case=paths["identity"][1]
        images={k:read(paths[k][0]) for k in ("identity","off","post")}
        if images["off"].shape!=images["post"].shape or {v[1] for v in paths.values()}!={case}:
            raise ValueError("Mismatched pair")
        if not np.array_equal(read(original[case]),images["off"]):
            raise ValueError("Motion readings require identical portrait pixels")
        movement={}
        for k in ("jaw","smile","blink","squint","turn","tilt"):
            movement[k]=round(abs(float(after[case][k])-float(before[case][k])),4)
            if k in ("jaw","smile","blink","squint"):
                movement[k+"_span"]=max(float(r[case][k+"_span"]) for r in (before,after))
        boxes={k:p.prominent(v) for k,v in images.items()}
        if any(comparable_faces(b)!=1 for b in boxes.values()):
            raise ValueError("Ambiguous one-person pair")
        fixed=on_grid(boxes["identity"][0],images["identity"].shape[:2],images["off"].shape[:2])
        for method in ALIGNMENTS:
            scores=[]
            for stage in ("off","post"):
                box=fixed if method=="fixed" else boxes[stage][0]
                v=views(p,images[stage],box)
                prior=float(old[case,stage][method+"_reserve"])
                if abs(float(np.median(v))-prior)>.000011:
                    raise ValueError("Earlier median not reproduced at "+case)
                scores.append(v)
            outcome=compare(*scores)
            yield dict(batch=batch,scene=scene,case=case,variant=variant,alignment=method,**movement,
                       **{k:round(float(v),7) if isinstance(v,np.floating) else v
                          for k,v in outcome.items()})


def summary(rows):
    for method in ALIGNMENTS:
        sel=[r for r in rows if r["alignment"]==method]
        print(method,len(sel),"lower",{
            k:sum(r[k]<0 for r in sel) for k in ("median","mean","nearest","same_best","least_drop")
        },"single views",sum(r["lower"] for r in sel),"of",len(sel)*6,
              "leave one out",sum(r["omissions_lower"] for r in sel),
              "best changed",sum(r["best_changed"] for r in sel))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lab",type=Path)
    cli.add_argument("batches",nargs="+",choices=SETS)
    cli.add_argument("--reserve",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    if len(set(args.batches))!=len(args.batches):
        cli.error("Use each batch once")
    cv.setNumThreads(2)
    p=Portrait(args.lab/"tools",ROOT/"assets/persona_refs",args.reserve)
    rows=[r for b in args.batches for r in audit(args.lab,p,b)]
    summary(rows)
    with args.out.open("x",newline="") as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
