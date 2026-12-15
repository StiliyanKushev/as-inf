"""Audit generated foreground accessories. No recognition or edits here."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import urllib.request

import cv2 as cv
import numpy as np

from measure import Locations, comparable_faces, read, stages
from runner import sha, check_name


WEIGHTS = {
    "resnet18_v2": "e2be78c67f667d59d2ab4a21071b00954824c4c3b329dd92593afd319dd70a16",
    "segformer_b0": "4054872cbc2e7a3c3c7249ecc5339ea3ee0781df20bf6a9210ba2cd26d42c04a",
}
RELEASE = "https://github.com/yakhyo/face-parsing/releases/download/weights/"
EYEGLASSES = 6


def parser(directory, key, *, install=False):
    path = directory/(key + ".onnx")
    if install and not path.exists():
        directory.mkdir(parents=True,exist_ok=True)
        part = path.with_suffix(".temporary")
        urllib.request.urlretrieve(RELEASE + path.name, part)
        if sha(part) != WEIGHTS[key]:
            raise ValueError(f"Bad download {part}")
        part.replace(path)
    if sha(path) != WEIGHTS[key]:
        raise ValueError(f"Unverified parser {path}")
    return cv.dnn.readNetFromONNX(str(path))


def crop(image, box, size=2.):
    """Use a square crop only to parse the head. Reflect to handle edges."""
    x,y,w,h = box[:4]
    if min(w,h) <= 0 or not 1.3 <= size <= 3.2:
        raise ValueError("Check face box and crop scale")
    side=round(size*max(w,h))
    x0=round(x+w/2-side/2)
    y0=round(y+.45*h-side/2)
    x1=x0+side
    y1=y0+side
    ph,pw=image.shape[:2]
    region=image[max(0,y0):min(ph,y1), max(0,x0):min(pw,x1)]
    if not region.size:
        raise ValueError("Face outside frame")
    patch=cv.copyMakeBorder(region,max(0,-y0),max(0,y1-ph),max(0,-x0),max(0,x1-pw),
                            cv.BORDER_REFLECT_101)
    if patch.shape[:2]!=(side,side):
        raise ValueError("Invalid head crop")
    return patch,(x0,y0,side)


def segments(net, patch):
    rgb=cv.resize(patch,(512,512),interpolation=cv.INTER_LINEAR)[:,:,::-1].astype(np.float32)/255
    rgb-=np.array([.485,.456,.406],np.float32)
    rgb/=np.array([.229,.224,.225],np.float32)
    net.setInput(np.ascontiguousarray(rgb.transpose(2,0,1)[None]))
    logits=net.forward()
    if logits.shape!=(1,19,512,512):
        raise ValueError("Unexpected facial parser shape")
    return logits[0].argmax(axis=0).astype(np.uint8)


def fraction(labels, origin, face):
    """Pixels of glasses in the central band, divided by nominal face box area."""
    x0,y0,side=origin
    x,y,w,h=face[:4]
    sc=labels.shape[0]/side
    x1,x2=[int(np.clip(round((u-x0)*sc),0,labels.shape[1])) for u in (x-.18*w,x+1.18*w)]
    y1,y2=[int(np.clip(round((v-y0)*sc),0,labels.shape[0])) for v in (y-.1*h,y+.68*h)]
    return round(float((labels[y1:y2,x1:x2]==EYEGLASSES).sum()/(sc*sc*w*h)),5)


def audit(lab, batches, parsers, wanted):
    loc=Locations(lab/"tools")
    memo={}
    for batch in batches:
        for path, meta in stages(lab,check_name(batch)):
            if meta["stage"] not in wanted or meta["stage"] in ("source","reference"):
                continue
            key=sha(path)
            if key not in memo:
                im=read(path)
                faces=loc.prominent(im)
                n=comparable_faces(faces)
                status="ok" if n==1 else ("empty" if not n else "multiple")
                data={"status":status,"box":"",**dict.fromkeys(parsers.keys(),"")}
                if n==1:
                    frm=faces[0]
                    data["box"]=",".join(str(round(v)) for v in frm[:4])
                    patch,origin=crop(im,frm)
                    for name,net in parsers.items():
                        data[name]=fraction(segments(net,patch),origin,frm)
                memo[key]=data
            yield {**meta,**memo[key]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batches",nargs="+")
    p.add_argument("--models",type=Path)
    p.add_argument("--install",action="store_true")
    p.add_argument("--stages",nargs="+",default=["scene","identity","final"])
    p.add_argument("--out",type=Path,required=True)
    opt=p.parse_args()
    cv.setNumThreads(2)
    directory=opt.models or opt.lab/"scratch/masks"
    nets={key:parser(directory,key,install=opt.install) for key in WEIGHTS}
    rows=list(audit(opt.lab,opt.batches,nets,set(opt.stages)))
    if not rows:
        raise ValueError("No matching stages")
    with opt.out.open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"rows,",sum(r["status"]!="ok" for r in rows),"unscored",opt.out)


if __name__=="__main__":
    main()
