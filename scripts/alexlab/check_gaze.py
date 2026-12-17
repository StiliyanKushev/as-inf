"""Measure where the irises land within each visible eye. No gaze inference.

The axis runs toward the right edge of the displayed photograph. Foreshortening,
head turn, resolution, eyelids and detector fit all affect the measurement.
Compare only within the same head and always inspect the whole crop.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

from gaze_trial import BATCHES, INPUTS, STAGES, jobs
from measure import read, stages
from motion import angle, DIGEST, frames, expression
from runner import sha, stage_graph


def position(points, index, left, right):
    """Fraction across eye corners, invariant to rotation and uniform scale."""
    a,b,p=points[[left,right,index]]
    axis=b-a
    if not np.isfinite([a,b,p]).all() or axis@axis<1e-8:
        raise ValueError("Check fitted eye")
    return float((p-a)@axis/(axis@axis))


def readings(points):
    p=np.asarray(points,dtype=np.float64)
    if p.shape!=(478,2):
        raise ValueError("This test needs 478 xy points")
    return position(p,468,33,133),position(p,473,362,263)


def describe(im,loc,mesh,mp):
    try:
        box=loc.locate(im)
    except ValueError:
        return {"views":0}
    samples=[]
    for patch in frames(im,box,distinct=True):
        pred=mesh.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=patch))
        if len(pred.face_landmarks)!=1:
            continue
        try:
            d=readings([(p.x,p.y) for p in pred.face_landmarks[0]])
            turn,_=angle(pred.facial_transformation_matrixes[0])
        except ValueError:
            continue
        expr=expression({p.category_name:p.score for p in pred.face_blendshapes[0]})
        samples.append([*d,*turn,*expr])
    row=dict(views=len(samples))
    if len(samples)<2:
        return row
    a=np.asarray(samples,float)
    if not np.isfinite(a).all():
        raise ValueError("Invalid detection")
    for j,key in enumerate(("screen_left","screen_right","pitch","turn","roll",
                            "smile","jaw","pucker","blink","squint")):
        row[key]=round(float(np.median(a[:,j])),5)
        row[key+"_range"]=round(float(np.ptp(a[:,j])),5)
    return row


def verify(lab,batch):
    records={}
    for path,metadata in stages(lab,batch):
        records.setdefault(metadata["case"],{})[metadata["stage"]]=path
    plan=list(jobs(lab/"local",lab,batch))
    if set(records)!={name for name,*_ in plan}:
        raise ValueError("Missing or unexpected gaze case")
    originals={}
    for name,g,outputs,params in plan:
        folder=lab/batch/name
        api,_=stage_graph(g,f"{lab.name}/{batch}/{name}",outputs)
        if api!=json.loads((folder/"prompt.json").read_text()):
            raise ValueError("Prompt differs from plan")
        if params!=json.loads((folder/"result.json").read_text())["params"]:
            raise ValueError("Mismatched parameters")
        if set(records[name])!=set(STAGES):
            raise ValueError("Missing stage")
        before,after=(read(records[name][key]) for key in ("source","scene"))
        if before.shape!=(1024,1024,3) or after.shape!=before.shape:
            raise ValueError("Unexpected crop shape")
        first=originals.setdefault(params["scene"],before)
        if not np.array_equal(before,first):
            raise ValueError("Original crop changed within comparisons")
        yield name,params,before,after


def run(lab,batch):
    import mediapipe as mp
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    path=lab/"scratch/masks/face_landmarker.task"
    if sha(path)!=DIGEST:
        raise ValueError("Check landmark weights")
    loc=Foreground(lab/"scratch/models/alexlab")
    opts=mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),num_faces=2,
        output_face_blendshapes=True, output_facial_transformation_matrixes=True)
    seen=set()
    with mp.tasks.vision.FaceLandmarker.create_from_options(opts) as mesh:
        for name,p,before,after in verify(lab,batch):
            scene=p["scene"]
            if scene not in seen:
                yield dict(scene=scene,variant="source",**describe(before,loc,mesh,mp))
                seen.add(scene)
            delta=np.max(cv.absdiff(after,before),axis=-1)
            yield dict(scene=scene,variant=p["variant"],
                       over32=round(float((delta>32).mean()*100),2),
                       **describe(after,loc,mesh,mp))
    if seen!=set(INPUTS):
        raise ValueError("Incomplete trial")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batch",choices=BATCHES)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    cv.setNumThreads(2)
    rows=list(run(a.lab.resolve(),a.batch))
    columns=dict.fromkeys(k for row in rows for k in row)
    with a.out.open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"readings,",sum(r["views"]>=2 for r in rows),"with at least two crop sizes")
