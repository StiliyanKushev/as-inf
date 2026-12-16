"""Inspect caption accuracy on eighteen earlier generated scenes before using it.

No render, upload, hosted inference or face identification. Each job asks the
same BF16 encoder about one full frame and a local view of the same person.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

from describe import LOOK,caption
from recipes import asset,node
from runner import Session,check_name,sha,stage_graph
from stage_inputs import reuse

# Labels were recorded by inspecting full images and head crops ahead of
# querying the encoder. S = squeezed/closed, H = hidden, U = uncertain.
# Nose is its direction in the displayed frame. It is not direction of gaze.
# U is an exclusion, not a fourth target. "Below" is the apparent camera
# position with respect to the face, independent of the written request.
# Input, lids, upper or lower teeth visible, nose, viewpoint below, phone.
CASES=(
    ("L","kitchen",27012026,"plain","SYLUN"),
    ("L","kitchen",27012026,"phone","SYLUN"),
    ("L","kitchen",27012026,"cfg","SYLUN"),
    ("AW","bakery",27012026,"action","ONLUN"),
    ("AW","shop",13042024,"action","ONLUN"),
    ("AW","kitchen",31102025,"action","UNLUN"),
    ("SF","bakery",31102025,"selfie_twist","ONRNN"),
    ("SF","bakery",27012026,"selfie_ceiling","ONFYN"),
    ("SF","bakery",13042024,"selfie_low","ONFYY"),
    ("TB","stairs",27012026,"alex","ONFUN"),
    ("TB","plaza",27012026,"alex","HNLUN"),
    ("TB","beach",27012026,"alex","HNFUN"),
    ("SF","bakery",27012026,"selfie_arm","ONLNN"),
    ("SF","bakery",13042024,"selfie_ceiling","ONLYN"),
    ("SF","bakery",31102025,"selfie_ceiling","ONFYN"),
    ("XB","laugh",900127,"both3","OYLUN"),
    ("XB","laugh",900127,"late","SYLUN"),
    ("XB","shoulder",900127,"joint","ONRNN"),
)
OPTIONS={
    "eyes":("OPEN","SQUEEZED","HIDDEN"),
    "teeth":("YES","NO"),
    "head":("LEFT","FRONT","RIGHT"),
    "low":("YES","NO"),
    "phone":("YES","NO"),
}
ASK={
    "eyes":"Are the main woman's eyelids open, squeezed almost or completely shut, or hidden by dark glasses?",
    "teeth":"Can you see any of the main woman's teeth in the photograph?",
    "head":("Which way does the main woman's nose point in this displayed photo? "
            "Left edge of the picture, straight towards the viewer, or right edge of the picture? "
            "Ignore where her eyes are looking."),
    "low":"Does the view look up from below the main woman's chin, showing the underside of her nose?",
    "phone":"Is there a visible mobile phone in the main woman's hand in this picture?",
}
LOCAL=("eyes","teeth","head")
BRIEF=("Describe only the visible actions in this photo in English. First the woman's expression, "
       "eye covering if visible, head direction and camera viewpoint, then the position of "
       "each hand, and contact with objects. Ignore her appearance and the background. "
       "Two short sentences under 45 words. Do not invent a hidden action.")


def target(labels,kind):
    c=labels[tuple(OPTIONS).index(kind)]
    if c=="U":
        return None
    return next(x for x in OPTIONS[kind] if x.startswith(c))


def discrete(raw,kind):
    # Reject extra explanations, embedded labels and multiple answers.
    word=raw.strip().rstrip(".!").strip().upper()
    return word if word in (*OPTIONS[kind],"UNSURE") else "INVALID"


def probe(name,box,encoder):
    x,y,side=box
    graph={
        "1":node("LoadImage",image=name),
        "2":node("CLIPLoader",clip_name=asset(encoder),type="krea2",device="default"),
        "3":node("ImageCrop",image=["1",0],width=side,height=side,x=x,y=y),
        "4":node("ImageScale",image=["3",0],upscale_method="lanczos",crop="disabled",
                 width=448,height=448),
    }
    out={}
    def add(key,view,query,length):
        idx=100+2*len(out)
        graph[str(idx)]=caption(["2",0],[view,0],query,length)
        graph[str(idx+1)]=node("PreviewAny",source=[str(idx),0])
        out[key]=str(idx+1)
    for k,q in ASK.items():
        words=q+" Reply with one word. Choose from "+", ".join((*OPTIONS[k],"UNSURE"))+"."
        add("full_"+k,"1",words,10)
        if k in LOCAL:
            add("crop_"+k,"4",words,10)
    add("action","1",BRIEF,80)
    add("describe","4",LOOK,64)
    return graph,out


def make(index,folder,root,locator,encoder):
    import cv2 as cv
    b,s,n,v,_=CASES[index]
    f=reuse(root,b,s,n,v,lab=folder)
    box=locator.area(cv.imread(str(f)))
    g,out=probe(f.name,box,encoder)
    params=dict(suite="cue",source=b,scene=s,seed=n,variant=v,source_sha256=sha(f),
                box=list(box),encoder=encoder,outputs=out)
    return f"{index+1:02d}-{b}-{s}-{n}-{v}",g,params


def inspect(job,dst):
    name,g,params=job
    path=dst/name
    row=json.loads((path/"result.json").read_text())
    actual=json.loads((path/"prompt.json").read_text())
    expected,_=stage_graph(g,"probe",{},list(params["outputs"].values()))
    digest=hashlib.sha256(json.dumps(actual,sort_keys=True,allow_nan=False).encode()).hexdigest()
    if (row["status"]!="success" or row["case"]!=name or row["params"]!=params or
            row["graph_sha256"]!=digest or actual!=expected or row["files"]):
        raise ValueError(f"Check scene and prompt at {name}")
    fields={"case":name,"seconds":row["seconds"]}
    labels=CASES[int(name[:2])-1][-1]
    for key,output in params["outputs"].items():
        value,=row["text"][output]
        fields[key]=value.strip()
        if "_" in key:
            kind=key.split("_",1)[1]
            fields[kind+"_expected"]=target(labels,kind) or ""
            fields[key+"_value"]=discrete(value,kind)
    return fields


def main():
    import cv2 as cv
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--encoder",choices=("krea_text_bf16","krea_text"),default="krea_text_bf16")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--cooldown",type=int,default=16)
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--report",action="store_true")
    opt=parser.parse_args()
    cv.setNumThreads(2)
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    lab=opt.lab.resolve()
    locator=Foreground(lab/"scratch/models/alexlab")
    batch=check_name(opt.batch)
    dest=lab/"meta"/"captions"/batch
    jobs=[make(i,lab,opt.root,locator,opt.encoder) for i in range(len(CASES))]
    if opt.dry_run:
        print(len(jobs),"generated frames",sum(len(p["outputs"]) for _,_,p in jobs),"answers")
        return
    if not opt.report:
        run=Session(opt.base_url,lab/"meta","captions",batch,len(jobs),2800,cooldown=opt.cooldown)
        if "--cache-none" not in run.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run the research instance with --cache-none")
        for name,g,params in jobs:
            run.run(name,g,{},params,extra=list(params["outputs"].values()))
    rows=[inspect(job,dest) for job in jobs]
    with (lab/f"cues-{batch}.csv").open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for k in OPTIONS:
        items=[r for r in rows if r[k+"_expected"]]
        for view in (["full","crop"] if k in LOCAL else ["full"]):
            correct=sum(r[view+"_"+k+"_value"]==r[k+"_expected"] for r in items)
            print(k,view,correct,"of",len(items))


if __name__=="__main__":
    main()
