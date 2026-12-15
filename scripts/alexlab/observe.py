"""Ask the same local vision encoder about a full generated scene and one face.

Only generated inputs are eligible. Multiple foreground candidates skip the
entire case. No identity-matching step, embeddings or saved facial crops.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2 as cv

from describe import FINISH,caption
from finish import FIXED
from recipes import asset,node
from runner import Session,sha,check_name
from stage_inputs import reuse

CHECK=("What covers the foreground woman's eyes? If she wears sunglasses answer DARK. "
       "For clear eyeglasses answer CLEAR. If she has no eyewear answer NONE. "
       "If you cannot tell answer UNSURE. Give just one word.")
LOOK=("Describe the foreground woman's head angle, where she is looking, expression and "
      "anything worn over her eyes. Ignore clothing, background, hairstyle and facial features. "
      "Describe only what is visible. One short English sentence.")
WORDING=("Start with what the woman wears over her eyes if visible. Give the direction her head "
         "is turned, her gaze and her expression. Finish with her outfit. Report only what is "
         "visible in one short sentence in English.")
PROBES=[("auto",FINISH,96),("reorder",WORDING,96),("full",CHECK,8),
        ("local",CHECK,8),("describe",LOOK,64)]


def scenes():
    for s in ("beach","plaza","stairs","bakery"):
        yield "TB",s,FIXED,"alex"
    for s in ("beach","plaza","stairs"):
        yield "J2",s,FIXED,"text5"
        for seed in (13042024,31102025):
            yield "J3",s,seed,"text5"
    for s in ("kitchen","bus"):
        yield "L",s,FIXED,"plain"


def probe(name,box,encoder="krea_text"):
    x,y,side=box
    graph={
        "1":node("LoadImage",image=name),
        "2":node("CLIPLoader",clip_name=asset(encoder),type="krea2",device="default"),
        "3":node("ImageCrop",image=["1",0],width=side,height=side,x=x,y=y),
        "4":node("ImageScale",image=["3",0],upscale_method="lanczos",crop="disabled",
                 width=448,height=448),
    }
    outputs={}
    for i,(tag,question,length) in enumerate(PROBES):
        text,shown=str(100+i*2),str(101+i*2)
        view="4" if tag in ("local","describe") else "1"
        graph[text]=caption(["2",0],[view,0],question,length)
        graph[shown]=node("PreviewAny",source=[text,0])
        outputs[tag]=shown
    return graph,outputs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True)
    p.add_argument("--models",type=Path)
    p.add_argument("--encoder",choices=("krea_text","krea_text_bf16"),default="krea_text")
    p.add_argument("--cooldown",type=int,default=18)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    cv.setNumThreads(2)
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    lab=args.lab.resolve()
    net=Foreground(args.models or lab/"scratch/models/alexlab")
    session=Session(args.base_url,lab/"meta","captions",check_name(args.batch),15,1700,
                    cooldown=args.cooldown)
    skipped={}
    for b,scene,seed,v in scenes():
        path=reuse(args.root,b,scene,seed,v,lab=lab)
        label=f"{b}-{scene}-{seed}-{v}"
        try:
            box=net.area(cv.imread(str(path)))
        except ValueError as ex:
            print("Manual review",label,ex)
            skipped[label]=str(ex)
            continue
        graph,outputs=probe(path.name,box,args.encoder)
        params=dict(suite="describe_eyewear",scene=scene,origin=b,seed=seed,
                    image_sha=sha(path),region=box,encoder=args.encoder,outputs=outputs)
        if args.dry_run:
            print("Plan",label,box)
            continue
        session.run(label,graph,{},params,extra=list(outputs.values()))
        r=json.loads((session.root/label/"result.json").read_text())
        print(label,{k:r["text"][n][0] for k,n in outputs.items()})
    if not args.dry_run:
        (session.root/"skipped.json").write_text(json.dumps(skipped,indent=2)+"\n")


if __name__=="__main__":
    main()
