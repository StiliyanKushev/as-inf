"""Did the pose and composition move? Offline 2D landmark comparisons.

Only use already staged, permitted scene sources. No recognition, identification
or image upload. Report normalized changes before and after restoring only the
scale and centre. Missing wrists and detector disagreements stay visible.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import read,stages
from runner import check_name,sha

WEIGHTS={
    "full":"5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1",
    "heavy":"64437af838a65d18e5ba7a0d39b465540069bc8aae8308de3e318aad31fcbc7b"
}
ROOT="https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
NAMES=("nose","left_shoulder","right_shoulder","left_elbow","right_elbow",
       "left_wrist","right_wrist","left_hip","right_hip","left_knee","right_knee",
       "left_ankle","right_ankle")
INDEX=(0,11,12,13,14,15,16,23,24,25,26,27,28)


def weights(folder,kind):
    p=folder/f"pose_landmarker_{kind}.task"
    if not p.is_file():
        raise FileNotFoundError(ROOT+p.stem+"/float16/1/"+p.name)
    if sha(p)!=WEIGHTS[kind]:
        raise ValueError(f"Check weights at {p}")
    return p


def visible(points):
    """Coordinates are expressed in image widths, including the vertical axis."""
    if points.shape!=(13,4):
        raise ValueError("Check number of body points")
    return ((points[:,2:].min(axis=1)>=.55)&np.isfinite(points).all(axis=1)
            &(points[:,0]>=0)&(points[:,0]<=1)&(points[:,1]>=0)&(points[:,1]<=1.25))


def candidates(detector,mp,image):
    h,w=image.shape[:2]
    if 4*h!=5*w:
        raise ValueError("Supply the saved 4:5 image, with no extra crop")
    rgb=np.ascontiguousarray(image[:,:,::-1])
    response=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb))
    return [np.array([(p.x,1.25*p.y,p.presence,p.visibility) for p in person])[list(INDEX)]
            for person in response.pose_landmarks]


def select(people):
    """Return one large person or flag a competing subject for human review."""
    ranked=[]
    for person in people:
        good=visible(person)
        if good.sum()<5 or good[1:3].sum()<1:
            continue
        coords=person[good,:2]
        size=float(np.linalg.norm(np.ptp(coords,axis=0)))
        if size>.20:
            ranked.append((size,person))
    ranked.sort(key=lambda i:i[0],reverse=True)
    if not ranked:
        return None,"absent"
    if len(ranked)>1 and ranked[1][0]>.75*ranked[0][0]:
        return None,"multiple"
    return ranked[0][1],"ok"


def distance(a,b):
    return np.linalg.norm(a-b,axis=-1)


def fmt(value):
    return round(float(value),4)


def compare(a,b):
    """Fit b = scale * a + offset. No mirror or rotation is allowed."""
    ok=visible(a)&visible(b)
    r=dict(common=int(ok.sum()),reference=int(visible(a).sum()),
           output=int(visible(b).sum()),wrists=int(ok[5:7].sum()))
    if r["common"]<5:
        return dict(r,status="sparse")
    x=a[ok,:2]
    y=b[ok,:2]
    u=x.mean(0)
    v=y.mean(0)
    spread=((x-u)**2).sum()
    if spread<.0001:
        return dict(r,status="insufficient spread")
    scale=((x-u)*(y-v)).sum()/spread
    if scale<=0:
        return dict(r,status="invalid scale")
    dif=distance(x,y)*100
    residual=distance(scale*(x-u),y-v)*100
    r.update(status="ok",median=fmt(np.median(dif)),p90=fmt(np.percentile(dif,90)),
             centred=fmt(np.median(residual)),max_centred=fmt(max(residual)),scale=fmt(scale),
             dx=fmt(100*(v[0]-u[0])),dy=fmt(100*(v[1]-u[1])))
    names=np.array(NAMES)[ok]
    r.update({k:fmt(val) for k,val in zip(names,dif)})
    r["worst"]=str(names[np.argmax(dif)])
    return r


def inventory(lab,batches):
    originals={}
    study=("XA","XB","XC","XD")
    included=("KCA","KCB","KCC","KCD")
    if any(b not in study+included for b in batches):
        originals={r["scene"]:p for p,r in stages(lab,"A")
                   if r["variant"]=="control" and r["stage"]=="source"}
        if set(originals)!={"beach","plaza","stairs"}:
            raise ValueError("Check the original A controls")
    generated={}
    if any(b in study for b in batches):
        from stress_trial import CASES
        rev={entry:name for name,entry in CASES.items()}
        for batch in sorted({b for b,_ in rev}):
            for path,meta in stages(lab,batch):
                scene=rev.get((batch,meta["case"]))
                if scene and meta["stage"]=="scene":
                    generated[scene]=path
        if set(generated)!=set(CASES):
            raise ValueError("Six synthetic inputs required")
    for batch in batches:
        check_name(batch)
        views=generated if batch in study else originals
        if batch in included:
            for_scene={r["case"]:p for p,r in stages(lab,batch) if r["stage"]=="source"}
            for p,row in stages(lab,batch):
                if row["stage"]=="scene":
                    yield row,for_scene[row["case"]],p
            continue
        for p,row in stages(lab,batch):
            if row["stage"]!="scene" or row["scene"] not in views:
                continue
            if batch=="A" and row["variant"]!="control":
                continue
            ref=views[row["scene"]]
            if batch in study:
                import json
                digest=json.loads((p.parent/"result.json").read_text())["params"]["photo_sha256"]
                if sha(ref)!=digest:
                    raise ValueError("Changed stress input")
            yield row,ref,p


def run(lab,batches,folder):
    import mediapipe as mp
    cv.setNumThreads(2)
    items=list(inventory(lab,batches))
    if not items:
        raise ValueError("No matching scenes")
    cache={}
    for kind in WEIGHTS:
        path=weights(folder,kind)
        opt=mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),num_poses=4)
        with mp.tasks.vision.PoseLandmarker.create_from_options(opt) as d:
            for _,ref,p in items:
                for file in (ref,p):
                    if (kind,file) in cache:
                        continue
                    people=candidates(d,mp,read(file))
                    person,status=select(people)
                    cache[kind,file]=(person,status,len(people))
    for row,ref,p in items:
        for kind in WEIGHTS:
            a,original,_=cache[kind,ref]
            b,status,count=cache[kind,p]
            record=dict(**row,estimator=kind,people=count)
            if a is None:
                yield dict(record,status="source "+original)
                continue
            if b is None:
                yield dict(record,status=status)
                continue
            other="full" if kind=="heavy" else "heavy"
            c=cache[other,p][0]
            if c is not None:
                record["between"]=compare(b,c).get("median","")
            yield dict(record,**compare(a,b))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--weights",type=Path)
    args=parser.parse_args()
    rows=list(run(args.lab,args.batches,args.weights or args.lab/"scratch/masks"))
    with args.out.open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    print(len(rows)//2,"frames,",sum(r["status"]!="ok" for r in rows),"unscored estimates")


if __name__=="__main__":
    main()
