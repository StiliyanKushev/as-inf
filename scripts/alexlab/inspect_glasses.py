"""Read the same Take Two first scene with the full and cropped eyewear questions."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from runner import Session,sha,prune
from recipes import node
from take_proof import read
from take_replay import CASES

PROMPT=("Is the main woman's face wearing glasses? Look for the frame over the nose and "
        "along the temple. Answer exactly one word. NONE for bare eyes, DARK for sun "
        "lenses, CLEAR for clear lenses, UNSURE if blocked or blurry.")
CHECKS=("full","head","frame","head_frame","detail")
INPUTS=("100","252","100","252","252")


def examine(api,image):
    g=deepcopy(api)
    g["100"]=node("LoadImage",image=image)
    outputs={}
    for i,(tag,img) in enumerate(zip(CHECKS,INPUTS,strict=True)):
        ask,show=str(800+2*i),str(801+2*i)
        g[ask]=deepcopy(g["253" if tag=="detail" else "250"])
        g[ask]["inputs"]["image"]=[img,0]
        if "frame" in tag:
            g[ask]["inputs"]["prompt"]=PROMPT
        g[show]=node("PreviewAny",source=[ask,0])
        outputs[tag]=show
    return prune(g,list(outputs.values())),outputs


def stage(core,src,digest):
    dest=core/"input"/("alexlab_glasses_"+digest[:16]+".png")
    if not dest.exists():
        with src.open("rb") as a,dest.open("xb") as b:
            shutil.copyfileobj(a,b)
    if dest.is_symlink() or sha(dest)!=digest:
        raise ValueError(f"Check file {dest}")
    return dest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--replay",type=Path,required=True)
    p.add_argument("--case",nargs="+",choices=CASES,required=True)
    p.add_argument("--batch",default="TQ2")
    p.add_argument("--run",action="store_true")
    args=p.parse_args()
    folder=args.root/"take-two"
    session=Session("http://127.0.0.1:18319",args.root/"meta","captions",args.batch,
                    len(CASES),1200,cooldown=4) if args.run else None
    for case in args.case:
        entry=read(folder,case)
        digest=entry["files"]["scene"]
        api=json.loads((args.replay/(case+".api.json")).read_text())
        if not session:
            print(case,digest[:12])
            continue
        path=stage(args.core,folder/(case+"-scene.png"),digest)
        g,outputs=examine(api,path.name)
        params=dict(suite="take_two_eyewear",scene=case,image_sha=digest,outputs=outputs)
        session.run(case,g,{},params,extra=list(outputs.values()))
        r=json.loads((session.root/case/"result.json").read_text())
        if r["params"]!=params:
            raise ValueError("Check replay identity")
        print(case,*(r["text"][n][0].strip() for n in outputs.values()))


if __name__=="__main__":
    main()
