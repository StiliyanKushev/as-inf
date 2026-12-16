"""Image measurements for the camera tests, with no identity features.

These are two-dimensional ratios of fitted points, not estimates of focal
length, physical proportions, distance to a subject or expression intensity.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

from direction import inspect
from measure import read,stages
from motion import angle,DIGEST,frames
from runner import check_name,sha


def project(p):
    p=np.asarray(p,dtype=float)
    if p.ndim!=2 or len(p)<468 or p.shape[1]!=2 or not np.isfinite(p).all():
        raise ValueError("Check two-dimensional face points")
    def d(a,b):
        return float(np.linalg.norm(p[b]-p[a]))
    eye=d(33,263)
    cheek=d(234,454)
    mouth=d(61,291)
    height=d(10,152)
    if min(eye,cheek,mouth,height)<1e-4:
        raise ValueError("Collapsed landmarks")
    # Use an eye axis for roll invariance. These ratios still depend on yaw,
    # pitch, expressions and landmark estimation. Inspect near-frontal views.
    axis=(p[263]-p[33])/eye
    vertical=np.array([-axis[1],axis[0]])
    eyes=(p[33]+p[263])/2
    lips=(p[13]+p[14])/2
    rise=(lips-eyes)@vertical
    if rise<=1e-4:
        raise ValueError("Mouth above eyes")
    return dict(nose_fraction=(p[1]-eyes)@vertical/rise,
                nose_cheek=d(98,327)/cheek,eyes_cheek=eye/cheek,
                lips_gap=d(13,14)/mouth,eye_span=eye,face_ratio=cheek/height)


def observe(im,locator,model,mp):
    try:
        box=locator.locate(im)
    except ValueError as exc:
        return {"status":"abstain","reason":str(exc)}
    h,w=im.shape[:2]
    cx,cy,bw,bh=map(float,box)
    result=dict(bbox_w=bw/w,bbox_h=bh/h,centre_x=cx/w,centre_y=cy/h)
    try:
        other=inspect(im,locator)
        result.update(yunet_fraction=other["fraction"],yunet_views=other["n"],
                      yunet_side=other["dx"])
    except ValueError:
        pass
    samples=[]
    for patch in frames(im,box,distinct=True):
        r=model.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=patch))
        if len(r.face_landmarks)!=1:
            continue
        try:
            d=project([(q.x,q.y) for q in r.face_landmarks[0]])
            d["eye_span"]*=patch.shape[1]/w
            angles,_=angle(r.facial_transformation_matrixes[0])
        except ValueError:
            continue
        samples.append(dict(**d,pitch=angles[0],turn=angles[1]))
    result["views"]=len(samples)
    if len(samples)<2:
        return dict(status="few_crops",**result)
    for k in samples[0]:
        x=[m[k] for m in samples]
        result[k]=float(np.median(x))
        result[k+"_span"]=float(np.ptp(x))
    result["near_front"]=int(abs(result["turn"])<=15)
    return dict(status="ok",**result)


def run(lab,batches):
    import mediapipe as mp
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    locator=Foreground(lab/"scratch/models/alexlab")
    path=lab/"scratch/masks/face_landmarker.task"
    if sha(path)!=DIGEST:
        raise ValueError("Check pinned landmarks model")
    config=mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),num_faces=2,
        output_face_blendshapes=True,output_facial_transformation_matrixes=True)
    with mp.tasks.vision.FaceLandmarker.create_from_options(config) as model:
        for batch in batches:
            for file,item in stages(lab,check_name(batch)):
                if item["stage"]!="scene":
                    continue
                metrics=observe(read(file),locator,model,mp)
                yield dict(**item,sha256=sha(file),**{
                    k:(round(float(v),5) if isinstance(v,(np.floating,float)) else v)
                    for k,v in metrics.items()})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(run(args.lab,args.batches))
    if not rows:
        raise ValueError("No generated scenes in these batches")
    with args.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"frames,",sum(r.get("near_front",0) for r in rows),"near frontal")


if __name__=="__main__":
    main()
