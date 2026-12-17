"""Did an extra angle help across both seeds and several synthetic reference choices?"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from finish_identity import EDITS, REFS, ANGLE
from measure import Portrait, ROOT, comparable_faces, read, stages
from reserve_check import views, movements
from runner import sha

BATCHES={"WI":27012026,"WN":13042024}
STEPS=("identity","post")
FILES=("scene","identity","final","post")


def focus(pair):
    scores=np.asarray(pair,dtype=float)
    if scores.shape!=(2,6) or not np.isfinite(scores).all() or np.max(np.abs(scores))>1.00001:
        raise ValueError("Check two sets of six cosine scores")
    delta=scores[1]-scores[0]
    groups=delta.reshape(3,2).mean(axis=1)
    return dict(median=float(np.diff(np.median(scores,axis=1))[0]),
                nearest=float(np.diff(scores.max(axis=1))[0]),mean=float(delta.mean()),
                higher=int((delta>0).sum()),three_quarter=float(groups[0]),
                profile=float(groups[1]),smile=float(groups[2]))


def verify_pair(first, second, scene):
    # Same words, number of references, crop size and seed. Permit the new
    # source and a different horizontal centre for the second 640 px crop.
    def normalized(g,expected):
        g=json.loads(json.dumps(g))
        if g["110"]["class_type"]!="LoadImage" or g["110"]["inputs"]!={"image":f"persona_{expected}.png"}:
            raise ValueError("Wrong second portrait")
        crop=g["111"]["inputs"]
        if g["111"]["class_type"]!="ImageCrop" or not 0<=crop.pop("x")<=384 or crop!=dict(
                width=640,height=640,y=16,image=["110",0]):
            raise ValueError("Wrong second crop")
        del g["110"]
        for n in g.values():
            if n["class_type"]=="SaveImage":
                n["inputs"].pop("filename_prefix")
        return g
    if normalized(first,"front_neutral")!=normalized(second,ANGLE[scene]):
        raise ValueError("More changed than the new portrait")


def order(folder):
    expected=("three-quarter view","three-quarter view","side profile","side profile",
              "gentle closed-mouth smile","open-mouth smile")
    files=sorted(folder.glob("*.png"))
    if len(files)!=6 or any(q not in f.with_suffix(".txt").read_text().lower() for f,q in zip(files,expected)):
        raise ValueError("Need the six annotated withheld views in their study order")


def audit(lab,p,batch):
    cases=defaultdict(dict)
    for path,t in stages(lab,batch):
        k=t["scene"],t["variant"]
        if t["seed"]!=BATCHES[batch] or t["stage"] in cases[k]:
            raise ValueError("Check seeds and duplicate outputs")
        cases[k][t["stage"]]=path
    if set(cases)!={(s,v) for s in EDITS for v in REFS} or any(set(c)!=set(FILES) for c in cases.values()):
        raise ValueError("Incomplete portrait trial")
    motion=movements(lab,batch)
    for scene,word in EDITS.items():
        first=read(cases[scene,"front"]["scene"])
        if not all(np.array_equal(first,read(cases[scene,v]["scene"])) for v in REFS):
            raise ValueError("First scene must be fixed")
        link=lab/"WP"/f"{scene}-{BATCHES[batch]}-{word}"
        ref=json.loads((link/"result.json").read_text())
        for a,b in (("scene","scene"),("identity","identity"),("post","off")):
            path=link/ref["files"][b]["file"]
            if sha(path)!=ref["files"][b]["sha256"] or not np.array_equal(read(path),read(cases[scene,"front"][a])):
                raise ValueError("Earlier front control changed")
        dirs=[cases[scene,v]["post"].parent for v in ("repeat","second")]
        verify_pair(*(json.loads((d/"prompt.json").read_text()) for d in dirs),scene)
        for directory in dirs:
            for name,digest in json.loads((directory/"result.json").read_text())["params"]["portrait_hashes"].items():
                if sha(ROOT/"assets"/"persona_refs"/f"persona_{name}.png")!=digest:
                    raise ValueError("Check supplied Alex reference versions")
        for stage in STEPS:
            frames=[read(cases[scene,v][stage]) for v in ("repeat","second")]
            boxes=[p.prominent(frame) for frame in frames]
            if frames[0].shape!=frames[1].shape or any(comparable_faces(b)!=1 for b in boxes):
                raise ValueError("Need one generated subject per frame")
            for mode in ("free","repeat","second"):
                landmarks=boxes if mode=="free" else [boxes[int(mode=="second")]]*2
                scores=[views(p,f,b[0]) for f,b in zip(frames,landmarks)]
                changes=focus(scores)
                yield dict(batch=batch,scene=scene,stage=stage,alignment=mode,
                           **{k:round(v,6) for k,v in changes.items()},
                           **{f"smile_{i}":motion[d.name]["smile"] for i,d in enumerate(dirs)})


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("lab",type=Path)
    cli.add_argument("--reserve",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    args=cli.parse_args()
    cv.setNumThreads(2)
    order(args.reserve)
    rec=Portrait(args.lab/"tools",ROOT/"assets/persona_refs",args.reserve)
    rows=[r for b in BATCHES for r in audit(args.lab,rec,b)]
    with args.out.open("x",newline="") as f:
        writer=csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"rows")
