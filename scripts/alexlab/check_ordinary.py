"""Verify the executed PA–PD trials and measure possible changes to camera and light."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from check_take import check_pixels
from measure import Locations, read, stages
from ordinary_photo import BATCHES, jobs
from runner import stage_graph


def direction(segments, height):
    """Dominant near-vertical lean in degrees, top to the right positive.

    This is image geometry, not an estimate of the real camera's orientation.
    Require evidence equivalent to one frame height, from at least 3 segments.
    """
    axes = []
    for x0,y0,x1,y1 in segments:
        y = float(y1-y0)
        if abs(y) < .07*height:
            continue
        angle = np.degrees(np.arctan(float(x0-x1)/y))
        if abs(angle) < 17:
            axes.append((angle,abs(y)))
    length = sum(v for a,v in axes)
    if len(axes) < 3 or length < height:
        return None, len(axes)
    total = 0
    for angle,v in sorted(axes):
        total += v
        if total >= length/2:
            return round(float(angle),2),len(axes)


def verticals(img):
    h,w=img.shape[:2]
    frame=cv.resize(cv.cvtColor(img,cv.COLOR_BGR2GRAY),(w//2,h//2),interpolation=cv.INTER_AREA)
    lines=cv.createLineSegmentDetector(cv.LSD_REFINE_STD).detect(frame)[0]
    return direction([] if lines is None else lines.reshape(-1,4),frame.shape[0])


def cheeks(img,face):
    """Two small patches below the eyes. Report centres for manual review."""
    h,w=img.shape[:2]
    x,y,bw,bh = map(float,face[:4])
    eyes=sorted(np.array(face[4:8],dtype=float).reshape(2,2),key=lambda p:p[0])
    nose=np.array(face[8:10],dtype=float)
    dx,dy=eyes[1]-eyes[0]
    if dx < max(14,.31*bw) or abs(dy) > .6*dx:
        return {}
    if min(nose[0]-eyes[0][0],eyes[1][0]-nose[0]) < .14*dx:
        return {}
    result = {}
    radius=max(3,round(.055*bw))
    for label,point in zip(("left","right"),eyes):
        u,v=np.rint(point+.12*(nose-point)+.225*np.array((-dy,dx))).astype(int)
        if min(u,v,w-u,h-v) <= radius:
            return {}
        patch=img[v-radius:v+radius+1,u-radius:u+radius+1]
        l=cv.cvtColor(patch,cv.COLOR_BGR2LAB)[:,:,0]
        result[label+"_x"]=int(u)
        result[label+"_y"]=int(v)
        result[label+"_L"]=round(float(np.median(l))*100/255,2)
    result["left_minus_right"]=round(result["left_L"]-result["right_L"],2)
    result["radius"]=radius
    return result


def geometry(img, detector):
    h,w=img.shape[:2]
    angle,count = verticals(img)
    row = dict(lean=angle,segments=count)
    faces=detector.prominent(img)
    if not faces or (len(faces)>1 and np.prod(faces[1][2:4])>.62*np.prod(faces[0][2:4])):
        return row
    x,y,bw,bh=map(float,faces[0][:4])
    row.update(head_x=round((x+.5*bw)/w,4),head_y=round((y+.5*bh)/h,4),
               head_h=round(bh/h,4))
    row.update(cheeks(img,faces[0]))
    return row


def verify(lab,batch,detector):
    index={}
    for path,meta in stages(lab,batch):
        index.setdefault(meta["case"],{})[meta["stage"]]=path
    if len(index)!=18:
        raise ValueError(f"{batch} needs 18 cases.")
    for name,g,s,params in jobs(lab/"local",batch):
        folder=lab/batch/name
        api,_=stage_graph(g,f"{lab.name}/{batch}/{name}",s)
        if (set(index[name])!=set(s) or json.loads((folder/"prompt.json").read_text())!=api or
                json.loads((folder/"result.json").read_text())["params"]!=params):
            raise ValueError(f"Different parameters or graph for {name}")
        scene=read(index[name]["scene"])
        if scene.shape!=(1360,1088,3):
            raise ValueError(f"Unexpected size for {name}")
        check_pixels(scene,scene,read(index[name]["post"]))
        row=dict(batch=batch,scene=params["scene"],seed=params["seed"],variant=params["variant"])
        row.update(geometry(scene,detector))
        yield row


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",required=True,type=Path)
    p.add_argument("--batch",required=True,choices=BATCHES)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=list(verify(args.lab,args.batch,Locations(args.lab/"tools")))
    fields="batch scene seed variant head_x head_y head_h lean segments left_x left_y left_L right_x right_y right_L left_minus_right radius"
    with (args.lab/("ordinary-"+args.batch+".csv")).open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields.split())
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"cases,",sum("head_x" in r for r in rows),"heads,",
          sum("left_L" in r for r in rows),"patch pairs,",sum(r["lean"] is not None for r in rows),"line estimates")
