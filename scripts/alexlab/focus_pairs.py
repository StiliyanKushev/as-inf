"""Trace *the same* edges in the unchanged take and both focus treatments.

Use each original frame for the face location, edge direction, contrast band
and all depth bins. Require the exact same edges to be eligible in all three
branches. Record the drops to expose selection bias. These are geometry and
texture diagnostics, not a score for realism.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from edge_width import POSITIONS,inspect_profiles,sample
from focus_planes import inspect,locate,make_depth
from focus_trial import OPTIONS,FINE_OPTIONS
from measure import Locations,comparable_faces,read,stages
from runner import check_name


def examine(grey,points):
    """Fixed position and normal from the unmodified take."""
    widths=[]
    passed=[]
    grey=grey.astype(np.float32)
    for start in range(0,len(points),12000):
        x,y,nx,ny=points[start:start+12000,:4].T.astype(np.float32)
        profiles=cv.remap(grey,x[:,None]+nx[:,None]*POSITIONS,
                          y[:,None]+ny[:,None]*POSITIONS,cv.INTER_LINEAR)
        ok,width,_=inspect_profiles(profiles)
        passed.append(ok)
        widths.append(width)
    return np.concatenate([np.empty(0,bool),*passed]),np.concatenate([np.empty(0),*widths])


def texture(gray,relative):
    """High frequency residual in low-variation patches at two distances.

    The low-variation block selection is frozen on the source frame, like the
    edge selection. High-pass energy mixes scene texture and noise.
    """
    t=16
    def cells(a):
        h,w=(x//t for x in a.shape)
        return a[:h*t,:w*t].reshape(h,t,w,t).transpose(0,2,1,3)
    g=gray[0].astype(np.float32)
    p=cells(g)
    flat=(np.std(p,axis=(2,3))<6)&(np.mean(p,axis=(2,3))>24)&(np.mean(p,axis=(2,3))<228)
    masks={}
    for name,use in (("subject",np.abs(relative)<.14),("far",relative>.65)):
        masks[name]=np.all(cells(use),axis=(2,3))&flat
    out=[]
    for im in gray:
        x=im.astype(np.float32)
        diff=x-cv.GaussianBlur(x,(5,5),.85)
        y=np.std(cells(diff),axis=(2,3))
        data={}
        for name,mask in masks.items():
            n=int(mask.sum())
            data[name+"_patches"]=n
            if n>=8:
                data[name+"_residual"]=round(float(np.median(y[mask])),3)
        out.append(data)
    return out


def compare(images,depth,box):
    if any(im.shape!=images[0].shape for im in images) or images[0].shape[:2]!=depth.shape:
        raise ValueError("Check geometry of all the inputs")
    d,_,_=locate(depth,box)
    gray=[cv.cvtColor(im,cv.COLOR_BGR2GRAY) for im in images]
    pts=sample(gray[0])
    original=inspect(pts,d)
    passed=np.ones(len(pts),bool)
    values=[pts[:,4]]
    for im in gray[1:]:
        ok,width=examine(im,pts)
        passed&=ok
        values.append(width)
    signals=texture(gray,d)
    x,y,w,h=box
    eye=(slice(y+round(h*.29),y+round(h*.60)),slice(x+round(.15*w),x+round(.85*w)))
    for img,width,signal in zip(images,values,signals,strict=True):
        matched=pts[passed].copy()
        matched[:,4]=width[passed]
        widths=inspect(matched,d)
        diff=cv.absdiff(images[0],img)
        for tag in ("subject","middle","far"):
            key=f"{tag}_all_n"
            widths[tag+"_candidates"]=original[key]
        yield dict(face_width=w,eye_max=int(diff[eye].max()),
                   eyes_different=round(float(diff[eye].any(2).mean()),6),
                   changed=round(float(diff.any(2).mean()),4),**signal,**widths)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--original",help="Include the matching off branch in a detail study")
    opt=parser.parse_args()
    if len(set(opt.batches))!=len(opt.batches) or opt.out.exists():
        parser.error("Use a fresh destination and distinct batches")
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    cv.setNumThreads(2)
    root=opt.lab.resolve()
    loc=Locations(root/"tools")
    estimate=make_depth(root/"scratch"/"models")
    results=[]
    untouched={}
    if opt.original:
        for path,row in stages(root,check_name(opt.original)):
            if row["stage"]=="post" and row["variant"]=="off":
                untouched[row["scene"],row["seed"]]=path
    for batch in opt.batches:
        items={}
        for path,row in stages(root,check_name(batch)):
            if row["stage"]=="post":
                k=(row["scene"],row["seed"])
                items.setdefault(k,{})[row["variant"]]=path
        if not items:
            raise ValueError("No matching takes")
        for (scene,seed),paths in sorted(items.items()):
            opts=OPTIONS
            if opt.original:
                opts=("off",*FINE_OPTIONS)
                if "off" in paths:
                    raise ValueError("Original already present in detail set")
                paths["off"]=untouched[scene,seed]
            if set(paths)!=set(opts):
                raise ValueError(f"{scene} is missing one or more variants")
            frames=[read(paths[v]) for v in opts]
            boxes=loc.prominent(frames[0])
            if comparable_faces(boxes)!=1:
                raise ValueError(f"Check the subject in {scene}")
            box=tuple(round(float(v)) for v in boxes[0][:4])
            raw=estimate(cv.cvtColor(frames[0],cv.COLOR_BGR2RGB))
            rows=compare(frames,raw,box)
            for tag,stats in zip(opts,rows,strict=True):
                results.append(dict(batch=batch,scene=scene,seed=seed,variant=tag,**stats))
        print(batch,len(items),"matched groups",flush=True)
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in results for k in r)))
        writer.writeheader()
        writer.writerows(results)


if __name__=="__main__":
    main()
