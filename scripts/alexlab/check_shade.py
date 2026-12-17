"""Identify the stage where face and body lightness diverge in generated photos.

This is a three-frame diagnostic. Patch centres are hand inspected on the
existing synthetic Krea images. A check prevents reuse on different photos.
Lightness is display-referred CIELAB L*, not radiometric illumination.
"""
import argparse
import csv
from hashlib import sha256
from pathlib import Path

import cv2 as cv
import numpy as np

from check_face_light import features,parse
from eyewear import parser
from measure import Locations,comparable_faces,read,stages

# Name and centre of a 2r by 2r rectangle on the native scene.
ANCHOR={"sunset":("shoulder",558,730,12),"leaves":("arm",699,675,11),"sofa":("hand",405,425,5)}
# BGR shape and pixels of the three inspected frames. Re-encoding a PNG is OK.
SCENE_DIGEST={
    "leaves":"65d8e90ad2a61e0e843e1ab0cd607d878896229dd2f4db910c895d445667e8d9",
    "sofa":"b16fd3e6923f4c6bd16101fda345d163eb984b30b7deecc50be750c4c6216180",
    "sunset":"e2121121627f20307b55c2580b71de52b7037caf36c08078b69a233f680d1534",
}
STAGES=("scene","identity","texture","off","final","post")


def patch(image,subject):
    if image.ndim!=3 or image.shape[-1]!=3 or image.dtype!=np.uint8:
        raise ValueError("Check input pixels")
    h,w=image.shape[:2]
    if h*4!=w*5:
        raise ValueError("Expect 4 by 5")
    label,x,y,r=ANCHOR[subject]
    x,y,r=[round(a*w/1024) for a in (x,y,r)]
    block=image[y-r:y+r,x-r:x+r]
    if block.shape[:2]!=(2*r,2*r):
        raise ValueError("Patch outside frame")
    light=cv.cvtColor(block.astype(np.float32)/255,cv.COLOR_BGR2LAB)[:,:,0]
    return {"body":label,"body_L":float(light.mean()),"body_sd":float(light.std())}


def samples(image,subject,loc,nets):
    row=patch(image,subject)
    boxes=loc.prominent(image)
    if comparable_faces(boxes)!=1:
        return dict(status="ambiguous",**row)
    face=boxes[0]
    values={}
    for name,net in nets.items():
        labels=parse(image,face,net)
        parts=features(image,labels,face)
        if "L" not in parts:
            return dict(status="face_too_small",**row)
        values.update({name+"_"+k:v for k,v in parts.items()})
        values[name+"_minus_body"]=parts["L"]-row["body_L"]
    return dict(status="ok",**row,**values)


def check_scenes(records):
    seen=set()
    matched=set()
    for r in records:
        key=(r["batch"],r["case"],r["scene"])
        seen.add(key)
        if r["stage"]=="scene":
            if r["scene"] not in SCENE_DIGEST or r["digest"]!=SCENE_DIGEST[r["scene"]]:
                raise ValueError(f"{key} has a different starting scene. Choose new body samples.")
            matched.add(key)
    if seen-matched:
        raise ValueError("Missing starting scene")


def audit(lab,batches):
    cv.setNumThreads(2)
    loc=Locations(lab/"tools")
    nets={key:parser(lab/"scratch/masks",key) for key in ("resnet18_v2","segformer_b0")}
    cache={}
    rows=[]
    for b in batches:
        for path,entry in stages(lab,b):
            stage=entry["stage"]
            if stage not in STAGES or (b in ("WL","WG") and entry["variant"] not in ("mild","old")):
                continue
            image=read(path)
            s=entry["scene"]
            digest=sha256(str(image.shape).encode()+image.tobytes()).hexdigest()
            key=(s,digest)
            if key not in cache:
                cache[key]=samples(image,s,loc,nets)
            rows.append(dict(**entry,digest=digest,**cache[key]))
    check_scenes(rows)
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batches",nargs="+",choices=("WQ","WQE","WQS","WQM","WZP","WZN","WL","WG","WTH","WTN","XP","XPC"))
    p.add_argument("--out",type=Path,required=True)
    opt=p.parse_args()
    rows=audit(opt.lab,opt.batches)
    names=list(dict.fromkeys(k for r in rows for k in r))
    if not rows:
        raise ValueError("No matching frames")
    with opt.out.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"rows",len({r["digest"] for r in rows}),"distinct images",
          sum(r["status"]!="ok" for r in rows),"unscored")
