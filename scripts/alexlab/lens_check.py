"""Score local EY questions only after assigning blind labels to the new scenes."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import cv2 as cv

from inspect_glasses import examine,stage
from lenses import plan
from measure import stages,read
from runner import stage_graph, Session, sha
from take_two import graph

BATCH="EY"
QUESTIONS="TQ3"
ANSWERS=("DARK","CLEAR","NONE","UNSURE")


def items(lab):
    script=Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"
    sys.path.insert(0,str(script))
    from keep import Foreground
    locator=Foreground(lab/"scratch/models/alexlab")
    paths={meta["case"]:file for file,meta in stages(lab,BATCH) if meta["stage"]=="scene"}
    if len(paths)!=18:
        raise ValueError(f"{len(paths)} scenes. Expected 18")
    seen=set()
    for name,g,s,params in plan():
        folder=lab/BATCH/name
        api,_=stage_graph(g,f"{lab.name}/{BATCH}/{name}",s)
        if (json.loads((folder/"prompt.json").read_text())!=api or
                json.loads((folder/"result.json").read_text())["params"]!=params):
            raise ValueError("Check EY setup")
        file=paths[name]
        img=read(file)
        if img.shape!=(1280,1024,3):
            raise ValueError("Check source shape")
        digest=hashlib.sha256(img).hexdigest()
        if digest in seen:
            raise ValueError("Repeated pixels in EY")
        seen.add(digest)
        if name=="shop-27012026-open":
            old=lab/"take-two/alone-scene.png"
            if old.exists():
                print("Development shot MAE",cv.absdiff(read(old),img).mean())
        box=locator.area(img)
        yield dict(case=name,pixels=digest,src=file,box=box)


def read_labels(path,rows):
    data=json.loads(path.read_text())
    if set(data)!={i["pixels"] for i in rows} or any(v not in ANSWERS for v in data.values()):
        raise ValueError("Supply the visible class for every unique image")
    return data


def run(lab,core,rows):
    g=graph()
    session=Session("http://127.0.0.1:18319",lab/"meta","captions",QUESTIONS,18,1800,cooldown=5)
    for row in rows:
        digest=sha(row["src"])
        path=stage(core,row["src"],digest)
        request,outputs=examine(g,path.name)
        params=dict(suite="take_two_eyewear",scene=row["case"].split("-")[0],image_sha=digest,
                    pixels=row["pixels"],outputs=outputs)
        session.run(row["case"],request,{},params,extra=list(outputs.values()))


def actual(raw):
    word=raw.strip().rstrip(".!").strip().upper()
    return word if word in ANSWERS else "UNSURE"


def score(lab,rows,labels):
    keys=("full","head","frame","head_frame")
    columns=(*keys,"confirm_clear")
    counts={c:[] for c in columns}
    for row in rows:
        loc=lab/"meta/captions"/QUESTIONS/row["case"]
        r=json.loads((loc/"result.json").read_text())
        if (r["params"]["image_sha"]!=sha(row["src"]) or r["params"]["pixels"]!=row["pixels"]
                or r["status"]!="success"):
            raise ValueError("Check photo identity")
        filename="alexlab_glasses_"+r["params"]["image_sha"][:16]+".png"
        request,outputs=examine(graph(),filename)
        if (outputs!=r["params"]["outputs"] or
                json.loads((loc/"prompt.json").read_text())!=request):
            raise ValueError("Check visual questions")
        nodes=r["params"]["outputs"]
        values={k:actual(r["text"][nodes[k]][0]) for k in keys}
        values["confirm_clear"]=confirm(values["full"],values["head"])
        label=labels[row["pixels"]]
        for col in columns:
            counts[col].append((label,values[col]))
        print(row["case"],label,*(values[k] for k in columns))
    for k,data in counts.items():
        total=sum(i!="UNSURE" for i,_ in data)
        correct=sum(y==v and y!="UNSURE" for y,v in data)
        print(k,correct,"of",total,"clear predictions on bare eyes",data.count(("NONE","CLEAR")),
              "missed clear",sum(i=="CLEAR" and j!="CLEAR" for i,j in data))


def confirm(full,head):
    if full=="CLEAR" and head!="CLEAR":
        return "NONE" if head=="NONE" else "UNSURE"
    return full


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",required=True,type=Path)
    p.add_argument("--core",type=Path)
    p.add_argument("--labels",type=Path)
    p.add_argument("--action",choices=("list","ask","score"),default="list")
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=sorted(items(args.lab),key=lambda row:row["pixels"])
    if args.action=="list":
        for idx,r in enumerate(rows):
            print(idx+1,r["pixels"],*r["box"])
    else:
        if not args.labels:
            p.error("Supply --labels to ask or score")
        labels=read_labels(args.labels,rows)
        if args.action=="score":
            score(args.lab,rows,labels)
        elif args.core:
            run(args.lab,args.core,rows)
        else:
            p.error("Supply --core to ask")
