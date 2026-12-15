"""Verify every pixel outside the saved edit masks against the original render."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from measure import read, stages
from runner import sha


def verify(lab,batch,inputs,*,fail=True):
    rows=[]
    for p,r in stages(lab,batch):
        if r["stage"]!="final":
            continue
        record=json.loads((p.parent/"result.json").read_text())
        for name,digest in record["params"]["images"].items():
            if Path(name).name!=name or sha(inputs/name)!=digest:
                raise ValueError(f"Different or missing input {name}")
        source=record["params"].get("scene_file",f"alexlab_scene_{r['scene']}_{r['seed']}.png")
        if source not in record["params"]["images"]:
            raise ValueError(f"Unknown scene {source}")
        expected=read(inputs/source)
        result=read(p)
        mask=read(next(p.parent.glob("mask_*.png")))
        if result.shape!=expected.shape or mask.shape!=expected.shape or not np.array_equal(
                mask,np.repeat(mask[:,:,:1],3,axis=-1)):
            raise ValueError("Check grid and mask dimensions")
        outside=mask[:,:,0]==0
        delta=np.abs(expected.astype(np.int16)-result).max(axis=-1)
        if outside.all() or not outside.any():
            raise ValueError("Empty or full mask")
        rows.append(dict(batch=batch,case=r["case"],protected_pct=round(float(outside.mean()*100),3),
                         changed_outside=int((delta[outside]>0).sum()),
                         max_outside=int(delta[outside].max()),changed_inside=int((delta[~outside]>0).sum())))
    if not rows or any(not r["changed_inside"] for r in rows):
        raise ValueError("Missing or unchanged edit")
    if fail and any(r["changed_outside"] for r in rows):
        raise ValueError("Change outside mask")
    return rows


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batch")
    parser.add_argument("--inputs",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    audit=verify(args.lab,args.batch,args.inputs)
    with args.out.open("w",newline="") as out:
        wr=csv.DictWriter(out,fieldnames=list(audit[0]))
        wr.writeheader()
        wr.writerows(audit)
    percentages=[row["protected_pct"] for row in audit]
    print(f"{len(audit)} exact outside the mask. Protected {min(percentages)} to {max(percentages)} percent.")
