"""Return the verified gaze study to native size in CPU ComfyUI.

Transfer only a matched eye region from a generated crop. The direct edit
is a stress test of the existing geometry guard. Check the actual mask and
the browser-size image before treating any output as usable.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from gaze_trial import INPUTS, BATCHES, filename, node
from runner import check_name, Session, sha, stage_graph
from stage_inputs import reuse

PLAN={"GB":"GZ","GB2":"GZ2"}
CHOICES=("roundtrip","direct","soft","full","left","right")
STAGES={"source":["10",0],"post":["24",0],"mask":["25",0]}


def graph(base,original,edit,crop):
    x,y,side=crop
    if not (x>=0 and y>=0 and side>0 and x+side<=1080 and y+side<=1350):
        raise ValueError("Crop must be inside the post")
    def resize(id,method):
        return node("ImageScale",image=[id,0],width=side,height=side,
                    upscale_method=method,crop="disabled")
    return {
        "10":node("LoadImage",image=base),
        "11":node("LoadImage",image=original),
        "12":node("LoadImage",image=edit),
        "13":node("ASInfStudyFeature",portrait=["11",0],finish=["12",0],
                  region="eyes",outside=False),
        "14":node("PreviewAny",source=["13",2]),
        "15":node("MaskToImage",mask=["13",1]),
        "16":resize("15","bilinear"),
        "17":node("ImageToMask",image=["16",0],channel="red"),
        # Drop sub-level weights that would round to zero in the saved mask.
        "18":node("ThresholdMask",mask=["17",0],value=.005),
        "19":node("MaskComposite",destination=["17",0],source=["18",0],
                  x=0,y=0,operation="multiply"),
        "20":resize("12","lanczos"),
        "21":node("SolidMask",value=0.,width=1080,height=1350),
        "22":node("MaskComposite",destination=["21",0],source=["19",0],
                  x=x,y=y,operation="add"),
        "24":node("ImageCompositeMasked",destination=["10",0],source=["20",0],
                  mask=["19",0],x=x,y=y,resize_source=False),
        "25":node("MaskToImage",mask=["22",0]),
    }


def jobs(root,lab,batch):
    parent=PLAN[batch]
    seed=BATCHES[parent]
    folder=root/"input"
    if not folder.is_dir() or folder.resolve()!=folder:
        raise ValueError("Check isolated CPU input directory")
    for scene,(file,digest,crop) in INPUTS.items():
        src=lab/file
        if src.resolve()!=src or not src.is_file() or sha(src)!=digest:
            raise ValueError("Unverified input")
        dst=folder/filename(scene)
        if not dst.exists():
            with dst.open("xb") as out,src.open("rb") as f:
                shutil.copyfileobj(f,out)
        if dst.is_symlink() or sha(dst)!=digest:
            raise ValueError("Check staged photo")
        original=reuse(root,parent,scene,seed,"full","source",lab=lab)
        for label in CHOICES:
            edited=original if label=="roundtrip" else reuse(
                root,parent,scene,seed,label,"scene",lab=lab)
            params=dict(scene=scene,seed=seed,variant=label,suite="face_region_gaze",
                        crop=list(crop),photo_sha256=digest,src=sha(original),
                        candidate=sha(edited),origin=parent)
            g=graph(dst.name,original.name,edited.name,crop)
            yield f"{scene}-{seed}-{label}",g,STAGES,params,["14"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18323")
    p.add_argument("--batch",required=True,choices=PLAN)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(args.root.resolve(),lab,args.batch))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        raise ValueError("Check job inventory")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["origin"])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
        if "--cpu" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Use the CPU server for this part")
        for task in tasks:
            session.run(*task)
