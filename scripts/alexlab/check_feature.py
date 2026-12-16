"""Verify region diagnostics and contrast changes against fixed landmarks."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import cv2 as cv
import numpy as np

from check_face_light import parse, compare
from eyewear import parser
from feature_trial import PLAN, SEED, jobs, cases
from measure import Portrait, ROOT, comparable_faces, read, stages
from runner import stage_graph
from stage_faces import describe


def validate(lab,root,batch):
    records=defaultdict(dict)
    for path,meta in stages(lab,batch):
        records[meta["case"]][meta["stage"]]=path
    plan=list(jobs(root,lab,batch))
    if set(records)!={r[0] for r in plan}:
        raise ValueError("Check trial inventory")
    for case,g,expected,params,extra in plan:
        actual,_=stage_graph(g,f"{lab.name}/{batch}/{case}",expected,extra)
        folder=lab/batch/case
        record=json.loads((folder/"result.json").read_text())
        if set(records[case])!=set(expected) or params!=record["params"]:
            raise ValueError("Wrong feature inputs or code")
        if actual!=json.loads((folder/"prompt.json").read_text()):
            raise ValueError("Graph changed")
        msg,=record["text"]["14"]
        if msg.startswith("Unchanged."):
            raise ValueError(f"{case} skipped. Inspect the reason before measuring it.")
    return records


def verify(portrait,finish,new,mask):
    if (new.shape!=portrait.shape or finish.shape!=new.shape or
            mask.shape!=new.shape[:2] or
            any(t.dtype!=np.uint8 for t in (portrait,finish,new,mask))):
        raise ValueError("Check dimensions and depths")
    w=mask[:,:,None].astype(np.int32)
    expected=(portrait*(255-w)+finish*w+127)//255
    if not np.array_equal(new,expected):
        raise ValueError("A channel in the result differs from the intended mixture")


def audit(lab,root,reserve,batches):
    cv.setNumThreads(2)
    detector=Portrait(lab/"tools",ROOT/"assets/persona_refs",reserve)
    net=parser(lab/"scratch/masks","segformer_b0")
    for b in batches:
        files=validate(lab,root,b)
        _,_,scenes,pair=PLAN[b]
        for s in scenes:
            cache={}
            for name,region,outside in cases(pair):
                case=f"{s}-{SEED}-{name}"
                rec=files[case]
                if name=="off":
                    graph=json.loads((lab/b/case/"prompt.json").read_text())
                    portrait,finish=[read(root/"input"/graph[k]["inputs"]["image"]) for k in ("10","11")]
                    faces=detector.prominent(portrait)
                    if comparable_faces(faces)!=1:
                        raise ValueError("Check the lead subject")
                    anchor=faces[0]
                    labels=parse(portrait,anchor,net)
                for key,image in (("off",portrait),("donor",finish)):
                    if not np.array_equal(read(rec[key]),image):
                        raise ValueError("Check saved posts against sources")
                new=read(rec["post"])
                mask=read(rec["mask"])
                if np.any(np.ptp(mask,axis=2)):
                    raise ValueError("Check weight channels")
                mask=mask[:,:,0]
                verify(portrait,finish,new,mask)
                if name in ("off","all"):
                    if np.any(mask!=(255 if name=="all" else 0)):
                        raise ValueError("Control weights changed")
                elif not outside:
                    cache[region]=(mask,new)
                else:
                    other,edit=cache[region]
                    if (np.any(mask!=255-other) or
                        not np.array_equal(edit.astype(int)+new,portrait.astype(int)+finish)):
                        raise ValueError("Broken complementary regions")
                faces=detector.prominent(new)
                if comparable_faces(faces)!=1:
                    raise ValueError("Ambiguous result")
                current=faces[0]
                row=dict(batch=b,case=case,scene=s,variant=name,region=region,
                         mask_px=int((mask>0).sum()),cosine_scale="synthetic holdouts")
                row.update(compare(new,portrait,mask,labels))
                for kind,box in (("fixed",anchor),("free",current)):
                    scores=describe(detector,new,box)
                    row.update({kind+"_"+k:v for k,v in scores.items()})
                if name=="off":
                    base=row.copy()
                for kind in ("fixed","free"):
                    for mode in ("reserve","front"):
                        code=kind+"_"+mode
                        row[code+"_change"]=round(row[code]-base[code],5)
                diff=np.linalg.norm((current[4:14]-anchor[4:14]).reshape(5,2),axis=1)
                for key,d in (("eyes",diff[:2]),("nose",diff[2:3]),("mouth",diff[3:])):
                    row[key+"_move"]=round(float(d.mean()),2)
                yield row


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--reserve",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("batches",nargs="+",choices=PLAN)
    a=p.parse_args()
    rows=list(audit(a.lab,a.root,a.reserve,a.batches))
    with a.out.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"saved posts,",len(rows)//3,"complement pairs")
