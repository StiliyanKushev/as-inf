"""Check unwanted head turns and mouth changes on synthetic frames.

Uses the face model locally on *generated* first renders and subsequent
outputs only. A reference photograph or a face embedding is never required.
Do not score emotions, age, origin or attractiveness. The camera transform
is a proxy for change after editing, especially uncertain for small faces.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

from measure import stages
from runner import sha,check_name

MODEL="https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
DIGEST="64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
WHITELIST=("scene","identity","texture","final","post")


def angle(metrics):
    """Signed Euler components in degrees, XYZ convention for the fitted crop."""
    r=np.asarray(metrics)[:3,:3]
    if not np.all(np.isfinite(r)) or np.linalg.det(r)<1.e-5:
        raise ValueError("Invalid local face transform")
    u,_,v=np.linalg.svd(r)
    r=u@v
    return np.rad2deg([np.arctan2(r[2,1],r[2,2]),
                       np.arctan2(-r[2,0],np.hypot(r[2,1],r[2,2])),
                       np.arctan2(r[1,0],r[0,0])]),r


def change(a,b):
    cosine=(np.trace(a.T@b)-1)*.5
    return round(float(np.rad2deg(np.arccos(np.clip(cosine,-1,1)))),2)


def frames(bgr,head,*,distinct=False):
    """Keep the original margins for replication or require distinct sizes.

    On close selfies even 2.1 times the head size can cover the entire
    short side. In that case use three sizes up to the available limit,
    spaced by at least 8% of the largest. Skip views that would clip the
    detected face vertically or horizontally.
    """
    h,w=bgr.shape[:2]
    x,y,bw,bh=head
    sizes=[min(w,h,round(m*max(bw,bh))) for m in (2.1,2.4,2.7)]
    if distinct:
        gap=max(1,int(np.ceil(.08*sizes[2])))
        sizes[1]=min(sizes[1],sizes[2]-gap)
        sizes[0]=min(sizes[0],sizes[1]-gap)
    for a in sizes:
        if distinct and a<max(bw,bh):
            continue
        dx=int(np.clip(round(x-.5*a),0,w-a))
        dy=int(np.clip(round(y-.55*a),0,h-a))
        if distinct:
            dx=int(np.clip(dx,max(0,np.ceil(x+bw/2-a)),min(w-a,np.floor(x-bw/2))))
            dy=int(np.clip(dy,max(0,np.ceil(y+bh/2-a)),min(h-a,np.floor(y-bh/2))))
            if dx<0 or dy<0 or dx+a<x+bw/2 or dy+a<y+bh/2:
                continue
        yield np.ascontiguousarray(bgr[dy:dy+a,dx:dx+a,::-1])


def expression(params):
    """Keep opening, smile and lid closure distinct. No inference about mood."""
    def mean(name):
        return (params[name+"Left"]+params[name+"Right"])/2
    return (mean("mouthSmile"),params["jawOpen"],params["mouthPucker"],
            mean("eyeBlink"),mean("eyeSquint"))


def opens(model,mp,patch):
    im=mp.Image(image_format=mp.ImageFormat.SRGB,data=patch)
    detection=model.detect(im)
    if len(detection.face_landmarks)!=1:
        return
    params={e.category_name:e.score for e in detection.face_blendshapes[0]}
    euler,rot=angle(detection.facial_transformation_matrixes[0])
    return np.array([*euler,*expression(params)]),rot


def describe(image,locator,model,mp):
    try:
        box=locator.locate(image)
    except ValueError as ex:
        return dict(status="multiple" if "Two prominent" in str(ex) else "miss"),None
    candidates=[m for frame in frames(image,box) if (m:=opens(model,mp,frame)) is not None]
    result=dict(pixels=round(box[3]),count=len(candidates))
    if len(candidates)<2:
        return dict(status="few_crops",**result),None
    vals=np.stack([m[0] for m in candidates])
    med=np.median(vals,axis=0)
    closest=np.argmin(np.sum((vals[:,:3]-med[:3])**2,axis=1))
    rotation=candidates[closest][1]
    result.update(zip(("tilt","turn","roll","smile","jaw","pucker","blink","squint"),
                      map(float,np.round(med,4))))
    result["angle_span"]=max(change(a[1],b[1]) for a in candidates for b in candidates)
    result["smile_span"]=round(float(np.ptp(vals[:,3])),4)
    result["jaw_span"]=round(float(np.ptp(vals[:,4])),4)
    result["blink_span"]=round(float(np.ptp(vals[:,6])),4)
    result["squint_span"]=round(float(np.ptp(vals[:,7])),4)
    result["status"]="ok"
    return result,rotation


def run(lab,batches,path,models,wanted=WHITELIST):
    import mediapipe as mp
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    if sha(path)!=DIGEST:
        raise ValueError("Unexpected landmark weights")
    locator=Foreground(models)
    cache={}
    config=mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),num_faces=2,
        output_face_blendshapes=True,output_facial_transformation_matrixes=True)
    with mp.tasks.vision.FaceLandmarker.create_from_options(config) as model:
        for batch in batches:
            group={}
            for file,item in stages(lab,check_name(batch)):
                if item["stage"] not in wanted or item["stage"] not in WHITELIST:
                    continue
                image=cv.imread(str(file))
                key=hashlib.sha256(image.tobytes()).hexdigest()
                if key not in cache:
                    cache[key]=describe(image,locator,model,mp)
                group.setdefault(item["case"],{})[item["stage"]]=(item,*cache[key])
            for case,entries in group.items():
                source=entries.get("scene")
                for step,(item,stats,r) in entries.items():
                    row=dict(**item,**stats)
                    if source is not None and r is not None and source[2] is not None:
                        row["angle_change"]=change(source[2],r)
                        for name in ("smile","jaw","pucker","tilt","turn","roll","blink","squint"):
                            row[name+"_change"]=round(stats[name]-source[1][name],4)
                    yield row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--model",type=Path)
    parser.add_argument("--models",type=Path)
    parser.add_argument("--stages",nargs="+",choices=WHITELIST,default=WHITELIST)
    args=parser.parse_args()
    cv.setNumThreads(2)
    data=list(run(args.lab,args.batches,args.model or args.lab/"scratch/masks/face_landmarker.task",
                  args.models or args.lab/"scratch/models/alexlab",args.stages))
    if not data:
        parser.error("Choose at least one generated stage")
    fields=list(dict.fromkeys(k for row in data for k in row))
    with args.out.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        writer.writerows(data)
    print(len(data),"frames,",sum(r["status"]!="ok" for r in data),"unscored",args.out)


if __name__=="__main__":
    main()
