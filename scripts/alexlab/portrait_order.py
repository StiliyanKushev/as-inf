"""Audit one-pass Alex tests without scoring pasted reference portraits.

Only generated scenes with a manually verified single leading character
are eligible for a similarity description. A blank label means unreviewed.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from measure import Portrait, ROOT, cv, pixels, read, stages
from adapter_parts import SCHEDULE, SCENES as TEXT_SCENES
from bridge_trial import PARTS as BRIDGE, plan
from runner import sha

PARTS={"LP":"parts","LQ":"words","LSS":"weight","LUG":"groups"}
BATCHES=("LT","LD","LN","VX","VY","RI","RX","RY","RZ",*PARTS)
LABELS=("single","duplicate","overlay","grid","absent","uncertain","control")
EXPECTED={"LT":set("vision plus index time_zero guide guide_plus".split()),
          "LD":set("same2 text1 text2 text4 named2 no_photo".split()),
          "LN":set("same2 text1 text2 text4 named2 whole2".split()),
          "RI":set("whole head compact weak fp8 solo".split()),
          "VX":set("photo whole close equal finer reverse".split())}
EXPECTED["VY"]=EXPECTED["VX"]
EXPECTED["RX"]=set(BRIDGE["written"])
EXPECTED["RY"]=set(BRIDGE["auto"])
EXPECTED.update({batch:set(SCHEDULE[group]) for batch,group in PARTS.items()})
SCENES=("stairs","plaza","beach")


def scenes(batch):
    return tuple(TEXT_SCENES) if batch in PARTS else SCENES


def cases(batch):
    if batch not in BATCHES:
        raise ValueError(f"Unknown preset {batch}")
    if batch=="RZ":
        return {f"{s}-{seed}-{v}" for s in scenes(batch) for seed,v in plan("pairs")}
    return {f"{s}-27012026-{v}" for s in scenes(batch) for v in EXPECTED[batch]}


def labels(batch,source):
    with source.open(newline="") as src:
        items=list(csv.DictReader(src))
    marks={r["case"]:r["appearance"] for r in items}
    if set(marks)!=cases(batch) or len(marks)!=len(items):
        raise ValueError("Check missing or repeated observations")
    for case,label in marks.items():
        control=case.split("-",2)[-1] in ("no_photo","photo","repeat")
        if label not in LABELS or control!=(label=="control"):
            raise ValueError(f"Check appearance in {case}")
    return marks


def analyse(lab,batch,marks,reserve):
    cv.setNumThreads(2)
    portrait=Portrait(lab/"tools",ROOT/"assets/persona_refs",reserve)
    data=list(stages(lab,batch))
    if (len(data)!=len(marks) or any(row["stage"]!="scene" for _,row in data)
            or set(r["case"] for _,r in data)!=marks.keys()):
        raise ValueError("Mismatched test inventory")
    for path,meta in data:
        status=marks[meta["case"]]
        frame=read(path)
        row=dict(**meta,appearance=status,sha256=sha(path),pixels_sha=pixels(frame)["pixels_sha"],
                 prominent=portrait.people(frame))
        if status=="single" and row["prominent"]==1:
            row.update(portrait.summary(frame))
        yield row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batch",choices=BATCHES)
    parser.add_argument("labels",type=Path)
    parser.add_argument("--reserve",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    marks=labels(args.batch,args.labels)
    rows=list(analyse(args.lab,args.batch,marks,args.reserve))
    cols=list(dict.fromkeys(k for row in rows for k in row))
    with args.out.open("x",newline="") as dst:
        out=csv.DictWriter(dst,fieldnames=cols)
        out.writeheader()
        out.writerows(rows)
    print("Reviewed",len(rows),"unique pixels",len({r["pixels_sha"] for r in rows}),
          "eligible",sum(bool(r.get("face_detected")) for r in rows))


if __name__=="__main__":
    main()
