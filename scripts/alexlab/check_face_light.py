"""Verify the stored lighting trials with a different parser and measures.

These are checks of numerical behaviour. Close colours can look wrong. Neither
a lightness difference nor the change at a seam constitutes a quality score.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from eyewear import parser, crop, segments
from measure import Locations, read, stages
from runner import check_name, sha


def parse(im,face,net):
    block,(left,top,size)=crop(im,face)
    small=segments(net,block)
    out=np.zeros(im.shape[:2],np.uint8)
    y,x=max(0,top),max(0,left)
    part=out[y:top+size,x:left+size]
    part[:]=cv.resize(small,(size,size),interpolation=cv.INTER_NEAREST)[
        y-top:y-top+part.shape[0],x-left:x-left+part.shape[1]]
    return out


def features(im,mask,face):
    x,y,w,h=face[:4]
    pad=max(1,int(round(w*.027)))
    skin=cv.erode(np.uint8(np.isin(mask,(1,10))),
                  cv.getStructuringElement(cv.MORPH_ELLIPSE,(2*pad+1,)*2)).astype(bool)
    if skin.sum()<300:
        return {}
    yy,xx=np.nonzero(skin)
    rows=im[skin].astype(np.float32)/255
    lab=cv.cvtColor(rows.reshape(1,-1,3),cv.COLOR_BGR2LAB)[0]
    med=np.median(lab,axis=0)
    out=dict(zip("Lab",map(float,med)))
    out["spread"]=float(np.ptp(np.percentile(lab[:,0],[10,90])))
    for label,pos,mid,sep in (("x",xx,x+w/2,.055*w),("y",yy,y+h/2,.055*h)):
        lo,hi=pos<mid-sep,pos>mid+sep
        if min(lo.sum(),hi.sum())>=80:
            out[label]=float(np.median(lab[hi,0])-np.median(lab[lo,0]))
    return out


def compare(im,base,weight,labels):
    if im.shape!=base.shape or weight.shape!=im.shape[:2]:
        raise ValueError("Check registration")
    delta=im.astype(np.float32)-base.astype(np.float32)
    moved=np.any(delta!=0,axis=2)
    if (moved&(weight==0)).any():
        raise ValueError("Changed a pixel outside the saved support")
    result={"changed":int(moved.sum()),"outside":0,"support":int((weight>0).sum())}
    result["new_black"]=int(((im.max(axis=2)==0)&(base.max(axis=2)>0)).sum())
    result["new_zero_channels"]=int(((im==0)&(base!=0)).sum())
    result["new_white_channels"]=int(((im==255)&(base!=255)).sum())
    # Maximum discrete step in the applied luma adjustment, per edge.
    # This flags abrupt transitions, including those just inside a skin edge.
    dy=cv.cvtColor(delta,cv.COLOR_BGR2GRAY)
    peak=max(abs(np.diff(dy,axis=k)).max() for k in (0,1))
    result["peak_added_step"]=float(peak)
    for name,ids in (("frames",(6,)),("eyes",(4,5)),("lips",(11,12,13)),("hair",(17,))):
        region=np.isin(labels,ids)
        if region.sum()>=12:
            result[name+"_pixels"]=int(region.sum())
            result[name+"_changed"]=int(moved[region].sum())
            result[name+"_abs"]=float(abs(dy[region]).mean())
            result[name+"_peak"]=float(abs(dy[region]).max())
    return result


def entries(lab,batch):
    records={}
    for path,meta in stages(lab,check_name(batch)):
        group=records.setdefault(meta["case"],{})
        group[meta["stage"]]=path
    if len(records)!=18:
        raise ValueError("Expect 18 complete trials")
    for key,files in records.items():
        rec=json.loads((lab/batch/key/"result.json").read_text())
        origin=rec["params"]["origin"]
        place=lab.joinpath(*[check_name(x) for x in origin.split("/")])
        if len(origin.split("/"))!=2 or place.resolve().parent.parent!=lab.resolve():
            raise ValueError("Invalid origin")
        orig=json.loads((place/"result.json").read_text())
        for src,target in [("scene","source"),("final","scene"),("post","post")]:
            item=orig["files"][src]
            p=place/item["file"]
            if p.resolve().parent!=place.resolve() or sha(p)!=item["sha256"]:
                raise ValueError("Check original stage")
            if target!="post" or rec["params"]["variant"]=="off":
                if not np.array_equal(read(files[target]),read(p)):
                    raise ValueError(f"{key} changed {src}")
        yield key,files,rec


def inspect(lab,batches):
    net=parser(lab/"scratch/masks","segformer_b0")
    loc=Locations(lab/"tools")
    memo={}
    for batch in batches:
        for key,f,r in entries(lab,batch):
            data=dict(batch=batch,case=key,scene=r["params"]["scene"],
                      variant=r["params"]["variant"],origin=r["params"]["origin"],
                      seconds=r["seconds"],status=r["text"]["15"][0].split(",")[0])
            scene,base,done=(read(f[k]) for k in ("source","scene","final"))
            weight=read(f["mask"])[:,:,0]
            idx=data["origin"]
            if idx not in memo:
                pair=[]
                for image in (scene,base):
                    faces=loc.prominent(image)
                    if not faces:
                        raise ValueError(f"No foreground head in {key}")
                    pair.append((faces[0],parse(image,faces[0],net)))
                memo[idx]=pair
            (a,ma),(b,mb)=memo[idx]
            measured=compare(done,base,weight,mb)
            if data["status"]=="Off" or data["status"].startswith("Unchanged"):
                if measured["changed"] or measured["support"]:
                    raise ValueError("Bypass changed a pixel")
            for tag,frame,mask,box in (("guide",scene,ma,a),("before",base,mb,b),("after",done,mb,b)):
                measured.update({tag+"_"+k:v for k,v in features(frame,mask,box).items()})
            yield {**data,**{k:round(v,5) for k,v in measured.items()}}


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("lab",type=Path)
    arg.add_argument("batches",nargs="+")
    arg.add_argument("--out",type=Path,required=True)
    opt=arg.parse_args()
    cv.setNumThreads(2)
    rows=list(inspect(opt.lab,opt.batches))
    names=list(dict.fromkeys(k for row in rows for k in row))
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"cases",len({row["origin"] for row in rows}),"fixed inputs",
          sum(r["changed"]>0 for r in rows),"adjusted")


if __name__=="__main__":
    main()
